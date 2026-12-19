import httpx
import pytest
from sqlalchemy import func, select

from database import async_session
from models import ChapterRead, ReadingPosition, User
from services.bible_service import BibleService
from services.bookmark_service import BookmarkService
from services.plan_service import PlanService
from services.reading_service import ReadingService
from services.user_service import UserService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")


@pytest.fixture(autouse=True)
def _data() -> None:
    BibleService.load()
    PlanService.load()


async def _home(client: httpx.AsyncClient, h: dict[str, str] = H) -> dict:
    r = await client.get("/api/home", headers=h)
    assert r.status_code == 200
    return r.json()


async def test_requires_auth(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/home")).status_code == 401


async def test_verse_is_verse_of_day_in_user_translation(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await UserService.set_translation(42, "en_kjv")
    v = (await _home(client))["verse"]
    exp = BibleService.get_verse_of_day("en_kjv")
    assert exp is not None
    assert (v["abbrev"], v["chapter"], v["verse"], v["text"]) == (
        exp["abbrev"],
        exp["chapter"],
        exp["verse"],
        exp["text"],
    )
    assert v["translation"] == "en_kjv"
    assert v["book_name"] == BibleService.get_book_name(exp["abbrev"], "ru")
    assert v["bookmark_id"] is None


async def test_verse_bookmark_id_only_same_translation(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    tr = (await _home(client))["verse"]["translation"]
    v = (await _home(client))["verse"]
    other = "en_kjv" if tr != "en_kjv" else "ru_synodal"
    await BookmarkService.add(42, v["abbrev"], v["chapter"], v["verse"], translation=other)
    assert (await _home(client))["verse"]["bookmark_id"] is None
    bm = await BookmarkService.add(42, v["abbrev"], v["chapter"], v["verse"], translation=tr)
    assert bm is not None
    assert (await _home(client))["verse"]["bookmark_id"] == bm.id


async def test_wisdom_reflection_in_user_lang(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    w = (await _home(client))["wisdom"]
    exp = BibleService.get_wisdom_of_day((await _home(client))["verse"]["translation"], "ru")
    assert exp is not None and w is not None
    assert w["reflection"] == exp["reflection"] and w["theme"] == exp["theme"]
    assert w["text"] == exp["text"]


async def test_resume_none_for_new_user(client: httpx.AsyncClient) -> None:
    assert (await _home(client))["resume"] is None


async def test_resume_from_position(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await ReadingService.mark_opened(42, "en_kjv", "ps", 23, verse=4)
    r = (await _home(client))["resume"]
    assert r == {
        "kind": "position",
        "abbrev": "ps",
        "book_name": BibleService.get_book_name("ps", "ru"),
        "chapter": 23,
        "verse": 4,
        "translation": "en_kjv",
    }


async def test_active_plan_beats_position(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await ReadingService.mark_opened(42, "ru_synodal", "ps", 23)
    plan = PlanService.get_all_plans()[0]
    await PlanService.activate(42, plan["id"])
    first = PlanService.get_day_readings(plan["id"], 1)[0]
    r = (await _home(client))["resume"]
    assert r["kind"] == "plan" and r["plan_id"] == plan["id"]
    assert (r["abbrev"], r["chapter"]) == (first["abbrev"], first["chapter"])
    assert r["day"] == 1 and r["total_days"] == plan["duration_days"]
    assert r["plan_name"] == PlanService.get_plan_name(plan["id"], "ru")
    assert r["percent"] == 0


async def test_home_does_not_write(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)

    async def snap() -> tuple[int, int, int]:
        async with async_session() as s:
            reads = await s.scalar(select(func.count()).select_from(ChapterRead))
            pos = await s.scalar(select(func.count()).select_from(ReadingPosition))
            streak = await s.scalar(select(User.current_streak).where(User.tg_id == 42))
        return reads or 0, pos or 0, streak or 0

    before = await snap()
    await _home(client)
    assert await snap() == before


async def test_other_users_data_not_shown(client: httpx.AsyncClient) -> None:
    await client.get("/api/me", headers=H)
    await client.get("/api/me", headers=auth_header(99))
    await ReadingService.mark_opened(99, "ru_synodal", "gn", 1)
    assert (await _home(client))["resume"] is None
