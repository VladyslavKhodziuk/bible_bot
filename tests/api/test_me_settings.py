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
