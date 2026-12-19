from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from api.auth import current_user
from api.middleware import throttle
from api.schemas import BookmarkIn, BookmarkNoteIn, BookmarkOut, BookmarksOut
from models import Bookmark, User
from services.bible_service import BibleService
from services.bookmark_service import MAX_BOOKMARKS, BookmarkService
from services.errors import LimitExceeded, NotFound

router = APIRouter(prefix="/bookmarks")


def _out(b: Bookmark, user: User) -> BookmarkOut:
    """Номер и текст — в текущем переводе пользователя; NULL-перевод (бот) — как есть."""
    ch, v = b.chapter, b.verse
    if b.translation and b.translation != user.translation:
        ch, v = BibleService.convert_ref(b.abbrev, ch, v, b.translation, user.translation)
    return BookmarkOut(
        id=b.id,
        abbrev=b.abbrev,
        book_name=BibleService.get_book_name(b.abbrev, user.lang),
        chapter=ch,
        verse=v,
        translation=b.translation,
        note=b.note,
        text=BibleService.get_verse(b.abbrev, ch, v, user.translation),
        created_at=b.created_at,
    )


@router.get("")
async def list_bookmarks(user: Annotated[User, Depends(current_user)]) -> BookmarksOut:
    items = await BookmarkService.list_for_user(user.tg_id, limit=MAX_BOOKMARKS)
    return BookmarksOut(items=[_out(b, user) for b in items], total=len(items), max=MAX_BOOKMARKS)


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(throttle)])
async def create_bookmark(
    body: BookmarkIn, response: Response, user: Annotated[User, Depends(current_user)]
) -> BookmarkOut:
    if BibleService.get_verse(body.abbrev, body.chapter, body.verse, body.translation) is None:
        raise NotFound
    existing = await BookmarkService.get(
        user.tg_id, body.abbrev, body.chapter, body.verse, body.translation
    )
    if existing is not None:
        response.status_code = status.HTTP_200_OK
        return _out(existing, user)
    b = await BookmarkService.add(
        user.tg_id, body.abbrev, body.chapter, body.verse, translation=body.translation
    )
    if b is None:
        raise LimitExceeded(MAX_BOOKMARKS)
    if body.note is not None:
        b = await BookmarkService.update_note(user.tg_id, b.id, body.note) or b
    return _out(b, user)


@router.patch("/{bookmark_id}", dependencies=[Depends(throttle)])
async def update_note(
    bookmark_id: int, body: BookmarkNoteIn, user: Annotated[User, Depends(current_user)]
) -> BookmarkOut:
    b = await BookmarkService.update_note(user.tg_id, bookmark_id, body.note)
    if b is None:
        raise NotFound
    return _out(b, user)


@router.delete(
    "/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(throttle)]
)
async def delete_bookmark(bookmark_id: int, user: Annotated[User, Depends(current_user)]) -> None:
    if not await BookmarkService.remove_by_id(user.tg_id, bookmark_id):
        raise NotFound
