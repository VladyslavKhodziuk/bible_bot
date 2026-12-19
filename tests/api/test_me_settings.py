import httpx

from services.user_service import UserService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")


async def test_patch_settings_changes_translation(client: httpx.AsyncClient) -> None:
    r = await client.patch("/api/me/settings", json={"translation": "ru_nrt"}, headers=H)
    assert r.status_code == 200
    assert r.json()["translation"] == "ru_nrt"
    user = await UserService.get(42)
    assert user is not None and user.translation == "ru_nrt"
    assert (await client.get("/api/me", headers=H)).json()["translation"] == "ru_nrt"


async def test_patch_settings_unknown_translation(client: httpx.AsyncClient) -> None:
    r = await client.patch("/api/me/settings", json={"translation": "zz_xx"}, headers=H)
    assert r.status_code == 422


async def test_patch_settings_bad_body(client: httpx.AsyncClient) -> None:
    assert (await client.patch("/api/me/settings", json={}, headers=H)).status_code == 422


async def test_patch_settings_requires_auth(client: httpx.AsyncClient) -> None:
    r = await client.patch("/api/me/settings", json={"translation": "ru_nrt"})
    assert r.status_code == 401


async def test_patch_settings_lang_switches_translation(client: httpx.AsyncClient) -> None:
    r = await client.patch("/api/me/settings", json={"lang": "en"}, headers=H)
    assert r.status_code == 200
    body = r.json()
    assert body["lang"] == "en" and body["translation"] != "ru_synodal"


async def test_patch_settings_lang_then_translation(client: httpx.AsyncClient) -> None:
    r = await client.patch(
        "/api/me/settings", json={"lang": "en", "translation": "ru_nrt"}, headers=H
    )
    assert r.json()["lang"] == "en" and r.json()["translation"] == "ru_nrt"


async def test_patch_settings_timezone(client: httpx.AsyncClient) -> None:
    r = await client.patch("/api/me/settings", json={"timezone": "Asia/Tokyo"}, headers=H)
    assert r.status_code == 200 and r.json()["timezone"] == "Asia/Tokyo"
    user = await UserService.get(42)
    assert user is not None and user.timezone == "Asia/Tokyo"


async def test_patch_settings_bad_values(client: httpx.AsyncClient) -> None:
    for body in ({"timezone": "Mars/Base"}, {"lang": "xx"}):
        assert (await client.patch("/api/me/settings", json=body, headers=H)).status_code == 422


async def test_patch_notifications(client: httpx.AsyncClient) -> None:
    body = {
        "verse": {"enabled": True, "time": "07:45"},
        "prayer": {"enabled": False, "time": "21:05"},
    }
    r = await client.patch("/api/me/notifications", json=body, headers=H)
    assert r.status_code == 200
    me = r.json()
    assert me["notifications_enabled"] is True and me["notification_time"] == "07:45"
    assert me["prayer_notifications_enabled"] is False and me["prayer_notification_time"] == "21:05"
    user = await UserService.get(42)
    assert user is not None and user.notification_time == "07:45"


async def test_patch_notifications_bad_input(client: httpx.AsyncClient) -> None:
    for body in ({}, {"verse": {}}, {"verse": {"time": "25:00"}}, {"prayer": {"time": "9:00"}}):
        r = await client.patch("/api/me/notifications", json=body, headers=H)
        assert r.status_code == 422, body


async def test_timezones_list_includes_unlisted_current(client: httpx.AsyncClient) -> None:
    await client.patch("/api/me/settings", json={"timezone": "Asia/Tokyo"}, headers=H)
    r = await client.get("/api/me/timezones", headers=H)
    data = r.json()
    assert data["current"] == "Asia/Tokyo"
    assert data["items"][0]["name"] == "Asia/Tokyo" and "UTC+09:00" in data["items"][0]["label"]
    assert any(i["name"] == "Europe/Kyiv" for i in data["items"])
