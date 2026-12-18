import logging
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from api.auth import Unauthorized
from api.middleware import ApiObservabilityMiddleware, throttle
from api.routers import health, i18n, me
from api.schemas import ErrorOut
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


async def _internal(request: Request, exc: Exception) -> JSONResponse:
    # Трейсбек только в лог сервера; клиенту — ни деталей, ни данных пользователя.
    logger.error("unhandled error on %s", request.url.path, exc_info=exc)
    return _error(500, "internal")


def create_app(*, static_dir: Path | None = None) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_exception_handler(NotFound, _not_found)
    app.add_exception_handler(Forbidden, _forbidden)
    app.add_exception_handler(LimitExceeded, _limit_exceeded)
    app.add_exception_handler(Conflict, _conflict)
    app.add_exception_handler(Throttled, _throttled)
    app.add_exception_handler(Unauthorized, _unauthorized)
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(Exception, _internal)
    app.include_router(health.router, prefix="/api")
    app.include_router(me.router, prefix="/api", dependencies=[Depends(throttle)])
    app.include_router(i18n.router, prefix="/api")
    app.add_middleware(ApiObservabilityMiddleware)
    _ = static_dir  # раздача SPA — Task 9
    return app
