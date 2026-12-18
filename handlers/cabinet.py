from aiogram import Router, F
from aiogram.types import CallbackQuery

from services.user_service import UserService
from services.cabinet_text import cabinet_text
from keyboards.cabinet import cabinet_keyboard

router = Router()


@router.callback_query(F.data == "cabinet")
async def open_cabinet(callback: CallbackQuery):
    """Открыть личный кабинет."""
    user = await UserService.get(callback.from_user.id)
    if user is None:
        await callback.answer("⚠️", show_alert=True)
        return

    lang = user.lang
    text = await cabinet_text(user, lang)

    await callback.message.edit_text(
        text,
        reply_markup=cabinet_keyboard(lang)
    )
    await callback.answer()
