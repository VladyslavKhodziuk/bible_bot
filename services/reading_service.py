"""Отметка «глава открыта» в Mini App: счёт прочитанных глав, позиция чтения, счётчик дней."""

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert

from database import async_session
from models import ChapterRead, ReadingPosition, User
from services.counter_service import CounterResult, CounterService
from timeutils import utcnow


class ReadingService:
    @staticmethod
    async def mark_opened(
        tg_id: int, translation: str, abbrev: str, chapter: int, verse: int = 1
    ) -> CounterResult:
        """Засчитать открытие главы. Идемпотентно и безопасно при параллельных вызовах."""
        async with async_session() as session:
            if await session.scalar(select(User.id).where(User.tg_id == tg_id)) is None:
                return await CounterService.touch(tg_id)  # неизвестный юзер: пустой результат
            # Одна строка на (юзер, книга, глава) независимо от перевода.
            await session.execute(
                insert(ChapterRead)
                .values(user_id=tg_id, abbrev=abbrev, chapter=chapter, first_read_at=utcnow())
                .on_conflict_do_nothing(index_elements=["user_id", "abbrev", "chapter"])
            )
            pos = {
                "abbrev": abbrev,
                "chapter": chapter,
                "verse": verse,
                "translation": translation,
                "updated_at": utcnow(),
            }
            await session.execute(
                insert(ReadingPosition)
                .values(user_id=tg_id, **pos)
                .on_conflict_do_update(index_elements=["user_id"], set_=pos)
            )
            await session.commit()
        return await CounterService.touch(tg_id)

    @staticmethod
    async def chapters_read(tg_id: int) -> int:
        async with async_session() as session:
            n = await session.scalar(
                select(func.count()).select_from(ChapterRead).where(ChapterRead.user_id == tg_id)
            )
        return int(n or 0)

    @staticmethod
    async def read_chapters(tg_id: int, abbrev: str) -> set[int]:
        async with async_session() as session:
            rows = await session.scalars(
                select(ChapterRead.chapter).where(
                    ChapterRead.user_id == tg_id, ChapterRead.abbrev == abbrev
                )
            )
            return set(rows)
