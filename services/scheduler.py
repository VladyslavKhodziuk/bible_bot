"""Планировщик уведомлений: стих дня + план чтения."""
import asyncio
import html
import logging
from datetime import datetime

import psutil

from aiogram import Bot
from aiogram.exceptions import (
    TelegramForbiddenError, TelegramNetworkError, TelegramRetryAfter, TelegramServerError,
)
from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardRemove
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select, or_

import database
from database import async_session
from models import User, PlanProgress
from services.bible_service import BibleService
from services.plan_service import PlanService
from services.prayer_service import PrayerService
from services.counter_display import (
    format_counter_indicator,
)
from services.analytics_service import AnalyticsService
from services.alert_service import AlertService
from services.ai_pastor_service import AIPastorService
from services.prayer_request_service import PrayerRequestService
from services.timezones import local_hhmm, local_today
from services.i18n import t
from services.share import prayer_share_link_html
from services.user_service import UserService
from services.webapp_link import app_button, app_markup
from config import (
    REPORT_CHAT_ID, REPORT_TIME, ADMIN_IDS, MONTHLY_REPORT_DAY, CLEANUP_DAY,
    ALERT_MEM_THRESHOLD, ALERT_DISK_THRESHOLD,
)

logger = logging.getLogger(__name__)

# Сбои Telegram, означающие проблему инфраструктуры (а не «юзер заблокировал
# бота» — то нормально и алерта не требует). Только эти классы дают алерт.
_INFRA_TG_ERRORS = (TelegramNetworkError, TelegramServerError, TelegramRetryAfter)

# Сколько дней простоя в плане до мягкого напоминания в ежедневном пуше.
_PLAN_NUDGE_AFTER_DAYS = 3

# Идущие рассылки. Ссылки держим, иначе asyncio может собрать задачу сборщиком мусора.
_deliveries: set[asyncio.Task] = set()


async def _alert_if_infra(exc: Exception, context: str) -> None:
    """Шлёт алерт, только если сбой отправки относится к инфраструктуре."""
    if isinstance(exc, _INFRA_TG_ERRORS):
        await AlertService.alert_error(
            key=f"telegram_infra:{type(exc).__name__}",
            title="Сбой отправки в Telegram",
            detail=f"{context}: {type(exc).__name__}: {exc}",
        )


async def _unsubscribe(tg_id: int) -> None:
    """Выключить все пуши юзеру, который заблокировал бота или удалил аккаунт."""
    await UserService.set_notifications(tg_id, enabled=False)
    await UserService.set_prayer_notifications(tg_id, enabled=False)
    await PlanService.disable_all_notifications(tg_id)


async def _deliver(bot: Bot, tg_id: int, kind: str, context: str, **kwargs) -> bool:
    """Отправить пуш: один повтор при RetryAfter, отписка при блокировке бота. True — доставлено."""
    try:
        try:
            await bot.send_message(chat_id=tg_id, parse_mode="HTML", **kwargs)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
            await bot.send_message(chat_id=tg_id, parse_mode="HTML", **kwargs)
    except TelegramForbiddenError as e:
        AnalyticsService.record(tg_id, kind, "error")
        # shortcut: различаем по тексту ошибки Telegram (кода нет); сменят текст — снова начнём отписывать.
        if "can't initiate conversation" in str(e):
            # Открыл Mini App без /start: писать нельзя, но пуши не выключаем навсегда.
            logger.info(f"{context}: юзер {tg_id} не начинал диалог с ботом, пропускаем")
            return False
        logger.info(f"{context}: юзер {tg_id} недоступен ({e}), отключаем пуши")
        await _unsubscribe(tg_id)
        return False
    except Exception as e:
        logger.warning(f"{context}: не удалось отправить юзеру {tg_id}: {e}")
        AnalyticsService.record(tg_id, kind, "error")
        await _alert_if_infra(e, context)
        return False
    logger.info(f"{context}: отправлено юзеру {tg_id}")
    AnalyticsService.record(tg_id, kind, "notif")
    return True


# ============ Разовая рассылка о переезде в Mini App ============

