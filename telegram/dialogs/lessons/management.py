from datetime import date, datetime, time, timedelta
from html import escape
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram_dialog import Dialog, DialogManager, ShowMode, StartMode, Window
from aiogram_dialog.widgets.input import ManagedTextInput, TextInput
from aiogram_dialog.widgets.kbd import Button, Column, Row, Select
from aiogram_dialog.widgets.text import Const, Format
from pydantic import ValidationError

from i18n import t, template
from telegram.api import (
    BackendError,
    BackendOutcomeUnknown,
    BackendUnavailable,
    EventManagementDetail,
    EventManagementItem,
    EventUpdatePayload,
    EventWriteResult,
    ManagementResource,
    RecurrentEventUpdatePayload,
    RecurrentEventWriteResult,
    RecurrentOccurrenceCancelPayload,
    RecurrentOccurrenceMovePayload,
    SessionView,
)
from telegram.api.messages import student_safe_error
from telegram.dialogs.schedule.dialog import open_schedule_week
from telegram.shared.access import backend
from telegram.shared.date_cleanup import (
    delete_accepted_date_message,
    delete_accepted_input_message,
)
from telegram.shared.feedback import feedback_block
from telegram.shared.inputs import (
    combine_schedule_date_time,
    format_duration,
    format_human_date,
    format_human_datetime_in_timezone,
    format_local_interval_in_timezone,
    format_schedule_date_confirmation,
    format_weekday_times_in_timezone,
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

MANAGEMENT_PAGE_SIZE = 20
EventKind = Literal["once", "weekly"]
ManagementAction = Literal["inspect", "edit", "cutoff", "move"]


class LessonManagementScreens(StatesGroup):
    events = State()
    detail = State()
    date = State()
    confirm_date = State()
    time = State()
    slots = State()
    review = State()
    confirm = State()


async def open_event_management(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    view = SessionView.model_validate(manager.dialog_data["view"])
    if view.account.role not in {"TEACHER", "STUDENT"}:
        raise ValueError("This account cannot manage lessons")
    data: dict[str, Any] = {
        "view": view.model_dump(mode="json"),
        "viewer_timezone": view.account.timezone,
        "kind": None,
        "skip": 0,
        "cancel_skip": 0,
        "items": [],
        "total": 0,
        "detail": None,
        "error": "",
        "warning": "",
        "notice": "",
        "needs_reload": False,
        "outcome_unknown": False,
        "operation": None,
        "slot_options": [],
        "slot_skip": 0,
        "slots_failed": False,
    }
    reset_slot_step(data)
    try:
        page = await backend(manager).read_unified_management_page(
            callback.from_user.id,
            callback.message.chat.id,
            "lessons",
            limit=MANAGEMENT_PAGE_SIZE,
        )
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
    else:
        data.update(
            items=[item.model_dump(mode="json") for item in page.items],
            total=page.total,
        )
    await manager.start(
        LessonManagementScreens.events,
        data=data,
        mode=StartMode.NORMAL,
        show_mode=ShowMode.EDIT,
    )


async def management_started(start_data: Any, manager: DialogManager) -> None:
    manager.dialog_data.clear()
    manager.dialog_data.update(start_data)


def _kind(manager: DialogManager) -> EventKind:
    value = manager.dialog_data.get("kind")
    if value == "once":
        return "once"
    if value == "weekly":
        return "weekly"
    raise ValueError("Lesson type is missing")


def _resource(manager: DialogManager) -> ManagementResource:
    return "lessons" if _kind(manager) == "once" else "recurrent-lessons"


def _detail(manager: DialogManager) -> EventManagementDetail:
    return EventManagementDetail.model_validate(manager.dialog_data["detail"])


async def _load_page(
    callback: CallbackQuery, manager: DialogManager, skip: int
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    data = manager.dialog_data
    try:
        page = await backend(manager).read_unified_management_page(
            callback.from_user.id,
            callback.message.chat.id,
            "lessons",
            skip=skip,
            limit=MANAGEMENT_PAGE_SIZE,
        )
        if page.total > 0 and skip >= page.total:
            skip = (page.total - 1) // MANAGEMENT_PAGE_SIZE * MANAGEMENT_PAGE_SIZE
            page = await backend(manager).read_unified_management_page(
                callback.from_user.id,
                callback.message.chat.id,
                "lessons",
                skip=skip,
                limit=MANAGEMENT_PAGE_SIZE,
            )
    except (BackendError, BackendUnavailable) as exc:
        data.update(skip=skip, items=[], total=0, error=str(exc))
    else:
        data.update(
            skip=skip,
            items=[item.model_dump(mode="json") for item in page.items],
            total=page.total,
            error="",
            warning="",
        )
    await manager.switch_to(LessonManagementScreens.events, show_mode=ShowMode.EDIT)


async def previous_events(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(
        callback,
        manager,
        max(0, int(manager.dialog_data["skip"]) - MANAGEMENT_PAGE_SIZE),
    )


async def next_events(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(
        callback,
        manager,
        int(manager.dialog_data["skip"]) + MANAGEMENT_PAGE_SIZE,
    )


async def select_managed_lesson(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    selected = next(
        (
            entry
            for entry in manager.dialog_data.get("items", [])
            if str(entry["id"]) == item
        ),
        None,
    )
    if selected is None:
        manager.dialog_data["error"] = t("bot.lessons.reload_list_select")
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
        cancel_skip=0,
        notice="",
        error="",
        needs_reload=False,
        outcome_unknown=False,
        operation=None,
    )
    await manager.switch_to(LessonManagementScreens.detail, show_mode=ShowMode.EDIT)


def _format_datetime(value: datetime, timezone: str) -> str:
    return format_human_datetime_in_timezone(
        value,
        timezone,
        reference_date=datetime.now(ZoneInfo(timezone)).date(),
    )


def _format_list_datetime(value: datetime, timezone: str) -> str:
    return format_human_datetime_in_timezone(
        value,
        timezone,
        reference_date=datetime.now(ZoneInfo(timezone)).date(),
        short_month=True,
    )


def _format_interval(start: datetime, end: datetime, timezone: str) -> str:
    return format_local_interval_in_timezone(
        start,
        end,
        timezone,
        reference_date=datetime.now(ZoneInfo(timezone)).date(),
    )


def _format_date(value: date, timezone: str) -> str:
    return format_human_date(
        value, reference_date=datetime.now(ZoneInfo(timezone)).date()
    )


def _shows_breaks(data: dict[str, Any]) -> bool:
    """Automatic breaks are a teacher setting and stay hidden from students."""
    return SessionView.model_validate(data["view"]).account.role == "TEACHER"


def _automatic_break_text(
    minutes: int,
    *,
    relation: str,
) -> str:
    if minutes == 0:
        return t("bot.lessons.auto_break_none", relation=relation)
    return t(
        "bot.lessons.auto_break_set",
        relation=relation,
        duration=format_duration(minutes),
    )


def _list_label(
    item: EventManagementItem,
    timezone: str,
    *,
    teacher_id: UUID | None = None,
    is_student: bool = False,
) -> str:
    recurrence = (
        t("bot.lessons.recurrence_weekly")
        if item.is_recurrent
        else t("bot.lessons.recurrence_one_time")
    )
    occurrence_start = item.next_occurrence_start or item.start
    if item.is_recurrent:
        when = format_weekday_times_in_timezone(occurrence_start, timezone)
    else:
        when = _format_list_datetime(occurrence_start, timezone)
    if is_student:
        label = f"{recurrence} · {when}"
    else:
        subject = (
            t("bot.lessons.lesson_label")
            if teacher_id == item.user_id
            else item.subject_label
        )
        label = f"{recurrence} · {subject} · {when}"
    if item.visibility_status == "hidden_by_vacation":
        label += t("bot.lessons.hidden_by_vacation_label")
    return label


async def event_list_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    items: list[EventManagementItem] = [
        EventManagementItem.model_validate(item) for item in data.get("items", [])
    ]
    skip = int(data.get("skip", 0))
    total = int(data.get("total", 0))
    account = SessionView.model_validate(data["view"]).account
    teacher_id = account.id if account.role == "TEACHER" else None
    is_student = account.role == "STUDENT"
    return {
        "title": t("bot.lessons.list_title"),
        "events": [
            (
                _list_label(
                    item,
                    data["viewer_timezone"],
                    teacher_id=teacher_id,
                    is_student=is_student,
                ),
                str(item.id),
            )
            for item in items
        ],
        "empty_state": t("bot.lessons.empty_list") if total == 0 else "",
        "timezone": escape(data["viewer_timezone"]),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "notice": escape(str(data.get("notice", ""))),
        "has_previous": skip > 0,
        "has_next": skip + len(items) < total,
    }


def _format_detail(
    detail: EventManagementDetail, timezone: str, *, show_breaks: bool
) -> str:
    first_lesson = _format_interval(detail.start, detail.end, timezone)
    text = (
        f"{detail.subject_label}\n"
        f"{t('bot.lessons.first_lesson_label', interval=first_lesson)}"
    )
    if detail.is_recurrent:
        assert detail.interval is not None
        recurrence_timezone = detail.recurrence_timezone or "UTC"
        inclusive_end = (
            detail.interval_end.astimezone(ZoneInfo(timezone)).date()
            - timedelta(days=1)
            if detail.interval_end is not None
            else None
        )
        recurrence_timezone_note = (
            t(
                "bot.lessons.detail_recurrence_timezone",
                recurrence_timezone=recurrence_timezone,
            )
            if recurrence_timezone != timezone
            else ""
        )
        series_end = (
            _format_date(inclusive_end, timezone)
            if inclusive_end
            else t("bot.lessons.no_end_label")
        )
        text += t(
            "bot.lessons.detail_weekly",
            interval=detail.interval,
            series_end=series_end,
            cancelled=detail.cancelled_occurrences,
            recurrence_timezone_note=recurrence_timezone_note,
        )
        if show_breaks and detail.event_type == "LESSON":
            text += "\n" + _automatic_break_text(
                detail.post_break_minutes,
                relation=t("bot.lessons.relation_each_lesson"),
            )
        if detail.cancels:
            text += "\n" + t("bot.lessons.detail_select_cancelled")
    else:
        if show_breaks and detail.event_type == "LESSON":
            text += "\n" + _automatic_break_text(
                detail.post_break_minutes,
                relation=t("bot.lessons.relation_this_lesson"),
            )
        if detail.visibility_status == "hidden_by_vacation":
            text += "\n" + t("bot.lessons.detail_hidden_by_vacation")
    if detail.inspected_occurrence is not None:
        occurrence = detail.inspected_occurrence
        status = {
            "visible": t("bot.lessons.status_visible"),
            "hidden_by_vacation": t("bot.lessons.status_hidden_by_vacation"),
            "cancelled": t("bot.lessons.status_cancelled"),
        }[occurrence.status]
        text += t(
            "bot.lessons.detail_selected_occurrence",
            interval=_format_interval(occurrence.start, occurrence.end, timezone),
            status=status,
        )
        if show_breaks and detail.event_type == "LESSON":
            if occurrence.status == "cancelled":
                text += "\n" + t("bot.lessons.auto_break_cancelled_occurrence")
            else:
                text += "\n" + _automatic_break_text(
                    detail.post_break_minutes,
                    relation=t("bot.lessons.relation_this_occurrence"),
                )
    text += "\n" + t("bot.lessons.detail_timezone", timezone=timezone)
    return text


async def detail_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    detail = EventManagementDetail.model_validate(data["detail"])
    cancel_skip = int(data.get("cancel_skip", 0))
    cancellation_items = [
        (
            t(
                "bot.lessons.cancelled_item",
                when=_format_datetime(item.start, data["viewer_timezone"]),
            ),
            item.start.isoformat(),
        )
        for item in detail.cancels[cancel_skip : cancel_skip + 10]
    ]
    blocked = bool(data.get("needs_reload") or data.get("outcome_unknown"))
    return {
        "detail_text": escape(
            _format_detail(
                detail, data["viewer_timezone"], show_breaks=_shows_breaks(data)
            )
        ),
        "cancellation_items": cancellation_items,
        "notice": escape(str(data.get("notice", ""))),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "is_recurrent": detail.is_recurrent,
        "can_edit_cutoff": (
            detail.is_recurrent and detail.event_type == "LESSON" and not blocked
        ),
        "has_occurrence": detail.inspected_occurrence is not None,
        "can_manage_occurrence": (
            detail.inspected_occurrence is not None
            and detail.inspected_occurrence.status != "cancelled"
            and not blocked
        ),
        "can_manage_event": not blocked,
        "can_reload": blocked,
        "has_cancellations": bool(cancellation_items),
        "has_previous_cancellations": cancel_skip > 0,
        "has_next_cancellations": cancel_skip + len(cancellation_items)
        < len(detail.cancels),
    }


async def begin_inspect_occurrence(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _begin_date(manager, "inspect", t("bot.lessons.prompt_occurrence_date"))


async def inspect_cancelled_occurrence(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    detail = _detail(manager)
    cancel_skip = int(manager.dialog_data.get("cancel_skip", 0))
    starts = {
        cancel.start.isoformat()
        for cancel in detail.cancels[cancel_skip : cancel_skip + 10]
    }
    if item not in starts:
        manager.dialog_data["error"] = t(
            "bot.lessons.reload_series_select_cancellation"
        )
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _reload_detail(
        callback, manager, occurrence_start=datetime.fromisoformat(item)
    )


async def clear_inspected_occurrence(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    detail = _detail(manager)
    data["detail"] = detail.model_copy(
        update={"inspected_occurrence": None}
    ).model_dump(mode="json")
    data.update(notice="", error="")
    await manager.show(show_mode=ShowMode.EDIT)


async def previous_cancellations(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["cancel_skip"] = max(
        0, int(manager.dialog_data.get("cancel_skip", 0)) - 10
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def next_cancellations(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["cancel_skip"] = (
        int(manager.dialog_data.get("cancel_skip", 0)) + 10
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def begin_edit(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    detail = _detail(manager)
    if detail.inspected_occurrence is not None:
        manager.dialog_data["detail"] = detail.model_copy(
            update={"inspected_occurrence": None}
        ).model_dump(mode="json")
    await _begin_date(manager, "edit", t("bot.lessons.prompt_new_lesson_date"))


async def _begin_date(
    manager: DialogManager, action: ManagementAction, prompt: str
) -> None:
    manager.dialog_data.update(
        date_action=action,
        date_prompt=t("bot.lessons.date_prompt", prompt=prompt),
        date_value=None,
        resolution=None,
        error="",
        notice="",
    )
    await manager.switch_to(LessonManagementScreens.date, show_mode=ShowMode.EDIT)


async def date_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if message.from_user is None:
        raise ValueError("Event management requires a private chat")
    try:
        timezone = ZoneInfo(manager.dialog_data["viewer_timezone"])
        parsed = parse_schedule_date(value, datetime.now(timezone).date())
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data["date_value"] = parsed.value.isoformat()
    manager.dialog_data["date_confirmation"] = (
        format_schedule_date_confirmation(parsed)
        if parsed.requires_confirmation
        else ""
    )
    if parsed.requires_confirmation:
        await delete_accepted_date_message(message, manager)
        await manager.switch_to(
            LessonManagementScreens.confirm_date, show_mode=ShowMode.EDIT
        )
        return
    if await _continue_date(message.from_user.id, message.chat.id, manager):
        if not await delete_accepted_date_message(message, manager):
            await manager.show(show_mode=ShowMode.EDIT)


async def confirm_date(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    await _continue_date(callback.from_user.id, callback.message.chat.id, manager)


async def change_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(date_value=None, date_confirmation="", error="")
    await manager.switch_to(LessonManagementScreens.date, show_mode=ShowMode.EDIT)


async def _continue_date(sender_id: int, chat_id: int, manager: DialogManager) -> bool:
    data = manager.dialog_data
    action: ManagementAction = data["date_action"]
    if action == "cutoff":
        try:
            cutoff_day = date.fromisoformat(data["date_value"]) + timedelta(days=1)
            boundary = datetime.combine(cutoff_day, time.min)
            start = boundary - timedelta(minutes=1)
            resolution = await backend(manager).resolve_local_interval(
                sender_id, chat_id, start, boundary
            )
            cutoff = resolution.end.utc
            new_start = data["resolution"]["start"]["utc"]
            if cutoff <= datetime.fromisoformat(new_start):
                raise ValueError(t("bot.lessons.series_end_must_include_first_lesson"))
        except (BackendError, BackendUnavailable, OverflowError, ValueError) as exc:
            data["error"] = str(exc)
            await manager.show(show_mode=ShowMode.EDIT)
            return False
        data.update(interval_end=cutoff.isoformat(), error="")
        await manager.switch_to(LessonManagementScreens.review, show_mode=ShowMode.EDIT)
        return True

    data["error"] = ""
    data["time_prompt"] = {
        "inspect": t("bot.lessons.time_prompt_inspect"),
        "edit": t("bot.lessons.time_prompt_edit"),
        "move": t("bot.lessons.time_prompt_move"),
    }[action]
    if action == "inspect":
        await manager.switch_to(LessonManagementScreens.time, show_mode=ShowMode.EDIT)
        return True
    await _open_time_picker(sender_id, chat_id, manager)
    return True


async def begin_edit_cutoff(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    detail = _detail(manager)
    cutoff_data = manager.dialog_data.get(
        "interval_end",
        detail.interval_end.isoformat() if detail.interval_end is not None else None,
    )
    cutoff = datetime.fromisoformat(cutoff_data) if cutoff_data is not None else None
    await _open_cutoff_editor(manager, detail, cutoff)


async def begin_edit_cutoff_from_detail(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    detail = _detail(manager)
    await _open_cutoff_editor(
        manager, detail, detail.interval_end, reset_resolution=True
    )


async def _open_cutoff_editor(
    manager: DialogManager,
    detail: EventManagementDetail,
    cutoff: datetime | None,
    *,
    reset_resolution: bool = False,
) -> None:
    if not detail.is_recurrent or detail.event_type != "LESSON":
        raise ValueError("Only a recurring lesson can have an editable cutoff.")
    if reset_resolution or "resolution" not in manager.dialog_data:
        manager.dialog_data["resolution"] = {"start": {"utc": detail.start.isoformat()}}
    manager.dialog_data["interval_end"] = cutoff.isoformat() if cutoff else None
    _prepare_cutoff_editor(manager, cutoff)
    await manager.switch_to(LessonManagementScreens.date, show_mode=ShowMode.EDIT)


def _prepare_cutoff_editor(manager: DialogManager, cutoff: datetime | None) -> None:
    timezone = ZoneInfo(manager.dialog_data["viewer_timezone"])
    cutoff_date = (
        cutoff.astimezone(timezone).date() - timedelta(days=1)
        if cutoff is not None
        else None
    )
    manager.dialog_data.update(
        date_action="cutoff",
        date_value=cutoff_date.isoformat() if cutoff_date else None,
        date_prompt=t("bot.lessons.cutoff_date_prompt"),
        date_confirmation="",
        error="",
        notice="",
    )


async def choose_no_end(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if manager.dialog_data.get("date_action") != "cutoff":
        raise ValueError("The optional series cutoff editor is not active.")
    manager.dialog_data.update(interval_end=None, error="", notice="")
    await manager.switch_to(LessonManagementScreens.review, show_mode=ShowMode.EDIT)


async def back_from_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if manager.dialog_data.get("date_action") == "cutoff":
        manager.dialog_data.update(error="", notice="")
        await manager.switch_to(LessonManagementScreens.review, show_mode=ShowMode.EDIT)
        return
    await back_to_detail(_callback, _button, manager)


async def time_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if message.from_user is None:
        raise ValueError("Event management requires a private chat")
    try:
        clock = parse_schedule_time(value)
        local_start = combine_schedule_date_time(
            date.fromisoformat(manager.dialog_data["date_value"]), clock
        )
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _apply_time(
        manager, message.from_user.id, message.chat.id, local_start, message
    )


async def _apply_time(
    manager: DialogManager,
    sender_id: int,
    chat_id: int,
    local_start: datetime,
    message: Message | None,
) -> None:
    try:
        resolution = await backend(manager).resolve_local_interval(
            sender_id,
            chat_id,
            local_start,
            local_start + timedelta(minutes=1),
        )
    except (BackendError, BackendUnavailable, OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return

    action: ManagementAction = manager.dialog_data["date_action"]
    manager.dialog_data["error"] = ""
    if action == "inspect":
        try:
            detail = await backend(manager).read_management_detail(
                sender_id,
                chat_id,
                _resource(manager),
                _detail(manager).id,
                occurrence_start=resolution.start.utc,
            )
        except (BackendError, BackendUnavailable) as exc:
            manager.dialog_data["error"] = str(exc)
            await manager.show(show_mode=ShowMode.EDIT)
            return
        manager.dialog_data.update(
            detail=detail.model_dump(mode="json"),
            cancel_skip=0,
            error="",
            notice="",
            needs_reload=False,
            outcome_unknown=False,
        )
        await _delete_accepted_time(message, manager)
        await manager.switch_to(LessonManagementScreens.detail, show_mode=ShowMode.EDIT)
        return
    if action == "edit":
        manager.dialog_data["resolution"] = resolution.model_dump(mode="json")
        detail = _detail(manager)
        if detail.is_recurrent:
            manager.dialog_data["interval_end"] = (
                detail.interval_end.isoformat()
                if detail.interval_end is not None
                else None
            )
            start, _ = _resolved_interval(
                resolution.model_dump(mode="json"), _duration_seconds(detail)
            )
            if detail.interval_end is not None and detail.interval_end <= start:
                await _open_cutoff_editor(manager, detail, detail.interval_end)
                if not await _delete_accepted_time(message, manager):
                    await manager.show(show_mode=ShowMode.EDIT)
                return
            await _delete_accepted_time(message, manager)
            await manager.switch_to(
                LessonManagementScreens.review, show_mode=ShowMode.EDIT
            )
        else:
            await _delete_accepted_time(message, manager)
            await manager.switch_to(
                LessonManagementScreens.review, show_mode=ShowMode.EDIT
            )
        return
    if action == "move":
        manager.dialog_data["move_resolution"] = resolution.model_dump(mode="json")
        await _delete_accepted_time(message, manager)
        await manager.switch_to(LessonManagementScreens.review, show_mode=ShowMode.EDIT)
        return
    raise ValueError("Unsupported event management action")


async def _delete_accepted_time(
    message: Message | None, manager: DialogManager
) -> bool:
    if message is None:
        return True
    return await delete_accepted_input_message(message, manager, "time")


def _slot_query(manager: DialogManager) -> dict[str, Any] | None:
    """Return slot-read arguments, or None when only manual entry applies."""
    data = manager.dialog_data
    if not data.get("date_value") or data.get("detail") is None:
        return None
    detail = _detail(manager)
    duration_seconds = _duration_seconds(detail)
    if duration_seconds % 60:
        return None
    query: dict[str, Any] = {
        "day": date.fromisoformat(data["date_value"]),
        "event_type": "LESSON",
        "step_minutes": int(data["slot_step"]),
        "duration_minutes": duration_seconds // 60,
        "exclude_event_id": detail.id,
    }
    if SessionView.model_validate(data["view"]).account.role == "TEACHER":
        query["subject_id"] = detail.user_id
    if data["date_action"] == "move":
        occurrence = detail.inspected_occurrence
        if occurrence is None:
            return None
        query["exclude_occurrence_start"] = occurrence.start
    return query


async def _open_time_picker(
    sender_id: int, chat_id: int, manager: DialogManager
) -> None:
    data = manager.dialog_data
    query = _slot_query(manager)
    if query is None:
        clear_slots(data)
        data["slots_failed"] = False
        await manager.switch_to(LessonManagementScreens.time, show_mode=ShowMode.EDIT)
        return
    try:
        result = await backend(manager).read_available_start_times(
            sender_id, chat_id, **query
        )
    except (BackendError, BackendUnavailable) as exc:
        clear_slots(data)
        data.update(slots_failed=True, error=str(exc))
    else:
        store_slots(data, result.slots, result.timezone)
        data.update(slots_failed=False, error="")
    await manager.switch_to(LessonManagementScreens.slots, show_mode=ShowMode.EDIT)


async def select_slot(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    slot = find_slot(manager.dialog_data, item)
    if slot is None:
        manager.dialog_data["error"] = t("bot.lessons.choose_time_current_list")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _apply_time(
        manager,
        callback.from_user.id,
        callback.message.chat.id,
        slot_local_start(slot),
        None,
    )


async def toggle_slot_granularity(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    toggle_slot_step(manager.dialog_data)
    await _open_time_picker(callback.from_user.id, callback.message.chat.id, manager)


async def retry_slots(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    await _open_time_picker(callback.from_user.id, callback.message.chat.id, manager)


async def open_manual_time(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(LessonManagementScreens.time, show_mode=ShowMode.EDIT)


async def back_to_slots(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(LessonManagementScreens.slots, show_mode=ShowMode.EDIT)


async def begin_move_occurrence(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _begin_date(manager, "move", t("bot.lessons.prompt_replacement_date"))


def _duration_seconds(detail: EventManagementDetail) -> int:
    duration = int((detail.end - detail.start).total_seconds())
    if duration <= 0:
        raise ValueError("Stored lesson duration must be positive.")
    return duration


def _format_duration_seconds(duration_seconds: int) -> str:
    minutes, seconds = divmod(duration_seconds, 60)
    formatted = format_duration(minutes)
    if seconds:
        formatted += t("bot.lessons.seconds_suffix", seconds=seconds)
    return formatted


def _resolved_interval(
    resolution_data: dict[str, Any], duration_seconds: int
) -> tuple[datetime, datetime]:
    start = datetime.fromisoformat(resolution_data["start"]["utc"])
    try:
        end = start + timedelta(seconds=duration_seconds)
    except OverflowError as exc:
        raise ValueError("Lesson duration is outside the supported range.") from exc
    if end <= start:
        raise ValueError("Lesson duration must be positive.")
    return start, end


def _review_text(manager: DialogManager) -> str:
    data = manager.dialog_data
    detail = _detail(manager)
    timezone = ZoneInfo(data["viewer_timezone"])
    if data["date_action"] == "move":
        occurrence = detail.inspected_occurrence
        if occurrence is None:
            raise ValueError("Inspect an occurrence before moving it.")
        start, end = _resolved_interval(
            data["move_resolution"], _duration_seconds(detail)
        )
        return (
            t(
                "bot.lessons.review_move_occurrence",
                from_interval=_format_interval(
                    occurrence.start, occurrence.end, data["viewer_timezone"]
                ),
                to_interval=_format_interval(start, end, data["viewer_timezone"]),
                duration=_format_duration_seconds(_duration_seconds(detail)),
                timezone=data["viewer_timezone"],
            )
            + t("bot.lessons.review_move_cancels_source")
            + (
                "\n"
                + _automatic_break_text(
                    detail.post_break_minutes,
                    relation=t("bot.lessons.relation_replacement_lesson"),
                )
                if _shows_breaks(data)
                else ""
            )
        )

    resolution = data["resolution"]
    start, end = _resolved_interval(resolution, _duration_seconds(detail))
    text = t(
        "bot.lessons.review_change",
        subject=detail.subject_label,
        interval=_format_interval(start, end, data["viewer_timezone"]),
        duration=_format_duration_seconds(_duration_seconds(detail)),
        timezone=data["viewer_timezone"],
    )
    if _shows_breaks(data):
        text += "\n" + _automatic_break_text(
            detail.post_break_minutes,
            relation=(
                t("bot.lessons.relation_each_lesson")
                if detail.is_recurrent
                else t("bot.lessons.relation_this_lesson")
            ),
        )
    if detail.is_recurrent:
        cutoff_data = data.get("interval_end")
        cutoff = datetime.fromisoformat(cutoff_data) if cutoff_data else None
        if cutoff is None:
            text += "\n" + t("bot.lessons.review_last_weekly_no_end")
        else:
            inclusive_end = _format_date(
                cutoff.astimezone(timezone).date() - timedelta(days=1),
                data["viewer_timezone"],
            )
            text += "\n" + t("bot.lessons.review_last_weekly_date", date=inclusive_end)
        recurrence_timezone = detail.recurrence_timezone or "UTC"
        if recurrence_timezone != data["viewer_timezone"]:
            text += "\n" + t(
                "bot.lessons.review_weekly_starts_use",
                recurrence_timezone=recurrence_timezone,
            )
    return text


async def review_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    detail_data = data.get("detail")
    detail = (
        EventManagementDetail.model_validate(detail_data)
        if detail_data is not None
        else None
    )
    try:
        review = _review_text(dialog_manager)
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        review = t("bot.lessons.review_could_not_display", error=exc)
    return {
        "review": escape(review),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "notice": escape(str(data.get("notice", ""))),
        "save_label": (
            t("bot.lessons.move_occurrence_button")
            if data.get("date_action") == "move"
            else t("bot.lessons.save_change_button")
        ),
        "is_move": data.get("date_action") == "move",
        "can_change_cutoff": (
            detail is not None
            and detail.is_recurrent
            and detail.event_type == "LESSON"
            and data.get("date_action") != "move"
            and not data.get("needs_reload")
            and not data.get("outcome_unknown")
        ),
        "is_cutoff_action": data.get("date_action") == "cutoff",
    }


async def begin_delete(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    detail = _detail(manager)
    manager.dialog_data.update(
        confirm_action="delete",
        confirm_text=(
            (
                t("bot.lessons.confirm_delete_series")
                if detail.is_recurrent
                else t("bot.lessons.confirm_delete_one_time")
            )
            + (
                t("bot.lessons.confirm_delete_breaks_note")
                if _shows_breaks(manager.dialog_data) and detail.post_break_minutes > 0
                else ""
            )
        ),
        error="",
        notice="",
    )
    await manager.switch_to(LessonManagementScreens.confirm, show_mode=ShowMode.EDIT)


async def begin_cancel_occurrence(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    detail = _detail(manager)
    occurrence = detail.inspected_occurrence
    if occurrence is None or occurrence.status == "cancelled":
        manager.dialog_data["error"] = t("bot.lessons.reload_series_before_change")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        confirm_action="cancel_occurrence",
        confirm_text=(
            t(
                "bot.lessons.confirm_cancel_occurrence",
                when=_format_datetime(
                    occurrence.start, manager.dialog_data["viewer_timezone"]
                ),
                timezone=manager.dialog_data["viewer_timezone"],
            )
            + (
                (
                    t("bot.lessons.confirm_cancel_break_removed")
                    if detail.post_break_minutes > 0
                    else t("bot.lessons.confirm_cancel_no_break")
                )
                if _shows_breaks(manager.dialog_data)
                else ""
            )
        ),
        error="",
        notice="",
    )
    await manager.switch_to(LessonManagementScreens.confirm, show_mode=ShowMode.EDIT)


async def confirm_action(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    data = manager.dialog_data
    detail = _detail(manager)
    action = data.get("confirm_action")
    if data.get("submitting"):
        return
    data.update(submitting=True, error="")
    redirect_day: date | None = None
    try:
        if action == "delete":
            await backend(manager).delete_management_event(
                _resource(manager),
                detail.id,
                callback.from_user.id,
                callback.message.chat.id,
                revision=detail.revision,
            )
            notice = t("bot.lessons.notice_deleted")
            if _shows_breaks(data) and detail.post_break_minutes > 0:
                notice += t("bot.lessons.notice_deleted_breaks_removed")
            data.update(submitting=False, operation="delete", notice=notice)
            await _load_page(callback, manager, int(data["skip"]))
            manager.dialog_data["notice"] = notice
            return
        if action == "cancel_occurrence":
            occurrence = detail.inspected_occurrence
            if occurrence is None:
                raise ValueError("Inspect an occurrence before cancelling it.")
            await backend(manager).cancel_recurrent_occurrence(
                callback.from_user.id,
                callback.message.chat.id,
                detail.id,
                RecurrentOccurrenceCancelPayload(
                    occurrence_start=occurrence.start,
                    occurrence_end=occurrence.end,
                ),
            )
            redirect_day = _viewer_day(manager, occurrence.start)
        else:
            raise ValueError("Unknown confirmation action")
    except BackendOutcomeUnknown as exc:
        data.update(
            submitting=False,
            outcome_unknown=True,
            needs_reload=True,
            operation=action,
            error="",
            warning=str(exc),
            notice="",
        )
    except BackendError as exc:
        data.update(
            submitting=False,
            needs_reload=exc.status == 409,
            operation=action if exc.status == 409 else None,
            error=student_safe_error(str(exc), is_teacher=_shows_breaks(data)),
            notice="",
        )
    except BackendUnavailable as exc:
        data.update(submitting=False, error=str(exc), notice="")
    except (ValidationError, ValueError, OverflowError) as exc:
        data.update(submitting=False, error=str(exc), notice="")
    if redirect_day is not None:
        await _return_to_schedule(callback, manager, redirect_day)
        return
    await manager.show(show_mode=ShowMode.EDIT)


async def submit_review(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    data = manager.dialog_data
    if (
        data.get("submitting")
        or data.get("needs_reload")
        or data.get("outcome_unknown")
    ):
        return
    detail = _detail(manager)
    action = data.get("date_action")
    data.update(submitting=True, error="", notice="")
    redirect_day: date | None = None
    try:
        client = backend(manager)
        if action == "move":
            occurrence = detail.inspected_occurrence
            if occurrence is None or occurrence.status == "cancelled":
                raise ValueError("Reload the series and inspect an active occurrence.")
            start, end = _resolved_interval(
                data["move_resolution"], _duration_seconds(detail)
            )
            await client.move_recurrent_occurrence(
                callback.from_user.id,
                callback.message.chat.id,
                detail.id,
                RecurrentOccurrenceMovePayload(
                    occurrence_start=occurrence.start,
                    occurrence_end=occurrence.end,
                    replacement_start=start,
                    replacement_end=end,
                ),
            )
            redirect_day = _viewer_day(manager, occurrence.start)
        else:
            start, end = _resolved_interval(
                data["resolution"], _duration_seconds(detail)
            )
            payload: EventUpdatePayload
            if detail.is_recurrent:
                assert detail.interval is not None
                payload = RecurrentEventUpdatePayload(
                    start=start,
                    end=end,
                    user_id=detail.user_id,
                    interval=detail.interval,
                    interval_end=(
                        datetime.fromisoformat(data["interval_end"])
                        if data.get("interval_end") is not None
                        else None
                    ),
                    event_type="LESSON",
                )
                await client.write_management_event(
                    "PUT",
                    "recurrent-lessons",
                    callback.from_user.id,
                    callback.message.chat.id,
                    payload,
                    RecurrentEventWriteResult,
                    event_id=detail.id,
                    revision=detail.revision,
                )
            else:
                payload = EventUpdatePayload(
                    start=start,
                    end=end,
                    user_id=detail.user_id,
                    event_type="LESSON",
                )
                await client.write_management_event(
                    "PUT",
                    "lessons",
                    callback.from_user.id,
                    callback.message.chat.id,
                    payload,
                    EventWriteResult,
                    event_id=detail.id,
                    revision=detail.revision,
                )
            redirect_day = _viewer_day(manager, start)
    except BackendOutcomeUnknown as exc:
        data.update(
            submitting=False,
            outcome_unknown=True,
            needs_reload=True,
            operation=action,
            error="",
            warning=str(exc),
            notice="",
        )
    except BackendError as exc:
        stale = exc.status == 409
        data.update(
            submitting=False,
            needs_reload=stale,
            operation="stale" if stale else None,
            error=student_safe_error(str(exc), is_teacher=_shows_breaks(data)),
            notice="",
        )
    except BackendUnavailable as exc:
        data.update(submitting=False, error=str(exc), notice="")
    except (ValidationError, ValueError, OverflowError) as exc:
        data.update(submitting=False, error=str(exc), notice="")
    if redirect_day is not None:
        await _return_to_schedule(callback, manager, redirect_day)
        return
    await manager.show(show_mode=ShowMode.EDIT)


def _viewer_day(manager: DialogManager, value: datetime) -> date:
    return value.astimezone(ZoneInfo(manager.dialog_data["viewer_timezone"])).date()


async def _return_to_schedule(
    callback: CallbackQuery, manager: DialogManager, day: date
) -> None:
    await manager.done(show_mode=ShowMode.EDIT)
    await open_schedule_week(callback, manager, day)


async def reload_management_state(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    data = manager.dialog_data
    if data.get("operation") == "delete":
        try:
            await backend(manager).read_management_detail(
                callback.from_user.id,
                callback.message.chat.id,
                _resource(manager),
                _detail(manager).id,
            )
        except BackendError as exc:
            if exc.status == 404:
                await _load_page(callback, manager, int(data["skip"]))
                manager.dialog_data.update(
                    outcome_unknown=False,
                    needs_reload=False,
                    notice=t("bot.lessons.notice_no_longer_available"),
                    error="",
                    warning="",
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
            needs_reload=False,
            outcome_unknown=False,
            notice=t("bot.lessons.notice_still_exists"),
            operation=None,
        )
        await _reload_detail(callback, manager)
        return

    detail = _detail(manager)
    occurrence_start = (
        detail.inspected_occurrence.start
        if detail.inspected_occurrence is not None
        else None
    )
    previous_outcome_unknown = bool(data.get("outcome_unknown"))
    await _load_detail(
        manager,
        callback.from_user.id,
        callback.message.chat.id,
        occurrence_start=occurrence_start,
    )
    if previous_outcome_unknown and not manager.dialog_data.get("needs_reload"):
        manager.dialog_data["warning"] = t("bot.lessons.warning_outcome_unknown")
        manager.dialog_data["notice"] = ""


async def _reload_detail(
    callback: CallbackQuery,
    manager: DialogManager,
    *,
    occurrence_start: datetime | None = None,
) -> None:
    if callback.message is None:
        raise ValueError("Event management requires a private chat")
    await _load_detail(
        manager,
        callback.from_user.id,
        callback.message.chat.id,
        occurrence_start=occurrence_start,
    )


async def _load_detail(
    manager: DialogManager,
    sender_id: int,
    chat_id: int,
    *,
    occurrence_start: datetime | None = None,
) -> None:
    data = manager.dialog_data
    try:
        detail = await backend(manager).read_management_detail(
            sender_id,
            chat_id,
            _resource(manager),
            _detail(manager).id,
            occurrence_start=occurrence_start,
        )
    except BackendError as exc:
        data.update(error=str(exc), needs_reload=True)
    except BackendUnavailable as exc:
        data.update(error=str(exc), needs_reload=True)
    else:
        data.update(
            detail=detail.model_dump(mode="json"),
            cancel_skip=0,
            error="",
            warning="",
            needs_reload=False,
            outcome_unknown=False,
        )
    await manager.switch_to(LessonManagementScreens.detail, show_mode=ShowMode.EDIT)


async def back_to_list(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(callback, manager, int(manager.dialog_data["skip"]))


async def return_to_home(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.done(show_mode=ShowMode.EDIT)


def build_event_management_dialog() -> Dialog:
    return Dialog(
        Window(
            Format(
                template(
                    "bot.lessons.events_window",
                    "feedback",
                    "title",
                    "empty_state",
                    "notice",
                    "timezone",
                )
            ),
            Column(
                Select(
                    Format("{item[0]}"),
                    id="managed_lesson",
                    item_id_getter=lambda item: item[1],
                    items="events",
                    on_click=select_managed_lesson,
                )
            ),
            Row(
                Button(
                    Const(t("bot.lessons.previous_button")),
                    id="previous",
                    on_click=previous_events,
                    when="has_previous",
                ),
                Button(
                    Const(t("bot.lessons.next_button")),
                    id="next",
                    on_click=next_events,
                    when="has_next",
                ),
            ),
            Button(Const(t("bot.common.back")), id="back", on_click=return_to_home),
            state=LessonManagementScreens.events,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.detail_window", "feedback", "detail_text", "notice"
                )
            ),
            Button(
                Const(t("bot.lessons.edit_button")),
                id="edit",
                on_click=begin_edit,
                when="can_manage_event",
            ),
            Button(
                Const(t("bot.lessons.change_series_end_button")),
                id="change_cutoff_from_detail",
                on_click=begin_edit_cutoff_from_detail,
                when="can_edit_cutoff",
            ),
            Button(
                Const(t("bot.lessons.delete_button")),
                id="delete",
                on_click=begin_delete,
                when="can_manage_event",
            ),
            Button(
                Const(t("bot.lessons.inspect_occurrence_button")),
                id="inspect",
                on_click=begin_inspect_occurrence,
                when="is_recurrent",
            ),
            Select(
                Format("{item[0]}"),
                id="cancelled_occurrence",
                item_id_getter=lambda item: item[1],
                items="cancellation_items",
                on_click=inspect_cancelled_occurrence,
                when="has_cancellations",
            ),
            Row(
                Button(
                    Const(t("bot.lessons.previous_cancellations_button")),
                    id="previous_cancellations",
                    on_click=previous_cancellations,
                    when="has_previous_cancellations",
                ),
                Button(
                    Const(t("bot.lessons.next_cancellations_button")),
                    id="next_cancellations",
                    on_click=next_cancellations,
                    when="has_next_cancellations",
                ),
            ),
            Button(
                Const(t("bot.lessons.cancel_occurrence_button")),
                id="cancel_occurrence",
                on_click=begin_cancel_occurrence,
                when="can_manage_occurrence",
            ),
            Button(
                Const(t("bot.lessons.move_occurrence_button")),
                id="move_occurrence",
                on_click=begin_move_occurrence,
                when="can_manage_occurrence",
            ),
            Button(
                Const(t("bot.lessons.clear_occurrence_button")),
                id="clear_occurrence",
                on_click=clear_inspected_occurrence,
                when="has_occurrence",
            ),
            Button(
                Const(t("bot.lessons.reload_event_button")),
                id="reload",
                on_click=reload_management_state,
                when="can_reload",
            ),
            Button(
                Const(t("bot.lessons.back_to_list_button")),
                id="list",
                on_click=back_to_list,
            ),
            state=LessonManagementScreens.detail,
        ),
        Window(
            Format(template("bot.lessons.date_window", "feedback", "date_prompt")),
            TextInput("date_input", on_success=date_input),
            Button(
                Const(t("bot.lessons.no_end_button")),
                id="no_end",
                on_click=choose_no_end,
                when="is_cutoff_action",
            ),
            Button(Const(t("bot.common.back")), id="back", on_click=back_from_date),
            state=LessonManagementScreens.date,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.confirm_date_window",
                    "feedback",
                    "date_confirmation",
                )
            ),
            Button(
                Const(t("bot.lessons.confirm_date_button")),
                id="confirm",
                on_click=confirm_date,
            ),
            Button(
                Const(t("bot.lessons.change_date_button")),
                id="change",
                on_click=change_date,
            ),
            Button(Const(t("bot.common.back")), id="back", on_click=back_from_date),
            state=LessonManagementScreens.confirm_date,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.time_window",
                    "feedback",
                    "time_prompt",
                    "viewer_timezone",
                )
            ),
            TextInput("time_input", on_success=time_input),
            Button(
                Const(t("bot.lessons.back_to_times_button")),
                id="slots",
                on_click=back_to_slots,
                when="has_slot_picker",
            ),
            Button(
                Const(t("bot.lessons.change_date_button")),
                id="date",
                on_click=change_date,
            ),
            Button(
                Const(t("bot.lessons.back_to_event_button")),
                id="detail",
                on_click=back_to_detail,
            ),
            state=LessonManagementScreens.time,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.slot_window",
                    "feedback",
                    "slot_prompt",
                    "viewer_timezone",
                )
            ),
            *slot_picker_widgets(
                on_select=select_slot, on_toggle_step=toggle_slot_granularity
            ),
            Button(
                Const(t("bot.lessons.retry_button")),
                id="retry",
                on_click=retry_slots,
                when="slots_failed",
            ),
            Button(
                Const(t("bot.lessons.manual_time_button")),
                id="manual",
                on_click=open_manual_time,
                when="can_enter_manually",
            ),
            Button(
                Const(t("bot.lessons.change_date_button")),
                id="date",
                on_click=change_date,
            ),
            Button(
                Const(t("bot.lessons.back_to_event_button")),
                id="detail",
                on_click=back_to_detail,
            ),
            state=LessonManagementScreens.slots,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.change_review_window", "feedback", "review", "notice"
                )
            ),
            Button(
                Format("{save_label}"),
                id="submit",
                on_click=submit_review,
                when="can_submit",
            ),
            Button(
                Const(t("bot.lessons.change_date_time_button")),
                id="edit",
                on_click=edit_again,
                when="can_submit",
            ),
            Button(
                Const(t("bot.lessons.change_series_end_button")),
                id="change_cutoff",
                on_click=begin_edit_cutoff,
                when="can_change_cutoff",
            ),
            Button(
                Const(t("bot.lessons.reload_event_button")),
                id="reload",
                on_click=reload_management_state,
                when="can_reload",
            ),
            Button(
                Const(t("bot.lessons.back_to_event_button")),
                id="back",
                on_click=back_to_detail,
            ),
            state=LessonManagementScreens.review,
        ),
        Window(
            Format(template("bot.lessons.confirm_window", "feedback", "confirm_text")),
            Button(
                Const(t("bot.lessons.confirm_button")),
                id="confirm",
                on_click=confirm_action,
                when="can_confirm",
            ),
            Button(
                Const(t("bot.lessons.reload_event_button")),
                id="reload",
                on_click=reload_management_state,
                when="can_reload",
            ),
            Button(
                Const(t("bot.common.cancel")),
                id="cancel",
                on_click=back_to_detail,
            ),
            state=LessonManagementScreens.confirm,
        ),
        getter=management_data,
        on_start=management_started,
    )


async def management_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    detail = data.get("detail")
    detail_model = (
        EventManagementDetail.model_validate(detail) if detail is not None else None
    )
    result = await event_list_data(dialog_manager)
    result.update(
        {
            "date_prompt": escape(str(data.get("date_prompt", ""))),
            "date_confirmation": escape(str(data.get("date_confirmation", ""))),
            "time_prompt": escape(str(data.get("time_prompt", ""))),
            "confirm_text": escape(str(data.get("confirm_text", ""))),
            "viewer_timezone": data["viewer_timezone"],
        }
    )
    if detail_model is not None:
        result.update(await detail_data(dialog_manager))
    result.update(await review_data(dialog_manager))
    blocked = bool(data.get("needs_reload") or data.get("outcome_unknown"))
    result.update(_slot_view(dialog_manager))
    result.update(
        can_submit=not blocked and not data.get("submitting"),
        can_reload=blocked,
        can_confirm=not blocked and not data.get("submitting"),
    )
    return result


async def back_to_detail(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(error="", notice="")
    await manager.switch_to(LessonManagementScreens.detail, show_mode=ShowMode.EDIT)


async def edit_again(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _begin_date(manager, "edit", "the new lesson start date")


def _slot_view(manager: DialogManager) -> dict[str, Any]:
    data = manager.dialog_data
    action = data.get("date_action")
    has_picker = (
        action in {"edit", "move"}
        and data.get("detail") is not None
        and _slot_query(manager) is not None
    )
    if data.get("slots_failed"):
        prompt = t("bot.lessons.slot_retry_prompt")
    elif data.get("slot_options"):
        prompt = (
            t("bot.lessons.slot_choose_move_prompt")
            if action == "move"
            else t("bot.lessons.slot_choose_edit_prompt")
        )
    elif data.get("date_value"):
        day = date.fromisoformat(data["date_value"])
        prompt = t(
            "bot.lessons.slot_no_free",
            date=_format_date(day, data["viewer_timezone"]),
        )
    else:
        prompt = ""
    return {
        **slot_picker_data(data),
        "slot_prompt": prompt,
        "slots_failed": bool(data.get("slots_failed")),
        "can_enter_manually": bool(
            data.get("slots_failed") or data.get("slot_options")
        ),
        "has_slot_picker": has_picker,
    }
