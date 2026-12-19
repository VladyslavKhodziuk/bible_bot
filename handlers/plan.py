from config import DEFAULT_LANG
import logging
from datetime import timedelta

from aiogram import Router, F
from aiogram.types import CallbackQuery

from services.user_service import UserService
from services.plan_service import MAX_ACTIVE_PLANS, PlanService
from services.errors import Conflict, LimitExceeded
from services.bible_service import BibleService
from services.counter_service import CounterService
from services.counter_display import format_counter_indicator, get_plan_milestone_message
from services.timezones import local_today
from services.bot_meta import get_bot_username
from services.share import build_share_url
from services.i18n import t
from services.plan_text import (
    active_plan_text,
    reading_text,
    plan_finished_text,
    day_done_text,
    collapse_history,
    history_text,
)
from keyboards.plan import (
    plan_list_keyboard,
    plan_preview_keyboard,
    active_plan_keyboard,
    change_confirm_keyboard,
    completed_keyboard,
    notification_settings_keyboard,
    time_picker_keyboard,
    reading_mode_keyboard,
    day_done_keyboard,
    history_keyboard,
)

logger = logging.getLogger(__name__)
router = Router()


# ============ Главный вход ============

@router.callback_query(F.data == "plan")
async def open_plan(callback: CallbackQuery):
    """Открыть план: список или активный."""
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return
    lang = user.lang

    active = await PlanService.get_active(callback.from_user.id)

    if not active:
        await _show_plan_list(callback, lang)
    else:
        await _show_active_plan(callback, active, lang)


@router.callback_query(F.data.startswith("plan:open:"))
async def open_plan_by_id(callback: CallbackQuery):
    """Открыть конкретный план (кнопка объединённого пуша): он становится «текущим»."""
    try:
        progress_id = int(callback.data.split(":")[2])
    except (ValueError, IndexError):
        await callback.answer("⚠️", show_alert=True)
        return
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return
    if not await PlanService.touch(callback.from_user.id, progress_id):
        await callback.answer(t("plan.not_found_alert", user.lang), show_alert=True)
        return
    callback.data = "plan"
    await open_plan(callback)


async def _show_plan_list(callback: CallbackQuery, lang: str):
    """Список доступных планов."""
    text = (
        f"{t('plan.no_active_title', lang)}\n\n"
        f"{t('plan.no_active_intro', lang)}"
    )
    await callback.message.edit_text(
        text,
        reply_markup=plan_list_keyboard(lang)
    )
    await callback.answer()


# ============ Превью плана ============

@router.callback_query(F.data.startswith("plan:preview:"))
async def preview_plan(callback: CallbackQuery):
    """Описание плана перед активацией."""
    plan_id = callback.data.split(":")[2]
    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    plan = PlanService.get_plan(plan_id)
    if not plan:
        await callback.answer("⚠️", show_alert=True)
        return

    emoji = plan.get("emoji", "📖")
    name = PlanService.get_plan_name(plan_id, lang)
    description = PlanService.get_plan_description(plan_id, lang)
    duration = plan.get("duration_days", 0)

    first_day_readings = PlanService.get_day_readings(plan_id, 1)
    first_day_lines = []
    for r in first_day_readings:
        book_name = BibleService.get_book_name(r["abbrev"], lang)
        first_day_lines.append(f"  • {book_name} {r['chapter']}")
    first_day_text = "\n".join(first_day_lines)

    # Прогноз даты завершения, если начать сегодня (темп — день в сутки)
    tz = user.timezone if user else "UTC"
    finish_date = local_today(tz) + timedelta(days=duration)
    eta_str = finish_date.strftime("%d.%m.%Y")

    parts = [
        t("plan.preview_title", lang, emoji=emoji, name=name),
        "",
        t("plan.preview_duration", lang, days=duration),
        t("plan.preview_eta", lang, date=eta_str),
        "",
        t("plan.preview_description", lang, description=description),
        "",
        t("plan.preview_first_day", lang),
        first_day_text,
    ]
    text = "\n".join(parts)

    await callback.message.edit_text(
        text,
        reply_markup=plan_preview_keyboard(plan_id, lang)
    )
    await callback.answer()


