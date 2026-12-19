from typing import Annotated, get_args

from fastapi import APIRouter, Depends, Response

from api.auth import current_user
from api.middleware import throttle
from api.schemas import MeOut, NotificationsIn, SettingsIn, TimezoneOut, TimezonesOut
from config import DEFAULT_LANG
from models import User
from services import timezones
from services.counter_service import CounterService
from services.reading_service import ReadingService
from services.user_service import UserService

router = APIRouter()

_LANGS = get_args(MeOut.model_fields["lang"].annotation)


async def _me_out(user: User) -> MeOut:
    lang = user.lang if user.lang in _LANGS else DEFAULT_LANG
    return MeOut.model_validate(
        {
            "tg_id": user.tg_id,
            "first_name": user.first_name,
            "lang": lang,
            "translation": user.translation,
            "timezone": user.timezone,
            "reading_days": user.current_streak,
            "prayer_days": user.current_prayer_streak,
            "chapters_read": await ReadingService.chapters_read(user.tg_id),
            "notifications_enabled": user.notifications_enabled,
            "notification_time": user.notification_time,
            "prayer_notifications_enabled": user.prayer_notifications_enabled,
            "prayer_notification_time": user.prayer_notification_time,
        }
    )


@router.get("/me")
async def get_me(user: Annotated[User, Depends(current_user)]) -> MeOut:
    return await _me_out(user)


@router.patch("/me/settings", dependencies=[Depends(throttle)])
async def patch_settings(body: SettingsIn, user: Annotated[User, Depends(current_user)]) -> MeOut:
    if body.lang is not None:
        await UserService.set_language(user.tg_id, body.lang)  # заодно меняет перевод, как в боте
    if body.translation is not None:
        await UserService.set_translation(user.tg_id, body.translation)
    if body.timezone is not None:
        await UserService.set_timezone(user.tg_id, body.timezone)
    fresh = await UserService.get(user.tg_id)
    return await _me_out(fresh or user)


@router.patch("/me/notifications", dependencies=[Depends(throttle)])
async def patch_notifications(
    body: NotificationsIn, user: Annotated[User, Depends(current_user)]
) -> MeOut:
    if body.verse:
        await UserService.set_notifications(user.tg_id, body.verse.enabled, body.verse.time)
    if body.prayer:
        p = body.prayer
        await UserService.set_prayer_notifications(user.tg_id, p.enabled, p.time)
    fresh = await UserService.get(user.tg_id)
    return await _me_out(fresh or user)


@router.get("/me/timezones")
async def get_timezones(user: Annotated[User, Depends(current_user)]) -> TimezonesOut:
    names = timezones.SUPPORTED_TIMEZONES
    if user.timezone not in names:
        names = [user.timezone, *names]
    lang = user.lang if user.lang in _LANGS else DEFAULT_LANG
    return TimezonesOut(
        current=user.timezone,
        items=[TimezoneOut(name=n, label=timezones.label(n, lang)) for n in names],
    )


@router.post("/me/counter/explained", status_code=204, dependencies=[Depends(throttle)])
async def counter_explained(user: Annotated[User, Depends(current_user)]) -> Response:
    await CounterService.mark_explained(user.tg_id)
    return Response(status_code=204)
