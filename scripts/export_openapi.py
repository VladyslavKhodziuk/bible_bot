"""Печатает OpenAPI-схему API: python scripts/export_openapi.py > webapp/openapi.json."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# config.py требует токены при импорте; для экспорта схемы подойдут заглушки (CI без .env).
os.environ.setdefault("BOT_TOKEN", "export-openapi")
os.environ.setdefault("GEMINI_API_KEY", "export-openapi")

from api.app import create_app  # noqa: E402


def render() -> str:
    return json.dumps(create_app().openapi(), sort_keys=True, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    sys.stdout.write(render())
