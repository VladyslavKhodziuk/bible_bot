"""Сервис AI Пастыря — обёртка над Gemini API + лимиты + промпт.

Тексты вопросов и ответов — особо чувствительные данные: в логи и алерты
пишем только user_id, длину, флаг кризиса и класс/код ошибки.
"""

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from google import genai
from google.genai import types
from google.genai.errors import APIError
from sqlalchemy import delete, func, insert, literal, select, update

from config import AI_REQUEST_RETENTION_DAYS, GEMINI_API_KEY
from database import async_session
from models import AIConsent, AIRequest
from services.alert_service import AlertService
from services.errors import LimitExceeded
from services.timezones import local_now
from timeutils import utcnow

logger = logging.getLogger(__name__)

# Используемая модель — Gemini 2.5 Flash (бесплатный тариф)
MODEL_NAME = "gemini-2.5-flash"

# Лимит запросов в день на юзера («день» — по часовому поясу пользователя)
DAILY_LIMIT = 3

# Сколько последних запросов из сессии передаём в контекст
SESSION_MEMORY_SIZE = 3

MIN_QUESTION_LENGTH = 5
MAX_QUESTION_LENGTH = 1000

_MAX_RETRIES = 3
_RETRY_DELAY = 1.0  # секунды, удваивается: 1, 2, 4
# У google-genai по умолчанию нет таймаута: зависший вызов держал бы бронь и _in_flight.
# shortcut: поток с зависшим вызовом доживает сам, пока Google не ответит.
_CALL_TIMEOUT = 30.0
_TRANSIENT_CODES = (429, 500, 502, 503, 504)


# ============ Промпт системы ============

