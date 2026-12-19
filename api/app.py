import logging
from collections.abc import Callable
from pathlib import Path

from aiogram import Bot
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.auth import Unauthorized
from api.middleware import ApiObservabilityMiddleware
from api.routers import (
    ai,
    bible,
    bookmarks,
    donate,
    feedback,
    health,
    home,
    i18n,
    me,
    plans,
    prayers,
    topics,
)
from api.schemas import ErrorOut
from api.static import mount_static
from services.errors import Conflict, Forbidden, LimitExceeded, NotFound, Throttled

logger = logging.getLogger(__name__)


def _error(status: int, error: str, detail: str | None = None) -> JSONResponse:
    body = ErrorOut(error=error, detail=detail)
    return JSONResponse(status_code=status, content=body.model_dump(exclude_none=True))


async def _not_found(_: Request, __: Exception) -> JSONResponse:
    return _error(404, "not_found")


async def _forbidden(_: Request, __: Exception) -> JSONResponse:
    return _error(403, "forbidden")


async def _limit_exceeded(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, LimitExceeded)
    return _error(409, "limit_exceeded", str(exc.limit))


async def _conflict(_: Request, __: Exception) -> JSONResponse:
    return _error(409, "conflict")


async def _throttled(_: Request, __: Exception) -> JSONResponse:
    return _error(429, "throttled")


async def _unauthorized(_: Request, __: Exception) -> JSONResponse:
    return _error(401, "unauthorized")


async def _validation(_: Request, __: Exception) -> JSONResponse:
    return _error(422, "validation")


async def _http_error(request: Request, exc: Exception) -> Response:
    assert isinstance(exc, StarletteHTTPException)
    if exc.status_code == 404:
        spa: Callable[[Request], Response | None] | None = getattr(
            request.app.state, "spa_fallback", None
        )
        fallback = spa(request) if spa is not None else None
        if fallback is not None:
            return fallback
        return _error(404, "not_found")
    if exc.status_code == 405:
        return _error(405, "method_not_allowed")
    return _error(exc.status_code, "http_error")


async def _internal(request: Request, exc: Exception) -> JSONResponse:
    # Трейсбек только в лог сервера; клиенту — ни деталей, ни данных пользователя.
    logger.error("unhandled error on %s", request.url.path, exc_info=exc)
    return _error(500, "internal")


def create_app(*, static_dir: Path | None = None, bot: Bot | None = None) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.bot = bot  # нужен только для инвойсов Stars; None → 503
    app.add_exception_handler(NotFound, _not_found)
    app.add_exception_handler(Forbidden, _forbidden)
    app.add_exception_handler(LimitExceeded, _limit_exceeded)
    app.add_exception_handler(Conflict, _conflict)
    app.add_exception_handler(Throttled, _throttled)
    app.add_exception_handler(Unauthorized, _unauthorized)
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _internal)
    app.include_router(health.router, prefix="/api")
    app.include_router(me.router, prefix="/api")
    app.include_router(bible.router, prefix="/api")
    app.include_router(topics.router, prefix="/api")
    app.include_router(bookmarks.router, prefix="/api")
    app.include_router(home.router, prefix="/api")
    app.include_router(plans.router, prefix="/api")
    app.include_router(prayers.router, prefix="/api")
    app.include_router(donate.router, prefix="/api")
    app.include_router(feedback.router, prefix="/api")
    app.include_router(ai.router, prefix="/api")
    app.include_router(i18n.router, prefix="/api")
    app.add_middleware(ApiObservabilityMiddleware)
    # JS бандл ~410 КБ и JSON глав без сжатия — +1 с на среднем телефоне (аудит этапа 7, PERF-1).
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    if static_dir is not None and static_dir.is_dir():
        mount_static(app, static_dir)
    return app
