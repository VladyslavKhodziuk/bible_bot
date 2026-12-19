import logging
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

import services.feedback_service as fs
from database import async_session
from models import Feedback, FeedbackRelay
from services.user_service import UserService
from tests.helpers.init_data import auth_header

H = auth_header(42, language_code="ru")
SECRET = "мой личный текст отзыва"


def _bot() -> MagicMock:
    bot = MagicMock()
    bot.send_message = AsyncMock(return_value=MagicMock(message_id=777))
    return bot


@pytest.fixture(autouse=True)
def _admins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fs, "ADMIN_IDS", [1001])
    monkeypatch.setattr(fs, "FEEDBACK_CHAT_IDS", {})


async def test_feedback_saved_and_admin_notified_with_relay(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    app.state.bot = _bot()
    await UserService.create(tg_id=42, username="vlad", first_name="Влад", lang="ru")
    body = {"kind": "question", "text": f"  {SECRET}  "}
    r = await client.post("/api/feedback", json=body, headers=H)
    assert r.status_code == 204
    async with async_session() as s:
        fb = (await s.execute(select(Feedback))).scalar_one()
        assert (fb.user_id, fb.kind, fb.text) == (42, "question", SECRET)
        relay = (await s.execute(select(FeedbackRelay))).scalar_one()
    # ответ админа реплаем находит автора
    assert (relay.group_chat_id, relay.group_message_id, relay.user_tg_id) == (1001, 777, 42)
    app.state.bot.send_message.assert_awaited_once()
    assert SECRET in app.state.bot.send_message.await_args.args[1]


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "x", "text": "достаточно длинно"},
        {"kind": "bug", "text": "abc"},
        {"kind": "bug", "text": "   a  "},
        {"kind": "bug", "text": "я" * 2001},
        {"kind": "bug"},
    ],
)
async def test_feedback_validation(app: FastAPI, client: httpx.AsyncClient, body: dict) -> None:
    app.state.bot = _bot()
    r = await client.post("/api/feedback", json=body, headers=H)
    assert r.status_code == 422 and "я" * 5 not in r.text  # текст не эхом в ответе
    app.state.bot.send_message.assert_not_awaited()


async def test_feedback_text_not_logged(
    app: FastAPI, client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    app.state.bot = _bot()
    # aiosqlite на DEBUG пишет параметры SQL; в проде логи не ниже INFO
    with caplog.at_level(logging.INFO):
        await client.post("/api/feedback", json={"kind": "idea", "text": SECRET}, headers=H)
    assert SECRET not in caplog.text


async def test_feedback_without_bot_is_503(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/feedback", json={"kind": "idea", "text": SECRET}, headers=H)
    assert r.status_code == 503


async def test_feedback_requires_auth(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/feedback", json={"kind": "idea", "text": SECRET})
    assert r.status_code == 401
