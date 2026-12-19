import asyncio

import pytest
from aiogram.exceptions import TelegramBadRequest

from i18n import t
from telegram.dialogs.home import Screens
from telegram.runtime import build_dispatcher
from tests.bot_support import BotDriver


async def test_editable_screens_and_input() -> None:
    assert Screens.welcome.state == "Screens:welcome"
    assert Screens.details.state == "Screens:details"
    driver = BotDriver(build_dispatcher())
    try:
        await driver.text("/start")
        assert driver.callback_data(t("bot.home.continue_button")).endswith(
            "\x1dcontinue"
        )
        first = driver.session.last_message.message_id
        await driver.click(t("bot.home.continue_button"))
        assert driver.callback_data(t("bot.home.timezone_button")).endswith(
            "\x1dtimezone"
        )
        await driver.click(t("bot.home.timezone_button"))
        await driver.text("Invalid/Zone")
        assert t("shared.timezone_invalid") in driver.session.last_message.text
        await driver.text("Asia/Bangkok")
        assert "Asia/Bangkok" in driver.session.last_message.text
        await driver.click(t("bot.home.timezone_button"))
        for key in (
            "shared.timezone_preset.london",
            "shared.timezone_preset.belgrade",
            "shared.timezone_preset.moscow",
            "shared.timezone_preset.krasnoyarsk",
            "shared.timezone_preset.shanghai",
            "shared.timezone_preset.vladivostok",
            "bot.home.use_utc_button",
        ):
            assert driver.callback_data(t(key))
        await driver.click(t("shared.timezone_preset.shanghai"))
        assert (
            t("bot.home.timezone_line", timezone="Asia/Shanghai")
            in driver.session.last_message.text
        )
        await driver.click(t("bot.home.timezone_button"))
        await driver.text("Asia/Bangkok")
        assert driver.session.last_message.message_id == first
        assert sum(c.__api_method__ == "sendMessage" for c in driver.session.calls) == 1
        assert (
            sum(c.__api_method__ == "answerCallbackQuery" for c in driver.session.calls)
            == 5
        )
    finally:
        await driver.close()


async def test_replacement_is_classified_and_stale_callbacks_acknowledged() -> None:
    driver = BotDriver(build_dispatcher())
    try:
        await driver.text("/start")
        old = driver.session.last_message.message_id
        driver.session.edit_failure = "Bad Request: message to edit not found"
        await driver.click(t("bot.home.continue_button"))
        assert driver.session.last_message.message_id != old
        assert sum(c.__api_method__ == "sendMessage" for c in driver.session.calls) == 2
        driver.session.edit_failure = "Bad Request: can't parse entities"
        with pytest.raises(TelegramBadRequest):
            await driver.click(t("bot.home.timezone_button"))
        assert sum(c.__api_method__ == "sendMessage" for c in driver.session.calls) == 2
        await driver.click(data="expired-intent:continue")
        assert driver.session.calls[-1].__api_method__ == "answerCallbackQuery"
    finally:
        await driver.close()


async def test_private_chats_and_double_clicks() -> None:
    driver = BotDriver(build_dispatcher())
    try:
        await driver.text("/start", chat_type="group")
        assert not driver.session.calls
        await driver.text("/start")
        data = driver.callback_data(t("bot.home.continue_button"))
        await asyncio.gather(driver.click(data=data), driver.click(data=data))
        assert sum(c.__api_method__ == "sendMessage" for c in driver.session.calls) == 1
        assert (
            sum(c.__api_method__ == "answerCallbackQuery" for c in driver.session.calls)
            == 2
        )
    finally:
        await driver.close()
