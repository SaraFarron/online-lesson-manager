from datetime import UTC, date, datetime, time, timedelta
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
    EventCreatePayload,
    EventManagementDetail,
    EventManagementItem,
    EventUpdatePayload,
    EventWriteResult,
    SessionView,
)
from telegram.dialogs.home import open_home
from telegram.shared.access import backend
from telegram.shared.date_cleanup import delete_accepted_date_message
from telegram.shared.feedback import feedback_block
from telegram.shared.inputs import (
    ParsedScheduleDate,
    format_human_date,
    format_schedule_date_confirmation,
    parse_schedule_date,
)

VACATION_PAGE_SIZE = 20
STUDENT_PAGE_SIZE = 20


class VacationScreens(StatesGroup):
    menu = State()
    subject = State()
    detail = State()
    start_date = State()
    confirm_date = State()
    end_date = State()
    review = State()
    confirm_delete = State()


async def start_vacation_management(
    view: SessionView, manager: DialogManager, sender_id: int, chat_id: int
) -> None:
    if view.account.role not in {"TEACHER", "STUDENT"}:
        raise ValueError("This account cannot manage vacations")
    items: list[dict[str, Any]] = []
    total = 0
    error = ""
    try:
        page = await backend(manager).read_unified_management_page(
            sender_id,
            chat_id,
            "vacations",
            limit=VACATION_PAGE_SIZE,
        )
    except (BackendError, BackendUnavailable) as exc:
        error = str(exc)
    else:
        items = [item.model_dump(mode="json") for item in page.items]
        total = page.total
    await manager.start(
        VacationScreens.menu,
        data={
            "view": view.model_dump(mode="json"),
            "viewer_timezone": view.account.timezone,
            "account_id": str(view.account.id),
            "is_teacher": view.account.role == "TEACHER",
            "skip": 0,
            "items": items,
            "total": total,
            "detail": None,
            "error": error,
            "warning": "",
            "notice": "",
            "form_action": None,
            "start_date": None,
            "end_date": None,
            "resolution": None,
            "needs_reload": False,
            "outcome_unknown": False,
            "submitting": False,
            "picker_skip": 0,
            "picker_items": [],
        },
        mode=StartMode.RESET_STACK,
        show_mode=ShowMode.EDIT,
    )


async def vacation_started(start_data: Any, manager: DialogManager) -> None:
    manager.dialog_data.clear()
    manager.dialog_data.update(start_data)


def _detail(manager: DialogManager) -> EventManagementDetail:
    return EventManagementDetail.model_validate(manager.dialog_data["detail"])


def _inclusive_end_date(value: datetime, timezone: str) -> date:
    last_included_instant = value.astimezone(UTC) - timedelta(microseconds=1)
    return last_included_instant.astimezone(ZoneInfo(timezone)).date()


def _format_date(value: date, timezone: str) -> str:
    return format_human_date(
        value,
        reference_date=datetime.now(ZoneInfo(timezone)).date(),
        short_month=True,
    )


def _vacation_label(item: EventManagementItem, timezone: str, viewer_id: str) -> str:
    first = item.start.astimezone(ZoneInfo(timezone)).date()
    last = _inclusive_end_date(item.end, timezone)
    dates = f"{_format_date(first, timezone)} – {_format_date(last, timezone)}"
    if str(item.user_id) == viewer_id:
        return dates
    return f"{item.subject_label} · {dates}"


def _parse_local_date(manager: DialogManager, value: str) -> ParsedScheduleDate:
    timezone = ZoneInfo(manager.dialog_data["viewer_timezone"])
    return parse_schedule_date(value, datetime.now(timezone).date())


