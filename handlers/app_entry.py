"""Команда /app: вход в Mini App (пока только для админов).

Для остальных фильтр не срабатывает — сообщение уходит дальше по роутерам,
как будто команды нет.
"""

from urllib.parse import urlparse

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from config import ADMIN_IDS, WEBAPP_URL

router = Router()

_NOT_CONFIGURED = "WEBAPP_URL не задан (нужен публичный https-адрес Mini App)."
_OPEN = "Открыть Bible Way"


def is_admin(message: Message) -> bool:
    return message.from_user is not None and message.from_user.id in ADMIN_IDS


@router.message(Command("app"), is_admin)
async def cmd_app(message: Message) -> None:
    url = WEBAPP_URL.strip()
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        await message.answer(_NOT_CONFIGURED)
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=_OPEN, web_app=WebAppInfo(url=url))]]
    )
    await message.answer(_OPEN, reply_markup=kb)
