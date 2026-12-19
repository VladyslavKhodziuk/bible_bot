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
    "app.greeting.morning",
    "app.greeting.day",
    "app.greeting.evening",
    "app.greeting.night",
    "app.error.generic",
    "app.error.offline",
}


def _app_only(lang: str) -> set[str]:
    return {
        k
        for k in export_app_strings(lang)
        if k.startswith("app.") and not k.startswith("app.bible.")
    }


def _all_keys(lang: str) -> set[str]:
    # у en/es другие формы множественного числа; названия переводов зависят от языка
    return {
        k
        for k in export_app_strings(lang)
        if not k.startswith("translation_names.") and not k.startswith("app.bible.chapters_")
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
    "search_min", "translation_missing_book", "counter_progress_toast",
}  # fmt: skip
_PLURAL = {"en": ("one", "other"), "es": ("one", "other")}


@pytest.mark.parametrize("lang", _LANGS)
def test_bible_keys_present(lang: str) -> None:
    got = {k[len("app.bible.") :] for k in export_app_strings(lang) if k.startswith("app.bible.")}
    forms = {f"chapters_{f}" for f in _PLURAL.get(lang, ("one", "few", "many", "other"))}
    assert got == _BIBLE_KEYS | forms


@pytest.mark.parametrize("lang", _LANGS)
def test_counter_and_translation_names_exported(lang: str) -> None:
    from services.bible_service import BibleService

    data = export_app_strings(lang)
    assert any(k.startswith("counter.") for k in data)
    BibleService.load()
    for code in BibleService.get_translations_for_lang(lang):
        assert f"translation_names.{code}" in data, code


@pytest.mark.parametrize("lang", _LANGS)
def test_export_size_under_60kb(lang: str) -> None:
    import json

    assert len(json.dumps(export_app_strings(lang), ensure_ascii=False).encode()) < 60_000
