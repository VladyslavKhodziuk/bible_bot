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
    return {k for k in export_app_strings(lang) if k.startswith("app.")}


def _all_keys(lang: str) -> set[str]:
    return set(export_app_strings(lang))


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