MOVED_BROADCAST_KEY = "2026-12_moved_broadcast"
_BROADCAST_PAUSE = 0.05  # ~20 сообщений в секунду — ниже общего лимита Telegram (~30/с)
# Идущая рассылка (состояние процесса; бот — один процесс, см. CLAUDE.md «Single process only»).
_broadcast_task: asyncio.Task | None = None


def start_moved_broadcast(bot: Bot, admin_id: int) -> str:
    """Запустить рассылку фоном: "started", "running" (уже идёт) или "done" (уже была)."""
    global _broadcast_task
    if MOVED_BROADCAST_KEY in database.applied_migrations():
        return "done"
    if _broadcast_task is not None and not _broadcast_task.done():
        return "running"
    _broadcast_task = asyncio.create_task(_broadcast_moved(bot, admin_id))
    return "started"


async def _broadcast_moved(bot: Bot, admin_id: int) -> None:
    """Всем пользователям — «переехал» с ReplyKeyboardRemove (убирает старую reply-клавиатуру)."""
    async with async_session() as session:
        users = (await session.execute(select(User.tg_id, User.lang).order_by(User.tg_id))).all()
    sent = failed = 0
    for tg_id, lang in users:
        try:
            ok = await _deliver(
                bot, tg_id, "broadcast_moved", "рассылка о переезде",
                text=t("moved.text", lang) + "\n\n" + t("moved.menu_hint", lang),
                reply_markup=ReplyKeyboardRemove(),
            )
        except Exception as e:  # сбой на одном (например, БД при отписке) не обрывает рассылку
            logger.warning(f"рассылка о переезде: сбой на юзере {tg_id}: {type(e).__name__}")
            ok = False
        sent, failed = sent + ok, failed + (not ok)
        await asyncio.sleep(_BROADCAST_PAUSE)
    # shortcut: метка пишется в конце — рестарт посреди рассылки повторит её всем, кто уже получил.
    database.mark_migration(MOVED_BROADCAST_KEY)
    logger.info(f"Рассылка о переезде: отправлено {sent}, ошибок {failed}")
    try:
        await bot.send_message(admin_id, f"Рассылка о переезде: отправлено {sent}, ошибок {failed}")
    except Exception as e:
        logger.warning(f"Отчёт о рассылке не доставлен админу {admin_id}: {e}")


# ============ Отправка стиха дня ============

async def _send_verse_to_user(bot: Bot, user: User) -> None:
    """Отправить стих дня одному юзеру.

    День со Словом НЕ засчитывается на отправке — это сделает явный тап
    кнопки «Прочитал» (callback verse:read в handlers/verse.py), иначе пуш
    инкрементил бы счётчик даже когда юзер сообщение не открывал.
    """
    verse = BibleService.get_verse_of_day(user.translation)
    if not verse:
        return

    # Текущее значение счётчика — без инкремента, только для отображения.
    # Чтобы юзер видел, частью какой серии станет этот стих, если он его засчитает.
    book_name = BibleService.get_book_name(verse["abbrev"], user.lang)
    reference = t(
        "verse.reference",
        user.lang,
        book=book_name,
        chapter=verse["chapter"],
        verse=verse["verse"],
    )

    counter_line = format_counter_indicator(user.current_streak, user.lang)

    parts = []
    if counter_line:
        parts.append(counter_line)
        parts.append("")
    parts.append(t("verse.daily_push_intro", user.lang))
    parts.append(reference)
    parts.append("")
    parts.append(f"<i>{verse['text']}</i>")
    parts.append("")
    parts.append(t("verse.counter.activity_cta", user.lang))
    text = "\n".join(parts)

    markup = app_markup(
        t("verse.open_chapter", user.lang), f"/bible/read/{verse['abbrev']}/{verse['chapter']}"
    )
    await _deliver(
        bot, user.tg_id, "notif_verse", "рассылка стиха дня", text=text, reply_markup=markup,
    )


# ============ Отправка молитвы дня ============

