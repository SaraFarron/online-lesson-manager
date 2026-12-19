from collections.abc import AsyncIterable
from html import escape
from typing import Any
from uuid import UUID, uuid4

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
    BackendError,
    BackendUnavailable,
    HomeworkAssignmentPage,
    HomeworkAttachmentTooLarge,
    HomeworkOutcomeUnknown,
    HomeworkSubmissionPayload,
    HomeworkSubmissionResult,
    SessionView,
    StagedHomeworkAttachment,
)
from telegram.dialogs.homework.text import (
    change_homework_text_page,
    homework_text_page,
)
from telegram.dialogs.homework.transfer import HomeworkDownloadFile
from telegram.shared.access import backend
from telegram.shared.date_cleanup import delete_accepted_input_message
from telegram.shared.feedback import feedback_block
from telegram.shared.pagination import page_count, page_line

ASSIGNMENT_PAGE_SIZE = 20


class StudentHomeworkScreens(StatesGroup):
    assignments = State()
    detail = State()
    compose = State()
    review = State()
    unavailable = State()


async def open_student_homework(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Student homework requires a private chat")
    view = SessionView.model_validate(manager.dialog_data["view"])
    if view.account.role != "STUDENT":
        raise ValueError("Only students can open their homework")

    data: dict[str, Any] = {
        "view": view.model_dump(mode="json"),
        "assignments": [],
        "total": 0,
        "skip": 0,
        "status_filter": None,
        "assignment": None,
        "materials": [],
        "attachments": [],
        "text": None,
        "pending_upload": None,
        "uploading": False,
        "upload_outcome_unknown": False,
        "submitting": False,
        "operation_key": None,
        "publish_payload": None,
        "outcome_unknown": False,
        "notice": "",
        "error": "",
        "warning": "",
        "text_page": 0,
        "assignment_text_page": 0,
    }
    try:
        page = await backend(manager).read_homework_assignments(
            callback.from_user.id,
            callback.message.chat.id,
            limit=ASSIGNMENT_PAGE_SIZE,
        )
        _store_assignment_page(data, page, 0)
        state = StudentHomeworkScreens.assignments
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
        state = StudentHomeworkScreens.unavailable
    await manager.start(
        state,
        data=data,
        mode=StartMode.NORMAL,
        show_mode=ShowMode.EDIT,
    )


async def student_homework_started(start_data: Any, manager: DialogManager) -> None:
    manager.dialog_data.clear()
    manager.dialog_data.update(start_data)


async def previous_assignment_text_page(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await change_homework_text_page(manager, "assignment_text_page", -1)


async def next_assignment_text_page(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await change_homework_text_page(manager, "assignment_text_page", 1)


async def previous_text_page(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await change_homework_text_page(manager, "text_page", -1)


async def next_text_page(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await change_homework_text_page(manager, "text_page", 1)


def _store_assignment_page(
    data: dict[str, Any], page: HomeworkAssignmentPage, skip: int
) -> None:
    data.update(
        assignments=[item.model_dump(mode="json") for item in page.items],
        total=page.total,
        skip=skip,
    )


async def student_homework_data(
    dialog_manager: DialogManager, **_: Any
) -> dict[str, Any]:
    data = dialog_manager.dialog_data
    skip = int(data.get("skip", 0))
    total = int(data.get("total", 0))
    assignments = [
        {
            "id": str(item["id"]),
            "label": _assignment_label(item),
        }
        for item in data.get("assignments", [])
    ]
    assignment = data.get("assignment")
    status = str(assignment.get("status", "")) if assignment else ""
    completion_source = (
        str(assignment.get("completion_source") or "") if assignment else ""
    )
    if completion_source == "TEACHER":
        completion_label = t("bot.homework.student_completed_by_teacher")
    elif completion_source == "STUDENT_SUBMISSION":
        completion_label = t("bot.homework.student_completed_by_submission")
    else:
        completion_label = t("bot.homework.student_incomplete")
    materials = [
        {
            "id": str(item["id"]),
            "label": t(
                "bot.homework.material_download",
                name=escape(str(item["file_name"])),
                size=int(item["byte_size"]),
            ),
        }
        for item in data.get("materials", [])
    ]
    attachments = [
        {
            "id": str(item["id"]),
            "label": t(
                "bot.homework.attachment_remove",
                name=escape(str(item["file_name"])),
            ),
        }
        for item in data.get("attachments", [])
    ]
    pending_upload = data.get("pending_upload")
    busy = bool(data.get("submitting") or data.get("uploading"))
    assignment_text_page = homework_text_page(
        str(assignment.get("text") or "") if assignment else None,
        int(data.get("assignment_text_page", 0)),
        label=t("bot.homework.assignment_text_label"),
        max_units=800,
    )
    text_page = homework_text_page(
        str(data.get("text") or ""),
        int(data.get("text_page", 0)),
        label=t("bot.homework.text_label"),
        max_units=800,
    )
    return {
        "assignments": assignments,
        "page": page_line(
            skip // ASSIGNMENT_PAGE_SIZE + 1,
            page_count(total, ASSIGNMENT_PAGE_SIZE),
            plural("bot.homework.assignments_count", total, count=total),
        ),
        "has_previous": skip > 0,
        "has_next": skip + len(assignments) < total,
        "status_filter": t(
            "bot.homework.filter_incomplete"
            if data.get("status_filter") == "INCOMPLETE"
            else "bot.homework.filter_complete"
            if data.get("status_filter") == "COMPLETE"
            else "bot.homework.filter_all"
        ),
        "feedback": feedback_block(
            error=str(data.get("error", "")) or None,
            warning=str(data.get("warning", "")) or None,
        ),
        "notice": escape(str(data.get("notice", ""))),
        "has_assignment": assignment is not None,
        "assignment_text": assignment_text_page.content,
        "assignment_text_heading": assignment_text_page.heading,
        "has_previous_assignment_text_page": assignment_text_page.has_previous,
        "has_next_assignment_text_page": assignment_text_page.has_next,
        "assignment_status": (
            t("bot.homework.status_complete")
            if status == "COMPLETE"
            else t("bot.homework.status_incomplete")
            if status == "INCOMPLETE"
            else ""
        ),
        "completion_label": completion_label,
        "materials": materials,
        "has_materials": bool(materials),
        "can_submit": assignment is not None
        and completion_source != "TEACHER"
        and not busy
        and not data.get("outcome_unknown"),
        "text": text_page.content,
        "text_heading": text_page.heading,
        "has_previous_text_page": text_page.has_previous,
        "has_next_text_page": text_page.has_next,
        "attachments": attachments,
        "has_attachments": bool(attachments),
        "attachment_summary": (
            "\n".join(
                t(
                    "bot.homework.file_size",
                    name=escape(str(item["file_name"])),
                    size=int(item["byte_size"]),
                )
                for item in data.get("attachments", [])
            )
            or t("bot.homework.no_files")
        ),
        "can_review": bool(str(data.get("text") or "").strip() or attachments)
        and not pending_upload
        and not busy
        and not data.get("outcome_unknown"),
        "can_finish": bool(str(data.get("text") or "").strip() or attachments)
        and not pending_upload
        and not busy,
        "can_cancel": not pending_upload
        and not busy
        and not data.get("outcome_unknown"),
        "can_edit": not bool(data.get("outcome_unknown")) and not busy,
        "has_text": bool(data.get("text")),
        "upload_status": (
            t(
                "bot.homework.upload_in_progress",
                file=escape(
                    str(pending_upload.get("file_name", t("bot.homework.file_default")))
                ),
            )
            if data.get("uploading") and isinstance(pending_upload, dict)
            else t("bot.homework.upload_unknown")
            if data.get("upload_outcome_unknown")
            else ""
        ),
        "pending_file_name": escape(
            str(pending_upload.get("file_name", t("bot.homework.file_default")))
            if pending_upload
            else t("bot.homework.file_default")
        ),
        "upload_unknown": bool(data.get("upload_outcome_unknown")),
        "outcome_unknown": bool(data.get("outcome_unknown")),
        "submit_label": (
            t("bot.homework.submit_retry_finish")
            if data.get("outcome_unknown")
            else t("bot.homework.submit_finish")
        ),
        "retry_label": (
            t("bot.homework.submit_another")
            if completion_source == "STUDENT_SUBMISSION"
            else t("bot.homework.submit_solution")
        ),
    }


def _assignment_label(item: dict[str, Any]) -> str:
    text = " ".join(str(item.get("text") or "").split())
    if not text:
        text = t("bot.homework.file_assignment")
    elif len(text) > 72:
        text = f"{text[:69]}…"
    count = int(item.get("material_count", 0))
    status = t(
        "bot.homework.status_complete"
        if item["status"] == "COMPLETE"
        else "bot.homework.status_incomplete"
    )
    return t(
        "bot.homework.assignment_summary",
        text=escape(text),
        status=status,
        files=plural("bot.homework.files_count", count, count=count),
    )


async def _load_assignments(
    sender_id: int, chat_id: int, manager: DialogManager, skip: int
) -> None:
    data = manager.dialog_data
    try:
        page = await backend(manager).read_homework_assignments(
            sender_id,
            chat_id,
            skip=skip,
            limit=ASSIGNMENT_PAGE_SIZE,
            status=data.get("status_filter"),
        )
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
    else:
        _store_assignment_page(data, page, skip)
        data.update(error="", notice="")
    await manager.show(show_mode=ShowMode.EDIT)


async def previous_assignments(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Homework list requires a private chat")
    await _load_assignments(
        callback.from_user.id,
        callback.message.chat.id,
        manager,
        max(0, int(manager.dialog_data.get("skip", 0)) - ASSIGNMENT_PAGE_SIZE),
    )


async def next_assignments(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Homework list requires a private chat")
    await _load_assignments(
        callback.from_user.id,
        callback.message.chat.id,
        manager,
        int(manager.dialog_data.get("skip", 0)) + ASSIGNMENT_PAGE_SIZE,
    )


async def filter_all(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _set_status_filter(callback, manager, None)


async def filter_incomplete(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _set_status_filter(callback, manager, "INCOMPLETE")


async def filter_complete(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await _set_status_filter(callback, manager, "COMPLETE")


async def _set_status_filter(
    callback: CallbackQuery,
    manager: DialogManager,
    status: str | None,
) -> None:
    if callback.message is None:
        raise ValueError("Homework list requires a private chat")
    manager.dialog_data.update(status_filter=status, skip=0)
    await _load_assignments(callback.from_user.id, callback.message.chat.id, manager, 0)


async def select_assignment(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Homework details require a private chat")
    if not any(
        str(entry["id"]) == item for entry in manager.dialog_data["assignments"]
    ):
        manager.dialog_data["error"] = t("bot.homework.select_from_page")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    await _load_assignment_detail(
        callback.from_user.id, callback.message.chat.id, manager, UUID(item)
    )


async def _load_assignment_detail(
    sender_id: int,
    chat_id: int,
    manager: DialogManager,
    assignment_id: UUID,
) -> None:
    data = manager.dialog_data
    try:
        detail = await backend(manager).read_homework_assignment(
            sender_id, chat_id, assignment_id
        )
    except BackendError as exc:
        if exc.status == 404:
            try:
                page = await backend(manager).read_homework_assignments(
                    sender_id,
                    chat_id,
                    skip=int(data.get("skip", 0)),
                    limit=ASSIGNMENT_PAGE_SIZE,
                    status=data.get("status_filter"),
                )
            except (BackendError, BackendUnavailable) as refresh_exc:
                data.update(
                    assignment=None,
                    materials=[],
                    error=str(refresh_exc),
                    notice="",
                )
            else:
                _store_assignment_page(data, page, int(data.get("skip", 0)))
                data.update(
                    assignment=None,
                    materials=[],
                    error=t("bot.homework.assignment_deleted"),
                    notice="",
                )
        else:
            data.update(assignment=None, materials=[], error=str(exc), notice="")
        await manager.switch_to(
            StudentHomeworkScreens.assignments, show_mode=ShowMode.EDIT
        )
        return
    except BackendUnavailable as exc:
        data.update(assignment=None, materials=[], error=str(exc), notice="")
        await manager.switch_to(
            StudentHomeworkScreens.assignments, show_mode=ShowMode.EDIT
        )
        return
    data.update(
        assignment=detail.model_dump(mode="json"),
        materials=[item.model_dump(mode="json") for item in detail.materials],
        assignment_text_page=0,
        error="",
        notice="",
    )
    await manager.switch_to(StudentHomeworkScreens.detail, show_mode=ShowMode.EDIT)


async def back_to_assignments(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Homework list requires a private chat")
    manager.dialog_data.update(assignment=None, materials=[], error="", notice="")
    await manager.switch_to(StudentHomeworkScreens.assignments, show_mode=ShowMode.EDIT)


async def download_material(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Downloading homework requires a private chat")
    material = next(
        (
            entry
            for entry in manager.dialog_data.get("materials", [])
            if str(entry["id"]) == item
        ),
        None,
    )
    if material is None:
        manager.dialog_data["error"] = t("bot.homework.material_unavailable")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    client = backend(manager)
    try:
        bot = manager.middleware_data["bot"]
        if not isinstance(bot, Bot):
            raise TypeError("Telegram bot is not configured")
        await bot.send_document(
            chat_id=callback.message.chat.id,
            document=HomeworkDownloadFile(
                client,
                callback.from_user.id,
                callback.message.chat.id,
                UUID(item),
                str(material["file_name"]),
            ),
        )
    except (BackendError, BackendUnavailable, HomeworkAttachmentTooLarge) as exc:
        manager.dialog_data["error"] = str(exc)
    except TelegramAPIError as exc:
        manager.dialog_data["error"] = t(
            "bot.homework.telegram_send_failed", error=str(exc)
        )
    else:
        manager.dialog_data.update(
            error="",
            notice=t("bot.homework.material_sent", name=str(material["file_name"])),
        )
    await manager.show(show_mode=ShowMode.EDIT)


async def begin_submission(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    assignment = manager.dialog_data.get("assignment")
    if not isinstance(assignment, dict):
        return
    if assignment.get("completion_source") == "TEACHER" or manager.dialog_data.get(
        "outcome_unknown"
    ):
        return
    manager.dialog_data.update(
        text=None,
        text_page=0,
        attachments=[],
        pending_upload=None,
        uploading=False,
        upload_outcome_unknown=False,
        operation_key=None,
        publish_payload=None,
        submitting=False,
        outcome_unknown=False,
        error="",
        warning="",
        notice="",
    )
    await manager.switch_to(StudentHomeworkScreens.compose, show_mode=ShowMode.EDIT)


async def set_solution_text(
    message: Message,
    _widget: ManagedTextInput[str],
    manager: DialogManager,
    value: str,
) -> None:
    if manager.dialog_data.get("outcome_unknown"):
        return
    text = value.strip()
    if not text:
        manager.dialog_data["error"] = t("bot.homework.solution_text_blank")
    else:
        manager.dialog_data.update(
            text=text,
            text_page=0,
            error="",
            warning="",
            operation_key=None,
        )
        await delete_accepted_input_message(message, manager, "text")
    await manager.show(show_mode=ShowMode.EDIT)


async def clear_solution_text(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if manager.dialog_data.get("outcome_unknown"):
        return
    manager.dialog_data.update(
        text=None, text_page=0, error="", warning="", operation_key=None
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def receive_solution_document(
    message: Message, _widget: MessageInput, manager: DialogManager
) -> None:
    if manager.dialog_data.get("outcome_unknown"):
        return
    if manager.dialog_data.get("pending_upload"):
        manager.dialog_data["error"] = t("bot.homework.retry_pending_upload_first")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    if message.from_user is None or message.document is None:
        raise ValueError("Solution upload requires a Telegram document")
    attachments = manager.dialog_data.get("attachments", [])
    if len(attachments) >= MAX_HOMEWORK_ATTACHMENTS:
        manager.dialog_data["error"] = plural(
            "bot.homework.attachments_limit",
            MAX_HOMEWORK_ATTACHMENTS,
            count=MAX_HOMEWORK_ATTACHMENTS,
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
            "file_name": message.document.file_name or "solution",
            "advertised_size": advertised_size,
            "operation_key": str(uuid4()),
        },
        upload_outcome_unknown=False,
        error="",
        warning="",
    )
    await _upload_pending_solution(message.from_user.id, message.chat.id, manager)


async def retry_solution_upload(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Solution upload requires a private chat")
    await _upload_pending_solution(
        callback.from_user.id, callback.message.chat.id, manager
    )


async def _upload_pending_solution(
    sender_id: int, chat_id: int, manager: DialogManager
) -> None:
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
                uploading=False,
                upload_outcome_unknown=False,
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
    except TelegramAPIError as exc:
        data.update(
            pending_upload=None,
            uploading=False,
            upload_outcome_unknown=False,
            error=t("bot.homework.telegram_file_failed", error=str(exc)),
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
            operation_key=None,
            error="",
            warning="",
        )
        total_size = sum(int(item["byte_size"]) for item in attachments)
        if total_size > MAX_HOMEWORK_ATTACHMENT_TOTAL_BYTES:
            data["error"] = t("bot.homework.total_limit_exceeded")
    await manager.show(show_mode=ShowMode.EDIT)


async def remove_solution_attachment(
    callback: CallbackQuery,
    _widget: Select[str],
    manager: DialogManager,
    item: str,
) -> None:
    if callback.message is None:
        raise ValueError("Removing a solution file requires a private chat")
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
        manager.dialog_data.update(error=str(exc), warning="")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    attachments.remove(selected)
    manager.dialog_data.update(
        attachments=attachments, error="", warning="", operation_key=None
    )
    await manager.show(show_mode=ShowMode.EDIT)


async def review_submission(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    data = manager.dialog_data
    if data.get("outcome_unknown") or data.get("pending_upload"):
        return
    if not str(data.get("text") or "").strip() and not data.get("attachments"):
        data["error"] = t("bot.homework.review_needs_content")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    total_size = sum(int(item["byte_size"]) for item in data.get("attachments", []))
    if total_size > MAX_HOMEWORK_ATTACHMENT_TOTAL_BYTES:
        data["error"] = t("bot.homework.review_remove_files")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    data["error"] = ""
    await manager.switch_to(StudentHomeworkScreens.review, show_mode=ShowMode.EDIT)


async def return_to_compose(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if manager.dialog_data.get("outcome_unknown"):
        return
    await manager.switch_to(StudentHomeworkScreens.compose, show_mode=ShowMode.EDIT)


async def finish_submission(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Finishing a solution requires a private chat")
    data = manager.dialog_data
    if data.get("submitting"):
        return
    if data.get("pending_upload"):
        data["error"] = t("bot.homework.finish_pending_upload_first")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    assignment = data.get("assignment")
    if not isinstance(assignment, dict):
        data["error"] = t("bot.homework.assignment_unavailable")
        await manager.show(show_mode=ShowMode.EDIT)
        return
    if data.get("outcome_unknown"):
        payload_data = data.get("publish_payload")
        if not isinstance(payload_data, dict):
            data["error"] = t("bot.homework.pending_unreconcilable")
            await manager.show(show_mode=ShowMode.EDIT)
            return
        try:
            payload = HomeworkSubmissionPayload.model_validate(payload_data)
        except ValueError as exc:
            data["error"] = t("bot.homework.pending_invalid", error=str(exc))
            await manager.show(show_mode=ShowMode.EDIT)
            return
    else:
        try:
            payload = HomeworkSubmissionPayload(
                text=str(data.get("text") or "").strip() or None,
                attachment_ids=[
                    UUID(item["id"]) for item in data.get("attachments", [])
                ],
                operation_key=UUID(data.get("operation_key") or str(uuid4())),
            )
        except (TypeError, ValueError) as exc:
            data["error"] = t("bot.homework.review_content_invalid", error=str(exc))
            await manager.show(show_mode=ShowMode.EDIT)
            return
    data.update(
        operation_key=str(payload.operation_key),
        publish_payload=payload.model_dump(mode="json"),
        submitting=True,
        error="",
        warning="",
    )
    await manager.show(show_mode=ShowMode.EDIT)
    try:
        result: HomeworkSubmissionResult = await backend(manager).submit_homework(
            callback.from_user.id,
            callback.message.chat.id,
            UUID(assignment["id"]),
            payload,
        )
    except HomeworkOutcomeUnknown as exc:
        data.update(submitting=False, outcome_unknown=True, error="", warning=str(exc))
    except (BackendError, BackendUnavailable) as exc:
        data.update(
            submitting=False,
            outcome_unknown=False,
            operation_key=None,
            publish_payload=None,
            error=str(exc),
            warning="",
        )
    else:
        assignment["status"] = result.assignment_status
        assignment["completion_source"] = result.completion_source
        notice = (
            t(
                "bot.homework.solution_saved_completed",
                version=result.version,
            )
            if result.completion_source == "STUDENT_SUBMISSION"
            else t("bot.homework.solution_saved", version=result.version)
        )
        data.update(
            assignment=assignment,
            attachments=[],
            text=None,
            pending_upload=None,
            uploading=False,
            upload_outcome_unknown=False,
            submitting=False,
            outcome_unknown=False,
            operation_key=None,
            publish_payload=None,
            error="",
            warning="",
            notice=notice,
        )
        await manager.switch_to(StudentHomeworkScreens.detail, show_mode=ShowMode.EDIT)
        return
    await manager.show(show_mode=ShowMode.EDIT)


async def cancel_submission(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Cancelling a solution requires a private chat")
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
    assignment = data.get("assignment")
    data.update(
        text=None,
        attachments=[],
        pending_upload=None,
        error="",
        notice="",
        operation_key=None,
        publish_payload=None,
    )
    if isinstance(assignment, dict):
        await manager.switch_to(StudentHomeworkScreens.detail, show_mode=ShowMode.EDIT)


async def retry_homework_list(
    callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    if callback.message is None:
        raise ValueError("Homework list requires a private chat")
    data = manager.dialog_data
    data.update(error="", skip=0)
    try:
        page = await backend(manager).read_homework_assignments(
            callback.from_user.id,
            callback.message.chat.id,
            limit=ASSIGNMENT_PAGE_SIZE,
            status=data.get("status_filter"),
        )
    except (BackendError, BackendUnavailable) as exc:
        data["error"] = str(exc)
        await manager.show(show_mode=ShowMode.EDIT)
        return
    _store_assignment_page(data, page, 0)
    await manager.switch_to(StudentHomeworkScreens.assignments, show_mode=ShowMode.EDIT)


async def close_homework(
    _callback: CallbackQuery, _button: Button, manager: DialogManager
) -> None:
    await manager.done(show_mode=ShowMode.EDIT)


def build_homework_student_dialog() -> Dialog:
    return Dialog(
        Window(
            Format(
                template(
                    "bot.homework.assignments_window",
                    "feedback",
                    "status_filter",
                    "page",
                    "notice",
                )
            ),
            Select(
                Format("{item[label]}"),
                id="assignment",
                item_id_getter=lambda item: item["id"],
                items="assignments",
                on_click=select_assignment,
            ),
            Row(
                Button(
                    Const(t("bot.homework.filter_all")),
                    id="all",
                    on_click=filter_all,
                ),
                Button(
                    Const(t("bot.homework.filter_incomplete")),
                    id="incomplete",
                    on_click=filter_incomplete,
                ),
                Button(
                    Const(t("bot.homework.filter_complete")),
                    id="complete",
                    on_click=filter_complete,
                ),
            ),
            Row(
                Button(
                    Const(t("bot.homework.previous_button")),
                    id="previous",
                    on_click=previous_assignments,
                    when="has_previous",
                ),
                Button(
                    Const(t("bot.homework.next_button")),
                    id="next",
                    on_click=next_assignments,
                    when="has_next",
                ),
            ),
            Button(
                Const(t("bot.homework.close_button")),
                id="close",
                on_click=close_homework,
            ),
            state=StudentHomeworkScreens.assignments,
        ),
        Window(
            Format(
                template(
                    "bot.homework.detail_window",
                    "feedback",
                    "assignment_text_heading",
                    "assignment_text",
                    "assignment_status",
                    "completion_label",
                    "notice",
                )
            ),
            Select(
                Format("{item[label]}"),
                id="material",
                item_id_getter=lambda item: item["id"],
                items="materials",
                on_click=download_material,
                when="has_materials",
            ),
            Row(
                Button(
                    Const(t("bot.homework.previous_assignment_text")),
                    id="previous_assignment_text",
                    on_click=previous_assignment_text_page,
                    when="has_previous_assignment_text_page",
                ),
                Button(
                    Const(t("bot.homework.next_assignment_text")),
                    id="next_assignment_text",
                    on_click=next_assignment_text_page,
                    when="has_next_assignment_text_page",
                ),
            ),
            Button(
                Format("{retry_label}"),
                id="submit",
                on_click=begin_submission,
                when="can_submit",
            ),
            Button(
                Const(t("bot.homework.back_to_homework")),
                id="back",
                on_click=back_to_assignments,
            ),
            state=StudentHomeworkScreens.detail,
        ),
        Window(
            Format(
                template(
                    "bot.homework.compose_window",
                    "feedback",
                    "text_heading",
                    "text",
                    "attachment_summary",
                    "upload_status",
                )
            ),
            TextInput("solution_text", on_success=set_solution_text),
            MessageInput(
                receive_solution_document,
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
                    on_click=remove_solution_attachment,
                    when="has_attachments",
                ),
                Button(
                    Const(t("bot.homework.clear_text")),
                    id="clear_text",
                    on_click=clear_solution_text,
                    when="has_text and can_edit",
                ),
                Button(
                    Format(
                        template(
                            "bot.homework.retry_upload_button", "pending_file_name"
                        )
                    ),
                    id="retry_upload",
                    on_click=retry_solution_upload,
                    when="upload_unknown",
                ),
            ),
            Row(
                Button(
                    Const(t("bot.homework.review_button")),
                    id="review",
                    on_click=review_submission,
                    when="can_review",
                ),
                Button(
                    Const(t("bot.common.cancel")),
                    id="cancel",
                    on_click=cancel_submission,
                    when="can_cancel",
                ),
            ),
            state=StudentHomeworkScreens.compose,
        ),
        Window(
            Format(
                template(
                    "bot.homework.review_window",
                    "feedback",
                    "assignment_text_heading",
                    "assignment_text",
                    "text_heading",
                    "text",
                    "attachment_summary",
                )
            ),
            Row(
                Button(
                    Const(t("bot.homework.previous_assignment_text")),
                    id="previous_assignment_text",
                    on_click=previous_assignment_text_page,
                    when="has_previous_assignment_text_page",
                ),
                Button(
                    Const(t("bot.homework.next_assignment_text")),
                    id="next_assignment_text",
                    on_click=next_assignment_text_page,
                    when="has_next_assignment_text_page",
                ),
            ),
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
            Button(
                Format("{submit_label}"),
                id="finish",
                on_click=finish_submission,
                when="can_finish",
            ),
            Button(
                Const(t("bot.common.back")),
                id="back",
                on_click=return_to_compose,
                when="can_edit",
            ),
            Button(
                Const(t("bot.common.cancel")),
                id="cancel",
                on_click=cancel_submission,
                when="can_cancel",
            ),
            state=StudentHomeworkScreens.review,
        ),
        Window(
            Format(template("bot.homework.retry_list_window", "feedback")),
            Button(
                Const(t("bot.homework.retry_button")),
                id="retry",
                on_click=retry_homework_list,
            ),
            Button(
                Const(t("bot.homework.close_button")),
                id="close",
                on_click=close_homework,
            ),
            state=StudentHomeworkScreens.unavailable,
        ),
        getter=student_homework_data,
        on_start=student_homework_started,
    )
