"""Plays and listening time today, and the listening streak."""

from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Day, Play, SpindleApiClient, SpindleConnectionError, Totals, Users
from custom_components.spindle.coordinator import daily_stats

URL = "http://spindle.invalid:3590"
# Structure of Spindle's /api/timeseries?bucket=day response, fictitious values.
BUCKETS = [
    {"bucket": 20440, "plays": 4, "seconds": 900.5},
    {"bucket": 20442, "plays": 7, "seconds": 1500.0},
    {"bucket": 20441, "plays": 2, "seconds": 430.0},
]
# 2026-12-20 12:00 in Madrid (UTC+1): local day 20442.
MADRID = datetime(2026, 12, 20, 12, tzinfo=timezone(timedelta(hours=1)))
TODAY = (int(MADRID.timestamp()) + 3600) // 86400


@pytest.mark.real_api
async def test_daily_parsing():
    client = SpindleApiClient(URL, "", AsyncMock())
    bad = [*BUCKETS, {"bucket": "20443", "plays": 1}, {"bucket": 20444, "plays": -1}, None]
    with patch.object(client, "_get", side_effect=[bad, {}]) as get:
        days = await client.daily("alice", 3600)
        with pytest.raises(Exception, match="Invalid timeseries"):
            await client.daily("alice", 3600)
    get.assert_any_await("timeseries", user="alice", range="year", bucket="day", tz="3600")
    assert days == [Day(20440, 4, 900.5), Day(20441, 2, 430.0), Day(20442, 7, 1500.0)]


def test_streak():
    days = [Day(d, 1, 60.0) for d in (10, 12, 13, 14)]
    assert daily_stats(days, 14).streak == 3
    assert daily_stats(days, 14).listened_today is True
    # Today without plays yet: the streak still counts up to yesterday.
    today = daily_stats(days, 15)
    assert (today.streak, today.listened_today, today.plays_today, today.seconds_today) == (3, False, 0, 0.0)
    assert daily_stats(days, 16).streak == 0
    assert daily_stats([], 16).streak == 0
    assert daily_stats([Day(14, 0, 0.0)], 14).streak == 0


async def test_daily_sensors(hass: HomeAssistant):
    calls = {"n": 0}

    def daily(user, tz_offset):
        calls["n"] += 1
        assert tz_offset == 3600
        if calls["n"] > 1:
            raise SpindleConnectionError
        return [Day(TODAY - 2, 4, 900.5), Day(TODAY - 1, 2, 430.0), Day(TODAY, 7, 1500.0)]

    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all"})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(
            SpindleApiClient,
            "last_play",
            return_value=Play("a01", "Song One", "Artist A", "Album Alpha", datetime(2026, 1, 5, tzinfo=UTC)),
        ),
        patch.object(SpindleApiClient, "daily", side_effect=daily),
        patch("custom_components.spindle.coordinator.dt_util.now", return_value=MADRID),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)

        def state(key):
            return hass.states.get(registry.async_get_entity_id("sensor", "spindle", f"{entry.entry_id}:alice:{key}"))

        plays = state("current:plays_today")
        assert plays.state == "7"
        assert plays.name.endswith("Plays (today)")
        assert plays.attributes["state_class"] == "total_increasing"
        assert plays.attributes["unit_of_measurement"] == "plays"
        seconds = state("current:seconds_today")
        assert float(seconds.state) == pytest.approx(1500 / 3600)
        assert seconds.attributes["unit_of_measurement"] == "h"
        streak = state("current:streak")
        assert streak.state == "3"
        assert streak.attributes["unit_of_measurement"] == "d"
        assert streak.attributes["state_class"] == "measurement"
        assert streak.attributes["listened_today"] is True
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert state("current:streak").state == "unavailable"
        assert state("current:plays_today").state == "unavailable"
