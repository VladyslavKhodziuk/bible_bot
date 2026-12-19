from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from config import DONATE_STARS_MAX, DONATE_STARS_MIN
from services import timezones
from services.ai_pastor_service import MAX_QUESTION_LENGTH, MIN_QUESTION_LENGTH
from services.bible_service import TRANSLATIONS
from services.counter_display import CounterKind
from services.feedback_service import MIN_TEXT_LENGTH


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
    notifications_enabled: bool
    notification_time: str
    prayer_notifications_enabled: bool
    prayer_notification_time: str


def _known_translation(v: str) -> str:
    if v not in TRANSLATIONS:
        raise ValueError("unknown translation")
    return v


KnownTranslation = Annotated[str, AfterValidator(_known_translation)]
Note = Annotated[str | None, Field(max_length=500)]


def _valid_timezone(v: str) -> str:
    if not timezones.is_valid(v):
        raise ValueError("unknown timezone")
    return v


class SettingsIn(BaseModel):
    translation: KnownTranslation | None = None
    lang: Literal["ru", "en", "es", "uk"] | None = None
    timezone: Annotated[str, AfterValidator(_valid_timezone)] | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "SettingsIn":
        if self.translation is None and self.lang is None and self.timezone is None:
            raise ValueError("at least one field is required")
        return self


class TimezoneOut(BaseModel):
    name: str
    label: str


class TimezonesOut(BaseModel):
    current: str
    items: list[TimezoneOut]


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
    translation: KnownTranslation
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


class BookmarkIn(BaseModel):
    translation: KnownTranslation
    abbrev: str = Field(max_length=10)
    chapter: int
    verse: int = Field(ge=1)
    note: Note = None


class BookmarkNoteIn(BaseModel):
    note: Note


class BookmarkOut(BaseModel):
    id: int
    abbrev: str
    book_name: str
    chapter: int
    verse: int
    translation: str | None
    note: str | None
    text: str | None
    created_at: datetime


class BookmarksOut(BaseModel):
    items: list[BookmarkOut]
    total: int
    max: int


class HomeVerseOut(BaseModel):
    abbrev: str
    book_name: str
    chapter: int
    verse: int
    text: str
    translation: str
    bookmark_id: int | None


class HomeWisdomOut(BaseModel):
    abbrev: str
    book_name: str
    chapter: int
    verse: int
    text: str
    translation: str
    theme: str
    reflection: str


class ResumePlanOut(BaseModel):
    kind: Literal["plan"]
    plan_id: str
    plan_name: str
    day: int
    total_days: int
    percent: int
    abbrev: str
    book_name: str
    chapter: int


class ResumePositionOut(BaseModel):
    kind: Literal["position"]
    abbrev: str
    book_name: str
    chapter: int
    verse: int
    translation: str


class HomeOut(BaseModel):
    verse: HomeVerseOut
    wisdom: HomeWisdomOut | None
    resume: Annotated[ResumePlanOut | ResumePositionOut | None, Field(discriminator="kind")]


class ReadingRefOut(BaseModel):
    abbrev: str
    book_name: str
    chapter: int


class PlanOut(BaseModel):
    id: str
    name: str
    emoji: str
    days: int
    cover: str
    active_progress_id: int | None


class PlanDayOut(BaseModel):
    day: int
    readings: list[ReadingRefOut]


class PlanDetailOut(PlanOut):
    description: str
    first_days: list[PlanDayOut]


class ProgressOut(BaseModel):
    id: int
    plan_id: str
    name: str
    emoji: str
    cover: str
    status: Literal["active", "completed", "abandoned"]
    day: int
    total_days: int
    percent: int
    completed_today: bool
    today_readings: list[ReadingRefOut]
    finish_estimate: date
    notification_enabled: bool
    notification_time: str


class PlanHistoryItemOut(BaseModel):
    id: int
    plan_id: str
    name: str
    emoji: str
    status: Literal["completed", "abandoned"]
    completed_count: int
    total_days: int
    percent: int
    started_at: datetime  # UTC без зоны
    completed_at: datetime | None


class PlanHistoryOut(BaseModel):
    items: list[PlanHistoryItemOut]


class PlansOut(BaseModel):
    active: list[ProgressOut]
    catalog: list[PlanOut]
    max_active: int


class CompleteDayOut(BaseModel):
    result: Literal["completed", "plan_finished", "already_today"]
    milestone: int | None
    progress: ProgressOut
    reading_days: int
    kind: CounterKind | None
    counter_milestone: int | None


_HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"


class NotificationIn(BaseModel):
    enabled: bool | None = None
    time: Annotated[str, Field(pattern=_HHMM)] | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "NotificationIn":
        if self.enabled is None and self.time is None:
            raise ValueError("enabled or time is required")
        return self


class NotificationsIn(BaseModel):
    verse: NotificationIn | None = None
    prayer: NotificationIn | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "NotificationsIn":
        if self.verse is None and self.prayer is None:
            raise ValueError("verse or prayer is required")
        return self


# ── Молитвы ──────────────────────────────────────────────────────────────────

PrayerTag = Literal["family", "work", "health", "gratitude"]
RequestTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


def _blank_to_none(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v or None


class PrayerRefOut(BaseModel):
    abbrev: str
    chapter: int
    verse: int
    book: str
    text: str


class PrayerOut(BaseModel):
    id: str
    title: str
    text: str
    ref: PrayerRefOut | None
    is_favorite: bool


class PrayerTodayOut(BaseModel):
    prayer: PrayerOut | None
    date: date
    amen_today: bool
    prayer_days: int


class AmenOut(BaseModel):
    count: int
    same_day: bool
    kind: CounterKind | None
    milestone: int | None


class PrayerTopicOut(BaseModel):
    id: str
    emoji: str
    name: str


class PrayerSectionOut(BaseModel):
    id: str
    name: str
    topics: list[PrayerTopicOut]


class PrayerTopicsOut(BaseModel):
    sections: list[PrayerSectionOut]


class PrayerTopicCardOut(BaseModel):
    topic: PrayerTopicOut
    prayer: PrayerOut
    is_pool: bool


class PrayerFavoritesOut(BaseModel):
    items: list[PrayerOut]
    max: int


class PrayerRequestIn(BaseModel):
    title: RequestTitle
    text: Annotated[str | None, Field(max_length=1000)] = None
    tag: PrayerTag | None = None

    _strip_text = field_validator("text")(_blank_to_none)


class PrayerRequestPatch(BaseModel):
    """Меняются только переданные поля (``model_fields_set``); ``null`` в text/tag стирает."""

    title: RequestTitle | None = None
    text: Annotated[str | None, Field(max_length=1000)] = None
    tag: PrayerTag | None = None
    answered: bool | None = None

    _strip_text = field_validator("text")(_blank_to_none)

    @model_validator(mode="after")
    def _title_not_null(self) -> "PrayerRequestPatch":
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("title must not be null")
        return self


class PrayerRequestOut(BaseModel):
    id: int
    title: str
    text: str | None
    tag: PrayerTag | None
    answered_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PrayerRequestsOut(BaseModel):
    items: list[PrayerRequestOut]
    total: int
    max: int


# ── Донаты ───────────────────────────────────────────────────────────────────


class DonateMethodOut(BaseModel):
    kind: Literal["monobank", "bizum", "revolut", "paypal", "crypto"]
    url: str | None = None  # внешняя ссылка; у Bizum её нет
    phone: str | None = None  # только Bizum: номер для копирования


class StarPresetOut(BaseModel):
    stars: int
    usd: int


class DonateOptionsOut(BaseModel):
    presets: list[StarPresetOut]
    min_stars: int
    max_stars: int
    methods: list[DonateMethodOut]


class StarsInvoiceIn(BaseModel):
    amount: Annotated[int, Field(ge=DONATE_STARS_MIN, le=DONATE_STARS_MAX)]


class InvoiceOut(BaseModel):
    url: str


# ── Обратная связь ───────────────────────────────────────────────────────────


class FeedbackIn(BaseModel):
    kind: Literal["idea", "bug", "review", "question"]
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=MIN_TEXT_LENGTH, max_length=2000)
    ]


# ── ИИ Пастырь ───────────────────────────────────────────────────────────────


class AiMessageOut(BaseModel):
    question: str
    answer: str
    is_crisis: bool
    created_at: datetime


class AiStatusOut(BaseModel):
    consented: bool
    limit: int
    remaining: int
    history: list[AiMessageOut]


class AiAskIn(BaseModel):
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=MIN_QUESTION_LENGTH,
            max_length=MAX_QUESTION_LENGTH,
        ),
    ]


class AiAnswerOut(BaseModel):
    """answer=None — модель недоступна, попытка не потрачена."""

    answer: str | None
    is_crisis: bool
    remaining: int
