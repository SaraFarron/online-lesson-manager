import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import telegram.dialogs.homework.teacher_creation as homework_dialogs
from backend.auth.models import StudentProfile, TeacherProfile, User
from backend.auth.utils import create_access_token
from backend.constants import EventType
from backend.events.models import Event, RecurrentEvent
from backend.homework.config import HomeworkConfig, get_homework_settings
from backend.homework.models import Homework, HomeworkAttachment
from backend.main import app
from backend.schedule.router import get_schedule_clock
from i18n import plural, t
from telegram.api import (
    MAX_HOMEWORK_ATTACHMENT_BYTES,
    BackendClient,
    BackendUnavailable,
    HomeworkAssignment,
)
from telegram.runtime import build_dispatcher
from tests.bot_support import BotDriver, rendered_utf16_length

TEACHER_TELEGRAM_ID = 5_700_000_001
STUDENT_TELEGRAM_ID = TEACHER_TELEGRAM_ID + 1
FORWARD = Callable[[httpx.Request], Awaitable[httpx.Response]]
# Catalog text for the page indicator without its page numbers.
PAGE_LABEL_PREFIX = t("shared.page_label", page=1, pages=2).split(" 1 ")[0]


def _week_label(start: str, end: str) -> str:
    return f"Неделя: {t('bot.homework.lesson_week_range', start=start, end=end)}"


def _lesson_option(time: str, *, recurring: bool = False) -> str:
    kind_key = (
        "bot.homework.lesson_kind_recurrent"
        if recurring
        else "bot.homework.lesson_kind_one_off"
    )
    return t(
        "bot.homework.lesson_option_label",
        date="Вт, 5 нояб.",
        time=time,
        kind=t(kind_key),
    )


async def _seed(
    session: AsyncSession, *, student_count: int = 1
) -> tuple[User, list[User]]:
    teacher = User(
        id=uuid4(),
        full_name="Homework Teacher",
        role="TEACHER",
        timezone="UTC",
        telegram_user_id=TEACHER_TELEGRAM_ID,
        telegram_private_chat_id=TEACHER_TELEGRAM_ID,
        is_active=True,
    )
    students = [
        User(
            id=uuid4(),
            full_name="Alice Learner" if index == 0 else f"Student {index - 1:02d}",
            role="STUDENT",
            timezone="UTC",
            teacher_id=teacher.id,
            telegram_user_id=STUDENT_TELEGRAM_ID + index,
            telegram_private_chat_id=STUDENT_TELEGRAM_ID + index,
            is_active=True,
        )
        for index in range(student_count)
    ]
    session.add_all(
        [
            teacher,
            *students,
            TeacherProfile(
                teacher_id=teacher.id,
                code="t_HOMWRK",
                work_start=None,
                work_end=None,
                working_days=[],
                lesson_length=60,
                between_lessons_break=5,
                max_consecutive_lessons=4,
                max_lessons_per_day=6,
            ),
            *(StudentProfile(student_id=student.id) for student in students),
        ]
    )
    await session.commit()
    return teacher, students


