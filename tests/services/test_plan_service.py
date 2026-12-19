"""PlanService: несколько активных планов (до 3), владелец по progress_id, бот — «текущий» план."""

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from database import async_session
from models import PlanProgress
from services.errors import Conflict, LimitExceeded, NotFound
from services.plan_service import MAX_ACTIVE_PLANS, PlanService
from timeutils import utcnow

U = 1001
OTHER = 2002
PLANS = ["nt_30", "psalms_30", "proverbs_31", "life_of_jesus"]


@pytest.fixture(autouse=True)
def _plans() -> None:
    PlanService.load()


async def _row(progress_id: int) -> PlanProgress:
    async with async_session() as s:
        row = await s.scalar(select(PlanProgress).where(PlanProgress.id == progress_id))
    assert row is not None
    return row


async def test_max_active_is_three() -> None:
    assert MAX_ACTIVE_PLANS == 3


async def test_activate_does_not_abandon_others() -> None:
    a = await PlanService.activate(U, PLANS[0])
    b = await PlanService.activate(U, PLANS[1])
    assert {p.id for p in await PlanService.list_active(U)} == {a.id, b.id}
    assert (await _row(a.id)).status == "active"


async def test_fourth_plan_is_limit_exceeded() -> None:
    for p in PLANS[:3]:
        await PlanService.activate(U, p)
    with pytest.raises(LimitExceeded) as e:
        await PlanService.activate(U, PLANS[3])
    assert e.value.limit == 3
    assert len(await PlanService.list_active(U)) == 3


async def test_same_plan_twice_is_conflict() -> None:
    await PlanService.activate(U, PLANS[0])
    with pytest.raises(Conflict):
        await PlanService.activate(U, PLANS[0])
    assert len(await PlanService.list_active(U)) == 1


async def test_unknown_plan_is_not_found() -> None:
    with pytest.raises(NotFound):
        await PlanService.activate(U, "no_such_plan")


async def test_limits_are_per_user() -> None:
    for p in PLANS[:3]:
        await PlanService.activate(U, p)
    await PlanService.activate(OTHER, PLANS[0])
    assert len(await PlanService.list_active(OTHER)) == 1


async def test_list_active_and_get_active_prefer_last_touched() -> None:
    a = await PlanService.activate(U, PLANS[0])
    b = await PlanService.activate(U, PLANS[1])
    assert [p.id for p in await PlanService.list_active(U)] == [b.id, a.id]
    active = await PlanService.get_active(U)
    assert active is not None and active.id == b.id
    await PlanService.touch(U, a.id)
    active = await PlanService.get_active(U)
    assert active is not None and active.id == a.id


async def test_get_active_none_without_plans() -> None:
    assert await PlanService.get_active(U) is None
    assert await PlanService.list_active(U) == []


async def test_get_progress_checks_owner() -> None:
    a = await PlanService.activate(U, PLANS[0])
    assert (await PlanService.get_progress(U, a.id)) is not None
    assert (await PlanService.get_progress(OTHER, a.id)) is None


async def test_mark_day_complete_targets_progress_id_and_other_plan_same_day() -> None:
    a = await PlanService.activate(U, PLANS[0])
    b = await PlanService.activate(U, PLANS[1])
    today = date(2026, 12, 19)
    res = await PlanService.mark_day_complete(U, today=today, progress_id=a.id)
    assert res[0] == "completed" and res[1] == 1
    again = await PlanService.mark_day_complete(U, today=today, progress_id=a.id)
    assert again[0] == "already_today"
    other = await PlanService.mark_day_complete(U, today=today, progress_id=b.id)
    assert other[0] == "completed"
    assert (await _row(a.id)).current_day == 2 and (await _row(b.id)).current_day == 2


async def test_mark_day_complete_foreign_progress_is_no_active() -> None:
    a = await PlanService.activate(U, PLANS[0])
    res = await PlanService.mark_day_complete(OTHER, today=date(2026, 12, 19), progress_id=a.id)
    assert res[0] == "no_active"
    assert (await _row(a.id)).current_day == 1


async def test_bot_methods_work_on_current_plan_with_two_active() -> None:
    """Бот без progress_id берёт план, тронутый последним, и не падает на двух активных."""
    await PlanService.activate(U, PLANS[0])
    b = await PlanService.activate(U, PLANS[1])
    today = date(2026, 12, 19)
    assert await PlanService.can_complete_today(U, today=today)
    assert (await PlanService.mark_day_complete(U, today=today))[0] == "completed"
    assert (await _row(b.id)).current_day == 2
    assert await PlanService.advance_reading_index(U) == 1
    await PlanService.set_reading_index(U, 3)
    assert (await _row(b.id)).current_reading_idx == 3
    await PlanService.reset_reading_index(U)
    assert (await _row(b.id)).current_reading_idx == 0
    assert await PlanService.get_completed_days(U) == [1]


