"""Подпись initData по алгоритму Telegram — для тестов API."""

import time
from typing import Any

from tests.conftest import TEST_BOT_TOKEN
from tests.helpers.signing import make_init_data

__all__ = ["auth_header", "make_init_data"]


def auth_header(tg_id: int = 42, **user_fields: Any) -> dict[str, str]:
    user = {"id": tg_id, "first_name": "Ann", **user_fields}
    raw = make_init_data(bot_token=TEST_BOT_TOKEN, user=user, auth_date=int(time.time()))
    return {"Authorization": f"tma {raw}"}
