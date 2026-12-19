from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, timedelta
from html.parser import HTMLParser
from itertools import count
from typing import Any

import httpx
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import TelegramMethod
from aiogram.methods.base import TelegramType
from aiogram.types import (
    Chat,
    File,
    InputFile,
    Message,
    Update,
    User,
)

from telegram.api import BackendClient, Registration, SessionView
from telegram.shared.inputs import DAY_NAMES


class _VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def rendered_utf16_length(text: str) -> int:
    parser = _VisibleTextParser()
    parser.feed(text)
    return len("".join(parser.parts).encode("utf-16-le")) // 2


class RecordingSession(BaseSession):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod[Any]] = []
        self.last_message: Message | None = None
        self.next_id = 100
        self.edit_failure: str | None = None
        self.document_failure: str | None = None
        self.delete_failure: str | None = None
        self.files: dict[str, tuple[str, bytes, int]] = {}
        self.sent_documents: list[tuple[int, str, bytes]] = []

    def register_file(
        self,
        file_id: str,
        file_name: str,
        content: bytes,
        advertised_size: int | None = None,
    ) -> None:
        self.files[file_id] = (
            file_name,
            content,
            len(content) if advertised_size is None else advertised_size,
        )

    async def close(self) -> None:
        pass

    async def make_request(
        self, bot: Bot, method: TelegramMethod[TelegramType], timeout: int | None = None
    ) -> TelegramType:
        name = method.__api_method__
        self.calls.append(method)
        if name == "getMe":
            result: Any = User(
                id=bot.id, is_bot=True, first_name="Test", username="lesson_test_bot"
            )
        elif name == "getFile":
            file_id = method.model_dump()["file_id"]
            file_name, _content, advertised_size = self.files[file_id]
            result = File(
                file_id=file_id,
                file_unique_id=f"unique-{file_id}",
                file_size=advertised_size,
                file_path=f"documents/{file_id}/{file_name}",
            ).as_(bot)
        elif name in {"sendMessage", "editMessageText"}:
            if name == "editMessageText" and self.edit_failure:
                failure, self.edit_failure = self.edit_failure, None
                raise TelegramBadRequest(method=method, message=failure)
            data = method.model_dump()
            if name == "sendMessage":
                self.next_id += 1
            result = Message(
                message_id=data.get("message_id") or self.next_id,
                date=datetime.now(UTC),
                chat=Chat(id=data["chat_id"], type="private"),
                from_user=User(id=bot.id, is_bot=True, first_name="Test"),
                text=data["text"],
                reply_markup=data.get("reply_markup"),
            ).as_(bot)
            self.last_message = result
        elif name == "sendDocument":
            if self.document_failure:
                failure, self.document_failure = self.document_failure, None
                raise TelegramBadRequest(method=method, message=failure)
            document = method.document
            if not isinstance(document, InputFile):
                raise TypeError("Simulated document sends require an InputFile")
            contents = bytearray()
            async for chunk in document.read(bot):
                contents.extend(chunk)
            self.sent_documents.append(
                (
                    int(method.chat_id),
                    document.filename or "document",
                    bytes(contents),
                )
            )
            self.next_id += 1
            result = Message(
                message_id=self.next_id,
                date=datetime.now(UTC),
                chat=Chat(id=int(method.chat_id), type="private"),
                from_user=User(id=bot.id, is_bot=True, first_name="Test"),
                caption=method.caption,
            ).as_(bot)
        elif name == "deleteMessage":
            if self.delete_failure:
                failure, self.delete_failure = self.delete_failure, None
                raise TelegramBadRequest(method=method, message=failure)
            result = True
        else:
            result = True
        return result

    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes]:
        file_id = url.split("/documents/", maxsplit=1)[-1].split("/", maxsplit=1)[0]
        _file_name, content, _advertised_size = self.files[file_id]
        if not content:
            yield b""
            return
        for start in range(0, len(content), chunk_size):
            yield content[start : start + chunk_size]


