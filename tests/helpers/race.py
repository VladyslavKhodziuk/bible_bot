"""Принудительное чередование для тестов гонок в UserService."""

import asyncio

import pytest

from services.user_service import UserService


def hold_first_gets(monkeypatch: pytest.MonkeyPatch, n: int) -> None:
    """Первые n вызовов UserService.get ждут друг друга уже ПОСЛЕ чтения БД.

    Так все n конкурентов гарантированно видят «юзера нет» до того, как любой из них
    дойдёт до create. Последующие вызовы (повторное чтение) проходят без ожидания.
    """
    real_get = UserService.get
    seen = 0
    gate = asyncio.Event()

    async def get(tg_id: int):  # type: ignore[no-untyped-def]
        nonlocal seen
        user = await real_get(tg_id)
        seen += 1
        if seen <= n:
            if seen == n:
                gate.set()
            await gate.wait()
        return user

    monkeypatch.setattr(UserService, "get", staticmethod(get))
