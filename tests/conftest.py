from collections.abc import AsyncGenerator, Generator
from itertools import count
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

# Import every domain's models so Base.metadata is fully populated before create_all.
from backend.activity import models as activity_models  # noqa: F401
from backend.auth import models as auth_models  # noqa: F401
from backend.database import get_db
from backend.events import models as events_models  # noqa: F401
from backend.homework import models as homework_models  # noqa: F401
from backend.homework.config import HomeworkConfig, get_homework_settings
from backend.main import app
from backend.models import Base
from backend.notifications import models as notifications_models  # noqa: F401
from backend.telegram.config import TelegramConfig
from backend.telegram.dependencies import get_telegram_settings


@pytest.fixture(autouse=True)
def _unique_dialog_intent_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    # aiogram-dialog derives stack and intent ids from the wall-clock second plus a
    # random offset of 0-99, so two transitions in the same second can collide and
    # the dialog resets its stack mid-flow. Hand out per-test unique ids instead.
    from aiogram_dialog.api.entities import stack

    ids = count(1)
    monkeypatch.setattr(stack, "new_int_id", lambda: next(ids))


@pytest.fixture(autouse=True)
def _bot_weekday_picker_clock(monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    # Tests pin the bot's "today" via tests.bot_support.pick_weekday_start;
    # unpinned calls keep the real clock.
    from telegram.dialogs import breaks as break_dialogs
    from telegram.dialogs.lessons import creation as lesson_creation
    from tests.bot_support import _BotNowDatetime, unpin_bot_weekday_clock

    for module in (lesson_creation, break_dialogs):
        monkeypatch.setattr(module, "datetime", _BotNowDatetime)
    try:
        yield
    finally:
        unpin_bot_weekday_clock()


@pytest.fixture
def bot_service_key() -> Generator[str]:
    key = "test-service-key-for-bot-client-32-characters"
    app.dependency_overrides[get_telegram_settings] = lambda: TelegramConfig(
        SERVICE_CREDENTIAL=key
    )
    try:
        yield key
    finally:
        app.dependency_overrides.pop(get_telegram_settings, None)


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession]:
    # In-memory SQLite shared across connections via StaticPool, isolated per test.
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with session_factory() as session:
            yield session
    finally:
        app.dependency_overrides.pop(get_db, None)
        await engine.dispose()


@pytest.fixture
async def client(
    db_session: AsyncSession,  # noqa: ARG001 - ensures DB override is applied first
) -> AsyncGenerator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def homework_storage(tmp_path: Path) -> Generator[Path]:
    config = HomeworkConfig(STORAGE_PATH=tmp_path)
    app.dependency_overrides[get_homework_settings] = lambda: config
    try:
        yield tmp_path
    finally:
        app.dependency_overrides.pop(get_homework_settings, None)
