"""plan:open:<id> — кнопка объединённого пуша: план становится текущим и открывается."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from database import async_session
from handlers import plan as plan_handlers
from models import User
from services.bible_service import BibleService
from services.plan_service import PlanService

TG = 555


@pytest.fixture(autouse=True)
async def _setup() -> None:
    PlanService.load()
    BibleService.load()
    async with async_session() as s:
        s.add(User(tg_id=TG, lang="ru", timezone="UTC"))
        await s.commit()


def _callback(data: str, user_id: int = TG) -> MagicMock:
    cb = MagicMock()
    cb.data = data
    cb.from_user.id = user_id
    cb.answer = AsyncMock()
    cb.message.edit_text = AsyncMock()
    return cb


async def test_open_makes_plan_current_and_shows_it() -> None:
    a = await PlanService.activate(TG, "nt_30")
    await PlanService.activate(TG, "psalms_30")  # теперь текущий — второй
    cb = _callback(f"plan:open:{a.id}")
    await plan_handlers.open_plan_by_id(cb)
    current = await PlanService.get_active(TG)
    assert current is not None and current.id == a.id
    cb.message.edit_text.assert_awaited_once()
    assert PlanService.get_plan_name("nt_30", "ru") in cb.message.edit_text.await_args.args[0]


async def test_open_foreign_or_missing_plan_shows_alert() -> None:
    a = await PlanService.activate(TG, "nt_30")
    for cb in (_callback(f"plan:open:{a.id}", user_id=TG + 1), _callback("plan:open:99999")):
        await plan_handlers.open_plan_by_id(cb)
        cb.message.edit_text.assert_not_awaited()
    async with async_session() as s:
        s.add(User(tg_id=TG + 1, lang="ru", timezone="UTC"))
        await s.commit()
    cb = _callback(f"plan:open:{a.id}", user_id=TG + 1)
    await plan_handlers.open_plan_by_id(cb)
    assert cb.answer.await_args.kwargs.get("show_alert") is True
    cb.message.edit_text.assert_not_awaited()


async def test_open_bad_id() -> None:
    cb = _callback("plan:open:abc")
    await plan_handlers.open_plan_by_id(cb)
    cb.message.edit_text.assert_not_awaited()
