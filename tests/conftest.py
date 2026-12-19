"""Общая тестовая база.

Окружение выставляется на уровне модуля, ДО любого импорта проекта: config.py
падает без BOT_TOKEN и создаёт DATA_DIR, а database.py строит engine на импорте.
"""

import os
import tempfile
from pathlib import Path

TEST_BOT_TOKEN = "123456:TEST-TOKEN"

# Присваиваем безусловно: заранее выставленный BOT_DATA_DIR (например /data) не должен
# попасть под drop_all, а настоящий BOT_TOKEN не должен расходиться с TEST_BOT_TOKEN.
TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="bible_bot_tests_")).resolve()

os.environ["BOT_TOKEN"] = TEST_BOT_TOKEN
os.environ["GEMINI_API_KEY"] = "test"
os.environ["BOT_DATA_DIR"] = str(TEST_DATA_DIR)
os.environ["ADMIN_IDS"] = "1"

import pytest  # noqa: E402

import models  # noqa: E402,F401  (регистрирует таблицы в Base.metadata)
import services.ai_pastor_service as ai_pastor_service  # noqa: E402
from database import Base, engine  # noqa: E402
from services.analytics_service import AnalyticsService  # noqa: E402
from services.user_service import _update_cache  # noqa: E402


class _NoGemini:
    """Клиент Gemini по умолчанию в тестах: ни одного запроса к Google (подменяйте `_client`)."""

    class models:  # noqa: N801
        @staticmethod
        def generate_content(**_: object) -> None:
            raise RuntimeError(
                "Gemini недоступен в тестах: подмените services.ai_pastor_service._client"
            )


ai_pastor_service._client = _NoGemini()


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
    db_path = Path(str(engine.url.database)).resolve()
    assert db_path.is_relative_to(TEST_DATA_DIR), f"тесты смотрят не в тестовую БД: {db_path}"
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    _reset_in_memory_state()