# ============ Активация плана ============

@router.callback_query(F.data.startswith("plan:activate:"))
async def activate_plan(callback: CallbackQuery):
    """Активировать выбранный план."""
    plan_id = callback.data.split(":")[2]
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return
    lang = user.lang

    plan = PlanService.get_plan(plan_id)
    if not plan:
        await callback.answer("⚠️", show_alert=True)
        return

    try:
        progress = await PlanService.activate(callback.from_user.id, plan_id)
    except LimitExceeded:
        await callback.answer(t("plan.limit_alert", lang, max=MAX_ACTIVE_PLANS), show_alert=True)
        return
    except Conflict:
        await callback.answer(t("plan.already_active_alert", lang), show_alert=True)
        return
    logger.info(f"Юзер {callback.from_user.id} активировал план {plan_id}")

    await _show_active_plan(callback, progress, lang)


# ============ Экран активного плана ============

async def _show_active_plan(callback: CallbackQuery, progress, lang: str):
    """Главный экран активного плана с прогресс-баром."""
    plan = PlanService.get_plan(progress.plan_id)
    if not plan:
        await PlanService.abandon(callback.from_user.id)
        await _show_plan_list(callback, lang)
        return

    today_readings = PlanService.get_day_readings(progress.plan_id, progress.current_day)

    book_names_map = {}
    for r in today_readings:
        if r["abbrev"] not in book_names_map:
            book_names_map[r["abbrev"]] = BibleService.get_book_name(r["abbrev"], lang)

    user = await UserService.get(callback.from_user.id)
    tz = user.timezone if user else "UTC"
    counter_line = format_counter_indicator(user.current_streak, lang) if user else ""

    # День уже отмечен сегодня? Тогда экран в состоянии «на сегодня всё»,
    # а чтения current_day относятся уже к следующему дню — их не показываем.
    completed_today = not await PlanService.can_complete_today(
        callback.from_user.id, today=local_today(tz)
    )

    text = active_plan_text(
        progress, lang, today_readings, book_names_map,
        counter_line, completed_today, tz,
    )

    await callback.message.edit_text(
        text,
        reply_markup=active_plan_keyboard(
            today_readings, lang, book_names_map, completed_today=completed_today
        )
    )
    await callback.answer()


# ============ Изолированный режим чтения ============

@router.callback_query(F.data.startswith("plan:read:"))
async def read_in_plan_mode(callback: CallbackQuery):
    """
    Открыть главу плана в изолированном режиме.
    callback_data: plan:read:N или plan:read:N:pP (N — индекс чтения, P — страница)
    """
    parts = callback.data.split(":")
    try:
        reading_idx = int(parts[2])
    except (ValueError, IndexError):
        await callback.answer("⚠️", show_alert=True)
        return

    page = 1
    if len(parts) >= 4 and parts[3].startswith("p"):
        try:
            page = int(parts[3][1:])
        except ValueError:
            page = 1

    await _show_reading(callback, reading_idx, page)


@router.callback_query(F.data == "plan:next_reading")
async def next_reading(callback: CallbackQuery):
    """Переход к следующей главе текущего дня."""
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return

    progress = await PlanService.get_active(callback.from_user.id)
    if not progress:
        await callback.answer("⚠️", show_alert=True)
        return

    today_readings = PlanService.get_day_readings(progress.plan_id, progress.current_day)
    next_idx = progress.current_reading_idx + 1

    # Если вышли за границы — переходим на последнюю
    if next_idx >= len(today_readings):
        next_idx = len(today_readings) - 1

    await _show_reading(callback, next_idx)


