import json
import uuid
from datetime import UTC, datetime, timedelta
from itertools import count
from urllib.parse import parse_qs, urlsplit

import httpx

from telegram.api import BackendClient, Registration, SessionView
from telegram.api.models.notifications import (
    AcknowledgeRequest,
    AcknowledgeResponse,
    ClaimedNotification,
)
from telegram.notifications.worker import NotificationWorker
from telegram.runtime import build_dispatcher
from tests.bot_support import BotDriver

_TELEGRAM_IDS = count(5_800_000_000, 2)


async def _register_teacher(
    client: httpx.AsyncClient, bot_service_key: str
) -> tuple[BackendClient, SessionView, int]:
    api = BackendClient(client, bot_service_key)
    telegram_id = next(_TELEGRAM_IDS)
    view = await api.register(
        Registration(
            telegram_user_id=telegram_id,
            telegram_private_chat_id=telegram_id,
            full_name="Settings Teacher",
            role="TEACHER",
            timezone="UTC",
        )
    )
    return api, view, telegram_id


async def _register_student(
    api: BackendClient, teacher_code: str
) -> tuple[int, SessionView]:
    telegram_id = next(_TELEGRAM_IDS)
    view = await api.register(
        Registration(
            telegram_user_id=telegram_id,
            telegram_private_chat_id=telegram_id,
            full_name="Settings Student",
            role="STUDENT",
            timezone="UTC",
            teacher_code=teacher_code,
        )
    )
    return telegram_id, view


async def _make_bot(
    client: httpx.AsyncClient,
    bot_service_key: str,
    telegram_id: int,
    *,
    behavior: str | None = None,
) -> tuple[BotDriver, BackendClient, httpx.AsyncClient, list[httpx.Request]]:
    requests: list[httpx.Request] = []
    fail_profile_refresh = False
    lost_write_response = False

    async def forward(request: httpx.Request) -> httpx.Response:
        nonlocal fail_profile_refresh, lost_write_response
        requests.append(request)
        if (
            behavior == "fail-profile-refresh"
            and fail_profile_refresh
            and request.method == "GET"
            and request.url.path.endswith("/teacher-profile")
        ):
            fail_profile_refresh = False
            raise httpx.ConnectError("profile refresh unavailable", request=request)
        response = await client.send(request)
        if (
            behavior == "fail-profile-refresh"
            and request.method == "PUT"
            and request.url.path.endswith("/teacher-profile")
        ):
            fail_profile_refresh = True
        if (
            behavior == "lose-profile-write"
            and not lost_write_response
            and request.method == "PUT"
            and request.url.path.endswith("/teacher-profile")
        ):
            lost_write_response = True
            raise httpx.ReadTimeout("The profile update response was lost")
        return response

    http = httpx.AsyncClient(
        transport=httpx.MockTransport(forward), base_url="http://test"
    )
    api = BackendClient(http, bot_service_key)
    driver = BotDriver(build_dispatcher(api), user_id=telegram_id)
    return driver, api, http, requests


async def _close_bot(driver: BotDriver, http: httpx.AsyncClient) -> None:
    await driver.close()
    await http.aclose()


async def _open_settings(driver: BotDriver) -> None:
    await driver.text("/settings")


def _request_body(request: httpx.Request) -> dict:
    return json.loads(request.content)


