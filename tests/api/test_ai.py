"""/api/ai/*: статус, согласие, вопрос. Gemini подменён — ни одного запроса к Google."""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

import services.ai_pastor_service as svc
from services.ai_pastor_service import AIPastorService
from tests.helpers.init_data import auth_header
from tests.services.test_ai_pastor_service import FakeModels

U = 42
H = auth_header(U, language_code="ru")
SECRET = "мой очень личный вопрос 12345"


@pytest.fixture(autouse=True)
def _quiet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(svc.AlertService, "alert_error", AsyncMock())
    monkeypatch.setattr(svc, "_RETRY_DELAY", 0)


def _use(monkeypatch: pytest.MonkeyPatch, models: FakeModels) -> FakeModels:
    monkeypatch.setattr(svc, "_client", SimpleNamespace(models=models))
    return models


async def _ask(client: httpx.AsyncClient, text: str = SECRET) -> httpx.Response:
    return await client.post("/api/ai/ask", json={"text": text}, headers=H)


async def test_status_new_user(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/ai/status", headers=H)
    assert r.status_code == 200
    assert r.json() == {"consented": False, "limit": 3, "remaining": 3, "history": []}


async def test_ask_requires_consent(client: httpx.AsyncClient, monkeypatch) -> None:
    models = _use(monkeypatch, FakeModels("ok"))
    r = await _ask(client)
    assert r.status_code == 403
    assert models.calls == []


async def test_consent_then_ask(client: httpx.AsyncClient, monkeypatch) -> None:
    _use(monkeypatch, FakeModels("Прости его\n[NORMAL]"))
    assert (await client.post("/api/ai/consent", headers=H)).status_code == 204
    assert (await client.post("/api/ai/consent", headers=H)).status_code == 204
    r = await _ask(client, f"  {SECRET}  ")
    assert r.status_code == 200
    assert r.json() == {"answer": "Прости его", "is_crisis": False, "remaining": 2}
    status = (await client.get("/api/ai/status", headers=H)).json()
    assert status["consented"] is True
    assert status["remaining"] == 2
    [item] = status["history"]
    assert (item["question"], item["answer"], item["is_crisis"]) == (SECRET, "Прости его", False)
    assert item["created_at"]


async def test_ask_crisis(client: httpx.AsyncClient, monkeypatch) -> None:
    _use(monkeypatch, FakeModels("Позвони 7333\n[CRISIS]"))
    await AIPastorService.give_consent(U)
    body = (await _ask(client)).json()
    assert body["is_crisis"] is True
    assert "[CRISIS]" not in body["answer"]


async def test_ask_limit(client: httpx.AsyncClient, monkeypatch) -> None:
    _use(monkeypatch, FakeModels("ok"))
    await AIPastorService.give_consent(U)
    for _ in range(3):
        assert (await _ask(client)).status_code == 200
    r = await _ask(client)
    assert r.status_code == 409
    assert r.json()["error"] == "limit_exceeded"


async def test_ask_unavailable(client: httpx.AsyncClient, monkeypatch) -> None:
    _use(monkeypatch, FakeModels(ConnectionError("down")))
    await AIPastorService.give_consent(U)
    r = await _ask(client)
    assert r.status_code == 200
    assert r.json() == {"answer": None, "is_crisis": False, "remaining": 3}


async def test_ask_in_flight_guard(client: httpx.AsyncClient, monkeypatch) -> None:
    models = _use(monkeypatch, FakeModels("ok", delay=0.3))
    await AIPastorService.give_consent(U)
    first, second = await asyncio.gather(_ask(client, "вопрос один"), _ask(client, "вопрос два"))
    assert sorted([first.status_code, second.status_code]) == [200, 429]
    assert len(models.calls) == 1
    # после ответа — снова можно
    assert (await _ask(client)).status_code == 200


@pytest.mark.parametrize("text", ["abcd", "  ab  ", "x" * 1001])
async def test_ask_validation_no_echo(client: httpx.AsyncClient, text: str) -> None:
    await AIPastorService.give_consent(U)
    r = await _ask(client, text)
    assert r.status_code == 422
    assert text.strip() not in r.text


async def test_ask_text_not_logged(client: httpx.AsyncClient, monkeypatch, caplog) -> None:
    caplog.set_level(logging.INFO)
    _use(monkeypatch, FakeModels("секретный ответ"))
    await AIPastorService.give_consent(U)
    await _ask(client)
    await client.get("/api/ai/status", headers=H)
    assert SECRET not in caplog.text
    assert "секретный ответ" not in caplog.text
