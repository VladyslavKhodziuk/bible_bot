"""Раздача собранного Mini App (webapp/dist) из того же процесса, что и API."""

from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

_IMMUTABLE = "public, max-age=31536000, immutable"
_NO_CACHE = "no-cache"
# Картинки из public/ без хеша в имени: сутки, а не навсегда (аудит этапа 7, PERF-2).
_DAY = "public, max-age=86400"
# Укрепление (аудит этапа 7, SEC-1). X-Frame-Options нельзя: Telegram Web открывает в iframe.
_HARDENING = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def _safe_file(root: Path, rel: str) -> Path | None:
    """Обычный файл строго внутри root; иначе None (защита от path traversal)."""
    try:
        candidate = (root / rel).resolve()
    except (OSError, ValueError):
        return None
    if candidate.is_relative_to(root) and candidate.is_file():
        return candidate
    return None


def mount_static(app: FastAPI, static_dir: Path) -> None:
    """Подключает /assets и SPA-фолбэк. Вызывать после регистрации API-роутов."""
    root = static_dir.resolve()
    assets = root / "assets"
    index = root / "index.html"

    @app.get("/assets/{path:path}", include_in_schema=False)
    async def asset(path: str) -> Response:
        file = _safe_file(assets, path)
        if file is None:
            raise StarletteHTTPException(404)
        return FileResponse(file, headers={"Cache-Control": _IMMUTABLE, **_HARDENING})

    def spa_fallback(request: Request) -> Response | None:
        """Ответ на неизвестный GET/HEAD вне /api и /assets; None — оставить JSON 404."""
        path = request.url.path
        if request.method not in ("GET", "HEAD") or not index.is_file():
            return None
        if path == "/api" or path.startswith(("/api/", "/assets/")):
            return None
        file = _safe_file(root, path.lstrip("/")) or index
        cache = _NO_CACHE if file == index else _DAY
        return FileResponse(file, headers={"Cache-Control": cache, **_HARDENING})

    app.state.spa_fallback = spa_fallback
