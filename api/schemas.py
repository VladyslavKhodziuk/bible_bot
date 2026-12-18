from typing import Literal

from pydantic import BaseModel


class ErrorOut(BaseModel):
    error: str
    detail: str | None = None


class MeOut(BaseModel):
    tg_id: int
    first_name: str | None
    lang: Literal["ru", "en", "es", "uk"]
    translation: str
    timezone: str
    reading_days: int
    prayer_days: int
