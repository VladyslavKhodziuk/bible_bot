from contextvars import ContextVar

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import async_session
from models import User
from services.bible_service import BibleService
from services.i18n import resolve_user_lang
from services.timezones import resolve_user_timezone

# Кэш юзеров на время одного апдейта: хендлеры зовут UserService.get по
# нескольку раз за нажатие, а в БД идёт один запрос. AnalyticsMiddleware
# заводит пустой кэш в начале каждого апдейта; вне апдейта (scheduler) кэша
# нет и get всегда читает БД. Любая запись в User обязана звать forget().
_update_cache: ContextVar[dict[int, User | None] | None] = ContextVar(
    "user_update_cache", default=None
)


class UserService:
    """Работа с пользователями: создание, получение, обновление."""

    @staticmethod
    def start_update_cache() -> None:
        """Новый пустой кэш для текущего апдейта (зовёт middleware)."""
        _update_cache.set({})

    @staticmethod
    def forget(tg_id: int) -> None:
        """Сбросить кэш юзера после записи в User, чтобы get перечитал БД."""
        cache = _update_cache.get()
        if cache is not None:
            cache.pop(tg_id, None)

    @staticmethod
    async def get(tg_id: int) -> User | None:
        """Получить пользователя по Telegram ID. Вернёт None, если нет."""
        cache = _update_cache.get()
        if cache is not None and tg_id in cache:
            return cache[tg_id]
        async with async_session() as session:
            result = await session.execute(
                select(User).where(User.tg_id == tg_id)
            )
            user = result.scalar_one_or_none()
        if cache is not None:
            cache[tg_id] = user
        return user

    @staticmethod
    async def create(
        tg_id: int,
        username: str | None,
        first_name: str | None,
        lang: str = "en",
        timezone: str | None = None,
    ) -> User:
        """Создать нового пользователя. Перевод Библии подбирается под язык.

        timezone=None → берётся default колонки (DEFAULT_TZ из config.py).
        """
        UserService.forget(tg_id)
        translation = BibleService.get_translation_for_lang(lang)
        async with async_session() as session:
            kwargs = {
                "tg_id": tg_id,
                "username": username,
                "first_name": first_name,
                "lang": lang,
                "translation": translation,
            }
            if timezone is not None:
                kwargs["timezone"] = timezone
            user = User(**kwargs)
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user

    @staticmethod
    async def get_or_create(
        tg_id: int,
        *,
        username: str | None,
        first_name: str | None,
        language_code: str | None,
    ) -> tuple[User, bool]:
        """Вернуть юзера; если нет — создать с языком из Telegram language_code.

        Возвращает (user, is_new). is_new=True означает, что юзер был создан
        прямо сейчас — вызывающий может показать приветствие для нового юзера.
        """
        user = await UserService.get(tg_id)
        if user is not None:
            return user, False
        lang = resolve_user_lang(language_code)
        timezone = resolve_user_timezone(language_code)
        try:
            user = await UserService.create(
                tg_id=tg_id,
                username=username,
                first_name=first_name,
                lang=lang,
                timezone=timezone,
            )
        except IntegrityError:
            # Параллельный запрос (первое открытие Mini App шлёт несколько запросов
            # разом) успел создать юзера между нашим get и create. Не нашли — значит
            # это какая-то другая проблема целостности, её не скрываем.
            UserService.forget(tg_id)
            existing = await UserService.get(tg_id)
            if existing is None:
                raise
            return existing, False
        return user, True

    @staticmethod
    async def set_language(tg_id: int, lang: str) -> None:
        """Сменить язык пользователя.

        Перевод Библии автоматически переключается на соответствующий языку.
        """
        UserService.forget(tg_id)
        new_translation = BibleService.get_translation_for_lang(lang)
        async with async_session() as session:
            result = await session.execute(
                select(User).where(User.tg_id == tg_id)
            )
            user = result.scalar_one_or_none()
            if user:
                user.lang = lang
                user.translation = new_translation  # всегда меняем
                await session.commit()

    @staticmethod
    async def set_translation(tg_id: int, translation: str) -> None:
        """Сменить только перевод Библии (язык интерфейса не трогаем).

        Понадобится позже, когда добавим в настройки выбор перевода.
        """
        UserService.forget(tg_id)
        async with async_session() as session:
            result = await session.execute(
                select(User).where(User.tg_id == tg_id)
            )
            user = result.scalar_one_or_none()
            if user:
                user.translation = translation
                await session.commit()

    @staticmethod
    async def set_notifications(
            tg_id: int,
            enabled: bool | None = None,
            time: str | None = None,
    ) -> None:
        """Включить/выключить уведомления и/или изменить время."""
        UserService.forget(tg_id)
        async with async_session() as session:
            result = await session.execute(
                select(User).where(User.tg_id == tg_id)
            )
            user = result.scalar_one_or_none()
            if not user:
                return
            if enabled is not None:
                user.notifications_enabled = enabled
            if time is not None:
                user.notification_time = time
            await session.commit()

    @staticmethod
    async def set_prayer_notifications(
            tg_id: int,
            enabled: bool | None = None,
            time: str | None = None,
    ) -> None:
        """Включить/выключить напоминание о молитве и/или изменить время."""
        UserService.forget(tg_id)
        async with async_session() as session:
            result = await session.execute(
                select(User).where(User.tg_id == tg_id)
            )
            user = result.scalar_one_or_none()
            if not user:
                return
            if enabled is not None:
                user.prayer_notifications_enabled = enabled
            if time is not None:
                user.prayer_notification_time = time
            await session.commit()

    @staticmethod
    async def set_timezone(tg_id: int, tz_name: str) -> None:
        """Сменить часовой пояс пользователя (IANA-имя)."""
        UserService.forget(tg_id)
        async with async_session() as session:
            result = await session.execute(
                select(User).where(User.tg_id == tg_id)
            )
            user = result.scalar_one_or_none()
            if user:
                user.timezone = tz_name
                await session.commit()

    @staticmethod
    async def get_users_for_notification(time_str: str) -> list[User]:
        """Получить всех юзеров, которым сейчас нужно отправить уведомление.

        time_str: текущее время в формате 'HH:MM'.
        """
        async with async_session() as session:
            result = await session.execute(
                select(User).where(
                    User.notifications_enabled == True,
                    User.notification_time == time_str,
                )
            )
            return list(result.scalars().all())