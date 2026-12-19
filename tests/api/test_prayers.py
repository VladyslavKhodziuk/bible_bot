import logging
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from database import async_session
from models import PrayerFavorite, User
from services.alert_service import AlertService
from services.prayer_favorite_service import MAX_PRAYER_FAVORITES
from services.prayer_request_service import MAX_PRAYER_REQUESTS, PrayerRequestService
from services.prayer_service import PrayerService
from services.timezones import local_today
from services.user_service import UserService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")
OTHER = auth_header(99, language_code="ru")


@pytest.fixture(autouse=True)
def _prayers() -> None:
    PrayerService.load()


async def _user(h: dict[str, str], client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/me", headers=h)).status_code == 200


async def _set_user(tg_id: int, **fields: Any) -> None:
    async with async_session() as s:
        u = await s.scalar(select(User).where(User.tg_id == tg_id))
        assert u is not None
        for k, v in fields.items():
            setattr(u, k, v)
        await s.commit()
    UserService.forget(tg_id)


# ── молитва дня и «Аминь» ────────────────────────────────────────────────────


async def test_today_returns_prayer_of_users_local_day(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/prayers/today", headers=H)
    assert r.status_code == 200
    body = r.json()
    assert body["prayer"]["id"] and body["prayer"]["text"]
    assert body["amen_today"] is False
    assert body["prayer_days"] == 0


async def test_today_follows_user_timezone(client: httpx.AsyncClient) -> None:
    east, west = auth_header(1, language_code="ru"), auth_header(2, language_code="ru")
    await _user(east, client)
    await _user(west, client)
    await UserService.set_timezone(1, "Pacific/Kiritimati")  # UTC+14
    await UserService.set_timezone(2, "Pacific/Pago_Pago")  # UTC-11: всегда другая дата
    a = (await client.get("/api/prayers/today", headers=east)).json()
    b = (await client.get("/api/prayers/today", headers=west)).json()
    assert a["date"] != b["date"]
    assert a["prayer"]["id"] != b["prayer"]["id"]


async def test_amen_first_then_same_day(client: httpx.AsyncClient) -> None:
    first = (await client.post("/api/prayers/amen", headers=H)).json()
    assert first == {"count": 1, "same_day": False, "kind": "onboarding", "milestone": None}
    again = (await client.post("/api/prayers/amen", headers=H)).json()
    assert again == {"count": 1, "same_day": True, "kind": None, "milestone": None}
    today = (await client.get("/api/prayers/today", headers=H)).json()
    assert today["amen_today"] is True
    assert today["prayer_days"] == 1


async def test_amen_milestone_and_progress(client: httpx.AsyncClient) -> None:
    await _user(H, client)
    tz = (await UserService.get(42)).timezone  # type: ignore[union-attr]
    yesterday = local_today(tz) - timedelta(days=1)
    await _set_user(42, current_prayer_streak=2, last_prayer_date=yesterday)
    r = (await client.post("/api/prayers/amen", headers=H)).json()
    assert (r["count"], r["kind"], r["milestone"]) == (3, "milestone", 3)
    await _set_user(42, current_prayer_streak=4, last_prayer_date=yesterday)
    r = (await client.post("/api/prayers/amen", headers=H)).json()
    assert (r["count"], r["kind"], r["milestone"]) == (5, "progress", None)


async def test_amen_throttled(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.analytics_service.THROTTLE_MAX_EVENTS", 1)
    assert (await client.post("/api/prayers/amen", headers=H)).status_code == 200
    assert (await client.post("/api/prayers/amen", headers=H)).status_code == 429
    for _ in range(4):  # чтение не троттлится
        assert (await client.get("/api/prayers/today", headers=OTHER)).status_code == 200


# ── случайная, темы ──────────────────────────────────────────────────────────


async def test_random_excludes_current(client: httpx.AsyncClient) -> None:
    cur = (await client.get("/api/prayers/random", headers=H)).json()
    ids = {
        (await client.get("/api/prayers/random", params={"exclude": cur["id"]}, headers=H)).json()[
            "id"
        ]
        for _ in range(8)
    }
    assert cur["id"] not in ids


async def test_topics_and_card(client: httpx.AsyncClient) -> None:
    body = (await client.get("/api/prayers/topics", headers=H)).json()
    assert body["sections"] and body["sections"][0]["name"]
    first = body["sections"][0]["topics"][0]
    card = await client.get(f"/api/prayers/topics/{first['id']}", headers=H)
    assert card.status_code == 200
    assert card.json()["topic"]["id"] == first["id"]
    assert card.json()["prayer"]["text"]
    assert (await client.get("/api/prayers/topics/nope", headers=H)).status_code == 404


async def test_pool_topic_random_other(client: httpx.AsyncClient) -> None:
    pool = next(
        tp["id"]
        for sec in PrayerService.get_sections()
        for tp in sec["topics"]
        if tp.get("kind") == "pool"
    )
    r = (await client.get(f"/api/prayers/topics/{pool}", headers=H)).json()
    assert r["is_pool"] is True
    cur = r["prayer"]["id"]
    seen = {
        (
            await client.get(
                f"/api/prayers/topics/{pool}", params={"random": 1, "exclude": cur}, headers=H
            )
        ).json()["prayer"]["id"]
        for _ in range(6)
    }
    assert cur not in seen


# ── избранное ────────────────────────────────────────────────────────────────


async def test_favorites_add_list_remove(client: httpx.AsyncClient) -> None:
    pid = (await client.get("/api/prayers/today", headers=H)).json()["prayer"]["id"]
    assert (await client.put(f"/api/prayers/favorites/{pid}", headers=H)).status_code == 204
    assert (await client.put(f"/api/prayers/favorites/{pid}", headers=H)).status_code == 204
    favs = (await client.get("/api/prayers/favorites", headers=H)).json()
    assert [i["id"] for i in favs["items"]] == [pid]
    assert favs["max"] == MAX_PRAYER_FAVORITES
    assert (await client.get("/api/prayers/today", headers=H)).json()["prayer"]["is_favorite"]
    assert (await client.delete(f"/api/prayers/favorites/{pid}", headers=H)).status_code == 204
    assert (await client.get("/api/prayers/favorites", headers=H)).json()["items"] == []
    assert (await client.get("/api/prayers/favorites", headers=OTHER)).json()["items"] == []


async def test_favorites_unknown_404_and_limit_409(client: httpx.AsyncClient) -> None:
    assert (await client.put("/api/prayers/favorites/nope", headers=H)).status_code == 404
    await _user(H, client)
    async with async_session() as s:
        s.add_all(
            PrayerFavorite(user_id=42, prayer_id=f"x{i}") for i in range(MAX_PRAYER_FAVORITES)
        )
        await s.commit()
    pid = (await client.get("/api/prayers/today", headers=H)).json()["prayer"]["id"]
    r = await client.put(f"/api/prayers/favorites/{pid}", headers=H)
    assert r.status_code == 409
    assert r.json()["error"] == "limit_exceeded"


# ── мои просьбы ──────────────────────────────────────────────────────────────


async def _create(client: httpx.AsyncClient, h: dict[str, str] = H, **kw: Any) -> httpx.Response:
    return await client.post("/api/prayers/requests", json={"title": "За семью", **kw}, headers=h)


async def test_request_crud(client: httpx.AsyncClient) -> None:
    r = await _create(client, text="  подробности  ", tag="family")
    assert r.status_code == 201
    body = r.json()
    assert (body["title"], body["text"], body["tag"], body["answered_at"]) == (
        "За семью",
        "подробности",
        "family",
        None,
    )
    rid = body["id"]
    listing = (await client.get("/api/prayers/requests", headers=H)).json()
    assert (listing["total"], listing["max"]) == (1, MAX_PRAYER_REQUESTS)
    p = await client.patch(
        f"/api/prayers/requests/{rid}", json={"answered": True, "tag": None}, headers=H
    )
    assert p.json()["answered_at"] is not None
    assert p.json()["tag"] is None
    assert p.json()["title"] == "За семью"  # не переданное не трогаем
    assert p.json()["text"] == "подробности"
    back = await client.patch(f"/api/prayers/requests/{rid}", json={"answered": False}, headers=H)
    assert back.json()["answered_at"] is None
    assert (await client.delete(f"/api/prayers/requests/{rid}", headers=H)).status_code == 204
    assert (await client.get("/api/prayers/requests", headers=H)).json()["items"] == []


async def test_request_validation(client: httpx.AsyncClient) -> None:
    assert (await _create(client, title="   ")).status_code == 422
    assert (await _create(client, title="x" * 121)).status_code == 422
    assert (await _create(client, text="x" * 1001)).status_code == 422
    assert (await _create(client, tag="other")).status_code == 422
    assert (await _create(client, text="   ")).json()["text"] is None
    rid = (await _create(client)).json()["id"]
    r = await client.patch(f"/api/prayers/requests/{rid}", json={"title": None}, headers=H)
    assert r.status_code == 422


async def test_foreign_request_is_404(client: httpx.AsyncClient) -> None:
    rid = (await _create(client)).json()["id"]
    assert (await client.get("/api/prayers/requests", headers=OTHER)).json()["items"] == []
    r = await client.patch(f"/api/prayers/requests/{rid}", json={"title": "hack"}, headers=OTHER)
    assert r.status_code == 404
    assert (await client.delete(f"/api/prayers/requests/{rid}", headers=OTHER)).status_code == 404
    assert (await client.patch("/api/prayers/requests/9999", json={}, headers=H)).status_code == 404


async def test_request_limit_409(client: httpx.AsyncClient) -> None:
    for _ in range(MAX_PRAYER_REQUESTS):
        await PrayerRequestService.create(42, "t", None, None)
    r = await _create(client)
    assert r.status_code == 409
    assert r.json()["error"] == "limit_exceeded"


async def test_request_writes_throttled_reads_not(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("services.analytics_service.THROTTLE_MAX_EVENTS", 1)
    assert (await _create(client)).status_code == 201
    assert (await _create(client)).status_code == 429
    for _ in range(4):
        assert (await client.get("/api/prayers/requests", headers=H)).status_code == 200


async def test_request_text_not_in_logs_or_alerts(
    client: httpx.AsyncClient,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alerts: list[str] = []

    async def fake(key: str, title: str, detail: str) -> None:
        alerts.append(f"{key} {title} {detail}")

    monkeypatch.setattr(AlertService, "alert_error", fake)
    caplog.set_level(logging.INFO)
    assert (await _create(client, title="SECRET-TITLE", text="SECRET-BODY")).status_code == 201

    async def boom(*_: object, **__: object) -> None:
        raise RuntimeError("db down")

    monkeypatch.setattr(PrayerRequestService, "create", boom)
    r = await _create(client, title="SECRET-TITLE", text="SECRET-BODY")
    assert r.status_code == 500
    assert "SECRET" not in caplog.text
    assert alerts and all("SECRET" not in a for a in alerts)
