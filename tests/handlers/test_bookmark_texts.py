import re
from pathlib import Path

import pytest

from services.bookmark_service import MAX_BOOKMARKS
from services.i18n import t

LANGS = ["ru", "en", "es", "uk"]
KEYS = ["bookmarks.title", "bookmarks.empty", "bookmarks.limit_reached"]
HANDLERS = Path(__file__).resolve().parents[2] / "handlers"


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", KEYS)
def test_texts_show_max(lang: str, key: str) -> None:
    text = t(key, lang, count=3, max=MAX_BOOKMARKS)
    assert "200" in text
    assert "{" not in text
    for stale in ("из 10", "of 10", "de 10", "з 10", "до 10", "to 10", "hasta 10"):
        assert stale not in text


def test_handlers_pass_max() -> None:
    pattern = re.compile(r"t\(\s*\"bookmarks\.(?:title|empty|limit_reached)\"[^)]*\)")
    calls = [m.group(0) for f in HANDLERS.glob("*.py") for m in pattern.finditer(f.read_text())]
    assert calls, "вызовы не найдены — сломался шаблон"
    for call in calls:
        assert "max=MAX_BOOKMARKS" in call, call
