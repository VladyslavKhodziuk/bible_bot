import httpx
import pytest

from services.i18n import export_app_strings

_LANGS = ("ru", "en", "es", "uk")
_APP_KEYS = {
    "app.tabs.home",
    "app.tabs.bible",
    "app.tabs.plans",
    "app.tabs.prayers",
    "app.tabs.profile",
    "app.tabs.pastor",
    "app.greeting.morning",
    "app.greeting.day",
    "app.greeting.evening",
    "app.greeting.night",
    "app.error.generic",
    "app.error.offline",
    "app.error.retry",
    "app.loading",
}


def _app_only(lang: str) -> set[str]:
    return {
        k
        for k in export_app_strings(lang)
        if k.startswith("app.")
        and not k.startswith(
            ("app.bible.", "app.home.", "app.plans.", "app.prayers.", "app.profile.", "app.ai.")
        )
    }


def _all_keys(lang: str) -> set[str]:
    # у en/es другие формы множественного числа
    return {
        k
        for k in export_app_strings(lang)
        if not k.startswith(("app.bible.chapters_", "app.home.days_", "app.plans.days_"))
    }


@pytest.mark.parametrize("lang", _LANGS)
def test_app_keys_present(lang: str) -> None:
    assert _app_only(lang) == _APP_KEYS


def test_all_locales_have_same_app_keys() -> None:
    keys = {lang: _all_keys(lang) for lang in _LANGS}
    assert keys["ru"] == keys["en"] == keys["es"] == keys["uk"]


def test_export_includes_faq_and_only_strings() -> None:
    data = export_app_strings("ru")
    assert any(k.startswith("faq.") for k in data)
    assert all(isinstance(v, str) for v in data.values())


