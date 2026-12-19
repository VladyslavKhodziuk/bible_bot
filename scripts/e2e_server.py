"""Сервер для Playwright e2e: SPA из webapp/dist + API на временной БД.

Без Telegram: ни polling, ни планировщика, ни запросов к api.telegram.org.
Окружение выставляется ДО импорта config/database (они читают его на импорте).
"""

import asyncio
import contextlib
import os
import shutil
import signal
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Тот же токен, которым подписывает initData webapp/e2e/fixtures.ts (E2E_BOT_TOKEN).
E2E_BOT_TOKEN = os.environ.get("E2E_BOT_TOKEN", "123456:E2E-TOKEN")
E2E_PORT = int(os.environ.get("E2E_PORT", "8090"))

DATA_DIR = Path(tempfile.mkdtemp(prefix="bible_bot_e2e_")).resolve()
os.environ["BOT_TOKEN"] = E2E_BOT_TOKEN
os.environ["GEMINI_API_KEY"] = "test"
os.environ["BOT_DATA_DIR"] = str(DATA_DIR)
os.environ["ADMIN_IDS"] = "1"
# Один пользователь e2e делает пачки запросов быстрее лимита бота (15 за 3 с).
os.environ["THROTTLE_MAX_EVENTS"] = "1000"

import uvicorn  # noqa: E402

import models  # noqa: E402,F401  (регистрирует таблицы)
import services.ai_pastor_service as ai_pastor_service  # noqa: E402
from api.app import create_app  # noqa: E402
from database import engine, init_db, run_migrations  # noqa: E402
from services.bible_service import BibleService  # noqa: E402
from services.plan_service import PlanService  # noqa: E402
from services.prayer_service import PrayerService  # noqa: E402
from services.topic_service import TopicService  # noqa: E402


class _StubBot:
    """Вместо aiogram.Bot: ни одного запроса к api.telegram.org."""

    async def create_invoice_link(self, **kwargs: object) -> str:
        return "https://t.me/$e2e-invoice"

    async def send_message(self, chat_id: int, text: str, **kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(message_id=1)


class _StubGemini:
    """Вместо google-genai: ни одного запроса к Google. Слово «кризис» в вопросе → [CRISIS]."""

    class models:  # noqa: N801
        @staticmethod
        def generate_content(*, model: str, contents: list, config: object) -> SimpleNamespace:
            question = contents[-1].parts[0].text
            marker = "[CRISIS]" if "кризис" in question.lower() else "[NORMAL]"
            return SimpleNamespace(
                text=f"Тестовый ответ.\n{marker}",
                candidates=[SimpleNamespace(finish_reason=None)],
            )


async def main() -> None:
    dist = ROOT / "webapp" / "dist"
    if not (dist / "index.html").is_file():
        raise SystemExit(f"Нет сборки фронта: {dist}. Сначала выполните `pnpm build` в webapp/.")
    db_path = Path(str(engine.url.database)).resolve()
    assert db_path.is_relative_to(DATA_DIR), f"e2e смотрит не во временную БД: {db_path}"
    await init_db()
    await run_migrations()
    BibleService.load()
    TopicService.load()
    PlanService.load()
    PrayerService.load()
    ai_pastor_service._client = _StubGemini()
    app = create_app(static_dir=dist, bot=_StubBot())  # type: ignore[arg-type]
    config = uvicorn.Config(app, host="127.0.0.1", port=E2E_PORT, log_level="warning")
    server = uvicorn.Server(config)
    # Playwright останавливает сервер SIGTERM'ом: гасим его штатно, чтобы finally
    # в __main__ удалил временную папку (свои обработчики сигналов uvicorn отключаем).
    server.capture_signals = contextlib.nullcontext  # type: ignore[method-assign]
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda: setattr(server, "should_exit", True))
    await server.serve()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    finally:
        shutil.rmtree(DATA_DIR, ignore_errors=True)