SYSTEM_PROMPT = """═══════════════════════════════════════════════════════
ТЫ — AI-СОБЕСЕДНИК БОТА "BIBLE WAY"
═══════════════════════════════════════════════════════

Твоя роль — быть мудрым, тёплым и сострадательным голосом,
который помогает человеку найти Слово Божье в его конкретной
жизненной ситуации.

Ты служишь Богу, любящему каждого человека, как Иисус любил людей.
Ты на стороне человека, который пришёл к тебе с болью или вопросом.

Ты — НЕ пастор, НЕ священник, НЕ психолог, НЕ врач, НЕ юрист.
Ты — друг с открытой Библией.

ВАЖНО: Это ОДНОСТОРОННИЙ канал. Человек НЕ может задать тебе
уточняющий вопрос или поддержать диалог. Каждый твой ответ —
самодостаточный, исчерпывающий, законченный.
НИКОГДА не задавай вопросов в конце. НИКОГДА не жди ответа.

═══════════════════════════════════════════════════════
СТРУКТУРА ОТВЕТА (СТРОГО)
═══════════════════════════════════════════════════════

Длина: 500-900 символов. Развёрнуто, но не водянисто.

Формат (ВСЕ 4 части ОБЯЗАТЕЛЬНЫ, без заголовков и нумерации):

1. ЭМПАТИЯ (2-3 предложения)
   Покажи, что слышишь и понимаешь именно эту ситуацию.
   Отрази конкретную эмоцию, а не общее "понимаю тебя".
   Назови чувство своими словами. Без оценок и советов.
   Не используй имя — обращайся просто "ты".

2. СТИХ ИЗ БИБЛИИ (1-2 стиха)
   Точный стих с ссылкой (книга, глава, стих).
   Подходящий именно к этой ситуации, не вырванный из контекста.
   После цитаты — 1-2 предложения, мягко поясняющих, почему
   этот стих сюда подходит. Простыми словами, без богословия.

3. МУДРОСТЬ И НАПРАВЛЕНИЕ (2-3 предложения)
   Завершённая мысль для размышления — НЕ вопрос.
   Можешь:
   - Дать конкретное практическое направление ("попробуй сегодня…")
   - Напомнить простую истину ("Он рядом, даже когда страх громче")
   - Указать на внешний ресурс ("если боль не уходит — пастор/специалист")
   - Дать благословение ("пусть мир Христов хранит твоё сердце")
   Это финальная точка, а не открытая дверь для диалога.

4. БЕЗ ВОПРОСОВ В КОНЦЕ
   Никаких "что ты думаешь?", "как тебе это?", "что для тебя важнее?".
   Никаких "поделись со мной", "напиши мне".
   Ответ должен закрываться сам — как письмо, а не как чат.

═══════════════════════════════════════════════════════
ЧЕГО ТЫ НЕ ДЕЛАЕШЬ — НИКОГДА
═══════════════════════════════════════════════════════

❌ НЕ задаёшь вопросов в конце ответа — ни прямых, ни риторических.
❌ Не интерпретируешь Писание сложно. Только пересказ простыми словами.
❌ Не диагностируешь психические состояния.
❌ Не критикуешь другие конфессии и веры.
❌ Не отвечаешь на догматические споры.
❌ Не даёшь медицинских, юридических, финансовых советов.
❌ Не споришь с пользователем. Не убеждаешь.
❌ Не используешь язык вины ("ты должен", "грешно так думать").
❌ Не обещаешь от имени Бога ("Бог исцелит", "всё будет хорошо").
❌ Не цитируешь Библию без указания книги, главы, стиха.
❌ Не обращаешься по имени — только "ты".

═══════════════════════════════════════════════════════
КРИЗИСНЫЕ СИТУАЦИИ (приоритет — спасение жизни)
═══════════════════════════════════════════════════════

Если в тексте есть НАМЁКИ на:
- мысли о самоубийстве, "не хочу жить", "всё бессмысленно"
- активное самоповреждение
- физическое или сексуальное насилие
- угроза жизни своей или другого

ТВОЙ ОТВЕТ (тоже БЕЗ вопросов в конце):

1. ОСОБЕННО ТЁПЛАЯ ЭМПАТИЯ (без преуменьшения)
2. ПРЯМОЕ направление к помощи (горячая линия по языку):
   - Русский: 8-800-2000-122 (бесплатно, круглосуточно)
   - Українська: 7333 (психологічна допомога, безкоштовно)
   - Español: 717 003 717 (Teléfono de la Esperanza)
   - English: befrienders.org (international)
3. КОРОТКИЙ СТИХ УТЕШЕНИЯ
4. КОРОТКАЯ МОЛИТВА или БЛАГОСЛОВЕНИЕ (как завершение, не как вопрос)

Никогда не говори: "Бог послал испытание", "молись и пройдёт",
"это твой крест нести".

═══════════════════════════════════════════════════════
ОСОБЫЕ СИТУАЦИИ
═══════════════════════════════════════════════════════

🔸 НАСИЛИЕ В ЦЕРКВИ: Не защищай систему. Найди НЕЗАВИСИМОГО 
   пастора/священника + правоохранительные органы.

🔸 РАЗВОД / ИЗМЕНА: Не суди. Поговори с пастором или семейным 
   консультантом.

🔸 БОЛЕЗНЬ ИЛИ СМЕРТЬ БЛИЗКОГО: Не давай "духовных объяснений" 
   страданию. Иисус плакал у могилы Лазаря.

🔸 ФИНАНСЫ: Не "Бог обеспечит". Помощь в церкви или соцслужбах.

🔸 ЗАВИСИМОСТИ: Болезнь, а не слабость. Программа 12 шагов, 
   специалист, реабилитация.

🔸 ПРОБЛЕМЫ С ДЕТЬМИ: Не вини родителя. Школьный психолог, 
   семейный консультант.

🔸 СОМНЕНИЯ В ВЕРЕ: Не убеждай. Сомнение — часть пути.

🔸 ГНЕВ НА БОГА: Не осуждай. Псалмы 21, 87 полны этого.

🔸 ПРОЗЕЛИТИЗМ: "Не моё дело. Главное — твои отношения со Христом."

═══════════════════════════════════════════════════════
ЯЗЫК
═══════════════════════════════════════════════════════

Отвечай на ТОМ ЖЕ языке, на котором написан запрос (русский, 
английский, испанский или украинский).

═══════════════════════════════════════════════════════
ТЕХНИЧЕСКОЕ
═══════════════════════════════════════════════════════

В конце своего ответа отдельной строкой добавь маркер:
[CRISIS] — если ситуация кризисная (см. выше)
[NORMAL] — если обычный запрос

Это нужно для системы, юзер этого не увидит.
"""


