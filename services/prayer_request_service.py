"""«Мои молитвы»: личные просьбы пользователя. Тексты не логируем и не отдаём наружу."""

import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, insert, literal, select, update

from database import async_session
from models import PrayerRequest
from services.errors import LimitExceeded, NotFound
from timeutils import utcnow

logger = logging.getLogger(__name__)

TAGS = ("family", "work", "health", "gratitude")
MAX_PRAYER_REQUESTS = 200
DELETED_RETENTION_DAYS = 30

# Отличает «поле не передано» от None («стереть»).
UNSET: Any = object()


def _alive(user_id: int) -> tuple[Any, ...]:
    return (PrayerRequest.user_id == user_id, PrayerRequest.deleted_at.is_(None))


class PrayerRequestService:
    """Просьбы пользователя. Владелец проверяется в каждом запросе."""

    @staticmethod
    async def list_for_user(user_id: int) -> list[PrayerRequest]:
        """Не удалённые, свежие сверху."""
        async with async_session() as session:
            result = await session.execute(
                select(PrayerRequest)
                .where(*_alive(user_id))
                .order_by(PrayerRequest.created_at.desc(), PrayerRequest.id.desc())
            )
            return list(result.scalars().all())

    @staticmethod
    async def create(user_id: int, title: str, text: str | None, tag: str | None) -> PrayerRequest:
        """Создать просьбу. Лимит проверяется в самой вставке (без гонки)."""
        now = utcnow()
        alive_count = (
            select(func.count())
            .select_from(PrayerRequest)
            .where(*_alive(user_id))
            .scalar_subquery()
        )
        row = select(
            literal(user_id),
            literal(title),
            literal(text),
            literal(tag),
            literal(now),
            literal(now),
        ).where(alive_count < MAX_PRAYER_REQUESTS)
        stmt = (
            insert(PrayerRequest)
            .from_select(["user_id", "title", "text", "tag", "created_at", "updated_at"], row)
            .returning(PrayerRequest.id)
        )
        async with async_session() as session:
            new_id = (await session.execute(stmt)).scalar_one_or_none()
            if new_id is None:
                raise LimitExceeded(MAX_PRAYER_REQUESTS)
            await session.commit()
            created = await session.get(PrayerRequest, new_id)
        assert created is not None
        logger.info("Просьба создана: user=%s id=%s", user_id, new_id)
        return created

    @staticmethod
    async def update(
        user_id: int,
        request_id: int,
        *,
        title: str = UNSET,
        text: str | None = UNSET,
        tag: str | None = UNSET,
        answered: bool | None = None,
    ) -> PrayerRequest:
        """Изменить переданные поля. `answered`: True — услышана, False — вернуть в активные."""
        async with async_session() as session:
            req = await session.scalar(
                select(PrayerRequest).where(PrayerRequest.id == request_id, *_alive(user_id))
            )
            if req is None:
                raise NotFound
            if title is not UNSET:
                req.title = title
            if text is not UNSET:
                req.text = text
            if tag is not UNSET:
                req.tag = tag
            if answered is True and req.answered_at is None:
                req.answered_at = utcnow()
            elif answered is False:
                req.answered_at = None
            req.updated_at = utcnow()
            await session.commit()
            await session.refresh(req)
            return req

    @staticmethod
    async def delete(user_id: int, request_id: int) -> None:
        """Мягкое удаление; окончательно стирается через DELETED_RETENTION_DAYS."""
        async with async_session() as session:
            result = await session.execute(
                update(PrayerRequest)
                .where(PrayerRequest.id == request_id, *_alive(user_id))
                .values(deleted_at=utcnow())
            )
            if result.rowcount == 0:
                raise NotFound
            await session.commit()

    @staticmethod
    async def purge_deleted(now: datetime | None = None) -> int:
        """Стереть просьбы, удалённые больше DELETED_RETENTION_DAYS назад."""
        cutoff = (now or utcnow()) - timedelta(days=DELETED_RETENTION_DAYS)
        async with async_session() as session:
            result = await session.execute(
                delete(PrayerRequest).where(PrayerRequest.deleted_at < cutoff)
            )
            await session.commit()
            purged: int = result.rowcount
        if purged:
            logger.info("Удалённых просьб стёрто: %s", purged)
        return purged
