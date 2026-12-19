import json
from datetime import UTC, date, datetime, time
from itertools import count
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from aiogram.exceptions import TelegramBadRequest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.models import (
    StudentProfile,
    StudentTeacherRelationship,
    TeacherProfile,
    User,
)
from backend.events.models import Event, RecurrentEvent
from backend.main import app
from backend.schedule.router import get_schedule_clock
from i18n import t
from telegram.api import BackendClient, BackendUnavailable
from telegram.dialogs.lessons.creation import submit_lesson
from telegram.runtime import build_dispatcher
from tests.bot_support import BotDriver, pick_weekday_start

_TELEGRAM_IDS = count(5_200_000_000, 2)


def _assert_no_schedule_refresh(driver: BotDriver) -> None:
    markup = driver.session.last_message.reply_markup
    assert markup is not None
    assert all(
        button.text != "Refresh" for row in markup.inline_keyboard for button in row
    )


async def _seed_accounts(
    session: AsyncSession,
) -> tuple[User, User]:
    teacher_telegram_id = next(_TELEGRAM_IDS)
    student_telegram_id = teacher_telegram_id + 1
    teacher = User(
        id=uuid4(),
        full_name="Teacher Owner",
        role="TEACHER",
        timezone="UTC",
        telegram_user_id=teacher_telegram_id,
        telegram_private_chat_id=teacher_telegram_id,
        is_active=True,
    )
    student = User(
        id=uuid4(),
        full_name="Alice Learner",
        role="STUDENT",
        timezone="America/Los_Angeles",
        teacher_id=teacher.id,
        telegram_user_id=student_telegram_id,
        telegram_private_chat_id=student_telegram_id,
        is_active=True,
    )
    session.add_all([teacher, student])
    session.add(
        TeacherProfile(
            teacher_id=teacher.id,
            code="t_LESS06",
            work_start=time(9),
            work_end=time(18),
            working_days=[1, 2, 3, 4, 5],
            lesson_length=60,
            between_lessons_break=5,
            max_consecutive_lessons=4,
            max_lessons_per_day=6,
        )
    )
    session.add(StudentProfile(student_id=student.id))
    session.add(
        StudentTeacherRelationship(
            student_id=student.id,
            teacher_id=teacher.id,
            linked_at=datetime.now(UTC),
        )
    )
    await session.commit()
    return teacher, student


def _telegram_id(user: User) -> int:
    if user.telegram_user_id is None:
        raise AssertionError("Seeded account must have a Telegram user ID")
    return user.telegram_user_id


async def _make_bot(
    client: httpx.AsyncClient,
    bot_service_key: str,
    telegram_id: int,
    *,
    lose_write_response: bool = False,
    schedule_change_conflict: bool = False,
    student_picker_failure: bool = False,
    resolution_failure_status: int | None = None,
) -> tuple[BackendClient, BotDriver, httpx.AsyncClient, list[httpx.Request]]:
    requests: list[httpx.Request] = []
    lost_response = False

    async def forward(request: httpx.Request) -> httpx.Response:
        nonlocal lost_response
        requests.append(request)
        if (
            schedule_change_conflict
            and request.method == "POST"
            and request.url.path
            in {
                "/api/v1/lessons/",
                "/api/v1/recurrent-lessons/",
            }
        ):
            return httpx.Response(
                409,
                json={"detail": "Schedule is being changed; retry this request."},
            )
        if (
            student_picker_failure
            and request.method == "GET"
            and request.url.path == "/api/v1/auth/teacher/students"
        ):
            return httpx.Response(503, json={"detail": "Student picker unavailable."})
        if (
            resolution_failure_status is not None
            and request.method == "POST"
            and request.url.path == "/api/v1/events/resolve-local-time"
        ):
            return httpx.Response(
                resolution_failure_status,
                json={"detail": "Local interval resolution rejected."},
            )
        response = await client.send(request)
        if (
            lose_write_response
            and not lost_response
            and request.method == "POST"
            and request.url.path
            in {
                "/api/v1/lessons/",
                "/api/v1/recurrent-lessons/",
            }
        ):
            lost_response = True
            raise httpx.ReadTimeout("The create response was lost")
        return response

    http = httpx.AsyncClient(
        transport=httpx.MockTransport(forward), base_url="http://test"
    )
    api = BackendClient(http, bot_service_key)
    driver = BotDriver(build_dispatcher(api), user_id=telegram_id)
    return api, driver, http, requests


async def _close_bot(driver: BotDriver, http: httpx.AsyncClient) -> None:
    await driver.close()
    await http.aclose()