async def _make_driver(
    client: httpx.AsyncClient,
    bot_service_key: str,
    telegram_id: int = TEACHER_TELEGRAM_ID,
    forward: FORWARD | None = None,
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
    driver = BotDriver(build_dispatcher(api), user_id=telegram_id)
    return driver, http, api, requests


async def _close_driver(driver: BotDriver, http: httpx.AsyncClient) -> None:
    await driver.close()
    await http.aclose()


async def _open_assignment(driver: BotDriver, student_label: str) -> None:
    await driver.click(t("bot.home.teacher_homework_button"))
    await driver.click(student_label)


async def _student_assignments(
    api: BackendClient, student: User
) -> list[HomeworkAssignment]:
    if student.telegram_user_id is None or student.telegram_private_chat_id is None:
        raise AssertionError("Seeded student must have a Telegram identity")
    api.tokens[student.telegram_user_id] = create_access_token(str(student.id))
    page = await api.read_homework_assignments(
        student.telegram_user_id, student.telegram_private_chat_id
    )
    return page.items


async def test_teacher_publishes_text_file_and_mixed_assignments(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    tmp_path: Path,
) -> None:
    app.dependency_overrides[get_homework_settings] = lambda: HomeworkConfig(
        STORAGE_PATH=tmp_path
    )
    _teacher, students = await _seed(db_session)
    student = students[0]
    driver, http, api, _requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        original_message_id = driver.session.last_message.message_id
        await _open_assignment(driver, "Alice Learner")
        await driver.text("Read chapter 3")
        assert "Read chapter 3" in driver.session.last_message.text
        await driver.click(t("bot.homework.publish_assignment"))

        await _open_assignment(driver, "Alice Learner")
        await driver.document("worksheet.pdf", b"worksheet contents")
        assert "worksheet.pdf" in driver.session.last_message.text
        await driver.click(t("bot.homework.publish_assignment"))

        await _open_assignment(driver, "Alice Learner")
        await driver.text("Complete the worksheet")
        await driver.document("page-one.pdf", b"page one", media_group_id="album-1")
        await driver.document("page-two.pdf", b"page two", media_group_id="album-1")
        assert "Complete the worksheet" in driver.session.last_message.text
        await driver.click(t("bot.homework.publish_assignment"))

        assignments = await _student_assignments(api, student)
        assert len(assignments) == 3
        assert {assignment.text for assignment in assignments} == {
            "Read chapter 3",
            None,
            "Complete the worksheet",
        }
        if student.telegram_user_id is None or student.telegram_private_chat_id is None:
            raise AssertionError("Seeded student must have a Telegram identity")
        details = [
            await api.read_homework_assignment(
                student.telegram_user_id,
                student.telegram_private_chat_id,
                assignment.id,
            )
            for assignment in assignments
        ]
        assert sorted(len(detail.materials) for detail in details) == [0, 1, 2]
        assert {
            material.file_name for detail in details for material in detail.materials
        } == {"worksheet.pdf", "page-one.pdf", "page-two.pdf"}
        assert driver.session.last_message.message_id == original_message_id
        assert (
            sum(call.__api_method__ == "sendMessage" for call in driver.session.calls)
            == 1
        )
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_homework_picker_is_teacher_only_and_paginated(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    _teacher, students = await _seed(db_session, student_count=21)
    driver, http, _api, _requests = await _make_driver(client, bot_service_key)
    student_driver, student_http, _student_api, _student_requests = await _make_driver(
        client, bot_service_key, students[0].telegram_user_id
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.teacher_homework_button"))
        assert (
            f"{t('shared.page_label', page=1, pages=2)} {plural('bot.homework.students_count', 21)}"
            in driver.session.last_message.text
        )
        driver.callback_data(t("bot.homework.next_button"))
        await driver.click(t("bot.homework.next_button"))
        student_choice = next(
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
            if "Student 19" in button.text
        )
        await driver.click(student_choice)
        assert "Student 19" in driver.session.last_message.text
        await driver.click(t("bot.common.cancel"))

        await student_driver.text("/start")
        markup = student_driver.session.last_message.reply_markup
        assert markup is not None
        assert any(
            button.text == t("bot.home.student_homework_button")
            for row in markup.inline_keyboard
            for button in row
        )
    finally:
        await _close_driver(driver, http)
        await _close_driver(student_driver, student_http)


async def test_assignment_can_link_exact_upcoming_lesson_occurrence(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    monkeypatch,
) -> None:
    teacher, students = await _seed(db_session)
    student = students[0]
    occurrence_start = datetime(2030, 11, 5, 9)
    lesson = Event(
        teacher_id=teacher.id,
        user_id=student.id,
        event_type=EventType.LESSON.value,
        start=occurrence_start,
        end=datetime(2030, 11, 5, 10),
        post_break_minutes=0,
    )
    db_session.add(lesson)
    recurrent_lesson = RecurrentEvent(
        teacher_id=teacher.id,
        user_id=student.id,
        event_type=EventType.LESSON.value,
        start=datetime(2030, 11, 5, 11),
        end=datetime(2030, 11, 5, 12),
        interval=7,
        interval_end=datetime(2030, 11, 26, 11),
        post_break_minutes=0,
        recurrence_mode="TEACHER_LOCAL",
        recurrence_timezone="UTC",
    )
    db_session.add(recurrent_lesson)
    await db_session.commit()
    now = datetime(2030, 11, 4, 12, tzinfo=UTC)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz is not None else now.replace(tzinfo=None)

    monkeypatch.setattr(homework_dialogs, "datetime", FixedDateTime)
    monkeypatch.setitem(app.dependency_overrides, get_schedule_clock, lambda: now)
    driver, http, api, requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        await driver.text("Prepare for the lesson")
        await driver.click(t("bot.homework.link_lesson_button"))
        assert (
            _week_label("Пн, 4 нояб.", "Вс, 10 нояб.")
            in driver.session.last_message.text
        )
        assert (
            t("bot.home.timezone_line", timezone="UTC")
            in driver.session.last_message.text
        )
        assert PAGE_LABEL_PREFIX not in driver.session.last_message.text
        lesson_choice = next(
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
            if _lesson_option("9:00") in button.text
        )
        await driver.click(lesson_choice)
        assert _lesson_option("9:00") in driver.session.last_message.text
        assert "2030-11-05" not in driver.session.last_message.text
        assert "(UTC" not in driver.session.last_message.text
        await driver.click(t("bot.homework.publish_assignment"))

        assignments = await _student_assignments(api, student)
        assert len(assignments) == 1
        linked_lesson = assignments[0].lesson_occurrence
        assert linked_lesson is not None
        assert linked_lesson.kind == "EVENT"
        assert linked_lesson.source_id == lesson.id
        assert linked_lesson.starts_at == now.replace(
            year=occurrence_start.year,
            month=occurrence_start.month,
            day=occurrence_start.day,
            hour=occurrence_start.hour,
            minute=occurrence_start.minute,
        )
        assignment_writes = [
            request
            for request in requests
            if request.method == "POST"
            and request.url.path == "/api/v1/homework/assignments"
        ]
        assert len(assignment_writes) == 1
        one_off_payload = json.loads(assignment_writes[0].content)
        assert one_off_payload["lesson_occurrence"]["kind"] == "EVENT"
        assert one_off_payload["lesson_occurrence"]["source_id"] == str(lesson.id)
        assert datetime.fromisoformat(
            one_off_payload["lesson_occurrence"]["starts_at"]
        ) == datetime(2030, 11, 5, 9, tzinfo=UTC)

        await _open_assignment(driver, "Alice Learner")
        await driver.text("Review this recurring lesson")
        await driver.click(t("bot.homework.link_lesson_button"))
        recurring_choice = next(
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
            if _lesson_option("11:00", recurring=True) in button.text
        )
        await driver.click(recurring_choice)
        await driver.click(t("bot.homework.publish_assignment"))

        assignments = await _student_assignments(api, student)
        recurrent_assignment = next(
            item for item in assignments if item.text == "Review this recurring lesson"
        )
        linked_occurrence = recurrent_assignment.lesson_occurrence
        assert linked_occurrence is not None
        assert linked_occurrence.kind == "RECURRENT_EVENT"
        assert linked_occurrence.source_id == recurrent_lesson.id
        assert linked_occurrence.starts_at == datetime(2030, 11, 5, 11, tzinfo=UTC)
        assignment_writes = [
            request
            for request in requests
            if request.method == "POST"
            and request.url.path == "/api/v1/homework/assignments"
        ]
        assert len(assignment_writes) == 2
        recurring_payload = json.loads(assignment_writes[1].content)
        assert recurring_payload["lesson_occurrence"]["kind"] == "RECURRENT_EVENT"
        assert recurring_payload["lesson_occurrence"]["source_id"] == str(
            recurrent_lesson.id
        )
        assert datetime.fromisoformat(
            recurring_payload["lesson_occurrence"]["starts_at"]
        ) == datetime(2030, 11, 5, 11, tzinfo=UTC)
    finally:
        await _close_driver(driver, http)


async def test_lesson_picker_fallback_week_label_and_week_navigation(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    monkeypatch,
) -> None:
    await _seed(db_session)
    now = datetime(2030, 11, 4, 12, tzinfo=UTC)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz is not None else now.replace(tzinfo=None)

    async def unavailable_schedule_week(
        _client: BackendClient, _sender_id: int, _chat_id: int, _requested_date=None
    ) -> None:
        raise BackendUnavailable()

    monkeypatch.setattr(homework_dialogs, "datetime", FixedDateTime)
    monkeypatch.setattr(BackendClient, "read_schedule_week", unavailable_schedule_week)
    monkeypatch.setitem(app.dependency_overrides, get_schedule_clock, lambda: now)
    driver, http, _api, _requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        await driver.click(t("bot.homework.link_lesson_button"))
        assert (
            _week_label("Пн, 4 нояб.", "Вс, 10 нояб.")
            in driver.session.last_message.text
        )
        assert (
            t("bot.homework.lesson_no_upcoming") not in driver.session.last_message.text
        )
        assert "2030-11-" not in driver.session.last_message.text
        assert PAGE_LABEL_PREFIX not in driver.session.last_message.text

        await driver.click(t("bot.homework.later_week_button"))
        assert (
            _week_label("Пн, 11 нояб.", "Вс, 17 нояб.")
            in driver.session.last_message.text
        )
        await driver.click(t("bot.homework.earlier_week_button"))
        assert (
            _week_label("Пн, 4 нояб.", "Вс, 10 нояб.")
            in driver.session.last_message.text
        )
    finally:
        await _close_driver(driver, http)


async def test_lesson_picker_option_pagination_stays_bounded_without_page_count(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    monkeypatch,
) -> None:
    teacher, students = await _seed(db_session)
    student = students[0]
    now = datetime(2030, 11, 4, 12, tzinfo=UTC)
    starts = [datetime(2030, 11, 5, 8) + timedelta(hours=index) for index in range(11)]
    db_session.add_all(
        [
            Event(
                teacher_id=teacher.id,
                user_id=student.id,
                event_type=EventType.LESSON.value,
                start=start,
                end=start + timedelta(minutes=30),
                post_break_minutes=0,
            )
            for start in starts
        ]
    )
    await db_session.commit()

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz is not None else now.replace(tzinfo=None)

    monkeypatch.setattr(homework_dialogs, "datetime", FixedDateTime)
    monkeypatch.setitem(app.dependency_overrides, get_schedule_clock, lambda: now)
    driver, http, _api, _requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        await driver.click(t("bot.homework.link_lesson_button"))
        assert (
            _week_label("Пн, 4 нояб.", "Вс, 10 нояб.")
            in driver.session.last_message.text
        )
        assert PAGE_LABEL_PREFIX not in driver.session.last_message.text
        option_labels = [
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
            if button.text.endswith(f"({t('bot.homework.lesson_kind_one_off')})")
        ]
        assert len(option_labels) == 10
        assert _lesson_option("8:00") in option_labels

        await driver.click(t("bot.homework.next_options_button"))
        next_page_labels = [
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
            if button.text.endswith(f"({t('bot.homework.lesson_kind_one_off')})")
        ]
        assert next_page_labels == [_lesson_option("18:00")]
        assert PAGE_LABEL_PREFIX not in driver.session.last_message.text

        await driver.click(t("bot.homework.previous_options_button"))
        first_page_labels = [
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
            if button.text.endswith(f"({t('bot.homework.lesson_kind_one_off')})")
        ]
        assert len(first_page_labels) == 10
        await driver.click(first_page_labels[0])
        assert (
            f"{t('bot.lessons.lesson_label')}: {_lesson_option('8:00')}"
            in driver.session.last_message.text
        )
    finally:
        await _close_driver(driver, http)


async def test_cancel_removes_staged_files_and_oversized_files_are_rejected(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    tmp_path: Path,
) -> None:
    app.dependency_overrides[get_homework_settings] = lambda: HomeworkConfig(
        STORAGE_PATH=tmp_path
    )
    _teacher, _students = await _seed(db_session)
    driver, http, api, _requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        for index in range(5):
            await driver.document(f"draft-{index}.pdf", f"draft {index}".encode())
        staged_count = await db_session.scalar(
            select(func.count()).select_from(HomeworkAttachment)
        )
        assert staged_count == 5
        get_file_count = sum(
            call.__api_method__ == "getFile" for call in driver.session.calls
        )
        await driver.document("sixth.pdf", b"exceeds count")
        assert (
            plural("bot.homework.attachments_limit", 5)
            in driver.session.last_message.text
        )
        assert (
            sum(call.__api_method__ == "getFile" for call in driver.session.calls)
            == get_file_count
        )
        await driver.click(t("bot.common.cancel"))
        staged_count = await db_session.scalar(
            select(func.count()).select_from(HomeworkAttachment)
        )
        assignment_count = await db_session.scalar(
            select(func.count()).select_from(Homework)
        )
        assert staged_count == assignment_count == 0
        assert not list(tmp_path.iterdir())

        await _open_assignment(driver, "Alice Learner")
        get_file_count = sum(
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
            == get_file_count
        )
        await driver.click(t("bot.common.cancel"))
        assert await _student_assignments(api, _students[0]) == []
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_upload_failure_does_not_publish_assignment(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    tmp_path: Path,
) -> None:
    app.dependency_overrides[get_homework_settings] = lambda: HomeworkConfig(
        STORAGE_PATH=tmp_path
    )
    _teacher, students = await _seed(db_session)

    async def fail_upload(request: httpx.Request) -> httpx.Response:
        if (
            request.method == "POST"
            and request.url.path == "/api/v1/homework/attachments"
        ):
            return httpx.Response(413, json={"detail": "file too large"})
        return await client.send(request)

    driver, http, api, _requests = await _make_driver(
        client, bot_service_key, forward=fail_upload
    )
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        await driver.document("rejected.pdf", b"not stored")
        assert "20 МиБ" in driver.session.last_message.text
        assert await _student_assignments(api, students[0]) == []
        assert (
            await db_session.scalar(
                select(func.count()).select_from(HomeworkAttachment)
            )
            == 0
        )
        await driver.click(t("bot.common.cancel"))
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_unknown_upload_and_publish_retry_reuses_operation_keys(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
    tmp_path: Path,
) -> None:
    app.dependency_overrides[get_homework_settings] = lambda: HomeworkConfig(
        STORAGE_PATH=tmp_path
    )
    _teacher, students = await _seed(db_session)
    lost_upload = False
    lost_publish = False
    upload_keys: list[str] = []
    publish_keys: list[str] = []

    async def lose_first_responses(request: httpx.Request) -> httpx.Response:
        nonlocal lost_upload, lost_publish
        response = await client.send(request)
        if (
            request.method == "POST"
            and request.url.path == "/api/v1/homework/attachments"
        ):
            upload_keys.append(request.headers["Idempotency-Key"])
            if not lost_upload:
                lost_upload = True
                raise httpx.ReadTimeout("Upload response lost")
        if (
            request.method == "POST"
            and request.url.path == "/api/v1/homework/assignments"
        ):
            publish_keys.append(request.headers["Idempotency-Key"])
            if not lost_publish:
                lost_publish = True
                raise httpx.ReadTimeout("Publish response lost")
        return response

    driver, http, api, _requests = await _make_driver(
        client, bot_service_key, forward=lose_first_responses
    )
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        await driver.document("retry.pdf", b"same bytes")
        assert driver.session.last_message.text.startswith("<b>⚠️ Внимание</b>\n")
        driver.callback_data(
            t("bot.homework.retry_upload_button", pending_file_name="retry.pdf")
        )
        await driver.click(
            t("bot.homework.retry_upload_button", pending_file_name="retry.pdf")
        )
        await driver.click(t("bot.homework.publish_assignment"))
        assert driver.session.last_message.text.startswith("<b>⚠️ Внимание</b>\n")
        driver.callback_data(t("bot.homework.publish_retry"))
        await driver.click(t("bot.homework.publish_retry"))

        assignments = await _student_assignments(api, students[0])
        assert len(assignments) == 1
        assert upload_keys[0] == upload_keys[1]
        assert publish_keys[0] == publish_keys[1]
        assert await db_session.scalar(select(func.count()).select_from(Homework)) == 1
        assert (
            await db_session.scalar(
                select(func.count()).select_from(HomeworkAttachment)
            )
            == 1
        )
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_long_assignment_text_paginates_with_feedback_and_edit_in_place(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    _teacher, _students = await _seed(db_session)
    driver, http, _api, _requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        source = "🚀" * 3000
        await driver.text(source)
        message_id = driver.session.last_message.message_id
        send_count = sum(
            call.__api_method__ == "sendMessage" for call in driver.session.calls
        )

        await driver.text("   ")

        visible = driver.session.last_message.text
        assert visible.startswith("<b>❌ Ошибка</b>\n")
        assert visible.count(t("bot.homework.assignment_text_blank")) == 1
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.text_label"),
                page=1,
                total=5,
            )
            in visible
        )
        assert rendered_utf16_length(visible) <= 4096
        assert driver.session.last_message.message_id == message_id
        assert (
            sum(call.__api_method__ == "sendMessage" for call in driver.session.calls)
            == send_count
        )
        driver.callback_data(t("bot.homework.next_text"))

        await driver.click(t("bot.homework.next_text"))
        visible = driver.session.last_message.text
        assert visible.startswith("<b>❌ Ошибка</b>\n")
        assert (
            t(
                "bot.homework.text_page_heading",
                label=t("bot.homework.text_label"),
                page=2,
                total=5,
            )
            in visible
        )
        assert rendered_utf16_length(visible) <= 4096
        assert driver.session.last_message.message_id == message_id

        assert driver.callback_data(t("bot.homework.publish_assignment"))
        assert t("bot.homework.review_button") not in [
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
        ]
    finally:
        await _close_driver(driver, http)


def _labels(driver: BotDriver) -> list[str]:
    return [
        button.text
        for row in driver.session.last_message.reply_markup.inline_keyboard
        for button in row
    ]


async def test_assignment_text_message_is_removed_and_compose_publishes_directly(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    _teacher, students = await _seed(db_session)
    driver, http, api, _requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.teacher_homework_button"))
        assert PAGE_LABEL_PREFIX not in driver.session.last_message.text
        await driver.click("Alice Learner")
        assert t("bot.homework.publish_assignment") not in _labels(driver)

        blank_message_id = driver.update_id + 1
        await driver.text("   ")
        assert blank_message_id not in driver.deleted_message_ids()

        text_message_id = driver.update_id + 1
        await driver.text("Read chapter 4")
        assert driver.deleted_message_ids()[-1] == text_message_id
        assert "Read chapter 4" in driver.session.last_message.text
        assert t("bot.homework.review_button") not in _labels(driver)
        assert t("bot.homework.publish_assignment") in _labels(driver)

        await driver.click(t("bot.homework.publish_assignment"))
        assignments = await _student_assignments(api, students[0])
        assert [assignment.text for assignment in assignments] == ["Read chapter 4"]
        assert (
            t("bot.homework.assignment_published") in driver.session.last_message.text
        )
    finally:
        await _close_driver(driver, http)


async def test_assignment_text_delete_failure_warns_and_keeps_draft(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    await _seed(db_session)
    driver, http, _api, _requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        driver.session.delete_failure = "Bad Request: message to delete not found"
        await driver.text("Keep this draft")
        text = driver.session.last_message.text
        assert "Ввод принят, но Telegram не смог удалить ваше сообщение" in text
        assert "Keep this draft" in text
        assert t("bot.homework.publish_assignment") in _labels(driver)
    finally:
        await _close_driver(driver, http)


async def test_publish_rejects_empty_and_oversized_drafts_without_an_api_call() -> None:
    class Manager:
        def __init__(self, data: dict) -> None:
            self.dialog_data = data
            self.middleware_data: dict = {}
            self.shows = 0

        async def show(self, **_: object) -> None:
            self.shows += 1

    callback = SimpleNamespace(message=SimpleNamespace(), from_user=SimpleNamespace())
    empty = Manager({"text": " ", "attachments": [], "student_id": str(uuid4())})
    oversized = Manager(
        {
            "text": None,
            "student_id": str(uuid4()),
            "attachments": [
                {"id": str(uuid4()), "byte_size": 51 * 1024 * 1024, "file_name": "a"}
            ],
        }
    )

    # An API call would need a backend client, which these managers do not provide.
    await homework_dialogs.publish_assignment(callback, None, empty)
    await homework_dialogs.publish_assignment(callback, None, oversized)

    assert t("bot.homework.assignment_needs_content") in empty.dialog_data["error"]
    assert t("bot.homework.assignment_remove_files") in oversized.dialog_data["error"]
    assert not empty.dialog_data.get("submitting")
    assert not oversized.dialog_data.get("submitting")


async def test_unknown_publish_outcome_blocks_text_edits_on_compose(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    await _seed(db_session)
    lost = False

    async def lose_publish(request: httpx.Request) -> httpx.Response:
        nonlocal lost
        response = await client.send(request)
        if (
            request.method == "POST"
            and request.url.path == "/api/v1/homework/assignments"
            and not lost
        ):
            lost = True
            raise httpx.ReadTimeout("Publish response lost")
        return response

    driver, http, _api, _requests = await _make_driver(
        client, bot_service_key, forward=lose_publish
    )
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        await driver.text("Original text")
        await driver.click(t("bot.homework.publish_assignment"))
        assert t("bot.homework.publish_retry") in _labels(driver)
        assert t("bot.common.cancel") not in _labels(driver)

        await driver.text("Replacement text")
        assert t("bot.homework.publish_retry_first") in driver.session.last_message.text
        assert "Original text" in driver.session.last_message.text
        assert "Replacement text" not in driver.session.last_message.text
    finally:
        await _close_driver(driver, http)
        app.dependency_overrides.pop(get_homework_settings, None)


async def test_publish_notice_is_formatted_once_and_cleared_by_later_flows(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    bot_service_key: str,
) -> None:
    _teacher, _students = await _seed(db_session)
    driver, http, _api, _requests = await _make_driver(client, bot_service_key)
    try:
        await driver.text("/start")
        await _open_assignment(driver, "Alice Learner")
        await driver.text("Published once")
        await driver.click(t("bot.homework.publish_assignment"))

        lines = driver.session.last_message.text.split("\n")
        assert lines[0] == f"{t('bot.common.role_teacher')}: Homework Teacher"
        assert lines[1] == t("bot.home.timezone_line", timezone="UTC")
        assert lines[2] == t("bot.home.digest_line", digest=t("bot.common.off"))
        assert lines[3] == ""
        assert lines[4] == t("bot.homework.assignment_published")
        assert lines[5] == t("bot.home.teacher_code", code="t_HOMWRK")
        assert (
            driver.session.last_message.text.count(
                t("bot.homework.assignment_published")
            )
            == 1
        )

        await driver.click(t("bot.home.manage_homework_button"))
        await driver.click("Alice Learner")
        await driver.click(
            next(label for label in _labels(driver) if "Published once" in label)
        )
        await driver.click(t("bot.homework.mark_complete_button"))
        await driver.click(t("bot.homework.back_to_homework"))
        await driver.click(t("bot.homework.close_button"))

        text = driver.session.last_message.text
        assert t("bot.homework.assignment_published") not in text
        assert text.startswith(
            f"{t('bot.common.role_teacher')}: Homework Teacher\n"
            f"{t('bot.home.timezone_line', timezone='UTC')}\n"
            f"{t('bot.home.digest_line', digest=t('bot.common.off'))}\n"
            f"{t('bot.home.teacher_code', code='t_HOMWRK')}\n"
        )
    finally:
        await _close_driver(driver, http)
