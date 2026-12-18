import logging
import time
import urllib.parse
from typing import Annotated

import httpx
import pytest
from aiogram.utils.web_app import check_webapp_signature
from fastapi import APIRouter, Depends, FastAPI
from sqlalchemy import func, select

from api.auth import InvalidInitData, TgIdentity, current_user, parse_init_data
from database import async_session
from models import User
from tests.conftest import TEST_BOT_TOKEN
from tests.helpers.init_data import auth_header, make_init_data

NOW = 1_000_100
USER = {"id": 42, "first_name": "Ann", "language_code": "uk"}


def _raw(**kw: object) -> str:
    return make_init_data(bot_token=TEST_BOT_TOKEN, user=USER, auth_date=1_000_000, **kw)  # type: ignore[arg-type]


def _parse(raw: str, now: int = NOW) -> TgIdentity:
    return parse_init_data(raw, bot_token=TEST_BOT_TOKEN, max_age=86400, now=now)


def test_helper_is_compatible_with_aiogram() -> None:
    assert check_webapp_signature(TEST_BOT_TOKEN, _raw())


def test_valid_init_data() -> None:
    assert _parse(_raw()) == TgIdentity(42, None, "Ann", "uk", None)


def test_optional_fields_are_extracted() -> None:
    raw = make_init_data(
        bot_token=TEST_BOT_TOKEN,
        user={**USER, "username": "ann", "photo_url": "https://t.me/i/a.jpg"},
        auth_date=1_000_000,
    )
    assert _parse(raw) == TgIdentity(42, "ann", "Ann", "uk", "https://t.me/i/a.jpg")


def _other_token() -> str:
    return make_init_data(bot_token="999:OTHER", user=USER, auth_date=1_000_000)


def _tampered_user() -> str:
    q = urllib.parse.parse_qs(_raw())
    q["user"] = ['{"id":1,"first_name":"Ann"}']
    return urllib.parse.urlencode({k: v[0] for k, v in q.items()})


def _no_hash() -> str:
    q = urllib.parse.parse_qs(_raw())
    q.pop("hash")
    return urllib.parse.urlencode({k: v[0] for k, v in q.items()})


@pytest.mark.parametrize(
    "raw",
    [_other_token(), _tampered_user(), _no_hash(), "garbage", ""],
    ids=["other_token", "tampered_user", "no_hash", "garbage", "empty"],
)
def test_invalid_init_data(raw: str) -> None:
    with pytest.raises(InvalidInitData):
        _parse(raw)


def test_signed_but_without_user_is_rejected() -> None:
    import hashlib
    import hmac

    check = "auth_date=1000000"
    secret = hmac.new(b"WebAppData", TEST_BOT_TOKEN.encode(), hashlib.sha256).digest()
    h = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    with pytest.raises(InvalidInitData):
        _parse(f"auth_date=1000000&hash={h}")


def test_expired_init_data() -> None:
    with pytest.raises(InvalidInitData):
        _parse(_raw(), now=1_000_000 + 86401)


def test_exactly_max_age_is_ok() -> None:
    assert _parse(_raw(), now=1_000_000 + 86400).tg_id == 42


def test_future_auth_date_is_ok_within_clock_skew() -> None:
    assert _parse(_raw(), now=999_990).tg_id == 42


def test_far_future_auth_date_is_rejected() -> None:
    with pytest.raises(InvalidInitData):
        _parse(_raw(), now=1_000_000 - 301)


def test_future_auth_date_at_skew_limit_is_ok() -> None:
    assert _parse(_raw(), now=1_000_000 - 300).tg_id == 42


@pytest.fixture
def protected_app(app: FastAPI) -> FastAPI:
    router = APIRouter()

    @router.get("/api/_whoami")
    async def whoami(user: Annotated[User, Depends(current_user)]) -> dict[str, int]:
        return {"tg_id": user.tg_id}

    app.include_router(router)
    return app


async def _users_count() -> int:
    async with async_session() as s:
        return int((await s.execute(select(func.count()).select_from(User))).scalar_one())


@pytest.mark.parametrize("header", [None, "", "Bearer abc", "tma ", "tma garbage"])
async def test_endpoint_rejects(
    protected_app: FastAPI, client: httpx.AsyncClient, header: str | None
) -> None:
    headers = {} if header is None else {"Authorization": header}
    r = await client.get("/api/_whoami", headers=headers)
    assert r.status_code == 401
    assert r.json() == {"error": "unauthorized"}
    assert await _users_count() == 0


async def test_rejected_request_creates_no_user(
    protected_app: FastAPI, client: httpx.AsyncClient
) -> None:
    raw = make_init_data(bot_token="999:OTHER", user=USER, auth_date=1_000_000)
    r = await client.get("/api/_whoami", headers={"Authorization": f"tma {raw}"})
    assert r.status_code == 401
    assert await _users_count() == 0


async def test_valid_header_creates_user_from_signature_only(
    protected_app: FastAPI, client: httpx.AsyncClient
) -> None:
    r = await client.get("/api/_whoami?tg_id=7", headers=auth_header(42))
    assert r.status_code == 200
    assert r.json() == {"tg_id": 42}
    assert await _users_count() == 1


async def test_failure_does_not_log_secrets(
    protected_app: FastAPI, client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    await client.get("/api/_whoami", headers={"Authorization": "tma user=SECRETPAYLOAD&hash=x"})
    assert "SECRETPAYLOAD" not in caplog.text


async def test_init_data_with_signature_field_is_accepted(client: httpx.AsyncClient) -> None:
    # Реальный initData Telegram (с 2025) содержит поле signature — оно входит в data_check_string.
    raw = make_init_data(
        bot_token=TEST_BOT_TOKEN,
        user=USER,
        auth_date=int(time.time()),
        extra={"signature": "AbCd-real-world_shape"},
    )
    r = await client.get("/api/me", headers={"Authorization": f"tma {raw}"})
    assert r.status_code == 200
