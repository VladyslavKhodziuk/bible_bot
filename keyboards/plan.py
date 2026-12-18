from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from services.i18n import t
from services.plan_service import PlanService


def plan_list_keyboard(lang: str) -> InlineKeyboardMarkup:
    """Список доступных планов (когда у юзера нет активного)."""
    builder = InlineKeyboardBuilder()

    for plan in PlanService.get_all_plans():
        plan_id = plan["id"]
        emoji = plan.get("emoji", "📖")
        name = PlanService.get_plan_name(plan_id, lang)
        days = plan.get("duration_days", 0)
        builder.button(
            text=f"{emoji} {name}",
            callback_data=f"plan:preview:{plan_id}"
        )

    builder.button(
        text=t("common.back_to_menu", lang),
        callback_data="open_menu"
    )

    builder.adjust(1)
    return builder.as_markup()


def plan_preview_keyboard(plan_id: str, lang: str) -> InlineKeyboardMarkup:
    """Превью плана (описание + кнопка 'Начать')."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=t("plan.preview_activate", lang),
        callback_data=f"plan:activate:{plan_id}"
    )
    builder.button(
        text=t("plan.preview_back", lang),
        callback_data="plan"
    )
    builder.adjust(1)
    return builder.as_markup()


def active_plan_keyboard(
    readings: list[dict],
    lang: str,
    book_names_map: dict[str, str],
    completed_today: bool = False,
) -> InlineKeyboardMarkup:
    """
    Клавиатура активного плана.

    readings: список вида [{"abbrev": "mt", "chapter": 1}, ...]
    book_names_map: {"mt": "Матфея", ...}
    completed_today: уже отмечал ли день сегодня (тогда кнопка чтения 0й главы)
    """
    builder = InlineKeyboardBuilder()
    layout = []

    # Кнопки чтения главы показываем, только если день ещё не отмечен сегодня.
    # Иначе экран в состоянии «на сегодня всё» — главы вели бы на следующий день.
    if not completed_today:
        for idx, reading in enumerate(readings):
            abbrev = reading["abbrev"]
            chapter = reading["chapter"]
            book_name = book_names_map.get(abbrev, abbrev)
            builder.button(
                text=t("plan.active_open_chapter", lang, book=book_name, chapter=chapter),
                callback_data=f"plan:read:{idx}"
            )
            layout.append(1)

    # Действия (нет "Отметить" — это теперь только в режиме чтения)
    builder.button(
        text=t("plan.active_notification", lang),
        callback_data="plan:notif"
    )
    layout.append(1)

    builder.button(
        text=t("plan.active_change_plan", lang),
        callback_data="plan:change"
    )
    layout.append(1)

    builder.button(
        text=t("common.back_to_menu", lang),
        callback_data="open_menu"
    )
    layout.append(1)

    builder.adjust(*layout)
    return builder.as_markup()


def change_confirm_keyboard(lang: str) -> InlineKeyboardMarkup:
    """Подтверждение смены плана."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=t("plan.change_confirm_yes", lang),
        callback_data="plan:change_yes"
    )
    builder.button(
        text=t("plan.change_confirm_no", lang),
        callback_data="plan"  # вернёмся к активному плану
    )
    builder.adjust(1)
    return builder.as_markup()


def completed_keyboard(lang: str, share_url: str | None = None) -> InlineKeyboardMarkup:
    """После завершения плана. ``share_url`` — ссылка t.me/share/url (если есть)."""
    builder = InlineKeyboardBuilder()
    if share_url:
        builder.button(
            text=t("plan.completed_share", lang),
            url=share_url,
        )
    builder.button(
        text=t("plan.completed_choose_new", lang),
        callback_data="plan"  # снова открываем выбор
    )
    builder.button(
        text=t("plan.completed_to_menu", lang),
        callback_data="open_menu"
    )
    builder.adjust(1)
    return builder.as_markup()


def notification_settings_keyboard(
    enabled: bool,
    lang: str,
    back_callback: str = "plan",
    back_label: str | None = None,
) -> InlineKeyboardMarkup:
    """Экран настройки уведомлений плана.

    back_callback/back_label позволяют входить с разных мест:
    из меню плана возврат идёт на plan, из хаба уведомлений — на notif:hub.
    """
    builder = InlineKeyboardBuilder()

    builder.button(
        text=t("plan.notif_set_time", lang),
        callback_data="plan:notif:set_time"
    )

    if enabled:
        builder.button(
            text=t("plan.notif_disable", lang),
            callback_data="plan:notif:disable"
        )
    else:
        builder.button(
            text=t("plan.notif_enable", lang),
            callback_data="plan:notif:enable"
        )

    builder.button(
        text=back_label if back_label is not None else "← " + t("plan.menu_button", lang),
        callback_data=back_callback,
    )

    builder.adjust(1)
    return builder.as_markup()


