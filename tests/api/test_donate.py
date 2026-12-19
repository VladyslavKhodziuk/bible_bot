from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from aiogram.exceptions import TelegramBadRequest
from fastapi import FastAPI
from sqlalchemy import func, select

import config
from database import async_session
from models import Donation
from services.user_service import UserService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")


@pytest.fixture(autouse=True)
def _links(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, val in {
        "DONATE_MONOBANK_URL": "https://mono",
        "DONATE_REVOLUT_URL": "https://rev",
        "DONATE_PAYPAL_URL": "",
        "DONATE_CRYPTO_URL": "https://crypto",
        "DONATE_BIZUM_PHONE": "+34600",
    }.items():
        monkeypatch.setattr(config, name, val)


async def _kinds(client: httpx.AsyncClient, headers: dict[str, str]) -> list[str]:
    r = await client.get("/api/donate/options", headers=headers)
    assert r.status_code == 200
    return [m["kind"] for m in r.json()["methods"]]


async def test_options_ru_user_outside_spain(client: httpx.AsyncClient) -> None:
    await UserService.create(tg_id=42, username=None, first_name="A", lang="ru", timezone="UTC")
    assert await _kinds(client, H) == ["monobank", "revolut", "crypto"]  # PayPal пуст


async def test_options_en_user_in_spain(client: httpx.AsyncClient) -> None:
    h = auth_header(43, language_code="en")
    await UserService.create(
        tg_id=43, username=None, first_name="A", lang="en", timezone="Atlantic/Canary"
    )
    assert await _kinds(client, h) == ["bizum", "revolut", "crypto"]
    data = (await client.get("/api/donate/options", headers=h)).json()
    assert data["methods"][0]["phone"] == "+34600" and data["methods"][0]["url"] is None
    assert (data["min_stars"], data["max_stars"]) == (1, 2500)
    assert data["presets"][0]["stars"] == 50


async def test_invoice_without_bot_is_503(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/donate/stars-invoice", json={"amount": 50}, headers=H)
    assert r.status_code == 503


@pytest.mark.parametrize("amount", [0, -1, 2501, "x"])
async def test_invoice_amount_out_of_range(app: FastAPI, client: httpx.AsyncClient, amount) -> None:
    app.state.bot = MagicMock(create_invoice_link=AsyncMock(return_value="u"))
    r = await client.post("/api/donate/stars-invoice", json={"amount": amount}, headers=H)
    assert r.status_code == 422
    app.state.bot.create_invoice_link.assert_not_awaited()


@pytest.mark.parametrize("amount", [1, 2500])
async def test_invoice_ok_creates_link_without_donation(
    app: FastAPI, client: httpx.AsyncClient, amount: int
) -> None:
    app.state.bot = MagicMock(create_invoice_link=AsyncMock(return_value="https://t.me/$abc"))
    r = await client.post("/api/donate/stars-invoice", json={"amount": amount}, headers=H)
    assert r.status_code == 200 and r.json() == {"url": "https://t.me/$abc"}
    kw = app.state.bot.create_invoice_link.await_args.kwargs
    assert kw["currency"] == "XTR" and kw["provider_token"] == ""
    assert kw["payload"] == f"donate_42_{amount}" and kw["prices"][0].amount == amount
    async with async_session() as s:  # Donation пишет только successful_payment бота
        assert (await s.execute(select(func.count()).select_from(Donation))).scalar_one() == 0


async def test_invoice_telegram_error_is_502(app: FastAPI, client: httpx.AsyncClient) -> None:
    err = TelegramBadRequest(method=MagicMock(), message="secret detail")
    app.state.bot = MagicMock(create_invoice_link=AsyncMock(side_effect=err))
    r = await client.post("/api/donate/stars-invoice", json={"amount": 50}, headers=H)
    assert r.status_code == 502 and "secret" not in r.text


async def test_donate_requires_auth(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/donate/options")).status_code == 401