async def test_teacher_edits_account_and_merged_profile_fields_without_touching_code(
    client, bot_service_key
) -> None:
    _registration_api, registered, telegram_user_id = await _register_teacher(
        client, bot_service_key
    )
    driver, api, http, requests = await _make_bot(
        client, bot_service_key, telegram_user_id
    )
    try:
        await _open_settings(driver)
        assert "настройки" in driver.session.last_message.text.lower()
        assert "Automatic breaks are pending" not in driver.session.last_message.text
        assert driver.session.last_message.text == "Настройки преподавателя\n"
        await driver.click("Настройки аккаунта")
        await driver.click("Сменить часовой пояс")
        await driver.text("Asia/Bangkok")
        await driver.click("Изменить время сводки")
        await driver.text("07:15")
        await driver.click("Сохранить настройки аккаунта")
        assert "Настройки аккаунта сохранены." in driver.session.last_message.text
        updated = await api.view(telegram_user_id, telegram_user_id)
        assert updated.account.timezone == "Asia/Bangkok"
        assert updated.account.notification_lessons_today == 435
        patch = next(
            request
            for request in requests
            if request.method == "PATCH" and request.url.path == "/api/v1/auth/me"
        )
        assert _request_body(patch) == {
            "timezone": "Asia/Bangkok",
            "notification_lessons_today": 435,
        }
        invitation_before = updated.teacher.code

        await driver.click("Настройки преподавателя")
        teacher_text = driver.session.last_message.text
        assert teacher_text.startswith("Настройки преподавателя\n")
        assert (
            "Это изменение применяется только к новым урокам; существующие уроки и серии "
            "не меняются." not in teacher_text
        )
        assert "Student solution alerts apply" not in teacher_text
        assert "\n\n\n" not in teacher_text
        assert "Automatic breaks are pending" not in driver.session.last_message.text
        await driver.click("Начало работы")
        await driver.text("09:30")
        await driver.click("Конец работы")
        await driver.text("18:30")
        await driver.click("Рабочие дни")
        await driver.click("Сб")
        await driver.click("Применить рабочие дни")
        await driver.click("Длительность урока")
        await driver.text("45")
        await driver.click("Перерыв между уроками")
        assert "сохраняют свою длительность перерыва" in (
            driver.session.last_message.text
        )
        await driver.text("0")
        await driver.click("Лимит уроков подряд")
        await driver.text("7")
        await driver.click("Сохранить настройки преподавателя")
        assert "не может быть больше дневного лимита" in (
            driver.session.last_message.text
        )
        assert not any(
            request.method == "PUT" and request.url.path.endswith("/teacher-profile")
            for request in requests
        )

        await driver.click("Уроков в день")
        await driver.text("8")
        await driver.click("Сохранить настройки преподавателя")
        assert "Настройки преподавателя сохранены." in driver.session.last_message.text
        assert (
            "Это изменение применяется только к новым урокам; существующие уроки и серии "
            "не меняются."
        ) in driver.session.last_message.text
        updated = await api.view(telegram_user_id, telegram_user_id)
        assert updated.teacher.code == invitation_before
        assert updated.account.timezone == "Asia/Bangkok"
        assert (
            updated.teacher.work_start,
            updated.teacher.work_end,
            updated.teacher.working_days,
            updated.teacher.lesson_length,
            updated.teacher.between_lessons_break,
            updated.teacher.max_consecutive_lessons,
            updated.teacher.max_lessons_per_day,
        ) == ("09:30", "18:30", [1, 2, 3, 4, 5, 6], 45, 0, 7, 8)
        teacher_update = next(
            request
            for request in requests
            if request.method == "PUT" and request.url.path.endswith("/teacher-profile")
        )
        assert _request_body(teacher_update) == {
            "work_start": "09:30",
            "work_end": "18:30",
            "working_days": [1, 2, 3, 4, 5, 6],
            "lesson_length": 45,
            "between_lessons_break": 0,
            "max_consecutive_lessons": 7,
            "max_lessons_per_day": 8,
        }
        assert "Automatic breaks are pending" not in driver.session.last_message.text

        await driver.click("На главную")
        assert "Приглашение для ученика:" in driver.session.last_message.text
        assert parse_qs(
            urlsplit(
                driver.session.last_message.text.split("Приглашение для ученика: ")[1]
            ).query
        )["start"] == [invitation_before]
    finally:
        await _close_bot(driver, http)


