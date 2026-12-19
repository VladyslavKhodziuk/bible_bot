"""AIPastorService: день по поясу, атомарная бронь, сбой не тратит попытку, приватность."""

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest
from google.genai import types
from google.genai.errors import APIError
from sqlalchemy import func, select

import services.ai_pastor_service as svc
from database import async_session
from models import AIRequest
from services.ai_pastor_service import DAILY_LIMIT, AIPastorService, day_start_utc
from services.errors import LimitExceeded

U = 1001
TZ = "Europe/Kyiv"
SECRET = "мой очень личный вопрос 12345"


class FakeModels:
    """Подмена `client.models`: отдаёт ответы по очереди (последний повторяется)."""

    def __init__(self, *replies: Any, delay: float = 0.0) -> None:
        self.replies = list(replies)
        self.delay = delay
        self.calls: list[Any] = []

    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        self.calls.append(contents)
        if self.delay:
            time.sleep(self.delay)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, SimpleNamespace):
            return reply
        return SimpleNamespace(text=reply, candidates=[SimpleNamespace(finish_reason=None)])


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    mock = AsyncMock()
    monkeypatch.setattr(svc.AlertService, "alert_error", mock)
    monkeypatch.setattr(svc, "_RETRY_DELAY", 0)
    return mock


def _use(monkeypatch: pytest.MonkeyPatch, models: FakeModels) -> FakeModels:
    monkeypatch.setattr(svc, "_client", SimpleNamespace(models=models))
    return models


async def _count() -> int:
    async with async_session() as s:
        return (await s.execute(select(func.count(AIRequest.id)))).scalar_one()


async def _add(created_at: datetime, response: str = "ok") -> None:
    async with async_session() as s:
        s.add(
            AIRequest(
                user_id=U,
                request_text="q",
                response_text=response,
                lang="ru",
                created_at=created_at,
            )
        )
        await s.commit()


def _freeze(monkeypatch: pytest.MonkeyPatch, utc: datetime) -> None:
    monkeypatch.setattr(svc, "local_now", lambda tz: utc.astimezone(ZoneInfo(tz)))


def test_day_start_utc_kyiv(monkeypatch: pytest.MonkeyPatch) -> None:
    _freeze(monkeypatch, datetime(2026, 12, 19, 22, 30, tzinfo=UTC))  # 00:30 20.12 в Киеве
    assert day_start_utc(TZ) == datetime(2026, 12, 19, 22, 0)


async def test_limit_resets_at_user_midnight(monkeypatch: pytest.MonkeyPatch) -> None:
    _freeze(monkeypatch, datetime(2026, 12, 19, 22, 30, tzinfo=UTC))
    await _add(datetime(2026, 12, 19, 21, 30))  # 23:30 вчера по Киеву
    assert await AIPastorService.requests_today(U, TZ) == 0
    await _add(datetime(2026, 12, 19, 22, 10))  # 00:10 сегодня по Киеву
    assert await AIPastorService.requests_today(U, TZ) == 1


async def test_ask_success_saves_and_returns(monkeypatch, alerts) -> None:
    _use(monkeypatch, FakeModels("Ответ пастыря\n[NORMAL]"))
    result = await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert result.answer == "Ответ пастыря"
    assert result.is_crisis is False
    assert result.remaining == DAILY_LIMIT - 1
    history = await AIPastorService.today_history(U, TZ)
    assert [(h.request_text, h.response_text) for h in history] == [(SECRET, "Ответ пастыря")]


async def test_ask_crisis_marker(monkeypatch, alerts) -> None:
    _use(monkeypatch, FakeModels("Держись, позвони 7333\n[CRISIS]"))
    result = await AIPastorService.ask(U, SECRET, "uk", TZ)
    assert result.is_crisis is True
    assert "[CRISIS]" not in (result.answer or "")


async def test_ask_limit_three(monkeypatch, alerts) -> None:
    models = _use(monkeypatch, FakeModels("ok"))
    for _ in range(DAILY_LIMIT):
        await AIPastorService.ask(U, SECRET, "ru", TZ)
    with pytest.raises(LimitExceeded):
        await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert len(models.calls) == DAILY_LIMIT


async def test_ask_concurrent_does_not_exceed_limit(monkeypatch, alerts) -> None:
    _use(monkeypatch, FakeModels("ok", delay=0.2))
    for _ in range(DAILY_LIMIT - 1):
        await _add(svc.utcnow())
    results = await asyncio.gather(
        AIPastorService.ask(U, "вопрос один", "ru", TZ),
        AIPastorService.ask(U, "вопрос два", "ru", TZ),
        return_exceptions=True,
    )
    assert sum(isinstance(r, LimitExceeded) for r in results) == 1
    assert await _count() == DAILY_LIMIT


