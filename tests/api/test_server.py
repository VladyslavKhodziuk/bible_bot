import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

import database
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
    monkeypatch: pytest.MonkeyPatch,
    rec: _Recorder,
    tmp_path: Path,
    *,
    sentinel_users: int | None = None,
) -> _FakeServer:
    """verify_persistence настоящий, на временном sentinel и пустой тестовой БД."""
    sentinel = tmp_path / "persistence_sentinel.json"
    if sentinel_users is not None:
        sentinel.write_text(json.dumps({"last_user_count": sentinel_users, "boot_count": 3}))
    monkeypatch.setattr(database, "_PERSISTENCE_SENTINEL", sentinel)
    monkeypatch.setattr(main.AlertService, "alert_error", rec.coro("alert_error"))
    real_verify = database.verify_persistence

    async def verify() -> database.PersistenceStatus:
        rec.calls.append("verify_persistence")
        return await real_verify()

    server = _FakeServer(rec)
    for name in ("init_db", "run_migrations", "set_bot_commands"):
        monkeypatch.setattr(main, name, rec.coro(name))
    monkeypatch.setattr(main, "verify_persistence", verify)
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


async def test_api_starts_only_after_startup_checks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rec = _Recorder()
    server = _patch_main(monkeypatch, rec, tmp_path)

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
    # Алерты миграций (дубли планов) уходят админам, только если бот уже передан AlertService.
    assert rec.calls.index("AlertService.init") < rec.calls.index("run_migrations")


async def test_server_not_built_if_db_empty_after_nonzero_sentinel(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rec = _Recorder()
    _patch_main(monkeypatch, rec, tmp_path, sentinel_users=5)
    built: list[bool] = []
    monkeypatch.setattr(main, "build_server", lambda *_a, **_k: built.append(True))

    async def polling() -> None:
        await asyncio.sleep(0.05)

    monkeypatch.setattr(_FakeDispatcher, "polling", staticmethod(polling))
    await asyncio.wait_for(main.main(), timeout=5)

    assert built == []
    assert "serve" not in rec.calls
    assert "alert_error" in rec.calls  # алерт верификатора сохранён


async def test_verify_persistence_status_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(main.AlertService, "alert_error", _Recorder().coro("alert"))
    sentinel = tmp_path / "s.json"
    monkeypatch.setattr(database, "_PERSISTENCE_SENTINEL", sentinel)
    # первый старт, 0 юзеров — OK
    assert await database.verify_persistence() is database.PersistenceStatus.OK
    # N>0 в sentinel и пустая БД — EMPTY_AFTER_DATA, sentinel не затёрт
    sentinel.write_text(json.dumps({"last_user_count": 7, "boot_count": 1}))
    status = await database.verify_persistence()
    assert status is database.PersistenceStatus.EMPTY_AFTER_DATA
    assert json.loads(sentinel.read_text())["last_user_count"] == 7


async def test_polling_exit_stops_server(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    rec = _Recorder()
    _patch_main(monkeypatch, rec, tmp_path)

    async def polling() -> None:
        await asyncio.sleep(0.05)

    monkeypatch.setattr(_FakeDispatcher, "polling", staticmethod(polling))
    await asyncio.wait_for(main.main(), timeout=5)

    assert "serve_stopped" in rec.calls


async def test_server_exit_stops_polling(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    rec = _Recorder()
    server = _patch_main(monkeypatch, rec, tmp_path)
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
