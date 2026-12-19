import asyncio
import threading
import time
from typing import Any

import httpx
import pytest

from services.bible_service import BibleService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")


@pytest.fixture(autouse=True)
def _bible() -> None:
    BibleService.load()


async def _get(client: httpx.AsyncClient, **params: Any) -> httpx.Response:
    return await client.get("/api/bible/search", params=params, headers=H)


async def test_search_match_position(client: httpx.AsyncClient) -> None:
    r = await _get(client, q=" Любовь ", translation="ru_synodal")
    body = r.json()
    assert r.status_code == 200 and body["total"] > 0
    for it in body["items"]:
        s, n = it["match_start"], it["match_len"]
        assert it["text"][s : s + n].lower() == "любовь"
    assert body["items"][0]["book_name"]


async def test_search_defaults_to_user_translation(client: httpx.AsyncClient) -> None:
    r = await _get(client, q="любовь")
    assert r.status_code == 200 and r.json()["total"] > 0


@pytest.mark.parametrize("q", ["и", " и ", "x" * 101, ""])
async def test_search_q_length_422(client: httpx.AsyncClient, q: str) -> None:
    assert (await _get(client, q=q, translation="ru_synodal")).status_code == 422


async def test_search_limit_truncated(client: httpx.AsyncClient) -> None:
    body = (await _get(client, q="не", translation="ru_synodal")).json()
    assert body["total"] == 200 and body["truncated"] is True


async def test_search_testament_ot(client: httpx.AsyncClient) -> None:
    body = (await _get(client, q="не", translation="ru_synodal", testament="ot")).json()
    assert body["total"] == 200 and body["truncated"]
    ot = {
        b["abbrev"]
        for b in BibleService.get_books_for_translation("ru_synodal")
        if b["testament"] == "ot"
    }
    assert {i["abbrev"] for i in body["items"]} <= ot


async def test_search_bad_testament_422(client: httpx.AsyncClient) -> None:
    assert (await _get(client, q="не", testament="dc")).status_code == 422


async def test_search_ru_desp_ot_is_not_error(client: httpx.AsyncClient) -> None:
    r = await _get(client, q="любовь", translation="ru_desp", testament="ot")
    assert r.status_code == 200
    assert r.json()["truncated"] is False


async def test_search_unknown_translation_404(client: httpx.AsyncClient) -> None:
    assert (await _get(client, q="любовь", translation="nope")).status_code == 404


async def test_search_requires_auth(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/bible/search", params={"q": "любовь"})).status_code == 401


async def test_search_does_not_block_loop(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    threads: list[threading.Thread] = []

    def slow(*_: Any, **__: Any) -> list[dict[str, Any]]:
        threads.append(threading.current_thread())
        time.sleep(0.3)
        return []

    monkeypatch.setattr(BibleService, "search", slow)
    slow_req = asyncio.create_task(_get(client, q="любовь", translation="ru_synodal"))
    await asyncio.sleep(0.05)
    t = time.perf_counter()
    r = await client.get("/api/health")
    assert r.status_code == 200 and time.perf_counter() - t < 0.2
    assert (await slow_req).json()["total"] == 0
    # на цикле поиск выполнился бы в главном потоке
    assert threads and threads[0] is not threading.main_thread()
