"""Команда /app: только для админов, кнопка web_app только при https WEBAPP_URL."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import InlineKeyboardMarkup

from handlers import app_entry

ADMIN = 1
STRANGER = 999


def _message(user_id: int) -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = user_id
    msg.answer = AsyncMock()
    return msg


@pytest.fixture(autouse=True)
def _config(monkeypatch):
    monkeypatch.setattr(app_entry, "ADMIN_IDS", [ADMIN])
    monkeypatch.setattr(app_entry, "WEBAPP_URL", "https://app.example.com")


async def test_admin_gets_web_app_button():
    msg = _message(ADMIN)
    await app_entry.cmd_app(msg)
    kb = msg.answer.await_args.kwargs["reply_markup"]
    assert isinstance(kb, InlineKeyboardMarkup)
    button = kb.inline_keyboard[0][0]
    assert button.web_app.url == "https://app.example.com"


@pytest.mark.parametrize("url", ["", "https://", "http://app.example.com", "app.example.com"])
async def test_admin_sees_hint_without_button_when_url_not_https(monkeypatch, url):
    monkeypatch.setattr(app_entry, "WEBAPP_URL", url)
    msg = _message(ADMIN)
    await app_entry.cmd_app(msg)
    assert "WEBAPP_URL" in msg.answer.await_args.args[0]
    assert "reply_markup" not in msg.answer.await_args.kwargs


async def test_filter_rejects_non_admin_and_accepts_admin():
    assert app_entry.is_admin(_message(ADMIN)) is True
    assert app_entry.is_admin(_message(STRANGER)) is False


def test_filter_rejects_message_without_sender():
    msg = MagicMock()
    msg.from_user = None
    assert app_entry.is_admin(msg) is False


def test_handler_registered_with_admin_filter():
    handler = app_entry.router.message.handlers[0]
    assert any(f.callback is app_entry.is_admin for f in handler.filters)


@pytest.mark.parametrize("url", [" https://x.y ", "https://x.y\n"])
async def test_surrounding_whitespace_is_stripped_and_accepted(monkeypatch, url):
    # Решение: пробелы и перевод строки вокруг значения срезаются, кнопка получает чистый URL.
    monkeypatch.setattr(app_entry, "WEBAPP_URL", url)
    msg = _message(ADMIN)
    await app_entry.cmd_app(msg)
    kb = msg.answer.await_args.kwargs["reply_markup"]
    assert kb.inline_keyboard[0][0].web_app.url == "https://x.y"
