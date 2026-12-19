from typing import Annotated, get_args

from aiogram import Bot
from fastapi import APIRouter, Depends, Response

from api.auth import current_user
from api.bot import require_bot
from api.middleware import throttle
from api.schemas import FeedbackIn, MeOut
from config import DEFAULT_LANG
from models import User
from services.feedback_service import FeedbackService, notify_admins

router = APIRouter(prefix="/feedback")

_LANGS = get_args(MeOut.model_fields["lang"].annotation)


@router.post("", status_code=204, dependencies=[Depends(throttle)])
async def send_feedback(
    body: FeedbackIn,
    user: Annotated[User, Depends(current_user)],
    bot: Annotated[Bot, Depends(require_bot)],
) -> Response:
    lang = user.lang if user.lang in _LANGS else DEFAULT_LANG
    # Текст — личные данные: только в БД и админам; не логируем.
    await FeedbackService.add(
        user_id=user.tg_id,
        username=user.username,
        first_name=user.first_name,
        lang=lang,
        kind=body.kind,
        text=body.text,
    )
    await notify_admins(
        bot,
        user_id=user.tg_id,
        username=user.username,
        first_name=user.first_name,
        lang=lang,
        kind=body.kind,
        text=body.text,
    )
    return Response(status_code=204)
