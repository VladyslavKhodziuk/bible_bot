"""Авторизация по подписи initData Telegram Mini App.

tg_id берётся только из проверенной подписи; ни токен, ни initData в логи не попадают.
"""

import time
from dataclasses import dataclass
from typing import Annotated

from aiogram.utils.web_app import safe_parse_webapp_init_data
from fastapi import Depends, Header, Request

import config
from models import User
from services.user_service import UserService

_SCHEME = "tma "
_MAX_FUTURE_SKEW = 300  # секунд: допустимый уход часов вперёд


class InvalidInitData(Exception):
    """initData не прошла проверку подписи, формата или возраста."""


class Unauthorized(Exception):
    """Запрос без валидной авторизации (транспортный слой отдаёт 401)."""


@dataclass(frozen=True)
class TgIdentity:
    tg_id: int
    username: str | None
    first_name: str | None
    language_code: str | None
    photo_url: str | None


def parse_init_data(
    raw: str, *, bot_token: str, max_age: int, now: int | None = None
) -> TgIdentity:
    try:
        data = safe_parse_webapp_init_data(bot_token, raw)
    except Exception as exc:  # ValueError подписи, битый JSON, нет обязательных полей
        raise InvalidInitData("invalid init data") from exc
    if data.user is None:
        raise InvalidInitData("no user")
    current = int(time.time()) if now is None else now
    age = current - int(data.auth_date.timestamp())
    if age > max_age:
        raise InvalidInitData("expired")
    if age < -_MAX_FUTURE_SKEW:
        raise InvalidInitData("auth_date in the future")
    user = data.user
    return TgIdentity(
        tg_id=user.id,
        username=user.username,
        first_name=user.first_name,
        language_code=user.language_code,
        photo_url=user.photo_url,
    )


async def current_identity(
    request: Request, authorization: Annotated[str | None, Header()] = None
) -> TgIdentity:
    if not authorization or not authorization.startswith(_SCHEME):
        raise Unauthorized
    raw = authorization[len(_SCHEME) :].strip()
    try:
        identity = parse_init_data(
            raw, bot_token=config.BOT_TOKEN, max_age=config.INIT_DATA_MAX_AGE
        )
    except InvalidInitData:
        raise Unauthorized from None
    request.state.identity = identity
    return identity


async def current_user(identity: Annotated[TgIdentity, Depends(current_identity)]) -> User:
    user, _ = await UserService.get_or_create(
        identity.tg_id,
        username=identity.username,
        first_name=identity.first_name,
        language_code=identity.language_code,
    )
    return user