async def _show_reading(callback: CallbackQuery, reading_idx: int, page: int = 1):
    """
    Внутренняя функция показа главы плана. Используется и при прямом клике
    на главу, и при переходе "следующая глава".

    Чтение доступно всегда (в т.ч. по кнопке из старого пуша). Повторную
    *отметку* дня сдерживает mark_done, а не вход в текст.

    Длинные главы (напр. Псалом 119) листаются страницами через
    BibleService.paginate_chapter — так текст не обрезается и не рвёт HTML.
    """
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return
    lang = user.lang

    progress = await PlanService.get_active(callback.from_user.id)
    if not progress:
        await callback.answer("⚠️", show_alert=True)
        return

    today_readings = PlanService.get_day_readings(progress.plan_id, progress.current_day)
    if not today_readings:
        await callback.answer("⚠️", show_alert=True)
        return

    if reading_idx < 0 or reading_idx >= len(today_readings):
        await callback.answer("⚠️", show_alert=True)
        return

    reading = today_readings[reading_idx]

    # Запоминаем позицию чтения внутри дня
    await PlanService.set_reading_index(callback.from_user.id, reading_idx)

    chapter_data = BibleService.get_chapter(reading["abbrev"], reading["chapter"], user.translation)
    if not chapter_data:
        await callback.answer("⚠️", show_alert=True)
        return

    # Разбиваем главу на страницы под лимит Telegram
    pages = BibleService.paginate_chapter(chapter_data)
    if page < 1 or page > len(pages):
        page = 1

    text = reading_text(progress, lang, reading_idx, today_readings, chapter_data, pages, page)

    is_last = (reading_idx == len(today_readings) - 1)

    await callback.message.edit_text(
        text,
        reply_markup=reading_mode_keyboard(
            reading_idx, len(today_readings), is_last, lang,
            page=page, total_pages=len(pages),
        )
    )
    await callback.answer()


# ============ Отметить день как прочитанный ============

@router.callback_query(F.data == "plan:mark_done")
async def mark_done(callback: CallbackQuery):
    """Отметить день — финальная кнопка."""
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return
    lang = user.lang

    # Отмечаем день в плане (день считаем в зоне пользователя — как и стрик)
    result, current_day, total_days, milestone = await PlanService.mark_day_complete(
        callback.from_user.id, today=local_today(user.timezone)
    )

    if result == "no_active":
        await callback.answer("⚠️", show_alert=True)
        return

    if result == "already_today":
        # Уже отмечал сегодня — toast и остаёмся на месте (стрик не трогаем)
        await callback.answer(
            t("plan.already_today_alert", lang),
            show_alert=True,
        )
        return

    # День реально засчитан — теперь засчитываем день со Словом
    await CounterService.touch(callback.from_user.id)

    if result == "plan_finished":
        # Поздравление с завершением плана
        finished = await PlanService.get_last_completed(callback.from_user.id)
        plan_id = finished.plan_id if finished else ""
        text = plan_finished_text(plan_id, lang)

        # Декоративная кнопка «Поделиться» (если username бота доступен)
        bot_username = await get_bot_username(callback.bot)
        share_url = None
        if bot_username:
            name = PlanService.get_plan_name(plan_id, lang)
            share_text = t("plan.completed_share_text", lang, name=name)
            share_url = build_share_url(share_text, f"https://t.me/{bot_username}")

        await callback.message.edit_text(
            text,
            reply_markup=completed_keyboard(lang, share_url=share_url)
        )
        await callback.answer()
        return

    # result == "completed" — день засчитан, план продолжается
    updated = await PlanService.get_active(callback.from_user.id)
    # Поздравление с прохождением вехи 25/50/75 %
    milestone_msg = get_plan_milestone_message(milestone, lang) if milestone else None
    text = day_done_text(updated, current_day, milestone_msg, lang)

    await callback.message.edit_text(
        text,
        reply_markup=day_done_keyboard(lang)
    )
    await callback.answer()


# ============ Смена плана ============

@router.callback_query(F.data == "plan:change")
async def change_plan_confirm(callback: CallbackQuery):
    """Подтверждение смены плана."""
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return
    lang = user.lang

    active = await PlanService.get_active(callback.from_user.id)
    if not active:
        await _show_plan_list(callback, lang)
        return

    name = PlanService.get_plan_name(active.plan_id, lang)

    text = (
        f"{t('plan.change_confirm_title', lang)}\n\n"
        f"{t('plan.change_confirm_text', lang, name=name)}"
    )

    await callback.message.edit_text(
        text,
        reply_markup=change_confirm_keyboard(lang)
    )
    await callback.answer()


