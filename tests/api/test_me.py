import httpx
from sqlalchemy import select

from database import async_session
from models import User
from services.bible_service import BibleService
from services.timezones import resolve_user_timezone
from services.user_service import UserService
from tests.helpers.init_data import auth_header


async def test_me_creates_user_on_first_open(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/me", headers=auth_header(77, first_name="Olya", language_code="ru"))
    assert r.status_code == 200
    body = r.json()
    assert body["tg_id"] == 77
    assert body["first_name"] == "Olya"
    assert body["lang"] == "ru"
    assert body["reading_days"] == 0
    assert body["prayer_days"] == 0
    created = await UserService.get(77)
    assert created is not None
    assert body["timezone"] == created.timezone == resolve_user_timezone("ru")
    assert body["translation"] == created.translation == BibleService.get_translation_for_lang("ru")


async def test_me_returns_existing_user_settings(client: httpx.AsyncClient) -> None:
    await UserService.create(
        tg_id=78, username=None, first_name="Old", lang="es", timezone="Europe/Madrid"
    )
    async with async_session() as s:
        u = (await s.execute(select(User).where(User.tg_id == 78))).scalar_one_or_none()
        assert u is not None
        u.translation = "en_kjv"
        u.current_streak = 5
        u.current_prayer_streak = 2
        await s.commit()
    UserService.forget(78)
    r = await client.get("/api/me", headers=auth_header(78, first_name="New", language_code="ru"))
    assert r.json() == {
        "tg_id": 78,
        "first_name": "Old",
        "lang": "es",
        "translation": "en_kjv",
        "timezone": "Europe/Madrid",
        "reading_days": 5,
        "prayer_days": 2,
    }


async def test_me_unknown_stored_lang_falls_back_to_default(client: httpx.AsyncClient) -> None:
    await UserService.create(tg_id=79, username=None, first_name="X", lang="de", timezone="UTC")
    r = await client.get("/api/me", headers=auth_header(79))
    assert r.status_code == 200
    assert r.json()["lang"] == "uk"


async def test_me_requires_auth(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/me")
    assert r.status_code == 401