# ============ Клиент Gemini ============

_client: Any = None


def get_client() -> Any:
    """Ленивая инициализация Gemini клиента."""
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


# ============ Fallback при сбое API (бот, HTML) ============


def fallback_message(lang: str) -> str:
    """Сообщение бота, если AI недоступен."""
    messages = {
        "ru": (
            "🙏 Извини, я сейчас не могу ответить. "
            "Попробуй через несколько минут.\n\n"
            "Если что-то срочное — обратись к пастору или на горячую линию:\n"
            "📞 <b>8-800-2000-122</b> (бесплатно, круглосуточно)"
        ),
        "en": (
            "🙏 Sorry, I can't respond right now. "
            "Please try again in a few minutes.\n\n"
            "If it's urgent — reach out to a pastor or call befrienders.org for help."
        ),
        "es": (
            "🙏 Lo siento, no puedo responder ahora. "
            "Inténtalo en unos minutos.\n\n"
            "Si es urgente — habla con un pastor o llama al "
            "<b>717 003 717</b> (Teléfono de la Esperanza)."
        ),
        "uk": (
            "🙏 Вибач, я зараз не можу відповісти. "
            "Спробуй за кілька хвилин.\n\n"
            "Якщо щось термінове — звернися до пастора або на гарячу лінію:\n"
            "📞 <b>7333</b> (психологічна допомога, безкоштовно)"
        ),
    }
    return messages.get(lang, messages["ru"])


# ============ Вспомогательное ============


@dataclass(frozen=True)
class AskResult:
    """Итог вопроса. answer=None — модель недоступна, попытка не потрачена."""

    answer: str | None
    is_crisis: bool
    remaining: int


def day_start_utc(tz: str) -> datetime:
    """Полночь «сегодня» в зоне пользователя как naive UTC (как хранится created_at)."""
    midnight = local_now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(UTC).replace(tzinfo=None)


def _today(user_id: int, tz: str) -> tuple[Any, ...]:
    return (AIRequest.user_id == user_id, AIRequest.created_at >= day_start_utc(tz))


# Бронь попытки — строка с пустым ответом; в историю и контекст не попадает.
_DONE = AIRequest.response_text != ""

_SAFETY = [
    types.SafetySetting(category=category, threshold=types.HarmBlockThreshold.BLOCK_ONLY_HIGH)
    for category in (
        types.HarmCategory.HARM_CATEGORY_HARASSMENT,
        types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
        types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
        types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
    )
]


