"""Рассылка планов: один план — как раньше, несколько в одну минуту — одно сообщение."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramForbiddenError
from sqlalchemy import select

import config
from database import async_session
from models import PlanProgress, User
from services import scheduler
from services.i18n import t
from services.plan_service import PlanService

TG = 777


APP = "https://app.example.com"


@pytest.fixture(autouse=True)
def _plans(monkeypatch) -> None:
    monkeypatch.setattr(config, "WEBAPP_URL", APP)
    PlanService.load()
    from services.bible_service import BibleService

    BibleService.load()


async def _user(lang: str = "ru") -> User:
    async with async_session() as s:
        u = User(tg_id=TG, lang=lang, timezone="UTC")
        s.add(u)
        await s.commit()
        await s.refresh(u)
        return u


def _bot() -> MagicMock:
    bot = MagicMock()
    bot.send_message = AsyncMock()
    return bot


def _buttons(call) -> list[tuple[str, str]]:
    """(текст, url web_app); у пушей не должно быть callback-кнопок старого бота."""
    kb = call.kwargs["reply_markup"]
    buttons = [b for row in kb.inline_keyboard for b in row]
    assert all(b.callback_data is None for b in buttons)
    return [(b.text, b.web_app.url) for b in buttons]


async def test_single_plan_button_opens_its_progress_screen() -> None:
    user = await _user()
    p = await PlanService.activate(TG, "nt_30")
    bot = _bot()
    await scheduler._send_all(bot, [], [(p, user)], [])
    assert bot.send_message.await_count == 1
    assert _buttons(bot.send_message.await_args) == [
        (t("plan.menu_button", "ru"), f"{APP}/plans/progress/{p.id}")
    ]


async def test_two_plans_one_message_with_both_plans() -> None:
    user = await _user()
    a = await PlanService.activate(TG, "nt_30")
    b = await PlanService.activate(TG, "psalms_30")
    bot = _bot()
    await scheduler._send_all(bot, [], [(a, user), (b, user)], [])
    assert bot.send_message.await_count == 1
    call = bot.send_message.await_args
    text = call.kwargs["text"]
    for pid in ("nt_30", "psalms_30"):
        assert PlanService.get_plan_name(pid, "ru") in text
    assert _buttons(call) == [
        (f"📖 {PlanService.get_plan_name('nt_30', 'ru')}", f"{APP}/plans/progress/{a.id}"),
        (f"📖 {PlanService.get_plan_name('psalms_30', 'ru')}", f"{APP}/plans/progress/{b.id}"),
    ]
    assert len(text) < 4096


async def test_three_worst_case_plans_fit_in_one_message() -> None:
    user = await _user()
    rows = [await PlanService.activate(TG, pid) for pid in ("bible_year", "nt_30", "psalms_30")]
    bot = _bot()
    await scheduler._send_all(bot, [], [(p, user) for p in rows], [])
    assert bot.send_message.await_count == 1
    assert len(bot.send_message.await_args.kwargs["text"]) < 4096


async def test_different_users_get_own_messages() -> None:
    user = await _user()
    async with async_session() as s:
        other = User(tg_id=TG + 1, lang="en", timezone="UTC")
        s.add(other)
        await s.commit()
        await s.refresh(other)
    a = await PlanService.activate(TG, "nt_30")
    b = await PlanService.activate(TG + 1, "nt_30")
    bot = _bot()
    await scheduler._send_all(bot, [], [(a, user), (b, other)], [])
    assert bot.send_message.await_count == 2


async def test_forbidden_disables_notifications_for_all_plans() -> None:
    user = await _user()
    a = await PlanService.activate(TG, "nt_30")
    b = await PlanService.activate(TG, "psalms_30")
    bot = _bot()
    bot.send_message.side_effect = TelegramForbiddenError(method=MagicMock(), message="blocked")
    await scheduler._send_all(bot, [], [(a, user), (b, user)], [])
    assert bot.send_message.await_count == 1  # одна попытка на юзера, не по плану
    async with async_session() as s:
        rows = (await s.execute(select(PlanProgress))).scalars().all()
    assert rows and all(not r.notification_enabled for r in rows)


async def test_plan_without_readings_is_skipped() -> None:
    user = await _user()
    p = await PlanService.activate(TG, "nt_30")
    p.current_day = 9999  # за пределами плана
    bot = _bot()
    await scheduler._send_all(bot, [], [(p, user)], [])
    bot.send_message.assert_not_awaited()
