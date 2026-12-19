from datetime import datetime

import httpx
import pytest
from sqlalchemy import func, select

from database import async_session
from models import Bookmark, ChapterRead, ReadingPosition, User
from services.bible_service import BibleService
from services.bookmark_service import BookmarkService
from services.user_service import UserService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")


@pytest.fixture(autouse=True)
def _bible() -> None:
    BibleService.load()


async def test_translations_lists_user_lang_with_foreign_current_first(
    client: httpx.AsyncClient,
) -> None:
    await client.get("/api/me", headers=H)
    await UserService.set_translation(42, "en_kjv")
    r = await client.get("/api/bible/translations", headers=H)
    assert r.status_code == 200
    body = r.json()
    assert body["current"] == "en_kjv"
    codes = [i["code"] for i in body["items"]]
    assert codes[0] == "en_kjv"
    assert set(codes[1:]) == set(BibleService.get_translations_for_lang("ru"))
    assert body["items"][0]["name_key"] == "translation_names.en_kjv"


async def test_translations_current_in_user_lang_not_duplicated(
    client: httpx.AsyncClient,
) -> None:
    r = await client.get("/api/bible/translations", headers=H)
    codes = [i["code"] for i in r.json()["items"]]
    assert len(codes) == len(set(codes))
    assert codes[0] == r.json()["current"]


async def test_books_full_and_dc(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/bible/ru_synodal/books", headers=H)
    items = r.json()["items"]
    assert len(items) == 66
    assert items[0] == {"abbrev": "gn", "name": "Бытие", "testament": "ot", "chapters": 50}
    r = await client.get("/api/bible/uk_turkoniak/books", headers=H)
    assert "dc" in {b["testament"] for b in r.json()["items"]}


async def test_books_ru_desp_matches_service(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/bible/ru_desp/books", headers=H)
    # ОТ подмешивается из fallback при загрузке (см. BibleService.load)
    assert len(r.json()["items"]) == len(BibleService.get_books_for_translation("ru_desp"))


async def test_chapter_basic_and_no_cache_header(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/bible/ru_synodal/gn/1", headers=H)
    assert r.status_code == 200
    assert "max-age" not in r.headers.get("cache-control", "")  # в ответе закладки юзера
    b = r.json()
    assert len(b["verses"]) == 31
    assert b["book_name"] == "Бытие"
    assert b["chapters_in_book"] == 50
    assert b["prev"] is None
    assert b["next"] == {"abbrev": "gn", "chapter": 2}
    assert b["bookmarks"] == {}


async def test_chapter_crosses_book_boundary(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/bible/ru_synodal/gn/50", headers=H)
    assert r.json()["next"] == {"abbrev": "ex", "chapter": 1}
    r = await client.get("/api/bible/ru_synodal/ex/1", headers=H)
    assert r.json()["prev"] == {"abbrev": "gn", "chapter": 50}


async def test_last_chapter_has_no_next(client: httpx.AsyncClient) -> None:
    last = BibleService.get_books_for_translation("ru_synodal")[-1]["abbrev"]
    n = BibleService.get_chapters_count(last, "ru_synodal")
    r = await client.get(f"/api/bible/ru_synodal/{last}/{n}", headers=H)
    assert r.json()["next"] is None
    assert r.json()["prev"] == {"abbrev": last, "chapter": n - 1}


async def test_get_chapter_does_not_write(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)

    async def snapshot() -> tuple[int, int, int]:
        async with async_session() as s:
            reads = await s.scalar(select(func.count()).select_from(ChapterRead))
            pos = await s.scalar(select(func.count()).select_from(ReadingPosition))
            streak = await s.scalar(select(User.current_streak).where(User.tg_id == 42))
        return reads or 0, pos or 0, streak or 0

    before = await snapshot()
    assert (await client.get("/api/bible/ru_synodal/gn/1", headers=H)).status_code == 200
    assert await snapshot() == before


async def test_bookmark_converted_between_translations(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    bm = await BookmarkService.add(42, "ps", 51, 6, translation="ru_synodal")
    assert bm is not None
    ch, v = BibleService.convert_ref("ps", 51, 6, "ru_synodal", "ru_nrt")
    assert (ch, v) != (51, 6)  # иначе тест ничего не проверяет
    r = await client.get(f"/api/bible/ru_nrt/ps/{ch}", headers=H)
    assert r.json()["bookmarks"] == {str(v): bm.id}
    r = await client.get("/api/bible/ru_synodal/ps/51", headers=H)
    assert r.json()["bookmarks"] == {"6": bm.id}


async def test_null_translation_bookmark_not_converted(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    bm = await BookmarkService.add(42, "ps", 51, 6)
    assert bm is not None
    r = await client.get("/api/bible/ru_nrt/ps/51", headers=H)
    assert r.json()["bookmarks"] == {"6": bm.id}


async def test_other_users_bookmark_not_shown(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await BookmarkService.add(99, "gn", 1, 1)
    r = await client.get("/api/bible/ru_synodal/gn/1", headers=H)
    assert r.json()["bookmarks"] == {}


@pytest.mark.parametrize(
    "path",
    [
        "/api/bible/zz_xx/gn/1",
        "/api/bible/ru_synodal/xx/1",
        "/api/bible/ru_synodal/gn/51",
        "/api/bible/ru_synodal/gn/0",
        "/api/bible/zz_xx/books",
    ],
)
async def test_not_found(client: httpx.AsyncClient, path: str) -> None:
    assert (await client.get(path, headers=H)).status_code == 404


async def test_validation_errors(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/bible/ru_synodal/gn/abc", headers=H)).status_code == 422
    assert (
        await client.get("/api/bible/ru_synodal/" + "a" * 11 + "/1", headers=H)
    ).status_code == 422


@pytest.mark.parametrize(
    "path",
    ["/api/bible/translations", "/api/bible/ru_synodal/books", "/api/bible/ru_synodal/gn/1"],
)
async def test_requires_auth(client: httpx.AsyncClient, path: str) -> None:
    assert (await client.get(path)).status_code == 401


async def test_duplicate_bookmarks_on_verse_newest_wins(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    async with async_session() as s:
        old = Bookmark(user_id=42, abbrev="gn", chapter=1, verse=1, created_at=datetime(2020, 1, 1))
        new = Bookmark(user_id=42, abbrev="gn", chapter=1, verse=1, created_at=datetime(2021, 1, 1))
        s.add_all([old, new])
        await s.commit()
        new_id = new.id
    r = await client.get("/api/bible/ru_synodal/gn/1", headers=H)
    assert r.json()["bookmarks"] == {"1": new_id}


async def test_reading_is_not_throttled_but_read_mark_and_search_are(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("services.analytics_service.THROTTLE_MAX_EVENTS", 2)
    for _ in range(6):  # листание глав: чтение не троттлится
        assert (await client.get("/api/bible/ru_synodal/gn/1", headers=H)).status_code == 200
    body = {"translation": "ru_synodal", "abbrev": "gn", "chapter": 1}
    assert (await client.post("/api/bible/read", json=body, headers=H)).status_code == 200
    assert (await client.post("/api/bible/read", json=body, headers=H)).status_code == 200
    assert (await client.post("/api/bible/read", json=body, headers=H)).status_code == 429
    other = auth_header(43, language_code="ru")
    for _ in range(2):
        r = await client.get("/api/bible/search", params={"q": "не"}, headers=other)
        assert r.status_code == 200
    r = await client.get("/api/bible/search", params={"q": "не"}, headers=other)
    assert r.status_code == 429