async def test_abandon_with_and_without_progress_id() -> None:
    a = await PlanService.activate(U, PLANS[0])
    b = await PlanService.activate(U, PLANS[1])
    assert await PlanService.abandon(U, progress_id=a.id)
    assert (await _row(a.id)).status == "abandoned" and (await _row(b.id)).status == "active"
    assert await PlanService.abandon(U)  # текущий
    assert (await _row(b.id)).status == "abandoned"
    assert not await PlanService.abandon(U)


async def test_abandon_foreign_progress_does_nothing() -> None:
    a = await PlanService.activate(U, PLANS[0])
    assert not await PlanService.abandon(OTHER, progress_id=a.id)
    assert (await _row(a.id)).status == "active"


async def test_notification_per_progress_and_disable_all() -> None:
    a = await PlanService.activate(U, PLANS[0])
    b = await PlanService.activate(U, PLANS[1])
    assert await PlanService.set_notification_time(U, "07:30", progress_id=a.id)
    assert (await _row(a.id)).notification_time == "07:30"
    assert (await _row(b.id)).notification_time != "07:30"
    assert await PlanService.toggle_notification(U, False, progress_id=b.id)
    assert (await _row(b.id)).notification_enabled is False
    assert (await _row(a.id)).notification_enabled is True
    await PlanService.disable_all_notifications(U)
    assert not (await _row(a.id)).notification_enabled
    assert not (await _row(b.id)).notification_enabled


async def test_foreign_notification_change_is_rejected() -> None:
    a = await PlanService.activate(U, PLANS[0])
    assert not await PlanService.set_notification_time(OTHER, "07:30", progress_id=a.id)
    assert not await PlanService.toggle_notification(OTHER, False, progress_id=a.id)
    assert (await _row(a.id)).notification_enabled is True


async def test_writes_bump_updated_at() -> None:
    a = await PlanService.activate(U, PLANS[0])
    old = utcnow() - timedelta(days=5)
    async with async_session() as s:
        row = await s.get(PlanProgress, a.id)
        assert row is not None
        row.updated_at = old
        await s.commit()
    await PlanService.touch(U, a.id)
    assert (await _row(a.id)).updated_at > old
    async with async_session() as s:
        row = await s.get(PlanProgress, a.id)
        assert row is not None
        row.updated_at = old
        await s.commit()
    await PlanService.mark_day_complete(U, today=date(2026, 12, 19), progress_id=a.id)
    assert (await _row(a.id)).updated_at > old


async def test_resume_respects_limit_and_duplicate() -> None:
    a = await PlanService.activate(U, PLANS[0])
    await PlanService.abandon(U, progress_id=a.id)
    await PlanService.activate(U, PLANS[0])  # тот же план уже активен снова
    assert not await PlanService.resume(U, a.id)  # дубль плана
    b = await PlanService.activate(U, PLANS[1])
    await PlanService.abandon(U, progress_id=b.id)
    await PlanService.activate(U, PLANS[2])
    await PlanService.activate(U, PLANS[1])  # 3 активных
    assert not await PlanService.resume(U, b.id)  # лимит / дубль
    assert not await PlanService.resume(OTHER, b.id)  # чужой


async def test_resume_works_with_free_slot() -> None:
    a = await PlanService.activate(U, PLANS[0])
    await PlanService.activate(U, PLANS[1])
    await PlanService.abandon(U, progress_id=a.id)
    assert await PlanService.resume(U, a.id)
    assert len(await PlanService.list_active(U)) == 2


async def test_concurrent_mark_day_advances_once() -> None:
    """Двойной тап: два одновременных запроса засчитывают день один раз."""
    import asyncio

    a = await PlanService.activate(U, PLANS[0])
    today = date(2026, 12, 19)
    results = await asyncio.gather(
        *(PlanService.mark_day_complete(U, today=today, progress_id=a.id) for _ in range(5)),
        return_exceptions=True,
    )
    outcomes = sorted(r[0] for r in results if isinstance(r, tuple))
    assert outcomes.count("completed") == 1
    row = await _row(a.id)
    assert row.current_day == 2 and row.completed_days == "[1]"
