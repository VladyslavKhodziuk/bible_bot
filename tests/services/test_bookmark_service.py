from sqlalchemy import insert

from database import async_session
from models import Bookmark
from services.bookmark_service import MAX_BOOKMARKS, BookmarkService
from services.user_service import UserService

TG = 555
OTHER = 556


async def _user(tg_id: int = TG) -> None:
    await UserService.get_or_create(tg_id, username="u", first_name="Ann", language_code="ru")


def test_max_bookmarks_is_200() -> None:
    assert MAX_BOOKMARKS == 200


async def test_add_stores_translation() -> None:
    await _user()
    bm = await BookmarkService.add(TG, "ps", 23, 1, translation="ru_nrt")
    assert bm is not None
    assert bm.translation == "ru_nrt"
    stored = await BookmarkService.get_by_id(TG, bm.id)
    assert stored is not None and stored.translation == "ru_nrt"


async def test_add_without_translation_is_null() -> None:
    await _user()
    bm = await BookmarkService.add(TG, "jn", 3, 16)
    assert bm is not None
    assert bm.translation is None


async def test_add_duplicate_is_same_verse_same_translation() -> None:
    await _user()
    first = await BookmarkService.add(TG, "jn", 3, 16, translation="en_kjv")
    again = await BookmarkService.add(TG, "jn", 3, 16, translation="en_kjv")
    other = await BookmarkService.add(TG, "jn", 3, 16, translation="ru_synodal")
    bot = await BookmarkService.add(TG, "jn", 3, 16)  # бот: любой перевод = дубль
    assert first is not None and again is not None and other is not None and bot is not None
    assert again.id == first.id
    assert other.id != first.id and other.translation == "ru_synodal"
    assert bot.id == first.id
    assert await BookmarkService.count_for_user(TG) == 2


async def test_bot_bookmark_without_translation_matches_any() -> None:
    await _user()
    bot = await BookmarkService.add(TG, "jn", 3, 16)
    app = await BookmarkService.add(TG, "jn", 3, 16, translation="en_kjv")
    assert bot is not None and app is not None and app.id == bot.id
    assert await BookmarkService.count_for_user(TG) == 1


async def test_limit_200() -> None:
    await _user()
    # 199 строк напрямую — быстрее, чем 199 раз add().
    async with async_session() as s:
        await s.execute(
            insert(Bookmark),
            [{"user_id": TG, "abbrev": "ps", "chapter": 119, "verse": v} for v in range(1, 200)],
        )
        await s.commit()
    assert await BookmarkService.add(TG, "ps", 119, 200) is not None  # 200-я проходит
    assert await BookmarkService.count_for_user(TG) == 200
    assert await BookmarkService.add(TG, "ps", 119, 201) is None  # 201-я — нет
    assert await BookmarkService.count_for_user(TG) == 200


async def test_update_note_own_and_foreign() -> None:
    await _user()
    await _user(OTHER)
    bm = await BookmarkService.add(TG, "jn", 3, 16)
    assert bm is not None

    updated = await BookmarkService.update_note(TG, bm.id, "мой стих")
    assert updated is not None and updated.note == "мой стих"

    assert await BookmarkService.update_note(OTHER, bm.id, "чужая") is None
    assert await BookmarkService.update_note(TG, bm.id + 999, "нет такой") is None
    stored = await BookmarkService.get_by_id(TG, bm.id)
    assert stored is not None and stored.note == "мой стих"

    cleared = await BookmarkService.update_note(TG, bm.id, None)
    assert cleared is not None and cleared.note is None


async def test_list_remove_and_is_bookmarked() -> None:
    await _user()
    a = await BookmarkService.add(TG, "jn", 3, 16)
    b = await BookmarkService.add(TG, "ps", 23, 1)
    assert a is not None and b is not None
    assert await BookmarkService.is_bookmarked(TG, "jn", 3, 16)
    assert len(await BookmarkService.list_for_user(TG, limit=10)) == 2
    assert await BookmarkService.remove(TG, "jn", 3, 16)
    assert not await BookmarkService.is_bookmarked(TG, "jn", 3, 16)
    assert not await BookmarkService.remove_by_id(OTHER, b.id)
    assert await BookmarkService.remove_by_id(TG, b.id)
    assert await BookmarkService.count_for_user(TG) == 0


async def test_get_tolerates_duplicate_rows() -> None:
    await _user()
    async with async_session() as s:
        await s.execute(
            insert(Bookmark), [{"user_id": TG, "abbrev": "jn", "chapter": 3, "verse": 16}] * 2
        )
        await s.commit()
    bm = await BookmarkService.get(TG, "jn", 3, 16)
    assert bm is not None and bm.id == 1
