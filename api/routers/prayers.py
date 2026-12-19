from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status

from api.auth import current_user
from api.middleware import throttle
from api.schemas import (
    AmenOut,
    PrayerFavoritesOut,
    PrayerOut,
    PrayerRefOut,
    PrayerRequestIn,
    PrayerRequestOut,
    PrayerRequestPatch,
    PrayerRequestsOut,
    PrayerSectionOut,
    PrayerTodayOut,
    PrayerTopicCardOut,
    PrayerTopicOut,
    PrayerTopicsOut,
)
from models import PrayerRequest, User
from services.counter_display import prayer_counter_kind
from services.errors import LimitExceeded, NotFound
from services.prayer_counter_service import PrayerCounterService
from services.prayer_favorite_service import MAX_PRAYER_FAVORITES, PrayerFavoriteService
from services.prayer_request_service import MAX_PRAYER_REQUESTS, PrayerRequestService
from services.prayer_service import PrayerService
from services.timezones import local_today

router = APIRouter(prefix="/prayers")

CurrentUser = Annotated[User, Depends(current_user)]


async def _fav_ids(user: User) -> set[str]:
    favs = await PrayerFavoriteService.list_for_user(user.tg_id, limit=MAX_PRAYER_FAVORITES)
    return {f.prayer_id for f in favs}


def _prayer_out(card: dict[str, Any], favs: set[str]) -> PrayerOut:
    ref = card.get("ref")
    return PrayerOut(
        id=card["id"],
        title=card["title"],
        text=card["text"],
        ref=PrayerRefOut(**ref) if ref else None,
        is_favorite=card["id"] in favs,
    )


def _topic_out(topic: dict[str, Any], lang: str) -> PrayerTopicOut:
    names = topic.get("names") or {}
    return PrayerTopicOut(
        id=topic["id"], emoji=topic.get("emoji", ""), name=names.get(lang) or names.get("en", "")
    )


def _request_out(r: PrayerRequest) -> PrayerRequestOut:
    return PrayerRequestOut.model_validate(r, from_attributes=True)


@router.get("/today")
async def today(user: CurrentUser) -> PrayerTodayOut:
    day = local_today(user.timezone)
    card = PrayerService.get_prayer_of_day(user.lang, user.translation, target_date=day)
    return PrayerTodayOut(
        prayer=_prayer_out(card, await _fav_ids(user)) if card else None,
        date=day,
        amen_today=user.last_prayer_date == day,
        prayer_days=user.current_prayer_streak or 0,
    )


@router.post("/amen", dependencies=[Depends(throttle)])
async def amen(user: CurrentUser) -> AmenOut:
    result = await PrayerCounterService.touch(user.tg_id)
    return AmenOut(
        count=result.count,
        same_day=result.same_day,
        kind=prayer_counter_kind(result, user.lang),
        milestone=result.milestone_reached,
    )


@router.get("/random")
async def random_prayer(user: CurrentUser, exclude: str | None = None) -> PrayerOut:
    card = PrayerService.get_random_prayer(user.lang, user.translation)
    for _ in range(2):  # одна повторная попытка, чтобы «другая» не совпала с текущей
        if card is None or card["id"] != exclude:
            break
        card = PrayerService.get_random_prayer(user.lang, user.translation)
    if card is None:
        raise NotFound
    return _prayer_out(card, await _fav_ids(user))


@router.get("/topics")
async def topics(user: CurrentUser) -> PrayerTopicsOut:
    sections = []
    for sec in PrayerService.get_sections():
        names = sec.get("names") or {}
        sections.append(
            PrayerSectionOut(
                id=sec["id"],
                name=names.get(user.lang) or names.get("en", ""),
                topics=[_topic_out(tp, user.lang) for tp in sec.get("topics", []) if tp.get("id")],
            )
        )
    return PrayerTopicsOut(sections=sections)


@router.get("/topics/{topic_id}")
async def topic_card(
    topic_id: str, user: CurrentUser, random: bool = False, exclude: str | None = None
) -> PrayerTopicCardOut:
    topic = PrayerService.get_topic(topic_id)
    if topic is None:
        raise NotFound
    card = PrayerService.get_topic_prayer(
        topic_id,
        user.lang,
        user.translation,
        random_pick=random,
        target_date=local_today(user.timezone),
        exclude_id=exclude,
    )
    if card is None:
        raise NotFound
    return PrayerTopicCardOut(
        topic=_topic_out(topic, user.lang),
        prayer=_prayer_out(card, await _fav_ids(user)),
        is_pool=PrayerService.is_pool_topic(topic_id),
    )


@router.get("/favorites")
async def favorites(user: CurrentUser) -> PrayerFavoritesOut:
    favs = await PrayerFavoriteService.list_for_user(user.tg_id, limit=MAX_PRAYER_FAVORITES)
    items = []
    for f in favs:
        card = PrayerService.get_prayer_by_id(f.prayer_id, user.lang, user.translation)
        if card:  # молитву могли убрать из YAML — строку просто пропускаем
            items.append(_prayer_out(card, {f.prayer_id}))
    return PrayerFavoritesOut(items=items, max=MAX_PRAYER_FAVORITES)


@router.put(
    "/favorites/{prayer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(throttle)],
)
async def add_favorite(prayer_id: str, user: CurrentUser) -> Response:
    if PrayerService.get_prayer_by_id(prayer_id, user.lang, user.translation) is None:
        raise NotFound
    if await PrayerFavoriteService.add(user.tg_id, prayer_id) is None:
        raise LimitExceeded(MAX_PRAYER_FAVORITES)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/favorites/{prayer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(throttle)],
)
async def remove_favorite(prayer_id: str, user: CurrentUser) -> Response:
    await PrayerFavoriteService.remove(user.tg_id, prayer_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/requests")
async def list_requests(user: CurrentUser) -> PrayerRequestsOut:
    items = await PrayerRequestService.list_for_user(user.tg_id)
    return PrayerRequestsOut(
        items=[_request_out(r) for r in items], total=len(items), max=MAX_PRAYER_REQUESTS
    )


@router.post("/requests", status_code=status.HTTP_201_CREATED, dependencies=[Depends(throttle)])
async def create_request(body: PrayerRequestIn, user: CurrentUser) -> PrayerRequestOut:
    return _request_out(
        await PrayerRequestService.create(user.tg_id, body.title, body.text, body.tag)
    )


@router.patch("/requests/{request_id}", dependencies=[Depends(throttle)])
async def update_request(
    request_id: int, body: PrayerRequestPatch, user: CurrentUser
) -> PrayerRequestOut:
    # Меняются только переданные поля; null в text/tag стирает значение.
    changes = {k: getattr(body, k) for k in ("title", "text", "tag") if k in body.model_fields_set}
    req = await PrayerRequestService.update(
        user.tg_id, request_id, answered=body.answered, **changes
    )
    return _request_out(req)


@router.delete(
    "/requests/{request_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(throttle)],
)
async def delete_request(request_id: int, user: CurrentUser) -> Response:
    await PrayerRequestService.delete(user.tg_id, request_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
