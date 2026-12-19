"""Ссылки бота в Mini App: web_app только при https WEBAPP_URL; тексты moved.* на 4 языках."""

import pytest
from aiogram.types import InlineKeyboardButton

import config
from services import webapp_link
from services.i18n import t

LANGS = ("ru", "uk", "en", "es")
MOVED_KEYS = ("start_new", "start_back", "text", "menu_hint", "open")


@pytest.mark.parametrize(
    ("base", "path", "expected"),
    [
        ("https://app.example.com", "/", "https://app.example.com/"),
        (
            "https://app.example.com/",
            "/plans/progress/3",
            "https://app.example.com/plans/progress/3",
        ),
        (" https://app.example.com ", "/prayers", "https://app.example.com/prayers"),
    ],
)
def test_app_url_joins_without_double_slash(monkeypatch, base, path, expected):
    monkeypatch.setattr(config, "WEBAPP_URL", base)
    assert webapp_link.app_url(path) == expected


@pytest.mark.parametrize("base", ["", "https://", "http://app.example.com", "app.example.com"])
def test_app_url_is_none_without_https(monkeypatch, base):
    monkeypatch.setattr(config, "WEBAPP_URL", base)
    assert webapp_link.app_url("/") is None
    assert webapp_link.app_button("Open", "/") is None
    assert webapp_link.app_markup("Open", "/") is None


def test_app_button_is_web_app(monkeypatch):
    monkeypatch.setattr(config, "WEBAPP_URL", "https://app.example.com")
    button = webapp_link.app_button("Open", "/prayers")
    assert isinstance(button, InlineKeyboardButton)
    assert button.web_app is not None
    assert button.web_app.url == "https://app.example.com/prayers"
    markup = webapp_link.app_markup("Open", "/")
    assert markup is not None
    assert markup.inline_keyboard[0][0].web_app.url == "https://app.example.com/"


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", MOVED_KEYS)
def test_moved_texts_exist_in_every_locale(lang, key):
    text = t(f"moved.{key}", lang, name="Анна")
    assert text and not text.startswith("[")
