"""Миграции plan_progress: колонка updated_at и уникальный индекс активного плана."""

from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

import database
from database import engine, run_migrations
from services.alert_service import AlertService

KEY_COLUMN = "2026-12_plan_progress_updated_at"
KEY_INDEX = "2026-12_plan_progress_active_unique"

_OLD = """
CREATE TABLE plan_progress (
    id INTEGER PRIMARY KEY,
    user_id BIGINT NOT NULL,
    plan_id VARCHAR(50) NOT NULL,
    started_at DATETIME NOT NULL,
    completed_at DATETIME,
    current_day INTEGER NOT NULL,
    current_reading_idx INTEGER NOT NULL,
    completed_days VARCHAR(2000) NOT NULL,
    status VARCHAR(20) NOT NULL,
    last_completion_date DATE,
    notification_enabled BOOLEAN NOT NULL,
    notification_time VARCHAR(5) NOT NULL
)
"""


async def _insert(user: int, plan: str, status: str, started: str, last: str | None = None) -> None:
    # В свежей схеме updated_at NOT NULL (default только у ORM), в старой колонки нет.
    fresh = "updated_at" in await _columns()
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO plan_progress (user_id, plan_id, started_at, current_day, "
                "current_reading_idx, completed_days, status, last_completion_date, "
                f"notification_enabled, notification_time{', updated_at' if fresh else ''}) "
                f"VALUES (:u, :p, :s, 1, 0, '[]', :st, :l, 1, '20:00'{', :s' if fresh else ''})"
            ),
            {"u": user, "p": plan, "s": started, "st": status, "l": last},
        )


async def _old_table() -> None:
    async with engine.begin() as conn:
        await conn.execute(text("DROP TABLE plan_progress"))
        await conn.execute(text(_OLD))


async def _columns() -> list[str]:
    async with engine.connect() as conn:
        return [r[1] for r in (await conn.execute(text("PRAGMA table_info(plan_progress)"))).all()]


async def _has_index() -> bool:
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT 1 FROM sqlite_master WHERE name = 'uq_plan_progress_active'")
            )
        ).first()
    return row is not None


@pytest.fixture
def sentinel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "migrations_applied.txt"
    monkeypatch.setattr(database, "_MIGRATIONS_SENTINEL", path)
    return path


@pytest.fixture
def alert(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    mock = AsyncMock()
    monkeypatch.setattr(AlertService, "alert_error", mock)
    return mock


async def test_old_schema_gets_updated_at_backfilled_and_index(
    sentinel: Path, alert: AsyncMock
) -> None:
    await _old_table()
    await _insert(1, "nt_30", "active", "2026-01-01 10:00:00", last="2026-02-03")
    await _insert(2, "nt_30", "active", "2026-01-05 10:00:00")
    assert "updated_at" not in await _columns()

    await run_migrations()

    assert (await _columns()).count("updated_at") == 1
    async with engine.connect() as conn:
        q = text("SELECT user_id, updated_at FROM plan_progress ORDER BY user_id")
        rows = (await conn.execute(q)).all()
    assert [str(r[1]) for r in rows] == ["2026-02-03 00:00:00", "2026-01-05 10:00:00"]
    assert await _has_index()
    lines = sentinel.read_text(encoding="utf-8").splitlines()
    assert KEY_COLUMN in lines and KEY_INDEX in lines
    alert.assert_not_called()


async def test_second_run_is_noop(sentinel: Path, alert: AsyncMock) -> None:
    await _old_table()
    await _insert(1, "nt_30", "active", "2026-01-01 10:00:00")
    await run_migrations()
    await run_migrations()
    assert (await _columns()).count("updated_at") == 1
    lines = sentinel.read_text(encoding="utf-8").splitlines()
    assert lines.count(KEY_COLUMN) == 1 and lines.count(KEY_INDEX) == 1


async def test_duplicates_block_index_keep_rows_and_alert(sentinel: Path, alert: AsyncMock) -> None:
    await _old_table()
    await _insert(1, "nt_30", "active", "2026-01-01 10:00:00")
    await _insert(1, "nt_30", "active", "2026-01-02 10:00:00")
    await _insert(1, "nt_30", "abandoned", "2025-12-01 10:00:00")

    await run_migrations()

    assert not await _has_index()
    async with engine.connect() as conn:
        assert (await conn.execute(text("SELECT COUNT(*) FROM plan_progress"))).scalar() == 3
    lines = sentinel.read_text(encoding="utf-8").splitlines()
    assert KEY_COLUMN in lines
    assert KEY_INDEX not in lines  # повторится при следующем старте
    alert.assert_awaited_once()
    assert alert.await_args.args[0] == "migration_plan_dupes"


async def test_fresh_schema_enforces_one_active_per_plan(sentinel: Path, alert: AsyncMock) -> None:
    await run_migrations()  # свежая схема: колонка и индекс уже из create_all
    assert (await _columns()).count("updated_at") == 1
    assert await _has_index()
    await _insert(1, "nt_30", "active", "2026-01-01 10:00:00")
    await _insert(1, "nt_30", "abandoned", "2026-01-01 10:00:00")  # не активный — можно
    await _insert(1, "psalms_30", "active", "2026-01-01 10:00:00")  # другой план — можно
    await _insert(2, "nt_30", "active", "2026-01-01 10:00:00")  # другой юзер — можно
    with pytest.raises(IntegrityError):
        await _insert(1, "nt_30", "active", "2026-01-02 10:00:00")


async def test_init_db_on_old_table_with_dupes_does_not_crash(
    sentinel: Path, alert: AsyncMock
) -> None:
    """create_all не трогает существующую таблицу: индекс не создаётся, старт не падает."""
    await _old_table()
    await _insert(1, "nt_30", "active", "2026-01-01 10:00:00")
    await _insert(1, "nt_30", "active", "2026-01-02 10:00:00")
    await database.init_db()
    assert not await _has_index()
    await run_migrations()
    assert not await _has_index()