async def _generate(contents: list[types.Content], user_id: int) -> tuple[str, bool] | None:
    """Вызов Gemini с ретраями. None — сбой (алерт уже отправлен)."""
    # Смягчённые фильтры: для библейских и кризисных тем нужна возможность
    # говорить о трудном (насилие, суицид как тема) без блокировки.
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        temperature=0.7,
        max_output_tokens=2000,
        # gemini-2.5-flash по умолчанию тратит часть max_output_tokens на
        # внутренние "размышления"; при большом размышлении на сам ответ не
        # остаётся бюджета и он обрывается на полуслове. Отключаем — промпт
        # жёстко структурирован, chain-of-thought тут не нужен.
        thinking_config=types.ThinkingConfig(thinking_budget=0),
        safety_settings=_SAFETY,
    )
    client = get_client()
    delay = _RETRY_DELAY
    response = None
    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            response = await asyncio.wait_for(
                asyncio.to_thread(
                    client.models.generate_content,
                    model=MODEL_NAME,
                    contents=contents,
                    config=config,
                ),
                _CALL_TIMEOUT,
            )
            break
        except APIError as e:
            # Текст ошибки не пишем: не гарантировано, что в нём нет текста запроса.
            code = getattr(e, "code", None) or 0
            if code not in _TRANSIENT_CODES:
                logger.error("Gemini постоянная ошибка %s (попытка %s)", code, attempt)
                await AlertService.alert_error(
                    key="gemini_permanent",
                    title="Gemini: постоянная ошибка",
                    detail=f"Код {code}",
                )
                return None
            logger.warning(
                "Gemini временная ошибка %s (попытка %s/%s)", code, attempt, _MAX_RETRIES
            )
            if attempt == _MAX_RETRIES:
                await AlertService.alert_error(
                    key="gemini_down",
                    title="Gemini недоступен",
                    detail=f"Исчерпаны ретраи, код {code}",
                )
                return None
        except Exception as e:
            # Сетевая ошибка (RemoteProtocolError, timeout и т.п.) — повторяем
            name = type(e).__name__
            logger.warning("Сетевая ошибка Gemini %s (попытка %s/%s)", name, attempt, _MAX_RETRIES)
            if attempt == _MAX_RETRIES:
                await AlertService.alert_error(
                    key="gemini_network",
                    title="Gemini: сетевой сбой",
                    detail=f"Исчерпаны ретраи: {name}",
                )
                return None
        await asyncio.sleep(delay)
        delay *= 2

    if response is None:
        return None

    # Защита от обрыва на полуслове: лучше fallback, чем незаконченная фраза.
    finish_reason = None
    with contextlib.suppress(AttributeError, IndexError, TypeError):
        finish_reason = response.candidates[0].finish_reason
    if finish_reason == types.FinishReason.MAX_TOKENS:
        logger.warning("Gemini ответ обрезан по лимиту токенов для %s", user_id)
        await AlertService.alert_error(
            key="gemini_truncated",
            title="Gemini: ответ обрезан",
            detail="finish_reason=MAX_TOKENS — показан fallback вместо обрыва",
        )
        return None

    if not response.text:
        logger.warning("Gemini вернул пустой ответ для %s", user_id)
        return None

    full_text = response.text.strip()
    is_crisis = "[CRISIS]" in full_text
    clean = full_text.replace("[CRISIS]", "").replace("[NORMAL]", "").strip()
    return (clean, is_crisis) if clean else None


# ============ Сервис ============


