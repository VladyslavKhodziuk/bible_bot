import json
import logging
from datetime import date, timedelta
from pathlib import Path

import yaml
from sqlalchemy import or_, select, delete, update
from sqlalchemy.exc import IntegrityError

from database import async_session
from models import PlanProgress
from services.errors import Conflict, LimitExceeded, NotFound
from services.timezones import local_today
from timeutils import utcnow

logger = logging.getLogger(__name__)

# Путь к папке с планами
PLANS_DIR = Path(__file__).parent.parent / "data" / "plans"

# Сколько планов пользователь может вести одновременно.
MAX_ACTIVE_PLANS = 3


class PlanService:
    """Сервис управления планами чтения."""

    # Все доступные планы — загружаются один раз при старте
    _plans: dict[str, dict] = {}

    # ============ Загрузка планов ============

    @classmethod
    def load(cls) -> None:
        """Загружает все планы из data/plans/*.yaml в память."""
        cls._plans = {}
        if not PLANS_DIR.exists():
            logger.warning(f"Папка с планами не существует: {PLANS_DIR}")
            return

        for yaml_file in sorted(PLANS_DIR.glob("*.yaml")):
            try:
                with open(yaml_file, "r", encoding="utf-8") as f:
                    plan = yaml.safe_load(f)
                if not plan or "id" not in plan:
                    logger.warning(f"Невалидный план: {yaml_file}")
                    continue
                cls._plans[plan["id"]] = plan
                logger.info(
                    f"План загружен: {plan['id']} "
                    f"({plan.get('duration_days', '?')} дней)"
                )
            except Exception as e:
                logger.error(f"Ошибка загрузки {yaml_file}: {e}")

        logger.info(f"Всего планов загружено: {len(cls._plans)}")

    # ============ Список планов ============

    @classmethod
    def get_all_plans(cls) -> list[dict]:
        """Возвращает все планы в фиксированном порядке для UI."""
        # Желаемый порядок: НЗ, Псалмы, Жизнь Иисуса, Притчи, Библия за год
        order = ["nt_30", "psalms_30", "life_of_jesus", "proverbs_31", "bible_year"]
        result = []
        for plan_id in order:
            if plan_id in cls._plans:
                result.append(cls._plans[plan_id])
        # Если есть планы вне порядка — добавим в конец
        for plan_id, plan in cls._plans.items():
            if plan_id not in order:
                result.append(plan)
        return result

    @classmethod
    def get_plan(cls, plan_id: str) -> dict | None:
        """Получить план по id."""
        return cls._plans.get(plan_id)

    @classmethod
    def get_plan_name(cls, plan_id: str, lang: str) -> str:
        """Локализованное имя плана."""
        plan = cls._plans.get(plan_id)
        if not plan:
            return plan_id
        names = plan.get("names", {})
        return names.get(lang) or names.get("en") or plan_id

    @classmethod
    def get_plan_description(cls, plan_id: str, lang: str) -> str:
        """Локализованное описание плана."""
        plan = cls._plans.get(plan_id)
        if not plan:
            return ""
        descs = plan.get("descriptions", {})
        return descs.get(lang) or descs.get("en") or ""

    @classmethod
    def get_day_readings(cls, plan_id: str, day: int) -> list[dict]:
        """Список чтений для конкретного дня плана.

        Возвращает: [{"abbrev": "mt", "chapter": 1}, ...]
        """
        plan = cls._plans.get(plan_id)
        if not plan:
            return []
        for entry in plan.get("schedule", []):
            if entry.get("day") == day:
                return entry.get("readings", [])
        return []

    # ============ Работа с прогрессом юзера ============

    @staticmethod
    def _active_query(user_id: int, progress_id: int | None = None):
        """Выборка активных планов юзера, тронутый последним — первым.

        progress_id=None — «текущий» план (его берёт бот); число — именно этот план,
        но только если он принадлежит юзеру (чужой id просто ничего не найдёт).
        """
        q = select(PlanProgress).where(
            PlanProgress.user_id == user_id, PlanProgress.status == "active"
        )
        if progress_id is not None:
            q = q.where(PlanProgress.id == progress_id)
        return q.order_by(PlanProgress.updated_at.desc(), PlanProgress.id.desc())

    @staticmethod
    async def _load_active(session, user_id: int, progress_id: int | None) -> PlanProgress | None:
        """Один активный план в открытой сессии (для правок): текущий или по id владельца."""
        result = await session.execute(PlanService._active_query(user_id, progress_id).limit(1))
        return result.scalars().first()

    @staticmethod
    async def _one_active(user_id: int, progress_id: int | None) -> PlanProgress | None:
        async with async_session() as session:
            return await PlanService._load_active(session, user_id, progress_id)

    @staticmethod
    async def list_active(user_id: int) -> list[PlanProgress]:
        """Активные планы юзера (до MAX_ACTIVE_PLANS), тронутый последним — первым."""
        async with async_session() as session:
            result = await session.execute(PlanService._active_query(user_id))
            return list(result.scalars().all())

    @staticmethod
    async def get_active(user_id: int) -> PlanProgress | None:
        """«Текущий» активный план: тронутый последним. Бот до этапа 8 работает с ним."""
        async with async_session() as session:
            result = await session.execute(PlanService._active_query(user_id).limit(1))
            return result.scalars().first()

    @staticmethod
    async def get_progress(user_id: int, progress_id: int) -> PlanProgress | None:
        """План юзера по id в любом статусе; чужой или несуществующий — None."""
        async with async_session() as session:
            return await session.scalar(
                select(PlanProgress).where(
                    PlanProgress.id == progress_id, PlanProgress.user_id == user_id
                )
            )

    @staticmethod
    async def touch(user_id: int, progress_id: int) -> bool:
        """Отметить «касание» плана (он станет текущим). False — план не найден."""
        async with async_session() as session:
            result = await session.execute(
                update(PlanProgress)
                .where(
                    PlanProgress.id == progress_id,
                    PlanProgress.user_id == user_id,
                    PlanProgress.status == "active",
                )
                .values(updated_at=utcnow())
            )
            await session.commit()
            return result.rowcount > 0

    @classmethod
    async def activate(cls, user_id: int, plan_id: str) -> PlanProgress:
        """Запустить план. Остальные активные планы не трогает.

        NotFound — нет такого плана; Conflict — этот план уже идёт;
        LimitExceeded — уже MAX_ACTIVE_PLANS активных.
        """
        if plan_id not in cls._plans:
            raise NotFound
        async with async_session() as session:
            active = (await session.execute(cls._active_query(user_id))).scalars().all()
            if any(p.plan_id == plan_id for p in active):
                raise Conflict
            if len(active) >= MAX_ACTIVE_PLANS:
                raise LimitExceeded(MAX_ACTIVE_PLANS)
            now = utcnow()
            new_progress = PlanProgress(
                user_id=user_id,
                plan_id=plan_id,
                started_at=now,
                updated_at=now,
                current_day=1,
                completed_days="[]",
                status="active",
                notification_enabled=True,
                notification_time="19:00",
            )
            session.add(new_progress)
            try:
                await session.commit()
            except IntegrityError:  # гонка двух запусков: сработал уникальный индекс
                await session.rollback()
                raise Conflict from None
            await session.refresh(new_progress)

        logger.info(f"План активирован: user={user_id}, plan={plan_id}")
        return new_progress

    @staticmethod
    async def abandon(user_id: int, progress_id: int | None = None) -> bool:
        """Отказаться от плана (текущего, если progress_id не задан). True если был."""
        async with async_session() as session:
            progress = (
                await session.execute(PlanService._active_query(user_id, progress_id).limit(1))
            ).scalars().first()
            if not progress:
                return False
            progress.status = "abandoned"
            progress.updated_at = utcnow()
            await session.commit()

        logger.info(f"План отменён: user={user_id}, id={progress.id}")
        return True

    # Пороги вех прогресса (в процентах), о которых поздравляем при пересечении.
    _MILESTONES = (25, 50, 75)

    @staticmethod
    async def mark_day_complete(
        user_id: int, today: date | None = None, progress_id: int | None = None
    ) -> tuple[str, int, int, int | None]:
        """
        Отметить текущий день плана как прочитанный.

        ``progress_id`` — какой план (None — текущий, как у бота; чужой id → "no_active").
        ``today`` — «сегодня» в часовом поясе пользователя. Если не передан,
        берётся серверная дата (fallback); вызывающий код в хендлерах должен
        передавать ``local_today(user.timezone)``, чтобы день плана и стрик
        считались в одной зоне.

        Возвращает: (result, current_day, total_days, milestone)
            result: "completed" — день засчитан, план не закончен
                    "plan_finished" — день засчитан, план завершён
                    "already_today" — уже отмечал сегодня, отказ
                    "no_active" — нет активного плана
            current_day: текущий день (для UI)
            total_days: общее количество дней в плане
            milestone: пройденный порог 25/50/75 (%), если пересечён, иначе None
        """
        if today is None:
            today = date.today()

        target = await PlanService._one_active(user_id, progress_id)
        if not target:
            return "no_active", 0, 0, None

        async with async_session() as session:
            # Защита от мультикликов: один день = один клик. «Захват» дня — условный UPDATE
            # первым оператором транзакции: SQLite выполняет записи по очереди, поэтому из
            # двух одновременных запросов (двойной тап) день засчитает только один.
            claimed = await session.execute(
                update(PlanProgress)
                .where(
                    PlanProgress.id == target.id,
                    PlanProgress.status == "active",
                    or_(
                        PlanProgress.last_completion_date.is_(None),
                        PlanProgress.last_completion_date != today,
                    ),
                )
                .values(last_completion_date=today, updated_at=utcnow())
            )
            progress = await session.get(PlanProgress, target.id)
            if claimed.rowcount == 0 or progress is None:
                # Значения читаем до rollback: после него атрибуты объекта просрочены.
                if progress is None or progress.status != "active":
                    return "no_active", 0, 0, None
                plan = PlanService.get_plan(progress.plan_id)
                total = plan.get("duration_days", 0) if plan else 0
                return "already_today", progress.current_day, total, None

            # Парсим список завершённых дней
            try:
                completed = json.loads(progress.completed_days)
            except (json.JSONDecodeError, TypeError):
                completed = []

            current_day = progress.current_day
            if current_day not in completed:
                completed.append(current_day)
                completed.sort()
                progress.completed_days = json.dumps(completed)

            # Сбрасываем индекс чтения для следующего дня
            progress.current_reading_idx = 0

            # Проверяем — план завершён?
            plan = PlanService.get_plan(progress.plan_id)
            total_days = plan.get("duration_days", 0) if plan else 0

            # Веха: пересекли ли мы порог 25/50/75 % этим днём
            milestone = PlanService._crossed_milestone(current_day, total_days)

            if current_day >= total_days:
                progress.status = "completed"
                progress.completed_at = utcnow()
                await session.commit()
                logger.info(f"План завершён: user={user_id}, plan={progress.plan_id}")
                return "plan_finished", current_day, total_days, milestone

                # Идём на следующий день
            progress.current_day = current_day + 1
            await session.commit()
            # возвращаем завершённый день, не следующий
            return "completed", current_day, total_days, milestone

    @classmethod
    def _crossed_milestone(cls, completed_count: int, total_days: int) -> int | None:
        """Наибольший порог из _MILESTONES, пересечённый при отметке дня.

        Был < M % до отметки, стал ≥ M % после — значит порог пройден сегодня.
        """
        if total_days <= 0:
            return None
        percent_before = (completed_count - 1) / total_days * 100
        percent_after = completed_count / total_days * 100
        crossed = [
            m for m in cls._MILESTONES
            if percent_before < m <= percent_after
        ]
        return max(crossed) if crossed else None

    @staticmethod
    async def get_completed_days(user_id: int, progress_id: int | None = None) -> list[int]:
        """Дни, отмеченные как прочитанные (текущего плана, если progress_id не задан)."""
        progress = await PlanService._one_active(user_id, progress_id)
        if not progress:
            return []
        try:
            return json.loads(progress.completed_days)
        except (json.JSONDecodeError, TypeError):
            return []

    @staticmethod
    async def set_notification_time(
        user_id: int, time_str: str, progress_id: int | None = None
    ) -> bool:
        """Установить время уведомления плана. Формат: HH:MM"""
        async with async_session() as session:
            progress = await PlanService._load_active(session, user_id, progress_id)
            if not progress:
                return False
            progress.notification_time = time_str
            progress.notification_enabled = True
            progress.updated_at = utcnow()
            await session.commit()
        logger.info(f"Время уведомления плана установлено: user={user_id}, time={time_str}")
        return True

    @staticmethod
    async def toggle_notification(
        user_id: int, enabled: bool, progress_id: int | None = None
    ) -> bool:
        """Включить/выключить уведомления плана (текущего, если progress_id не задан)."""
        async with async_session() as session:
            progress = await PlanService._load_active(session, user_id, progress_id)
            if not progress:
                return False
            progress.notification_enabled = enabled
            progress.updated_at = utcnow()
            await session.commit()
        return True

    @staticmethod
    async def disable_all_notifications(user_id: int) -> None:
        """Выключить пуши всех планов юзера (заблокировал бота / удалил аккаунт)."""
        async with async_session() as session:
            await session.execute(
                update(PlanProgress)
                .where(PlanProgress.user_id == user_id)
                .values(notification_enabled=False)
            )
            await session.commit()

    # ============ Вспомогательные методы ============

    @classmethod
    def calculate_progress(cls, progress: PlanProgress) -> dict:
        """
        Рассчитать прогресс юзера по активному плану.

        Возвращает:
            {
                "current_day": 7,
                "total_days": 30,
                "completed_count": 6,
                "percent": 23,
            }
        """
        plan = cls._plans.get(progress.plan_id)
        total_days = plan.get("duration_days", 0) if plan else 0

        try:
            completed = json.loads(progress.completed_days)
        except (json.JSONDecodeError, TypeError):
            completed = []

        completed_count = len(completed)
        percent = round(completed_count / total_days * 100) if total_days else 0

        return {
            "current_day": progress.current_day,
            "total_days": total_days,
            "completed_count": completed_count,
            "percent": percent,
        }


    @staticmethod
    async def advance_reading_index(user_id: int, progress_id: int | None = None) -> int | None:
        """
        Сдвинуть указатель на следующее чтение дня.
        Возвращает новый индекс, или None если активного плана нет.
        """
        async with async_session() as session:
            progress = await PlanService._load_active(session, user_id, progress_id)
            if not progress:
                return None
            progress.current_reading_idx += 1
            progress.updated_at = utcnow()
            await session.commit()
            return progress.current_reading_idx

    @staticmethod
    async def reset_reading_index(user_id: int, progress_id: int | None = None) -> None:
        """Сбросить индекс чтения дня в 0 (когда юзер хочет начать день заново)."""
        async with async_session() as session:
            progress = await PlanService._load_active(session, user_id, progress_id)
            if not progress:
                return
            progress.current_reading_idx = 0
            progress.updated_at = utcnow()
            await session.commit()

    @staticmethod
    async def can_complete_today(
        user_id: int, today: date | None = None, progress_id: int | None = None
    ) -> bool:
        """Можно ли отметить день сегодня (не отмечал ли уже).

        ``today`` — дата в зоне пользователя; см. ``mark_day_complete``.
        """
        if today is None:
            today = date.today()
        progress = await PlanService._one_active(user_id, progress_id)
        if not progress:
            return False
        return progress.last_completion_date != today

    @staticmethod
    async def set_reading_index(
        user_id: int, idx: int, progress_id: int | None = None
    ) -> None:
        """Установить позицию чтения внутри дня (для текущего плана)."""
        async with async_session() as session:
            progress = await PlanService._load_active(session, user_id, progress_id)
            if not progress or progress.current_reading_idx == idx:
                return
            progress.current_reading_idx = idx
            progress.updated_at = utcnow()
            await session.commit()

    @staticmethod
    async def get_last_completed(user_id: int) -> PlanProgress | None:
        """Последний завершённый план пользователя (для экрана поздравления)."""
        async with async_session() as session:
            result = await session.execute(
                select(PlanProgress)
                .where(
                    PlanProgress.user_id == user_id,
                    PlanProgress.status == "completed",
                )
                .order_by(PlanProgress.completed_at.desc())
                .limit(1)
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def resume(user_id: int, progress_id: int) -> bool:
        """Возобновить отложенный план. True — успешно.

        Отказ, если план не принадлежит юзеру / не в статусе abandoned, уже активно
        MAX_ACTIVE_PLANS планов либо такой же план уже идёт.
        """
        async with async_session() as session:
            result = await session.execute(
                select(PlanProgress).where(
                    PlanProgress.id == progress_id,
                    PlanProgress.user_id == user_id,
                    PlanProgress.status == "abandoned",
                )
            )
            progress = result.scalar_one_or_none()
            if not progress:
                return False

            active = (await session.execute(PlanService._active_query(user_id))).scalars().all()
            if len(active) >= MAX_ACTIVE_PLANS or any(p.plan_id == progress.plan_id for p in active):
                return False

            progress.status = "active"
            progress.updated_at = utcnow()
            try:
                await session.commit()
            except IntegrityError:
                await session.rollback()
                return False
        logger.info(f"План возобновлён: user={user_id}, id={progress_id}")
        return True

    @classmethod
    def estimate_finish_date(cls, progress: PlanProgress, tz: str) -> date:
        """Прогноз даты завершения при темпе «один день в сутки».

        Осталось дней = total - completed; финиш = сегодня (в зоне юзера) +
        столько суток. Если план уже фактически пройден — вернёт сегодня.
        """
        data = cls.calculate_progress(progress)
        remaining = max(data["total_days"] - data["completed_count"], 0)
        return local_today(tz) + timedelta(days=remaining)

    @staticmethod
    async def get_history(user_id: int) -> list[PlanProgress]:
        """История всех планов юзера (завершённые + отложенные)."""
        async with async_session() as session:
            result = await session.execute(
                select(PlanProgress)
                .where(PlanProgress.user_id == user_id)
                .order_by(PlanProgress.started_at.desc())
            )
            return list(result.scalars().all())


def render_progress_bar(percent: int, width: int = 20) -> str:
    """Рисует прогресс-бар псевдографикой."""
    filled = round(width * percent / 100)
    empty = width - filled
    return f"{'█' * filled}{'░' * empty} {percent}%"