def time_picker_keyboard(lang: str) -> InlineKeyboardMarkup:
    """Сетка времени 06:00 - 22:00 с шагом 1 час."""
    builder = InlineKeyboardBuilder()

    for hour in range(6, 23):
        time_str = f"{hour:02d}:00"
        builder.button(
            text=time_str,
            callback_data=f"plan:notif:time:{time_str}"
        )

    # Кнопка возврата
    builder.button(
        text="← " + t("plan.menu_button", lang),
        callback_data="plan:notif"
    )

    # Раскладка: 4 в ряд (всего 17 значений + кнопка возврата)
    builder.adjust(4, 4, 4, 4, 1, 1)
    return builder.as_markup()


def reading_mode_keyboard(
    reading_idx: int,
    total_readings: int,
    is_last: bool,
    lang: str,
    page: int = 1,
    total_pages: int = 1,
) -> InlineKeyboardMarkup:
    """
    Клавиатура изолированного режима чтения.

    is_last: True если это последняя глава дня — тогда кнопка "Прочитал на сегодня всё"
             False — кнопка "Прочитано — следующая глава"
    page/total_pages: для длинных глав (напр. Псалом 119) текст листается
             страницами. Кнопка завершения/следующей главы — только на последней.
    """
    builder = InlineKeyboardBuilder()
    layout = []

    # Навигация по страницам длинной главы
    if total_pages > 1:
        nav = 0
        if page > 1:
            builder.button(
                text=t("plan.read_prev_page", lang),
                callback_data=f"plan:read:{reading_idx}:p{page - 1}"
            )
            nav += 1
        if page < total_pages:
            builder.button(
                text=t("plan.read_next_page", lang),
                callback_data=f"plan:read:{reading_idx}:p{page + 1}"
            )
            nav += 1
        if nav:
            layout.append(nav)

    # Кнопка завершения дня / следующей главы — только дочитав главу до конца
    if page >= total_pages:
        if is_last:
            builder.button(
                text=t("plan.read_complete_day", lang),
                callback_data="plan:mark_done"
            )
        else:
            builder.button(
                text=t("plan.read_next_chapter", lang),
                callback_data="plan:next_reading"
            )
        layout.append(1)

    builder.button(
        text=t("plan.read_back_to_plan", lang),
        callback_data="plan"
    )
    layout.append(1)

    builder.adjust(*layout)
    return builder.as_markup()


def day_done_keyboard(lang: str) -> InlineKeyboardMarkup:
    """Клавиатура после завершения дня (не плана)."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=t("plan.back_to_plan", lang),
        callback_data="plan"
    )
    builder.button(
        text=t("plan.to_menu", lang),
        callback_data="open_menu"
    )
    builder.adjust(1)
    return builder.as_markup()

def history_keyboard(history: list, lang: str) -> InlineKeyboardMarkup:
    """Клавиатура экрана «Мои планы». history — после collapse_history.

    «Возобновить» показываем только если активного плана нет: при активном
    сначала нужно от него отказаться.
    """
    builder = InlineKeyboardBuilder()

    if not history:
        builder.button(text=t("plan.history_back", lang), callback_data="cabinet")
        builder.adjust(1)
        return builder.as_markup()

    has_active = any(p.status == "active" for p in history)
    if not has_active:
        for p in history:
            if p.status != "abandoned" or not PlanService.get_plan(p.plan_id):
                continue
            name = PlanService.get_plan_name(p.plan_id, lang)
            # Обрезаем длинные имена для кнопки
            display_name = name if len(name) < 20 else name[:18] + "…"
            builder.button(
                text=t("plan.history_resume_button", lang, name=display_name),
                callback_data=f"plan:resume:{p.id}"
            )

    builder.button(text=t("plan.history_back", lang), callback_data="cabinet")
    builder.button(text=t("common.back_to_menu", lang), callback_data="open_menu")
    builder.adjust(1)
    return builder.as_markup()