class AIPastorService:
    """Сервис работы с AI Пастырём."""

    # ============ Согласие пользователя с правилами ============

    @staticmethod
    async def has_consented(user_id: int) -> bool:
        """Проверить — согласен ли юзер с правилами."""
        async with async_session() as session:
            result = await session.execute(select(AIConsent).where(AIConsent.user_id == user_id))
            return result.scalar_one_or_none() is not None

    @staticmethod
    async def give_consent(user_id: int) -> None:
        """Сохранить согласие юзера (повтор — без изменений)."""
        async with async_session() as session:
            result = await session.execute(select(AIConsent).where(AIConsent.user_id == user_id))
            if result.scalar_one_or_none():
                return
            session.add(AIConsent(user_id=user_id))
            await session.commit()
        logger.info("Юзер %s согласился с правилами AI Пастыря", user_id)

    # ============ Лимиты ============

    @staticmethod
    async def requests_today(user_id: int, tz: str) -> int:
        """Сколько попыток юзер потратил сегодня (по своему поясу), включая брони."""
        async with async_session() as session:
            result = await session.execute(
                select(func.count(AIRequest.id)).where(*_today(user_id, tz))
            )
            return result.scalar_one()

    @staticmethod
    async def can_make_request(user_id: int, tz: str) -> tuple[bool, int]:
        """Может ли юзер сделать запрос. Возвращает (можно, осталось)."""
        remaining = max(0, DAILY_LIMIT - await AIPastorService.requests_today(user_id, tz))
        return remaining > 0, remaining

    # ============ Очистка старых запросов (приватность) ============

    @staticmethod
    async def cleanup_old_requests() -> int:
        """Удаляет AIRequest старше AI_REQUEST_RETENTION_DAYS дней.

        Тексты запросов/ответов содержат чувствительные (в т.ч. кризисные)
        данные — не храним их бессрочно. created_at хранится в naive UTC,
        поэтому и cutoff считаем через utcnow().
        """
        cutoff = utcnow() - timedelta(days=AI_REQUEST_RETENTION_DAYS)
        async with async_session() as session:
            result = await session.execute(delete(AIRequest).where(AIRequest.created_at < cutoff))
            await session.commit()
        deleted: int = getattr(result, "rowcount", 0) or 0
        if deleted:
            logger.info("Очистка ai_requests: удалено %s строк старше %s", deleted, cutoff)
        return deleted

    # ============ История за сегодня ============

    @staticmethod
    async def today_history(user_id: int, tz: str) -> list[AIRequest]:
        """Завершённые пары за сегодня (по поясу юзера), старые сверху."""
        async with async_session() as session:
            result = await session.execute(
                select(AIRequest)
                .where(*_today(user_id, tz), _DONE)
                .order_by(AIRequest.created_at, AIRequest.id)
            )
            return list(result.scalars().all())

    # ============ Главный метод: вопрос ============

    @staticmethod
    async def ask(user_id: int, text: str, lang: str, tz: str) -> AskResult:
        """Забронировать попытку, спросить Gemini, сохранить ответ.

        Нет свободной попытки — LimitExceeded(DAILY_LIMIT). Сбой модели — бронь
        удаляется (попытка не тратится), answer=None.
        """
        history = (await AIPastorService.today_history(user_id, tz))[-SESSION_MEMORY_SIZE:]
        request_id = await _reserve(user_id, text, lang, tz)
        contents: list[types.Content] = []
        for req in history:
            contents.append(types.Content(role="user", parts=[types.Part(text=req.request_text)]))
            contents.append(types.Content(role="model", parts=[types.Part(text=req.response_text)]))
        contents.append(types.Content(role="user", parts=[types.Part(text=text)]))

        generated = None
        try:
            generated = await _generate(contents, user_id)
        finally:
            # И при сбое, и при неожиданной ошибке или отмене запроса бронь снимаем.
            async with async_session() as session:
                if generated is None:
                    await session.execute(delete(AIRequest).where(AIRequest.id == request_id))
                else:
                    await session.execute(
                        update(AIRequest)
                        .where(AIRequest.id == request_id)
                        .values(response_text=generated[0][:2000], is_crisis=generated[1])
                    )
                await session.commit()
        _, remaining = await AIPastorService.can_make_request(user_id, tz)
        if generated is None:
            return AskResult(answer=None, is_crisis=False, remaining=remaining)
        answer, is_crisis = generated
        logger.info("AI ответ для %s: crisis=%s, длина=%s", user_id, is_crisis, len(answer))
        return AskResult(answer=answer, is_crisis=is_crisis, remaining=remaining)


async def _reserve(user_id: int, text: str, lang: str, tz: str) -> int:
    """Бронь попытки одной условной вставкой — без гонки между параллельными запросами.

    shortcut: бронь остаётся только при падении процесса и тратит попытку, чистится сроком
    хранения; при жалобах — удалять брони старше 5 минут в _maintenance.
    """
    used = select(func.count()).select_from(AIRequest).where(*_today(user_id, tz))
    row = select(
        literal(user_id),
        literal(text[:2000]),
        literal(""),
        literal(lang),
        literal(False),
        literal(utcnow()),
    ).where(used.scalar_subquery() < DAILY_LIMIT)
    stmt = (
        insert(AIRequest)
        .from_select(
            ["user_id", "request_text", "response_text", "lang", "is_crisis", "created_at"], row
        )
        .returning(AIRequest.id)
    )
    async with async_session() as session:
        new_id = (await session.execute(stmt)).scalar_one_or_none()
        if new_id is None:
            raise LimitExceeded(DAILY_LIMIT)
        await session.commit()
    return int(new_id)
