from typing import Any

import httpx
import pytest
from sqlalchemy import func, select

from database import async_session
from models import Bookmark
from services.bible_service import BibleService
from services.bookmark_service import MAX_BOOKMARKS
from services.user_service import UserService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")
OTHER = auth_header(99, language_code="ru")


@pytest.fixture(autouse=True)
def _bible() -> None:
    BibleService.load()


def _body(**kw: Any) -> dict[str, Any]:
    return {"translation": "ru_synodal", "abbrev": "jo", "chapter": 3, "verse": 16, **kw}


async def _post(client: httpx.AsyncClient, h: dict[str, str] = H, **kw: Any) -> httpx.Response:
    return await client.post("/api/bookmarks", json=_body(**kw), headers=h)


async def _rows(user_id: int = 42) -> int:
    async with async_session() as s:
        q = select(func.count()).select_from(Bookmark).where(Bookmark.user_id == user_id)
        return int(await s.scalar(q) or 0)


async def _insert(user_id: int, n: int, **kw: Any) -> None:
    async with async_session() as s:
        s.add_all(
            Bookmark(user_id=user_id, abbrev="gn", chapter=1, verse=i + 1, **kw) for i in range(n)
        )
        await s.commit()


async def test_crud_roundtrip(client: httpx.AsyncClient) -> None:
    r = await _post(client, note="люблю")
    assert r.status_code == 201
    bm = r.json()
    assert bm["abbrev"] == "jo" and bm["chapter"] == 3 and bm["verse"] == 16
    assert bm["translation"] == "ru_synodal" and bm["note"] == "люблю"
    assert bm["book_name"] == BibleService.get_book_name("jo", "ru")
    assert bm["text"] == BibleService.get_verse("jo", 3, 16, "ru_synodal")
    assert bm["created_at"]

    r = await client.get("/api/bookmarks", headers=H)
    assert r.status_code == 200
    assert r.json() == {"items": [bm], "total": 1, "max": MAX_BOOKMARKS}

    r = await client.patch(f"/api/bookmarks/{bm['id']}", json={"note": "новая"}, headers=H)
    assert r.status_code == 200 and r.json() == {**bm, "note": "новая"}
    r = await client.patch(f"/api/bookmarks/{bm['id']}", json={"note": None}, headers=H)
    assert r.json()["note"] is None

    r = await client.delete(f"/api/bookmarks/{bm['id']}", headers=H)
    assert r.status_code == 204 and r.content == b""
    assert (await client.get("/api/bookmarks", headers=H)).json()["items"] == []


async def test_list_newest_first(client: httpx.AsyncClient) -> None:
    first = (await _post(client, verse=16)).json()
    second = (await _post(client, verse=17)).json()
    items = (await client.get("/api/bookmarks", headers=H)).json()["items"]
    assert [i["id"] for i in items] == [second["id"], first["id"]]


async def test_duplicate_returns_existing(client: httpx.AsyncClient) -> None:
    first = await _post(client, note="a")
    again = await _post(client, note="b")
    assert again.status_code == 200
    assert again.json() == first.json()
    assert await _rows() == 1


async def test_same_verse_in_other_translation_is_not_duplicate(
    client: httpx.AsyncClient,
) -> None:
    await _post(client)
    other = await _post(client, translation="en_kjv")
    assert other.status_code == 201
    assert await _rows() == 2
    assert (await _post(client, translation="en_kjv")).status_code == 200
    assert await _rows() == 2


