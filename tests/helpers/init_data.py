"""Подпись initData по алгоритму Telegram — для тестов API."""

import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import urlencode

from tests.conftest import TEST_BOT_TOKEN


def make_init_data(
    *,
    bot_token: str,
    user: dict[str, Any],
    auth_date: int,
    extra: dict[str, str] | None = None,
) -> str:
    fields: dict[str, str] = {
        "user": json.dumps(user, separators=(",", ":"), ensure_ascii=False),
        "auth_date": str(auth_date),
        **(extra or {}),
    }
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def auth_header(tg_id: int = 42, **user_fields: Any) -> dict[str, str]:
    user = {"id": tg_id, "first_name": "Ann", **user_fields}
    raw = make_init_data(bot_token=TEST_BOT_TOKEN, user=user, auth_date=int(time.time()))
    return {"Authorization": f"tma {raw}"}
