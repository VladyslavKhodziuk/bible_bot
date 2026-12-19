"""Миграция 2026-12_bookmarks_translation: колонка добавляется к старой схеме bookmarks."""

from pathlib import Path

import pytest
from sqlalchemy import text

import database
from database import engine, run_migrations

KEY = "2026-12_bookmarks_translation"

_OLD_BOOKMARKS = """
CREATE TABLE bookmarks (
    id INTEGER PRIMARY KEY,
    user_id BIGINT NOT NULL,
    abbrev VARCHAR(10) NOT NULL,
    chapter INTEGER NOT NULL,
    verse INTEGER NOT NULL,
    note VARCHAR(500),
    created_at DATETIME NOT NULL
)
"""


async def _columns() -> list[str]:
    async with engine.connect() as conn:
        rows = (await conn.execute(text("PRAGMA table_info(bookmarks)"))).all()
    return [r[1] for r in rows]


@pytest.fixture
def sentinel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "migrations_applied.txt"
    monkeypatch.setattr(database, "_MIGRATIONS_SENTINEL", path)
    return path


async def test_adds_translation_to_old_bookmarks(sentinel: Path) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("DROP TABLE bookmarks"))
        await conn.execute(text(_OLD_BOOKMARKS))
        for v in (1, 2, 3):
            await conn.execute(
                text(
                    "INSERT INTO bookmarks (user_id, abbrev, chapter, verse, created_at) "
                    "VALUES (1, 'psa', 23, :v, '2026-01-01 00:00:00')"
                ),
                {"v": v},
            )
    assert "translation" not in await _columns()

    await run_migrations()

    assert (await _columns()).count("translation") == 1
    async with engine.connect() as conn:
        rows = (
            await conn.execute(text("SELECT verse, translation FROM bookmarks ORDER BY verse"))
        ).all()
    assert [tuple(r) for r in rows] == [(1, None), (2, None), (3, None)]
    assert KEY in sentinel.read_text(encoding="utf-8").splitlines()

    await run_migrations()  # второй старт: ключ уже в sentinel
    assert (await _columns()).count("translation") == 1
    assert sentinel.read_text(encoding="utf-8").splitlines().count(KEY) == 1


async def test_fresh_schema_column_exists_no_duplicate(sentinel: Path) -> None:
    """Свежая база: create_all уже создал колонку, миграция её не дублирует."""
    sentinel.write_text("", encoding="utf-8")
    await run_migrations()
    assert (await _columns()).count("translation") == 1
    assert KEY in sentinel.read_text(encoding="utf-8").splitlines()
