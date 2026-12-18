"""Доменные ошибки сервисов. Без зависимостей от aiogram/fastapi/pydantic."""


class DomainError(Exception):
    """Базовая ошибка бизнес-логики; транспортный слой сам выбирает представление."""


class NotFound(DomainError):
    """Сущность не существует или не принадлежит пользователю."""


class Forbidden(DomainError):
    """Действие недопустимо для пользователя."""


class LimitExceeded(DomainError):
    """Превышен лимит (активных планов, просьб и т.п.)."""

    def __init__(self, limit: int) -> None:
        super().__init__(f"limit exceeded: {limit}")
        self.limit = limit


class Conflict(DomainError):
    """Состояние не позволяет выполнить действие (например, повтор)."""


class Throttled(DomainError):
    """Слишком частые действия пользователя (троттлинг)."""
