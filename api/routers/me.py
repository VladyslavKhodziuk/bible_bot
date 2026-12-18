from typing import Annotated, get_args

from fastapi import APIRouter, Depends

from api.auth import current_user
from api.schemas import MeOut
from config import DEFAULT_LANG
from models import User

router = APIRouter()

_LANGS = get_args(MeOut.model_fields["lang"].annotation)


@router.get("/me")
async def get_me(user: Annotated[User, Depends(current_user)]) -> MeOut:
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
