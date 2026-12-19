"""Старт бота: Menu Button = Mini App (только при https WEBAPP_URL), в меню команд только /start."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import MenuButtonWebApp

import config
import main


def _bot() -> MagicMock:
    bot = MagicMock()
    bot.set_chat_menu_button = AsyncMock()
    bot.set_my_commands = AsyncMock()
    return bot


async def test_menu_button_opens_mini_app(monkeypatch):
    monkeypatch.setattr(config, "WEBAPP_URL", "https://app.example.com")
    bot = _bot()
    await main.setup_menu_button(bot)
    button = bot.set_chat_menu_button.await_args.kwargs["menu_button"]
    assert isinstance(button, MenuButtonWebApp)
    assert button.text == "Bible Way"
    assert button.web_app.url == "https://app.example.com/"


async def test_menu_button_untouched_without_https(monkeypatch, caplog):
    monkeypatch.setattr(config, "WEBAPP_URL", "")
    bot = _bot()
    await main.setup_menu_button(bot)
    bot.set_chat_menu_button.assert_not_awaited()
    assert "WEBAPP_URL" in caplog.text


async def test_only_start_command_is_listed():
    bot = _bot()
    await main.set_bot_commands(bot)
    commands = bot.set_my_commands.await_args.args[0]
    assert [c.command for c in commands] == ["start"]
