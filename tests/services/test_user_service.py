import asyncio

from sqlalchemy import func, select

from database import async_session
from models import User
from services.user_service import UserService
from tests.helpers.race import hold_first_gets


async def test_get_or_create_creates_user_with_lang_from_telegram():
    user, is_new = await UserService.get_or_create(
        42, username="u", first_name="Ann", language_code="es"
    )
    assert is_new is True
    assert user.lang == "es"
    again, is_new2 = await UserService.get_or_create(
        42, username="u", first_name="Ann", language_code="es"
    )
    assert is_new2 is False and again.id == user.id


async def test_get_or_create_concurrent_new_user_creates_exactly_one(monkeypatch):
    n = 8
    hold_first_gets(monkeypatch, n)
    results = await asyncio.gather(
        *(
            UserService.get_or_create(555, username="u", first_name="Ann", language_code="es")
            for _ in range(n)
        )
    )
    assert len(results) == n
    assert sum(1 for _, is_new in results if is_new) == 1
    assert {user.tg_id for user, _ in results} == {555}
    async with async_session() as s:
        count = await s.scalar(select(func.count()).select_from(User).where(User.tg_id == 555))
    assert count == 1
