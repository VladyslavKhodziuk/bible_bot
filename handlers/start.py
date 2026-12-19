"""/start: пользователь создаётся как раньше, дальше — приветствие и кнопка в Mini App."""

import html

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from services.i18n import t
from services.user_service import UserService
from services.webapp_link import app_markup

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user, is_new = await UserService.get_or_create(
        message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        language_code=message.from_user.language_code,
    )
    lang = user.lang
    name = html.escape(user.first_name or "друг")
    key = "moved.start_new" if is_new else "moved.start_back"
    await message.answer(t(key, lang, name=name), reply_markup=app_markup(t("moved.open", lang)))
