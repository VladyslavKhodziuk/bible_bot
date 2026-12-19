"""Платежи Telegram Stars: счёт выставляет Mini App (POST /api/donate/stars-invoice), платёж приходит боту."""

import html
import logging

from aiogram import Bot, F, Router
from aiogram.types import Message, PreCheckoutQuery

from config import ADMIN_IDS, DEFAULT_LANG
from services.donate_service import DonateService
from services.i18n import t
from services.user_service import UserService

logger = logging.getLogger(__name__)

router = Router()


# ============ Telegram Payments — pre_checkout ============

@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    """Подтверждение pre-checkout. Для Stars всегда OK."""
    await pre_checkout_query.answer(ok=True)


# ============ Telegram Payments — successful_payment ============

@router.message(F.successful_payment)
async def process_successful_payment(message: Message, bot: Bot):
    """Обработка успешного платежа — сохранение + благодарность + уведомление."""
    payment = message.successful_payment
    amount = payment.total_amount  # для XTR это количество звёзд
    charge_id = payment.telegram_payment_charge_id
    provider_charge_id = payment.provider_payment_charge_id

    user = await UserService.get(message.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    # Сохраняем в БД
    await DonateService.add(
        user_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        amount=amount,
        telegram_payment_charge_id=charge_id,
        provider_payment_charge_id=provider_charge_id,
    )

    # Благодарим юзера
    await message.answer(
        t("donate.thanks", lang, amount=amount)
    )

    # Уведомляем админа
    await _notify_admin_donation(bot, message.from_user, amount)


async def _notify_admin_donation(bot: Bot, tg_user, amount: int):
    """Уведомить всех админов о новом донате."""
    user_display = html.escape(tg_user.first_name or "Юзер")
    if tg_user.username:
        user_display += f" (@{tg_user.username})"
    user_display += f" [id:{tg_user.id}]"

    admin_text = (
        f"⭐ <b>Новый донат!</b>\n\n"
        f"От: {user_display}\n"
        f"Сумма: <b>{amount} ⭐</b>\n"
    )

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text, parse_mode="HTML")
        except Exception as e:
            logger.warning(f"Не удалось отправить уведомление админу {admin_id}: {e}")
