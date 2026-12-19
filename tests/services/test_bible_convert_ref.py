from collections.abc import Iterator

import pytest

from services.bible_service import BibleService


@pytest.fixture(autouse=True)
def vmap() -> Iterator[None]:
    """Только карта версификации (авто + ручная), без загрузки текстов Библий."""
    saved = BibleService._versification_map
    BibleService._versification_map = {}
    BibleService._load_versification_map()
    yield
    BibleService._versification_map = saved


def test_same_translation_unchanged() -> None:
    assert BibleService.convert_ref("ps", 18, 2, "ru_nrt", "ru_nrt") == (18, 2)


def test_canonical_to_translation_with_entry() -> None:
    assert BibleService.convert_ref("mt", 22, 37, "en_kjv", "en_asv") == (22, 38)


def test_translation_with_entry_to_one_without() -> None:
    assert BibleService.convert_ref("mt", 22, 38, "en_asv", "en_kjv") == (22, 37)


def test_psalm_between_traditions() -> None:
    # Пс 19:1 (канон): ru_nrt — 18:2, uk_khomenko — 19:2, uk_turkoniak — 18:1.
    assert BibleService.convert_ref("ps", 18, 2, "ru_nrt", "uk_khomenko") == (19, 2)
    assert BibleService.convert_ref("ps", 18, 2, "ru_nrt", "uk_turkoniak") == (18, 1)
    assert BibleService.convert_ref("ps", 19, 2, "uk_khomenko", "ru_nrt") == (18, 2)
    assert BibleService.convert_ref("ps", 18, 2, "ru_nrt", "en_kjv") == (19, 1)


def test_inverse_of_direct_for_every_entry() -> None:
    for dst, entries in BibleService._versification_map.items():
        for key, (ch, v) in entries.items():
            abbrev, ref = key.split(" ")
            c_ch, c_v = (int(x) for x in ref.split(":"))
            assert BibleService.convert_ref(abbrev, c_ch, c_v, "en_kjv", dst) == (ch, v), key
            assert BibleService.convert_ref(abbrev, ch, v, dst, "en_kjv") == (c_ch, c_v), key


def test_no_entry_unchanged() -> None:
    assert BibleService.convert_ref("gn", 1, 1, "ru_nrt", "uk_khomenko") == (1, 1)
    assert BibleService.convert_ref("gn", 1, 1, "unknown", "other") == (1, 1)


def test_ambiguous_reverse_keeps_number(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        BibleService,
        "_versification_map",
        {"xx": {"ps 9:1": [9, 2], "ps 9:2": [9, 2]}, "yy": {"ps 9:1": [10, 1]}},
    )
    assert BibleService.convert_ref("ps", 9, 2, "xx", "yy") == (9, 2)
    # Однозначный обратный: канон 9:1 → в yy 10:1.
    monkeypatch.setitem(BibleService._versification_map, "xx", {"ps 9:1": [9, 2]})
    assert BibleService.convert_ref("ps", 9, 2, "xx", "yy") == (10, 1)
