"""Бот: вопрос ИИ Пастырю через общий AIPastorService.ask (сбой → заглушка, лимит)."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from handlers import ai_pastor
from services.ai_pastor_service import AskResult, fallback_message
from services.errors import LimitExceeded
from services.i18n import t

U = 1001


def _message(text: str) -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = U
    msg.chat.id = U
    msg.text = text
    msg.answer = AsyncMock()
    return msg


async def _ask(monkeypatch: pytest.MonkeyPatch, outcome: object) -> MagicMock:
    monkeypatch.setattr(ai_pastor.UserService, "get", AsyncMock(return_value=None))
    monkeypatch.setattr(
        ai_pastor.AIPastorService, "can_make_request", AsyncMock(return_value=(True, 3))
    )
    ask = (
        AsyncMock(side_effect=outcome)
        if isinstance(outcome, Exception)
        else AsyncMock(return_value=outcome)
    )
    monkeypatch.setattr(ai_pastor.AIPastorService, "ask", ask)
    msg = _message("Как простить брата?")
    await ai_pastor.receive_question(msg, AsyncMock(), AsyncMock())
    ask.assert_awaited_once_with(
        U, "Как простить брата?", ai_pastor.DEFAULT_LANG, ai_pastor.DEFAULT_TZ
    )
    return msg


async def test_answer_sent(monkeypatch):
    msg = await _ask(monkeypatch, AskResult(answer="Прости его", is_crisis=False, remaining=2))
    assert "Прости его" in msg.answer.await_args.args[0]


async def test_answer_with_angle_brackets_is_escaped(monkeypatch):
    # Бот шлёт HTML: «<» или «&» в ответе модели иначе роняют отправку (аудит DEF-1).
    msg = await _ask(monkeypatch, AskResult(answer="a < b & c", is_crisis=False, remaining=2))
    assert "a &lt; b &amp; c" in msg.answer.await_args.args[0]


async def test_unavailable_sends_fallback(monkeypatch):
    msg = await _ask(monkeypatch, AskResult(answer=None, is_crisis=False, remaining=3))
    assert fallback_message(ai_pastor.DEFAULT_LANG) in msg.answer.await_args.args[0]


async def test_limit_race_sends_limit_text(monkeypatch):
    msg = await _ask(monkeypatch, LimitExceeded(3))
    expected = t("ai_pastor.limit_reached", ai_pastor.DEFAULT_LANG, limit=3)
    assert msg.answer.await_args.args[0] == expected