async def test_teacher_books_student_and_omits_default_duration(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, student = await _seed_accounts(db_session)
    teacher_profile = await db_session.scalar(
        select(TeacherProfile).where(TeacherProfile.teacher_id == teacher.id)
    )
    assert teacher_profile is not None
    teacher_profile.lesson_length = 45
    await db_session.commit()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    api, driver, http, requests = await _make_bot(
        client, bot_service_key, _telegram_id(teacher)
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        assert t("bot.lessons.assigned_to_you_personal") in (
            driver.session.last_message.text
        )
        assert not any(
            request.url.path == "/api/v1/auth/teacher/students" for request in requests
        )
        await driver.click(t("bot.lessons.change_assignee_button"))
        assert (
            f"Сейчас: {t('bot.lessons.personal_subject')}"
            in driver.session.last_message.text
        )
        assert "Страница " not in driver.session.last_message.text
        await driver.click(t("bot.common.back"))
        assert t("bot.lessons.assigned_to_you_personal") in (
            driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_assignee_button"))
        await driver.click("Alice Learner")
        await driver.click(t("bot.lessons.once_button"))
        assert t("bot.lessons.duration_default", duration="45 минут") in (
            driver.session.last_message.text
        )
        assert "Выберите длительность урока" not in driver.session.last_message.text
        date_message_id = driver.update_id + 1
        screen_message_id = driver.session.last_message.message_id
        await driver.text("20 10 2026")
        assert driver.deleted_message_ids() == [date_message_id]
        assert driver.session.last_message.message_id == screen_message_id
        deleted_count = len(driver.deleted_message_ids())
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("25:00")
        assert len(driver.deleted_message_ids()) == deleted_count
        assert "Часы должны быть от 0 до 23" in driver.session.last_message.text
        await driver.text("10:00")
        assert "Часовой пояс: UTC" in driver.session.last_message.text
        assert "Новый урок: Вт, 20 октября" in driver.session.last_message.text
        assert "10:00 - 10:45" in driver.session.last_message.text
        assert "2026-10-20" not in driver.session.last_message.text
        assert "(UTC" not in driver.session.last_message.text
        assert t("bot.lessons.review_autobreak_new", duration="5 минут") in (
            driver.session.last_message.text
        )
        assert t("bot.lessons.review_autobreak_new", duration="5 минут").strip() in (
            driver.session.last_message.text.splitlines()
        )
        await driver.click(t("bot.lessons.change_assignee_button"))
        assert "Сейчас: Alice Learner" in driver.session.last_message.text
        await driver.click(t("bot.common.back"))
        assert (
            t(
                "bot.lessons.review_window",
                feedback="",
                subject_label="Alice Learner",
                review="",
            )
            in driver.session.last_message.text
        )
        assert t("bot.lessons.review_autobreak_new", duration="5 минут") in (
            driver.session.last_message.text
        )
        submit = driver.callback_data(t("bot.lessons.create_button"))
        await driver.click(data=submit)

        events = list((await db_session.scalars(select(Event))).all())
        assert len(events) == 1
        assert events[0].user_id == student.id
        assert (events[0].end - events[0].start).total_seconds() == 45 * 60
        create_requests = [
            request
            for request in requests
            if request.method == "POST" and request.url.path == "/api/v1/lessons/"
        ]
        assert len(create_requests) == 1
        body = json.loads(create_requests[0].content)
        assert set(body) == {"start", "user_id", "event_type"}
        assert "end" not in body
        assert body["user_id"] == str(student.id)
        assert "Alice Learner" in driver.session.last_message.text
        assert "Вт, 20 окт." in driver.session.last_message.text
        assert t("bot.schedule.automatic_break") in driver.session.last_message.text
        assert "(read-only)" not in driver.session.last_message.text
    finally:
        await _close_bot(driver, http)


async def test_failed_optional_student_picker_does_not_block_personal_booking(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, requests = await _make_bot(
        client,
        bot_service_key,
        _telegram_id(teacher),
        student_picker_failure=True,
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        assert not any(
            request.url.path == "/api/v1/auth/teacher/students" for request in requests
        )
        await driver.click(t("bot.lessons.change_assignee_button"))
        assert "Бэкенд недоступен" in driver.session.last_message.text
        assert t("bot.lessons.assigned_to_you_personal") in (
            driver.session.last_message.text
        )

        await driver.click(t("bot.lessons.once_button"))
        assert t("bot.lessons.duration_default", duration="1 час") in (
            driver.session.last_message.text
        )
        await driver.text("20/10/2026")
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("10:00")
        await driver.click(t("bot.lessons.create_button"))
        created = (
            await db_session.execute(select(Event).where(Event.event_type == "LESSON"))
        ).scalar_one()
        assert created.user_id == teacher.id
        assert (created.end - created.start).total_seconds() == 3600
    finally:
        await _close_bot(driver, http)


async def test_teacher_creates_custom_weekly_personal_lesson(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _ = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, requests = await _make_bot(
        client, bot_service_key, _telegram_id(teacher)
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        assert t("bot.lessons.assigned_to_you_personal") in (
            driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.weekly_button"))
        assert t("bot.lessons.duration_default", duration="1 час") in (
            driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.edit_duration_button"))
        await driver.click(t("bot.lessons.custom_duration_button"))
        await driver.text("45")
        assert (
            t("bot.lessons.duration_selected", duration="45 минут")
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.edit_duration_button"))
        await driver.click(t("bot.common.back"))
        assert (
            t("bot.lessons.duration_selected", duration="45 минут")
            in driver.session.last_message.text
        )
        assert "Часовой пояс:" not in driver.session.last_message.text
        assert "UTC" not in driver.session.last_message.text
        await pick_weekday_start(driver, date(2026, 10, 20))
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("10:00")
        assert (
            t("bot.lessons.review_weekly_no_end", teacher_timezone_note="")
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_series_end_button"))
        await driver.click(t("bot.common.back"))
        assert (
            t("bot.lessons.review_weekly_no_end", teacher_timezone_note="")
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_series_end_button"))
        assert "Часовой пояс:" not in driver.session.last_message.text
        assert "UTC" not in driver.session.last_message.text
        rejected_cutoff_id = driver.update_id + 1
        await driver.text("19/10/2026")
        assert (
            t("bot.lessons.series_end_before_first_lesson")
            in driver.session.last_message.text
        )
        assert rejected_cutoff_id not in driver.deleted_message_ids()
        cutoff_message_id = driver.update_id + 1
        await driver.text("27/10/2026")
        assert driver.deleted_message_ids()[-1] == cutoff_message_id
        assert t(
            "bot.lessons.review_weekly_through",
            date="Вт, 27 октября",
            teacher_timezone_note="",
        ) in (driver.session.last_message.text)
        await driver.click(t("bot.lessons.change_series_end_button"))
        await driver.click(t("bot.common.back"))
        assert (
            t(
                "bot.lessons.review_weekly_through",
                date="Вт, 27 октября",
                teacher_timezone_note="",
            )
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_series_end_button"))
        await driver.click(t("bot.lessons.no_end_button"))
        assert (
            t("bot.lessons.review_weekly_no_end", teacher_timezone_note="")
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_series_end_button"))
        await driver.text("27/10/2026")
        assert (
            t(
                "bot.lessons.review_weekly_through",
                date="Вт, 27 октября",
                teacher_timezone_note="",
            )
            in driver.session.last_message.text
        )
        assert t("bot.lessons.review_custom_duration") in (
            driver.session.last_message.text
        )
        assert t("bot.lessons.review_custom_duration").strip() in (
            driver.session.last_message.text.splitlines()
        )
        assert t("bot.lessons.review_autobreak_each", duration="5 минут") in (
            driver.session.last_message.text
        )
        assert t("bot.lessons.review_autobreak_each", duration="5 минут").strip() in (
            driver.session.last_message.text.splitlines()
        )
        await driver.click(t("bot.lessons.edit_duration_button"))
        await driver.click(
            t("bot.lessons.use_default_button", default_duration="1 час")
        )
        assert t(
            "bot.lessons.review_weekly_through",
            date="Вт, 27 октября",
            teacher_timezone_note="",
        ) in (driver.session.last_message.text)
        await driver.click(t("bot.lessons.edit_duration_button"))
        await driver.click(t("bot.lessons.custom_duration_button"))
        await driver.text("45")
        assert t(
            "bot.lessons.review_weekly_through",
            date="Вт, 27 октября",
            teacher_timezone_note="",
        ) in (driver.session.last_message.text)
        assert "Новый урок: Вт, 20 октября" in driver.session.last_message.text
        assert "10:00 - 10:45" in driver.session.last_message.text

        await driver.click(t("bot.lessons.change_date_button"))
        await pick_weekday_start(driver, date(2026, 10, 29))
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("10:00")
        assert t("bot.lessons.cutoff_excludes_new_first_lesson") in (
            driver.session.last_message.text
        )
        await driver.text("05/11/2026")
        assert (
            t(
                "bot.lessons.review_weekly_through",
                date="Чт, 5 ноября",
                teacher_timezone_note="",
            )
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.create_button"))

        series = list((await db_session.scalars(select(RecurrentEvent))).all())
        assert len(series) == 1
        assert series[0].user_id == teacher.id
        assert series[0].interval == 7
        assert series[0].start == datetime(2026, 10, 29, 10)
        assert (series[0].end - series[0].start).total_seconds() == 45 * 60
        assert series[0].interval_end == datetime(2026, 11, 6)
        assert "Personal lesson" in driver.session.last_message.text
        assert "Чт, 29 окт." in driver.session.last_message.text
        create_request = next(
            request
            for request in requests
            if request.method == "POST"
            and request.url.path == "/api/v1/recurrent-lessons/"
        )
        body = json.loads(create_request.content)
        assert datetime.fromisoformat(body["end"]) == datetime(
            2026, 10, 29, 10, 45, tzinfo=UTC
        )
    finally:
        await _close_bot(driver, http)


async def test_teacher_books_student_weekly_with_no_end_by_default(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, student = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, requests = await _make_bot(
        client, bot_service_key, _telegram_id(teacher)
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.change_assignee_button"))
        await driver.click("Alice Learner")
        await driver.click(t("bot.lessons.weekly_button"))
        await pick_weekday_start(driver, date(2026, 10, 20))
        await driver.click(t("bot.lessons.manual_time_button"))
        time_message_id = driver.update_id + 1
        screen_message_id = driver.session.last_message.message_id
        await driver.text("10:00")
        assert driver.deleted_message_ids()[-1] == time_message_id
        assert driver.session.last_message.message_id == screen_message_id
        assert (
            t("bot.lessons.review_weekly_no_end", teacher_timezone_note="")
            in driver.session.last_message.text
        )
        assert "Часовой пояс: UTC" in driver.session.last_message.text
        await driver.click(t("bot.lessons.create_button"))

        series = (await db_session.scalars(select(RecurrentEvent))).one()
        assert series.user_id == student.id
        assert series.interval_end is None
        create_request = next(
            request
            for request in requests
            if request.method == "POST"
            and request.url.path == "/api/v1/recurrent-lessons/"
        )
        assert json.loads(create_request.content)["interval_end"] is None
    finally:
        await _close_bot(driver, http)


async def test_lesson_time_cleanup_reports_expected_deletion_failure(
    client, db_session, bot_service_key, monkeypatch, caplog
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(teacher))
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("21/10/2026")
        await driver.click(t("bot.lessons.manual_time_button"))
        accepted_message_id = driver.update_id + 1
        screen_message_id = driver.session.last_message.message_id
        driver.session.delete_failure = "Bad Request: message to delete not found"
        await driver.text("10:00")

        assert accepted_message_id in driver.deleted_message_ids()
        assert driver.session.last_message.message_id == screen_message_id
        assert t("shared.input_not_removed") in (driver.session.last_message.text)
        assert "10:00 - 11:00" in driver.session.last_message.text
        assert driver.callback_data(t("bot.lessons.create_button"))
        assert "Could not delete accepted time input" in caplog.text
    finally:
        await _close_bot(driver, http)


@pytest.mark.parametrize("failure_status", [422, 503])
async def test_invalid_or_backend_rejected_lesson_times_are_not_deleted(
    client, db_session, bot_service_key, monkeypatch, failure_status
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    teacher.timezone = "America/New_York"
    await db_session.commit()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, _ = await _make_bot(
        client,
        bot_service_key,
        _telegram_id(teacher),
        resolution_failure_status=failure_status,
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("16/03/2027")
        initial_deletions = driver.deleted_message_ids()

        invalid_message_id = driver.update_id + 1
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("25:61")
        assert driver.deleted_message_ids() == initial_deletions
        assert "часы должны быть от 0 до 23" in driver.session.last_message.text.lower()

        rejected_message_id = driver.update_id + 1
        await driver.text("10:00")
        assert driver.deleted_message_ids() == initial_deletions
        assert invalid_message_id not in driver.deleted_message_ids()
        assert rejected_message_id not in driver.deleted_message_ids()
        expected_error = (
            "Проверьте дату, время и выбранного ученика."
            if failure_status == 422
            else "Бэкенд недоступен."
        )
        assert expected_error in driver.session.last_message.text
    finally:
        await _close_bot(driver, http)


async def test_dst_gap_lesson_time_is_deleted_after_backend_resolution(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    teacher.timezone = "America/New_York"
    teacher.working_days = [1, 2, 3, 4, 5, 6, 7]
    await db_session.commit()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    api, driver, http, _ = await _make_bot(
        client, bot_service_key, _telegram_id(teacher)
    )
    original = api.read_available_start_times

    async def unavailable_once(*_args, **_kwargs):
        monkeypatch.setattr(api, "read_available_start_times", original)
        raise BackendUnavailable()

    monkeypatch.setattr(api, "read_available_start_times", unavailable_once)
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("14/03/2027")
        assert "Бэкенд недоступен." in driver.session.last_message.text
        await driver.click(t("bot.lessons.manual_time_button"))
        time_message_id = driver.update_id + 1
        await driver.text("02:30")

        assert driver.deleted_message_ids()[-1] == time_message_id
        assert "3:30 - 4:30" in driver.session.last_message.text
    finally:
        await _close_bot(driver, http)


async def test_lesson_date_cleanup_preserves_invalid_input_and_reports_failures(
    client, db_session, bot_service_key, monkeypatch, caplog
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(teacher))
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        assert t("bot.lessons.assigned_to_you_personal") in (
            driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.once_button"))

        screen_message_id = driver.session.last_message.message_id
        await driver.text("31/02/2026")
        assert "Введите корректную календарную дату" in driver.session.last_message.text
        assert driver.deleted_message_ids() == []
        assert driver.session.last_message.message_id == screen_message_id

        expected_message_id = driver.update_id + 1
        driver.session.delete_failure = "Bad Request: message to delete not found"
        await driver.text("19/10")
        assert driver.deleted_message_ids() == [expected_message_id]
        cleanup_warning = (
            "Ввод принят, но Telegram не смог удалить ваше сообщение. "
            "Удалите его вручную, если нужно."
        )
        assert driver.session.last_message.text.startswith(
            f"<b>⚠️ Внимание</b>\n{cleanup_warning}\n\n"
        )
        assert driver.session.last_message.text.count(cleanup_warning) == 1
        assert "в следующем году" in driver.session.last_message.text
        assert "Could not delete accepted date input" in caplog.text

        await driver.click(t("bot.lessons.confirm_date_button"))
        await driver.click(t("bot.lessons.change_date_button"))
        unexpected_message_id = driver.update_id + 1
        driver.session.delete_failure = "Bad Request: can't parse entities"
        with pytest.raises(TelegramBadRequest):
            await driver.text("20/10/2026")
        assert driver.deleted_message_ids() == [
            expected_message_id,
            unexpected_message_id,
        ]
    finally:
        await _close_bot(driver, http)


async def test_student_books_self_weekly_without_duration_or_subject_forgery(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, student = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    api, driver, http, requests = await _make_bot(
        client, bot_service_key, _telegram_id(student)
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        assert t("bot.lessons.change_assignee_button") not in [
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
        ]
        await driver.click(t("bot.lessons.weekly_button"))
        assert t("bot.lessons.duration_default", duration="1 час") in (
            driver.session.last_message.text
        )
        assert t("bot.lessons.edit_duration_button") not in [
            button.text
            for row in driver.session.last_message.reply_markup.inline_keyboard
            for button in row
        ]
        await pick_weekday_start(driver, date(2026, 10, 20))
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("10:00")
        assert (
            t("bot.lessons.review_weekly_no_end", teacher_timezone_note="")
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_series_end_button"))
        await driver.text("25/10/2026")
        assert (
            t(
                "bot.lessons.review_weekly_through",
                date="Вс, 25 октября",
                teacher_timezone_note="",
            )
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_series_end_button"))
        await driver.click(t("bot.lessons.no_end_button"))
        assert (
            t("bot.lessons.review_weekly_no_end", teacher_timezone_note="")
            in driver.session.last_message.text
        )
        assert "перерыв" not in driver.session.last_message.text.lower()
        assert "Новый урок: Вт, 20 октября" in driver.session.last_message.text
        assert "10:00 - 11:00" in driver.session.last_message.text
        await driver.click(t("bot.lessons.create_button"))

        series = list((await db_session.scalars(select(RecurrentEvent))).all())
        assert len(series) == 1
        assert series[0].teacher_id == teacher.id
        assert series[0].user_id == student.id
        assert (series[0].end - series[0].start).total_seconds() == 3600
        assert series[0].interval_end is None
        create_requests = [
            request
            for request in requests
            if request.method == "POST"
            and request.url.path == "/api/v1/recurrent-lessons/"
        ]
        assert len(create_requests) == 1
        body = json.loads(create_requests[0].content)
        assert "end" not in body
        assert body["user_id"] == str(student.id)
        assert body["interval"] == 7
        assert body["interval_end"] is None
        assert "duration" not in body
        assert "10:00" in driver.session.last_message.text

        headers = {"Authorization": f"Bearer {api.tokens[_telegram_id(student)]}"}
        duration_forgery = await client.post(
            "/api/v1/lessons/",
            headers=headers,
            json={
                "start": "2026-10-22T10:00:00+00:00",
                "end": "2026-10-22T11:30:00+00:00",
                "user_id": str(student.id),
                "event_type": "LESSON",
            },
        )
        assert duration_forgery.status_code == 422
        subject_forgery = await client.post(
            "/api/v1/lessons/",
            headers=headers,
            json={
                "start": "2026-10-22T10:00:00+00:00",
                "end": "2026-10-22T11:00:00+00:00",
                "user_id": str(teacher.id),
                "event_type": "LESSON",
            },
        )
        assert subject_forgery.status_code == 403
    finally:
        await _close_bot(driver, http)


async def test_policy_rejection_keeps_review_editable(
    client, db_session, bot_service_key
) -> None:
    teacher, _ = await _seed_accounts(db_session)
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(teacher))
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.change_assignee_button"))
        await driver.click("Alice Learner")
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("25/01/2027")
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("06:00")
        await driver.click(t("bot.lessons.create_button"))

        assert "раньше рабочих часов преподавателя" in (
            driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_date_button"))
        assert "Введите дату начала." in driver.session.last_message.text
        assert not list((await db_session.scalars(select(Event))).all())
    finally:
        await _close_bot(driver, http)


async def test_weekly_work_hours_rejections_are_prominent_and_correctable(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _ = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, requests = await _make_bot(
        client, bot_service_key, _telegram_id(teacher)
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.weekly_button"))
        await pick_weekday_start(driver, date(2026, 10, 20))
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("17:30")
        review_message_id = driver.session.last_message.message_id
        send_count = sum(
            call.__api_method__ == "sendMessage" for call in driver.session.calls
        )
        calls_before_rejection = len(driver.session.calls)
        await driver.click(t("bot.lessons.create_button"))

        rejected = driver.session.last_message.text
        reason = "Это время позже рабочих часов преподавателя."
        assert driver.session.last_message.message_id == review_message_id
        rejection_calls = driver.session.calls[calls_before_rejection:]
        assert not any(call.__api_method__ == "sendMessage" for call in rejection_calls)
        assert any(
            call.__api_method__ == "editMessageText"
            and call.message_id == review_message_id
            for call in rejection_calls
        )
        assert not any(
            call.__api_method__ == "answerCallbackQuery"
            and getattr(call, "show_alert", False)
            for call in rejection_calls
        )
        assert (
            sum(call.__api_method__ == "sendMessage" for call in driver.session.calls)
            == send_count
        )
        assert rejected.startswith(f"<b>❌ Ошибка</b>\n{reason}\n\n")
        assert rejected.count(reason) == 1
        assert rejected.index("❌ Ошибка") < rejected.index("Проверьте урок")
        assert driver.callback_data(t("bot.lessons.change_time_button"))
        assert not list((await db_session.scalars(select(RecurrentEvent))).all())
        assert (
            sum(
                request.method == "POST"
                and request.url.path == "/api/v1/recurrent-lessons/"
                for request in requests
            )
            == 1
        )

        await driver.click(t("bot.lessons.change_time_button"))
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("17:15")
        calls_before_repeated_rejection = len(driver.session.calls)
        await driver.click(t("bot.lessons.create_button"))
        repeated_rejection = driver.session.last_message.text
        assert driver.session.last_message.message_id == review_message_id
        repeated_rejection_calls = driver.session.calls[
            calls_before_repeated_rejection:
        ]
        assert not any(
            call.__api_method__ == "sendMessage" for call in repeated_rejection_calls
        )
        assert any(
            call.__api_method__ == "editMessageText"
            and call.message_id == review_message_id
            for call in repeated_rejection_calls
        )
        assert not any(
            call.__api_method__ == "answerCallbackQuery"
            and getattr(call, "show_alert", False)
            for call in repeated_rejection_calls
        )
        assert (
            sum(call.__api_method__ == "sendMessage" for call in driver.session.calls)
            == send_count
        )
        assert repeated_rejection.startswith(f"<b>❌ Ошибка</b>\n{reason}\n\n")
        assert repeated_rejection.count(reason) == 1
        assert driver.callback_data(t("bot.lessons.change_time_button"))
        assert not list((await db_session.scalars(select(RecurrentEvent))).all())

        await driver.click(t("bot.lessons.change_time_button"))
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("16:00")
        await driver.click(t("bot.lessons.create_button"))

        series = list((await db_session.scalars(select(RecurrentEvent))).all())
        assert len(series) == 1
        assert driver.session.last_message.message_id == review_message_id
        assert "❌ Ошибка" not in driver.session.last_message.text
        assert "Это время позже рабочих часов преподавателя." not in (
            driver.session.last_message.text
        )
        assert (
            sum(
                request.method == "POST"
                and request.url.path == "/api/v1/recurrent-lessons/"
                for request in requests
            )
            == 3
        )
    finally:
        await _close_bot(driver, http)


async def test_lost_create_response_requires_schedule_reload_without_retry(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _ = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, requests = await _make_bot(
        client,
        bot_service_key,
        _telegram_id(teacher),
        lose_write_response=True,
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.change_assignee_button"))
        await driver.click("Alice Learner")
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("20/10/2026")
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("12:00")
        await driver.click(t("bot.lessons.create_button"))

        unknown = (
            "Результат сохранения неизвестен. Перезагрузите последние данные перед новой "
            "попыткой; не повторяйте действие."
        )
        assert driver.session.last_message.text.startswith(
            f"<b>⚠️ Внимание</b>\n{unknown}\n\n"
        )
        assert driver.session.last_message.text.count(unknown) == 1
        assert driver.callback_data(t("bot.lessons.reload_schedule_button"))
        assert len(list((await db_session.scalars(select(Event))).all())) == 1
        await driver.click(t("bot.lessons.reload_schedule_button"))

        create_requests = [
            request
            for request in requests
            if request.method == "POST" and request.url.path == "/api/v1/lessons/"
        ]
        assert len(create_requests) == 1
        assert "Alice Learner" in driver.session.last_message.text
        assert "Вт, 20 окт." in driver.session.last_message.text
        _assert_no_schedule_refresh(driver)
    finally:
        await _close_bot(driver, http)


async def test_concurrent_schedule_change_shows_error_and_requires_reload(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _ = await _seed_accounts(db_session)
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, requests = await _make_bot(
        client,
        bot_service_key,
        _telegram_id(teacher),
        schedule_change_conflict=True,
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.change_assignee_button"))
        await driver.click("Alice Learner")
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("20/10/2026")
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("12:00")
        await driver.click(t("bot.lessons.create_button"))

        assert "Расписание меняется" in driver.session.last_message.text
        assert driver.callback_data(t("bot.lessons.reload_schedule_button"))
        assert not list((await db_session.scalars(select(Event))).all())
        assert (
            sum(
                request.method == "POST" and request.url.path == "/api/v1/lessons/"
                for request in requests
            )
            == 1
        )
        await driver.click(t("bot.lessons.reload_schedule_button"))
        assert (
            t("bot.schedule.day_title", date="") not in driver.session.last_message.text
        )
        _assert_no_schedule_refresh(driver)
    finally:
        await _close_bot(driver, http)


async def test_automatic_break_conflict_is_actionable_in_booking_review(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, student = await _seed_accounts(db_session)
    db_session.add(
        Event(
            teacher_id=teacher.id,
            user_id=student.id,
            event_type="LESSON",
            start=datetime(2026, 10, 20, 10),
            end=datetime(2026, 10, 20, 11),
            post_break_minutes=5,
        )
    )
    await db_session.commit()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(teacher))
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.change_assignee_button"))
        await driver.click("Alice Learner")
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("20/10/2026")
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("11:02")
        await driver.click(t("bot.lessons.create_button"))

        assert (
            "пересекается с автоматическим перерывом после урока"
            in driver.session.last_message.text
        )
        assert "Выберите другое время." in driver.session.last_message.text
        assert len(list((await db_session.scalars(select(Event))).all())) == 1
    finally:
        await _close_bot(driver, http)


async def test_student_automatic_break_conflict_does_not_reveal_break(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, student = await _seed_accounts(db_session)
    db_session.add(
        Event(
            teacher_id=teacher.id,
            user_id=teacher.id,
            event_type="LESSON",
            start=datetime(2026, 10, 20, 10),
            end=datetime(2026, 10, 20, 11),
            post_break_minutes=5,
        )
    )
    await db_session.commit()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(student))
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("20/10/2026")
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("04:02")
        assert "перерыв" not in driver.session.last_message.text.lower()
        await driver.click(t("bot.lessons.create_button"))

        assert "Это время недоступно." in driver.session.last_message.text
        assert "перерыв" not in driver.session.last_message.text.lower()
        assert len(list((await db_session.scalars(select(Event))).all())) == 1
    finally:
        await _close_bot(driver, http)


async def test_new_automatic_break_conflict_is_not_misreported_as_existing_break(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _ = await _seed_accounts(db_session)
    db_session.add(
        Event(
            teacher_id=teacher.id,
            user_id=teacher.id,
            event_type="BREAK",
            start=datetime(2026, 10, 20, 11, 2),
            end=datetime(2026, 10, 20, 11, 4),
        )
    )
    await db_session.commit()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_schedule_clock,
        lambda: datetime(2026, 10, 20, 8, tzinfo=UTC),
    )
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(teacher))
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.change_assignee_button"))
        await driver.click("Alice Learner")
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("20/10/2026")
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("10:00")
        await driver.click(t("bot.lessons.create_button"))

        assert (
            "Автоматический перерыв после этого урока будет конфликтовать с другим "
            "событием."
        ) in driver.session.last_message.text
        assert "Выберите другое время или продолжительность." in (
            driver.session.last_message.text
        )
        assert len(list((await db_session.scalars(select(Event))).all())) == 1
    finally:
        await _close_bot(driver, http)


@pytest.mark.parametrize("state", [{"submitted": True}, {"submitting": True}])
async def test_duplicate_submit_callback_is_ignored(state: dict[str, bool]) -> None:
    manager = SimpleNamespace(dialog_data=state)

    await submit_lesson(None, None, manager)

    assert manager.dialog_data == state


_CLOCK = datetime(2026, 10, 20, 8, tzinfo=UTC)


def _labels(driver: BotDriver) -> list[str]:
    markup = driver.session.last_message.reply_markup
    assert markup is not None
    return [button.text for row in markup.inline_keyboard for button in row]


def _clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(app.dependency_overrides, get_schedule_clock, lambda: _CLOCK)


async def _to_time_picker(driver: BotDriver, date_text: str = "20/10/2026") -> None:
    await driver.text("/start")
    await driver.click(t("bot.home.add_lesson_button"))
    await driver.click(t("bot.lessons.once_button"))
    await driver.text(date_text)


async def test_time_picker_offers_only_free_times_and_reaches_review(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, student = await _seed_accounts(db_session)
    db_session.add(
        Event(
            teacher_id=teacher.id,
            user_id=student.id,
            event_type="LESSON",
            start=datetime(2026, 10, 20, 11),
            end=datetime(2026, 10, 20, 12),
            post_break_minutes=5,
        )
    )
    await db_session.commit()
    _clock(monkeypatch)
    _, driver, http, requests = await _make_bot(
        client, bot_service_key, _telegram_id(teacher)
    )
    try:
        await _to_time_picker(driver)
        text = driver.session.last_message.text
        assert t("bot.lessons.slot_choose_prompt", date="Вт, 20 октября") in text
        assert t("bot.lessons.slot_choose_prompt", date="Вт, 20 октября") in text
        labels = _labels(driver)
        assert labels[:4] == ["09:00", "09:15", "09:30", "09:45"]
        assert "10:00" not in labels and "11:00" not in labels
        assert "12:00" not in labels and "12:15" in labels
        assert {
            t("shared.slot_toggle_5"),
            t("bot.lessons.manual_time_button"),
            t("bot.lessons.change_date_button"),
        } <= set(labels)
        grid_rows = [
            row
            for row in driver.session.last_message.reply_markup.inline_keyboard
            if row[0].text[:1].isdigit()
        ]
        assert all(len(row) <= 4 for row in grid_rows)
        assert len(grid_rows[0]) == 4
        query = next(
            request.url.params
            for request in requests
            if request.url.path == "/api/v1/events/available-start-times"
        )
        assert query["date"] == "2026-10-20"
        assert query["step_minutes"] == "15"
        assert query["duration_minutes"] == "60"
        assert query["subject_id"] == str(teacher.id)

        await driver.click("09:45")
        review = driver.session.last_message.text
        assert "Новый урок: Вт, 20 октября" in review
        assert "9:45 - 10:45" in review
        assert "Часовой пояс: UTC" in review
        await driver.click(t("bot.lessons.create_button"))
        created = (
            await db_session.scalars(select(Event).where(Event.user_id == teacher.id))
        ).one()
        assert created.start == datetime(2026, 10, 20, 9, 45)
    finally:
        await _close_bot(driver, http)


async def test_time_picker_paginates_and_toggles_five_minute_grid(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    _clock(monkeypatch)
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(teacher))
    try:
        await _to_time_picker(driver)
        labels = _labels(driver)
        assert "09:00" in labels and "14:45" in labels and "15:00" not in labels
        assert "Далее ▶" in labels and "◀ Назад" not in labels
        await driver.click("Далее ▶")
        labels = _labels(driver)
        assert "15:00" in labels and "17:00" in labels and "17:15" not in labels
        assert "◀ Назад" in labels and "Далее ▶" not in labels
        await driver.click("◀ Назад")
        assert "09:00" in _labels(driver)

        await driver.click(t("shared.slot_toggle_5"))
        labels = _labels(driver)
        assert labels[:3] == ["09:00", "09:05", "09:10"]
        assert "Показать времена с шагом 15 мин" in labels
        await driver.click(t("bot.lessons.change_date_button"))
        await driver.text("21/10/2026")
        labels = _labels(driver)
        assert "09:05" in labels and "Показать времена с шагом 15 мин" in labels
        await driver.click(t("shared.slot_toggle_15"))
        assert "09:05" not in _labels(driver)
        assert "Показать времена с шагом 5 мин" in _labels(driver)

        await driver.click(t("shared.slot_toggle_5"))
        await driver.click(t("bot.common.cancel"))
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("21/10/2026")
        assert "09:05" not in _labels(driver)
    finally:
        await _close_bot(driver, http)


async def test_time_picker_empty_day_and_manual_fallback(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    _clock(monkeypatch)
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(teacher))
    try:
        await _to_time_picker(driver, "25/10/2026")
        assert t("bot.lessons.slot_no_free", date="Вс, 25 октября") in (
            driver.session.last_message.text
        )
        labels = _labels(driver)
        assert not any(label[:1].isdigit() for label in labels)
        assert {t("bot.lessons.change_date_button"), t("bot.common.cancel")} <= set(
            labels
        )
        assert t("bot.lessons.manual_time_button") not in labels

        await driver.click(t("bot.lessons.change_date_button"))
        await driver.text("20/10/2026")
        assert "09:00" in _labels(driver)
        await driver.click(t("bot.lessons.manual_time_button"))
        assert (
            t("bot.lessons.manual_start_window", feedback="")
            in driver.session.last_message.text
        )
        assert t("bot.lessons.back_to_times_button") in _labels(driver)
        await driver.click(t("bot.lessons.back_to_times_button"))
        assert "09:00" in _labels(driver)
        await driver.click(t("bot.lessons.manual_time_button"))
        await driver.text("17:45")
        assert "17:45 - 18:45" in driver.session.last_message.text
        await driver.click(t("bot.lessons.change_time_button"))
        assert "09:00" in _labels(driver)
    finally:
        await _close_bot(driver, http)


async def test_duration_change_reloads_time_picker(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    _clock(monkeypatch)
    _, driver, http, requests = await _make_bot(
        client, bot_service_key, _telegram_id(teacher)
    )
    try:
        await _to_time_picker(driver)
        await driver.click("Далее ▶")
        assert "17:00" in _labels(driver)
        await driver.click("◀ Назад")
        await driver.click("09:00")
        await driver.click(t("bot.lessons.edit_duration_button"))
        await driver.click(t("bot.lessons.custom_duration_button"))
        await driver.text("90")
        assert (
            t(
                "bot.lessons.review_window",
                feedback="",
                subject_label=t("bot.lessons.personal_subject"),
                review="",
            )
            in driver.session.last_message.text
        )
        await driver.click(t("bot.lessons.change_time_button"))
        await driver.click("Далее ▶")
        labels = _labels(driver)
        assert "16:30" in labels and "16:45" not in labels and "17:00" not in labels
        durations = [
            request.url.params["duration_minutes"]
            for request in requests
            if request.url.path == "/api/v1/events/available-start-times"
        ]
        assert durations == ["60", "90"]
    finally:
        await _close_bot(driver, http)


async def test_time_picker_outage_offers_retry_and_manual_entry(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    _clock(monkeypatch)
    api, driver, http, _ = await _make_bot(
        client, bot_service_key, _telegram_id(teacher)
    )
    original = api.read_available_start_times
    failures = {"remaining": 1}

    async def flaky(*args, **kwargs):
        if failures["remaining"]:
            failures["remaining"] -= 1
            raise BackendUnavailable()
        return await original(*args, **kwargs)

    monkeypatch.setattr(api, "read_available_start_times", flaky)
    try:
        await _to_time_picker(driver)
        assert "Бэкенд недоступен." in driver.session.last_message.text
        labels = _labels(driver)
        assert {
            t("bot.lessons.retry_button"),
            t("bot.lessons.manual_time_button"),
            t("bot.lessons.change_date_button"),
        } <= set(labels)
        assert not any(label[:1].isdigit() for label in labels)
        await driver.click(t("bot.lessons.retry_button"))
        assert "Бэкенд недоступен." not in driver.session.last_message.text
        assert "09:00" in _labels(driver)
        assert "Retry" not in _labels(driver)
    finally:
        await _close_bot(driver, http)


async def test_time_picker_labels_dst_fold_once(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, _student = await _seed_accounts(db_session)
    teacher.timezone = "America/New_York"
    profile = await db_session.scalar(
        select(TeacherProfile).where(TeacherProfile.teacher_id == teacher.id)
    )
    assert profile is not None
    profile.working_days = [1, 2, 3, 4, 5, 6, 7]
    profile.work_start = time(0)
    profile.work_end = time(23, 59)
    await db_session.commit()
    _clock(monkeypatch)
    _, driver, http, _ = await _make_bot(client, bot_service_key, _telegram_id(teacher))
    try:
        await _to_time_picker(driver, "01/11/2026")
        labels = _labels(driver)
        assert "01:00 (1st)" in labels
        assert not any("(2nd)" in label for label in labels)
        assert labels.count("01:45 (1st)") == 1
        await driver.click("01:30 (1st)")
        assert "первое вхождение" in driver.session.last_message.text
        await driver.click(t("bot.lessons.create_button"))
        created = (await db_session.scalars(select(Event))).one()
        assert created.start == datetime(2026, 11, 1, 5, 30)
    finally:
        await _close_bot(driver, http)


async def test_student_time_picker_uses_teacher_duration_and_own_context(
    client, db_session, bot_service_key, monkeypatch
) -> None:
    teacher, student = await _seed_accounts(db_session)
    _clock(monkeypatch)
    _, driver, http, requests = await _make_bot(
        client, bot_service_key, _telegram_id(student)
    )
    try:
        await driver.text("/start")
        await driver.click(t("bot.home.add_lesson_button"))
        await driver.click(t("bot.lessons.once_button"))
        await driver.text("20/10/2026")
        query = next(
            request.url.params
            for request in requests
            if request.url.path == "/api/v1/events/available-start-times"
        )
        assert "subject_id" not in query and "duration_minutes" not in query
        labels = _labels(driver)
        assert labels[0] == "02:00" and "01:45" not in labels
        await driver.click("02:00")
        await driver.click(t("bot.lessons.create_button"))
        created = (await db_session.scalars(select(Event))).one()
        assert created.user_id == student.id
        assert created.start == datetime(2026, 10, 20, 9)
    finally:
        await _close_bot(driver, http)