async def test_student_reminder_units_and_null_disable_are_saved_as_profile_only(
    client, bot_service_key
) -> None:
    (
        registration_api,
        registered_teacher,
        _teacher_telegram_id,
    ) = await _register_teacher(client, bot_service_key)
    teacher_code = registered_teacher.teacher.code
    telegram_id, registered_student = await _register_student(
        registration_api, teacher_code
    )
    driver, api, http, requests = await _make_bot(client, bot_service_key, telegram_id)
    try:
        await _open_settings(driver)
        await driver.click("Уведомления ученика")
        await driver.click("Изменить напоминание об уроке")
        await driver.click("Часы")
        await driver.text("11")
        assert "от 1 до 10" in driver.session.last_message.text
        await driver.text("2")
        await driver.click("Изменить напоминание о домашнем задании")
        await driver.text("5")
        await driver.click("Сохранить уведомления ученика")
        assert "Настройки уведомлений ученика сохранены." in (
            driver.session.last_message.text
        )
        updated = await api.view(telegram_id, telegram_id)
        assert updated.student.notification_lesson == 120
        assert updated.student.notification_homework == 5
        assert updated.account.notification_lessons_today == 540
        student_update = next(
            request
            for request in requests
            if request.method == "PUT" and request.url.path.endswith("/student-profile")
        )
        assert _request_body(student_update) == {
            "notification_lesson": 120,
            "notification_homework": 5,
        }

        await driver.click("Уведомления ученика")
        await driver.click("Отключить напоминание об уроке")
        await driver.click("Отключить напоминание о домашнем задании")
        await driver.click("Сохранить уведомления ученика")
        updated = await api.view(telegram_id, telegram_id)
        assert updated.student.notification_lesson is None
        assert updated.student.notification_homework is None
        assert updated.account.notification_lessons_today == 540
        disabled_update = [
            request
            for request in requests
            if request.method == "PUT" and request.url.path.endswith("/student-profile")
        ][1]
        assert _request_body(disabled_update) == {
            "notification_lesson": None,
            "notification_homework": None,
        }
        assert registered_student.account.teacher_id == registered_teacher.account.id
    finally:
        await _close_bot(driver, http)


async def test_homework_push_toggles_save_only_their_own_profile_field(
    client, bot_service_key
) -> None:
    registration_api, registered_teacher, teacher_telegram_id = await _register_teacher(
        client, bot_service_key
    )
    student_telegram_id, _registered_student = await _register_student(
        registration_api, registered_teacher.teacher.code
    )
    teacher_driver, teacher_api, teacher_http, teacher_requests = await _make_bot(
        client, bot_service_key, teacher_telegram_id
    )
    student_driver, student_api, student_http, student_requests = await _make_bot(
        client, bot_service_key, student_telegram_id
    )
    try:
        await _open_settings(teacher_driver)
        await teacher_driver.click("Настройки преподавателя")
        assert (
            "Уведомления о решениях учеников: включено"
            in teacher_driver.session.last_message.text
        )
        await teacher_driver.click("Выключить уведомления о решениях учеников")
        assert (
            "Уведомления о решениях учеников: выключено"
            in teacher_driver.session.last_message.text
        )
        await teacher_driver.click("Сохранить настройки преподавателя")
        teacher_view = await teacher_api.view(teacher_telegram_id, teacher_telegram_id)
        assert teacher_view.teacher.notification_homework_submission is False
        teacher_update = next(
            request
            for request in teacher_requests
            if request.method == "PUT" and request.url.path.endswith("/teacher-profile")
        )
        assert _request_body(teacher_update) == {
            "notification_homework_submission": False
        }
        assert teacher_view.teacher.work_start == registered_teacher.teacher.work_start

        await _open_settings(student_driver)
        await student_driver.click("Уведомления ученика")
        assert (
            "Уведомления о новых заданиях: включено"
            in student_driver.session.last_message.text
        )
        await student_driver.click("Выключить уведомления о новых заданиях")
        assert (
            "Уведомления о новых заданиях: выключено"
            in student_driver.session.last_message.text
        )
        await student_driver.click("Сохранить уведомления ученика")
        student_view = await student_api.view(student_telegram_id, student_telegram_id)
        assert student_view.student.notification_homework_assignment is False
        student_update = next(
            request
            for request in student_requests
            if request.method == "PUT" and request.url.path.endswith("/student-profile")
        )
        assert _request_body(student_update) == {
            "notification_homework_assignment": False
        }
        assert student_view.student.notification_lesson == (
            _registered_student.student.notification_lesson
        )
        assert student_view.student.notification_homework == (
            _registered_student.student.notification_homework
        )
    finally:
        await _close_bot(teacher_driver, teacher_http)
        await _close_bot(student_driver, student_http)


