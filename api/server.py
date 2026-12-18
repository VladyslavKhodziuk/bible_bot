import contextlib
from collections.abc import Iterator

import uvicorn
from fastapi import FastAPI


def build_server(app: FastAPI, *, port: int) -> uvicorn.Server:
    """uvicorn-сервер для запуска в общем цикле: сигналами управляет `main`."""
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info", lifespan="on")  # noqa: S104
    server = uvicorn.Server(config)

    @contextlib.contextmanager
    def _no_signals() -> Iterator[None]:
        yield

    server.capture_signals = _no_signals  # type: ignore[method-assign]
    return server
