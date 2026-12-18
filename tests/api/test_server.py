import asyncio
from collections.abc import Callable
from typing import Any

import httpx
import pytest

import main
from api.app import create_app
from api.server import build_server


async def test_server_serves_health_and_stops_on_should_exit() -> None:
    server = build_server(create_app(), port=0)
    task = asyncio.create_task(server.serve())
    for _ in range(100):
        if server.started:
            break
        await asyncio.sleep(0.05)
    assert server.started
    port = server.servers[0].sockets[0].getsockname()[1]

    async with httpx.AsyncClient() as http:
        resp = await http.get(f"http://127.0.0.1:{port}/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

    server.should_exit = True
    await asyncio.wait_for(task, timeout=5)


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def sync(self, name: str) -> Callable[..., None]:
        def fn(*_a: Any, **_k: Any) -> None:
            self.calls.append(name)

        return fn

    def coro(self, name: str, *, raises: Exception | None = None) -> Callable[..., Any]:
        async def fn(*_a: Any, **_k: Any) -> None:
            self.calls.append(name)
            if raises:
                raise raises

        return fn


class _FakeServer:
    def __init__(self, rec: _Recorder) -> None:
        self.rec = rec
        self.should_exit = False

    async def serve(self) -> None:
        self.rec.calls.append("serve")
        while not self.should_exit:
            await asyncio.sleep(0.01)
        self.rec.calls.append("serve_stopped")


class _FakeSession:
    async def close(self) -> None:
        pass


class _FakeBot:
    def __init__(self, *_a: Any, **_k: Any) -> None:
        self.session = _FakeSession()


class _FakeUpdate:
    def outer_middleware(self, *_a: Any) -> None:
        pass


class _FakeDispatcher:
    """Роутеры aiogram — синглтоны модулей и крепятся к одному Dispatcher,
    поэтому main() в тестах получает фейк."""

    update = _FakeUpdate()
    polling: Callable[[], Any] = staticmethod(lambda: asyncio.sleep(0))
    stopper: Callable[[], Any] = staticmethod(lambda: asyncio.sleep(0))

    def include_router(self, *_a: Any) -> None:
        pass

    async def start_polling(self, *_a: Any, **_k: Any) -> None:
        await type(self).polling()

    async def stop_polling(self) -> None:
        await type(self).stopper()


class _FakeScheduler:
    def shutdown(self, **_k: Any) -> None:
        pass


def _patch_main(
    monkeypatch: pytest.MonkeyPatch, rec: _Recorder, *, persistence_error: Exception | None = None
) -> _FakeServer:
    server = _FakeServer(rec)
    for name in ("init_db", "run_migrations", "set_bot_commands"):
        monkeypatch.setattr(main, name, rec.coro(name))
    monkeypatch.setattr(
        main, "verify_persistence", rec.coro("verify_persistence", raises=persistence_error)
    )
    monkeypatch.setattr(main.bot_meta, "prewarm", rec.coro("prewarm"))
    monkeypatch.setattr(main.AnalyticsService, "flush", rec.coro("flush"))
    for svc in ("BibleService", "TopicService", "PlanService", "PrayerService"):
        monkeypatch.setattr(getattr(main, svc), "load", rec.sync(f"{svc}.load"))
    monkeypatch.setattr(main.AlertService, "init", rec.sync("AlertService.init"))
    monkeypatch.setattr(main, "Bot", _FakeBot)
    monkeypatch.setattr(main, "Dispatcher", _FakeDispatcher)
    monkeypatch.setattr(main, "setup_scheduler", lambda _bot: _FakeScheduler())
    monkeypatch.setattr(main, "build_server", lambda *_a, **_k: server)
    return server


async def test_api_starts_only_after_startup_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    rec = _Recorder()
    server = _patch_main(monkeypatch, rec)

    async def polling() -> None:
        while not server.should_exit:
            await asyncio.sleep(0.01)

    monkeypatch.setattr(_FakeDispatcher, "polling", staticmethod(polling))

    async def stop_soon() -> None:
        while "serve" not in rec.calls:
            await asyncio.sleep(0.01)
        server.should_exit = True

    stopper = asyncio.create_task(stop_soon())
    await asyncio.wait_for(main.main(), timeout=5)
    await stopper

    serve_at = rec.calls.index("serve")
    for step in (
        "init_db",
        "run_migrations",
        "BibleService.load",
        "PrayerService.load",
        "AlertService.init",
        "verify_persistence",
    ):
        assert rec.calls.index(step) < serve_at, step


async def test_server_never_starts_if_persistence_check_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rec = _Recorder()
    _patch_main(monkeypatch, rec, persistence_error=RuntimeError("empty db"))

    with pytest.raises(RuntimeError, match="empty db"):
        await asyncio.wait_for(main.main(), timeout=5)

    assert "serve" not in rec.calls


async def test_polling_exit_stops_server(monkeypatch: pytest.MonkeyPatch) -> None:
    rec = _Recorder()
    _patch_main(monkeypatch, rec)

    async def polling() -> None:
        await asyncio.sleep(0.05)

    monkeypatch.setattr(_FakeDispatcher, "polling", staticmethod(polling))
    await asyncio.wait_for(main.main(), timeout=5)

    assert "serve_stopped" in rec.calls


async def test_server_exit_stops_polling(monkeypatch: pytest.MonkeyPatch) -> None:
    rec = _Recorder()
    server = _patch_main(monkeypatch, rec)
    stopped = asyncio.Event()

    async def polling() -> None:
        await stopped.wait()

    async def stop_polling() -> None:
        stopped.set()

    monkeypatch.setattr(_FakeDispatcher, "polling", staticmethod(polling))
    monkeypatch.setattr(_FakeDispatcher, "stopper", staticmethod(stop_polling))
    server.should_exit = True  # serve() завершится сразу

    await asyncio.wait_for(main.main(), timeout=5)

    assert stopped.is_set()
