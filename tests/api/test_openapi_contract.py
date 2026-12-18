"""Drift-check: закоммиченный webapp/openapi.json совпадает со схемой приложения."""

import json
from pathlib import Path

from scripts.export_openapi import render

COMMITTED = Path(__file__).resolve().parents[2] / "webapp" / "openapi.json"


def test_committed_openapi_matches_app() -> None:
    assert COMMITTED.read_text() == render(), (
        "webapp/openapi.json устарел: scripts/export_openapi.py > webapp/openapi.json "
        "&& (cd webapp && pnpm gen:api)"
    )


def test_render_is_deterministic_json() -> None:
    text = render()
    assert text.endswith("\n")
    assert json.loads(text)["paths"]["/api/me"]
    assert text == render()
