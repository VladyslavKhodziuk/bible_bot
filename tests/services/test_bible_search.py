import pytest

from services.bible_service import BibleService


@pytest.fixture(scope="module", autouse=True)
def _bible() -> None:
    BibleService.load()


def _testament(abbrev: str) -> str:
    return BibleService._books_meta[abbrev]["testament"]


def test_search_min_length() -> None:
    assert BibleService.search("и", "ru_synodal") == []


def test_search_limit_200() -> None:
    assert len(BibleService.search("не", "ru_synodal")) == 200


def test_testament_applied_before_limit() -> None:
    res = BibleService.search("не", "ru_synodal", testament="ot")
    assert len(res) == 200
    assert {_testament(r["abbrev"]) for r in res} == {"ot"}


def test_testament_nt_small_query() -> None:
    full = BibleService.search("любовь", "ru_synodal", max_results=10**6)
    expected = [r for r in full if _testament(r["abbrev"]) == "nt"]
    res = BibleService.search("любовь", "ru_synodal", max_results=10**6, testament="nt")
    assert res == expected
    assert res


def test_no_testament_unchanged() -> None:
    a = BibleService.search("любовь", "ru_synodal", max_results=10**6)
    b = BibleService.search("любовь", "ru_synodal", max_results=10**6, testament=None)
    assert a == b
