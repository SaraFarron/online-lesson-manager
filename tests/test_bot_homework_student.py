from collections.abc import Awaitable, Callable
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.models import (
    StudentProfile,
    StudentTeacherRelationship,
    TeacherProfile,
    User,
)
from backend.auth.utils import create_access_token
from backend.homework.config import HomeworkConfig, get_homework_settings
from backend.homework.models import Homework, HomeworkAttachment, HomeworkSubmission
from backend.main import app
from i18n import plural, t
from telegram.api import MAX_HOMEWORK_ATTACHMENT_BYTES, BackendClient
from telegram.runtime import build_dispatcher
from tests.bot_support import BotDriver, rendered_utf16_length

TEACHER_TELEGRAM_ID = 5_710_000_001
# Catalog page indicator without its page numbers.
PAGE_LABEL_PREFIX = t("shared.page_label", page=1, pages=2).split(" 1 ")[0]
VERSION_WORD = t("bot.homework.version_label", version=1).split()[0].lower()
STUDENT_TELEGRAM_ID = TEACHER_TELEGRAM_ID + 1
Forward = Callable[[httpx.Request], Awaitable[httpx.Response]]


async def _seed_pair(session: AsyncSession) -> tuple[User, User]:
    teacher = User(
        id=uuid4(),
        full_name="Homework Teacher",
        role="TEACHER",
        timezone="UTC",
        telegram_user_id=TEACHER_TELEGRAM_ID,
        telegram_private_chat_id=TEACHER_TELEGRAM_ID,
        is_active=True,
    )
    student = User(
        id=uuid4(),
        full_name="Alice Learner",
        role="STUDENT",
        timezone="UTC",
        teacher_id=teacher.id,
        telegram_user_id=STUDENT_TELEGRAM_ID,
        telegram_private_chat_id=STUDENT_TELEGRAM_ID,
        is_active=True,
    )
    session.add_all(
        [
            teacher,
            student,
            TeacherProfile(
                teacher_id=teacher.id,
                code="t_STUDY",
                work_start=None,
                work_end=None,
                working_days=[],
                lesson_length=60,
                between_lessons_break=5,
                max_consecutive_lessons=4,
                max_lessons_per_day=6,
            ),
            StudentProfile(student_id=student.id),
            StudentTeacherRelationship(
                student_id=student.id,
                teacher_id=teacher.id,
            ),
        ]
    )
    await session.commit()
    return teacher, student


def _auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


async def _create_assignment(
    client: httpx.AsyncClient,
    teacher: User,
    student: User,
    *,
    text: str = "Read chapter 3",
    material: tuple[str, bytes] | None = None,
) -> UUID:
    attachment_ids: list[str] = []
    if material is not None:
        staged = await client.post(
            "/api/v1/homework/attachments",
            headers={**_auth(teacher), "Idempotency-Key": str(uuid4())},
            files={"file": material},
        )
        assert staged.status_code == 201, staged.text
        attachment_ids.append(staged.json()["id"])
    response = await client.post(
        "/api/v1/homework/assignments",
        headers={**_auth(teacher), "Idempotency-Key": str(uuid4())},
        json={
            "student_id": str(student.id),
            "text": text,
            "attachment_ids": attachment_ids,
        },
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])


