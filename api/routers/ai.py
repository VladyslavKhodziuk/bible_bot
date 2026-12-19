"""ИИ Пастырь: статус, согласие, вопрос. Тексты вопросов и ответов не логируем."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from api.auth import current_user
from api.middleware import throttle
from api.schemas import AiAnswerOut, AiAskIn, AiMessageOut, AiStatusOut
from models import User
from services.ai_pastor_service import DAILY_LIMIT, AIPastorService
from services.errors import Forbidden, Throttled

router = APIRouter(prefix="/ai")

CurrentUser = Annotated[User, Depends(current_user)]

# Один вопрос «в полёте» на пользователя: двойной тап не тратит две попытки.
# Состояние в памяти процесса (один процесс — см. CLAUDE.md, Single process only).
_in_flight: set[int] = set()


@router.get("/status", response_model=AiStatusOut)
async def status_(user: CurrentUser) -> AiStatusOut:
    _, remaining = await AIPastorService.can_make_request(user.tg_id, user.timezone)
    history = await AIPastorService.today_history(user.tg_id, user.timezone)
    return AiStatusOut(
        consented=await AIPastorService.has_consented(user.tg_id),
        limit=DAILY_LIMIT,
        remaining=remaining,
        history=[
            AiMessageOut(
                question=r.request_text,
                answer=r.response_text,
                is_crisis=r.is_crisis,
                created_at=r.created_at,
            )
            for r in history
        ],
    )


@router.post("/consent", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(throttle)])
async def consent(user: CurrentUser) -> Response:
    await AIPastorService.give_consent(user.tg_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/ask", response_model=AiAnswerOut, dependencies=[Depends(throttle)])
async def ask(body: AiAskIn, user: CurrentUser) -> AiAnswerOut:
    if not await AIPastorService.has_consented(user.tg_id):
        raise Forbidden
    if user.tg_id in _in_flight:
        raise Throttled
    _in_flight.add(user.tg_id)
    try:
        result = await AIPastorService.ask(user.tg_id, body.text, user.lang, user.timezone)
    finally:
        _in_flight.discard(user.tg_id)
    return AiAnswerOut(answer=result.answer, is_crisis=result.is_crisis, remaining=result.remaining)
