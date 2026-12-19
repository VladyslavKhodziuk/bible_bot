from typing import Annotated, get_args

from fastapi import APIRouter, Depends

from api.auth import current_user
from api.schemas import MeOut, SettingsIn
from config import DEFAULT_LANG
from models import User
from services.user_service import UserService

router = APIRouter()

_LANGS = get_args(MeOut.model_fields["lang"].annotation)


def _me_out(user: User) -> MeOut:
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
        }
    )


@router.get("/me")
async def get_me(user: Annotated[User, Depends(current_user)]) -> MeOut:
    return _me_out(user)


@router.patch("/me/settings")
async def patch_settings(body: SettingsIn, user: Annotated[User, Depends(current_user)]) -> MeOut:
    await UserService.set_translation(user.tg_id, body.translation)
    fresh = await UserService.get(user.tg_id)
    return _me_out(fresh or user)
