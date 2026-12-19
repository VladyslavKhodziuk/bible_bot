import asyncio
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Path, Query, Response
from pydantic import StringConstraints

from api.auth import current_user
from api.middleware import throttle
from api.schemas import (
    BookOut,
    BooksOut,
    ChapterOut,
    ChapterRefOut,
    ReadIn,
    ReadOut,
    SearchHitOut,
    SearchOut,
    TranslationOut,
    TranslationsOut,
)
from models import User
from services.bible_service import TRANSLATIONS, BibleService
from services.bookmark_service import MAX_BOOKMARKS, BookmarkService
from services.counter_display import counter_kind
from services.errors import NotFound
from services.reading_service import ReadingService

router = APIRouter(prefix="/bible")

Abbrev = Annotated[str, Path(max_length=10)]


def _books(translation: str) -> list[dict[str, Any]]:
    if translation not in TRANSLATIONS:
        raise NotFound
    return BibleService.get_books_for_translation(translation)


def _chapter(translation: str, abbrev: str, chapter: int) -> tuple[list[str], list[str]]:
    """Порядок книг перевода и стихи главы; 404 на неизвестный перевод/книгу/главу."""
    order = [b["abbrev"] for b in _books(translation)]
    if abbrev not in order:
        raise NotFound
    verses = BibleService.get_chapter(abbrev, chapter, translation)
    if verses is None:
        raise NotFound
    return order, verses


@router.get("/translations")
async def translations(user: Annotated[User, Depends(current_user)]) -> TranslationsOut:
    codes = BibleService.get_translations_for_lang(user.lang)
    if user.translation not in codes:
        codes = [user.translation, *codes]
    return TranslationsOut(
        current=user.translation,
        items=[TranslationOut(code=c, name_key=f"translation_names.{c}") for c in codes],
    )


@router.post("/read", dependencies=[Depends(throttle)])
async def read(body: ReadIn, user: Annotated[User, Depends(current_user)]) -> ReadOut:
    _, verses = _chapter(body.translation, body.abbrev, body.chapter)
    if body.verse > len(verses):
        raise NotFound
    res = await ReadingService.mark_opened(
        user.tg_id, body.translation, body.abbrev, body.chapter, body.verse
    )
    return ReadOut(
        reading_days=res.count,
        kind=counter_kind(res, user.lang),
        milestone=res.milestone_reached,
        chapters_read=await ReadingService.chapters_read(user.tg_id),
    )


SEARCH_LIMIT = 200
SearchQ = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]


@router.get("/search", dependencies=[Depends(throttle)])
async def search(
    q: Annotated[SearchQ, Query()],
    user: Annotated[User, Depends(current_user)],
    translation: str | None = None,
    testament: Literal["ot", "nt"] | None = None,
) -> SearchOut:
    translation = translation or user.translation
    if translation not in TRANSLATIONS:
        raise NotFound
    # полный скан Библии: в поток, чтобы не блокировать polling
    found = await asyncio.to_thread(BibleService.search, q, translation, SEARCH_LIMIT, testament)
    needle = q.lower()  # индексы из text.lower(): для кириллицы/латиницы длина не меняется
    items = [
        SearchHitOut(
            abbrev=h["abbrev"],
            book_name=BibleService.get_book_name(h["abbrev"], user.lang),
            chapter=h["chapter"],
            verse=h["verse"],
            text=h["text"],
            match_start=h["text"].lower().find(needle),
            match_len=len(needle),
        )
        for h in found
    ]
    return SearchOut(total=len(items), truncated=len(items) >= SEARCH_LIMIT, items=items)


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
    order, verses = _chapter(translation, abbrev, chapter)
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
            marks.setdefault(v, bm.id)  # список свежими сверху: дубль — новейшая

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