async def _send_prayer_to_user(bot: Bot, user: User) -> None:
    """Отправить юзеру карточку «молитвы на сегодня» с кнопкой «Аминь» и share-ссылкой."""
    from services.bot_meta import get_bot_username

    # Привязка к дню года считается по ЛОКАЛЬНОЙ дате пользователя, чтобы у границы
    # суток разные часовые пояса получали молитву своего дня (не серверного).
    prayer = PrayerService.get_prayer_of_day(
        user.lang, user.translation, target_date=local_today(user.timezone)
    )
    if not prayer:
        return

    greeting = t("pray.notif.push_greeting", user.lang)
    bot_username = await get_bot_username(bot)

    parts = [
        greeting,
        "",
        f"<b>{html.escape(prayer['title'])}</b>",
        "",
        f"<i>«{prayer['text']}»</i>",
    ]
    if prayer.get("ref"):
        ref = prayer["ref"]
        parts.append("")
        parts.append(t(
            "pray.verse_line",
            user.lang,
            book=ref["book"],
            chapter=ref["chapter"],
            verse=ref["verse"],
            verse_text=ref["text"],
        ))
    parts.append("")
    parts.append(t("pray.counter.activity_cta", user.lang))
    share = prayer_share_link_html(prayer, user.lang, bot_username)
    if share:
        parts.append("")
        parts.append(share)
    text_body = "\n".join(parts)

    await _deliver(
        bot, user.tg_id, "notif_prayer", "рассылка молитвы дня",
        text=text_body, reply_markup=app_markup(t("pray.notif.push_open", user.lang), "/prayers"),
        disable_web_page_preview=True,
    )


# ============ Отправка плана чтения ============

def _plan_block(user: User, progress: PlanProgress) -> list[str] | None:
    """Строки пуша про один план; None — плана или чтений на этот день нет."""
    if not PlanService.get_plan(progress.plan_id):
        return None
    readings = PlanService.get_day_readings(progress.plan_id, progress.current_day)
    if not readings:
        return None

    plan_name = PlanService.get_plan_name(progress.plan_id, user.lang)
    parts = [t("plan.push_title", user.lang, name=plan_name)]

    # Мягкий nudge при простое: если последняя отметка была давно (в зоне юзера),
    # бережно напоминаем, не упрекая. Не показываем тем, кто ещё ни дня не отмечал.
    if progress.last_completion_date is not None:
        days_idle = (local_today(user.timezone) - progress.last_completion_date).days
        if days_idle >= _PLAN_NUDGE_AFTER_DAYS:
            parts.append("")
            parts.append(t("plan.nudge", user.lang, days=days_idle))

    parts += ["", t("plan.push_today", user.lang, day=progress.current_day)]
    for r in readings:
        book_name = BibleService.get_book_name(r["abbrev"], user.lang)
        parts.append(t("plan.push_reading", user.lang, book=book_name, chapter=r["chapter"]))
    return parts


async def _send_plans_to_user(bot: Bot, user: User, progresses: list[PlanProgress]) -> None:
    """Пуш о планах чтения на сегодня: один план — как раньше, несколько — одно сообщение.

    Несколько планов в одну минуту объединяем, чтобы не слать юзеру 2–3 пуша подряд.
    """
    items = [(p, block) for p in progresses if (block := _plan_block(user, p))]
    if not items:
        return

    # Кнопка ведёт на экран прогресса плана в приложении; у нескольких планов — по кнопке на план.
    if len(items) == 1:
        progress, block = items[0]
        text = "\n".join(block)
        labels = [t("plan.menu_button", user.lang)]
        context = f"рассылка плана {progress.plan_id}, день {progress.current_day}"
    else:
        text = "\n\n".join("\n".join(block) for _, block in items)
        labels = [f"📖 {PlanService.get_plan_name(p.plan_id, user.lang)}" for p, _ in items]
        context = "рассылка планов " + ",".join(str(p.plan_id) for p, _ in items)
    buttons = [
        app_button(label, f"/plans/progress/{p.id}") for label, (p, _) in zip(labels, items)
    ]
    markup = (
        InlineKeyboardMarkup(inline_keyboard=[[b] for b in buttons if b]) if any(buttons) else None
    )

    await _deliver(bot, user.tg_id, "notif_plan", context, text=text, reply_markup=markup)


# ============ Health-check ресурсов ============