async def test_limit_exceeded(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await _insert(42, MAX_BOOKMARKS)
    r = await _post(client)
    assert r.status_code == 409
    assert r.json() == {"error": "limit_exceeded", "detail": "200"}
    assert await _rows() == MAX_BOOKMARKS
    # дубль на лимите — не ошибка
    assert (await _post(client, abbrev="gn", chapter=1, verse=1)).status_code == 200


@pytest.mark.parametrize(
    "kw",
    [
        {"note": "x" * 501},
        {"translation": "xx_fake"},
        {"verse": 0},
        {"chapter": "a"},
    ],
)
async def test_bad_input_422(client: httpx.AsyncClient, kw: dict[str, Any]) -> None:
    r = await _post(client, **kw)
    assert r.status_code == 422
    assert await _rows() == 0


@pytest.mark.parametrize(
    "kw",
    [
        {"abbrev": "gn", "chapter": 1, "verse": 999},
        {"abbrev": "gn", "chapter": 999, "verse": 1},
        {"abbrev": "zzz", "chapter": 1, "verse": 1},
        {"abbrev": "gn", "chapter": 0, "verse": 1},
    ],
)
async def test_missing_verse_404(client: httpx.AsyncClient, kw: dict[str, Any]) -> None:
    r = await _post(client, **kw)
    assert r.status_code == 404
    assert await _rows() == 0


async def test_note_500_ok_501_422_on_patch(client: httpx.AsyncClient) -> None:
    bm = (await _post(client, note="x" * 500)).json()
    assert bm["note"] == "x" * 500
    r = await client.patch(f"/api/bookmarks/{bm['id']}", json={"note": "y" * 501}, headers=H)
    assert r.status_code == 422
    items = (await client.get("/api/bookmarks", headers=H)).json()["items"]
    assert items[0]["note"] == "x" * 500


async def test_foreign_bookmark_isolated(client: httpx.AsyncClient) -> None:
    bm = (await _post(client, note="моё")).json()
    assert (await client.get("/api/bookmarks", headers=OTHER)).json()["items"] == []
    r = await client.patch(f"/api/bookmarks/{bm['id']}", json={"note": "чужое"}, headers=OTHER)
    assert r.status_code == 404 and r.json() == {"error": "not_found"}
    r = await client.delete(f"/api/bookmarks/{bm['id']}", headers=OTHER)
    assert r.status_code == 404
    assert (await client.get("/api/bookmarks", headers=H)).json()["items"] == [bm]


async def test_nonexistent_id_404(client: httpx.AsyncClient) -> None:
    assert (
        await client.patch("/api/bookmarks/9999", json={"note": None}, headers=H)
    ).status_code == 404
    assert (await client.delete("/api/bookmarks/9999", headers=H)).status_code == 404


async def test_shown_in_current_translation(client: httpx.AsyncClient) -> None:
    bm = (await _post(client, abbrev="ps", chapter=51, verse=6)).json()
    await UserService.set_translation(42, "ru_nrt")
    ch, v = BibleService.convert_ref("ps", 51, 6, "ru_synodal", "ru_nrt")
    assert (ch, v) != (51, 6)  # иначе тест ничего не проверяет
    item = (await client.get("/api/bookmarks", headers=H)).json()["items"][0]
    assert item["id"] == bm["id"] and item["translation"] == "ru_synodal"
    assert (item["chapter"], item["verse"]) == (ch, v)
    assert item["text"] == BibleService.get_verse("ps", ch, v, "ru_nrt")


async def test_legacy_null_translation_not_converted(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await UserService.set_translation(42, "ru_nrt")
    async with async_session() as s:
        s.add(Bookmark(user_id=42, abbrev="ps", chapter=51, verse=6))
        await s.commit()
    item = (await client.get("/api/bookmarks", headers=H)).json()["items"][0]
    assert item["translation"] is None
    assert (item["chapter"], item["verse"]) == (51, 6)
    assert item["text"] == BibleService.get_verse("ps", 51, 6, "ru_nrt")


async def test_text_none_when_verse_missing_in_current(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    async with async_session() as s:
        s.add(Bookmark(user_id=42, abbrev="gn", chapter=1, verse=999))
        await s.commit()
    assert (await client.get("/api/bookmarks", headers=H)).json()["items"][0]["text"] is None


async def test_patch_without_note_422(client: httpx.AsyncClient) -> None:
    bm = (await _post(client, note="моё")).json()
    assert (await client.patch(f"/api/bookmarks/{bm['id']}", json={}, headers=H)).status_code == 422