@router.callback_query(F.data == "plan:change_yes")
async def change_plan_confirmed(callback: CallbackQuery):
    """Юзер подтвердил смену плана."""
    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    await PlanService.abandon(callback.from_user.id)
    logger.info(f"Юзер {callback.from_user.id} отказался от плана")

    await _show_plan_list(callback, lang)


# ============ Уведомления плана ============

@router.callback_query(F.data == "plan:notif")
async def notification_settings(callback: CallbackQuery):
    """Настройки уведомлений плана."""
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return
    lang = user.lang

    active = await PlanService.get_active(callback.from_user.id)
    if not active:
        await callback.answer("⚠️", show_alert=True)
        return

    parts = [
        t("plan.notif_title", lang),
        "",
        t("plan.notif_intro", lang),
        "",
        t("plan.notif_current", lang, time=active.notification_time),
    ]

    if active.notification_enabled:
        parts.append(t("plan.notif_status_on", lang))
    else:
        parts.append(t("plan.notif_status_off", lang))

    text = "\n".join(parts)

    await callback.message.edit_text(
        text,
        reply_markup=notification_settings_keyboard(active.notification_enabled, lang)
    )
    await callback.answer()


@router.callback_query(F.data == "plan:notif:set_time")
async def choose_notif_time(callback: CallbackQuery):
    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    text = (
        f"{t('plan.notif_title', lang)}\n\n"
        f"{t('plan.notif_choose_time', lang)}"
    )

    await callback.message.edit_text(
        text,
        reply_markup=time_picker_keyboard(lang)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("plan:notif:time:"))
async def set_notif_time(callback: CallbackQuery):
    time_str = callback.data.split(":", 3)[3]

    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    success = await PlanService.set_notification_time(callback.from_user.id, time_str)
    if not success:
        await callback.answer("⚠️", show_alert=True)
        return

    await callback.answer(t("plan.notif_saved", lang, time=time_str))
    await notification_settings(callback)


@router.callback_query(F.data == "plan:notif:disable")
async def disable_notif(callback: CallbackQuery):
    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    await PlanService.toggle_notification(callback.from_user.id, enabled=False)
    await callback.answer(t("plan.notif_disabled", lang))
    await notification_settings(callback)


@router.callback_query(F.data == "plan:notif:enable")
async def enable_notif(callback: CallbackQuery):
    user = await UserService.get(callback.from_user.id)
    lang = user.lang if user else DEFAULT_LANG

    active = await PlanService.get_active(callback.from_user.id)
    if not active:
        await callback.answer("⚠️", show_alert=True)
        return

    await PlanService.toggle_notification(callback.from_user.id, enabled=True)
    await callback.answer(t("plan.notif_enabled_at", lang, time=active.notification_time))
    await notification_settings(callback)


# ============ История планов ============

@router.callback_query(F.data == "plan:history")
async def show_history(callback: CallbackQuery):
    """Экран 'Мои планы': завершённые, активный, отложенные."""
    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return
    lang = user.lang

    history = collapse_history(await PlanService.get_history(callback.from_user.id))

    await callback.message.edit_text(
        history_text(history, lang),
        reply_markup=history_keyboard(history, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("plan:resume:"))
async def resume_plan(callback: CallbackQuery):
    """Возобновить отложенный план — снова делаем активным."""
    try:
        progress_id = int(callback.data.split(":")[2])
    except (ValueError, IndexError):
        await callback.answer("⚠️", show_alert=True)
        return

    user = await UserService.get(callback.from_user.id)
    if not user:
        await callback.answer("⚠️", show_alert=True)
        return

    # Возобновляем (проверки внутри: план юзера, статус abandoned, нет активного)
    ok = await PlanService.resume(callback.from_user.id, progress_id)
    if not ok:
        await callback.answer("⚠️", show_alert=True)
        return

    logger.info(f"Юзер {callback.from_user.id} возобновил план id={progress_id}")

    # Открываем экран активного плана
    callback.data = "plan"
    await open_plan(callback)