async def _make_student_driver(
    client: httpx.AsyncClient,
    bot_service_key: str,
    *,
    forward: Forward | None = None,
) -> tuple[BotDriver, httpx.AsyncClient, BackendClient, list[httpx.Request]]:
    requests: list[httpx.Request] = []

    async def relay(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if forward is not None:
            return await forward(request)
        return await client.send(request)

    http = httpx.AsyncClient(
        transport=httpx.MockTransport(relay), base_url="http://test"
    )
    api = BackendClient(http, bot_service_key)
    driver = BotDriver(build_dispatcher(api), user_id=STUDENT_TELEGRAM_ID)
    return driver, http, api, requests


async def _close_driver(driver: BotDriver, http: httpx.AsyncClient) -> None:
    await driver.close()
    await http.aclose()


def _button_with_prefix(driver: BotDriver, prefix: str) -> str:
    assert driver.session.last_message is not None
    markup = driver.session.last_message.reply_markup
    assert markup is not None
    return next(
        button.text
        for row in markup.inline_keyboard
        for button in row
        if button.text.startswith(prefix)
    )


async def _open_assignment(driver: BotDriver, assignment_text: str) -> None:
    await driver.click(t("bot.home.student_homework_button"))
    await driver.click(_button_with_prefix(driver, assignment_text))


async def test_student_downloads_material_and_finishes_then_resubmits(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    tmp_path: Path,
) -> None:
    app.dependency_overrides[get_homework_settings] = lambda: HomeworkConfig(
        STORAGE_PATH=tmp_path
    )
    teacher, student = await _seed_pair(db_session)
    assignment_id = await _create_assignment(
        client,
        teacher,
        student,
        material=("worksheet.pdf", b"assignment material bytes"),
    )
    driver, http, _api, _requests = await _make_student_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.student_homework_button"))
        assert "Read chapter 3" in _button_with_prefix(driver, "Read chapter 3")
        await driver.click(_button_with_prefix(driver, "Read chapter 3"))
        assert t("bot.homework.student_incomplete") in driver.session.last_message.text
        assert "worksheet.pdf" in _button_with_prefix(
            driver,
            t("bot.homework.material_download", name="worksheet.pdf", size=0).split(
                " ("
            )[0],
        )

        active_message_id = driver.session.last_message.message_id
        await driver.click(
            _button_with_prefix(
                driver,
                t("bot.homework.material_download", name="worksheet.pdf", size=0).split(
                    " ("
                )[0],
            )
        )
        assert driver.session.sent_documents == [
            (STUDENT_TELEGRAM_ID, "worksheet.pdf", b"assignment material bytes")
        ]
        assert driver.session.last_message.message_id == active_message_id
        assert (
            t("bot.homework.material_sent", name="worksheet.pdf")
            in driver.session.last_message.text
        )

        await driver.click(t("bot.homework.submit_solution"))
        answer_message_id = driver.update_id + 1
        await driver.text("My answer")
        assert driver.deleted_message_ids()[-1] == answer_message_id
        assert "My answer" in driver.session.last_message.text
        document_message_id = driver.update_id + 1
        await driver.document("solution.pdf", b"solution attachment bytes")
        assert document_message_id not in driver.deleted_message_ids()
        await driver.click(t("bot.homework.review_button"))
        assert "My answer" in driver.session.last_message.text
        assert "solution.pdf" in driver.session.last_message.text
        finish_callback = driver.callback_data(t("bot.homework.submit_finish"))
        await driver.click(data=finish_callback)
        assert (
            t("bot.homework.solution_saved_completed", version=1)
            in driver.session.last_message.text
        )
        assert (
            t("bot.homework.student_completed_by_submission")
            in driver.session.last_message.text
        )

        homework = await db_session.get(Homework, assignment_id)
        assert homework is not None
        assert homework.status == "COMPLETE"
        assert homework.completion_source == "STUDENT_SUBMISSION"
        submissions = list(
            await db_session.scalars(
                select(HomeworkSubmission)
                .where(HomeworkSubmission.homework_id == assignment_id)
                .order_by(HomeworkSubmission.version)
            )
        )
        assert [(item.version, item.text) for item in submissions] == [(1, "My answer")]
        solution_attachment = await db_session.scalar(
            select(HomeworkAttachment).where(
                HomeworkAttachment.submission_id == submissions[0].id
            )
        )
        assert solution_attachment is not None
        assert solution_attachment.file_name == "solution.pdf"
        assert (tmp_path / solution_attachment.storage_key).read_bytes() == (
            b"solution attachment bytes"
        )

        duplicate_callback = driver.callback_data(t("bot.homework.back_to_homework"))
        await driver.click(data=finish_callback)
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkSubmission)
                .where(HomeworkSubmission.homework_id == assignment_id)
            )
            == 1
        )
        await driver.click(t("bot.homework.submit_another"))
        await driver.text("Updated answer")
        await driver.click(t("bot.homework.review_button"))
        await driver.click(t("bot.homework.submit_finish"))
        assert (
            t("bot.homework.solution_saved", version=2)
            in driver.session.last_message.text
        )
        assert (
            t("bot.homework.student_completed_by_submission")
            in driver.session.last_message.text
        )
        await driver.click(data=duplicate_callback)
        versions = list(
            await db_session.scalars(
                select(HomeworkSubmission.version)
                .where(HomeworkSubmission.homework_id == assignment_id)
                .order_by(HomeworkSubmission.version)
            )
        )
        assert versions == [1, 2]
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_long_assignment_and_solution_text_paginate_with_feedback(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    tmp_path: Path,
) -> None:
    app.dependency_overrides[get_homework_settings] = lambda: HomeworkConfig(
        STORAGE_PATH=tmp_path
    )
    teacher, student = await _seed_pair(db_session)
    assignment_text = "Read: " + "🚀" * 3000
    await _create_assignment(
        client,
        teacher,
        student,
        text=assignment_text,
        material=("worksheet.pdf", b"private worksheet"),
    )

    async def unavailable_download(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and "/attachments/" in request.url.path:
            return httpx.Response(
                503, json={"detail": "storage temporarily unavailable"}
            )
        return await client.send(request)

    driver, http, _api, _requests = await _make_student_driver(
        client, bot_service_key, forward=unavailable_download
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.student_homework_button"))
        await driver.click(_button_with_prefix(driver, "Read: "))
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.assignment_text_label"),
                page=1,
                total=8,
            )
            in driver.session.last_message.text
        )
        message_id = driver.session.last_message.message_id

        await driver.click(
            _button_with_prefix(
                driver,
                t("bot.homework.material_download", name="worksheet.pdf", size=0).split(
                    " ("
                )[0],
            )
        )

        visible = driver.session.last_message.text
        assert visible.startswith("<b>❌ Ошибка</b>\n")
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.assignment_text_label"),
                page=1,
                total=8,
            )
            in visible
        )
        assert rendered_utf16_length(visible) <= 4096
        driver.callback_data(
            _button_with_prefix(
                driver,
                t("bot.homework.material_download", name="worksheet.pdf", size=0).split(
                    " ("
                )[0],
            )
        )
        send_count = sum(
            call.__api_method__ == "sendMessage" for call in driver.session.calls
        )
        await driver.click(t("bot.homework.next_assignment_text"))
        visible = driver.session.last_message.text
        assert visible.startswith("<b>❌ Ошибка</b>\n")
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.assignment_text_label"),
                page=2,
                total=8,
            )
            in visible
        )
        assert rendered_utf16_length(visible) <= 4096
        assert driver.session.last_message.message_id == message_id
        assert (
            sum(call.__api_method__ == "sendMessage" for call in driver.session.calls)
            == send_count
        )
        assert driver.session.sent_documents == []

        await driver.click(t("bot.homework.submit_solution"))
        await driver.text("🚀" * 3000)
        for index in range(5):
            await driver.document(f"{'🚀' * 120}-{index}.pdf", b"tiny file")
        await driver.text(" ")
        visible = driver.session.last_message.text
        assert visible.startswith("<b>❌ Ошибка</b>\n")
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.text_label"),
                page=1,
                total=8,
            )
            in visible
        )
        assert rendered_utf16_length(visible) <= 4096
        await driver.click(t("bot.homework.next_text"))
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.text_label"),
                page=2,
                total=8,
            )
            in driver.session.last_message.text
        )
        await driver.click(t("bot.homework.review_button"))
        visible = driver.session.last_message.text
        assert (
            t(
                "bot.homework.review_window",
                feedback="",
                assignment_text_heading="",
                assignment_text="",
                text_heading="",
                text="",
                attachment_summary="",
            ).splitlines()[0]
            in visible
        )
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.assignment_text_label"),
                page=2,
                total=8,
            )
            in visible
        )
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.text_label"),
                page=2,
                total=8,
            )
            in visible
        )
        assert "❌ Error" not in visible
        assert rendered_utf16_length(visible) <= 4096
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_unknown_student_upload_keeps_pending_file_for_same_operation_retry(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    tmp_path: Path,
) -> None:
    app.dependency_overrides[get_homework_settings] = lambda: HomeworkConfig(
        STORAGE_PATH=tmp_path
    )
    teacher, student = await _seed_pair(db_session)
    await _create_assignment(client, teacher, student)
    upload_keys: list[str] = []
    lose_first_response = True

    async def lose_upload_response(request: httpx.Request) -> httpx.Response:
        nonlocal lose_first_response
        if (
            request.method == "POST"
            and request.url.path == "/api/v1/homework/attachments"
        ):
            upload_keys.append(request.headers["Idempotency-Key"])
            response = await client.send(request)
            if lose_first_response:
                lose_first_response = False
                raise httpx.ReadTimeout("Upload response lost")
            return response
        return await client.send(request)

    driver, http, _api, _requests = await _make_student_driver(
        client, bot_service_key, forward=lose_upload_response
    )
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Read chapter 3")
        await driver.click(t("bot.homework.submit_solution"))
        await driver.document("retry.pdf", b"original bytes")
        assert driver.session.last_message.text.startswith("<b>⚠️ Внимание</b>\n")
        driver.callback_data(
            t("bot.homework.retry_upload_button", pending_file_name="retry.pdf")
        )

        await driver.document("replacement.pdf", b"must not replace pending file")

        visible = driver.session.last_message.text
        assert visible.startswith("<b>❌ Ошибка</b>\n")
        assert "⚠️ Внимание" in visible
        assert "replacement.pdf" not in visible
        driver.callback_data(
            t("bot.homework.retry_upload_button", pending_file_name="retry.pdf")
        )
        assert len(upload_keys) == 1

        await driver.click(
            t("bot.homework.retry_upload_button", pending_file_name="retry.pdf")
        )
        assert upload_keys[0] == upload_keys[1]
        assert "retry.pdf" in driver.session.last_message.text
        assert "⚠️ Внимание" not in driver.session.last_message.text
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkAttachment)
                .where(HomeworkAttachment.file_name == "retry.pdf")
            )
            == 1
        )
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_unknown_submission_retries_same_operation_without_duplicate_version(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student = await _seed_pair(db_session)
    assignment_id = await _create_assignment(client, teacher, student)
    submission_requests: list[bytes] = []
    lose_first_response = True

    async def lose_first_result(request: httpx.Request) -> httpx.Response:
        nonlocal lose_first_response
        response = await client.send(request)
        if request.method == "POST" and request.url.path.endswith("/submissions"):
            submission_requests.append(request.content)
            if lose_first_response:
                lose_first_response = False
                return httpx.Response(503, json={"detail": "response lost"})
        return response

    driver, http, _api, _requests = await _make_student_driver(
        client, bot_service_key, forward=lose_first_result
    )
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Read chapter 3")
        await driver.click(t("bot.homework.submit_solution"))
        await driver.text("My answer")
        await driver.click(t("bot.homework.review_button"))
        await driver.click(t("bot.homework.submit_finish"))
        assert driver.session.last_message.text.startswith("<b>⚠️ Внимание</b>\n")
        assert "результат сохранения домашнего задания неизвестен" in (
            driver.session.last_message.text.lower()
        )
        assert "❌ Error" not in driver.session.last_message.text
        assert t("bot.homework.submit_retry_finish") in _button_with_prefix(
            driver, t("bot.homework.submit_retry_finish")
        )
        await driver.click(t("bot.homework.submit_retry_finish"))
        assert (
            t("bot.homework.solution_saved_completed", version=1)
            in driver.session.last_message.text
        )
        assert "⚠️ Внимание" not in driver.session.last_message.text
        assert len(submission_requests) == 2
        assert submission_requests[0] == submission_requests[1]
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkSubmission)
                .where(HomeworkSubmission.homework_id == assignment_id)
            )
            == 1
        )
        homework = await db_session.get(Homework, assignment_id)
        assert homework is not None
        assert homework.completion_source == "STUDENT_SUBMISSION"
    finally:
        await _close_driver(driver, http)


