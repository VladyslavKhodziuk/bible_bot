"""Смена пояса и времени пуша (через API/UserService) сразу влияет на выбор получателей."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from services import scheduler
from services.user_service import UserService

TG = 555


@pytest.fixture
def send_all(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    mock = AsyncMock()
    monkeypatch.setattr(scheduler, "_send_all", mock)
    # «Сейчас» 07:45 в Токио и 00:00 везде ещё.
    now = {"Asia/Tokyo": "07:45"}
    monkeypatch.setattr(scheduler, "local_hhmm", lambda tz: now.get(tz, "00:00"))
    return mock


async def _tick() -> list[int]:
    await scheduler.send_daily_verses(MagicMock())
    await asyncio.gather(*scheduler._deliveries)
    return (
        [
            [u.tg_id for u in call.args[1]] + [u.tg_id for u in call.args[3]]
            for call in scheduler._send_all.await_args_list
        ][0]
        if scheduler._send_all.await_args_list
        else []
    )


async def test_new_time_and_zone_pick_up_user(send_all: AsyncMock) -> None:
    await UserService.create(tg_id=TG, username=None, first_name="A", lang="ru", timezone="UTC")
    assert await _tick() == []
    await UserService.set_timezone(TG, "Asia/Tokyo")
    await UserService.set_notifications(TG, True, "07:45")
    await UserService.set_prayer_notifications(TG, False)
    assert await _tick() == [TG]


async def test_disabled_push_is_skipped(send_all: AsyncMock) -> None:
    await UserService.create(
        tg_id=TG, username=None, first_name="A", lang="ru", timezone="Asia/Tokyo"
    )
    await UserService.set_notifications(TG, False, "07:45")
    await UserService.set_prayer_notifications(TG, False)
    assert await _tick() == []