async def _health_check() -> None:
    """Раз в минуту проверяет RAM и диск; алертит при превышении порога.

    Троттлинг алертов (по ключу) живёт в AlertService, поэтому при длительной
    перегрузке админ получит одно сообщение, а не по одному каждую минуту.
    """
    try:
        mem_percent = psutil.virtual_memory().percent
        disk_percent = psutil.disk_usage(".").percent
    except Exception as e:
        logger.warning(f"Health-check не смог прочитать метрики: {e}")
        return

    if mem_percent >= ALERT_MEM_THRESHOLD:
        await AlertService.alert_error(
            key="health_mem",
            title="Высокая нагрузка на память",
            detail=f"RAM занято {mem_percent:.0f}% (порог {ALERT_MEM_THRESHOLD:.0f}%)",
        )
    if disk_percent >= ALERT_DISK_THRESHOLD:
        await AlertService.alert_error(
            key="health_disk",
            title="Заканчивается место на диске",
            detail=f"Диск занят {disk_percent:.0f}% (порог {ALERT_DISK_THRESHOLD:.0f}%)",
        )


# ============ Главная функция планировщика (каждую минуту) ============

async def send_daily_verses(bot: Bot):
    """
    Запускается каждую минуту. Проверяет:
    1. Кому пора слать стих дня
    2. Кому пора слать план чтения
    """
    # === 1. Стих дня (по часовому поясу пользователя) ===
    # Берём различные пояса среди подписанных юзеров и для каждого считаем его
    # локальное HH:MM — фильтрация в SQL по индексу (timezone, notification_time),
    # без выгрузки всех подписчиков каждую минуту.
    verse_users = []
    async with async_session() as session:
        tzs = (await session.execute(
            select(User.timezone)
            .where(User.notifications_enabled == True)
            .distinct()
        )).scalars().all()
        for tz in tzs:
            local_time = local_hhmm(tz)
            rows = (await session.execute(
                select(User).where(
                    User.notifications_enabled == True,
                    User.timezone == tz,
                    User.notification_time == local_time,
                )
            )).scalars().all()
            verse_users.extend(rows)

    # === 2. План чтения (по часовому поясу пользователя) ===
    plan_rows = []
    async with async_session() as session:
        tzs = (await session.execute(
            select(User.timezone)
            .join(PlanProgress, PlanProgress.user_id == User.tg_id)
            .where(
                PlanProgress.status == "active",
                PlanProgress.notification_enabled == True,
            )
            .distinct()
        )).scalars().all()
        for tz in tzs:
            local_time = local_hhmm(tz)
            today_local = local_today(tz)
            # Идемпотентность: если день плана уже отмечен пройденным сегодня
            # (в локальной TZ юзера) — пуш не шлём. Иначе после утреннего
            # прохождения дня вечером прилетал бы пуш на следующий день.
            rows = (await session.execute(
                select(PlanProgress, User)
                .join(User, User.tg_id == PlanProgress.user_id)
                .where(
                    PlanProgress.status == "active",
                    PlanProgress.notification_enabled == True,
                    PlanProgress.notification_time == local_time,
                    User.timezone == tz,
                    or_(
                        PlanProgress.last_completion_date.is_(None),
                        PlanProgress.last_completion_date != today_local,
                    ),
                )
            )).all()
            plan_rows.extend(rows)

    # === 3. Молитва дня (по часовому поясу пользователя) ===
    prayer_users = []
    async with async_session() as session:
        tzs = (await session.execute(
            select(User.timezone)
            .where(User.prayer_notifications_enabled == True)
            .distinct()
        )).scalars().all()
        for tz in tzs:
            local_time = local_hhmm(tz)
            today_local = local_today(tz)
            # Идемпотентность: если «Аминь» уже нажат сегодня (в локальной TZ
            # юзера) — пуш молитвы не шлём. Зеркало проверки в handlers.pray.
            rows = (await session.execute(
                select(User).where(
                    User.prayer_notifications_enabled == True,
                    User.timezone == tz,
                    User.prayer_notification_time == local_time,
                    or_(
                        User.last_prayer_date.is_(None),
                        User.last_prayer_date != today_local,
                    ),
                )
            )).scalars().all()
            prayer_users.extend(rows)

    # Отправка — фоновой задачей: тик длиной в секунды не срывает следующий,
    # даже если рассылка на тысячи юзеров идёт дольше минуты.
    if verse_users or plan_rows or prayer_users:
        task = asyncio.create_task(_send_all(bot, verse_users, plan_rows, prayer_users))
        _deliveries.add(task)
        task.add_done_callback(_deliveries.discard)


