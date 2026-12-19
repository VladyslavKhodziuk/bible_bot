from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Response

from api.auth import current_user
from api.schemas import (
    BookOut,
    BooksOut,
    ChapterOut,
    ChapterRefOut,
    TranslationOut,
    TranslationsOut,
)
from models import User
from services.bible_service import TRANSLATIONS, BibleService
from services.bookmark_service import MAX_BOOKMARKS, BookmarkService
from services.errors import NotFound

router = APIRouter(prefix="/bible")

Abbrev = Annotated[str, Path(max_length=10)]


def _books(translation: str) -> list[dict[str, Any]]:
    if translation not in TRANSLATIONS:
        raise NotFound
    return BibleService.get_books_for_translation(translation)


@router.get("/translations")
async def translations(user: Annotated[User, Depends(current_user)]) -> TranslationsOut:
    codes = BibleService.get_translations_for_lang(user.lang)
    if user.translation not in codes:
        codes = [user.translation, *codes]
    return TranslationsOut(
        current=user.translation,
        items=[TranslationOut(code=c, name_key=f"translation_names.{c}") for c in codes],
    )


@router.get("/{translation}/books")
async def books(translation: str, user: Annotated[User, Depends(current_user)]) -> BooksOut:
    return BooksOut(
        items=[
            BookOut(
                abbrev=b["abbrev"],
                name=BibleService.get_book_name(b["abbrev"], user.lang),
                testament=b["testament"],
                chapters=BibleService.get_chapters_count(b["abbrev"], translation),
            )
            for b in _books(translation)
        ]
    )


@router.get("/{translation}/{abbrev}/{chapter}")
async def chapter(
    translation: str,
    abbrev: Abbrev,
    chapter: int,
    response: Response,
    user: Annotated[User, Depends(current_user)],
) -> ChapterOut:
    order = [b["abbrev"] for b in _books(translation)]
    if abbrev not in order:
        raise NotFound
    verses = BibleService.get_chapter(abbrev, chapter, translation)
    if verses is None:
        raise NotFound
    total = BibleService.get_chapters_count(abbrev, translation)
    i = order.index(abbrev)

    prev: ChapterRefOut | None = None
    if chapter > 1:
        prev = ChapterRefOut(abbrev=abbrev, chapter=chapter - 1)
    elif i > 0:
        pa = order[i - 1]
        prev = ChapterRefOut(abbrev=pa, chapter=BibleService.get_chapters_count(pa, translation))
    nxt: ChapterRefOut | None = None
    if chapter < total:
        nxt = ChapterRefOut(abbrev=abbrev, chapter=chapter + 1)
    elif i + 1 < len(order):
        nxt = ChapterRefOut(abbrev=order[i + 1], chapter=1)

    marks: dict[int, int] = {}
    for bm in await BookmarkService.list_for_user(user.tg_id, limit=MAX_BOOKMARKS):
        if bm.abbrev != abbrev:
            continue
        ch, v = (bm.chapter, bm.verse)
        if bm.translation:
            ch, v = BibleService.convert_ref(abbrev, ch, v, bm.translation, translation)
        if ch == chapter:
            marks[v] = bm.id

    response.headers["Cache-Control"] = "private, max-age=300"
    return ChapterOut(
        translation=translation,
        abbrev=abbrev,
        book_name=BibleService.get_book_name(abbrev, user.lang),
        chapter=chapter,
        chapters_in_book=total,
        verses=verses,
        prev=prev,
        next=nxt,
        bookmarks=marks,
    )
