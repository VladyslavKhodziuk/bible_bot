import logging

import httpx
import pytest
from fastapi import APIRouter, FastAPI

from services.errors import Conflict, DomainError, Forbidden, LimitExceeded, NotFound

_CASES: dict[str, DomainError | Exception] = {
    "not_found": NotFound(),
    "forbidden": Forbidden(),
    "limit": LimitExceeded(limit=3),
    "conflict": Conflict(),
    "boom": RuntimeError("secret tg_id=42"),
}


@pytest.fixture
async def client_with_raiser(app: FastAPI, client: httpx.AsyncClient) -> httpx.AsyncClient:
    router = APIRouter()

    @router.get("/_raise")
    async def _raise(kind: str) -> None:
        raise _CASES[kind]

    @router.get("/_int")
    async def _int(n: int) -> int:
        return n

    app.include_router(router, prefix="/api")
    return client


@pytest.mark.parametrize(
    ("kind", "status", "code"),
    [
        ("not_found", 404, "not_found"),
        ("forbidden", 403, "forbidden"),
        ("limit", 409, "limit_exceeded"),
        ("conflict", 409, "conflict"),
        ("boom", 500, "internal"),
    ],
)
async def test_errors_are_mapped(
    client_with_raiser: httpx.AsyncClient, kind: str, status: int, code: str
) -> None:
    r = await client_with_raiser.get("/api/_raise", params={"kind": kind})
    assert r.status_code == status
    assert r.json()["error"] == code
    assert "secret" not in r.text


async def test_limit_detail_carries_limit(client_with_raiser: httpx.AsyncClient) -> None:
    r = await client_with_raiser.get("/api/_raise", params={"kind": "limit"})
    assert r.json() == {"error": "limit_exceeded", "detail": "3"}


async def test_internal_error_is_logged_server_side(
    client_with_raiser: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        r = await client_with_raiser.get("/api/_raise", params={"kind": "boom"})
    assert r.json() == {"error": "internal"}
    assert any(rec.exc_info for rec in caplog.records)


async def test_validation_error(client_with_raiser: httpx.AsyncClient) -> None:
    r = await client_with_raiser.get("/api/_int", params={"n": "abc"})
    assert r.status_code == 422
    assert r.json()["error"] == "validation"


async def test_health(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