async def test_stale_deleted_assignment_does_not_report_completion(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student = await _seed_pair(db_session)
    assignment_id = await _create_assignment(client, teacher, student)
    driver, http, _api, _requests = await _make_student_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.student_homework_button"))
        stale_selection = driver.callback_data(
            _button_with_prefix(driver, "Read chapter 3")
        )
        deleted = await client.delete(
            f"/api/v1/homework/assignments/{assignment_id}",
            headers=_auth(teacher),
        )
        assert deleted.status_code == 204
        await driver.click(data=stale_selection)
        assert t("bot.homework.assignment_deleted") in driver.session.last_message.text
        assert VERSION_WORD not in driver.session.last_message.text.lower()
        assert all(
            not button.text.startswith("Read chapter 3")
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
        )
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkSubmission)
                .where(HomeworkSubmission.homework_id == assignment_id)
            )
            == 0
        )
    finally:
        await _close_driver(driver, http)


async def test_teacher_completed_assignment_blocks_student_submission(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student = await _seed_pair(db_session)
    assignment_id = await _create_assignment(client, teacher, student)
    completed = await client.post(
        f"/api/v1/homework/assignments/{assignment_id}/complete",
        headers=_auth(teacher),
        json={},
    )
    assert completed.status_code == 200, completed.text

    driver, http, _api, _requests = await _make_student_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Read chapter 3")
        assert (
            t("bot.homework.student_completed_by_teacher")
            in driver.session.last_message.text
        )
        assert all(
            t("bot.homework.submit_solution") not in button.text
            and t("bot.homework.submit_another") not in button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
        )
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkSubmission)
                .where(HomeworkSubmission.homework_id == assignment_id)
            )
            == 0
        )
    finally:
        await _close_driver(driver, http)


