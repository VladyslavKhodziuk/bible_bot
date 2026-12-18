import sqlite3
import subprocess
import sys
from pathlib import Path

from scripts.anonymize_db import anonymize

ROOT = Path(__file__).resolve().parents[2]


def _rows(path, sql):
    con = sqlite3.connect(path)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_anonymize_replaces_personal_fields(tmp_db_with_data, tmp_path):
    dst = tmp_path / "anon.db"
    anonymize(tmp_db_with_data, dst)

    for table in ("users", "donations", "feedback"):
        for username, first_name in _rows(dst, f"SELECT username, first_name FROM {table}"):
            assert username.startswith("user") and first_name.startswith("user")
    assert _rows(dst, "SELECT text FROM feedback") == [("[redacted]",)]
    ai = _rows(dst, "SELECT request_text, response_text FROM ai_requests")
    assert ai == [("[redacted]", "[redacted]")]
    assert {r[0] for r in _rows(dst, "SELECT note FROM bookmarks")} == {"[redacted]"}
    # счётчики и id не меняются
    sql = "SELECT tg_id, current_streak, current_prayer_streak FROM users ORDER BY tg_id"
    counters = _rows(dst, sql)
    assert counters == [(1, 10, 3), (2, 7, 1)]
    assert _rows(dst, "SELECT SUM(amount) FROM donations") == [(250,)]
    # разные пользователи получают разные имена
    assert len({r[0] for r in _rows(dst, "SELECT username FROM users")}) == 2


def test_anonymize_never_modifies_src(tmp_db_with_data, tmp_path):
    before = tmp_db_with_data.read_bytes()
    anonymize(tmp_db_with_data, tmp_path / "anon.db")
    names = _rows(tmp_db_with_data, "SELECT username FROM users ORDER BY tg_id")
    assert names == [("alice",), ("bob",)]
    assert tmp_db_with_data.read_bytes() == before


def test_cli(tmp_db_with_data, tmp_path):
    dst = tmp_path / "anon.db"
    script = str(ROOT / "scripts" / "anonymize_db.py")
    r = subprocess.run(
        [sys.executable, script, str(tmp_db_with_data), str(dst)],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
    assert _rows(dst, "SELECT text FROM feedback") == [("[redacted]",)]