class BotDriver:
    def __init__(self, dispatcher: Dispatcher, user_id: int = 5000000000) -> None:
        self.session = RecordingSession()
        self.bot = Bot("123456789:test-token-for-local-recording", session=self.session)
        self.dispatcher = dispatcher
        self.user_id = user_id
        self.update_id = 0
        self.command_message_ids: list[int] = []

    def all_deleted_message_ids(self) -> list[int]:
        return [
            int(call.model_dump()["message_id"])
            for call in self.session.calls
            if call.__api_method__ == "deleteMessage"
        ]

    def deleted_message_ids(self) -> list[int]:
        """Deleted input messages, excluding command-message cleanup."""
        cleanup = set(self.command_message_ids)
        return [
            message_id
            for message_id in self.all_deleted_message_ids()
            if message_id not in cleanup
        ]

    async def text(self, value: str, chat_type: str = "private") -> None:
        self.update_id += 1
        if value.startswith("/"):
            self.command_message_ids.append(self.update_id)
        update = Update.model_validate(
            {
                "update_id": self.update_id,
                "message": {
                    "message_id": self.update_id,
                    "date": 1700000000,
                    "chat": {"id": self.user_id, "type": chat_type},
                    "from": {
                        "id": self.user_id,
                        "is_bot": False,
                        "first_name": "<User>",
                    },
                    "text": value,
                },
            }
        )
        await self.dispatcher.feed_update(self.bot, update)

    async def document(
        self,
        file_name: str,
        content: bytes,
        *,
        advertised_size: int | None = None,
        media_group_id: str | None = None,
    ) -> None:
        self.update_id += 1
        file_id = f"document-{self.update_id}"
        size = len(content) if advertised_size is None else advertised_size
        self.session.register_file(file_id, file_name, content, size)
        document: dict[str, Any] = {
            "file_id": file_id,
            "file_unique_id": f"unique-{file_id}",
            "file_name": file_name,
            "file_size": size,
        }
        message: dict[str, Any] = {
            "message_id": self.update_id,
            "date": 1700000000,
            "chat": {"id": self.user_id, "type": "private"},
            "from": {
                "id": self.user_id,
                "is_bot": False,
                "first_name": "<User>",
            },
            "document": document,
        }
        if media_group_id is not None:
            message["media_group_id"] = media_group_id
        update = Update.model_validate(
            {"update_id": self.update_id, "message": message}
        )
        await self.dispatcher.feed_update(self.bot, update)

    def callback_data(self, label: str) -> str:
        assert self.session.last_message is not None
        markup = self.session.last_message.reply_markup
        assert markup is not None
        for row in markup.inline_keyboard:
            for button in row:
                if button.text == label:
                    assert button.callback_data is not None
                    return button.callback_data
        raise AssertionError(f"Button {label!r} not found in {markup}")

    async def click(self, label: str | None = None, data: str | None = None) -> None:
        callback_data = data if data is not None else self.callback_data(label or "")
        self.update_id += 1
        assert self.session.last_message is not None
        update = Update.model_validate(
            {
                "update_id": self.update_id,
                "callback_query": {
                    "id": str(self.update_id),
                    "chat_instance": "local-test",
                    "from": {
                        "id": self.user_id,
                        "is_bot": False,
                        "first_name": "<User>",
                    },
                    "message": self.session.last_message.model_dump(by_alias=True),
                    "data": callback_data,
                },
            }
        )
        await self.dispatcher.feed_update(self.bot, update)

    async def close(self) -> None:
        await self.bot.session.close()
        await self.dispatcher.storage.close()
        await self.dispatcher.fsm.events_isolation.close()


_pinned_bot_now: list[datetime] = []


class _BotNowMeta(type):
    # Keep isinstance(value, datetime) checks in dialog code truthful for real values.
    def __instancecheck__(cls, instance: object) -> bool:
        return isinstance(instance, datetime)

    def __subclasscheck__(cls, subclass: type) -> bool:
        return issubclass(subclass, datetime)


class _BotNowDatetime(datetime, metaclass=_BotNowMeta):
    @classmethod
    def now(cls, tz: Any = None) -> datetime:
        if not _pinned_bot_now:
            return super().now(tz)
        value = _pinned_bot_now[0]
        return value.astimezone(tz) if tz is not None else value


def pin_bot_weekday_clock(day: date) -> None:
    """Pin the bot's "today" to the day before ``day`` (noon UTC)."""
    _pinned_bot_now[:] = [
        datetime(day.year, day.month, day.day, 12, tzinfo=UTC) - timedelta(days=1)
    ]


def unpin_bot_weekday_clock() -> None:
    _pinned_bot_now.clear()


async def pick_weekday_start(driver: BotDriver, day: date) -> None:
    """Click ``day``'s weekday after pinning the bot's "today" the day before.

    The weekday picker returns the next matching date strictly after today,
    so this lands exactly on ``day`` regardless of the real clock.
    """
    pin_bot_weekday_clock(day)
    await driver.click(DAY_NAMES[day.weekday()])


def button_labels(driver: BotDriver) -> list[str]:
    assert driver.session.last_message is not None
    markup = driver.session.last_message.reply_markup
    assert markup is not None
    return [button.text for row in markup.inline_keyboard for button in row]


async def close_bot(driver: BotDriver, http: httpx.AsyncClient) -> None:
    await driver.close()
    await http.aclose()


async def teacher_defaults(driver: BotDriver) -> None:
    await driver.click("Зарегистрироваться как преподаватель")
    for _ in range(3):
        await driver.click("Использовать текущее или по умолчанию")
    await driver.click("Далее")
    for _ in range(5):
        await driver.click("Использовать текущее или по умолчанию")
    assert "Проверка" in driver.session.last_message.text


_TELEGRAM_IDS = count(5_800_000_000, 2)


async def register_teacher(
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


async def register_student(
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
