import asyncio
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select

from database import async_session
from models import ChapterRead, ReadingPosition, User
from services.bible_service import BibleService
from services.timezones import local_today
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")


@pytest.fixture(autouse=True)
def _bible() -> None:
    BibleService.load()


def _body(abbrev: str = "gn", chapter: int = 1, **kw: Any) -> dict[str, Any]:
    return {"translation": "ru_synodal", "abbrev": abbrev, "chapter": chapter, **kw}


async def _read(client: httpx.AsyncClient, **kw: Any) -> httpx.Response:
    return await client.post("/api/bible/read", json=_body(**kw), headers=H)


async def _rows() -> int:
    async with async_session() as s:
        return int(await s.scalar(select(func.count()).select_from(ChapterRead)) or 0)


async def test_first_read_is_onboarding(client: httpx.AsyncClient) -> None:
    r = await _read(client)
    assert r.status_code == 200
    assert r.json() == {
        "reading_days": 1,
        "kind": "onboarding",
        "milestone": None,
        "chapters_read": 1,
    }


async def test_onboarding_repeats_until_explained(client: httpx.AsyncClient) -> None:
    await _read(client)
    r = await _read(client, chapter=2)
    assert r.json() == {
        "reading_days": 1,
        "kind": "onboarding",
        "milestone": None,
        "chapters_read": 2,
    }
    assert (await client.post("/api/me/counter/explained", headers=H)).status_code == 204
    r = await _read(client, chapter=3)
    assert r.json() == {"reading_days": 1, "kind": None, "milestone": None, "chapters_read": 3}


async def test_repeat_same_chapter_counts_once(client: httpx.AsyncClient) -> None:
    for tr in ("ru_synodal", "ru_synodal", "ru_nrt"):
        r = await client.post("/api/bible/read", json=_body(translation=tr), headers=H)
        assert r.status_code == 200
        assert r.json()["chapters_read"] == 1 and r.json()["reading_days"] == 1
    assert await _rows() == 1


async def test_parallel_same_chapter_counts_once(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    responses = await asyncio.gather(_read(client), _read(client))
    assert [r.status_code for r in responses] == [200, 200]
    assert await _rows() == 1
    me = (await client.get("/api/me", headers=H)).json()
    assert me["chapters_read"] == 1 and me["reading_days"] == 1


async def _set_counter(streak: int) -> None:
    async with async_session() as s:
        u = (await s.execute(select(User).where(User.tg_id == 42))).scalar_one()
        u.current_streak = streak
        u.last_activity_date = local_today(u.timezone) - timedelta(days=1)
        u.streak_explained = True
        await s.commit()


async def test_milestone(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await _set_counter(6)
    r = await _read(client)
    assert r.json() == {"reading_days": 7, "kind": "milestone", "milestone": 7, "chapters_read": 1}


async def test_progress_without_milestone(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await _set_counter(7)
    r = await _read(client)
    assert r.json() == {
        "reading_days": 8,
        "kind": "progress",
        "milestone": None,
        "chapters_read": 1,
    }


async def test_reading_position_updated(client: httpx.AsyncClient) -> None:
    await _read(client, chapter=3, verse=5)
    await client.post(
        "/api/bible/read", json=_body("ex", 2, translation="ru_nrt", verse=4), headers=H
    )
    async with async_session() as s:
        pos = (await s.execute(select(ReadingPosition))).scalar_one()
    assert (pos.user_id, pos.abbrev, pos.chapter, pos.verse, pos.translation) == (
        42,
        "ex",
        2,
        4,
        "ru_nrt",
    )


@pytest.mark.parametrize(
    "body",
    [
        _body("xx"),
        _body(chapter=0),
        _body(chapter=51),
        _body(chapter=-1),
        _body(verse=32),
    ],
)
async def test_not_found_stores_nothing(client: httpx.AsyncClient, body: dict[str, Any]) -> None:
    assert (await client.post("/api/bible/read", json=body, headers=H)).status_code == 404
    assert await _rows() == 0
    assert (await client.get("/api/me", headers=H)).json()["reading_days"] == 0


@pytest.mark.parametrize(
    "body",
    [
        _body(verse=0),
        _body(chapter="abc"),
        _body("a" * 11),
        {"translation": "ru_synodal", "abbrev": "gn"},
    ],
)
async def test_malformed_body(client: httpx.AsyncClient, body: dict[str, Any]) -> None:
    assert (await client.post("/api/bible/read", json=body, headers=H)).status_code == 422
    assert await _rows() == 0


async def test_requires_auth(client: httpx.AsyncClient) -> None:
    assert (await client.post("/api/bible/read", json=_body())).status_code == 401
    assert (await client.post("/api/me/counter/explained")).status_code == 401


async def test_me_and_settings_report_chapters_read(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/me", headers=H)).json()["chapters_read"] == 0
    await _read(client)
    await _read(client, chapter=2)
    assert (await client.get("/api/me", headers=H)).json()["chapters_read"] == 2
    r = await client.patch("/api/me/settings", json={"translation": "ru_nrt"}, headers=H)
    assert r.json()["chapters_read"] == 2


async def test_explained_persists(client: httpx.AsyncClient) -> None:
    await client.post("/api/me/counter/explained", headers=H)
    async with async_session() as s:
        assert await s.scalar(select(User.streak_explained).where(User.tg_id == 42)) is True


async def test_unknown_translation_is_422(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/bible/read", json=_body(translation="zz_xx"), headers=H)
    assert r.status_code == 422
