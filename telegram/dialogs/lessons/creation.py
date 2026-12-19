from datetime import date, datetime, time, timedelta
from html import escape
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram_dialog import Dialog, DialogManager, ShowMode, StartMode, Window
from aiogram_dialog.widgets.input import ManagedTextInput, TextInput
from aiogram_dialog.widgets.kbd import Button, Column, Row, Select
from aiogram_dialog.widgets.text import Const, Format
from pydantic import ValidationError

from i18n import plural, t, template
from telegram.api import (
    BackendError,
    BackendOutcomeUnknown,
    BackendUnavailable,
    EventCreatePayload,
    EventWriteResult,
    LocalIntervalResolution,
    RecurrentEventCreatePayload,
    RecurrentEventWriteResult,
    SessionView,
    StudentPickerPage,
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
    WEEKDAY_CHOICES,
    ParsedScheduleDate,
    combine_schedule_date_time,
    format_duration,
    format_human_date,
    format_local_interval_in_timezone,
    format_local_interval_review,
    format_schedule_date_confirmation,
    next_weekday_strictly_after,
    parse_integer,
    parse_schedule_date,
    parse_schedule_time,
)
from telegram.shared.pagination import page_count, page_label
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

STUDENT_PAGE_SIZE = 20


class LessonScreens(StatesGroup):
    subject = State()
    kind = State()
    duration = State()
    duration_input = State()
    start_date = State()
    weekday = State()
    confirm_start_date = State()
    start_time = State()
    manual_time = State()
    cutoff_date = State()
    confirm_cutoff_date = State()
    review = State()
    unavailable = State()


