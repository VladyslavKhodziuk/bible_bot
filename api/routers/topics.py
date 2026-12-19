from typing import Annotated

from fastapi import APIRouter, Depends

from api.auth import current_user
from api.schemas import TopicDetailOut, TopicOut, TopicVerseOut
from models import User
from services.bible_service import BibleService
from services.errors import NotFound
from services.topic_service import TopicService

router = APIRouter(prefix="/topics")


@router.get("")
async def topics(user: Annotated[User, Depends(current_user)]) -> list[TopicOut]:
    return [TopicOut(**t) for t in TopicService.get_topics(user.lang)]


@router.get("/{topic_id}")
async def topic(topic_id: str, user: Annotated[User, Depends(current_user)]) -> TopicDetailOut:
    data = TopicService.get_topic(topic_id, user.lang, user.translation)
    if data is None:
        raise NotFound
    return TopicDetailOut(
        id=data["id"],
        emoji=data["emoji"],
        name=data["name"],
        intro=data["intro"],
        verses=[
            TopicVerseOut(book_name=BibleService.get_book_name(v["abbrev"], user.lang), **v)
            for v in data["verses"]
        ],
    )
