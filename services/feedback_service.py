import html
import logging

from aiogram import Bot
from sqlalchemy import select, func

from config import ADMIN_IDS, FEEDBACK_CHAT_IDS
from database import async_session
from models import Feedback, FeedbackRelay

logger = logging.getLogger(__name__)

# Допустимые типы фидбека
KIND_IDEA = "idea"
KIND_BUG = "bug"
KIND_REVIEW = "review"
KIND_QUESTION = "question"
ALL_KINDS = {KIND_IDEA, KIND_BUG, KIND_REVIEW, KIND_QUESTION}

# Минимальная длина сообщения, чтобы считать его осмысленным
MIN_TEXT_LENGTH = 5


class FeedbackService:
    """Сервис для работы с обратной связью."""

    @staticmethod
    async def add(
        user_id: int,
        username: str | None,
        first_name: str | None,
        lang: str,
        kind: str,
        text: str,
        rating: int | None = None,
    ) -> Feedback:
        """Сохранить фидбек в БД."""
        if kind not in ALL_KINDS:
            raise ValueError(f"Неизвестный тип фидбека: {kind}")

        async with async_session() as session:
            feedback = Feedback(
                user_id=user_id,
                username=username,
                first_name=first_name,
                lang=lang,
                kind=kind,
                rating=rating,
                text=text[:2000],  # обрезаем длинные тексты
            )
            session.add(feedback)
            await session.commit()
            await session.refresh(feedback)

        logger.info("Новый фидбек %s от %s (%d симв.)", kind, user_id, len(text))  # текст — личные данные
        return feedback

    @staticmethod
    async def count_by_kind(kind: str) -> int:
        """Подсчёт фидбека определённого типа (для статистики админа)."""
        async with async_session() as session:
            result = await session.execute(
                select(func.count(Feedback.id)).where(Feedback.kind == kind)
            )
            return result.scalar_one()

    @staticmethod
    async def save_relay(
        group_chat_id: int,
        group_message_id: int,
        user_tg_id: int,
        kind: str,
    ) -> None:
        """Сохранить маппинг сообщения в группе → юзер, чтобы reply админа долетел до автора."""
        async with async_session() as session:
            session.add(FeedbackRelay(
                group_chat_id=group_chat_id,
                group_message_id=group_message_id,
                user_tg_id=user_tg_id,
                kind=kind,
            ))
            await session.commit()

    @staticmethod
    async def find_relay(group_chat_id: int, group_message_id: int) -> FeedbackRelay | None:
        """Найти запись relay по координатам сообщения в группе."""
        async with async_session() as session:
            result = await session.execute(
                select(FeedbackRelay).where(
                    FeedbackRelay.group_chat_id == group_chat_id,
                    FeedbackRelay.group_message_id == group_message_id,
                )
            )
            return result.scalar_one_or_none()


async def notify_admins(
    bot: Bot,
    *,
    user_id: int,
    username: str | None,
    first_name: str | None,
    lang: str,
    kind: str,
    text: str,
) -> None:
    """Шлём уведомление о новом фидбеке.

    Каждый тип уходит в свою Telegram-группу (если её ID задан в конфиге),
    иначе — всем админам в личку. Для каждого успешно доставленного в ГРУППУ
    сообщения сохраняется FeedbackRelay — это нужно, чтобы ответ админа
    (reply на бот-сообщение в группе) был переадресован пользователю в ЛС.
    """
    kind_emoji = {"idea": "💡", "bug": "🐞", "review": "😊", "question": "❓"}
    kind_label = {"idea": "ИДЕЯ", "bug": "БАГ", "review": "ОТЗЫВ", "question": "ВОПРОС"}

    emoji = kind_emoji.get(kind, "📨")
    label = kind_label.get(kind, kind.upper())

    # Имя/юзернейм для опознания. Экранируем — first_name юзера может содержать
    # <, >, & и сломать разбор HTML (тогда фидбек не дойдёт до админа).
    user_display = html.escape(first_name or "Юзер")
    if username:
        user_display += f" (@{username})"
    user_display += f" [id:{user_id}]"

    # В отзывах прячем данные отправителя и язык под спойлер (раскрывается по клику)
    if kind == KIND_REVIEW:
        info_block = (
            f"От: <tg-spoiler>{user_display}</tg-spoiler>\n"
            f"Язык: <tg-spoiler>{lang}</tg-spoiler>"
        )
    else:
        info_block = (
            f"От: {user_display}\n"
            f"Язык: {lang}"
        )

    # Хэштеги для быстрой фильтрации в группе.
    hashtag = {"idea": "#идея", "bug": "#баг", "review": "#отзыв", "question": "#вопрос"}.get(kind, "")
    hashtag_line = f"\n\n{hashtag}" if hashtag else ""

    # Для вопросов — короткая подсказка админу: ответить reply'ем на это сообщение.
    reply_hint = ""
    if kind == KIND_QUESTION:
        reply_hint = "\n\n<i>↩ Ответьте reply'ем на это сообщение — текст уйдёт автору в ЛС.</i>"

    admin_text = (
        f"{emoji} <b>Новый {label}</b>\n\n"
        f"{info_block}\n\n"
        f"<i>{html.escape(text)}</i>"
        f"{reply_hint}"
        f"{hashtag_line}"
    )

    # Если для типа задана группа — шлём в неё, иначе в личку админам
    group_chat_id = FEEDBACK_CHAT_IDS.get(kind)
    # Вопросы дополнительно мапим на группу «идей», если своей нет.
    if not group_chat_id and kind == KIND_QUESTION:
        group_chat_id = FEEDBACK_CHAT_IDS.get(KIND_IDEA)

    targets = [group_chat_id] if group_chat_id else ADMIN_IDS

    for target in targets:
        try:
            sent = await bot.send_message(target, admin_text, parse_mode="HTML")
        except Exception as e:
            logger.warning(f"Не удалось отправить уведомление ({kind}) в {target}: {e}")
            continue

        # Сохраняем relay и для группы, и для ЛС админа — чтобы reply админа
        # долетел до автора в обоих случаях. Для DM `group_chat_id` поля = tg_id админа.
        try:
            await FeedbackService.save_relay(
                group_chat_id=target,
                group_message_id=sent.message_id,
                user_tg_id=user_id,
                kind=kind,
            )
        except Exception as e:
            logger.warning(f"Не удалось сохранить FeedbackRelay ({kind}) {target}/{sent.message_id}: {e}")
