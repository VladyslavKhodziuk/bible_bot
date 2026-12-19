from typing import Any

import pytest

from services.counter_display import CounterKind, build_counter_extra, counter_kind
from services.counter_service import CounterResult


def _result(**kw: Any) -> CounterResult:
    r = CounterResult()
    r.already_explained = True
    for k, v in kw.items():
        setattr(r, k, v)
    return r


CASES: dict[str, CounterResult] = {
    "onboarding_over_milestone": _result(
        already_explained=False, milestone_reached=7, streak_grew=True, count=7
    ),
    "milestone_7": _result(milestone_reached=7, streak_grew=True, count=7),
    "milestone_without_text": _result(milestone_reached=5, streak_grew=True, count=5),
    "progress": _result(streak_grew=True, count=4),
    "same_day": _result(same_day=True, count=4),
}

KINDS: dict[str, CounterKind | None] = {
    "onboarding_over_milestone": "onboarding",
    "milestone_7": "milestone",
    "milestone_without_text": None,
    "progress": "progress",
    "same_day": None,
}

_DISMISS = ("Понятно 🙌", "counter:onboarding_done")

# Снимок build_counter_extra(…, "ru") до рефакторинга:
# (текст, кнопки (text, callback_data), is_onboarding).
SNAPSHOT: dict[str, tuple[str, list[tuple[str, str]], bool] | None] = {
    "onboarding_over_milestone": (
        "📖 <b>Засчитан первый день со Словом!</b>\n\n"
        "Каждый день, когда ты читаешь стих дня или открываешь главу Библии, добавляется к твоему "
        "счётчику. Он только растёт — пропуски ничего не сбрасывают.\n\n"
        "Без гонки и без давления. Возвращайся к Слову, когда хочешь 🙏\n",
        [_DISMISS],
        True,
    ),
    "milestone_7": (
        "✨ Целая неделя со Словом!\n\n"
        "Если тебе нравится этот бот, поддержи проект — чтобы он мог развиваться 🙏",
        [("💛 Поддержать проект", "donate"), _DISMISS],
        False,
    ),
    "milestone_without_text": None,
    "progress": ("📖 Уже 4 дней со Словом!", [_DISMISS], False),
    "same_day": None,
}


@pytest.mark.parametrize("name", list(CASES))
def test_counter_kind(name: str) -> None:
    assert counter_kind(CASES[name], "ru") == KINDS[name]


@pytest.mark.parametrize("name", list(CASES))
def test_build_counter_extra_unchanged(name: str) -> None:
    extra = build_counter_extra(CASES[name], "ru")
    if extra is None:
        assert SNAPSHOT[name] is None
        return
    text, markup, is_onboarding = extra
    buttons = [(b.text, b.callback_data) for row in markup.inline_keyboard for b in row]
    assert (text, buttons, is_onboarding) == SNAPSHOT[name]
