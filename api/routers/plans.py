from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status

from api.auth import current_user
from api.middleware import throttle
from api.schemas import (
    CompleteDayOut,
    NotificationIn,
    PlanDayOut,
    PlanDetailOut,
    PlanHistoryItemOut,
    PlanHistoryOut,
    PlanOut,
    PlansOut,
    ProgressOut,
    ReadingRefOut,
)
from models import PlanProgress, User
from services.bible_service import BibleService
from services.counter_display import counter_kind
from services.counter_service import CounterService
from services.errors import Conflict, NotFound
from services.plan_service import MAX_ACTIVE_PLANS, PlanService
from services.timezones import local_today

router = APIRouter(prefix="/plans")

_FIRST_DAYS = 3


def _cover(plan_id: str) -> str:
    return f"/img/plan-{plan_id}.webp"  # файла может не быть: фронт рисует градиент


def _readings(plan_id: str, day: int, lang: str) -> list[ReadingRefOut]:
    return [
        ReadingRefOut(
            abbrev=r["abbrev"],
            book_name=BibleService.get_book_name(r["abbrev"], lang),
            chapter=r["chapter"],
        )
        for r in PlanService.get_day_readings(plan_id, day)
    ]


def _plan_out(plan: dict[str, Any], lang: str, active: dict[str, int]) -> PlanOut:
    pid = plan["id"]
    return PlanOut(
        id=pid,
        name=PlanService.get_plan_name(pid, lang),
        emoji=plan.get("emoji", "📖"),
        days=plan["duration_days"],
        cover=_cover(pid),
        active_progress_id=active.get(pid),
    )


def _progress_out(p: PlanProgress, user: User) -> ProgressOut:
    plan = PlanService.get_plan(p.plan_id) or {}
    data = PlanService.calculate_progress(p)
    completed_today = p.last_completion_date == local_today(user.timezone)
    return ProgressOut(
        id=p.id,
        plan_id=p.plan_id,
        name=PlanService.get_plan_name(p.plan_id, user.lang),
        emoji=plan.get("emoji", "📖"),
        cover=_cover(p.plan_id),
        status=p.status,  # type: ignore[arg-type]
        day=p.current_day,
        total_days=data["total_days"],
        percent=data["percent"],
        completed_today=completed_today,
        # После отметки current_day уже следующий день: его чтения до завтра не показываем.
        today_readings=[]
        if completed_today or p.status != "active"
        else _readings(p.plan_id, p.current_day, user.lang),
        finish_estimate=PlanService.estimate_finish_date(p, user.timezone),
        notification_enabled=p.notification_enabled,
        notification_time=p.notification_time,
    )


async def _owned(user: User, progress_id: int) -> PlanProgress:
    progress = await PlanService.get_progress(user.tg_id, progress_id)
    if progress is None:
        raise NotFound  # чужой и несуществующий неотличимы
    return progress


@router.get("")
async def list_plans(user: Annotated[User, Depends(current_user)]) -> PlansOut:
    active = await PlanService.list_active(user.tg_id)
    by_plan = {p.plan_id: p.id for p in active}
    return PlansOut(
        active=[_progress_out(p, user) for p in active],
        catalog=[_plan_out(pl, user.lang, by_plan) for pl in PlanService.get_all_plans()],
        max_active=MAX_ACTIVE_PLANS,
    )


@router.get("/history")
async def plan_history(user: Annotated[User, Depends(current_user)]) -> PlanHistoryOut:
    items = []
    for p in await PlanService.get_history(user.tg_id):
        if p.status == "active":
            continue
        data = PlanService.calculate_progress(p)
        items.append(
            PlanHistoryItemOut(
                id=p.id,
                plan_id=p.plan_id,
                name=PlanService.get_plan_name(p.plan_id, user.lang),
                emoji=(PlanService.get_plan(p.plan_id) or {}).get("emoji", "📖"),
                status=p.status,  # type: ignore[arg-type]
                completed_count=data["completed_count"],
                total_days=data["total_days"],
                percent=data["percent"],
                started_at=p.started_at,
                completed_at=p.completed_at,
            )
        )
    return PlanHistoryOut(items=items)


@router.get("/progress/{progress_id}")
async def get_progress(
    progress_id: int, user: Annotated[User, Depends(current_user)]
) -> ProgressOut:
    return _progress_out(await _owned(user, progress_id), user)


@router.post("/progress/{progress_id}/complete-day", dependencies=[Depends(throttle)])
async def complete_day(
    progress_id: int, user: Annotated[User, Depends(current_user)]
) -> CompleteDayOut:
    await _owned(user, progress_id)
    result, _, _, milestone = await PlanService.mark_day_complete(
        user.tg_id, today=local_today(user.timezone), progress_id=progress_id
    )
    if result == "no_active":  # план уже не активен (завершён или оставлен)
        raise NotFound
    counted = result in ("completed", "plan_finished")
    counter = await CounterService.touch(user.tg_id) if counted else None
    return CompleteDayOut(
        result=result,  # type: ignore[arg-type]
        milestone=milestone,
        progress=_progress_out(await _owned(user, progress_id), user),
        reading_days=counter.count if counter else user.current_streak,
        kind=counter_kind(counter, user.lang) if counter else None,
        counter_milestone=counter.milestone_reached if counter else None,
    )


@router.post("/progress/{progress_id}/abandon", status_code=status.HTTP_204_NO_CONTENT)
async def abandon(progress_id: int, user: Annotated[User, Depends(current_user)]) -> Response:
    if not await PlanService.abandon(user.tg_id, progress_id=progress_id):
        raise NotFound
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/progress/{progress_id}/resume", dependencies=[Depends(throttle)])
async def resume(progress_id: int, user: Annotated[User, Depends(current_user)]) -> ProgressOut:
    await _owned(user, progress_id)
    if not await PlanService.resume(user.tg_id, progress_id):
        raise Conflict  # не отложен / лимит активных / такой план уже идёт
    return _progress_out(await _owned(user, progress_id), user)


@router.patch("/progress/{progress_id}/notification")
async def set_notification(
    progress_id: int, body: NotificationIn, user: Annotated[User, Depends(current_user)]
) -> ProgressOut:
    await _owned(user, progress_id)
    if body.time is not None and not await PlanService.set_notification_time(
        user.tg_id, body.time, progress_id=progress_id
    ):
        raise NotFound
    if body.enabled is not None and not await PlanService.toggle_notification(
        user.tg_id, body.enabled, progress_id=progress_id
    ):
        raise NotFound
    return _progress_out(await _owned(user, progress_id), user)


@router.get("/{plan_id}")
async def get_plan(plan_id: str, user: Annotated[User, Depends(current_user)]) -> PlanDetailOut:
    plan = PlanService.get_plan(plan_id)
    if plan is None:
        raise NotFound
    active = {p.plan_id: p.id for p in await PlanService.list_active(user.tg_id)}
    base = _plan_out(plan, user.lang, active)
    return PlanDetailOut(
        **base.model_dump(),
        description=PlanService.get_plan_description(plan_id, user.lang),
        first_days=[
            PlanDayOut(day=d, readings=_readings(plan_id, d, user.lang))
            for d in range(1, _FIRST_DAYS + 1)
        ],
    )


@router.post(
    "/{plan_id}/start", status_code=status.HTTP_201_CREATED, dependencies=[Depends(throttle)]
)
async def start_plan(plan_id: str, user: Annotated[User, Depends(current_user)]) -> ProgressOut:
    progress = await PlanService.activate(user.tg_id, plan_id)
    return _progress_out(progress, user)
