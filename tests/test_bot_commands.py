import httpx
from aiogram.types import BotCommandScopeAllPrivateChats
from sqlalchemy import select

from backend.auth.models import User
from i18n import t
from telegram.api import BackendClient
from telegram.runtime import build_dispatcher, publish_commands
from tests.bot_support import BotDriver
from tests.test_bot_settings_dialogs import _register_student, _register_teacher


def _labels(driver: BotDriver) -> list[str]:
    markup = driver.session.last_message.reply_markup
    assert markup is not None
    return [button.text for row in markup.inline_keyboard for button in row]


async def test_commands_are_published_for_private_chats() -> None:
    driver = BotDriver(build_dispatcher())
    try:
        await publish_commands(driver.bot)
        call = driver.session.calls[-1]
        assert call.__api_method__ == "setMyCommands"
        assert call.scope == BotCommandScopeAllPrivateChats()
        assert [command.command for command in call.commands] == [
            "start",
            "settings",
            "vacations",
        ]
    finally:
        await driver.close()


async def test_home_has_no_settings_or_vacations_and_commands_open_dialogs(
    client, bot_service_key
) -> None:
    teacher_api, _teacher, teacher_id = await _register_teacher(client, bot_service_key)
    code = (await teacher_api.view(teacher_id, teacher_id)).teacher.code
    student_id, _student = await _register_student(teacher_api, code)
    drivers = [
        BotDriver(build_dispatcher(BackendClient(client, bot_service_key)), user_id=uid)
        for uid in (teacher_id, student_id)
    ]
    roles = (
        (t("bot.common.role_teacher"), t("bot.settings.menu_title_teacher")),
        (t("bot.common.role_student"), t("bot.settings.menu_title_student")),
    )
    try:
        for driver, (role, settings_title) in zip(drivers, roles, strict=True):
            await driver.text("/start")
            assert driver.session.last_message.text.startswith(role)
            assert "Настройки" not in _labels(driver)
            assert "Отпуски" not in _labels(driver)

            # A fresh dispatcher state is not required: commands do not depend on /start.
            await driver.text("/settings")
            assert settings_title in driver.session.last_message.text
            await driver.click(t("bot.settings.home_button"))
            assert driver.session.last_message.text.startswith(role)
            assert t("bot.home.today_button") in _labels(driver)

            await driver.text("/vacations")
            assert t("bot.vacations.add_button") in _labels(driver)
            await driver.click(t("bot.vacations.home_button"))
            assert driver.session.last_message.text.startswith(role)
    finally:
        for driver in drivers:
            await driver.close()


async def test_commands_work_without_prior_start_state(client, bot_service_key) -> None:
    _api, _view, teacher_id = await _register_teacher(client, bot_service_key)
    driver = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=teacher_id
    )
    try:
        await driver.text("/vacations")
        assert t("bot.vacations.add_button") in _labels(driver)
        await driver.click(t("bot.vacations.home_button"))
        assert driver.session.last_message.text.startswith(t("bot.common.role_teacher"))
        assert (
            t("bot.home.teacher_code", code=_view.teacher.code)
            in driver.session.last_message.text
        )
    finally:
        await driver.close()


async def test_commands_reject_unregistered_admin_and_group_chats(
    client, bot_service_key, db_session
) -> None:
    _api, _view, admin_id = await _register_teacher(client, bot_service_key)
    admin = (
        await db_session.scalars(select(User).where(User.telegram_user_id == admin_id))
    ).one()
    admin.role = "ADMIN"
    await db_session.commit()
    unknown = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=5_900_000_001
    )
    admin_driver = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=admin_id
    )
    try:
        for command, feature in (
            ("/settings", "Settings"),
            ("/vacations", "Vacations"),
        ):
            await unknown.text(command)
            assert "Send /start to register" in unknown.session.last_message.text
            assert unknown.session.last_message.reply_markup is None
            await admin_driver.text(command)
            assert (
                f"{feature} are available to teachers and students"
                in admin_driver.session.last_message.text
            )
        calls = len(unknown.session.calls)
        await unknown.text("/settings", chat_type="group")
        assert len(unknown.session.calls) == calls
    finally:
        await unknown.close()
        await admin_driver.close()


async def test_commands_report_unavailable_backend(bot_service_key) -> None:
    def offline(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(offline), base_url="http://test"
    ) as http:
        driver = BotDriver(build_dispatcher(BackendClient(http, bot_service_key)))
        try:
            await driver.text("/settings")
            assert "Бэкенд недоступен" in driver.session.last_message.text
            assert "Send /start to retry" in driver.session.last_message.text
        finally:
            await driver.close()


async def test_private_command_messages_are_deleted(client, bot_service_key) -> None:
    _api, _view, teacher_id = await _register_teacher(client, bot_service_key)
    driver = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=teacher_id
    )
    try:
        for command in ("/start", "/settings", "/vacations", "/unknown arg"):
            await driver.text(command)
            assert driver.update_id in driver.all_deleted_message_ids()
        assert driver.all_deleted_message_ids() == driver.command_message_ids
        assert len(driver.command_message_ids) == 4
    finally:
        await driver.close()


async def test_unknown_command_is_deleted_without_a_reply(
    client, bot_service_key
) -> None:
    driver = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=5_900_000_002
    )
    try:
        await driver.text("/whatever")
        assert driver.all_deleted_message_ids() == [driver.update_id]
        assert driver.session.last_message is None
        assert not any(
            call.__api_method__ in {"sendMessage", "editMessageText"}
            for call in driver.session.calls
        )
    finally:
        await driver.close()


async def test_group_commands_are_not_deleted(client, bot_service_key) -> None:
    driver = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=5_900_000_003
    )
    try:
        await driver.text("/start", chat_type="group")
        await driver.text("/unknown", chat_type="group")
        assert driver.all_deleted_message_ids() == []
    finally:
        await driver.close()


async def test_start_sends_only_the_home_message(client, bot_service_key) -> None:
    _api, _view, teacher_id = await _register_teacher(client, bot_service_key)
    driver = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=teacher_id
    )
    try:
        await driver.text("/start")
        assert driver.session.last_message.text.startswith(t("bot.common.role_teacher"))
        assert (
            sum(call.__api_method__ == "sendMessage" for call in driver.session.calls)
            <= 1
        )
        assert not any(
            getattr(call, "reply_markup", None).__class__.__name__
            == "ReplyKeyboardRemove"
            for call in driver.session.calls
        )
    finally:
        await driver.close()


async def test_start_with_payload_still_registers_after_command_deletion(
    client, bot_service_key
) -> None:
    teacher_api, _teacher, teacher_id = await _register_teacher(client, bot_service_key)
    code = (await teacher_api.view(teacher_id, teacher_id)).teacher.code
    driver = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=5_900_000_004
    )
    try:
        await driver.text(f"/start t_{code.removeprefix('t_')}")
        assert driver.update_id in driver.all_deleted_message_ids()
        assert t("bot.onboarding.confirm_teacher_button") in _labels(driver)
    finally:
        await driver.close()


async def test_command_deletion_refusal_is_silent_and_does_not_block_start(
    client, bot_service_key
) -> None:
    _api, _view, teacher_id = await _register_teacher(client, bot_service_key)
    driver = BotDriver(
        build_dispatcher(BackendClient(client, bot_service_key)), user_id=teacher_id
    )
    try:
        driver.session.delete_failure = "message can't be deleted for everyone"
        await driver.text("/start")
        text = driver.session.last_message.text
        assert text.startswith(t("bot.common.role_teacher"))
        assert t("shared.input_not_removed") not in text
    finally:
        await driver.close()