async def test_notification_send_preserves_an_active_settings_draft(
    client, bot_service_key
) -> None:
    _registration_api, _registered, telegram_id = await _register_teacher(
        client, bot_service_key
    )
    driver, api, http, _requests = await _make_bot(client, bot_service_key, telegram_id)

    class AcknowledgingClient:
        async def acknowledge(
            self, intent_id: uuid.UUID, request: AcknowledgeRequest
        ) -> AcknowledgeResponse:
            assert request.outcome == "sent"
            return AcknowledgeResponse(
                id=intent_id,
                state="SENT",
                last_outcome="SENT",
                available_at=datetime.now(UTC),
            )

    try:
        await _open_settings(driver)
        await driver.click("Настройки аккаунта")
        await driver.click("Сменить часовой пояс")
        await driver.text("Europe/Paris")
        active_message = driver.session.last_message
        assert "Часовой пояс: Europe/Paris" in active_message.text

        now = datetime.now(UTC)
        notification = ClaimedNotification(
            id=uuid.uuid4(),
            recipient_id=uuid.uuid4(),
            chat_id=telegram_id,
            notification_type="DAILY_DIGEST",
            content=["Расписание на сегодня: 10:00–11:00 Урок"],
            source_id=None,
            source_version=None,
            source_date=None,
            occurrence_source_type=None,
            occurrence_source_id=None,
            occurrence_start_at=None,
            scheduled_at=now,
            lease_token=uuid.uuid4(),
            lease_expires_at=now + timedelta(seconds=60),
        )
        call_count = len(driver.session.calls)
        worker = NotificationWorker(driver.bot, AcknowledgingClient())
        await worker._deliver(notification)
        worker_calls = driver.session.calls[call_count:]
        assert [call.__api_method__ for call in worker_calls] == ["sendMessage"]

        driver.session.last_message = active_message
        await driver.click("Сохранить настройки аккаунта")
        updated = await api.view(telegram_id, telegram_id)
        assert updated.account.timezone == "Europe/Paris"
    finally:
        await _close_bot(driver, http)


async def test_settings_cancel_discards_draft_and_expired_token_renews_safely(
    client, bot_service_key
) -> None:
    _, _registered, telegram_id = await _register_teacher(client, bot_service_key)
    driver, api, http, requests = await _make_bot(client, bot_service_key, telegram_id)
    try:
        await _open_settings(driver)
        await driver.click("Настройки аккаунта")
        await driver.click("Сменить часовой пояс")
        await driver.text("Europe/Paris")
        await driver.click("Отменить изменения")
        await driver.click("На главную")
        await driver.text("/settings")
        await driver.click("Настройки аккаунта")
        assert "Часовой пояс: UTC" in driver.session.last_message.text

        await driver.click("Сменить часовой пояс")
        await driver.text("Europe/Berlin")
        api.tokens[telegram_id] = "expired-token"
        await driver.click("Сохранить настройки аккаунта")
        assert "Настройки аккаунта сохранены." in driver.session.last_message.text
        updated = await api.view(telegram_id, telegram_id)
        assert updated.account.timezone == "Europe/Berlin"
        assert updated.account.notification_lessons_today == 540
        patch_requests = [
            request
            for request in requests
            if request.method == "PATCH" and request.url.path == "/api/v1/auth/me"
        ]
        assert len(patch_requests) == 2
        assert _request_body(patch_requests[0]) == {"timezone": "Europe/Berlin"}
        assert _request_body(patch_requests[1]) == {"timezone": "Europe/Berlin"}
    finally:
        await _close_bot(driver, http)


