"""Анонимизированная копия базы для локальной отладки.

    python scripts/anonymize_db.py <src> <dst>

Исходная база не изменяется: сначала `.backup` в dst, правится только dst.
После правок выполняется VACUUM, чтобы исходные значения не остались в файле.
"""

import sqlite3
import sys
from pathlib import Path

REDACTED = "[redacted]"

# таблица -> колонки с именами (-> "user<N>") и с текстами (-> "[redacted]")
_NAME_COLUMNS = {
    "users": ("username", "first_name"),
    "feedback": ("username", "first_name"),
    "donations": ("username", "first_name"),
}
_TEXT_COLUMNS = {
    "feedback": ("text",),
    "bookmarks": ("note",),
    "ai_requests": ("request_text", "response_text"),
}


def anonymize(src: Path, dst: Path) -> None:
    if Path(src).resolve() == Path(dst).resolve():
        raise ValueError("src и dst должны различаться")
    source = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    target = sqlite3.connect(dst)
    try:
        source.backup(target)
    finally:
        source.close()
    try:
        # Без secure_delete старые значения остаются в свободных страницах файла.
        target.execute("PRAGMA secure_delete = ON")
        rows = target.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        tables = {r[0] for r in rows}
        for table, cols in _NAME_COLUMNS.items():
            if table in tables:
                sets = ", ".join(f"{c} = 'user' || id" for c in cols)
                target.execute(f"UPDATE {table} SET {sets}")  # noqa: S608
        for table, cols in _TEXT_COLUMNS.items():
            if table in tables:
                sets = ", ".join(f"{c} = '{REDACTED}'" for c in cols)
                target.execute(f"UPDATE {table} SET {sets}")  # noqa: S608
        target.commit()
        # Уходим из WAL (иначе остаются -wal/-shm) и пересобираем файл без старых страниц.
        target.execute("PRAGMA journal_mode = DELETE")
        target.execute("VACUUM")
    finally:
        target.close()


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    anonymize(Path(argv[1]), Path(argv[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