async def _load_page(
    callback: CallbackQuery, manager: DialogManager, skip: int
) -> None:
    if callback.message is None:
        raise ValueError("Vacation management requires a private chat")
    data = manager.dialog_data
    skip = max(skip, 0)
    try:
        page = await backend(manager).read_unified_management_page(
            callback.from_user.id,
            callback.message.chat.id,
            "vacations",
            skip=skip,
            limit=VACATION_PAGE_SIZE,
        )
        if page.total > 0 and skip >= page.total:
            skip = (page.total - 1) // VACATION_PAGE_SIZE * VACATION_PAGE_SIZE
            page = await backend(manager).read_unified_management_page(
                callback.from_user.id,
                callback.message.chat.id,
                "vacations",
                skip=skip,
                limit=VACATION_PAGE_SIZE,
            )
    except (BackendError, BackendUnavailable) as exc:
        data.update(skip=skip, items=[], total=0, error=str(exc))
    else:
        data["outcome_unknown"] = False
        data.update(
            skip=skip,
            items=[item.model_dump(mode="json") for item in page.items],
            total=page.total,
            error="",
            warning="",
        )
    await manager.switch_to(VacationScreens.menu, show_mode=ShowMode.EDIT)


async def begin_create(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    data.update(
        form_action="create",
        edit_flow="create",
        start_date=None,
        end_date=None,
        resolution=None,
        error="",
        warning="",
        notice="",
        needs_reload=False,
        outcome_unknown=False,
        submitting=False,
        subject_id=data["account_id"],
        subject_label=t("bot.vacations.personal_subject"),
        date_field="start_date",
        pending_date=None,
        date_confirmation=None,
        field_return_state="menu",
        subject_return_state=None,
        picker_skip=0,
        picker_items=[],
        picker_total=0,
    )
    if not data["is_teacher"]:
        data["subject_label"] = t("bot.vacations.my_subject")
    await manager.switch_to(VacationScreens.start_date, show_mode=ShowMode.EDIT)


async def _load_student_page(
    callback: CallbackQuery, manager: DialogManager, skip: int
) -> None:
    if callback.message is None:
        raise ValueError("Vacation subject selection requires a private chat")
    data = manager.dialog_data
    try:
        page = await backend(manager).read_student_picker(
            callback.from_user.id,
            callback.message.chat.id,
            skip=skip,
            limit=STUDENT_PAGE_SIZE,
        )
    except (BackendError, BackendUnavailable) as exc:
        data.update(picker_items=[], error=str(exc))
    else:
        data.update(
            picker_skip=skip,
            picker_items=[student.model_dump(mode="json") for student in page.items],
            picker_total=page.total,
            error="",
        )
    await manager.switch_to(VacationScreens.subject, show_mode=ShowMode.EDIT)


async def _open_subject_picker(
    callback: CallbackQuery, manager: DialogManager, return_to: str
) -> None:
    if not manager.dialog_data.get("is_teacher"):
        raise ValueError("Only teachers can change a vacation assignee.")
    if callback.message is None:
        raise ValueError("Vacation subject selection requires a private chat")
    try:
        page = await backend(manager).read_student_picker(
            callback.from_user.id,
            callback.message.chat.id,
            limit=STUDENT_PAGE_SIZE,
        )
    except (BackendError, BackendUnavailable) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    data = manager.dialog_data
    data.update(
        picker_skip=0,
        picker_items=[student.model_dump(mode="json") for student in page.items],
        picker_total=page.total,
        subject_return_state=return_to,
        resolution=None,
        error="",
    )
    await manager.switch_to(VacationScreens.subject, show_mode=ShowMode.EDIT)


async def _return_from_subject_picker(manager: DialogManager) -> None:
    return_to = manager.dialog_data.pop("subject_return_state", "start_date")
    states = {
        "start_date": VacationScreens.start_date,
        "end_date": VacationScreens.end_date,
        "review": VacationScreens.review,
    }
    await manager.switch_to(
        states.get(return_to, VacationScreens.start_date), show_mode=ShowMode.EDIT
    )


async def edit_subject_from_start_date(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _open_subject_picker(callback, manager, "start_date")


async def edit_subject_from_end_date(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _open_subject_picker(callback, manager, "end_date")


async def edit_subject_from_review(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _open_subject_picker(callback, manager, "review")


async def select_vacation_subject(
    _callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    selected = next(
        (
            student
            for student in manager.dialog_data.get("picker_items", [])
            if str(student["id"]) == item
        ),
        None,
    )
    if selected is None:
        manager.dialog_data["error"] = t("bot.vacations.error_select_student")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        subject_id=item,
        subject_label=selected["display_label"],
        edit_flow="create",
        resolution=None,
        error="",
    )
    await _return_from_subject_picker(manager)


async def choose_personal_vacation(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(
        subject_id=manager.dialog_data["account_id"],
        subject_label=t("bot.vacations.personal_subject"),
        resolution=None,
        error="",
    )
    await _return_from_subject_picker(manager)


async def cancel_subject_picker(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await _return_from_subject_picker(manager)


async def previous_students(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _change_student_page(callback, manager, -STUDENT_PAGE_SIZE)


async def next_students(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _change_student_page(callback, manager, STUDENT_PAGE_SIZE)


async def _change_student_page(
    callback: CallbackQuery, manager: DialogManager, offset: int
) -> None:
    skip = max(0, int(manager.dialog_data.get("picker_skip", 0)) + offset)
    await _load_student_page(callback, manager, skip)


async def previous_vacations(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(
        callback,
        manager,
        max(0, int(manager.dialog_data["skip"]) - VACATION_PAGE_SIZE),
    )


async def next_vacations(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(
        callback,
        manager,
        int(manager.dialog_data["skip"]) + VACATION_PAGE_SIZE,
    )


async def select_vacation(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Vacation management requires a private chat")
    selected = next(
        (
            entry
            for entry in manager.dialog_data.get("items", [])
            if str(entry["id"]) == item
        ),
        None,
    )
    if selected is None:
        manager.dialog_data["error"] = t("bot.vacations.error_reload_select")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    try:
        detail = await backend(manager).read_management_detail(
            callback.from_user.id,
            callback.message.chat.id,
            "vacations",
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
    )
    await manager.switch_to(VacationScreens.detail, show_mode=ShowMode.EDIT)


async def begin_edit(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    detail = _detail(manager)
    timezone = ZoneInfo(manager.dialog_data["viewer_timezone"])
    start = detail.start.astimezone(timezone)
    manager.dialog_data.update(
        form_action="edit",
        edit_flow="edit",
        subject_id=str(detail.user_id),
        subject_label=detail.subject_label,
        start_date=start.date().isoformat(),
        end_date=_inclusive_end_date(
            detail.end, manager.dialog_data["viewer_timezone"]
        ).isoformat(),
        resolution=None,
        date_field=None,
        pending_date=None,
        date_confirmation=None,
        field_return_state=None,
        error="",
        warning="",
        notice="",
        needs_reload=False,
        outcome_unknown=False,
    )
    await manager.switch_to(VacationScreens.review, show_mode=ShowMode.EDIT)


async def _begin_date_input(
    manager: DialogManager, field: str, *, return_to: str | None = None
) -> None:
    updates: dict[str, Any] = {"date_field": field, "error": "", "resolution": None}
    if return_to is not None:
        updates["field_return_state"] = return_to
    manager.dialog_data.update(updates)
    state = (
        VacationScreens.start_date
        if field == "start_date"
        else VacationScreens.end_date
    )
    await manager.switch_to(state, show_mode=ShowMode.EDIT)


async def start_date_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    await _date_input(message, manager, value, "start_date")


async def end_date_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    await _date_input(message, manager, value, "end_date")


async def _date_input(
    message: Message, manager: DialogManager, value: str, field: str
) -> None:
    try:
        parsed = _parse_local_date(manager, value)
        other_date = manager.dialog_data.get(
            "end_date" if field == "start_date" else "start_date"
        )
        if other_date is not None:
            existing_date = date.fromisoformat(other_date)
            if field == "start_date" and parsed.value > existing_date:
                raise ValueError(t("bot.vacations.error_start_after_end"))
            if field == "end_date" and parsed.value < existing_date:
                raise ValueError(t("bot.vacations.error_end_before_start"))
    except ValueError as exc:
        manager.dialog_data["error"] = str(exc)
        manager.show_mode = ShowMode.EDIT
        return
    manager.dialog_data.update(
        pending_date=parsed.value.isoformat(),
        date_field=field,
        date_confirmation=format_schedule_date_confirmation(parsed),
        error="",
    )
    if parsed.requires_confirmation:
        await delete_accepted_date_message(message, manager)
        await manager.switch_to(VacationScreens.confirm_date, show_mode=ShowMode.EDIT)
    else:
        await _accept_date(manager, message)


async def date_input_error(
    _message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    error: ValueError,
) -> None:
    manager.dialog_data["error"] = str(error)
    manager.show_mode = ShowMode.EDIT


async def confirm_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _accept_date(manager)


async def change_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    field = manager.dialog_data.get("date_field", "start_date")
    await _begin_date_input(manager, field)


async def back_from_field_editor(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    return_to = data.get("field_return_state")
    states = {
        "review": VacationScreens.review,
        "start_date": VacationScreens.start_date,
        "end_date": VacationScreens.end_date,
    }
    state = states.get(str(return_to), VacationScreens.menu)
    if state == VacationScreens.start_date:
        data["field_return_state"] = "menu"
    data.update(error="", pending_date=None, date_confirmation=None)
    await manager.switch_to(state, show_mode=ShowMode.EDIT)


async def _accept_date(manager: DialogManager, message: Message | None = None) -> None:
    field = manager.dialog_data["date_field"]
    manager.dialog_data.update(
        {
            field: manager.dialog_data["pending_date"],
            "error": "",
            "resolution": None,
            "pending_date": None,
            "date_confirmation": None,
        }
    )
    if message is not None:
        await delete_accepted_date_message(message, manager)
    if manager.dialog_data.get("field_return_state") == "review":
        await manager.switch_to(VacationScreens.review, show_mode=ShowMode.EDIT)
    elif field == "start_date" and manager.dialog_data.get("edit_flow") == "create":
        manager.dialog_data["field_return_state"] = "start_date"
        await manager.switch_to(VacationScreens.end_date, show_mode=ShowMode.EDIT)
    else:
        await manager.switch_to(VacationScreens.review, show_mode=ShowMode.EDIT)


async def edit_start_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _begin_date_input(manager, "start_date", return_to="review")


async def edit_end_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _begin_date_input(manager, "end_date", return_to="review")


def _local_interval(data: dict[str, Any]) -> tuple[datetime, datetime]:
    start_date = date.fromisoformat(data["start_date"])
    end_date = date.fromisoformat(data["end_date"])
    if end_date < start_date:
        raise ValueError(t("bot.vacations.error_end_before_start"))
    try:
        exclusive_end = end_date + timedelta(days=1)
    except OverflowError as exc:
        raise ValueError(t("bot.vacations.error_end_out_of_range")) from exc
    return datetime.combine(start_date, time.min), datetime.combine(
        exclusive_end, time.min
    )


async def review_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    try:
        _local_interval(data)
        timezone = data["viewer_timezone"]
        interval = t(
            "bot.vacations.review_interval",
            first=_format_date(date.fromisoformat(data["start_date"]), timezone),
            last=_format_date(date.fromisoformat(data["end_date"]), timezone),
            timezone=timezone,
        )
        valid = True
    except (KeyError, TypeError, ValueError) as exc:
        interval = str(exc)
        valid = False
    return {
        "subject_label": escape(
            str(data.get("subject_label") or t("bot.vacations.subject_fallback"))
        ),
        "review": escape(interval),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "notice": escape(str(data.get("notice", ""))),
        "is_create": data.get("form_action") == "create",
        "can_submit": (
            valid
            and not data.get("submitting")
            and not data.get("needs_reload")
            and not data.get("outcome_unknown")
        ),
        "can_edit": not data.get("submitting")
        and not data.get("needs_reload")
        and not data.get("outcome_unknown"),
        "can_change_subject": bool(data.get("is_teacher"))
        and data.get("form_action") == "create"
        and not data.get("submitting")
        and not data.get("needs_reload")
        and not data.get("outcome_unknown"),
    }


async def submit_vacation(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Vacation management requires a private chat")
    data = manager.dialog_data
    if (
        data.get("submitting")
        or data.get("needs_reload")
        or data.get("outcome_unknown")
    ):
        return
    try:
        local_start, local_end = _local_interval(data)
        resolution = await backend(manager).resolve_local_interval(
            callback.from_user.id,
            callback.message.chat.id,
            local_start,
            local_end,
        )
        user_id = UUID(data["subject_id"])
        payload: EventCreatePayload | EventUpdatePayload
        method: Literal["POST", "PUT"]
        if data["form_action"] == "create":
            payload = EventCreatePayload(
                start=resolution.start.utc,
                end=resolution.end.utc,
                user_id=user_id,
                event_type="VACATION",
            )
            method = "POST"
            event_id = None
            revision = None
        else:
            detail = _detail(manager)
            payload = EventUpdatePayload(
                start=resolution.start.utc,
                end=resolution.end.utc,
                user_id=user_id,
                event_type="VACATION",
            )
            method = "PUT"
            event_id = detail.id
            revision = detail.revision
    except (BackendError, BackendUnavailable, ValueError, ValidationError) as exc:
        data.update(error=str(exc), submitting=False)
        await manager.show(show_mode=ShowMode.EDIT)
        return

    data.update(
        submitting=True, error="", resolution=resolution.model_dump(mode="json")
    )
    try:
        await backend(manager).write_management_event(
            method,
            "vacations",
            callback.from_user.id,
            callback.message.chat.id,
            payload,
            EventWriteResult,
            event_id=event_id,
            revision=revision,
        )
    except BackendOutcomeUnknown:
        warning = t("bot.vacations.save_unknown_warning")
        data.update(
            submitting=False,
            outcome_unknown=True,
            error="",
            warning="",
            notice="",
        )
        await _load_page(callback, manager, int(data.get("skip", 0)))
        manager.dialog_data["warning"] = warning
        return
    except BackendError as exc:
        stale = exc.code == "stale_event_revision" or exc.status == 409
        data.update(
            submitting=False,
            needs_reload=stale,
            error=str(exc),
            notice="",
        )
        if stale:
            data["notice"] = t("bot.vacations.changed_elsewhere_save")
            await _reload_detail(callback, manager)
        else:
            await manager.show(show_mode=ShowMode.EDIT)
        return
    except BackendUnavailable as exc:
        data.update(submitting=False, error=str(exc))
        await manager.show(show_mode=ShowMode.EDIT)
        return

    data.update(
        submitting=False,
        outcome_unknown=False,
        needs_reload=False,
        notice=t("bot.vacations.updated_notice")
        if method == "PUT"
        else t("bot.vacations.created_notice"),
        error="",
        warning="",
    )
    if method == "PUT":
        await _reload_detail(callback, manager)
    else:
        await _load_page(callback, manager, int(data.get("skip", 0)))


async def begin_delete(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(
        error="",
        notice="",
        needs_reload=False,
        outcome_unknown=False,
    )
    await manager.switch_to(VacationScreens.confirm_delete, show_mode=ShowMode.EDIT)


async def confirm_delete(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Vacation management requires a private chat")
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
            "vacations",
            detail.id,
            callback.from_user.id,
            callback.message.chat.id,
            revision=detail.revision,
        )
    except BackendOutcomeUnknown:
        warning = t("bot.vacations.delete_unknown_warning")
        data.update(
            submitting=False,
            outcome_unknown=True,
            warning="",
            notice="",
        )
        await _load_page(callback, manager, int(data.get("skip", 0)))
        manager.dialog_data["warning"] = warning
        return
    except BackendError as exc:
        stale = exc.code == "stale_event_revision" or exc.status == 409
        data.update(
            submitting=False,
            needs_reload=stale,
            error=str(exc),
        )
        if stale:
            data["notice"] = t("bot.vacations.changed_elsewhere_delete")
            await _reload_detail(callback, manager)
        else:
            await manager.show(show_mode=ShowMode.EDIT)
        return
    except BackendUnavailable as exc:
        data.update(submitting=False, error=str(exc))
        await manager.show(show_mode=ShowMode.EDIT)
        return
    data.update(
        submitting=False,
        needs_reload=False,
        outcome_unknown=False,
        notice=t("bot.vacations.deleted_notice"),
        error="",
    )
    await _load_page(callback, manager, int(data.get("skip", 0)))


async def _reload_detail(callback: CallbackQuery, manager: DialogManager) -> None:
    if callback.message is None:
        raise ValueError("Vacation management requires a private chat")
    data = manager.dialog_data
    old_detail = _detail(manager)
    try:
        detail = await backend(manager).read_management_detail(
            callback.from_user.id,
            callback.message.chat.id,
            "vacations",
            old_detail.id,
        )
    except (BackendError, BackendUnavailable) as exc:
        data.update(
            error=str(exc),
            needs_reload=True,
            warning=t("bot.vacations.refresh_failed_warning"),
            notice="",
        )
        await manager.switch_to(VacationScreens.detail, show_mode=ShowMode.EDIT)
        return
    data.update(
        detail=detail.model_dump(mode="json"),
        needs_reload=False,
        outcome_unknown=False,
        error="",
        warning="",
    )
    await manager.switch_to(VacationScreens.detail, show_mode=ShowMode.EDIT)


async def reload_vacations(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if manager.dialog_data.get("outcome_unknown"):
        await _load_page(callback, manager, int(manager.dialog_data.get("skip", 0)))
        return
    await _reload_detail(callback, manager)


async def back_to_menu(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(callback, manager, int(manager.dialog_data.get("skip", 0)))


async def back_to_list(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _load_page(callback, manager, int(manager.dialog_data.get("skip", 0)))


async def cancel_delete(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.switch_to(VacationScreens.detail, show_mode=ShowMode.EDIT)


async def return_home(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await open_home(manager, SessionView.model_validate(manager.dialog_data["view"]))


async def list_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    items = [EventManagementItem.model_validate(item) for item in data.get("items", [])]
    skip = int(data.get("skip", 0))
    total = int(data.get("total", 0))
    return {
        "events": [
            (
                _vacation_label(item, data["viewer_timezone"], data["account_id"]),
                str(item.id),
            )
            for item in items
        ],
        "empty_state": t("bot.vacations.empty_list") if total == 0 else "",
        "timezone": escape(data["viewer_timezone"]),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "notice": escape(str(data.get("notice", ""))),
        "has_previous": skip > 0,
        "has_next": skip + len(items) < total,
        "can_reload": bool(data.get("outcome_unknown")),
    }


async def subject_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    skip = int(data.get("picker_skip", 0))
    items = data.get("picker_items", [])
    total = int(data.get("picker_total", len(items)))
    return {
        "students": [
            (escape(str(item["display_label"])), str(item["id"])) for item in items
        ],
        "page": (
            t(
                "bot.vacations.students_page",
                first=skip + 1,
                last=min(skip + len(items), total),
                total=total,
            )
            if total
            else t("bot.vacations.no_students")
        ),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "subject_label": escape(
            str(data.get("subject_label") or t("bot.vacations.personal_subject"))
        ),
        "has_previous": skip > 0,
        "has_next": skip + len(items) < total,
    }


async def detail_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    detail = EventManagementDetail.model_validate(data["detail"])
    timezone = data["viewer_timezone"]
    first = detail.start.astimezone(ZoneInfo(timezone)).date()
    inclusive_end = _inclusive_end_date(detail.end, timezone)
    return {
        "detail_text": escape(
            t(
                "bot.vacations.detail_text",
                subject=detail.subject_label,
                first=_format_date(first, timezone),
                last=_format_date(inclusive_end, timezone),
                timezone=timezone,
            )
            + "\n"
            + t("bot.vacations.detail_hides_events")
        ),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "notice": escape(str(data.get("notice", ""))),
        "can_manage": not data.get("needs_reload") and not data.get("outcome_unknown"),
        "can_reload": bool(data.get("needs_reload") or data.get("outcome_unknown")),
    }


async def delete_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    return {
        "warning": t("bot.vacations.delete_warning"),
        "feedback": feedback_block(
            error=str(dialog_manager.dialog_data.get("error", "")),
            warning=str(dialog_manager.dialog_data.get("warning", "")),
        ),
        "can_confirm": not dialog_manager.dialog_data.get("submitting")
        and not dialog_manager.dialog_data.get("needs_reload")
        and not dialog_manager.dialog_data.get("outcome_unknown"),
    }


def _date_prompt_data(data: dict[str, Any], prompt_key: str) -> dict[str, Any]:
    return {
        "prompt": t(prompt_key, hint=t("bot.vacations.date_format_hint")),
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "can_change_subject": bool(data.get("is_teacher"))
        and data.get("form_action") == "create",
    }


async def start_date_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    return _date_prompt_data(
        dialog_manager.dialog_data, "bot.vacations.start_date_prompt"
    )


async def end_date_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    return _date_prompt_data(
        dialog_manager.dialog_data, "bot.vacations.end_date_prompt"
    )


async def confirmation_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    return {
        "confirmation": escape(
            str(dialog_manager.dialog_data.get("date_confirmation", ""))
        ),
        "feedback": feedback_block(
            error=str(dialog_manager.dialog_data.get("error", "")),
            warning=str(dialog_manager.dialog_data.get("warning", "")),
        ),
    }


def build_vacation_dialog() -> Dialog:
    return Dialog(
        Window(
            Format(
                "{feedback}Vacations hide overlapping events but do not delete them.\n"
                "{empty_state}\n{notice}\nTimezone: {timezone}"
            ),
            Column(
                Select(
                    Format("{item[0]}"),
                    id="vacation",
                    item_id_getter=lambda item: item[1],
                    items="events",
                    on_click=select_vacation,
                )
            ),
            Row(
                Button(
                    Const(t("bot.vacations.previous_button")),
                    id="previous",
                    on_click=previous_vacations,
                    when="has_previous",
                ),
                Button(
                    Const(t("bot.vacations.next_button")),
                    id="next",
                    on_click=next_vacations,
                    when="has_next",
                ),
            ),
            Button(
                Const(t("bot.vacations.add_button")), id="add", on_click=begin_create
            ),
            Button(
                Const(t("bot.vacations.reload_button")),
                id="reload",
                on_click=reload_vacations,
                when="can_reload",
            ),
            Button(
                Const(t("bot.vacations.home_button")), id="home", on_click=return_home
            ),
            state=VacationScreens.menu,
            getter=list_data,
        ),
        Window(
            Format(
                template(
                    "bot.vacations.list_window", "feedback", "subject_label", "page"
                )
            ),
            Column(
                Select(
                    Format("{item[0]}"),
                    id="student",
                    item_id_getter=lambda item: item[1],
                    items="students",
                    on_click=select_vacation_subject,
                )
            ),
            Button(
                Const(t("bot.vacations.personal_subject")),
                id="personal",
                on_click=choose_personal_vacation,
            ),
            Row(
                Button(
                    Const(t("bot.vacations.previous_button")),
                    id="previous",
                    on_click=previous_students,
                    when="has_previous",
                ),
                Button(
                    Const(t("bot.vacations.next_button")),
                    id="next",
                    on_click=next_students,
                    when="has_next",
                ),
            ),
            Button(
                Const(t("bot.common.back")), id="back", on_click=cancel_subject_picker
            ),
            state=VacationScreens.subject,
            getter=subject_data,
        ),
        Window(
            Format(
                template(
                    "bot.vacations.detail_window", "feedback", "detail_text", "notice"
                )
            ),
            Button(
                Const(t("bot.vacations.edit_button")),
                id="edit",
                on_click=begin_edit,
                when="can_manage",
            ),
            Button(
                Const(t("bot.vacations.delete_button")),
                id="delete",
                on_click=begin_delete,
                when="can_manage",
            ),
            Button(
                Const(t("bot.vacations.reload_one_button")),
                id="reload",
                on_click=reload_vacations,
                when="can_reload",
            ),
            Button(
                Const(t("bot.vacations.back_to_list_button")),
                id="list",
                on_click=back_to_list,
            ),
            state=VacationScreens.detail,
            getter=detail_data,
        ),
        Window(
            Format(template("bot.vacations.prompt_window", "feedback", "prompt")),
            TextInput(
                "start_date",
                on_success=start_date_input,
                on_error=date_input_error,
            ),
            Button(
                Const(t("bot.vacations.change_assignee_button")),
                id="change_assignee",
                on_click=edit_subject_from_start_date,
                when="can_change_subject",
            ),
            Button(
                Const(t("bot.common.back")), id="back", on_click=back_from_field_editor
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_menu),
            state=VacationScreens.start_date,
            getter=start_date_data,
        ),
        Window(
            Format(
                template(
                    "bot.vacations.confirm_date_window", "feedback", "confirmation"
                )
            ),
            Button(
                Const(t("bot.vacations.confirm_date_button")),
                id="confirm",
                on_click=confirm_date,
            ),
            Button(
                Const(t("bot.vacations.change_date_button")),
                id="change",
                on_click=change_date,
            ),
            Button(
                Const(t("bot.common.back")), id="back", on_click=back_from_field_editor
            ),
            state=VacationScreens.confirm_date,
            getter=confirmation_data,
        ),
        Window(
            Format(template("bot.vacations.prompt_window", "feedback", "prompt")),
            TextInput("end_date", on_success=end_date_input, on_error=date_input_error),
            Button(
                Const(t("bot.vacations.change_assignee_button")),
                id="change_assignee",
                on_click=edit_subject_from_end_date,
                when="can_change_subject",
            ),
            Button(
                Const(t("bot.common.back")), id="back", on_click=back_from_field_editor
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_menu),
            state=VacationScreens.end_date,
            getter=end_date_data,
        ),
        Window(
            Format(
                template(
                    "bot.vacations.review_window",
                    "feedback",
                    "subject_label",
                    "review",
                    "notice",
                )
            ),
            Button(
                Const(t("bot.vacations.save_button")),
                id="submit",
                on_click=submit_vacation,
                when="can_submit",
            ),
            Button(
                Const(t("bot.vacations.change_start_button")),
                id="edit_date",
                on_click=edit_start_date,
                when="can_edit",
            ),
            Button(
                Const(t("bot.vacations.change_end_button")),
                id="edit_end",
                on_click=edit_end_date,
                when="can_edit",
            ),
            Button(
                Const(t("bot.vacations.change_assignee_button")),
                id="edit_subject",
                on_click=edit_subject_from_review,
                when="can_change_subject",
            ),
            Button(
                Const(t("bot.vacations.reload_one_button")),
                id="reload",
                on_click=reload_vacations,
                when="can_reload",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_menu),
            state=VacationScreens.review,
            getter=review_data,
        ),
        Window(
            Format(template("bot.vacations.delete_window", "feedback", "warning")),
            Button(
                Const(t("bot.vacations.confirm_delete_button")),
                id="confirm",
                on_click=confirm_delete,
                when="can_confirm",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=cancel_delete),
            state=VacationScreens.confirm_delete,
            getter=delete_data,
        ),
        on_start=vacation_started,
    )
