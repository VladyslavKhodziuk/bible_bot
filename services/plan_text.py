"""Тексты экранов плана чтения.

Чистые функции: без БД и Telegram — только данные плана и i18n. Хендлеры в
handlers/plan.py загружают состояние и отправляют то, что собрано здесь.
"""
from services.bible_service import BibleService
from services.plan_service import PlanService, render_progress_bar
from services.i18n import t


def active_plan_text(
    progress,
    lang: str,
    today_readings: list[dict],
    book_names_map: dict[str, str],
    counter_line: str,
    completed_today: bool,
    tz: str,
) -> str:
    """Главный экран активного плана: прогресс-бар, прогноз и чтения на сегодня."""
    plan = PlanService.get_plan(progress.plan_id)
    emoji = plan.get("emoji", "📖")
    name = PlanService.get_plan_name(progress.plan_id, lang)
    progress_data = PlanService.calculate_progress(progress)
    progress_bar = render_progress_bar(progress_data["percent"])
    finish_str = PlanService.estimate_finish_date(progress, tz).strftime("%d.%m.%Y")

    parts = [
        t("plan.active_title", lang, emoji=emoji, name=name),
        "",
        t(
            "plan.active_progress", lang,
            completed=progress_data["completed_count"],
            total=progress_data["total_days"],
            percent=progress_data["percent"],
        ),
        f"<code>{progress_bar}</code>",
        t("plan.active_eta", lang, date=finish_str),
    ]
    if counter_line:
        parts.append(counter_line)

    parts.append("")

    if completed_today:
        # Сегодня всё прочитано — чтения current_day относятся к следующему дню
        parts.append(t("plan.active_done_today", lang))
        parts.append(t("plan.active_done_next", lang, day=progress.current_day))
    else:
        parts.append(t("plan.active_today_title", lang, day=progress.current_day))
        for r in today_readings:
            parts.append(t(
                "plan.active_today_reading", lang,
                book=book_names_map[r["abbrev"]], chapter=r["chapter"],
            ))

    return "\n".join(parts)


def reading_text(
    progress,
    lang: str,
    reading_idx: int,
    today_readings: list[dict],
    chapter_data: list[str],
    pages: list[tuple[int, int]],
    page: int,
) -> str:
    """Страница главы в режиме чтения плана."""
    reading = today_readings[reading_idx]
    start_v, end_v = pages[page - 1]

    plan = PlanService.get_plan(progress.plan_id)
    plan_name = PlanService.get_plan_name(progress.plan_id, lang)
    total_days = plan.get("duration_days", 0) if plan else 0
    book_name = BibleService.get_book_name(reading["abbrev"], lang)

    separator = t("plan.read_separator", lang)
    header = t("plan.read_header", lang, day=progress.current_day, total=total_days, plan_name=plan_name)
    progress_line = t("plan.read_reading_progress", lang,
                      current=reading_idx + 1, total_readings=len(today_readings))

    chapter_title = f"<b>{book_name} {reading['chapter']}</b>"
    if len(pages) > 1:
        chapter_title += (
            f"\n<i>{t('read.verses_range', lang, start=start_v, end=end_v)}</i>"
        )

    verses_text = "\n".join(
        f"<b>{i}.</b> {chapter_data[i - 1]}" for i in range(start_v, end_v + 1)
    )

    return "\n".join([
        header,
        progress_line,
        separator,
        "",
        chapter_title,
        "",
        verses_text,
        "",
        separator,
    ])


def plan_finished_text(plan_id: str, lang: str) -> str:
    """Поздравление с завершением плана."""
    plan = PlanService.get_plan(plan_id)
    name = PlanService.get_plan_name(plan_id, lang)
    days = plan.get("duration_days", 0) if plan else 0
    return (
        f"{t('plan.completed_title', lang)}\n\n"
        f"{t('plan.completed_text', lang, name=name, days=days)}"
    )


def day_done_text(progress, done_day: int, milestone_msg: str | None, lang: str) -> str:
    """Экран «день засчитан»: веха (если есть), прогресс и чтения на завтра.

    progress — уже обновлённый прогресс (current_day = следующий день).
    """
    progress_data = PlanService.calculate_progress(progress)
    progress_bar = render_progress_bar(progress_data["percent"])
    next_day = progress.current_day

    parts = [
        t("plan.day_done_title", lang),
        "",
        t("plan.day_done_today", lang, day=done_day),
    ]
    if milestone_msg:
        parts.append("")
        parts.append(milestone_msg)

    parts += [
        "",
        t(
            "plan.day_done_progress", lang,
            completed=progress_data["completed_count"],
            total=progress_data["total_days"],
        ),
        f"<code>{progress_bar}</code>",
        "",
        t("plan.day_done_tomorrow", lang, next_day=next_day),
    ]
    for r in PlanService.get_day_readings(progress.plan_id, next_day):
        book_name = BibleService.get_book_name(r["abbrev"], lang)
        parts.append(t("plan.day_done_tomorrow_reading", lang, book=book_name, chapter=r["chapter"]))

    return "\n".join(parts)


# Один план может иметь несколько записей (старт → отказ → рестарт и т.п.).
# На экране «Мои планы» оставляем одну: активный > завершённый > отложенный.
_STATUS_PRIORITY = {"active": 0, "completed": 1, "abandoned": 2}


def collapse_history(history: list) -> list:
    """Одна запись на plan_id. history отсортирован по started_at ↓, поэтому
    внутри одного статуса остаётся самая свежая."""
    best: dict = {}
    for p in history:
        cur = best.get(p.plan_id)
        if cur is None or _STATUS_PRIORITY.get(p.status, 9) < _STATUS_PRIORITY.get(cur.status, 9):
            best[p.plan_id] = p
    return list(best.values())


def history_text(history: list, lang: str) -> str:
    """Экран «Мои планы»: завершённые, активный, отложенные. history — после collapse_history."""
    if not history:
        return f"{t('plan.history_title', lang)}\n\n{t('plan.history_empty', lang)}"

    completed = [p for p in history if p.status == "completed"]
    active = [p for p in history if p.status == "active"]
    abandoned = [p for p in history if p.status == "abandoned"]

    parts = [t("plan.history_title", lang), ""]

    if completed:
        parts.append(t("plan.history_completed", lang, count=len(completed)))
        for p in completed:
            plan = PlanService.get_plan(p.plan_id)
            if not plan:
                continue
            date_str = p.completed_at.strftime("%d.%m.%Y") if p.completed_at else "—"
            parts.append(t(
                "plan.history_item_completed", lang,
                emoji=plan.get("emoji", "📖"), name=PlanService.get_plan_name(p.plan_id, lang),
                date=date_str, days=plan.get("duration_days", 0),
            ))
        parts.append("")

    for items, header, item_key in (
        (active, t("plan.history_active", lang), "plan.history_item_active"),
        (abandoned, t("plan.history_abandoned", lang, count=len(abandoned)), "plan.history_item_abandoned"),
    ):
        if not items:
            continue
        parts.append(header)
        for p in items:
            plan = PlanService.get_plan(p.plan_id)
            if not plan:
                continue
            parts.append(t(
                item_key, lang,
                emoji=plan.get("emoji", "📖"), name=PlanService.get_plan_name(p.plan_id, lang),
                current=p.current_day, total=plan.get("duration_days", 0),
            ))
        parts.append("")

    return "\n".join(parts)
