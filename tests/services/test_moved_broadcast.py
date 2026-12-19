"""Разовая рассылка о переезде: всем пользователям, убирает reply-клавиатуру, второй раз не идёт."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import ReplyKeyboardRemove

import database
from database import async_session
from models import User
from services import scheduler
from services.i18n import t

ADMIN = 1


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "_MIGRATIONS_SENTINEL", tmp_path / "migrations_applied.txt")
    monkeypatch.setattr(scheduler, "_BROADCAST_PAUSE", 0)
    monkeypatch.setattr(scheduler, "_broadcast_task", None)


async def _users(*pairs: tuple[int, str]) -> None:
    async with async_session() as s:
        s.add_all([User(tg_id=tg, lang=lang, timezone="UTC") for tg, lang in pairs])
        await s.commit()


def _bot() -> MagicMock:
    bot = MagicMock()
    bot.send_message = AsyncMock()
    return bot


def _user_calls(bot: MagicMock) -> list:
    return [c for c in bot.send_message.await_args_list if "chat_id" in c.kwargs]


async def test_every_user_gets_moved_text_and_keyboard_removed() -> None:
    await _users((10, "uk"), (11, "es"))
    bot = _bot()
    await scheduler._broadcast_moved(bot, ADMIN)

    calls = _user_calls(bot)
    assert [c.kwargs["chat_id"] for c in calls] == [10, 11]
    assert calls[1].kwargs["text"] == t("moved.text", "es") + "\n\n" + t("moved.menu_hint", "es")
    assert all(isinstance(c.kwargs["reply_markup"], ReplyKeyboardRemove) for c in calls)
    report = bot.send_message.await_args_list[-1]
    assert report.args[0] == ADMIN and "2" in report.args[1] and "0" in report.args[1]
    assert scheduler.MOVED_BROADCAST_KEY in database.applied_migrations()


async def test_retry_after_and_forbidden_do_not_stop_the_broadcast() -> None:
    await _users((10, "uk"), (11, "uk"), (12, "uk"))
    bot = _bot()
    bot.send_message.side_effect = [
        TelegramRetryAfter(method=MagicMock(), message="flood", retry_after=0),
        None,  # повтор для 10
        TelegramForbiddenError(
            method=MagicMock(), message="Forbidden: bot was blocked by the user"
        ),
        None,  # 12
        None,  # отчёт админу
    ]
    await scheduler._broadcast_moved(bot, ADMIN)
    report = bot.send_message.await_args_list[-1].args[1]
    assert "отправлено 2" in report and "ошибок 1" in report


async def test_start_runs_once_and_reports_running_and_done() -> None:
    await _users((10, "uk"))
    bot = _bot()
    gate = asyncio.Event()

    async def slow(*_a, **_kw):
        await gate.wait()

    bot.send_message.side_effect = slow
    assert scheduler.start_moved_broadcast(bot, ADMIN) == "started"
    assert scheduler.start_moved_broadcast(bot, ADMIN) == "running"
    gate.set()
    await scheduler._broadcast_task
    assert scheduler.start_moved_broadcast(bot, ADMIN) == "done"


async def test_unexpected_error_on_one_user_does_not_kill_the_broadcast(monkeypatch) -> None:
    await _users((10, "uk"), (11, "uk"))
    bot = _bot()
    bot.send_message.side_effect = [
        TelegramForbiddenError(
            method=MagicMock(), message="Forbidden: bot was blocked by the user"
        ),
        None,  # 11
        None,  # отчёт админу
    ]
    monkeypatch.setattr(scheduler, "_unsubscribe", AsyncMock(side_effect=RuntimeError("db locked")))
    await scheduler._broadcast_moved(bot, ADMIN)
    report = bot.send_message.await_args_list[-1].args[1]
    assert "отправлено 1" in report and "ошибок 1" in report