async def test_ask_failure_returns_attempt(monkeypatch, alerts) -> None:
    _use(monkeypatch, FakeModels(ConnectionError("down")))
    result = await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert result.answer is None
    assert result.remaining == DAILY_LIMIT
    assert await _count() == 0
    assert alerts.await_count == 1


async def test_pending_row_not_in_history(monkeypatch, alerts) -> None:
    await _add(svc.utcnow(), response="")  # бронь, оставшаяся после падения процесса
    assert await AIPastorService.requests_today(U, TZ) == 1
    assert await AIPastorService.today_history(U, TZ) == []
    models = _use(monkeypatch, FakeModels("ok"))
    await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert len(models.calls[0]) == 1  # в контексте модели только текущий вопрос


async def test_question_text_not_logged(monkeypatch, alerts, caplog) -> None:
    caplog.set_level(logging.INFO)
    _use(monkeypatch, FakeModels("секретный ответ"))
    await AIPastorService.ask(U, SECRET, "ru", TZ)
    _use(monkeypatch, FakeModels(ConnectionError(SECRET)))
    await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert SECRET not in caplog.text
    assert "секретный ответ" not in caplog.text
    assert SECRET not in str(alerts.await_args_list)


async def test_permanent_api_error_no_retry(monkeypatch, alerts) -> None:
    models = _use(monkeypatch, FakeModels(APIError(400, {"error": {"message": SECRET}})))
    result = await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert result.answer is None
    assert len(models.calls) == 1
    assert alerts.await_args.kwargs["key"] == "gemini_permanent"
    assert SECRET not in str(alerts.await_args_list)


async def test_transient_api_error_retries(monkeypatch, alerts) -> None:
    models = _use(monkeypatch, FakeModels(APIError(503, {}), "после ретрая"))
    result = await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert result.answer == "после ретрая"
    assert len(models.calls) == 2


async def test_transient_api_error_exhausted(monkeypatch, alerts) -> None:
    models = _use(monkeypatch, FakeModels(APIError(429, {})))
    assert (await AIPastorService.ask(U, SECRET, "ru", TZ)).answer is None
    assert len(models.calls) == 3
    assert alerts.await_args.kwargs["key"] == "gemini_down"


@pytest.mark.parametrize(
    "reply",
    [
        SimpleNamespace(
            text="обрыв", candidates=[SimpleNamespace(finish_reason=types.FinishReason.MAX_TOKENS)]
        ),
        SimpleNamespace(text="", candidates=[]),
        SimpleNamespace(text="[NORMAL]", candidates=[]),
    ],
)
async def test_bad_reply_returns_attempt(monkeypatch, alerts, reply) -> None:
    _use(monkeypatch, FakeModels(reply))
    result = await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert result.answer is None
    assert result.remaining == DAILY_LIMIT


async def test_consent_idempotent() -> None:
    assert await AIPastorService.has_consented(U) is False
    await AIPastorService.give_consent(U)
    await AIPastorService.give_consent(U)
    assert await AIPastorService.has_consented(U) is True


async def test_cleanup_old_requests() -> None:
    await _add(svc.utcnow() - timedelta(days=svc.AI_REQUEST_RETENTION_DAYS + 1))
    await _add(svc.utcnow())
    assert await AIPastorService.cleanup_old_requests() == 1
    assert await _count() == 1


async def test_unexpected_error_returns_attempt(monkeypatch, alerts) -> None:
    async def boom(contents: Any, user_id: int) -> None:
        raise RuntimeError("alert failed")

    monkeypatch.setattr(svc, "_generate", boom)
    with pytest.raises(RuntimeError):
        await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert await _count() == 0


async def test_cancelled_request_returns_attempt(monkeypatch, alerts) -> None:
    async def hang(contents: Any, user_id: int) -> None:
        await asyncio.sleep(10)

    monkeypatch.setattr(svc, "_generate", hang)
    task = asyncio.create_task(AIPastorService.ask(U, SECRET, "ru", TZ))
    await asyncio.sleep(0.1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await _count() == 0


def test_tests_never_reach_google() -> None:
    with pytest.raises(RuntimeError, match="Gemini"):
        svc.get_client().models.generate_content(model="m", contents=[], config=None)


async def test_hung_gemini_times_out_and_returns_attempt(monkeypatch, alerts) -> None:
    monkeypatch.setattr(svc, "_CALL_TIMEOUT", 0.05)
    models = _use(monkeypatch, FakeModels("поздно", delay=0.3))
    result = await AIPastorService.ask(U, SECRET, "ru", TZ)
    assert result.answer is None
    assert len(models.calls) == 3
    assert await _count() == 0
