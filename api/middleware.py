"""Наблюдаемость API: троттлинг (зависимость), аналитика и алерты (ASGI-middleware)."""

import logging
from typing import Annotated

from fastapi import Depends, Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from api.auth import TgIdentity, current_identity
from services.alert_service import AlertService
from services.analytics_service import AnalyticsService
from services.errors import Throttled

logger = logging.getLogger(__name__)

_PREFIX = "/api/"
_SKIPPED = ("health", "i18n")


def api_category(path: str) -> str | None:
    """`/api/bible/...` -> `api:bible`; None для не-API и служебных путей."""
    if not path.startswith(_PREFIX):
        return None
    segment = path[len(_PREFIX) :].split("/", 1)[0]
    if not segment or segment in _SKIPPED:
        return None
    return f"api:{segment}"


async def throttle(
    request: Request, identity: Annotated[TgIdentity, Depends(current_identity)]
) -> None:
    if AnalyticsService.allow(identity.tg_id):
        return
    category = api_category(request.url.path) or "api:other"
    AnalyticsService.record(identity.tg_id, category, "throttled")
    raise Throttled


class ApiObservabilityMiddleware:
    """Пишет аналитику по итогу ответа и алертит админов о 500. Не троттлит."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        category = api_category(scope["path"]) if scope["type"] == "http" else None
        if category is None:
            await self.app(scope, receive, send)
            return

        status = 0

        async def capture(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture)
        except Exception as exc:
            await self._on_error(scope, category, exc)
            raise
        tg_id = self._tg_id(scope)
        if status >= 500:
            await self._on_error(scope, category, None)
        elif tg_id is not None and status != 429:  # throttled уже записан зависимостью
            AnalyticsService.record(tg_id, category, "api")

    @staticmethod
    def _tg_id(scope: Scope) -> int | None:
        identity = scope.get("state", {}).get("identity")
        return identity.tg_id if identity is not None else None

    async def _on_error(self, scope: Scope, category: str, exc: Exception | None) -> None:
        tg_id = self._tg_id(scope)
        if tg_id is not None:
            AnalyticsService.record(tg_id, category, "error")
        # Только класс, маршрут и tg_id: ни тела, ни query, ни initData.
        detail = f"{type(exc).__name__ if exc else 'HTTP 5xx'} · {scope['path']} · tg_id={tg_id}"
        try:
            await AlertService.alert_error(f"api_error:{category}", f"API error {category}", detail)
        except Exception:
            logger.exception("api alert failed")
