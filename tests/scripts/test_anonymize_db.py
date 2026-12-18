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


def test_anonymized_file_has_no_original_bytes(tmp_path):
    src = tmp_path / "pii.db"
    con = sqlite3.connect(src)
    con.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, first_name TEXT);
        CREATE TABLE feedback (id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, text TEXT);
        CREATE TABLE ai_requests (id INTEGER PRIMARY KEY, request_text TEXT, response_text TEXT);
        """
    )
    secrets = [
        "zebulon_handle",
        "Zebulonia-Firstname",
        "call me +34 600 111 222 please",
        "my confidential prayer about Quentin",
        "answer mentioning Quentin",
    ]
    for i in range(1, 51):
        con.execute("INSERT INTO users VALUES (?, ?, ?)", (i, secrets[0], secrets[1]))
        con.execute(
            "INSERT INTO feedback VALUES (?, ?, ?, ?)", (i, secrets[0], secrets[1], secrets[2])
        )
        con.execute("INSERT INTO ai_requests VALUES (?, ?, ?)", (i, secrets[3], secrets[4]))
    con.commit()
    con.close()
    assert all(s.encode() in src.read_bytes() for s in secrets)

    dst = tmp_path / "anon.db"
    anonymize(src, dst)

    assert _rows(dst, "SELECT COUNT(*) FROM feedback") == [(50,)]
    assert _rows(dst, "SELECT COUNT(*) FROM users") == [(50,)]
    raw = dst.read_bytes()
    for secret in secrets:
        assert secret.encode() not in raw, secret
    for suffix in ("-wal", "-shm"):
        side = Path(f"{dst}{suffix}")
        assert not side.exists() or side.stat().st_size == 0
