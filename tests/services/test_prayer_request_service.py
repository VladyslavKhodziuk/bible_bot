"""PrayerRequestService: лимит 200, владелец, мягкое удаление, очистка через 30 дней."""

import asyncio
import logging
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from database import async_session
from models import PrayerRequest
from services.errors import LimitExceeded, NotFound
from services.prayer_request_service import MAX_PRAYER_REQUESTS
from services.prayer_request_service import PrayerRequestService as S
from timeutils import utcnow

U = 1001
OTHER = 2002


async def _fill(user_id: int, n: int) -> None:
    now = utcnow()
    async with async_session() as s:
        s.add_all(
            PrayerRequest(user_id=user_id, title=f"p{i}", created_at=now, updated_at=now)
            for i in range(n)
        )
        await s.commit()


async def _total() -> int:
    async with async_session() as s:
        return await s.scalar(select(func.count()).select_from(PrayerRequest)) or 0


async def test_create_and_list_newest_first() -> None:
    a = await S.create(U, "first", None, None)
    b = await S.create(U, "second", "text", "family")
    assert (b.text, b.tag, b.answered_at, b.deleted_at) == ("text", "family", None, None)
    assert [r.id for r in await S.list_for_user(U)] == [b.id, a.id]
    assert await S.list_for_user(OTHER) == []


async def test_limit_is_200_and_201st_fails() -> None:
    await _fill(U, MAX_PRAYER_REQUESTS - 1)
    await S.create(U, "last", None, None)
    with pytest.raises(LimitExceeded) as e:
        await S.create(U, "extra", None, None)
    assert e.value.limit == 200
    await S.create(OTHER, "other user is fine", None, None)


async def test_delete_frees_place_and_answered_count_in_limit() -> None:
    await _fill(U, MAX_PRAYER_REQUESTS)
    first = (await S.list_for_user(U))[0]
    await S.update(U, first.id, answered=True)
    with pytest.raises(LimitExceeded):
        await S.create(U, "x", None, None)
    await S.delete(U, first.id)
    await S.create(U, "now fits", None, None)


async def test_parallel_creates_at_199_make_one_row() -> None:
    await _fill(U, MAX_PRAYER_REQUESTS - 1)
    results = await asyncio.gather(
        S.create(U, "a", None, None), S.create(U, "b", None, None), return_exceptions=True
    )
    assert sum(isinstance(r, PrayerRequest) for r in results) == 1
    assert sum(isinstance(r, LimitExceeded) for r in results) == 1
    assert len(await S.list_for_user(U)) == MAX_PRAYER_REQUESTS


async def test_foreign_and_deleted_are_not_found() -> None:
    r = await S.create(U, "mine", None, None)
    with pytest.raises(NotFound):
        await S.update(OTHER, r.id, title="hack")
    with pytest.raises(NotFound):
        await S.delete(OTHER, r.id)
    await S.delete(U, r.id)
    assert await S.list_for_user(U) == []
    with pytest.raises(NotFound):
        await S.update(U, r.id, title="x")
    with pytest.raises(NotFound):
        await S.delete(U, r.id)


async def test_update_unset_keeps_none_erases() -> None:
    r = await S.create(U, "t", "body", "work")
    r = await S.update(U, r.id, title="t2")
    assert (r.title, r.text, r.tag) == ("t2", "body", "work")
    r = await S.update(U, r.id, text=None, tag=None)
    assert (r.title, r.text, r.tag) == ("t2", None, None)


async def test_answered_roundtrip() -> None:
    r = await S.create(U, "t", None, None)
    r = await S.update(U, r.id, answered=True)
    stamp = r.answered_at
    assert stamp is not None
    assert (await S.update(U, r.id, answered=True)).answered_at == stamp  # не перезаписывается
    assert (await S.update(U, r.id, title="x")).answered_at == stamp  # None = не трогать
    assert (await S.update(U, r.id, answered=False)).answered_at is None


async def _mark_deleted(request_id: int, days_ago: int) -> None:
    async with async_session() as s:
        row = await s.get(PrayerRequest, request_id)
        assert row is not None
        row.deleted_at = utcnow() - timedelta(days=days_ago)
        await s.commit()


async def test_purge_deletes_only_old_deleted() -> None:
    old = await S.create(U, "old", None, None)
    fresh = await S.create(U, "fresh", None, None)
    alive = await S.create(U, "alive", None, None)
    await _mark_deleted(old.id, 31)
    await _mark_deleted(fresh.id, 29)
    assert await S.purge_deleted() == 1
    async with async_session() as s:
        ids = set((await s.scalars(select(PrayerRequest.id))).all())
    assert ids == {fresh.id, alive.id}


async def test_text_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)  # aiosqlite на DEBUG пишет параметры SQL: в проде держать INFO
    r = await S.create(U, "SECRET-TITLE", "SECRET-BODY", None)
    await S.update(U, r.id, answered=True)
    await S.delete(U, r.id)
    await S.purge_deleted(utcnow() + timedelta(days=31))
    assert "SECRET" not in caplog.text
    assert "SECRET" not in repr(r)


async def test_maintenance_purges_at_report_time(monkeypatch: pytest.MonkeyPatch) -> None:
    from services import scheduler

    called: list[str] = []

    async def noop(*_a: object, **_k: object) -> None:
        return None

    async def purge() -> int:
        called.append("purge")
        return 0

    for name in ("send_activity_report", "_health_check"):
        monkeypatch.setattr(scheduler, name, noop)
    monkeypatch.setattr(scheduler.AnalyticsService, "flush", noop)
    monkeypatch.setattr(scheduler.AIPastorService, "cleanup_old_requests", noop)
    monkeypatch.setattr(scheduler.PrayerRequestService, "purge_deleted", purge)
    monkeypatch.setattr(scheduler, "REPORT_TIME", "__never__")
    await scheduler._maintenance(None)  # type: ignore[arg-type]
    assert called == []
    monkeypatch.setattr(scheduler, "REPORT_TIME", scheduler.datetime.now().strftime("%H:%M"))
    await scheduler._maintenance(None)  # type: ignore[arg-type]
    assert called == ["purge"]


async def test_db_errors_hide_parameters() -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    async with async_session() as s:
        with pytest.raises(DBAPIError) as e:
            await s.execute(text("INSERT INTO no_such_table VALUES (:t)"), {"t": "SECRET-BODY"})
    assert "SECRET" not in str(e.value)
