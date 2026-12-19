"""Пуши стиха и молитвы ведут в Mini App; _deliver не отписывает тех, кто не нажимал /start."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramForbiddenError

import config
from database import async_session
from models import User
from services import scheduler
from services.bible_service import BibleService
from services.i18n import t
from services.prayer_service import PrayerService
from services.user_service import UserService

TG = 888
APP = "https://app.example.com"


@pytest.fixture(autouse=True)
def _data(monkeypatch) -> None:
    monkeypatch.setattr(config, "WEBAPP_URL", APP)
    BibleService.load()
    PrayerService.load()


async def _user() -> User:
    async with async_session() as s:
        u = User(tg_id=TG, lang="uk", timezone="UTC")
        s.add(u)
        await s.commit()
        await s.refresh(u)
        return u


def _bot() -> MagicMock:
    bot = MagicMock()
    bot.send_message = AsyncMock()
    return bot


def _only_button(bot: MagicMock):
    rows = bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard
    assert len(rows) == 1 and len(rows[0]) == 1
    return rows[0][0]


async def test_verse_push_opens_the_chapter_in_app() -> None:
    user = await _user()
    bot = _bot()
    await scheduler._send_verse_to_user(bot, user)
    verse = BibleService.get_verse_of_day(user.translation)
    button = _only_button(bot)
    assert button.text == t("verse.open_chapter", "uk")
    assert button.web_app.url == f"{APP}/bible/read/{verse['abbrev']}/{verse['chapter']}"


async def test_prayer_push_opens_prayers_tab() -> None:
    user = await _user()
    bot = _bot()
    await scheduler._send_prayer_to_user(bot, user)
    button = _only_button(bot)
    assert button.text == t("pray.notif.push_open", "uk")
    assert button.web_app.url == f"{APP}/prayers"


async def test_without_webapp_url_push_goes_without_buttons(monkeypatch) -> None:
    monkeypatch.setattr(config, "WEBAPP_URL", "")
    user = await _user()
    bot = _bot()
    await scheduler._send_verse_to_user(bot, user)
    assert bot.send_message.await_args.kwargs["reply_markup"] is None


def _forbidden(text: str) -> TelegramForbiddenError:
    return TelegramForbiddenError(method=MagicMock(), message=text)


async def test_user_who_never_started_bot_keeps_notifications() -> None:
    await _user()
    bot = _bot()
    bot.send_message.side_effect = _forbidden(
        "Forbidden: bot can't initiate conversation with a user"
    )
    await scheduler._deliver(bot, TG, "notif_verse", "тест", text="x")
    user = await UserService.get(TG)
    assert user.notifications_enabled and user.prayer_notifications_enabled


async def test_user_who_blocked_bot_is_unsubscribed() -> None:
    await _user()
    bot = _bot()
    bot.send_message.side_effect = _forbidden("Forbidden: bot was blocked by the user")
    await scheduler._deliver(bot, TG, "notif_verse", "тест", text="x")
    user = await UserService.get(TG)
    assert not user.notifications_enabled and not user.prayer_notifications_enabled
