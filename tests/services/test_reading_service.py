import asyncio

from sqlalchemy import func, select

from database import async_session
from models import ChapterRead, ReadingPosition
from services.reading_service import ReadingService
from services.user_service import UserService

TG = 777


async def _user(tg_id: int = TG) -> None:
    await UserService.get_or_create(tg_id, username="u", first_name="Ann", language_code="ru")


async def _count(model: type, tg_id: int = TG) -> int:
    async with async_session() as s:
        n = await s.scalar(select(func.count()).select_from(model).where(model.user_id == tg_id))  # type: ignore[attr-defined]
    return int(n or 0)


async def test_mark_opened_counts_chapter_once() -> None:
    await _user()
    for _ in range(3):
        await ReadingService.mark_opened(TG, "ru_synodal", "Gen", 1)
    # Настоящие конкурентные сессии: наивный «select, потом insert» здесь падает на unique.
    await asyncio.gather(
        ReadingService.mark_opened(TG, "ru_synodal", "Gen", 2),
        ReadingService.mark_opened(TG, "ru_synodal", "Gen", 2),
    )
    assert await ReadingService.chapters_read(TG) == 2
    assert await _count(ChapterRead) == 2
    assert await _count(ReadingPosition) == 1


async def test_same_chapter_other_translation_counts_once() -> None:
    await _user()
    await ReadingService.mark_opened(TG, "ru_synodal", "Ps", 23)
    await ReadingService.mark_opened(TG, "en_kjv", "Ps", 23)
    assert await ReadingService.chapters_read(TG) == 1


async def test_position_upsert() -> None:
    await _user()
    await ReadingService.mark_opened(TG, "ru_synodal", "Gen", 1)
    await ReadingService.mark_opened(TG, "en_kjv", "John", 3, verse=16)
    async with async_session() as s:
        rows = (
            await s.scalars(select(ReadingPosition).where(ReadingPosition.user_id == TG))
        ).all()
    assert len(rows) == 1
    pos = rows[0]
    assert (pos.translation, pos.abbrev, pos.chapter, pos.verse) == ("en_kjv", "John", 3, 16)


async def test_touch_called_each_time() -> None:
    await _user()
    first = await ReadingService.mark_opened(TG, "ru_synodal", "Gen", 1)
    assert first.streak_grew and first.count == 1
    second = await ReadingService.mark_opened(TG, "ru_synodal", "Gen", 2)
    assert second.same_day and not second.streak_grew and second.count == 1


async def test_read_chapters_per_book() -> None:
    await _user()
    for ch in (1, 3):
        await ReadingService.mark_opened(TG, "ru_synodal", "Gen", ch)
    await ReadingService.mark_opened(TG, "ru_synodal", "Exod", 5)
    await _user(888)
    await ReadingService.mark_opened(888, "ru_synodal", "Gen", 2)
    assert await ReadingService.read_chapters(TG, "Gen") == {1, 3}
    assert await ReadingService.read_chapters(TG, "Exod") == {5}
    assert await ReadingService.read_chapters(TG, "Lev") == set()


async def test_unknown_user_returns_empty_result() -> None:
    res = await ReadingService.mark_opened(999, "ru_synodal", "Gen", 1)
    assert not res.streak_grew and not res.same_day and res.count == 0
    assert await _count(ChapterRead, 999) == 0
    assert await _count(ReadingPosition, 999) == 0
    assert await ReadingService.chapters_read(999) == 0
