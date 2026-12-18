"""Общая тестовая база.

Окружение выставляется на уровне модуля, ДО любого импорта проекта: config.py
падает без BOT_TOKEN и создаёт DATA_DIR, а database.py строит engine на импорте.
"""

import os
import tempfile

TEST_BOT_TOKEN = "123456:TEST-TOKEN"

os.environ.setdefault("BOT_TOKEN", TEST_BOT_TOKEN)
os.environ.setdefault("GEMINI_API_KEY", "test")
os.environ.setdefault("BOT_DATA_DIR", tempfile.mkdtemp(prefix="bible_bot_tests_"))
os.environ.setdefault("ADMIN_IDS", "1")

import pytest  # noqa: E402

import models  # noqa: E402,F401  (регистрирует таблицы в Base.metadata)
from database import Base, engine  # noqa: E402
from services.analytics_service import AnalyticsService  # noqa: E402
from services.user_service import _update_cache  # noqa: E402


def _reset_in_memory_state() -> None:
    _update_cache.set(None)
    AnalyticsService._throttle.clear()
    AnalyticsService._hour = None
    AnalyticsService._by_kind.clear()
    AnalyticsService._by_category.clear()
    AnalyticsService._per_minute.clear()
    AnalyticsService._active.clear()


@pytest.fixture(autouse=True)
async def db():
    """Чистая схема и чистое in-memory состояние перед каждым тестом."""
    _reset_in_memory_state()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    _reset_in_memory_state()
