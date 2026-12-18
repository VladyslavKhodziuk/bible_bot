"""Сверка данных до и после деплоя: ничего не должно уменьшиться или пропасть.

python scripts/verify_data.py snapshot <db> <out.json>
python scripts/verify_data.py compare <before.json> <db>   # exit 1 при расхождении
"""

import json
import sqlite3
import sys
from pathlib import Path

# метрика -> (таблица, SQL-выражение)
_METRICS: dict[str, tuple[str, str]] = {
    "users": ("users", "COUNT(*)"),
    "bookmarks": ("bookmarks", "COUNT(*)"),
    "prayer_favorites": ("prayer_favorites", "COUNT(*)"),
    "plans_total": ("plan_progress", "COUNT(*)"),
    "plans_active": ("plan_progress", "COUNT(*) FILTER (WHERE status = 'active')"),
    "plans_completed": ("plan_progress", "COUNT(*) FILTER (WHERE status = 'completed')"),
    "plans_abandoned": ("plan_progress", "COUNT(*) FILTER (WHERE status = 'abandoned')"),
    "donations": ("donations", "COUNT(*)"),
    "donations_stars_sum": ("donations", "COALESCE(SUM(amount), 0)"),
    "feedback": ("feedback", "COUNT(*)"),
    "reading_days_sum": ("users", "COALESCE(SUM(current_streak), 0)"),
    "prayer_days_sum": ("users", "COALESCE(SUM(current_prayer_streak), 0)"),
    "chapter_reads": ("chapter_reads", "COUNT(*)"),
    "reading_positions": ("reading_positions", "COUNT(*)"),
}


# Строго: любое уменьшение или пропажа ключа = потеря данных.
STRICT_METRICS = frozenset(
    {
        "users",
        "plans_total",
        "donations",
        "donations_stars_sum",
        "feedback",
        "reading_days_sum",
        "prayer_days_sum",
        "chapter_reads",
        "reading_positions",
    }
)
# Пользователи вправе удалять/завершать: допускается падение до 10% от прежнего.
TOLERANT_METRICS = frozenset(
    {
        "bookmarks",
        "prayer_favorites",
        "plans_active",
        "plans_completed",
        "plans_abandoned",
    }
)
TOLERANCE = 0.10


def snapshot(db_path: Path) -> dict[str, int]:
    """Счётчики по ключевым таблицам; отсутствующие таблицы пропускаются."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        result: dict[str, int] = {}
        for name, (table, expr) in _METRICS.items():
            if table in tables:
                result[name] = int(con.execute(f"SELECT {expr} FROM {table}").fetchone()[0])  # noqa: S608
        return result
    finally:
        con.close()


def compare(before: dict[str, int], after: dict[str, int]) -> list[str]:
    """Расхождения. Рост не ошибка; пропажа ключа всегда ошибка.

    STRICT_METRICS — любое уменьшение; TOLERANT_METRICS — падение больше чем на
    TOLERANCE от прежнего значения (их пользователи могут уменьшать сами).
    """
    problems = []
    for key, old in before.items():
        if key not in after:
            problems.append(f"{key}: отсутствует")
            continue
        new = after[key]
        limit = old * (1 - TOLERANCE) if key in TOLERANT_METRICS else old
        if new < limit:
            problems.append(f"{key}: {old} → {new}")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) == 4 and argv[1] == "snapshot":
        Path(argv[3]).write_text(json.dumps(snapshot(Path(argv[2])), indent=2, sort_keys=True))
        return 0
    if len(argv) == 4 and argv[1] == "compare":
        before = json.loads(Path(argv[2]).read_text())
        problems = compare(before, snapshot(Path(argv[3])))
        for p in problems:
            print(p)
        print("РАСХОЖДЕНИЕ — откат" if problems else "OK: данные не потеряны")
        return 1 if problems else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
