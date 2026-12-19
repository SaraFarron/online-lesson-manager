from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, time, timedelta
from html import escape
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram_dialog import Dialog, DialogManager, ShowMode, StartMode, Window
from aiogram_dialog.widgets.input import ManagedTextInput, TextInput
from aiogram_dialog.widgets.kbd import Button, Column, Group, Row, Select
from aiogram_dialog.widgets.text import Const, Format
from pydantic import BaseModel, ValidationError

from i18n import plural, t, template
from telegram.api import (
    BackendError,
    BackendOutcomeUnknown,
    BackendUnavailable,
    BreakDisplacementPreview,
    DisplacedOccurrence,
    EventCreatePayload,
    EventManagementDetail,
    EventManagementItem,
    EventUpdatePayload,
    EventWriteResult,
    LocalIntervalResolution,
    ManagementResource,
    RecurrentEventCreatePayload,
    RecurrentEventUpdatePayload,
    RecurrentEventWriteResult,
    SessionView,
)
from telegram.dialogs.schedule.dialog import open_schedule_week
from telegram.shared.access import backend
from telegram.shared.date_cleanup import (
    delete_accepted_date_message,
    delete_accepted_input_message,
)
from telegram.shared.feedback import feedback_block
from telegram.shared.inputs import (
    WEEKDAY_CHOICES,
    ParsedScheduleDate,
    combine_schedule_date_time,
    format_duration,
    format_human_date,
    format_local_interval_in_timezone,
    format_schedule_date_confirmation,
    format_weekday_times_in_timezone,
    next_weekday_strictly_after,
    parse_schedule_date,
    parse_schedule_time,
)
from telegram.shared.time_slots import (
    clear_slots,
    find_slot,
    reset_slot_step,
    slot_local_start,
    slot_picker_data,
    slot_picker_widgets,
    store_slots,
    toggle_slot_step,
)

BREAK_PAGE_SIZE = 20
DISPLACEMENT_PAGE_SIZE = 10
BreakKind = Literal["once", "weekly"]
_EDIT_FIELDS = (
    "start_date",
    "start_time",
    "end_time",
    "start_seconds",
    "end_seconds",
    "end_day_offset",
    "resolution",
    "cutoff_date",
    "interval_end",
    "cutoff_invalid",
)


class BreakScreens(StatesGroup):
    events = State()
    add_kind = State()
    detail = State()
    start_date = State()
    weekday = State()
    confirm_start_date = State()
    start_time = State()
    manual_start_time = State()
    end_time = State()
    manual_end_time = State()
    cutoff_date = State()
    confirm_cutoff_date = State()
    review = State()
    displacement = State()