async def test_settings_write_with_lost_response_is_not_replayed(
    client, bot_service_key
) -> None:
    _, registered, telegram_id = await _register_teacher(client, bot_service_key)
    driver, api, http, requests = await _make_bot(
        client,
        bot_service_key,
        telegram_id,
        behavior="lose-profile-write",
    )
    try:
        await _open_settings(driver)
        await driver.click("Настройки преподавателя")
        await driver.click("Длительность урока")
        await driver.text("50")
        await driver.click("Сохранить настройки преподавателя")
        unknown = (
            "Результат сохранения неизвестен. Перезагрузите последние настройки перед "
            "повтором; запись повторяться не будет."
        )
        assert driver.session.last_message.text.startswith(
            f"<b>⚠️ Внимание</b>\n{unknown}\n\n"
        )
        assert driver.session.last_message.text.count(unknown) == 1
        assert (
            sum(
                request.method == "PUT"
                and request.url.path.endswith("/teacher-profile")
                for request in requests
            )
            == 1
        )

        await driver.click("Перезагрузить настройки")
        assert "Последние настройки загружены с сервера." in (
            driver.session.last_message.text
        )
        updated = await api.view(telegram_id, telegram_id)
        assert updated.teacher.lesson_length == 50
        assert updated.teacher.work_start == registered.teacher.work_start
        assert updated.teacher.work_end == registered.teacher.work_end
        assert updated.teacher.working_days == registered.teacher.working_days
        assert updated.teacher.code == registered.teacher.code
        profile_write = next(
            request
            for request in requests
            if request.method == "PUT" and request.url.path.endswith("/teacher-profile")
        )
        assert _request_body(profile_write) == {"lesson_length": 50}
        assert "Настройки преподавателя сохранены" not in (
            driver.session.last_message.text
        )
    finally:
        await _close_bot(driver, http)


async def test_profile_save_does_not_claim_refresh_succeeded_after_partial_failure(
    client, bot_service_key
) -> None:
    _, _registered, telegram_id = await _register_teacher(client, bot_service_key)
    driver, api, http, requests = await _make_bot(
        client,
        bot_service_key,
        telegram_id,
        behavior="fail-profile-refresh",
    )
    try:
        await _open_settings(driver)
        await driver.click("Настройки преподавателя")
        await driver.click("Длительность урока")
        await driver.text("55")
        await driver.click("Сохранить настройки преподавателя")
        assert driver.session.last_message.text.startswith(
            "<b>❌ Ошибка</b>\nБэкенд недоступен. Повторите попытку позже; "
            "вход без сервера невозможен.\n\n"
        )
        assert driver.session.last_message.text.index("❌ Ошибка") < (
            driver.session.last_message.text.index("⚠️ Внимание")
        )
        assert "Настройки преподавателя сохранены." in driver.session.last_message.text
        assert "Текущие настройки не удалось перезагрузить." in (
            driver.session.last_message.text
        )
        assert (
            sum(
                request.method == "PUT"
                and request.url.path.endswith("/teacher-profile")
                for request in requests
            )
            == 1
        )

        await driver.click("Перезагрузить настройки")
        assert "Последние настройки загружены с сервера." in (
            driver.session.last_message.text
        )
        updated = await api.view(telegram_id, telegram_id)
        assert updated.teacher.lesson_length == 55
    finally:
        await _close_bot(driver, http)
