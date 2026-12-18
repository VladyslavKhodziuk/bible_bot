"""Outer-middleware: throttling + сбор активности + перехват ошибок.

Регистрируется на dp.update, поэтому видит каждое входящее обновление
(сообщения и нажатия кнопок) в одной точке.
"""
import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramServerError,
    TelegramRetryAfter,
)
from aiogram.types import Update

from services.analytics_service import AnalyticsService
from services.alert_service import AlertService
from services.user_service import UserService
from handlers.freetext import reset_strikes

logger = logging.getLogger(__name__)

# Кратковременные инфраструктурные сбои Telegram: не код-баги, а потеря связи /
# 5xx / rate-limit. Их не алертим по каждому нажатию (как и планировщик в
# services/scheduler.py), иначе сетевой обрыв завалит админа сообщениями.
_TRANSIENT_TG_ERRORS = (TelegramNetworkError, TelegramServerError, TelegramRetryAfter)


class AnalyticsMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Update, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ) -> Any:
        # Свежий кэш юзеров на этот апдейт: UserService.get ходит в БД один раз.
        UserService.start_update_cache()
        message = event.message
        callback = event.callback_query

        # Определяем юзера и категорию события.
        if callback is not None:
            tg_id = callback.from_user.id if callback.from_user else None
            kind = "callback"
            event_type = AnalyticsService.classify_callback(callback.data)
        elif message is not None:
            tg_id = message.from_user.id if message.from_user else None
            kind = "message"
            event_type = AnalyticsService.classify_message(message.text)
        else:
            # Прочие апдейты (pre_checkout, edited и т.п.) не трекаем.
            return await handler(event, data)

        # Юзер нажал кнопку или ввёл команду → пользуется ботом правильно,
        # сбрасываем счётчик «настойчивости» свободного ввода (handlers/freetext).
        if tg_id is not None and (
            callback is not None
            or (message is not None and (message.text or "").startswith("/"))
        ):
            reset_strikes(tg_id)

        if tg_id is None or event_type is None:
            return await handler(event, data)

        # Throttling: режем спам до обработки и до записи нормального события.
        if not AnalyticsService.allow(tg_id):
            AnalyticsService.record(tg_id, event_type, "throttled")
            if callback is not None:
                try:
                    await callback.answer("⏳", show_alert=False)
                except Exception:
                    pass
            return None  # обработчик не вызываем

        AnalyticsService.record(tg_id, event_type, kind)

        async def report_and_raise(exc: Exception):
            AnalyticsService.record(tg_id, event_type, "error")
            # Срочный алерт админу. Ключ по категории — троттлит шквал
            # одинаковых ошибок до одного сообщения в ALERT_COOLDOWN_SEC.
            await AlertService.alert_error(
                key=f"handler_error:{event_type}",
                title=f"Ошибка в обработчике ({event_type})",
                detail=f"{type(exc).__name__}: {exc} | tg_id={tg_id}, kind={kind}",
            )
            raise exc  # пробрасываем, чтобы стандартное логирование сработало

        async def clear_spinner():
            # Гасим «часики» на кнопке, чтобы у юзера не висел спиннер.
            if callback is not None:
                try:
                    await callback.answer()
                except Exception:
                    pass

        try:
            return await handler(event, data)
        except TelegramBadRequest as e:
            # «message is not modified» — не ошибка: юзер повторно нажал кнопку и
            # Telegram отклонил правку идентичным контентом. Экран уже верный —
            # тихо выходим, не записывая ошибку и не алертя.
            if "message is not modified" in str(e):
                await clear_spinner()
                return None
            # Прочие BadRequest — реальные баги, обрабатываем штатно.
            await report_and_raise(e)
        except _TRANSIENT_TG_ERRORS as e:
            # Кратковременный сетевой/инфраструктурный сбой при ответе Telegram.
            # Не код-баг: не шлём алерт по каждому нажатию и не сыплем трейсбэком,
            # фиксируем как blip для ops и даём юзеру повторить нажатие.
            AnalyticsService.record(tg_id, event_type, "error")
            logger.warning(
                f"Сетевой сбой при обработке {event_type}: {type(e).__name__}: {e}"
            )
            await clear_spinner()
            return None
        except Exception as e:
            await report_and_raise(e)
