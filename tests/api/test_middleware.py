import httpx
import pytest

from api.middleware import api_category
from services.alert_service import AlertService
from services.analytics_service import AnalyticsService
from services.user_service import UserService
from tests.helpers.init_data import auth_header


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, str]]:
    calls: list[tuple[str, str, str]] = []

    async def fake(key: str, title: str, detail: str) -> None:
        calls.append((key, title, detail))

    monkeypatch.setattr(AlertService, "alert_error", fake)
    return calls


def test_api_category() -> None:
    assert api_category("/api/bible/x/1") == "api:bible"
    assert api_category("/api/me") == "api:me"
    assert api_category("/api/health") is None
    assert api_category("/api/i18n/ru") is None
    assert api_category("/other") is None


async def test_success_records_api_category(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/me", headers=auth_header(5))
    assert r.status_code == 200
    assert AnalyticsService._by_category["api:me"] == 1
    assert AnalyticsService._by_kind["api"] == 1
    assert 5 in AnalyticsService._active


async def test_health_and_i18n_not_counted(client: httpx.AsyncClient) -> None:
    await client.get("/api/health")
    await client.get("/api/i18n/ru")
    assert not AnalyticsService._by_category
    assert not AnalyticsService._by_kind


async def test_unauthorized_not_counted(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/me")
    assert r.status_code == 401
    assert not AnalyticsService._by_category


async def test_throttle_returns_429(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("services.analytics_service.THROTTLE_MAX_EVENTS", 2)
    h = auth_header(6)
    body = {"translation": "ru_synodal"}
    for _ in range(6):  # чтение /me и закладок не троттлится
        assert (await client.get("/api/me", headers=h)).status_code == 200
        assert (await client.get("/api/bookmarks", headers=h)).status_code == 200
    assert (await client.patch("/api/me/settings", json=body, headers=h)).status_code == 200
    assert (await client.patch("/api/me/settings", json=body, headers=h)).status_code == 200
    r = await client.patch("/api/me/settings", json=body, headers=h)
    assert r.status_code == 429
    assert r.json() == {"error": "throttled"}
    assert AnalyticsService._by_kind["throttled"] == 1
    # запись закладки делит тот же лимит
    r = await client.post("/api/bookmarks", json={}, headers=h)
    assert r.status_code == 429
    # другой пользователь не затронут
    assert (await client.get("/api/me", headers=auth_header(7))).status_code == 200


async def test_internal_error_alerts_once(
    client: httpx.AsyncClient,
    alerts: list[tuple[str, str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def boom(*_: object, **__: object) -> None:
        raise RuntimeError("secret body text")

    monkeypatch.setattr(UserService, "get_or_create", boom)
    r = await client.get("/api/me?q=private", headers=auth_header(8))
    assert r.status_code == 500
    assert r.json() == {"error": "internal"}
    assert len(alerts) == 1
    key, _, detail = alerts[0]
    assert key == "api_error:api:me"
    assert "RuntimeError" in detail and "/api/me" in detail and "tg_id=8" in detail
    assert "private" not in detail and "secret" not in detail and "tma" not in detail
    assert AnalyticsService._by_kind["error"] == 1
    assert AnalyticsService._by_kind["api"] == 0


async def test_alert_failure_does_not_mask_response(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def bad_alert(*_: object, **__: object) -> None:
        raise OSError("telegram down")

    async def boom(*_: object, **__: object) -> None:
        raise RuntimeError("x")

    monkeypatch.setattr(AlertService, "alert_error", bad_alert)
    monkeypatch.setattr(UserService, "get_or_create", boom)
    r = await client.get("/api/me", headers=auth_header(9))
    assert r.status_code == 500
    assert r.json() == {"error": "internal"}