async def open_break_management(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    view = SessionView.model_validate(manager.dialog_data["view"])
    if view.account.role != "TEACHER":
        raise ValueError("Only teachers can manage breaks")
    data: dict[str, Any] = {
        "view": view.model_dump(mode="json"),
        "viewer_timezone": view.account.timezone,
        "kind": None,
        "skip": 0,
        "items": [],
        "total": 0,
        "detail": None,
        "error": "",
        "warning": "",
        "notice": "",
        "form_action": None,
        "resolution": None,
        "interval_end": None,
        "preview": None,
        "preview_skip": 0,
        "submitting": False,
        "needs_reload": False,
        "outcome_unknown": False,
        "operation": None,
        "field_snapshot": None,
        "slot_options": [],
        "slot_skip": 0,
        "slots_failed": False,
    }
    reset_slot_step(data)
    try:
        page = await backend(manager).read_unified_management_page(
            callback.from_user.id,
            callback.message.chat.id,
            "breaks",
            limit=BREAK_PAGE_SIZE,
        )
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
    else:
        data.update(
            items=[item.model_dump(mode="json") for item in page.items],
            total=page.total,
        )
    await manager.start(
        BreakScreens.events,
        data=data,
        mode=StartMode.NORMAL,
        show_mode=ShowMode.EDIT,
    )


async def break_started(start_data: Any, manager: DialogManager) -> None:
    manager.dialog_data.clear()
    manager.dialog_data.update(start_data)


def _kind(manager: DialogManager) -> BreakKind:
    value = manager.dialog_data.get("kind")
    if value == "once":
        return "once"
    if value == "weekly":
        return "weekly"
    raise ValueError("Break list type is missing")


def _resource(manager: DialogManager) -> ManagementResource:
    return "breaks" if _kind(manager) == "once" else "recurrent-breaks"


def _detail(manager: DialogManager) -> EventManagementDetail:
    return EventManagementDetail.model_validate(manager.dialog_data["detail"])


def _teacher_id(manager: DialogManager) -> UUID:
    view = SessionView.model_validate(manager.dialog_data["view"])
    if view.account.role != "TEACHER":
        raise ValueError("Only teachers can manage breaks")
    return view.account.id


def _parse_local_date(manager: DialogManager, value: str) -> ParsedScheduleDate:
    timezone = ZoneInfo(manager.dialog_data["viewer_timezone"])
    return parse_schedule_date(value, datetime.now(timezone).date())


def _format_interval(start: datetime, end: datetime, timezone: str) -> str:
    return format_local_interval_in_timezone(
        start,
        end,
        timezone,
        reference_date=datetime.now(ZoneInfo(timezone)).date(),
        short_month=True,
    )


def _format_date(value: date, timezone: str) -> str:
    return format_human_date(
        value, reference_date=datetime.now(ZoneInfo(timezone)).date()
    )


def _break_label(item: EventManagementItem, timezone: str) -> str:
    start = item.next_occurrence_start or item.start
    end = start + (item.end - item.start)
    if item.is_recurrent:
        return t(
            "bot.breaks.weekly_label",
            interval=format_weekday_times_in_timezone(start, timezone, end=end),
        )
    return t(
        "bot.breaks.one_time_label", interval=_format_interval(start, end, timezone)
    )


async def _load_page(
    callback: CallbackQuery, manager: DialogManager, skip: int
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    try:
        page = await backend(manager).read_unified_management_page(
            callback.from_user.id,
            callback.message.chat.id,
            "breaks",
            skip=skip,
            limit=BREAK_PAGE_SIZE,
        )
        if page.total > 0 and skip >= page.total:
            skip = (page.total - 1) // BREAK_PAGE_SIZE * BREAK_PAGE_SIZE
            page = await backend(manager).read_unified_management_page(
                callback.from_user.id,
                callback.message.chat.id,
                "breaks",
                skip=skip,
                limit=BREAK_PAGE_SIZE,
            )
    except (BackendError, BackendUnavailable) as exc:
        manager.dialog_data.update(skip=skip, items=[], total=0, error=str(exc))
    else:
        manager.dialog_data.update(
            skip=skip,
            items=[item.model_dump(mode="json") for item in page.items],
            total=page.total,
            error="",
            warning="",
        )
    await manager.switch_to(BreakScreens.events, show_mode=ShowMode.EDIT)


async def open_add_break(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(error="", warning="", notice="")
    await manager.switch_to(BreakScreens.add_kind, show_mode=ShowMode.EDIT)


async def choose_one_time(
    callback: CallbackQuery, button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["kind"] = "once"
    await begin_create(callback, button, manager)


async def choose_weekly(
    callback: CallbackQuery, button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["kind"] = "weekly"
    await begin_create(callback, button, manager)


async def previous_events(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(
        callback,
        manager,
        max(0, int(manager.dialog_data["skip"]) - BREAK_PAGE_SIZE),
    )


async def next_events(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(
        callback,
        manager,
        int(manager.dialog_data["skip"]) + BREAK_PAGE_SIZE,
    )


async def select_break(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    selected = next(
        (
            entry
            for entry in manager.dialog_data.get("items", [])
            if str(entry["id"]) == item
        ),
        None,
    )
    if selected is None:
        manager.dialog_data["error"] = t("bot.breaks.reload_list_error")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data["kind"] = "weekly" if selected["is_recurrent"] else "once"
    try:
        detail = await backend(manager).read_management_detail(
            callback.from_user.id,
            callback.message.chat.id,
            _resource(manager),
            UUID(item),
        )
    except (BackendError, BackendUnavailable) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        detail=detail.model_dump(mode="json"),
        notice="",
        error="",
        needs_reload=False,
        outcome_unknown=False,
        operation=None,
        preview=None,
    )
    await manager.switch_to(BreakScreens.detail, show_mode=ShowMode.EDIT)


async def begin_create(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(
        form_action="create",
        start_date=None,
        start_time=None,
        end_time=None,
        start_seconds=0,
        end_seconds=0,
        end_day_offset=0,
        resolution=None,
        cutoff_date=None,
        interval_end=None,
        cutoff_invalid=False,
        pending_start_date=None,
        field_snapshot=None,
        field_edit=None,
        start_date_confirmation="",
        cutoff_date_confirmation="",
        error="",
        notice="",
        warning="",
        preview=None,
        pending_payload=None,
        preview_skip=0,
        submitting=False,
        needs_reload=False,
        outcome_unknown=False,
        slots_failed=False,
    )
    reset_slot_step(manager.dialog_data)
    clear_slots(manager.dialog_data)
    await manager.switch_to(_start_date_state(manager), show_mode=ShowMode.EDIT)


def _start_date_state(manager: DialogManager) -> State:
    # Weekly breaks pick a weekday; one-time breaks type a date.
    if manager.dialog_data.get("kind") == "weekly":
        return BreakScreens.weekday
    return BreakScreens.start_date


async def select_weekday(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    today = datetime.now(ZoneInfo(manager.dialog_data["viewer_timezone"])).date()
    manager.dialog_data.update(
        pending_start_date=next_weekday_strictly_after(today, int(item)).isoformat(),
        start_date_confirmation="",
        error="",
    )
    await _accept_start_date(callback.from_user.id, callback.message.chat.id, manager)


async def start_date_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if message.from_user is None:
        raise ValueError("Break management requires a private chat")
    try:
        parsed = _parse_local_date(manager, value)
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        pending_start_date=parsed.value.isoformat(),
        start_date_confirmation=(
            format_schedule_date_confirmation(parsed)
            if parsed.requires_confirmation
            else ""
        ),
        error="",
    )
    if parsed.requires_confirmation:
        await delete_accepted_date_message(message, manager)
        await manager.switch_to(
            BreakScreens.confirm_start_date, show_mode=ShowMode.EDIT
        )
        return
    if await _accept_start_date(message.from_user.id, message.chat.id, manager):
        await delete_accepted_date_message(message, manager)


async def confirm_start_date(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    await _accept_start_date(callback.from_user.id, callback.message.chat.id, manager)


async def _accept_start_date(
    sender_id: int, chat_id: int, manager: DialogManager
) -> bool:
    data = manager.dialog_data
    start_date = data.get("pending_start_date")
    if not isinstance(start_date, str):
        data["error"] = t("bot.breaks.invalid_start_date_error")
        await manager.show(show_mode=ShowMode.EDIT)
        return False

    if data.get("field_snapshot") is None:
        data.update(
            start_date=start_date,
            pending_start_date=None,
            start_date_confirmation="",
            resolution=None,
            error="",
        )
        await _open_start_picker(manager, sender_id, chat_id)
        return True

    try:
        resolution = await _resolve_draft_interval(
            sender_id,
            chat_id,
            manager,
            start_date=start_date,
        )
    except (BackendError, BackendUnavailable, OverflowError, ValueError) as exc:
        data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return False

    data.update(
        start_date=start_date,
        pending_start_date=None,
        start_date_confirmation="",
        resolution=resolution.model_dump(mode="json"),
        cutoff_invalid=_cutoff_excludes_start(data, resolution),
        error="",
    )
    _finish_field_edit(data)
    _invalidate_preview(data)
    if data["cutoff_invalid"]:
        data["error"] = t("bot.breaks.series_end_excludes_first")
    await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)
    return True


async def change_start_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    if data.get("field_snapshot") is None:
        data.update(
            start_date=None,
            start_time=None,
            end_time=None,
            start_seconds=0,
            end_seconds=0,
            end_day_offset=0,
            resolution=None,
            cutoff_date=None,
            interval_end=None,
            cutoff_invalid=False,
        )
    data.update(pending_start_date=None, error="")
    data["notice"] = ""
    await manager.switch_to(_start_date_state(manager), show_mode=ShowMode.EDIT)


async def change_start_time(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    manager.dialog_data.update(error="", notice="")
    await _open_start_picker(manager, callback.from_user.id, callback.message.chat.id)


async def change_end_time(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    manager.dialog_data.update(error="", notice="")
    await _open_end_picker(manager, callback.from_user.id, callback.message.chat.id)


async def change_cutoff_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    data["error"] = ""
    await manager.switch_to(BreakScreens.cutoff_date, show_mode=ShowMode.EDIT)


def _begin_field_edit(manager: DialogManager, field: str) -> None:
    data = manager.dialog_data
    if data.get("field_snapshot") is None:
        data["field_snapshot"] = {key: deepcopy(data.get(key)) for key in _EDIT_FIELDS}
    data.update(field_edit=field, error="", notice="")


async def edit_start_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    _begin_field_edit(manager, "start_date")
    manager.dialog_data["pending_start_date"] = None
    await manager.switch_to(_start_date_state(manager), show_mode=ShowMode.EDIT)


async def edit_start_time(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    _begin_field_edit(manager, "start_time")
    await _open_start_picker(manager, callback.from_user.id, callback.message.chat.id)


async def edit_end_time(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    _begin_field_edit(manager, "end_time")
    manager.dialog_data["notice"] = ""
    await _open_end_picker(manager, callback.from_user.id, callback.message.chat.id)


async def edit_cutoff_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    _begin_field_edit(manager, "interval_end")
    data = manager.dialog_data
    cutoff = data.get("interval_end")
    data["cutoff_date"] = _inclusive_cutoff_date(cutoff, data["viewer_timezone"])
    await manager.switch_to(BreakScreens.cutoff_date, show_mode=ShowMode.EDIT)


async def back_from_field_edit(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    snapshot = data.get("field_snapshot")
    if isinstance(snapshot, dict):
        data.update(snapshot)
    data.update(
        field_snapshot=None,
        field_edit=None,
        pending_start_date=None,
        start_date_confirmation="",
        cutoff_date_confirmation="",
        error="",
    )
    await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)


def _finish_field_edit(data: dict[str, Any]) -> None:
    data.update(field_snapshot=None, field_edit=None)


def _invalidate_preview(data: dict[str, Any]) -> None:
    data.update(preview=None, pending_payload=None, preview_skip=0)


def _inclusive_cutoff_date(
    interval_end: str | datetime | None, timezone: str
) -> str | None:
    if interval_end is None:
        return None
    value = (
        interval_end
        if isinstance(interval_end, datetime)
        else datetime.fromisoformat(interval_end)
    )
    return (value.astimezone(ZoneInfo(timezone)).date() - timedelta(days=1)).isoformat()


def _draft_local_interval(
    manager: DialogManager,
    *,
    start_date: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    start_seconds: int | None = None,
    end_seconds: int | None = None,
) -> tuple[datetime, datetime]:
    data = manager.dialog_data
    local_day = date.fromisoformat(start_date or data["start_date"])
    start_clock = start_time or data["start_time"]
    end_clock = end_time or data["end_time"]
    start = combine_schedule_date_time(local_day, start_clock) + timedelta(
        seconds=data.get("start_seconds", 0) if start_seconds is None else start_seconds
    )
    end_day = local_day + timedelta(days=int(data.get("end_day_offset", 0)))
    end = combine_schedule_date_time(end_day, end_clock) + timedelta(
        seconds=data.get("end_seconds", 0) if end_seconds is None else end_seconds
    )
    if end <= start:
        raise ValueError(t("bot.breaks.end_before_start_error"))
    return start, end


async def _resolve_draft_interval(
    sender_id: int,
    chat_id: int,
    manager: DialogManager,
    *,
    start_date: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    start_seconds: int | None = None,
    end_seconds: int | None = None,
) -> LocalIntervalResolution:
    local_start, local_end = _draft_local_interval(
        manager,
        start_date=start_date,
        start_time=start_time,
        end_time=end_time,
        start_seconds=start_seconds,
        end_seconds=end_seconds,
    )
    return await backend(manager).resolve_local_interval(
        sender_id, chat_id, local_start, local_end
    )


def _cutoff_excludes_start(
    data: dict[str, Any], resolution: LocalIntervalResolution
) -> bool:
    cutoff = data.get("interval_end")
    return cutoff is not None and datetime.fromisoformat(cutoff) <= resolution.start.utc


async def start_time_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if message.from_user is None:
        raise ValueError("Break management requires a private chat")
    try:
        start_time = parse_schedule_time(value)
    except ValueError as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _apply_start_time(
        manager, message.from_user.id, message.chat.id, start_time, message
    )


async def _delete_accepted_time(
    message: Message | None, manager: DialogManager
) -> None:
    if message is not None:
        await delete_accepted_input_message(message, manager, "time")


async def _apply_start_time(
    manager: DialogManager,
    sender_id: int,
    chat_id: int,
    start_time: str,
    message: Message | None,
) -> None:
    try:
        data = manager.dialog_data
        start_date = date.fromisoformat(data["start_date"])
        local_start = combine_schedule_date_time(start_date, start_time)
        await backend(manager).resolve_local_interval(
            sender_id,
            chat_id,
            local_start,
            local_start + timedelta(minutes=1),
        )
        if data.get("field_snapshot") is not None:
            local_day = date.fromisoformat(data["start_date"])
            local_interval_start = combine_schedule_date_time(local_day, start_time)
            local_interval_end = combine_schedule_date_time(
                local_day + timedelta(days=int(data.get("end_day_offset", 0))),
                data["end_time"],
            ) + timedelta(seconds=int(data.get("end_seconds", 0)))
            if local_interval_end <= local_interval_start:
                data.update(
                    start_time=start_time,
                    start_seconds=0,
                    error="",
                    notice=t("bot.breaks.end_after_new_start"),
                )
                _invalidate_preview(data)
                await _delete_accepted_time(message, manager)
                await _open_end_picker(manager, sender_id, chat_id)
                return
            resolution = await _resolve_draft_interval(
                sender_id,
                chat_id,
                manager,
                start_time=start_time,
                start_seconds=0,
            )
            data.update(
                start_time=start_time,
                start_seconds=0,
                resolution=resolution.model_dump(mode="json"),
                cutoff_invalid=_cutoff_excludes_start(data, resolution),
                notice="",
            )
            _finish_field_edit(data)
            _invalidate_preview(data)
            if data["cutoff_invalid"]:
                data["error"] = t("bot.breaks.series_end_excludes_first")
            else:
                data["error"] = ""
            await _delete_accepted_time(message, manager)
            await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)
            return
        data.update(start_time=start_time, start_seconds=0, error="", notice="")
        await _delete_accepted_time(message, manager)
    except (BackendError, BackendUnavailable, OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _open_end_picker(manager, sender_id, chat_id)


async def end_time_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if message.from_user is None:
        raise ValueError("Break management requires a private chat")
    try:
        end_time = parse_schedule_time(value)
    except ValueError as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _apply_end_time(
        manager, message.from_user.id, message.chat.id, end_time, message
    )


async def _apply_end_time(
    manager: DialogManager,
    sender_id: int,
    chat_id: int,
    end_time: str,
    message: Message | None,
) -> None:
    try:
        resolution = await _resolve_draft_interval(
            sender_id,
            chat_id,
            manager,
            end_time=end_time,
            end_seconds=0,
        )
    except (BackendError, BackendUnavailable, OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    data = manager.dialog_data
    data.update(
        end_time=end_time,
        end_seconds=0,
        resolution=resolution.model_dump(mode="json"),
        cutoff_invalid=_cutoff_excludes_start(data, resolution),
        error="",
        notice="",
    )
    _finish_field_edit(data)
    _invalidate_preview(data)
    await _delete_accepted_time(message, manager)
    await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)


def _slots_apply(data: dict[str, Any]) -> bool:
    """Legacy intervals with seconds or a different end date keep typed entry."""
    return not (
        int(data.get("start_seconds", 0))
        or int(data.get("end_seconds", 0))
        or int(data.get("end_day_offset", 0))
    )


def _excluded_break_id(manager: DialogManager) -> UUID | None:
    if manager.dialog_data.get("form_action") == "edit":
        return _detail(manager).id
    return None


async def _open_start_picker(
    manager: DialogManager, sender_id: int, chat_id: int
) -> None:
    data = manager.dialog_data
    if not _slots_apply(data):
        clear_slots(data)
        data["slots_failed"] = False
        await manager.switch_to(BreakScreens.manual_start_time, show_mode=ShowMode.EDIT)
        return
    try:
        result = await backend(manager).read_available_start_times(
            sender_id,
            chat_id,
            day=date.fromisoformat(data["start_date"]),
            event_type="BREAK",
            step_minutes=int(data["slot_step"]),
            exclude_event_id=_excluded_break_id(manager),
        )
    except (BackendError, BackendUnavailable) as exc:
        clear_slots(data)
        data.update(slots_failed=True, error=str(exc))
    else:
        store_slots(data, result.slots, result.timezone)
        data.update(slots_failed=False, error="")
    await manager.switch_to(BreakScreens.start_time, show_mode=ShowMode.EDIT)


async def _open_end_picker(
    manager: DialogManager, sender_id: int, chat_id: int
) -> None:
    data = manager.dialog_data
    if not _slots_apply(data):
        clear_slots(data)
        data["slots_failed"] = False
        await manager.switch_to(BreakScreens.manual_end_time, show_mode=ShowMode.EDIT)
        return
    try:
        local_start = combine_schedule_date_time(
            date.fromisoformat(data["start_date"]), data["start_time"]
        )
        client = backend(manager)
        start = await client.resolve_local_interval(
            sender_id, chat_id, local_start, local_start + timedelta(minutes=1)
        )
        result = await client.read_available_break_end_times(
            sender_id,
            chat_id,
            start=start.start.utc,
            step_minutes=int(data["slot_step"]),
            exclude_event_id=_excluded_break_id(manager),
        )
    except (BackendError, BackendUnavailable, OverflowError, ValueError) as exc:
        clear_slots(data)
        data.update(slots_failed=True, error=str(exc))
    else:
        store_slots(data, result.ends, result.timezone)
        data.update(slots_failed=False, error="")
    await manager.switch_to(BreakScreens.end_time, show_mode=ShowMode.EDIT)


def _slot_clock(slot: dict[str, Any]) -> str:
    local = slot_local_start(slot)
    return f"{local.hour:02}:{local.minute:02}"


async def select_start_slot(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    slot = find_slot(manager.dialog_data, item)
    if slot is None:
        manager.dialog_data["error"] = t("bot.breaks.choose_from_list")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _apply_start_time(
        manager,
        callback.from_user.id,
        callback.message.chat.id,
        _slot_clock(slot),
        None,
    )


async def select_end_slot(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    slot = find_slot(manager.dialog_data, item)
    if slot is None:
        manager.dialog_data["error"] = t("bot.breaks.choose_from_list")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _apply_end_time(
        manager,
        callback.from_user.id,
        callback.message.chat.id,
        _slot_clock(slot),
        None,
    )


async def toggle_start_granularity(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    toggle_slot_step(manager.dialog_data)
    await _open_start_picker(manager, callback.from_user.id, callback.message.chat.id)


async def toggle_end_granularity(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    toggle_slot_step(manager.dialog_data)
    await _open_end_picker(manager, callback.from_user.id, callback.message.chat.id)


async def retry_start_slots(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    await _open_start_picker(manager, callback.from_user.id, callback.message.chat.id)


async def retry_end_slots(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    await _open_end_picker(manager, callback.from_user.id, callback.message.chat.id)


async def open_manual_start(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(BreakScreens.manual_start_time, show_mode=ShowMode.EDIT)


async def open_manual_end(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(BreakScreens.manual_end_time, show_mode=ShowMode.EDIT)


async def back_to_start_slots(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(BreakScreens.start_time, show_mode=ShowMode.EDIT)


async def back_to_end_slots(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(BreakScreens.end_time, show_mode=ShowMode.EDIT)


async def cutoff_date_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if message.from_user is None:
        raise ValueError("Break management requires a private chat")
    try:
        parsed = _parse_local_date(manager, value)
        if parsed.value < date.fromisoformat(manager.dialog_data["start_date"]):
            raise ValueError(t("bot.breaks.series_end_before_first"))
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    data = manager.dialog_data
    data.update(
        cutoff_date=parsed.value.isoformat(),
        cutoff_date_confirmation=(
            format_schedule_date_confirmation(parsed)
            if parsed.requires_confirmation
            else ""
        ),
        error="",
    )
    if parsed.requires_confirmation:
        await delete_accepted_date_message(message, manager)
        await manager.switch_to(
            BreakScreens.confirm_cutoff_date, show_mode=ShowMode.EDIT
        )
        return
    if await _resolve_cutoff_date(message.from_user.id, message.chat.id, manager):
        await delete_accepted_date_message(message, manager)


async def confirm_cutoff_date(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    await _resolve_cutoff_date(callback.from_user.id, callback.message.chat.id, manager)


async def choose_no_end(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    detail = _detail(manager) if data.get("form_action") == "edit" else None
    if detail is not None and detail.interval != 7:
        raise ValueError("Only weekly breaks can be open-ended.")
    data.update(
        interval_end=None,
        cutoff_date=None,
        cutoff_date_confirmation="",
        cutoff_invalid=False,
        error="",
    )
    _finish_field_edit(data)
    _invalidate_preview(data)
    await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)


async def _resolve_cutoff_date(
    sender_id: int, chat_id: int, manager: DialogManager
) -> bool:
    data = manager.dialog_data
    try:
        next_day = date.fromisoformat(data["cutoff_date"]) + timedelta(days=1)
        boundary = datetime.combine(next_day, time.min)
        resolution = await backend(manager).resolve_local_interval(
            sender_id,
            chat_id,
            boundary - timedelta(minutes=1),
            boundary,
        )
        cutoff = resolution.end.utc
        start = datetime.fromisoformat(data["resolution"]["start"]["utc"])
        if cutoff <= start:
            raise ValueError(t("bot.breaks.series_end_must_include_first"))
    except (BackendError, BackendUnavailable, OverflowError, ValueError) as exc:
        data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return False
    data.update(
        interval_end=cutoff.isoformat(),
        cutoff_invalid=False,
        error="",
    )
    _finish_field_edit(data)
    _invalidate_preview(data)
    await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)
    return True


async def begin_edit(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    data = manager.dialog_data
    try:
        detail = await backend(manager).read_management_detail(
            callback.from_user.id,
            callback.message.chat.id,
            _resource(manager),
            _detail(manager).id,
        )
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return

    timezone = data["viewer_timezone"]
    zone = ZoneInfo(timezone)
    local_start = detail.start.astimezone(zone)
    local_end = detail.end.astimezone(zone)
    resolution = LocalIntervalResolution.model_validate(
        {
            "timezone": timezone,
            "start": _resolved_instant(detail.start, local_start),
            "end": _resolved_instant(detail.end, local_end),
        }
    )
    cutoff_date = _inclusive_cutoff_date(detail.interval_end, timezone)
    data.update(
        detail=detail.model_dump(mode="json"),
        form_action="edit",
        start_date=local_start.date().isoformat(),
        start_time=f"{local_start.hour:02}:{local_start.minute:02}",
        end_time=f"{local_end.hour:02}:{local_end.minute:02}",
        start_seconds=local_start.second,
        end_seconds=local_end.second,
        end_day_offset=(local_end.date() - local_start.date()).days,
        resolution=resolution.model_dump(mode="json"),
        cutoff_date=cutoff_date,
        interval_end=detail.interval_end.isoformat()
        if detail.interval_end is not None
        else None,
        cutoff_invalid=False,
        pending_start_date=None,
        field_snapshot=None,
        field_edit=None,
        error="",
        notice="",
        preview=None,
        pending_payload=None,
        needs_reload=False,
        outcome_unknown=False,
        slots_failed=False,
    )
    reset_slot_step(data)
    clear_slots(data)
    await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)


def _resolved_instant(utc: datetime, local: datetime) -> dict[str, Any]:
    offset = local.strftime("%z")
    return {
        "local": local.isoformat(),
        "utc": utc.isoformat(),
        "utc_offset": f"{offset[:3]}:{offset[3:]}",
    }


def _review_text(manager: DialogManager) -> str:
    data = manager.dialog_data
    resolution = LocalIntervalResolution.model_validate(data["resolution"])
    action = t(
        "bot.breaks.action_edit"
        if data.get("form_action") == "edit"
        else "bot.breaks.action_create"
    )
    kind = t(
        "bot.breaks.kind_weekly"
        if _kind(manager) == "weekly"
        else "bot.breaks.kind_one_time"
    )
    interval = _format_interval(
        resolution.start.utc, resolution.end.utc, resolution.timezone
    )
    text = "\n".join(
        [
            t("bot.breaks.review_heading", action=action, kind=kind),
            t("bot.breaks.break_time_line", interval=interval),
            t("bot.breaks.timezone_line", timezone=resolution.timezone),
        ]
    )
    if _kind(manager) == "weekly":
        interval_end = data.get("interval_end")
        if interval_end is None:
            text += t("bot.breaks.no_end_date_line")
        else:
            inclusive_end = _inclusive_cutoff_date(
                interval_end, data["viewer_timezone"]
            )
            if inclusive_end is None:
                raise ValueError(t("bot.breaks.cutoff_unavailable_error"))
            text += t(
                "bot.breaks.last_date_line",
                date=_format_date(
                    date.fromisoformat(inclusive_end), data["viewer_timezone"]
                ),
            )
    if data.get("form_action") == "edit" and _kind(manager) == "weekly":
        detail = _detail(manager)
        if (
            resolution.start.utc != detail.start
            or resolution.end.utc != detail.end
            or (
                datetime.fromisoformat(data["interval_end"])
                if data.get("interval_end") is not None
                else None
            )
            != detail.interval_end
        ):
            text += t("bot.breaks.recurrence_changed_note")
    return text


async def review_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    try:
        review = _review_text(dialog_manager)
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        review = t("bot.breaks.review_unavailable", error=exc)
    blocked = bool(data.get("needs_reload") or data.get("outcome_unknown"))
    valid_resolution = data.get("resolution") is not None
    cutoff_invalid = bool(data.get("cutoff_invalid"))
    return {
        "review": escape(review),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "notice": escape(str(data.get("notice", ""))),
        "save_label": t(
            "bot.breaks.save_break_button"
            if data.get("form_action") == "create"
            else "bot.breaks.save_change_button"
        ),
        "can_submit": (
            valid_resolution
            and not cutoff_invalid
            and not blocked
            and not data.get("submitting")
        ),
        "can_edit": not blocked and not data.get("submitting"),
        "can_edit_cutoff": (
            not blocked and not data.get("submitting") and data.get("kind") == "weekly"
        ),
        "can_clear_cutoff": (
            data.get("kind") == "weekly"
            and (
                data.get("form_action") != "edit"
                or _detail(dialog_manager).interval == 7
            )
        ),
        "has_field_snapshot": isinstance(data.get("field_snapshot"), dict),
        "can_reload": blocked,
        "can_back_to_detail": data.get("form_action") == "edit",
    }


async def submit_review(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    data = manager.dialog_data
    if (
        data.get("submitting")
        or data.get("needs_reload")
        or data.get("outcome_unknown")
        or data.get("cutoff_invalid")
    ):
        return
    try:
        payload = _build_payload(manager)
    except (ValidationError, ValueError, OverflowError) as exc:
        data["error"] = t("bot.breaks.submit_failed", error=exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _send_write(callback, manager, payload, confirm_displacement=False)


def _build_payload(manager: DialogManager) -> BaseModel:
    data = manager.dialog_data
    detail = _detail(manager) if data.get("form_action") == "edit" else None
    resolution = LocalIntervalResolution.model_validate(data["resolution"])
    user_id = _teacher_id(manager)
    if _kind(manager) == "once":
        if detail is None:
            return EventCreatePayload(
                start=resolution.start.utc,
                end=resolution.end.utc,
                user_id=user_id,
                event_type="BREAK",
            )
        return EventUpdatePayload(
            start=resolution.start.utc,
            end=resolution.end.utc,
            user_id=user_id,
            event_type="BREAK",
        )
    interval = detail.interval if detail is not None else 7
    if interval is None:
        raise ValueError(t("bot.breaks.interval_unavailable_error"))
    if detail is None:
        return RecurrentEventCreatePayload(
            start=resolution.start.utc,
            end=resolution.end.utc,
            user_id=user_id,
            event_type="BREAK",
            interval=interval,
            interval_end=(
                datetime.fromisoformat(data["interval_end"])
                if data.get("interval_end") is not None
                else None
            ),
        )
    return RecurrentEventUpdatePayload(
        start=resolution.start.utc,
        end=resolution.end.utc,
        user_id=user_id,
        event_type="BREAK",
        interval=interval,
        interval_end=(
            datetime.fromisoformat(data["interval_end"])
            if data.get("interval_end") is not None
            else None
        ),
    )


def _response_model(manager: DialogManager) -> type[BaseModel]:
    if _kind(manager) == "once":
        return EventWriteResult
    return RecurrentEventWriteResult


async def _send_write(
    callback: CallbackQuery,
    manager: DialogManager,
    payload: BaseModel,
    *,
    confirm_displacement: bool,
    displacement_token: str | None = None,
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    data = manager.dialog_data
    if data.get("submitting"):
        return
    is_edit = data.get("form_action") == "edit"
    detail = _detail(manager) if is_edit else None
    resource = _resource(manager)
    data.update(submitting=True, error="", notice="")
    try:
        await backend(manager).write_management_event(
            "PUT" if is_edit else "POST",
            resource,
            callback.from_user.id,
            callback.message.chat.id,
            payload,
            _response_model(manager),
            event_id=detail.id if detail is not None else None,
            revision=detail.revision if detail is not None else None,
            confirm_displacement=confirm_displacement,
            displacement_token=displacement_token,
        )
    except BackendError as exc:
        data["submitting"] = False
        if exc.displacement_preview is not None:
            _store_preview(data, payload, exc.displacement_preview)
            await manager.switch_to(BreakScreens.displacement, show_mode=ShowMode.EDIT)
            return
        data.update(
            error=str(exc),
            needs_reload=exc.code == "stale_event_revision",
            operation="update"
            if is_edit and exc.code == "stale_event_revision"
            else None,
            preview=None,
        )
        await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)
        return
    except BackendOutcomeUnknown as exc:
        data.update(
            submitting=False,
            outcome_unknown=True,
            needs_reload=True,
            operation="update" if is_edit else "create",
            error="",
            warning=str(exc),
            notice="",
            preview=None,
        )
        await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)
        return
    except BackendUnavailable as exc:
        data.update(submitting=False, error=str(exc), preview=None)
        await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)
        return
    except (ValidationError, ValueError, OverflowError) as exc:
        data.update(submitting=False, error=str(exc), preview=None)
        await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)
        return

    data.update(
        submitting=False,
        outcome_unknown=False,
        needs_reload=False,
        operation=None,
        preview=None,
        notice=t(
            "bot.breaks.updated_notice" if is_edit else "bot.breaks.created_notice"
        ),
        error="",
    )
    if is_edit:
        resolution = LocalIntervalResolution.model_validate(data["resolution"])
        await _return_to_schedule(
            callback, manager, _viewer_day(manager, resolution.start.utc)
        )
    else:
        await _load_page(callback, manager, int(data["skip"]))


async def _return_to_schedule(
    callback: CallbackQuery, manager: DialogManager, day: date
) -> None:
    await manager.done(show_mode=ShowMode.EDIT)
    await open_schedule_week(callback, manager, day)


def _viewer_day(manager: DialogManager, value: datetime) -> date:
    return value.astimezone(ZoneInfo(manager.dialog_data["viewer_timezone"])).date()


def _store_preview(
    data: dict[str, Any],
    payload: BaseModel,
    preview: BreakDisplacementPreview,
) -> None:
    data.update(
        preview=preview.model_dump(mode="json"),
        pending_payload=payload.model_dump(mode="json"),
        preview_skip=0,
        error="",
        notice="",
        needs_reload=False,
        outcome_unknown=False,
    )


async def previous_preview(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["preview_skip"] = max(
        0, int(manager.dialog_data.get("preview_skip", 0)) - DISPLACEMENT_PAGE_SIZE
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def next_preview(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    preview = BreakDisplacementPreview.model_validate(manager.dialog_data["preview"])
    skip = int(manager.dialog_data.get("preview_skip", 0))
    if skip + DISPLACEMENT_PAGE_SIZE < len(preview.affected_occurrences):
        manager.dialog_data["preview_skip"] = skip + DISPLACEMENT_PAGE_SIZE
    await manager.show(show_mode=ShowMode.EDIT)


def _occurrence_label(occurrence: DisplacedOccurrence, timezone: str) -> str:
    kind = t(
        "bot.breaks.kind_one_time_lesson"
        if occurrence.source_kind == "event"
        else "bot.breaks.kind_weekly_lesson"
    )
    label = f"{kind} · {_format_interval(occurrence.start, occurrence.end, timezone)}"
    if occurrence.automatic_break is not None:
        label += t(
            "bot.breaks.auto_break_line",
            duration=format_duration(occurrence.automatic_break.duration_minutes),
            interval=_format_interval(
                occurrence.automatic_break.start,
                occurrence.automatic_break.end,
                timezone,
            ),
        )
    return label


async def displacement_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    preview = BreakDisplacementPreview.model_validate(data["preview"])
    skip = int(data.get("preview_skip", 0))
    items = preview.affected_occurrences[skip : skip + DISPLACEMENT_PAGE_SIZE]
    total = len(preview.affected_occurrences)
    warning = t("bot.breaks.displacement_warning")
    return {
        "affected": "\n".join(
            escape(_occurrence_label(item, data["viewer_timezone"])) for item in items
        ),
        "timezone": escape(data["viewer_timezone"]),
        "has_previous": skip > 0,
        "has_next": skip + len(items) < total,
        "warning": warning,
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "can_confirm": not data.get("submitting"),
    }


async def confirm_displacement(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    if data.get("submitting") or data.get("outcome_unknown"):
        return
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    preview = BreakDisplacementPreview.model_validate(data["preview"])
    payload_type: type[BaseModel]
    if _kind(manager) == "once":
        payload_type = (
            EventUpdatePayload
            if data.get("form_action") == "edit"
            else EventCreatePayload
        )
    else:
        payload_type = (
            RecurrentEventUpdatePayload
            if data.get("form_action") == "edit"
            else RecurrentEventCreatePayload
        )
    try:
        payload = payload_type.model_validate(data["pending_payload"])
    except ValidationError as exc:
        operation = "update" if data.get("form_action") == "edit" else "create"
        data.update(error=str(exc), needs_reload=True, operation=operation)
        await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)
        return
    await _send_write(
        callback,
        manager,
        payload,
        confirm_displacement=True,
        displacement_token=preview.confirmation_token,
    )


async def cancel_displacement(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(
        preview=None,
        pending_payload=None,
        preview_skip=0,
        error="",
        notice=t("bot.breaks.no_changes_notice"),
    )
    await manager.switch_to(BreakScreens.review, show_mode=ShowMode.EDIT)


async def delete_break(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    data = manager.dialog_data
    if (
        data.get("submitting")
        or data.get("needs_reload")
        or data.get("outcome_unknown")
    ):
        return
    detail = _detail(manager)
    data.update(submitting=True, error="", notice="")
    try:
        await backend(manager).delete_management_event(
            _resource(manager),
            detail.id,
            callback.from_user.id,
            callback.message.chat.id,
            revision=detail.revision,
        )
    except BackendOutcomeUnknown as exc:
        data.update(
            submitting=False,
            outcome_unknown=True,
            needs_reload=True,
            operation="delete",
            error="",
            warning=str(exc),
            notice="",
        )
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except (BackendError, BackendUnavailable) as exc:
        data.update(
            submitting=False,
            needs_reload=isinstance(exc, BackendError)
            and exc.code == "stale_event_revision",
            operation=(
                "delete"
                if isinstance(exc, BackendError) and exc.code == "stale_event_revision"
                else None
            ),
            error=str(exc),
        )
        await manager.show(show_mode=ShowMode.EDIT)
        return

    data.update(submitting=False, operation=None, preview=None, error="")
    data["notice"] = t("bot.breaks.deleted_notice")
    await _load_page(callback, manager, int(data["skip"]))


async def reload_state(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Break management requires a private chat")
    data = manager.dialog_data
    operation = data.get("operation")
    if operation == "create":
        data.update(outcome_unknown=False, needs_reload=False, preview=None)
        await _load_page(callback, manager, int(data["skip"]))
        manager.dialog_data["warning"] = t("bot.breaks.list_reloaded_warning")
        return
    detail = _detail(manager)
    try:
        refreshed = await backend(manager).read_management_detail(
            callback.from_user.id,
            callback.message.chat.id,
            _resource(manager),
            detail.id,
        )
    except BackendError as exc:
        if operation == "delete" and exc.status in {404, 422}:
            await _load_page(callback, manager, int(data["skip"]))
            manager.dialog_data.update(
                outcome_unknown=False,
                needs_reload=False,
                notice="",
                warning=t("bot.breaks.no_longer_available_warning"),
                error="",
                operation=None,
            )
            return
        data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except BackendUnavailable as exc:
        data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    data.update(
        detail=refreshed.model_dump(mode="json"),
        needs_reload=False,
        outcome_unknown=False,
        operation=None,
        preview=None,
        error="",
        warning=t("bot.breaks.details_reloaded_warning"),
        notice="",
    )
    await manager.switch_to(BreakScreens.detail, show_mode=ShowMode.EDIT)

    await manager.switch_to(BreakScreens.detail, show_mode=ShowMode.EDIT)


async def back_to_detail(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(error="", notice="")
    await manager.switch_to(BreakScreens.detail, show_mode=ShowMode.EDIT)


async def back_to_list(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(callback, manager, int(manager.dialog_data["skip"]))


async def return_home(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.done(show_mode=ShowMode.EDIT)


async def detail_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    detail = EventManagementDetail.model_validate(data["detail"])
    timezone = data["viewer_timezone"]
    title = t(
        "bot.breaks.recurring_title"
        if detail.is_recurrent
        else "bot.breaks.one_time_title"
    )
    interval = _format_interval(detail.start, detail.end, timezone)
    text = f"{title}\n{t('bot.breaks.break_time_line', interval=interval)}"
    if detail.is_recurrent:
        assert detail.interval is not None
        text += plural("bot.breaks.repeats_every", detail.interval)
        if detail.interval_end is None:
            text += t("bot.breaks.no_end_date_line")
        else:
            last_day = detail.interval_end.astimezone(
                ZoneInfo(timezone)
            ).date() - timedelta(days=1)
            text += t(
                "bot.breaks.last_date_line", date=_format_date(last_day, timezone)
            )
    text += f"\n{t('bot.breaks.timezone_line', timezone=timezone)}"
    blocked = bool(data.get("needs_reload") or data.get("outcome_unknown"))
    return {
        "detail_text": escape(text),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "notice": escape(str(data.get("notice", ""))),
        "can_manage": not blocked,
        "can_reload": blocked,
    }


async def list_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    items = [EventManagementItem.model_validate(item) for item in data.get("items", [])]
    skip = int(data.get("skip", 0))
    total = int(data.get("total", 0))
    return {
        "title": t("bot.breaks.list_title"),
        "timezone": escape(data["viewer_timezone"]),
        "breaks": [
            (_break_label(item, data["viewer_timezone"]), str(item.id))
            for item in items
        ],
        "empty_state": t("bot.breaks.empty_list") if total == 0 else "",
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "notice": escape(str(data.get("notice", ""))),
        "has_previous": skip > 0,
        "has_next": skip + len(items) < total,
    }


async def management_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    result = await list_data(dialog_manager)
    result.update(
        start_date_confirmation=escape(str(data.get("start_date_confirmation", ""))),
        cutoff_date_confirmation=escape(str(data.get("cutoff_date_confirmation", ""))),
        viewer_timezone=data["viewer_timezone"],
        has_field_snapshot=isinstance(data.get("field_snapshot"), dict),
        can_change_date=bool(data.get("start_date")),
        can_clear_cutoff=(
            data.get("kind") == "weekly"
            and (
                data.get("form_action") != "edit"
                or _detail(dialog_manager).interval == 7
            )
        ),
    )
    if data.get("detail") is not None:
        result.update(await detail_data(dialog_manager))
    result.update(await review_data(dialog_manager))
    result.update(_slot_view(data))
    return result


def _slot_view(data: dict[str, Any]) -> dict[str, Any]:
    start_date = data.get("start_date")
    failed = bool(data.get("slots_failed"))
    has_slots = bool(data.get("slot_options"))
    retry_prompt = t("bot.breaks.retry_prompt")
    if failed:
        start_prompt = end_prompt = retry_prompt
    else:
        start_prompt = (
            t("bot.breaks.start_time_prompt")
            if has_slots
            else (
                t(
                    "bot.breaks.no_free_times_prompt",
                    date=_format_date(
                        date.fromisoformat(start_date), data["viewer_timezone"]
                    ),
                )
                if start_date
                else ""
            )
        )
        end_prompt = (
            t("bot.breaks.end_time_prompt")
            if has_slots
            else t("bot.breaks.no_end_time_prompt")
        )
    return {
        **slot_picker_data(data),
        "slots_failed": failed,
        "start_slot_prompt": start_prompt,
        "end_slot_prompt": end_prompt,
    }


async def break_error(
    _message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    error: ValueError,
) -> None:
    manager.dialog_data["error"] = str(error)
    manager.show_mode = ShowMode.EDIT


def build_break_dialog() -> Dialog:
    return Dialog(
        Window(
            Format(
                template(
                    "bot.breaks.events_window",
                    "feedback",
                    "title",
                    "empty_state",
                    "notice",
                    "timezone",
                )
            ),
            Button(
                Const(t("bot.breaks.add_button")), id="add", on_click=open_add_break
            ),
            Column(
                Select(
                    Format("{item[0]}"),
                    id="break",
                    item_id_getter=lambda item: item[1],
                    items="breaks",
                    on_click=select_break,
                )
            ),
            Row(
                Button(
                    Const(t("bot.breaks.previous_button")),
                    id="previous",
                    on_click=previous_events,
                    when="has_previous",
                ),
                Button(
                    Const(t("bot.breaks.next_button")),
                    id="next",
                    on_click=next_events,
                    when="has_next",
                ),
            ),
            Button(Const(t("bot.breaks.home_button")), id="home", on_click=return_home),
            state=BreakScreens.events,
        ),
        Window(
            Const(t("bot.breaks.add_kind_window")),
            Button(
                Const(t("bot.breaks.once_button")), id="once", on_click=choose_one_time
            ),
            Button(
                Const(t("bot.breaks.weekly_button")),
                id="weekly",
                on_click=choose_weekly,
            ),
            Button(Const(t("bot.common.back")), id="back", on_click=back_to_list),
            state=BreakScreens.add_kind,
        ),
        Window(
            Format(
                template(
                    "bot.breaks.detail_window", "feedback", "detail_text", "notice"
                )
            ),
            Button(
                Const(t("bot.breaks.edit_button")),
                id="edit",
                on_click=begin_edit,
                when="can_manage",
            ),
            Button(
                Const(t("bot.breaks.delete_button")),
                id="delete",
                on_click=delete_break,
                when="can_manage",
            ),
            Button(
                Const(t("bot.breaks.reload_button")),
                id="reload",
                on_click=reload_state,
                when="can_reload",
            ),
            Button(
                Const(t("bot.breaks.list_button")), id="list", on_click=back_to_list
            ),
            state=BreakScreens.detail,
        ),
        Window(
            Format(template("bot.breaks.weekday_window", "feedback")),
            Column(
                Select(
                    Format("{item[0]}"),
                    id="weekday",
                    item_id_getter=lambda item: item[1],
                    items=WEEKDAY_CHOICES,
                    on_click=select_weekday,
                )
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.weekday,
        ),
        Window(
            Format(template("bot.breaks.start_date_window", "feedback")),
            TextInput("start_date", on_success=start_date_input, on_error=break_error),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.start_date,
        ),
        Window(
            Format(
                template(
                    "bot.breaks.confirm_start_date_window",
                    "feedback",
                    "start_date_confirmation",
                )
            ),
            Button(
                Const(t("bot.breaks.confirm_date_button")),
                id="confirm",
                on_click=confirm_start_date,
            ),
            Button(
                Const(t("bot.breaks.change_date_button")),
                id="change",
                on_click=change_start_date,
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.confirm_start_date,
        ),
        Window(
            Format(
                template(
                    "bot.breaks.start_time_window",
                    "feedback",
                    "start_slot_prompt",
                    "viewer_timezone",
                )
            ),
            *slot_picker_widgets(
                on_select=select_start_slot, on_toggle_step=toggle_start_granularity
            ),
            Button(
                Const(t("bot.breaks.retry_button")),
                id="retry",
                on_click=retry_start_slots,
                when="slots_failed",
            ),
            Button(
                Const(t("bot.breaks.manual_time_button")),
                id="manual",
                on_click=open_manual_start,
            ),
            Button(
                Const(t("bot.breaks.change_date_button")),
                id="date",
                on_click=change_start_date,
                when="can_change_date",
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.start_time,
        ),
        Window(
            Format(
                template(
                    "bot.breaks.manual_start_window", "feedback", "viewer_timezone"
                )
            ),
            TextInput("start_time", on_success=start_time_input, on_error=break_error),
            Button(
                Const(t("bot.breaks.back_to_times_button")),
                id="slots",
                on_click=back_to_start_slots,
            ),
            Button(
                Const(t("bot.breaks.change_date_button")),
                id="date",
                on_click=change_start_date,
                when="can_change_date",
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.manual_start_time,
        ),
        Window(
            Format(
                template(
                    "bot.breaks.end_time_window",
                    "feedback",
                    "notice",
                    "end_slot_prompt",
                    "viewer_timezone",
                )
            ),
            *slot_picker_widgets(
                on_select=select_end_slot, on_toggle_step=toggle_end_granularity
            ),
            Button(
                Const(t("bot.breaks.retry_button")),
                id="retry",
                on_click=retry_end_slots,
                when="slots_failed",
            ),
            Button(
                Const(t("bot.breaks.manual_time_button")),
                id="manual",
                on_click=open_manual_end,
            ),
            Button(
                Const(t("bot.breaks.change_start_time_button")),
                id="start",
                on_click=change_start_time,
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.end_time,
        ),
        Window(
            Format(
                template(
                    "bot.breaks.manual_end_window",
                    "feedback",
                    "notice",
                    "viewer_timezone",
                )
            ),
            TextInput("end_time", on_success=end_time_input, on_error=break_error),
            Button(
                Const(t("bot.breaks.back_to_times_button")),
                id="slots",
                on_click=back_to_end_slots,
            ),
            Button(
                Const(t("bot.breaks.change_start_time_button")),
                id="start",
                on_click=change_start_time,
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.manual_end_time,
        ),
        Window(
            Format(template("bot.breaks.cutoff_date_window", "feedback")),
            TextInput(
                "cutoff_date", on_success=cutoff_date_input, on_error=break_error
            ),
            Button(
                Const(t("bot.breaks.no_end_button")),
                id="no_end",
                on_click=choose_no_end,
                when="can_clear_cutoff",
            ),
            Button(
                Const(t("bot.breaks.change_break_time_button")),
                id="time",
                on_click=change_start_time,
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.cutoff_date,
        ),
        Window(
            Format(
                template(
                    "bot.breaks.confirm_cutoff_window",
                    "feedback",
                    "cutoff_date_confirmation",
                )
            ),
            Button(
                Const(t("bot.breaks.confirm_date_button")),
                id="confirm",
                on_click=confirm_cutoff_date,
            ),
            Button(
                Const(t("bot.breaks.change_date_button")),
                id="change",
                on_click=change_cutoff_date,
            ),
            Button(
                Const(t("bot.breaks.no_end_button")),
                id="no_end",
                on_click=choose_no_end,
                when="can_clear_cutoff",
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=back_from_field_edit,
                when="has_field_snapshot",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.confirm_cutoff_date,
        ),
        Window(
            Format(
                template("bot.breaks.review_window", "feedback", "review", "notice")
            ),
            Button(
                Format("{save_label}"),
                id="submit",
                on_click=submit_review,
                when="can_submit",
            ),
            Button(
                Const(t("bot.breaks.reload_short_button")),
                id="reload",
                on_click=reload_state,
                when="can_reload",
            ),
            Group(
                Button(
                    Const(t("bot.breaks.change_date_button")),
                    id="change_date",
                    on_click=edit_start_date,
                    when="can_edit",
                ),
                Button(
                    Const(t("bot.breaks.change_start_button")),
                    id="change_start",
                    on_click=edit_start_time,
                    when="can_edit",
                ),
                Button(
                    Const(t("bot.breaks.change_end_button")),
                    id="change_end",
                    on_click=edit_end_time,
                    when="can_edit",
                ),
                Button(
                    Const(t("bot.breaks.change_series_end_button")),
                    id="change_cutoff",
                    on_click=edit_cutoff_date,
                    when="can_edit_cutoff",
                ),
                width=2,
            ),
            Button(
                Const(t("bot.breaks.back_to_event_button")),
                id="detail",
                on_click=back_to_detail,
                when="can_back_to_detail",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_list),
            state=BreakScreens.review,
        ),
        Window(
            Format(
                template(
                    "bot.breaks.displacement_window",
                    "feedback",
                    "affected",
                    "warning",
                    "timezone",
                )
            ),
            Row(
                Button(
                    Const(t("bot.breaks.previous_button")),
                    id="previous",
                    on_click=previous_preview,
                    when="has_previous",
                ),
                Button(
                    Const(t("bot.breaks.next_button")),
                    id="next",
                    on_click=next_preview,
                    when="has_next",
                ),
            ),
            Button(
                Const(t("bot.breaks.confirm_displace_button")),
                id="confirm",
                on_click=confirm_displacement,
                when="can_confirm",
            ),
            Button(
                Const(t("bot.breaks.cancel_displace_button")),
                id="cancel",
                on_click=cancel_displacement,
            ),
            state=BreakScreens.displacement,
            getter=displacement_data,
        ),
        getter=management_data,
        on_start=break_started,
    )
