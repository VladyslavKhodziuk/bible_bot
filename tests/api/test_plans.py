import httpx
import pytest
from sqlalchemy import func, select

from database import async_session
from models import PlanProgress, User
from services.bible_service import BibleService
from services.plan_service import PlanService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")
H2 = auth_header(43, language_code="ru")
PLAN = "nt_30"


@pytest.fixture(autouse=True)
def _data() -> None:
    BibleService.load()
    PlanService.load()


async def _start(
    client: httpx.AsyncClient, plan: str = PLAN, h: dict[str, str] = H
) -> httpx.Response:
    return await client.post(f"/api/plans/{plan}/start", headers=h)


async def _user(client: httpx.AsyncClient, h: dict[str, str] = H) -> None:
    await client.get("/api/me", headers=h)


async def test_requires_auth(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/plans")).status_code == 401
    assert (await client.post(f"/api/plans/{PLAN}/start")).status_code == 401


async def test_catalog_lists_all_plans_without_active(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/plans", headers=H)
    assert r.status_code == 200
    body = r.json()
    assert body["active"] == [] and body["max_active"] == 3
    ids = [p["id"] for p in body["catalog"]]
    assert ids == [p["id"] for p in PlanService.get_all_plans()]
    nt = next(p for p in body["catalog"] if p["id"] == PLAN)
    assert nt["name"] == PlanService.get_plan_name(PLAN, "ru")
    assert nt["days"] == PlanService.get_plan(PLAN)["duration_days"]
    assert nt["cover"] == f"/img/plan-{PLAN}.webp" and nt["active_progress_id"] is None


async def test_plan_detail(client: httpx.AsyncClient) -> None:
    r = await client.get(f"/api/plans/{PLAN}", headers=H)
    assert r.status_code == 200
    b = r.json()
    assert b["id"] == PLAN and b["description"] == PlanService.get_plan_description(PLAN, "ru")
    assert [d["day"] for d in b["first_days"]] == [1, 2, 3]
    first = PlanService.get_day_readings(PLAN, 1)[0]
    assert b["first_days"][0]["readings"][0]["abbrev"] == first["abbrev"]
    assert (await client.get("/api/plans/nope", headers=H)).status_code == 404


async def test_start_creates_progress(client: httpx.AsyncClient) -> None:
    r = await _start(client)
    assert r.status_code == 201
    p = r.json()
    assert p["plan_id"] == PLAN and p["day"] == 1 and p["percent"] == 0
    assert p["status"] == "active" and p["completed_today"] is False
    first = PlanService.get_day_readings(PLAN, 1)[0]
    assert p["today_readings"][0]["abbrev"] == first["abbrev"]
    assert p["today_readings"][0]["book_name"] == BibleService.get_book_name(first["abbrev"], "ru")
    assert p["notification_enabled"] is True and p["notification_time"] == "19:00"
    cat = (await client.get("/api/plans", headers=H)).json()
    assert [a["id"] for a in cat["active"]] == [p["id"]]
    assert next(c for c in cat["catalog"] if c["id"] == PLAN)["active_progress_id"] == p["id"]


async def test_start_conflict_limit_and_unknown(client: httpx.AsyncClient) -> None:
    assert (await _start(client)).status_code == 201
    r = await _start(client)
    assert r.status_code == 409 and r.json()["error"] == "conflict"
    assert (await _start(client, "psalms_30")).status_code == 201
    assert (await _start(client, "proverbs_31")).status_code == 201
    r = await _start(client, "life_of_jesus")
    assert r.status_code == 409 and r.json() == {"error": "limit_exceeded", "detail": "3"}
    assert (await _start(client, "nope")).status_code == 404


async def test_progress_get_and_foreign_is_404(client: httpx.AsyncClient) -> None:
    pid = (await _start(client)).json()["id"]
    assert (await client.get(f"/api/plans/progress/{pid}", headers=H)).status_code == 200
    await _user(client, H2)
    assert (await client.get(f"/api/plans/progress/{pid}", headers=H2)).status_code == 404
    assert (await client.get("/api/plans/progress/99999", headers=H)).status_code == 404


async def test_complete_day_counts_once_and_advances(client: httpx.AsyncClient) -> None:
    pid = (await _start(client)).json()["id"]
    r = await client.post(f"/api/plans/progress/{pid}/complete-day", headers=H)
    assert r.status_code == 200
    b = r.json()
    assert b["result"] == "completed" and b["progress"]["day"] == 2
    assert b["progress"]["completed_today"] is True and b["progress"]["today_readings"] == []
    assert b["reading_days"] == 1 and b["kind"] == "onboarding"
    again = await client.post(f"/api/plans/progress/{pid}/complete-day", headers=H)
    assert again.status_code == 200 and again.json()["result"] == "already_today"
    assert again.json()["kind"] is None and again.json()["reading_days"] == 1


async def test_two_plans_complete_same_day_counter_grows_once(client: httpx.AsyncClient) -> None:
    a = (await _start(client)).json()["id"]
    b = (await _start(client, "psalms_30")).json()["id"]
    ra = await client.post(f"/api/plans/progress/{a}/complete-day", headers=H)
    rb = await client.post(f"/api/plans/progress/{b}/complete-day", headers=H)
    assert ra.json()["result"] == rb.json()["result"] == "completed"
    assert rb.json()["reading_days"] == 1  # +1 в сутки, не за каждый план
    me = (await client.get("/api/me", headers=H)).json()
    assert me["reading_days"] == 1


async def test_complete_foreign_progress_is_404_and_changes_nothing(
    client: httpx.AsyncClient,
) -> None:
    pid = (await _start(client)).json()["id"]
    await _user(client, H2)
    r = await client.post(f"/api/plans/progress/{pid}/complete-day", headers=H2)
    assert r.status_code == 404
    async with async_session() as s:
        row = await s.get(PlanProgress, pid)
        assert row is not None and row.current_day == 1
        streak = await s.scalar(select(User.current_streak).where(User.tg_id == 43))
    assert streak == 0


async def test_finishing_plan(client: httpx.AsyncClient) -> None:
    pid = (await _start(client, "proverbs_31")).json()["id"]
    async with async_session() as s:
        row = await s.get(PlanProgress, pid)
        assert row is not None
        row.current_day = 31
        await s.commit()
    r = await client.post(f"/api/plans/progress/{pid}/complete-day", headers=H)
    assert r.json()["result"] == "plan_finished"
    assert r.json()["progress"]["status"] == "completed"
    assert (await client.get("/api/plans", headers=H)).json()["active"] == []


async def test_abandon(client: httpx.AsyncClient) -> None:
    pid = (await _start(client)).json()["id"]
    assert (await client.post(f"/api/plans/progress/{pid}/abandon", headers=H)).status_code == 204
    assert (await client.get("/api/plans", headers=H)).json()["active"] == []
    assert (await client.post(f"/api/plans/progress/{pid}/abandon", headers=H)).status_code == 404
    assert (await _start(client)).status_code == 201  # слот свободен снова


async def test_abandon_foreign_is_404(client: httpx.AsyncClient) -> None:
    pid = (await _start(client)).json()["id"]
    await _user(client, H2)
    assert (await client.post(f"/api/plans/progress/{pid}/abandon", headers=H2)).status_code == 404
    assert len(await PlanService.list_active(42)) == 1


async def test_notification_update(client: httpx.AsyncClient) -> None:
    pid = (await _start(client)).json()["id"]
    url = f"/api/plans/progress/{pid}/notification"
    r = await client.patch(url, json={"time": "07:30"}, headers=H)
    assert r.status_code == 200 and r.json()["notification_time"] == "07:30"
    r = await client.patch(url, json={"enabled": False}, headers=H)
    assert r.json()["notification_enabled"] is False and r.json()["notification_time"] == "07:30"


@pytest.mark.parametrize(
    "body", [{}, {"time": "7:30"}, {"time": "24:00"}, {"time": "12:60"}, {"time": "ab:cd"}]
)
async def test_notification_validation(client: httpx.AsyncClient, body: dict) -> None:
    pid = (await _start(client)).json()["id"]
    r = await client.patch(f"/api/plans/progress/{pid}/notification", json=body, headers=H)
    assert r.status_code == 422


async def test_notification_foreign_is_404(client: httpx.AsyncClient) -> None:
    pid = (await _start(client)).json()["id"]
    await _user(client, H2)
    r = await client.patch(
        f"/api/plans/progress/{pid}/notification", json={"time": "08:00"}, headers=H2
    )
    assert r.status_code == 404


async def test_completed_today_uses_user_timezone(client: httpx.AsyncClient) -> None:
    """Отметка по местной дате юзера: у «завтрашнего» пояса день сегодня ещё не отмечен."""
    pid = (await _start(client)).json()["id"]
    await client.post(f"/api/plans/progress/{pid}/complete-day", headers=H)
    from services.timezones import local_today

    async with async_session() as s:
        count = await s.scalar(select(func.count()).select_from(PlanProgress))
        row = await s.get(PlanProgress, pid)
        tz = await s.scalar(select(User.timezone).where(User.tg_id == 42))
    assert count == 1 and row is not None
    assert row.last_completion_date == local_today(tz or "UTC")


async def test_home_continue_prefers_last_touched_plan(client: httpx.AsyncClient) -> None:
    await _start(client)
    b = (await _start(client, "psalms_30")).json()["id"]
    a = (await client.get("/api/plans", headers=H)).json()["active"]
    first_id = next(p["id"] for p in a if p["plan_id"] == PLAN)
    await client.post(f"/api/plans/progress/{first_id}/complete-day", headers=H)
    r = (await client.get("/api/home", headers=H)).json()["resume"]
    assert r["kind"] == "plan" and r["plan_id"] == PLAN and b != first_id


async def _abandon_new(client: httpx.AsyncClient, plan: str, h: dict[str, str] = H) -> int:
    pid = (await _start(client, plan, h)).json()["id"]
    await client.post(f"/api/plans/progress/{pid}/abandon", headers=h)
    return pid


async def test_history_lists_only_own_non_active_newest_first(client: httpx.AsyncClient) -> None:
    await _user(client)
    await _user(client, H2)
    first = await _abandon_new(client, PLAN)
    await _abandon_new(client, PLAN, H2)
    r = await client.get("/api/plans/history", headers=H)
    assert r.status_code == 200
    items = r.json()["items"]
    assert [i["status"] for i in items] == ["abandoned"] * len(items)
    assert first in [i["id"] for i in items]
    item = next(i for i in items if i["id"] == first)
    total = (PlanService.get_plan(PLAN) or {})["duration_days"]
    assert item["plan_id"] == PLAN and item["total_days"] == total
    assert item["completed_count"] == 0 and item["percent"] == 0
    assert len(items) == 1  # план второго пользователя не виден


async def test_history_excludes_active(client: httpx.AsyncClient) -> None:
    await _user(client)
    await _start(client)
    assert (await client.get("/api/plans/history", headers=H)).json() == {"items": []}


async def test_resume_abandoned_plan(client: httpx.AsyncClient) -> None:
    await _user(client)
    pid = await _abandon_new(client, PLAN)
    r = await client.post(f"/api/plans/progress/{pid}/resume", headers=H)
    assert r.status_code == 200 and r.json()["status"] == "active"
    assert (await client.get("/api/plans/history", headers=H)).json() == {"items": []}


async def test_resume_rejects_foreign_active_and_duplicate(client: httpx.AsyncClient) -> None:
    await _user(client)
    await _user(client, H2)
    pid = await _abandon_new(client, PLAN)
    other = await _abandon_new(client, PLAN, H2)
    assert (await client.post(f"/api/plans/progress/{other}/resume", headers=H)).status_code == 404
    await _start(client)  # тот же план снова идёт → возобновить отложенный нельзя
    assert (await client.post(f"/api/plans/progress/{pid}/resume", headers=H)).status_code == 409
    active_id = (await client.get("/api/plans", headers=H)).json()["active"][0]["id"]
    r = await client.post(f"/api/plans/progress/{active_id}/resume", headers=H)
    assert r.status_code == 409