async def test_student_assignment_list_paginates_and_filters_status(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student = await _seed_pair(db_session)
    assignment_ids = [
        await _create_assignment(
            client, teacher, student, text=f"Assignment {index:02}"
        )
        for index in range(21)
    ]
    completed = await client.post(
        f"/api/v1/homework/assignments/{assignment_ids[0]}/complete",
        headers=_auth(teacher),
        json={},
    )
    assert completed.status_code == 200, completed.text

    driver, http, _api, _requests = await _make_student_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.student_homework_button"))
        assert (
            f"{t('shared.page_label', page=1, pages=2)} {plural('bot.homework.assignments_count', 21)}"
            in driver.session.last_message.text
        )
        await driver.click(t("bot.homework.next_button"))
        assert (
            f"{t('shared.page_label', page=2, pages=2)} {plural('bot.homework.assignments_count', 21)}"
            in driver.session.last_message.text
        )
        await driver.click(t("bot.homework.filter_complete"))
        assert PAGE_LABEL_PREFIX not in driver.session.last_message.text
        assert (
            t("bot.homework.status_complete")
            in _button_with_prefix(driver, "Assignment").lower()
        )
        await driver.click(t("bot.homework.filter_incomplete"))
        assert PAGE_LABEL_PREFIX not in driver.session.last_message.text
    finally:
        await _close_driver(driver, http)


async def test_oversized_solution_is_rejected_before_telegram_download(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student = await _seed_pair(db_session)
    assignment_id = await _create_assignment(client, teacher, student)
    driver, http, _api, _requests = await _make_student_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Read chapter 3")
        await driver.click(t("bot.homework.submit_solution"))
        get_file_calls = sum(
            call.__api_method__ == "getFile" for call in driver.session.calls
        )
        await driver.document(
            "too-large.pdf",
            b"x",
            advertised_size=MAX_HOMEWORK_ATTACHMENT_BYTES + 1,
        )
        assert (
            t("bot.homework.attachment_limit_exceeded")
            in driver.session.last_message.text
        )
        assert (
            sum(call.__api_method__ == "getFile" for call in driver.session.calls)
            == get_file_calls
        )
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkSubmission)
                .where(HomeworkSubmission.homework_id == assignment_id)
            )
            == 0
        )
    finally:
        await _close_driver(driver, http)


