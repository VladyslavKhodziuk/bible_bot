from typing import Annotated, get_args

from fastapi import APIRouter, Depends
from sqlalchemy import select

from api.auth import current_user
from api.schemas import (
    HomeOut,
    HomeVerseOut,
    HomeWisdomOut,
    MeOut,
    ResumePlanOut,
    ResumePositionOut,
)
from config import DEFAULT_LANG
from database import async_session
from models import ReadingPosition, User
from services.bible_service import TRANSLATIONS, BibleService
from services.bookmark_service import BookmarkService
from services.errors import NotFound
from services.plan_service import PlanService

router = APIRouter()

_LANGS = get_args(MeOut.model_fields["lang"].annotation)


async def _resume(user: User, lang: str) -> ResumePlanOut | ResumePositionOut | None:
    plan = await PlanService.get_active(user.tg_id)
    if plan is not None:
        # Пока один активный план (несколько — этап 3).
        readings = PlanService.get_day_readings(plan.plan_id, plan.current_day)
        if readings:
            first = readings[0]
            progress = PlanService.calculate_progress(plan)
            return ResumePlanOut(
                kind="plan",
                plan_id=plan.plan_id,
                plan_name=PlanService.get_plan_name(plan.plan_id, lang),
                day=plan.current_day,
                total_days=progress["total_days"],
                percent=progress["percent"],
                abbrev=first["abbrev"],
                book_name=BibleService.get_book_name(first["abbrev"], lang),
                chapter=first["chapter"],
            )
    async with async_session() as session:
        pos = await session.scalar(
            select(ReadingPosition).where(ReadingPosition.user_id == user.tg_id)
        )
    if pos is None:
        return None
    return ResumePositionOut(
        kind="position",
        abbrev=pos.abbrev,
        book_name=BibleService.get_book_name(pos.abbrev, lang),
        chapter=pos.chapter,
        verse=pos.verse,
        translation=pos.translation,
    )


@router.get("/home")
async def get_home(user: Annotated[User, Depends(current_user)]) -> HomeOut:
    """Данные Главной. Только чтение: «день со Словом» тут не засчитывается."""
    lang = user.lang if user.lang in _LANGS else DEFAULT_LANG
    # Перевод с fallback (ru_desp) читает стих дня из основного: закладка ставится в нём.
    translation = TRANSLATIONS.get(user.translation, {}).get("fallback", user.translation)
    # Дату не передаём: тот же стих, что в рассылке и боте.
    verse = BibleService.get_verse_of_day(user.translation)
    if verse is None:
        raise NotFound
    bookmark = await BookmarkService.get(
        user.tg_id, verse["abbrev"], verse["chapter"], verse["verse"], translation
    )
    wisdom = BibleService.get_wisdom_of_day(user.translation, lang)
    return HomeOut(
        verse=HomeVerseOut(
            **verse,
            book_name=BibleService.get_book_name(verse["abbrev"], lang),
            translation=translation,
            bookmark_id=bookmark.id if bookmark else None,
        ),
        wisdom=HomeWisdomOut(
            **wisdom,
            book_name=BibleService.get_book_name(wisdom["abbrev"], lang),
            translation=translation,
        )
        if wisdom
        else None,
        resume=await _resume(user, lang),
    )
