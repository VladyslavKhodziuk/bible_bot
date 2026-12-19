"""Рассылка планов: один план — как раньше, несколько в одну минуту — одно сообщение."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramForbiddenError
from sqlalchemy import select

from database import async_session
from models import PlanProgress, User
from services import scheduler
from services.plan_service import PlanService

TG = 777


@pytest.fixture(autouse=True)
def _plans() -> None:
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
    kb = call.kwargs["reply_markup"]
    return [(b.text, b.callback_data) for row in kb.inline_keyboard for b in row]


async def test_single_plan_keeps_old_push() -> None:
    user = await _user()
    p = await PlanService.activate(TG, "nt_30")
    bot = _bot()
    await scheduler._send_all(bot, [], [(p, user)], [])
    assert bot.send_message.await_count == 1
    call = bot.send_message.await_args
    assert any(cb.startswith("plan:read:") for _, cb in _buttons(call))
    assert not any(cb.startswith("plan:open:") for _, cb in _buttons(call))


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
    cbs = [cb for _, cb in _buttons(call)]
    assert f"plan:open:{a.id}" in cbs and f"plan:open:{b.id}" in cbs and "plan" in cbs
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
