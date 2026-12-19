from collections.abc import AsyncIterable
from datetime import date, datetime, timedelta
from html import escape
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.enums import ContentType
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram_dialog import Dialog, DialogManager, ShowMode, StartMode, Window
from aiogram_dialog.widgets.input import ManagedTextInput, MessageInput, TextInput
from aiogram_dialog.widgets.kbd import Button, Column, Row, Select
from aiogram_dialog.widgets.text import Const, Format

from i18n import plural, t, template
from telegram.api import (
    MAX_HOMEWORK_ATTACHMENT_BYTES,
    MAX_HOMEWORK_ATTACHMENT_TOTAL_BYTES,
    MAX_HOMEWORK_ATTACHMENTS,
    BackendClient,
    BackendError,
    BackendUnavailable,
    EventManagementPage,
    HomeworkAssignmentPayload,
    HomeworkAttachmentTooLarge,
    HomeworkLessonOccurrence,
    HomeworkOutcomeUnknown,
    ManagementResource,
    ScheduleResponse,
    SessionView,
    StagedHomeworkAttachment,
    StudentPickerPage,
)
from telegram.dialogs.homework.text import (
    change_homework_text_page,
    homework_text_page,
)
from telegram.shared.access import backend
from telegram.shared.date_cleanup import delete_accepted_input_message
from telegram.shared.feedback import feedback_block
from telegram.shared.inputs import format_human_date
from telegram.shared.pagination import page_count, page_label

STUDENT_PAGE_SIZE = 20
LESSON_PAGE_SIZE = 10


class HomeworkScreens(StatesGroup):
    students = State()
    compose = State()
    lessons = State()
    unavailable = State()


