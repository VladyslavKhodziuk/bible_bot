import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from scripts.verify_data import compare, snapshot

ROOT = Path(__file__).resolve().parents[2]


def test_snapshot_counts(tmp_db_with_data):
    s = snapshot(tmp_db_with_data)
    assert s["users"] == 2 and s["bookmarks"] == 3
    assert s["plans_active"] == 1 and s["plans_completed"] == 1 and s["plans_abandoned"] == 0
    assert s["donations"] == 2 and s["donations_stars_sum"] == 250
    assert s["reading_days_sum"] == 17 and s["prayer_days_sum"] == 4
    assert s["plans_total"] == 2
    assert s["feedback"] == 1 and s["prayer_favorites"] == 0


def test_snapshot_skips_missing_tables(tmp_path):
    db = tmp_path / "empty.db"
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE users (tg_id INTEGER, current_streak INTEGER, current_prayer_streak INTEGER)"
    )
    con.execute("INSERT INTO users VALUES (1, 5, 2)")
    con.commit()
    con.close()
    s = snapshot(db)
    assert s["users"] == 1 and s["reading_days_sum"] == 5
    assert "bookmarks" not in s and "donations_stars_sum" not in s


def test_compare_allows_growth_but_flags_loss():
    before = {"users": 10, "bookmarks": 5}
    assert compare(before, {"users": 11, "bookmarks": 5}) == []
    assert compare(before, {"users": 9, "bookmarks": 5}) == ["users: 10 → 9"]
    assert compare(before, {"users": 10}) == ["bookmarks: отсутствует"]


def test_compare_tolerates_user_driven_drops():
    before = {"plans_active": 20, "plans_completed": 10, "plans_total": 30}
    after = {"plans_active": 19, "plans_completed": 11, "plans_total": 30}
    assert compare(before, after) == []


def test_compare_bookmarks_tolerance():
    assert compare({"bookmarks": 100}, {"bookmarks": 95}) == []
    assert compare({"bookmarks": 100}, {"bookmarks": 89}) == ["bookmarks: 100 → 89"]
    assert compare({"bookmarks": 100}, {}) == ["bookmarks: отсутствует"]


def test_compare_strict_metrics():
    assert compare({"users": 10}, {"users": 9}) == ["users: 10 → 9"]
    assert compare({"plans_total": 4}, {"plans_total": 3}) == ["plans_total: 4 → 3"]


def _run(*args):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "verify_data.py"), *map(str, args)],
        capture_output=True,
        text=True,
    )


def test_cli_roundtrip_ok_and_loss_exit_1(tmp_db_with_data, tmp_path):
    out = tmp_path / "before.json"
    assert _run("snapshot", tmp_db_with_data, out).returncode == 0
    assert json.loads(out.read_text())["users"] == 2
    assert _run("compare", out, tmp_db_with_data).returncode == 0

    con = sqlite3.connect(tmp_db_with_data)
    con.execute("DELETE FROM users WHERE tg_id = 2")
    con.commit()
    con.close()
    r = _run("compare", out, tmp_db_with_data)
    assert r.returncode == 1
    assert "users: 2 → 1" in r.stdout


def test_snapshot_reading_tables(tmp_db_with_data, tmp_path):
    s = snapshot(tmp_db_with_data)
    assert s["chapter_reads"] == 0 and s["reading_positions"] == 0

    con = sqlite3.connect(tmp_db_with_data)
    con.execute(
        "INSERT INTO chapter_reads (user_id, abbrev, chapter, first_read_at) "
        "VALUES (1, 'gen', 1, '2026-01-01'), (1, 'gen', 2, '2026-01-01')"
    )
    con.execute(
        "INSERT INTO reading_positions (user_id, abbrev, chapter, verse, translation, updated_at) "
        "VALUES (1, 'gen', 2, 1, 'ru_synodal', '2026-01-01')"
    )
    con.commit()
    con.close()
    s = snapshot(tmp_db_with_data)
    assert s["chapter_reads"] == 2 and s["reading_positions"] == 1


def test_snapshot_skips_missing_reading_tables(tmp_path):
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE bookmarks (id INTEGER)")
    con.commit()
    con.close()
    s = snapshot(db)
    assert s == {"bookmarks": 0}


def test_compare_reading_tables_strict():
    assert compare({"chapter_reads": 10}, {"chapter_reads": 9}) == ["chapter_reads: 10 → 9"]
    assert compare({"reading_positions": 10}, {"reading_positions": 9}) == [
        "reading_positions: 10 → 9"
    ]
    assert compare({"chapter_reads": 10}, {"chapter_reads": 11}) == []
