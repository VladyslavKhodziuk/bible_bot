"""Сервер для Playwright e2e: SPA из webapp/dist + API на временной БД.

Без Telegram: ни polling, ни планировщика, ни запросов к api.telegram.org.
Окружение выставляется ДО импорта config/database (они читают его на импорте).
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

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

import uvicorn  # noqa: E402

import models  # noqa: E402,F401  (регистрирует таблицы)
from api.app import create_app  # noqa: E402
from database import engine, init_db, run_migrations  # noqa: E402


async def main() -> None:
    db_path = Path(str(engine.url.database)).resolve()
    assert db_path.is_relative_to(DATA_DIR), f"e2e смотрит не во временную БД: {db_path}"
    await init_db()
    await run_migrations()
    app = create_app(static_dir=ROOT / "webapp" / "dist")
    config = uvicorn.Config(app, host="127.0.0.1", port=E2E_PORT, log_level="warning")
    await uvicorn.Server(config).serve()


if __name__ == "__main__":
    asyncio.run(main())
