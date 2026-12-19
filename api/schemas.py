from typing import Literal

from pydantic import BaseModel, field_validator

from services.bible_service import TRANSLATIONS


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


class SettingsIn(BaseModel):
    translation: str

    @field_validator("translation")
    @classmethod
    def _known(cls, v: str) -> str:
        if v not in TRANSLATIONS:
            raise ValueError("unknown translation")
        return v


class TranslationOut(BaseModel):
    code: str
    name_key: str


class TranslationsOut(BaseModel):
    current: str
    items: list[TranslationOut]


class BookOut(BaseModel):
    abbrev: str
    name: str
    testament: Literal["ot", "nt", "dc"]
    chapters: int


class BooksOut(BaseModel):
    items: list[BookOut]


class ChapterRefOut(BaseModel):
    abbrev: str
    chapter: int


class ChapterOut(BaseModel):
    translation: str
    abbrev: str
    book_name: str
    chapter: int
    chapters_in_book: int
    verses: list[str]
    prev: ChapterRefOut | None
    next: ChapterRefOut | None
    bookmarks: dict[int, int]