async def test_cancelled_solution_cleans_staged_file_without_completing_assignment(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    tmp_path: Path,
) -> None:
    app.dependency_overrides[get_homework_settings] = lambda: HomeworkConfig(
        STORAGE_PATH=tmp_path
    )
    teacher, student = await _seed_pair(db_session)
    assignment_id = await _create_assignment(client, teacher, student)
    driver, http, _api, _requests = await _make_student_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Read chapter 3")
        await driver.click(t("bot.homework.submit_solution"))
        await driver.document("draft.pdf", b"discard this solution")
        await driver.click(t("bot.common.cancel"))
        assert "Read chapter 3" in driver.session.last_message.text
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkAttachment)
                .where(HomeworkAttachment.homework_id == assignment_id)
            )
            == 0
        )
        assert not list(tmp_path.iterdir())
        homework = await db_session.get(Homework, assignment_id)
        assert homework is not None
        assert homework.status == "INCOMPLETE"
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkSubmission)
                .where(HomeworkSubmission.homework_id == assignment_id)
            )
            == 0
        )
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_submission_rejected_if_teacher_completes_draft_assignment(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    teacher, student = await _seed_pair(db_session)
    assignment_id = await _create_assignment(client, teacher, student)
    driver, http, _api, _requests = await _make_student_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Read chapter 3")
        await driver.click(t("bot.homework.submit_solution"))
        await driver.text("A draft answer")
        await driver.click(t("bot.homework.review_button"))
        completed = await client.post(
            f"/api/v1/homework/assignments/{assignment_id}/complete",
            headers=_auth(teacher),
            json={},
        )
        assert completed.status_code == 200, completed.text

        await driver.click(t("bot.homework.submit_finish"))
        assert "A draft answer" in driver.session.last_message.text
        assert VERSION_WORD not in driver.session.last_message.text.lower()
        assert t("bot.homework.submit_finish") in _button_with_prefix(
            driver, t("bot.homework.submit_finish")
        )
        homework = await db_session.get(Homework, assignment_id)
        assert homework is not None
        assert homework.status == "COMPLETE"
        assert homework.completion_source == "TEACHER"
        assert (
            await db_session.scalar(
                select(func.count())
                .select_from(HomeworkSubmission)
                .where(HomeworkSubmission.homework_id == assignment_id)
            )
            == 0
        )
    finally:
        await _close_driver(driver, http)


async def test_student_homework_backend_failure_can_be_retried(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    _teacher, _student = await _seed_pair(db_session)
    fail_list = True

    async def fail_once(request: httpx.Request) -> httpx.Response:
        nonlocal fail_list
        if (
            fail_list
            and request.method == "GET"
            and request.url.path == "/api/v1/homework/assignments"
        ):
            fail_list = False
            return httpx.Response(503, json={"detail": "temporarily unavailable"})
        return await client.send(request)

    driver, http, _api, _requests = await _make_student_driver(
        client, bot_service_key, forward=fail_once
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.student_homework_button"))
        assert "Бэкенд недоступен" in driver.session.last_message.text
        await driver.click(t("bot.homework.retry_button"))
        assert (
            t(
                "bot.homework.assignments_window",
                feedback="",
                status_filter=t("bot.homework.filter_all"),
                page="",
                notice="",
            ).splitlines()[0]
            in driver.session.last_message.text
        )
        assert "temporarily unavailable" not in driver.session.last_message.text
    finally:
        await _close_driver(driver, http)
