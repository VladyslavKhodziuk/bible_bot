"""Ответ админа реплаем на уведомление о фидбеке → автору в личку (FeedbackRelay).

Сам фидбек пользователи шлют из Mini App (POST /api/feedback).
"""

import html
import logging

from aiogram import Bot, F, Router
from aiogram.types import Message

from config import ADMIN_IDS, DEFAULT_LANG, FEEDBACK_CHAT_IDS
from services.feedback_service import FeedbackService
from services.i18n import t
from services.user_service import UserService

logger = logging.getLogger(__name__)
router = Router()

_FEEDBACK_GROUP_IDS = {cid for cid in FEEDBACK_CHAT_IDS.values() if cid}


def _from_admin(message: Message) -> bool:
    """Только реплаи админов: чужие реплаи должны дойти до следующих роутеров (moved)."""
    return message.from_user is not None and message.from_user.id in ADMIN_IDS


@router.message(F.reply_to_message, _from_admin)
async def relay_admin_reply(message: Message, bot: Bot):
    """Reply админа на бот-уведомление о фидбеке → пересылка автору в ЛС.

    Срабатывает только при выполнении ВСЕХ условий:
      - сообщение либо из фидбэк-группы (FEEDBACK_CHAT_IDS), либо из ЛС админа
        (когда группа не задана и уведомление пришло в DM администратору);
      - это reply на сообщение бота;
      - отправитель — администратор (ADMIN_IDS);
      - в БД есть FeedbackRelay для (chat_id, reply_to.message_id).

    Иначе пропускаем дальше — обычный чат в группе не должен ломаться.
    """
    chat_id = message.chat.id
    if not message.from_user or message.from_user.id not in ADMIN_IDS:
        return
    # В ЛС админа chat.id == tg_id админа; в группе chat.id — фидбек-группа.
    is_feedback_group = chat_id in _FEEDBACK_GROUP_IDS
    is_admin_dm = message.chat.type == "private" and chat_id in ADMIN_IDS
    if not (is_feedback_group or is_admin_dm):
        return
    reply_to = message.reply_to_message
    if not reply_to or not reply_to.from_user or not reply_to.from_user.is_bot:
        return

    relay = await FeedbackService.find_relay(message.chat.id, reply_to.message_id)
    if relay is None:
        return  # это reply на какое-то другое сообщение бота — не наше

    reply_text = (message.text or message.caption or "").strip()
    if not reply_text:
        return

    # Локализуем префикс под язык юзера, если знаем; иначе ru как дефолт.
    target_user = await UserService.get(relay.user_tg_id)
    user_lang = target_user.lang if target_user else DEFAULT_LANG

    final_text = t("faq.ask.reply_prefix", user_lang) + "\n\n" + html.escape(reply_text)

    try:
        await bot.send_message(relay.user_tg_id, final_text, parse_mode="HTML")
    except Exception as e:
        # Если юзер заблокировал бота / закрыл ЛС — сообщаем в ту же группу.
        logger.warning(f"Relay-ответ не доставлен юзеру {relay.user_tg_id}: {e}")
        try:
            await message.reply(t("faq.ask.delivery_failed", "ru"))
        except Exception:
            pass
        return

    # Подтверждение в группе, что доставлено (тихая reaction-like подсказка).
    try:
        await message.reply(t("faq.ask.delivery_ok", "ru"))
    except Exception:
        pass