async def open_lesson_creation(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Lesson creation requires a private chat")
    view = SessionView.model_validate(manager.dialog_data["view"])
    if view.account.role not in {"TEACHER", "STUDENT"}:
        raise ValueError("This account cannot create lessons")

    data: dict[str, Any] = {
        "view": view.model_dump(mode="json"),
        "is_teacher": view.account.role == "TEACHER",
        "account_id": str(view.account.id),
        "viewer_timezone": view.account.timezone,
        "subject_id": None,
        "subject_label": None,
        "kind": None,
        "duration_minutes": None,
        "custom_duration": False,
        "start_date": None,
        "resolution": None,
        "cutoff_date": None,
        "interval_end": None,
        "error": "",
        "warning": "",
        "submitted": False,
        "submitting": False,
        "outcome_unknown": False,
        "needs_schedule_reload": False,
        "slot_options": [],
        "slot_skip": 0,
        "slots_failed": False,
    }
    reset_slot_step(data)

    try:
        client = backend(manager)
        if view.account.role == "TEACHER":
            if view.teacher is None:
                raise BackendUnavailable()
            data.update(
                teacher_id=str(view.account.id),
                teacher_timezone=view.account.timezone,
                default_duration=view.teacher.lesson_length,
                duration_minutes=view.teacher.lesson_length,
                between_lessons_break=view.teacher.between_lessons_break,
                subject_id=str(view.account.id),
                subject_label=t("bot.lessons.personal_subject"),
            )
            state = LessonScreens.kind
        else:
            context = await client.read_teacher_booking_context(
                callback.from_user.id, callback.message.chat.id
            )
            if context.teacher_id != view.account.teacher_id:
                raise BackendUnavailable()
            data.update(
                subject_id=str(view.account.id),
                subject_label=t("bot.lessons.my_subject"),
                teacher_id=str(context.teacher_id),
                teacher_timezone=context.timezone,
                default_duration=context.lesson_length,
                duration_minutes=context.lesson_length,
            )
            state = LessonScreens.kind
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
        state = LessonScreens.unavailable

    await manager.start(
        state,
        data=data,
        mode=StartMode.NORMAL,
        show_mode=ShowMode.EDIT,
    )


def _store_picker_page(
    data: dict[str, Any], page: StudentPickerPage, skip: int
) -> None:
    data.update(
        picker_items=[item.model_dump(mode="json") for item in page.items],
        picker_total=page.total,
        picker_skip=skip,
    )


async def lesson_started(start_data: Any, manager: DialogManager) -> None:
    manager.dialog_data.clear()
    manager.dialog_data.update(start_data)


async def lesson_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    reference_date = datetime.now(ZoneInfo(data["viewer_timezone"])).date()
    resolution_data = data.get("resolution")
    review = ""
    if resolution_data is not None:
        try:
            resolution = _resolution(resolution_data)
            lesson_end = resolution.start.utc + timedelta(
                minutes=int(data["duration_minutes"])
            )
            interval = format_local_interval_in_timezone(
                resolution.start.utc,
                lesson_end,
                data["viewer_timezone"],
                reference_date=reference_date,
                weekday=True,
            )
            review = t(
                "bot.lessons.review_new_lesson",
                interval=interval,
                timezone=data["viewer_timezone"],
            )
        except KeyError, TypeError, ValueError:
            review = t("bot.lessons.review_invalid_interval")
        except OverflowError:
            review = t("bot.lessons.review_invalid_interval")

    if data.get("kind") == "weekly":
        teacher_timezone_note = (
            t(
                "bot.lessons.teacher_timezone_note",
                timezone=data["teacher_timezone"],
            )
            if data["teacher_timezone"] != data["viewer_timezone"]
            else ""
        )
        cutoff_data = data.get("interval_end")
        if cutoff_data is None:
            review += t(
                "bot.lessons.review_weekly_no_end",
                teacher_timezone_note=teacher_timezone_note,
            )
        else:
            inclusive_end_date = date.fromisoformat(
                data.get("cutoff_date")
                or (
                    datetime.fromisoformat(cutoff_data)
                    .astimezone(ZoneInfo(data["viewer_timezone"]))
                    .date()
                    - timedelta(days=1)
                ).isoformat()
            )
            review += t(
                "bot.lessons.review_weekly_through",
                date=format_human_date(
                    inclusive_end_date, reference_date=reference_date, weekday=True
                ),
                teacher_timezone_note=teacher_timezone_note,
            )
    if data.get("custom_duration"):
        review += t("bot.lessons.review_custom_duration")
    if resolution_data is not None and data.get("is_teacher"):
        try:
            break_minutes = int(data["between_lessons_break"])
            if break_minutes == 0:
                review += (
                    t("bot.lessons.review_no_break_each")
                    if data.get("kind") == "weekly"
                    else t("bot.lessons.review_no_break_this")
                )
            else:
                if data.get("kind") == "weekly":
                    review += t(
                        "bot.lessons.review_autobreak_each",
                        duration=format_duration(break_minutes),
                    )
                else:
                    review += t(
                        "bot.lessons.review_autobreak_new",
                        duration=format_duration(break_minutes),
                    )
        except KeyError, TypeError, ValueError, OverflowError:
            review += t("bot.lessons.review_break_unavailable")

    items = data.get("picker_items", [])
    total = int(data.get("picker_total", 0))
    skip = int(data.get("picker_skip", 0))
    picker_label = page_label(
        skip // STUDENT_PAGE_SIZE + 1,
        page_count(total, STUDENT_PAGE_SIZE),
        plural("bot.lessons.students_total", total, total=total),
    )
    students = [(escape(item["display_label"]), str(item["id"])) for item in items]

    start_date = data.get("start_date")
    cutoff_date = data.get("cutoff_date")
    duration_minutes = int(
        data.get("duration_minutes") or data.get("default_duration", 0)
    )
    duration_summary = (
        t(
            "bot.lessons.duration_selected",
            duration=format_duration(duration_minutes),
        )
        if data.get("custom_duration")
        else t(
            "bot.lessons.duration_default",
            duration=format_duration(duration_minutes),
        )
    )
    if data.get("is_teacher") and data.get("subject_id") == data.get("account_id"):
        kind_assignee_text = t("bot.lessons.assigned_to_you_personal")
    else:
        kind_assignee_text = t(
            "bot.lessons.assigned_to",
            subject=data.get("subject_label") or t("bot.lessons.you"),
        )
    slot_date = (
        format_human_date(
            date.fromisoformat(start_date), reference_date=reference_date, weekday=True
        )
        if start_date
        else ""
    )
    if data.get("slots_failed"):
        slot_prompt = t("bot.lessons.slot_retry_prompt")
    elif data.get("slot_options"):
        slot_prompt = t("bot.lessons.slot_choose_prompt", date=slot_date)
    elif start_date:
        slot_prompt = t("bot.lessons.slot_no_free", date=slot_date)
    else:
        slot_prompt = ""
    return {
        **slot_picker_data(data),
        "slot_prompt": slot_prompt,
        "slots_failed": bool(data.get("slots_failed")),
        "can_enter_manually": bool(
            data.get("slots_failed") or data.get("slot_options")
        ),
        "students": students,
        "picker_page": f"\n{picker_label}" if picker_label else "",
        "personal_label": t("bot.lessons.personal_label"),
        "default_duration": format_duration(int(data.get("default_duration") or 0)),
        "duration_summary": duration_summary,
        "kind_assignee_text": kind_assignee_text,
        "has_previous_students": skip > 0,
        "has_next_students": skip + len(items) < total,
        "feedback": feedback_block(
            error=str(data.get("error", "")),
            warning=str(data.get("warning", "")),
        ),
        "subject_label": escape(str(data.get("subject_label") or "")),
        "review": escape(review),
        "start_date_confirmation": escape(
            format_schedule_date_confirmation(
                ParsedScheduleDate(
                    date.fromisoformat(start_date),
                    inferred_year=True,
                    reference_date=reference_date,
                ),
                weekday=True,
            )
            if start_date
            else ""
        ),
        "cutoff_date_confirmation": escape(
            format_schedule_date_confirmation(
                ParsedScheduleDate(
                    date.fromisoformat(cutoff_date),
                    inferred_year=True,
                    reference_date=reference_date,
                ),
                weekday=True,
            )
            if cutoff_date
            else ""
        ),
        "can_submit": (
            not data.get("submitted")
            and not data.get("submitting")
            and not data.get("needs_schedule_reload")
            and not data.get("cutoff_invalid")
        ),
        "can_edit": (
            not data.get("submitted")
            and not data.get("submitting")
            and not data.get("needs_schedule_reload")
        ),
        "can_edit_duration": (
            not data.get("submitted")
            and not data.get("submitting")
            and not data.get("needs_schedule_reload")
            and bool(data.get("is_teacher"))
        ),
        "can_edit_subject": (
            not data.get("submitted")
            and not data.get("submitting")
            and not data.get("needs_schedule_reload")
            and bool(data.get("is_teacher"))
        ),
        "can_edit_cutoff": (
            not data.get("submitted")
            and not data.get("submitting")
            and not data.get("needs_schedule_reload")
            and data.get("kind") == "weekly"
        ),
        "can_reload": bool(
            data.get("outcome_unknown") or data.get("needs_schedule_reload")
        ),
    }


async def select_student(
    _callback: CallbackQuery, _widget: Select[str], manager: DialogManager, item: str
) -> None:
    if not manager.dialog_data.get("is_teacher"):
        raise ValueError("Only teachers can change the lesson assignee.")
    selected = next(
        (
            student
            for student in manager.dialog_data.get("picker_items", [])
            if str(student["id"]) == item
        ),
        None,
    )
    if selected is None:
        manager.dialog_data["error"] = t("bot.lessons.select_student_current_page")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        subject_id=item,
        subject_label=selected["display_label"],
        error="",
    )
    await _return_from_subject_picker(manager)