async def test_i18n_unknown_lang_falls_back_to_uk(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/i18n/de")
    assert r.status_code == 200
    assert r.json() == export_app_strings("uk")


async def test_i18n_public_and_cacheable(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/i18n/en")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=3600"
    assert r.json() == export_app_strings("en")


_BIBLE_KEYS = {
    "title", "search_placeholder", "topics", "bookmarks_row", "ot", "nt", "dc_title",
    "choose_chapter", "translation", "font_size", "prev", "next",
    "verse_add_bookmark", "verse_remove_bookmark", "verse_copy", "verse_share",
    "note_placeholder", "note_save", "copied", "bookmark_saved", "bookmark_limit",
    "bookmarks_empty_hint", "search_found", "search_truncated", "search_empty",
    "search_min", "search_all", "translation_missing_book", "counter_progress_toast",
    "counter_close",
}  # fmt: skip
_PLURAL = {"en": ("one", "other"), "es": ("one", "other")}


@pytest.mark.parametrize("lang", _LANGS)
def test_bible_keys_present(lang: str) -> None:
    got = {k[len("app.bible.") :] for k in export_app_strings(lang) if k.startswith("app.bible.")}
    forms = {f"chapters_{f}" for f in _PLURAL.get(lang, ("one", "few", "many", "other"))}
    assert got == _BIBLE_KEYS | forms


@pytest.mark.parametrize("lang", _LANGS)
def test_counter_and_translation_names_exported(lang: str) -> None:
    from services.bible_service import TRANSLATIONS

    data = export_app_strings(lang)
    assert any(k.startswith("counter.") for k in data)
    for code in TRANSLATIONS:
        assert data.get(f"translation_names.{code}"), code


@pytest.mark.parametrize("lang", _LANGS)
def test_export_size_under_60kb(lang: str) -> None:
    import json

    assert len(json.dumps(export_app_strings(lang), ensure_ascii=False).encode()) < 60_000


_HOME_KEYS = {
    "continue_title", "continue_plan", "continue_position", "continue_cta",
    "verse_title", "verse_bookmark", "verse_bookmarked", "verse_share", "wisdom_title",
}  # fmt: skip


@pytest.mark.parametrize("lang", _LANGS)
def test_home_keys_present(lang: str) -> None:
    got = {k[len("app.home.") :] for k in export_app_strings(lang) if k.startswith("app.home.")}
    forms = {f"days_{f}" for f in _PLURAL.get(lang, ("one", "few", "many", "other"))}
    assert got == _HOME_KEYS | forms


_PLANS_KEYS = {
    "title", "recommended", "empty_active", "filter_all", "filter_short", "filter_long",
    "in_progress", "start", "limit_reached", "already_started", "day_of", "mark_done",
    "done_today", "eta", "notification", "notif_on", "notif_time", "abandon",
    "abandon_confirm", "finished_title", "day_marked", "first_days", "today_readings",
    "milestone_25", "milestone_50", "milestone_75", "error_conflict",
}  # fmt: skip


@pytest.mark.parametrize("lang", _LANGS)
def test_plans_keys_present(lang: str) -> None:
    got = {k[len("app.plans.") :] for k in export_app_strings(lang) if k.startswith("app.plans.")}
    forms = {f"days_{f}" for f in _PLURAL.get(lang, ("one", "few", "many", "other"))}
    assert got == _PLANS_KEYS | forms


_PRAYERS_KEYS = {
    "tab_today", "tab_mine", "tab_favorites", "amen", "amen_done", "days_praying",
    "counter_progress_toast", "close", "topics", "topics_title", "random", "another",
    "empty_today", "fav_add", "fav_remove", "fav_limit", "fav_empty", "mine_active",
    "mine_answered", "tag_all", "tag_family", "tag_work", "tag_health", "tag_gratitude",
    "tag_none", "search", "add", "edit_title", "new_title", "field_title", "field_text",
    "field_tag", "save", "delete", "delete_confirm", "mark_answered", "mark_active",
    "answered_on", "limit_reached", "empty_active", "empty_answered", "empty_search", "deleted",
}  # fmt: skip


@pytest.mark.parametrize("lang", _LANGS)
def test_prayers_keys_present(lang: str) -> None:
    data = export_app_strings(lang)
    got = {k[len("app.prayers.") :] for k in data if k.startswith("app.prayers.")}
    assert got == _PRAYERS_KEYS


@pytest.mark.parametrize("lang", _LANGS)
def test_prayer_counter_texts_exported(lang: str) -> None:
    data = export_app_strings(lang)
    for key in (
        "onboarding",
        "onboarding_button",
        "daily_progress",
        "milestones.3",
        "milestones.1000",
    ):
        assert f"pray.counter.{key}" in data


_PROFILE_KEYS = {
    "title", "stats_chapters", "stats_chapters_hint", "stats_reading_days",
    "stats_prayer_days", "stats_plans", "stats_plans_empty", "bookmarks", "settings_title",
    "language", "language_hint", "translation", "timezone", "tz_offer_title",
    "tz_offer_text", "tz_offer_yes", "tz_offer_no", "saved", "notif_title", "notif_verse",
    "notif_prayer", "notif_time", "notif_plans_hint", "help_title", "faq", "ask_author",
    "feedback_idea", "feedback_bug", "feedback_review", "feedback_placeholder",
    "feedback_send", "feedback_sent", "feedback_too_short", "feedback_failed",
    "donate_title", "donate_text", "donate_custom", "donate_range", "donate_pay",
    "donate_thanks", "donate_cancelled", "donate_failed", "donate_other",
    "donate_copy_bizum", "donate_copied", "method_monobank", "method_bizum",
    "method_revolut", "method_paypal", "method_crypto", "history_title", "history_empty",
    "history_completed", "history_abandoned", "history_progress", "history_started",
    "history_finished", "history_again", "history_resume", "history_started_toast",
}  # fmt: skip


@pytest.mark.parametrize("lang", _LANGS)
def test_profile_keys_present(lang: str) -> None:
    data = export_app_strings(lang)
    got = {k[len("app.profile.") :] for k in data if k.startswith("app.profile.")}
    assert got == _PROFILE_KEYS


def test_profile_placeholders_match_across_locales() -> None:
    import re

    def ph(lang: str) -> dict[str, set[str]]:
        return {
            k: set(re.findall(r"{(\w+)}", v))
            for k, v in export_app_strings(lang).items()
            if k.startswith("app.profile.")
        }

    base = ph("ru")
    assert all(ph(lang) == base for lang in ("en", "es", "uk"))


_AI_KEYS = {
    "title", "intro", "consent.title", "consent.body", "consent.agree", "placeholder", "send",
    "thinking", "remaining", "limit_reached", "too_short", "too_long", "unavailable", "busy",
    "crisis.title", "crisis.contacts",
}  # fmt: skip


@pytest.mark.parametrize("lang", _LANGS)
def test_ai_keys_present(lang: str) -> None:
    data = export_app_strings(lang)
    got = {k[len("app.ai.") :] for k in data if k.startswith("app.ai.")}
    assert got == _AI_KEYS


@pytest.mark.parametrize("lang", _LANGS)
def test_ai_texts_have_no_html(lang: str) -> None:
    for k, v in export_app_strings(lang).items():
        if k.startswith("app.ai."):
            assert "<" not in v, k


def test_ai_placeholders_match_across_locales() -> None:
    import re

    def ph(lang: str) -> dict[str, set[str]]:
        return {
            k: set(re.findall(r"{(\w+)}", v))
            for k, v in export_app_strings(lang).items()
            if k.startswith("app.ai.")
        }

    base = ph("ru")
    assert base["app.ai.remaining"] == {"remaining", "limit"}
    assert all(ph(lang) == base for lang in ("en", "es", "uk"))


@pytest.mark.parametrize("lang", _LANGS)
def test_ai_crisis_contacts_per_language(lang: str) -> None:
    contacts = export_app_strings(lang)["app.ai.crisis.contacts"]
    expected = {"ru": "8-800-2000-122", "uk": "7333", "es": "717 003 717", "en": "befrienders.org"}
    assert expected[lang] in contacts
