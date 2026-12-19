import pytest

from services.analytics_service import INBOUND_KINDS, USER_KINDS, AnalyticsService


def test_api_kind_counts_as_user_and_inbound() -> None:
    assert "api" in USER_KINDS and "api" in INBOUND_KINDS
    AnalyticsService.record(1, "api:me", "api")
    assert AnalyticsService._by_category["api:me"] == 1
    assert 1 in AnalyticsService._active
    assert sum(AnalyticsService._per_minute.values()) == 1


async def test_daily_report_renders_with_api_events() -> None:
    AnalyticsService.record(1, "api:me", "api")
    await AnalyticsService.flush()
    text = await AnalyticsService.build_daily_report()
    assert isinstance(text, str) and text


@pytest.mark.parametrize("data", ["read:ch:GEN:1", "open_menu", "plan:open:3", "unknown", None])
def test_old_bot_callbacks_are_counted_as_moved(data):
    assert AnalyticsService.classify_callback(data) == "moved"


def test_noop_callback_is_ignored():
    assert AnalyticsService.classify_callback("noop") is None
