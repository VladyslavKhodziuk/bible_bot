from sqlalchemy import delete, func, or_, select, update

from database import async_session
from models import Bookmark

MAX_BOOKMARKS = 200


class BookmarkService:
    """Работа с закладками пользователя."""

    @staticmethod
    async def add(
        user_id: int,
        abbrev: str,
        chapter: int,
        verse: int,
        translation: str | None = None,
    ) -> Bookmark | None:
        """Добавить закладку. Если уже есть — вернёт существующую (как есть).

        translation — перевод, в котором поставлена закладка (Mini App); бот не
        передаёт → NULL, номер стиха такой закладки не пересчитывается.
        None — если достигнут лимит MAX_BOOKMARKS (новую не сохраняем).
        """
        existing = await BookmarkService.get(user_id, abbrev, chapter, verse, translation)
        if existing:
            return existing

        if await BookmarkService.count_for_user(user_id) >= MAX_BOOKMARKS:
            return None

        async with async_session() as session:
            bookmark = Bookmark(
                user_id=user_id,
                abbrev=abbrev,
                chapter=chapter,
                verse=verse,
                translation=translation,
            )
            session.add(bookmark)
            await session.commit()
            await session.refresh(bookmark)
            return bookmark

    @staticmethod
    async def remove(user_id: int, abbrev: str, chapter: int, verse: int) -> bool:
        """Удалить закладку. Вернёт True, если что-то удалили."""
        async with async_session() as session:
            result = await session.execute(
                delete(Bookmark).where(
                    Bookmark.user_id == user_id,
                    Bookmark.abbrev == abbrev,
                    Bookmark.chapter == chapter,
                    Bookmark.verse == verse,
                )
            )
            await session.commit()
            return result.rowcount > 0

    @staticmethod
    async def get(
        user_id: int, abbrev: str, chapter: int, verse: int, translation: str | None = None
    ) -> Bookmark | None:
        """Получить конкретную закладку.

        translation=None — в любом переводе (как у бота); строка — в этом переводе
        или закладка бота без перевода (NULL): её экран главы показывает в любом переводе.
        """
        query = select(Bookmark).where(
            Bookmark.user_id == user_id,
            Bookmark.abbrev == abbrev,
            Bookmark.chapter == chapter,
            Bookmark.verse == verse,
        )
        if translation is not None:
            query = query.where(
                or_(Bookmark.translation == translation, Bookmark.translation.is_(None))
            )
        async with async_session() as session:
            result = await session.execute(query.order_by(Bookmark.id))
            return result.scalars().first()

    @staticmethod
    async def get_by_id(user_id: int, bookmark_id: int) -> Bookmark | None:
        """Закладка по id, только если она принадлежит юзеру (иначе None)."""
        async with async_session() as session:
            result = await session.execute(
                select(Bookmark).where(Bookmark.id == bookmark_id, Bookmark.user_id == user_id)
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def update_note(user_id: int, bookmark_id: int, note: str | None) -> Bookmark | None:
        """Заменить заметку своей закладки. Чужая/несуществующая → None."""
        async with async_session() as session:
            result = await session.execute(
                update(Bookmark)
                .where(Bookmark.id == bookmark_id, Bookmark.user_id == user_id)
                .values(note=note)
            )
            await session.commit()
            if result.rowcount == 0:
                return None
        return await BookmarkService.get_by_id(user_id, bookmark_id)

    @staticmethod
    async def remove_by_id(user_id: int, bookmark_id: int) -> bool:
        """Удалить закладку по id, только свою. Вернёт True, если что-то удалили."""
        async with async_session() as session:
            result = await session.execute(
                delete(Bookmark).where(Bookmark.id == bookmark_id, Bookmark.user_id == user_id)
            )
            await session.commit()
            return result.rowcount > 0

    @staticmethod
    async def is_bookmarked(user_id: int, abbrev: str, chapter: int, verse: int) -> bool:
        """Проверить, есть ли закладка."""
        bookmark = await BookmarkService.get(user_id, abbrev, chapter, verse)
        return bookmark is not None

    @staticmethod
    async def list_for_user(user_id: int, limit: int = 5, offset: int = 0) -> list[Bookmark]:
        """Список закладок юзера с пагинацией. Свежие сверху."""
        async with async_session() as session:
            result = await session.execute(
                select(Bookmark)
                .where(Bookmark.user_id == user_id)
                .order_by(Bookmark.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            return list(result.scalars().all())

    @staticmethod
    async def count_for_user(user_id: int) -> int:
        """Общее количество закладок юзера."""
        async with async_session() as session:
            result = await session.execute(
                select(func.count(Bookmark.id)).where(Bookmark.user_id == user_id)
            )
            return result.scalar_one()