async def open_homework_creation(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Homework creation requires a private chat")
    view = SessionView.model_validate(manager.dialog_data["view"])
    if view.account.role != "TEACHER":
        raise ValueError("Only teachers can create homework")

    data: dict[str, Any] = {
        "view": view.model_dump(mode="json"),
        "viewer_timezone": view.account.timezone,
        "picker_items": [],
        "picker_total": 0,
        "picker_skip": 0,
        "student_id": None,
        "student_label": "",
        "text": None,
        "attachments": [],
        "lesson_occurrence": None,
        "lesson_options": [],
        "lesson_skip": 0,
        "lesson_week": None,
        "lesson_error": "",
        "pending_upload": None,
        "uploading": False,
        "upload_outcome_unknown": False,
        "operation_key": None,
        "submitting": False,
        "outcome_unknown": False,
        "error": "",
        "warning": "",
        "text_page": 0,
    }
    try:
        page = await backend(manager).read_student_picker(
            callback.from_user.id,
            callback.message.chat.id,
            limit=STUDENT_PAGE_SIZE,
        )
        _store_picker_page(data, page, 0)
        state = HomeworkScreens.students
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
        state = HomeworkScreens.unavailable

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


async def homework_started(start_data: Any, manager: DialogManager) -> None:
    manager.dialog_data.clear()
    manager.dialog_data.update(start_data)


async def previous_text_page(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await change_homework_text_page(manager, "text_page", -1)


async def next_text_page(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await change_homework_text_page(manager, "text_page", 1)


async def homework_data(dialog_manager: DialogManager, **_: Any) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    students = [
        (escape(item["display_label"]), str(item["id"]))
        for item in data.get("picker_items", [])
    ]
    skip = int(data.get("picker_skip", 0))
    total = int(data.get("picker_total", 0))
    picker_label = page_label(
        skip // STUDENT_PAGE_SIZE + 1,
        page_count(total, STUDENT_PAGE_SIZE),
        plural("bot.homework.students_count", total),
    )
    attachments = data.get("attachments", [])
    attachment_lines = [
        t(
            "bot.homework.file_size",
            name=escape(str(item["file_name"])),
            size=int(item["byte_size"]),
        )
        for item in attachments
    ]
    attachment_choices = [
        {
            "id": str(item["id"]),
            "label": t(
                "bot.homework.attachment_remove",
                name=escape(str(item["file_name"])),
            ),
        }
        for item in attachments
    ]
    text = str(data.get("text") or "")
    text_page = homework_text_page(
        text, int(data.get("text_page", 0)), label=t("bot.homework.text_label")
    )
    pending_upload = data.get("pending_upload")
    active = bool(data.get("submitting") or data.get("uploading"))
    lesson_occurrence = data.get("lesson_occurrence")
    lesson_options = data.get("lesson_options", [])
    lesson_skip = int(data.get("lesson_skip", 0))
    lesson_option_page = lesson_options[lesson_skip : lesson_skip + LESSON_PAGE_SIZE]
    lesson_label = t("bot.homework.lesson_not_linked")
    if isinstance(lesson_occurrence, dict):
        lesson_label = escape(str(lesson_occurrence["label"]))
    upload_status = ""
    if data.get("uploading"):
        pending_file_name = (
            str(pending_upload.get("file_name", "file"))
            if isinstance(pending_upload, dict)
            else "file"
        )
        upload_status = t(
            "bot.homework.teacher_uploading", file=escape(pending_file_name)
        )
    elif data.get("upload_outcome_unknown"):
        upload_status = t("bot.homework.upload_unknown")
    errors = [
        str(value)
        for value in (data.get("error", ""), data.get("lesson_error", ""))
        if value
    ]
    return {
        "students": students,
        "picker_page": f"\n{picker_label}" if picker_label else "",
        "has_previous_students": skip > 0,
        "has_next_students": skip + len(students) < total,
        "student_label": escape(str(data.get("student_label", ""))),
        "text": text_page.content,
        "text_heading": text_page.heading,
        "attachments": attachment_choices,
        "attachment_summary": (
            "\n".join(attachment_lines)
            if attachment_lines
            else t("bot.homework.no_files")
        ),
        "feedback": feedback_block(
            error="\n".join(errors) or None,
            warning=str(data.get("warning", "")) or None,
        ),
        "has_previous_text_page": text_page.has_previous,
        "has_next_text_page": text_page.has_next,
        "upload_status": upload_status,
        "can_publish": bool(text.strip() or attachments)
        and not pending_upload
        and not active,
        "can_cancel": not pending_upload
        and not active
        and not data.get("outcome_unknown"),
        "has_text": bool(text),
        "has_attachments": bool(attachments),
        "upload_unknown": bool(data.get("upload_outcome_unknown")),
        "pending_file_name": escape(
            str(pending_upload.get("file_name", "file")) if pending_upload else "file"
        ),
        "lesson_label": lesson_label,
        "lesson_options": lesson_option_page,
        "lesson_week_label": escape(str(data.get("lesson_week_label", ""))),
        "lesson_timezone": escape(str(data.get("viewer_timezone", "UTC"))),
        "lesson_error": escape(str(data.get("lesson_error", ""))),
        "lesson_page": (
            ""
            if lesson_options or data.get("lesson_error")
            else t("bot.homework.lesson_no_upcoming")
        ),
        "has_previous_lesson_page": lesson_skip > 0,
        "has_next_lesson_page": lesson_skip + LESSON_PAGE_SIZE < len(lesson_options),
        "has_lesson": bool(lesson_occurrence),
        "can_edit_lesson": not bool(data.get("outcome_unknown")) and not active,
        "lesson_picker_has_options": bool(lesson_options),
        "submit_label": (
            t("bot.homework.publish_retry")
            if data.get("outcome_unknown")
            else t("bot.homework.publish_assignment")
        ),
    }


async def select_student(
    _callback: CallbackQuery, _widget: Select[str], manager: DialogManager, item: str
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
        manager.dialog_data["error"] = t("bot.homework.select_student_from_page")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        student_id=item,
        student_label=selected["display_label"],
        text=None,
        text_page=0,
        attachments=[],
        lesson_occurrence=None,
        pending_upload=None,
        operation_key=None,
        error="",
        warning="",
    )
    await manager.switch_to(HomeworkScreens.compose, show_mode=ShowMode.EDIT)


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
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
    else:
        _store_picker_page(data, page, skip)
        data["error"] = ""
    await manager.show(show_mode=ShowMode.EDIT)


async def open_lesson_picker(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Lesson selection requires a private chat")
    if manager.dialog_data.get("outcome_unknown"):
        return
    view = SessionView.model_validate(manager.dialog_data["view"])
    if view.account.role != "TEACHER":
        raise ValueError("Only teachers can link lessons to homework")
    if not manager.dialog_data.get("student_id"):
        raise ValueError("Select a student before linking a lesson")
    requested_date = (
        date.fromisoformat(manager.dialog_data["lesson_week"])
        if manager.dialog_data.get("lesson_week")
        else datetime.now(ZoneInfo(view.account.timezone)).date()
    )
    await _load_lesson_options(
        callback.from_user.id,
        callback.message.chat.id,
        manager,
        requested_date,
    )
    await manager.switch_to(HomeworkScreens.lessons, show_mode=ShowMode.EDIT)


async def _read_student_lesson_ids(
    client: BackendClient,
    sender_id: int,
    chat_id: int,
    resource: ManagementResource,
    student_id: UUID,
) -> set[UUID]:
    ids: set[UUID] = set()
    skip = 0
    while True:
        page: EventManagementPage = await client.read_management_page(
            sender_id,
            chat_id,
            resource,
            skip=skip,
            limit=100,
            subject_id=student_id,
        )
        ids.update(item.id for item in page.items)
        skip += len(page.items)
        if skip >= page.total or not page.items:
            return ids


async def _load_lesson_options(
    sender_id: int,
    chat_id: int,
    manager: DialogManager,
    requested_date: date,
) -> None:
    data = manager.dialog_data
    data.update(lesson_options=[], lesson_skip=0, lesson_error="")
    view = SessionView.model_validate(data["view"])
    viewer_timezone = ZoneInfo(view.account.timezone)
    reference_date = datetime.now(viewer_timezone).date()
    week_start = requested_date - timedelta(days=requested_date.weekday())
    week_end = week_start + timedelta(days=6)
    fallback_week_label = t(
        "bot.homework.lesson_week_range",
        start=format_human_date(
            week_start, reference_date=reference_date, short_month=True, weekday=True
        ),
        end=format_human_date(
            week_end, reference_date=reference_date, short_month=True, weekday=True
        ),
    )
    try:
        client = backend(manager)
        student_id = UUID(data["student_id"])
        one_off_ids = await _read_student_lesson_ids(
            client, sender_id, chat_id, "lessons", student_id
        )
        recurrent_ids = await _read_student_lesson_ids(
            client, sender_id, chat_id, "recurrent-lessons", student_id
        )
        schedule: ScheduleResponse = await client.read_schedule_week(
            sender_id, chat_id, requested_date
        )
    except (BackendError, BackendUnavailable) as exc:
        data["lesson_error"] = str(exc)
        data["lesson_week_label"] = fallback_week_label
        data["lesson_week"] = requested_date.isoformat()
        return

    source_ids = {"event": one_off_ids, "recurrent_event": recurrent_ids}
    options: list[dict[str, str]] = []
    for day in schedule.days:
        for item in day.items:
            if (
                item.status != "upcoming"
                or item.event_type != "LESSON"
                or item.source_id not in source_ids.get(item.source_kind, set())
            ):
                continue
            local_start = item.start.astimezone(viewer_timezone)
            kind = "EVENT" if item.source_kind == "event" else "RECURRENT_EVENT"
            kind_label = t(
                "bot.homework.lesson_kind_one_off"
                if kind == "EVENT"
                else "bot.homework.lesson_kind_recurrent"
            )
            options.append(
                {
                    "kind": kind,
                    "source_id": str(item.source_id),
                    "starts_at": item.start.isoformat(),
                    "label": escape(
                        t(
                            "bot.homework.lesson_option_label",
                            date=format_human_date(
                                local_start.date(),
                                reference_date=reference_date,
                                short_month=True,
                                weekday=True,
                            ),
                            time=f"{local_start.hour}:{local_start.minute:02d}",
                            kind=kind_label,
                        )
                    ),
                }
            )
    options.sort(key=lambda option: option["starts_at"])
    data.update(
        lesson_options=[
            {**option, "index": str(index)} for index, option in enumerate(options)
        ],
        lesson_skip=0,
        lesson_week=requested_date.isoformat(),
        lesson_week_label=t(
            "bot.homework.lesson_week_range",
            start=format_human_date(
                schedule.days[0].date,
                reference_date=reference_date,
                short_month=True,
                weekday=True,
            ),
            end=format_human_date(
                schedule.days[-1].date,
                reference_date=reference_date,
                short_month=True,
                weekday=True,
            ),
        ),
        lesson_error="",
    )


async def previous_lesson_week(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _navigate_lesson_week(callback, manager, -7)


async def next_lesson_week(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _navigate_lesson_week(callback, manager, 7)


async def _navigate_lesson_week(
    callback: CallbackQuery, manager: DialogManager, offset: int
) -> None:
    if callback.message is None:
        raise ValueError("Lesson selection requires a private chat")
    week = date.fromisoformat(manager.dialog_data["lesson_week"])
    await _load_lesson_options(
        callback.from_user.id,
        callback.message.chat.id,
        manager,
        week + timedelta(days=offset),
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def select_lesson_occurrence(
    _callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    selected = next(
        (
            option
            for option in manager.dialog_data.get("lesson_options", [])
            if option["index"] == item
        ),
        None,
    )
    if selected is None:
        manager.dialog_data["lesson_error"] = t("bot.homework.select_occurrence")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    manager.dialog_data.update(
        lesson_occurrence={
            "kind": selected["kind"],
            "source_id": selected["source_id"],
            "starts_at": selected["starts_at"],
            "label": selected["label"],
        },
        operation_key=None,
        error="",
    )
    await manager.switch_to(HomeworkScreens.compose, show_mode=ShowMode.EDIT)


async def clear_lesson_occurrence(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if manager.dialog_data.get("outcome_unknown"):
        return
    manager.dialog_data.update(
        lesson_occurrence=None, operation_key=None, lesson_error="", error=""
    )
    await manager.switch_to(HomeworkScreens.compose, show_mode=ShowMode.EDIT)


async def return_from_lesson_picker(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.switch_to(HomeworkScreens.compose, show_mode=ShowMode.EDIT)


async def previous_lesson_options(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["lesson_skip"] = max(
        0, int(manager.dialog_data.get("lesson_skip", 0)) - LESSON_PAGE_SIZE
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def next_lesson_options(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    manager.dialog_data["lesson_skip"] = (
        int(manager.dialog_data.get("lesson_skip", 0)) + LESSON_PAGE_SIZE
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def set_assignment_text(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    text = value.strip()
    if manager.dialog_data.get("outcome_unknown"):
        manager.dialog_data["error"] = t("bot.homework.publish_retry_first")
    elif not text:
        manager.dialog_data["error"] = t("bot.homework.assignment_text_blank")
    else:
        manager.dialog_data.update(
            text=text, text_page=0, error="", warning="", operation_key=None
        )
        await delete_accepted_input_message(message, manager, "text")
    await manager.show(show_mode=ShowMode.EDIT)


async def clear_assignment_text(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if manager.dialog_data.get("outcome_unknown"):
        return
    manager.dialog_data.update(
        text=None, text_page=0, error="", warning="", operation_key=None
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def receive_document(
    message: Message, _widget: MessageInput, manager: DialogManager
) -> None:
    if manager.dialog_data.get("outcome_unknown"):
        manager.dialog_data["error"] = t("bot.homework.publish_retry_first")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    if manager.dialog_data.get("pending_upload"):
        manager.dialog_data["error"] = t("bot.homework.retry_pending_upload_first")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    if message.from_user is None or message.document is None:
        raise ValueError("Homework upload requires a Telegram document")

    attachments = manager.dialog_data.get("attachments", [])
    if len(attachments) >= MAX_HOMEWORK_ATTACHMENTS:
        manager.dialog_data["error"] = plural(
            "bot.homework.attachments_limit",
            MAX_HOMEWORK_ATTACHMENTS,
        )
        await manager.show(show_mode=ShowMode.EDIT)
        return
    total_size = sum(int(item["byte_size"]) for item in attachments)
    advertised_size = message.document.file_size
    if advertised_size is not None and (
        advertised_size > MAX_HOMEWORK_ATTACHMENT_BYTES
        or total_size + advertised_size > MAX_HOMEWORK_ATTACHMENT_TOTAL_BYTES
    ):
        manager.dialog_data["error"] = t("bot.homework.attachment_limit_exceeded")
        await manager.show(show_mode=ShowMode.EDIT)
        return

    manager.dialog_data.update(
        pending_upload={
            "telegram_file_id": message.document.file_id,
            "file_name": message.document.file_name or "attachment",
            "advertised_size": advertised_size,
            "operation_key": str(uuid4()),
        },
        upload_outcome_unknown=False,
        error="",
        warning="",
    )
    await _upload_pending(message.from_user.id, message.chat.id, manager)


async def retry_pending_upload(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Homework upload requires a private chat")
    await _upload_pending(callback.from_user.id, callback.message.chat.id, manager)


async def _upload_pending(sender_id: int, chat_id: int, manager: DialogManager) -> None:
    data = manager.dialog_data
    pending = data.get("pending_upload")
    if not pending or data.get("uploading"):
        return
    data.update(uploading=True, error="")
    await manager.show(show_mode=ShowMode.EDIT)

    try:
        bot = manager.middleware_data["bot"]
        if not isinstance(bot, Bot):
            raise TypeError("Telegram bot is not configured")
        telegram_file = await bot.get_file(pending["telegram_file_id"])
        if telegram_file.file_path is None:
            data.update(
                pending_upload=None,
                upload_outcome_unknown=False,
                uploading=False,
                error=t("bot.homework.telegram_no_download_path"),
            )
            await manager.show(show_mode=ShowMode.EDIT)
            return
        file_url = bot.session.api.file_url(bot.token, telegram_file.file_path)

        def source_factory() -> AsyncIterable[bytes]:
            return bot.session.stream_content(
                url=file_url, timeout=120, chunk_size=65536
            )

        staged: StagedHomeworkAttachment = await backend(
            manager
        ).upload_homework_attachment(
            sender_id,
            chat_id,
            pending["file_name"],
            source_factory,
            UUID(pending["operation_key"]),
            advertised_size=pending["advertised_size"],
        )
    except HomeworkOutcomeUnknown as exc:
        data.update(
            uploading=False,
            upload_outcome_unknown=True,
            error="",
            warning=str(exc),
        )
    except (BackendError, BackendUnavailable, HomeworkAttachmentTooLarge) as exc:
        data.update(
            pending_upload=None,
            uploading=False,
            upload_outcome_unknown=False,
            error=str(exc),
            warning="",
        )
    except TelegramAPIError:
        data.update(
            pending_upload=None,
            uploading=False,
            upload_outcome_unknown=False,
            error=t("bot.homework.teacher_file_failed"),
            warning="",
        )
    else:
        attachments = data.get("attachments", [])
        attachments.append(staged.model_dump(mode="json"))
        data.update(
            attachments=attachments,
            pending_upload=None,
            uploading=False,
            upload_outcome_unknown=False,
            error="",
            warning="",
            operation_key=None,
        )
        total_size = sum(int(item["byte_size"]) for item in attachments)
        if total_size > MAX_HOMEWORK_ATTACHMENT_TOTAL_BYTES:
            data["error"] = t("bot.homework.assignment_total_exceeded")
    await manager.show(show_mode=ShowMode.EDIT)


async def remove_attachment(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Removing a homework attachment requires a private chat")
    if manager.dialog_data.get("outcome_unknown"):
        return
    attachments = manager.dialog_data.get("attachments", [])
    selected = next((entry for entry in attachments if str(entry["id"]) == item), None)
    if selected is None:
        manager.dialog_data["error"] = t("bot.homework.draft_file_unavailable")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    try:
        await backend(manager).delete_staged_homework_attachment(
            callback.from_user.id, callback.message.chat.id, UUID(item)
        )
    except BackendError as exc:
        if exc.status != 404:
            manager.dialog_data["error"] = str(exc)
            await manager.show(show_mode=ShowMode.EDIT)
            return
    except HomeworkOutcomeUnknown as exc:
        manager.dialog_data.update(error="", warning=str(exc))
        await manager.show(show_mode=ShowMode.EDIT)
        return
    except BackendUnavailable as exc:
        manager.dialog_data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    attachments.remove(selected)
    manager.dialog_data.update(
        attachments=attachments, error="", warning="", operation_key=None
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def publish_assignment(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Publishing homework requires a private chat")
    data = manager.dialog_data
    if data.get("submitting"):
        return
    if data.get("pending_upload"):
        data["error"] = t("bot.homework.finish_pending_upload_first")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    if not data.get("outcome_unknown"):
        text = str(data.get("text") or "").strip() or None
        attachments = data.get("attachments", [])
        if text is None and not attachments:
            data["error"] = t("bot.homework.assignment_needs_content")
            await manager.show(show_mode=ShowMode.EDIT)
            return
        if (
            sum(int(item["byte_size"]) for item in attachments)
            > MAX_HOMEWORK_ATTACHMENT_TOTAL_BYTES
        ):
            data["error"] = t("bot.homework.assignment_remove_files")
            await manager.show(show_mode=ShowMode.EDIT)
            return
        attachment_ids = [UUID(item["id"]) for item in attachments]
        try:
            raw_lesson = data.get("lesson_occurrence")
            lesson_occurrence = (
                HomeworkLessonOccurrence(
                    kind=raw_lesson["kind"],
                    source_id=UUID(raw_lesson["source_id"]),
                    starts_at=raw_lesson["starts_at"],
                )
                if raw_lesson
                else None
            )
            payload = HomeworkAssignmentPayload(
                student_id=UUID(data["student_id"]),
                text=text,
                attachment_ids=attachment_ids,
                lesson_occurrence=lesson_occurrence,
            )
        except (KeyError, TypeError, ValueError) as exc:
            data["error"] = t("bot.homework.review_content_invalid", error=exc)
            await manager.show(show_mode=ShowMode.EDIT)
            return
    else:
        payload_data = data.get("publish_payload")
        if not isinstance(payload_data, dict):
            data["error"] = t("bot.homework.pending_unreconcilable")
            await manager.show(show_mode=ShowMode.EDIT)
            return
        try:
            payload = HomeworkAssignmentPayload.model_validate(payload_data)
        except ValueError as exc:
            data["error"] = t("bot.homework.pending_invalid", error=exc)
            await manager.show(show_mode=ShowMode.EDIT)
            return

    operation_key = data.get("operation_key") or str(uuid4())
    data.update(
        operation_key=operation_key,
        publish_payload=payload.model_dump(mode="json"),
        submitting=True,
        error="",
        warning="",
    )
    await manager.show(show_mode=ShowMode.EDIT)
    try:
        await backend(manager).create_homework_assignment(
            callback.from_user.id,
            callback.message.chat.id,
            payload,
            UUID(operation_key),
        )
    except HomeworkOutcomeUnknown as exc:
        data.update(
            submitting=False,
            outcome_unknown=True,
            error="",
            warning=str(exc),
        )
    except (BackendError, BackendUnavailable) as exc:
        data.update(submitting=False, error=str(exc), warning="", operation_key=None)
    else:
        await manager.done(
            result={"homework_notice": t("bot.homework.assignment_published")},
            show_mode=ShowMode.EDIT,
        )
        return
    await manager.show(show_mode=ShowMode.EDIT)


async def cancel_assignment(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Cancelling homework requires a private chat")
    data = manager.dialog_data
    if data.get("outcome_unknown") or data.get("pending_upload"):
        return
    client = backend(manager)
    failed: list[str] = []
    unknown: list[str] = []
    retained: list[dict[str, Any]] = []
    for attachment in data.get("attachments", []):
        try:
            await client.delete_staged_homework_attachment(
                callback.from_user.id,
                callback.message.chat.id,
                UUID(attachment["id"]),
            )
        except BackendError as exc:
            if exc.status == 404:
                continue
            failed.append(str(exc))
            retained.append(attachment)
        except HomeworkOutcomeUnknown as exc:
            unknown.append(str(exc))
            retained.append(attachment)
        except BackendUnavailable as exc:
            failed.append(str(exc))
            retained.append(attachment)
    if failed or unknown:
        data.update(
            attachments=retained,
            error=(
                t("bot.homework.draft_cleanup_failed", errors="; ".join(failed))
                if failed
                else ""
            ),
            warning=(
                t("bot.homework.draft_cleanup_unknown", errors="; ".join(unknown))
                if unknown
                else ""
            ),
        )
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await manager.done(show_mode=ShowMode.EDIT)


async def back_to_home(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.done(show_mode=ShowMode.EDIT)


def build_homework_teacher_dialog() -> Dialog:
    return Dialog(
        Window(
            Format(
                template(
                    "bot.homework.choose_student_window", "feedback", "picker_page"
                )
            ),
            Select(
                Format("{item[0]}"),
                id="student",
                item_id_getter=lambda item: item[1],
                items="students",
                on_click=select_student,
            ),
            Row(
                Button(
                    Const(t("bot.homework.previous_button")),
                    id="previous_students",
                    on_click=previous_students,
                    when="has_previous_students",
                ),
                Button(
                    Const(t("bot.homework.next_button")),
                    id="next_students",
                    on_click=next_students,
                    when="has_next_students",
                ),
            ),
            Button(Const(t("bot.common.cancel")), id="cancel", on_click=back_to_home),
            state=HomeworkScreens.students,
        ),
        Window(
            Format(
                template(
                    "bot.homework.teacher_compose_window",
                    "feedback",
                    "student_label",
                    "text_heading",
                    "text",
                    "attachment_summary",
                    "lesson_label",
                    "upload_status",
                )
            ),
            TextInput("assignment_text", on_success=set_assignment_text),
            MessageInput(
                receive_document,
                content_types=[ContentType.DOCUMENT],
            ),
            Column(
                Row(
                    Button(
                        Const(t("bot.homework.previous_text")),
                        id="previous_text",
                        on_click=previous_text_page,
                        when="has_previous_text_page",
                    ),
                    Button(
                        Const(t("bot.homework.next_text")),
                        id="next_text",
                        on_click=next_text_page,
                        when="has_next_text_page",
                    ),
                ),
                Select(
                    Format("{item[label]}"),
                    id="remove_attachment",
                    item_id_getter=lambda item: item["id"],
                    items="attachments",
                    on_click=remove_attachment,
                    when="has_attachments",
                ),
                Button(
                    Const(t("bot.homework.clear_text")),
                    id="clear_text",
                    on_click=clear_assignment_text,
                    when="has_text and can_edit_lesson",
                ),
                Button(
                    Const(t("bot.homework.link_lesson_button")),
                    id="link_lesson",
                    on_click=open_lesson_picker,
                    when="can_edit_lesson",
                ),
                Button(
                    Const(t("bot.homework.unlink_lesson_button")),
                    id="unlink_lesson",
                    on_click=clear_lesson_occurrence,
                    when="has_lesson and can_edit_lesson",
                ),
                Button(
                    Format(
                        template(
                            "bot.homework.retry_upload_button", "pending_file_name"
                        )
                    ),
                    id="retry_upload",
                    on_click=retry_pending_upload,
                    when="upload_unknown",
                ),
            ),
            Row(
                Button(
                    Format("{submit_label}"),
                    id="publish",
                    on_click=publish_assignment,
                    when="can_publish",
                ),
                Button(
                    Const(t("bot.common.cancel")),
                    id="cancel",
                    on_click=cancel_assignment,
                    when="can_cancel",
                ),
            ),
            state=HomeworkScreens.compose,
        ),
        Window(
            Format(
                template(
                    "bot.homework.lesson_picker_window",
                    "feedback",
                    "student_label",
                    "lesson_week_label",
                    "lesson_page",
                    "lesson_timezone",
                )
            ),
            Select(
                Format("{item[label]}"),
                id="lesson_occurrence",
                item_id_getter=lambda item: item["index"],
                items="lesson_options",
                on_click=select_lesson_occurrence,
                when="lesson_picker_has_options",
            ),
            Row(
                Button(
                    Const(t("bot.homework.earlier_week_button")),
                    id="previous_lesson_week",
                    on_click=previous_lesson_week,
                ),
                Button(
                    Const(t("bot.homework.later_week_button")),
                    id="next_lesson_week",
                    on_click=next_lesson_week,
                ),
            ),
            Row(
                Button(
                    Const(t("bot.homework.previous_options_button")),
                    id="previous_lesson_options",
                    on_click=previous_lesson_options,
                    when="has_previous_lesson_page",
                ),
                Button(
                    Const(t("bot.homework.next_options_button")),
                    id="next_lesson_options",
                    on_click=next_lesson_options,
                    when="has_next_lesson_page",
                ),
            ),
            Button(
                Const(t("bot.homework.no_lesson_button")),
                id="clear_lesson",
                on_click=clear_lesson_occurrence,
                when="can_edit_lesson",
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=return_from_lesson_picker,
            ),
            state=HomeworkScreens.lessons,
        ),
        Window(
            Format(template("bot.homework.teacher_unavailable_window", "feedback")),
            Button(
                Const(t("bot.homework.back_home")), id="home", on_click=back_to_home
            ),
            state=HomeworkScreens.unavailable,
        ),
        getter=homework_data,
        on_start=homework_started,
    )