async def choose_personal_lesson(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if not manager.dialog_data.get("is_teacher"):
        raise ValueError("Only teachers can change the lesson assignee.")
    manager.dialog_data.update(
        subject_id=manager.dialog_data["account_id"],
        subject_label=t("bot.lessons.personal_subject"),
        error="",
    )
    await _return_from_subject_picker(manager)


async def cancel_subject_picker(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await _return_from_subject_picker(manager)


async def _return_from_subject_picker(manager: DialogManager) -> None:
    return_to = manager.dialog_data.pop("subject_return_state", "kind")
    state = LessonScreens.review if return_to == "review" else LessonScreens.kind
    await manager.switch_to(state, show_mode=ShowMode.EDIT)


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
    if callback.message is None:
        raise ValueError("Student selection requires a private chat")
    data = manager.dialog_data
    skip = max(0, int(data.get("picker_skip", 0)) + offset)
    try:
        page = await backend(manager).read_student_picker(
            callback.from_user.id,
            callback.message.chat.id,
            skip=skip,
            limit=STUDENT_PAGE_SIZE,
        )
    except BackendError as exc:
        data["error"] = str(exc)
    except BackendUnavailable as exc:
        data["error"] = str(exc)
    else:
        _store_picker_page(data, page, skip)
        data["error"] = ""
    await manager.show(show_mode=ShowMode.EDIT)


async def choose_once(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _choose_kind(manager, "once")


async def choose_weekly(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _choose_kind(manager, "weekly")


def _start_date_state(manager: DialogManager) -> State:
    # Weekly lessons pick a weekday; one-time lessons type a date.
    if manager.dialog_data.get("kind") == "weekly":
        return LessonScreens.weekday
    return LessonScreens.start_date


async def _choose_kind(manager: DialogManager, kind: str) -> None:
    manager.dialog_data.update(kind=kind, error="")
    await manager.switch_to(_start_date_state(manager), show_mode=ShowMode.EDIT)


async def use_default_duration(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if not manager.dialog_data.get("is_teacher"):
        raise ValueError("Only teachers can change the lesson duration.")
    manager.dialog_data.update(
        duration_minutes=manager.dialog_data["default_duration"],
        custom_duration=False,
        error="",
    )
    await _return_from_duration_edit(manager)


async def custom_duration(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if not manager.dialog_data.get("is_teacher"):
        raise ValueError("Only teachers can change the lesson duration.")
    manager.dialog_data["error"] = ""
    await manager.switch_to(LessonScreens.duration_input, show_mode=ShowMode.EDIT)


async def duration_input(
    _message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if not manager.dialog_data.get("is_teacher"):
        raise ValueError("Only teachers can change the lesson duration.")
    try:
        minutes = parse_integer(value)
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(duration_minutes=minutes, custom_duration=True, error="")
    await _return_from_duration_edit(manager)


async def cancel_duration_edit(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await _return_from_duration_edit(manager)


async def _return_from_duration_edit(manager: DialogManager) -> None:
    return_to = manager.dialog_data.pop("duration_return_state", "start_date")
    state = (
        LessonScreens.review if return_to == "review" else _start_date_state(manager)
    )
    await manager.switch_to(state, show_mode=ShowMode.EDIT)


async def select_weekday(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Lesson creation requires a private chat")
    today = datetime.now(ZoneInfo(manager.dialog_data["viewer_timezone"])).date()
    start = next_weekday_strictly_after(today, int(item))
    manager.dialog_data.update(
        start_date=start.isoformat(),
        resolution=None,
        error="",
    )
    await _open_time_picker(manager, callback.from_user.id, callback.message.chat.id)


async def start_date_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    try:
        parsed = _parse_local_date(manager, value)
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        start_date=parsed.value.isoformat(),
        error="",
    )
    await delete_accepted_date_message(message, manager)
    if parsed.requires_confirmation:
        await manager.switch_to(
            LessonScreens.confirm_start_date, show_mode=ShowMode.EDIT
        )
        return
    if message.from_user is None:
        raise ValueError("Lesson creation requires a private chat")
    await _open_time_picker(manager, message.from_user.id, message.chat.id)


async def confirm_start_date(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Lesson creation requires a private chat")
    await _open_time_picker(manager, callback.from_user.id, callback.message.chat.id)


async def _open_time_picker(
    manager: DialogManager, sender_id: int, chat_id: int
) -> None:
    data = manager.dialog_data
    is_teacher = bool(data.get("is_teacher"))
    try:
        result = await backend(manager).read_available_start_times(
            sender_id,
            chat_id,
            day=date.fromisoformat(data["start_date"]),
            event_type="LESSON",
            step_minutes=int(data["slot_step"]),
            duration_minutes=int(data["duration_minutes"]) if is_teacher else None,
            subject_id=UUID(data["subject_id"]) if is_teacher else None,
        )
    except (BackendError, BackendUnavailable) as exc:
        clear_slots(data)
        data.update(slots_failed=True, error=str(exc))
    else:
        store_slots(data, result.slots, result.timezone)
        data.update(slots_failed=False, error="")
    await manager.switch_to(LessonScreens.start_time, show_mode=ShowMode.EDIT)


async def select_slot(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Lesson creation requires a private chat")
    slot = find_slot(manager.dialog_data, item)
    if slot is None:
        manager.dialog_data["error"] = t("bot.lessons.choose_time_current_list")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _apply_start_time(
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
        raise ValueError("Lesson creation requires a private chat")
    toggle_slot_step(manager.dialog_data)
    await _open_time_picker(manager, callback.from_user.id, callback.message.chat.id)


async def retry_slots(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Lesson creation requires a private chat")
    await _open_time_picker(manager, callback.from_user.id, callback.message.chat.id)


async def open_manual_time(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(LessonScreens.manual_time, show_mode=ShowMode.EDIT)


async def back_to_slots(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(LessonScreens.start_time, show_mode=ShowMode.EDIT)


async def start_time_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if message.from_user is None:
        raise ValueError("Lesson creation requires a private chat")
    try:
        clock = parse_schedule_time(value)
        local_start = combine_schedule_date_time(
            date.fromisoformat(manager.dialog_data["start_date"]), clock
        )
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _apply_start_time(
        manager, message.from_user.id, message.chat.id, local_start, message
    )


async def _apply_start_time(
    manager: DialogManager,
    sender_id: int,
    chat_id: int,
    local_start: datetime,
    message: Message | None,
) -> None:
    try:
        probe_end = local_start + timedelta(minutes=1)
        resolution = await backend(manager).resolve_local_interval(
            sender_id,
            chat_id,
            local_start,
            probe_end,
        )
        format_local_interval_review(
            resolution,
            reference_date=datetime.now(
                ZoneInfo(manager.dialog_data["viewer_timezone"])
            ).date(),
            duration_minutes=int(manager.dialog_data["duration_minutes"]),
        )
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except (BackendError, BackendUnavailable) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return

    manager.dialog_data.update(
        resolution=resolution.model_dump(mode="json"),
        error="",
    )
    cutoff_data = manager.dialog_data.get("interval_end")
    if manager.dialog_data["kind"] == "weekly" and cutoff_data is not None:
        cutoff = datetime.fromisoformat(cutoff_data)
        if cutoff <= resolution.start.utc:
            _begin_cutoff_edit(manager)
            manager.dialog_data.update(
                cutoff_invalid=True,
                error=t("bot.lessons.cutoff_excludes_new_first_lesson"),
            )
            if message is not None:
                await delete_accepted_input_message(message, manager, "time")
            await manager.switch_to(LessonScreens.cutoff_date, show_mode=ShowMode.EDIT)
            return
    manager.dialog_data["cutoff_invalid"] = False
    if message is not None:
        await delete_accepted_input_message(message, manager, "time")
    await manager.switch_to(LessonScreens.review, show_mode=ShowMode.EDIT)


async def cutoff_date_input(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if message.from_user is None:
        raise ValueError("Series end date requires a private chat")
    try:
        parsed = _parse_local_date(manager, value)
        if parsed.value < date.fromisoformat(manager.dialog_data["start_date"]):
            raise ValueError(t("bot.lessons.series_end_before_first_lesson"))
    except ValueError as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        cutoff_date=parsed.value.isoformat(),
        error="",
    )
    await delete_accepted_date_message(message, manager)
    if parsed.requires_confirmation:
        await manager.switch_to(
            LessonScreens.confirm_cutoff_date, show_mode=ShowMode.EDIT
        )
        return
    await _resolve_cutoff_date(message.from_user.id, message.chat.id, manager)


async def confirm_cutoff_date(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Series end date requires a private chat")
    await _resolve_cutoff_date(callback.from_user.id, callback.message.chat.id, manager)


async def _resolve_cutoff_date(
    sender_id: int, chat_id: int, manager: DialogManager
) -> None:
    try:
        next_day = date.fromisoformat(manager.dialog_data["cutoff_date"]) + timedelta(
            days=1
        )
        boundary = datetime.combine(next_day, time.min)
        probe_start = boundary - timedelta(minutes=1)
        resolution = await backend(manager).resolve_local_interval(
            sender_id,
            chat_id,
            probe_start,
            boundary,
        )
        cutoff = resolution.end.utc
        start_utc = _resolution(manager.dialog_data["resolution"]).start.utc
        if cutoff <= start_utc:
            raise ValueError(t("bot.lessons.series_end_must_include_first_lesson"))
    except (OverflowError, ValueError) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except (BackendError, BackendUnavailable) as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return

    manager.dialog_data.update(
        interval_end=cutoff.isoformat(),
        cutoff_invalid=False,
        error="",
    )
    _finish_cutoff_edit(manager)
    await manager.switch_to(LessonScreens.review, show_mode=ShowMode.EDIT)


async def edit_start_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(
        start_date=None,
        resolution=None,
        error="",
    )
    await manager.switch_to(_start_date_state(manager), show_mode=ShowMode.EDIT)


async def edit_subject(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _open_subject_picker(callback, manager, "review")


async def edit_subject_from_kind(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _open_subject_picker(callback, manager, "kind")


async def _open_subject_picker(
    callback: CallbackQuery, manager: DialogManager, return_to: str
) -> None:
    if not manager.dialog_data.get("is_teacher"):
        raise ValueError("Only teachers can change the lesson assignee.")
    if callback.message is None:
        raise ValueError("Student selection requires a private chat")
    try:
        page = await backend(manager).read_student_picker(
            callback.from_user.id,
            callback.message.chat.id,
            limit=STUDENT_PAGE_SIZE,
        )
    except BackendError as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except BackendUnavailable as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    _store_picker_page(manager.dialog_data, page, 0)
    manager.dialog_data.update(subject_return_state=return_to, error="")
    await manager.switch_to(LessonScreens.subject, show_mode=ShowMode.EDIT)


async def edit_start_time(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Lesson creation requires a private chat")
    if manager.dialog_data.get("cutoff_editor_open"):
        _restore_cutoff_edit(manager)
    manager.dialog_data.update(resolution=None, error="")
    await _open_time_picker(manager, callback.from_user.id, callback.message.chat.id)


async def edit_duration(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _begin_duration_edit(manager, "review")


async def edit_duration_from_start_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _begin_duration_edit(manager, "start_date")


async def _begin_duration_edit(manager: DialogManager, return_to: str) -> None:
    if not manager.dialog_data.get("is_teacher"):
        raise ValueError("Only teachers can change the lesson duration.")
    manager.dialog_data.update(duration_return_state=return_to, error="")
    await manager.switch_to(LessonScreens.duration, show_mode=ShowMode.EDIT)


async def edit_cutoff_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    _begin_cutoff_edit(manager)
    await manager.switch_to(LessonScreens.cutoff_date, show_mode=ShowMode.EDIT)


def _begin_cutoff_edit(manager: DialogManager) -> None:
    data = manager.dialog_data
    data.update(
        cutoff_edit_original_date=data.get("cutoff_date"),
        cutoff_edit_original_interval_end=data.get("interval_end"),
        cutoff_editor_open=True,
        error="",
    )
    interval_end = data.get("interval_end")
    if interval_end is not None and data.get("cutoff_date") is None:
        data["cutoff_date"] = (
            datetime.fromisoformat(interval_end)
            .astimezone(ZoneInfo(data["viewer_timezone"]))
            .date()
            - timedelta(days=1)
        ).isoformat()


def _restore_cutoff_edit(manager: DialogManager) -> None:
    data = manager.dialog_data
    if "cutoff_edit_original_date" in data:
        data["cutoff_date"] = data.pop("cutoff_edit_original_date")
    if "cutoff_edit_original_interval_end" in data:
        data["interval_end"] = data.pop("cutoff_edit_original_interval_end")
    data["cutoff_editor_open"] = False


def _finish_cutoff_edit(manager: DialogManager) -> None:
    data = manager.dialog_data
    data.pop("cutoff_edit_original_date", None)
    data.pop("cutoff_edit_original_interval_end", None)
    data["cutoff_editor_open"] = False


async def change_cutoff_date(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["error"] = ""
    await manager.switch_to(LessonScreens.cutoff_date, show_mode=ShowMode.EDIT)


async def cancel_cutoff_edit(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    was_invalid = manager.dialog_data.get("cutoff_invalid", False)
    _restore_cutoff_edit(manager)
    manager.dialog_data["error"] = (
        t("bot.lessons.cutoff_excludes_first_lesson") if was_invalid else ""
    )
    await manager.switch_to(LessonScreens.review, show_mode=ShowMode.EDIT)


async def choose_no_end(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data.update(
        interval_end=None,
        cutoff_date=None,
        cutoff_invalid=False,
        error="",
    )
    _finish_cutoff_edit(manager)
    await manager.switch_to(LessonScreens.review, show_mode=ShowMode.EDIT)


async def submit_lesson(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    if data.get("submitted") or data.get("submitting"):
        return
    if callback.message is None:
        raise ValueError("Lesson creation requires a private chat")

    data.update(submitting=True, error="")
    try:
        resolution = _resolution(data["resolution"])
        start = resolution.start.utc
        subject_id = UUID(data["subject_id"])
        duration = int(data["duration_minutes"])
        end = _lesson_end(start, duration) if data["custom_duration"] else None
        client = backend(manager)
        if data["kind"] == "weekly":
            interval_end = (
                datetime.fromisoformat(data["interval_end"])
                if data.get("interval_end") is not None
                else None
            )
            if end is None:
                payload: EventCreatePayload | RecurrentEventCreatePayload = (
                    RecurrentEventCreatePayload(
                        start=start,
                        user_id=subject_id,
                        event_type="LESSON",
                        interval=7,
                        interval_end=interval_end,
                    )
                )
            else:
                payload = RecurrentEventCreatePayload(
                    start=start,
                    end=end,
                    user_id=subject_id,
                    event_type="LESSON",
                    interval=7,
                    interval_end=interval_end,
                )
            await client.write_management_event(
                "POST",
                "recurrent-lessons",
                callback.from_user.id,
                callback.message.chat.id,
                payload,
                RecurrentEventWriteResult,
            )
        else:
            if end is None:
                payload = EventCreatePayload(
                    start=start,
                    user_id=subject_id,
                    event_type="LESSON",
                )
            else:
                payload = EventCreatePayload(
                    start=start,
                    end=end,
                    user_id=subject_id,
                    event_type="LESSON",
                )
            await client.write_management_event(
                "POST",
                "lessons",
                callback.from_user.id,
                callback.message.chat.id,
                payload,
                EventWriteResult,
            )
    except BackendOutcomeUnknown as exc:
        data.update(
            submitting=False,
            submitted=True,
            outcome_unknown=True,
            error="",
            warning=str(exc),
        )
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except BackendError as exc:
        data.update(
            submitting=False,
            needs_schedule_reload=exc.status == 409,
            error=student_safe_error(str(exc), is_teacher=bool(data["is_teacher"])),
        )
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except BackendUnavailable as exc:
        data.update(submitting=False, error=str(exc))
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except (ValidationError, ValueError, OverflowError) as exc:
        data.update(
            submitting=False,
            error=t("bot.lessons.review_could_not_submit", exc=exc),
        )
        await manager.show(show_mode=ShowMode.EDIT)
        return

    data.update(submitting=False, submitted=True)
    start_day = date.fromisoformat(data["start_date"])
    await manager.done(show_mode=ShowMode.EDIT)
    await open_schedule_week(callback, manager, start_day)


async def reload_schedule_after_write(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    start_day = date.fromisoformat(manager.dialog_data["start_date"])
    await manager.done(show_mode=ShowMode.EDIT)
    await open_schedule_week(callback, manager, start_day)


async def return_home(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.done(show_mode=ShowMode.EDIT)


async def _date_input_error(
    _message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    error: ValueError,
) -> None:
    manager.dialog_data["error"] = str(error)
    manager.show_mode = ShowMode.EDIT


def _parse_local_date(manager: DialogManager, value: str) -> ParsedScheduleDate:
    timezone = ZoneInfo(manager.dialog_data["viewer_timezone"])
    today = datetime.now(timezone).date()
    return parse_schedule_date(value, today)


def _resolution(data: dict[str, Any]) -> LocalIntervalResolution:
    return LocalIntervalResolution.model_validate(data)


def _lesson_end(start: datetime, duration_minutes: int) -> datetime:
    try:
        end = start + timedelta(minutes=duration_minutes)
    except OverflowError as exc:
        raise ValueError(t("bot.lessons.duration_outside_range")) from exc
    if end <= start:
        raise ValueError(t("bot.lessons.duration_must_be_positive"))
    return end


def build_lesson_dialog() -> Dialog:
    return Dialog(
        Window(
            Format(
                template(
                    "bot.lessons.subject_window",
                    "feedback",
                    "personal_label",
                    "subject_label",
                    "picker_page",
                )
            ),
            Column(
                Select(
                    Format("{item[0]}"),
                    id="student",
                    item_id_getter=lambda item: item[1],
                    items="students",
                    on_click=select_student,
                )
            ),
            Row(
                Button(
                    Const(t("bot.lessons.previous_button")),
                    id="previous_students",
                    on_click=previous_students,
                    when="has_previous_students",
                ),
                Button(
                    Const(t("bot.lessons.next_button")),
                    id="next_students",
                    on_click=next_students,
                    when="has_next_students",
                ),
            ),
            Button(
                Const(t("bot.lessons.personal_button")),
                id="personal",
                on_click=choose_personal_lesson,
            ),
            Button(
                Const(t("bot.common.back")), id="back", on_click=cancel_subject_picker
            ),
            state=LessonScreens.subject,
        ),
        Window(
            Format(
                template("bot.lessons.kind_window", "feedback", "kind_assignee_text")
            ),
            Button(
                Const(t("bot.lessons.once_button")), id="once", on_click=choose_once
            ),
            Button(
                Const(t("bot.lessons.weekly_button")),
                id="weekly",
                on_click=choose_weekly,
            ),
            Button(
                Const(t("bot.lessons.change_assignee_button")),
                id="change_assignee",
                on_click=edit_subject_from_kind,
                when="can_edit_subject",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=return_home),
            state=LessonScreens.kind,
        ),
        Window(
            Format(
                template("bot.lessons.duration_window", "feedback", "default_duration")
            ),
            Button(
                Format(template("bot.lessons.use_default_button", "default_duration")),
                id="default_duration",
                on_click=use_default_duration,
            ),
            Button(
                Const(t("bot.lessons.custom_duration_button")),
                id="custom",
                on_click=custom_duration,
            ),
            Button(
                Const(t("bot.common.back")), id="back", on_click=cancel_duration_edit
            ),
            state=LessonScreens.duration,
        ),
        Window(
            Format(template("bot.lessons.duration_input_window", "feedback")),
            TextInput("duration", on_success=duration_input),
            Button(
                Const(t("bot.common.back")), id="back", on_click=cancel_duration_edit
            ),
            state=LessonScreens.duration_input,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.start_date_window", "feedback", "duration_summary"
                )
            ),
            TextInput(
                "start_date", on_success=start_date_input, on_error=_date_input_error
            ),
            Button(
                Const(t("bot.lessons.edit_duration_button")),
                id="edit_duration",
                on_click=edit_duration_from_start_date,
                when="can_edit_duration",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=return_home),
            state=LessonScreens.start_date,
        ),
        Window(
            Format(
                template("bot.lessons.weekday_window", "feedback", "duration_summary")
            ),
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
                Const(t("bot.lessons.edit_duration_button")),
                id="edit_duration",
                on_click=edit_duration_from_start_date,
                when="can_edit_duration",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=return_home),
            state=LessonScreens.weekday,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.confirm_start_window",
                    "feedback",
                    "start_date_confirmation",
                )
            ),
            Button(
                Const(t("bot.lessons.confirm_date_button")),
                id="confirm",
                on_click=confirm_start_date,
            ),
            Button(
                Const(t("bot.lessons.change_date_button")),
                id="change",
                on_click=edit_start_date,
            ),
            state=LessonScreens.confirm_start_date,
        ),
        Window(
            Format(
                template("bot.lessons.start_time_window", "feedback", "slot_prompt")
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
                id="change_date",
                on_click=edit_start_date,
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=return_home),
            state=LessonScreens.start_time,
        ),
        Window(
            Format(template("bot.lessons.manual_start_window", "feedback")),
            TextInput(
                "start_time", on_success=start_time_input, on_error=_date_input_error
            ),
            Button(
                Const(t("bot.lessons.back_to_times_button")),
                id="slots",
                on_click=back_to_slots,
            ),
            Button(
                Const(t("bot.lessons.change_date_button")),
                id="change_date",
                on_click=edit_start_date,
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=return_home),
            state=LessonScreens.manual_time,
        ),
        Window(
            Format(template("bot.lessons.cutoff_date_window", "feedback")),
            TextInput(
                "cutoff_date", on_success=cutoff_date_input, on_error=_date_input_error
            ),
            Button(
                Const(t("bot.lessons.change_start_button")),
                id="change_start",
                on_click=edit_start_time,
            ),
            Button(
                Const(t("bot.lessons.no_end_button")),
                id="no_end",
                on_click=choose_no_end,
            ),
            Button(Const(t("bot.common.back")), id="back", on_click=cancel_cutoff_edit),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=return_home),
            state=LessonScreens.cutoff_date,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.confirm_cutoff_window",
                    "feedback",
                    "cutoff_date_confirmation",
                )
            ),
            Button(
                Const(t("bot.lessons.confirm_date_button")),
                id="confirm",
                on_click=confirm_cutoff_date,
            ),
            Button(
                Const(t("bot.lessons.change_date_button")),
                id="change",
                on_click=change_cutoff_date,
            ),
            Button(
                Const(t("bot.lessons.no_end_button")),
                id="no_end",
                on_click=choose_no_end,
            ),
            Button(Const(t("bot.common.back")), id="back", on_click=cancel_cutoff_edit),
            state=LessonScreens.confirm_cutoff_date,
        ),
        Window(
            Format(
                template(
                    "bot.lessons.review_window", "feedback", "subject_label", "review"
                )
            ),
            Button(
                Const(t("bot.lessons.create_button")),
                id="submit",
                on_click=submit_lesson,
                when="can_submit",
            ),
            Button(
                Const(t("bot.lessons.change_date_button")),
                id="edit_date",
                on_click=edit_start_date,
                when="can_edit",
            ),
            Button(
                Const(t("bot.lessons.change_time_button")),
                id="edit_time",
                on_click=edit_start_time,
                when="can_edit",
            ),
            Button(
                Const(t("bot.lessons.edit_duration_button")),
                id="edit_duration",
                on_click=edit_duration,
                when="can_edit_duration",
            ),
            Button(
                Const(t("bot.lessons.change_assignee_button")),
                id="edit_subject",
                on_click=edit_subject,
                when="can_edit_subject",
            ),
            Button(
                Const(t("bot.lessons.change_series_end_button")),
                id="edit_cutoff",
                on_click=edit_cutoff_date,
                when="can_edit_cutoff",
            ),
            Button(
                Const(t("bot.lessons.reload_schedule_button")),
                id="reload",
                on_click=reload_schedule_after_write,
                when="can_reload",
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=return_home),
            state=LessonScreens.review,
        ),
        Window(
            Format(template("bot.lessons.unavailable_window", "feedback")),
            Button(
                Const(t("bot.lessons.home_button")),
                id="home",
                on_click=return_home,
            ),
            state=LessonScreens.unavailable,
        ),
        getter=lesson_data,
        on_start=lesson_started,
    )
