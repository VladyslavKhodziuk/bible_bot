from typing import Literal

from pydantic import BaseModel, Field, field_validator

from services.bible_service import TRANSLATIONS
from services.counter_display import CounterKind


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
    chapters_read: int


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


class ReadIn(BaseModel):
    translation: str
    abbrev: str = Field(max_length=10)
    chapter: int
    verse: int = Field(default=1, ge=1)


class ReadOut(BaseModel):
    reading_days: int
    kind: CounterKind | None
    milestone: int | None
    chapters_read: int


class SearchHitOut(BaseModel):
    abbrev: str
    book_name: str
    chapter: int
    verse: int
    text: str
    match_start: int
    match_len: int


class SearchOut(BaseModel):
    total: int
    truncated: bool
    items: list[SearchHitOut]


class TopicOut(BaseModel):
    id: str
    emoji: str
    name: str


class TopicVerseOut(BaseModel):
    abbrev: str
    book_name: str
    chapter: int
    verse: int
    text: str


class TopicDetailOut(BaseModel):
    id: str
    emoji: str
    name: str
    intro: str
    verses: list[TopicVerseOut]
