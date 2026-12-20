"""Peak hour sensor with hourly and weekday distributions."""

from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Heatmap, Play, SpindleApiClient, SpindleConnectionError, Totals, Users
from custom_components.spindle.sensor import SpindlePeakHourSensor

URL = "http://spindle.invalid:3590"
# Structure of Spindle's real response (sparse, weekday 0 = Sunday), fictitious values.
CELLS = [
    {"weekday": 0, "hour": 10, "plays": 3},
    {"weekday": 2, "hour": 20, "plays": 6},
    {"weekday": 5, "hour": 18, "plays": 11},
    {"weekday": 6, "hour": 9, "plays": 4},
]


@pytest.mark.real_api
async def test_heatmap_parsing():
    client = SpindleApiClient(URL, "", AsyncMock())
    bad = [
        *CELLS,
        {"weekday": 7, "hour": 1, "plays": 1},
        {"weekday": 1, "hour": 24, "plays": 1},
        {"weekday": 1, "hour": 2, "plays": -1},
        {"weekday": "1", "hour": 2, "plays": 1},
        None,
    ]
    with patch.object(client, "_get", side_effect=[bad, {}]) as get:
        heatmap = await client.heatmap("alice", "30d", 3600)
        with pytest.raises(Exception, match="Invalid heatmap"):
            await client.heatmap("alice", "30d", 3600)
    get.assert_any_await("heatmap", user="alice", range="30d", tz="3600")
    assert len(heatmap.hourly) == 24 and sum(heatmap.hourly) == 24
    assert heatmap.hourly[18] == 11 and heatmap.hourly[10] == 3
    # Monday first: Sunday (0) moves to the end, Friday (5) to index 4.
    assert heatmap.weekday == (0, 6, 0, 0, 11, 4, 3)
    assert heatmap.peak_hour == 18
    # Day × hour grid, Monday first: Friday 18:00 has 11 plays, Sunday 10:00 is the last row.
    assert len(heatmap.grid) == 7 and all(len(row) == 24 for row in heatmap.grid)
    assert heatmap.grid[4][18] == 11 and heatmap.grid[6][10] == 3
    assert sum(map(sum, heatmap.grid)) == 24


def test_peak_hour_ties_and_empty():
    hourly = [0] * 24
    hourly[21] = hourly[7] = 5
    assert Heatmap(tuple(hourly), (0,) * 7).peak_hour == 7
    assert Heatmap((0,) * 24, (0,) * 7).peak_hour is None
    assert {"hourly_plays", "weekday_plays", "weekday_hourly_plays"} <= SpindlePeakHourSensor._unrecorded_attributes


async def test_peak_hour_sensor_uses_local_offset(hass: HomeAssistant):
    hourly = [0] * 24
    hourly[18] = 11
    offsets = []

    def heatmap(user, period, tz_offset):
        offsets.append(tz_offset)
        if period == "30d":
            raise SpindleConnectionError
        if period == "7d":
            grid = [[0] * 24 for _ in range(7)]
            grid[4][18] = 11
            return Heatmap(tuple(hourly), (0, 6, 0, 0, 11, 4, 3), tuple(map(tuple, grid)))

    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all"})
    entry.add_to_hass(hass)
    madrid_winter = datetime(2026, 12, 20, 12, tzinfo=timezone(timedelta(hours=1)))
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(
            SpindleApiClient,
            "last_play",
            return_value=Play("a01", "Song One", "Artist A", "Album Alpha", datetime(2026, 1, 5, tzinfo=UTC)),
        ),
        patch.object(SpindleApiClient, "heatmap", side_effect=heatmap),
        patch("custom_components.spindle.coordinator.dt_util.now", return_value=madrid_winter),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert set(offsets) == {3600}
    registry = er.async_get(hass)

    def state(suffix):
        return hass.states.get(registry.async_get_entity_id("sensor", "spindle", f"{entry.entry_id}:alice:{suffix}"))

    peak = state("7d:peak_hour")
    assert peak.state == "18:00"
    assert peak.name.endswith("Peak hour (7d)")
    assert "state_class" not in peak.attributes
    assert peak.attributes["hourly_plays"] == hourly
    assert peak.attributes["weekday_plays"] == [0, 6, 0, 0, 11, 4, 3]
    assert peak.attributes["weekday_hourly_plays"][4][18] == 11
    assert state("30d:peak_hour").state == "unavailable"