async def _maintenance(bot: Bot) -> None:
    """Каждую минуту: аналитика, health-check, а в REPORT_TIME — отчёты и чистка.

    Отдельная задача APScheduler, чтобы сбой выборки получателей рассылки её не отменял.
    """
    # Время сервера: отчёты — ops-задача в одном поясе. Пуши юзерам матчим по ИХ поясу.
    current_time = datetime.now().strftime("%H:%M")

    # === 4. Аналитика: сбрасываем буфер событий в БД ===
    await AnalyticsService.flush()

    # === 4.5. Health-check ресурсов сервера ===
    await _health_check()

    # === 5. Отчёты и обслуживание (раз в сутки, в REPORT_TIME) ===
    if current_time == REPORT_TIME:
        today = datetime.now().day
        await send_activity_report(bot)  # ежедневный за 24ч
        if today == MONTHLY_REPORT_DAY:
            await send_activity_report(bot, monthly=True)
        if today == CLEANUP_DAY:
            await AnalyticsService.cleanup_old_aggregates()
        # Приватность: чистим старые тексты AI-запросов. После отчётов, чтобы
        # месячный отчёт успел учесть запросы до их удаления.
        await AIPastorService.cleanup_old_requests()
        await PrayerRequestService.purge_deleted()


async def _send_all(bot: Bot, verse_users, plan_rows, prayer_users) -> None:
    """Разослать собранные тиком пуши; ошибка одного юзера не останавливает остальных."""
    for user in verse_users:
        try:
            await _send_verse_to_user(bot, user)
        except Exception as e:
            logger.warning(f"Ошибка стиха дня для {user.tg_id}: {e}")
    by_user: dict[int, tuple[User, list[PlanProgress]]] = {}
    for progress, user in plan_rows:
        by_user.setdefault(user.tg_id, (user, []))[1].append(progress)
    for user, progresses in by_user.values():
        try:
            await _send_plans_to_user(bot, user, progresses)
        except Exception as e:
            logger.warning(f"Ошибка плана для {user.tg_id}: {e}")
    for user in prayer_users:
        try:
            await _send_prayer_to_user(bot, user)
        except Exception as e:
            logger.warning(f"Ошибка молитвы дня для {user.tg_id}: {e}")


# ============ Отчёты активности ============

def _report_targets() -> list[int]:
    """Куда слать отчёт: группа REPORT_CHAT_ID или личка администраторам."""
    return [REPORT_CHAT_ID] if REPORT_CHAT_ID else list(ADMIN_IDS)


async def send_activity_report(bot: Bot, monthly: bool = False):
    """Строит и шлёт сводку активности (за сутки или за месяц) в REPORT_CHAT_ID
    (или в личку администраторам, если группа не задана)."""
    try:
        if monthly:
            text = await AnalyticsService.build_monthly_report()
        else:
            text = await AnalyticsService.build_daily_report()
    except Exception as e:
        logger.error(f"Не удалось построить отчёт активности (monthly={monthly}): {e}")
        return

    targets = _report_targets()
    if not targets:
        logger.warning("Отчёт не отправлен: не задан REPORT_CHAT_ID и нет ADMIN_IDS")
        return

    for chat_id in targets:
        try:
            await bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML")
            logger.info(f"Отчёт активности отправлен в {chat_id} (monthly={monthly})")
        except Exception as e:
            logger.warning(f"Не удалось отправить отчёт в {chat_id}: {e}")


# ============ Регистрация планировщика ============

def setup_scheduler(bot: Bot) -> AsyncIOScheduler:
    """Создаёт и запускает планировщик задач."""
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        send_daily_verses,
        trigger="cron",
        minute="*",  # каждую минуту
        args=[bot],
        # Тик, запущенный с опозданием (занятый event loop), ещё в своей минуте.
        misfire_grace_time=30,
    )
    scheduler.add_job(_maintenance, trigger="cron", minute="*", args=[bot], misfire_grace_time=30)
    scheduler.start()
    logger.info("Планировщик запущен (каждую минуту)")
    return scheduler