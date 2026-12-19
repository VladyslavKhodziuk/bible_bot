"""Бот переехал в Mini App: любой старый callback или текст в личке → сообщение с кнопкой.

Подключается последним в main.py — всё, что не поймали /start, платежи, реплай админа и chatid.
"""

from typing import Any

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

import config
from config import DEFAULT_LANG
from services import scheduler
from services.i18n import t
from services.user_service import UserService
from services.webapp_link import app_markup

router = Router()


async def _moved(tg_id: int) -> dict[str, Any]:
    """Текст и кнопка «переехал» на языке пользователя (неизвестный — DEFAULT_LANG)."""
    user = await UserService.get(tg_id)
    lang = user.lang if user else DEFAULT_LANG
    return {"text": t("moved.text", lang), "reply_markup": app_markup(t("moved.open", lang))}


def is_admin(message: Message) -> bool:
    return message.from_user is not None and message.from_user.id in config.ADMIN_IDS


_BROADCAST_REPLY = {
    "started": "Рассылка о переезде запущена. Пришлю отчёт, когда закончится.",
    "running": "Рассылка о переезде уже идёт.",
    "done": "Рассылка о переезде уже была — второй раз не отправляю.",
}


@router.message(Command("broadcast_moved"), is_admin)
async def cmd_broadcast_moved(message: Message, bot: Bot) -> None:
    """Админ: разово разослать всем «переехал» и убрать старую reply-клавиатуру."""
    if message.from_user is not None:
        status = scheduler.start_moved_broadcast(bot, message.from_user.id)
        await message.answer(_BROADCAST_REPLY[status])


@router.callback_query()
async def any_callback(callback: CallbackQuery, bot: Bot) -> None:
    await callback.answer()
    # В личку по tg_id: старое сообщение с кнопкой может быть InaccessibleMessage.
    tg_id = callback.from_user.id
    await bot.send_message(chat_id=tg_id, **await _moved(tg_id))


@router.message(F.chat.type == "private")
async def any_message(message: Message) -> None:
    if message.from_user:
        await message.answer(**await _moved(message.from_user.id))
