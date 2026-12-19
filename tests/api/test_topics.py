import httpx
import pytest

from services.bible_service import BibleService
from services.topic_service import TopicService
from services.user_service import UserService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")


@pytest.fixture(autouse=True)
def _data() -> None:
    BibleService.load()
    TopicService.load()


async def test_topics_list_in_user_lang(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/topics", headers=H)
    assert r.status_code == 200
    assert r.json() == TopicService.get_topics("ru") and len(r.json()) == 12


async def test_topic_detail_matches_service_for_ru_nrt(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await UserService.set_translation(42, "ru_nrt")
    r = await client.get("/api/topics/anxiety", headers=H)
    assert r.status_code == 200
    body = r.json()
    expected = TopicService.get_topic("anxiety", "ru", "ru_nrt")
    assert expected is not None
    assert body["intro"] == expected["intro"] and body["name"] == expected["name"]
    got = [{k: v[k] for k in ("abbrev", "chapter", "verse", "text")} for v in body["verses"]]
    assert got == expected["verses"]
    assert all(v["book_name"] for v in body["verses"])


async def test_topic_unknown_404(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/topics/nope", headers=H)).status_code == 404


async def test_topics_require_auth(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/topics")).status_code == 401
    assert (await client.get("/api/topics/anxiety")).status_code == 401
