"""Подпись initData по алгоритму Telegram. Без зависимостей от conftest."""

import hashlib
import hmac
import json
from typing import Any
from urllib.parse import urlencode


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
