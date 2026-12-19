from aiogram import Bot
from fastapi import HTTPException, Request


def require_bot(request: Request) -> Bot:
    """Бот процесса (кладётся в `app.state.bot` в main.py); без него — 503."""
    bot: Bot | None = request.app.state.bot
    if bot is None:
        raise HTTPException(status_code=503)
    return bot
