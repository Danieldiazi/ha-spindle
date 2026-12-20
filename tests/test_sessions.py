"""Sessions (7d) sensor."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Play, Session, SpindleApiClient, SpindleConnectionError, Totals, Users

URL = "http://spindle.invalid:3590"
# Structure of Spindle's real response, fictitious values.
ROWS = [
    {
        "startedAt": 1767598000,
        "endedAt": 1767600000,
        "trackCount": 8,
        "seconds": 1834.6,
        "tracks": [
            {
                "id": "a01",
                "title": "Song One",
                "artist": "Artist A",
                "artistId": "b01",
                "artists": [{"id": "b01", "name": "Artist A"}],
                "albumId": "c01",
                "hasCoverArt": True,
                "duration": 215.0,
                "plays": 2,
            }
        ],
    },
    {"startedAt": 1767500000, "endedAt": 1767500000, "trackCount": 1, "seconds": 198.3, "tracks": []},
]


@pytest.mark.real_api
async def test_sessions_parsing():
    client = SpindleApiClient(URL, "", AsyncMock())
    with patch.object(client, "_get", side_effect=[ROWS, {}]) as get:
        sessions = await client.sessions("alice")
        with pytest.raises(Exception, match="Invalid sessions"):
            await client.sessions("alice")
    get.assert_any_await("sessions", user="alice", range="7d", limit="200")
    assert sessions[0] == Session(
        datetime.fromtimestamp(1767598000, UTC),
        datetime.fromtimestamp(1767600000, UTC),
        8,
        1834.6,
        ("Artist A",),
        ("Artist A – Song One",),
        215.0,
    )
    assert sessions[1].track_count == 1


async def test_sessions_sensor(hass: HomeAssistant):
    calls = {"n": 0}
    parsed = [
        Session(datetime.fromtimestamp(1767598000, UTC), datetime.fromtimestamp(1767600000, UTC), 8, 1834.6),
        Session(datetime.fromtimestamp(1767500000, UTC), datetime.fromtimestamp(1767500000, UTC), 1, 198.3),
    ]

    def sessions(user, period):
        calls["n"] += 1
        if calls["n"] > 1:
            raise SpindleConnectionError
        return parsed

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
        patch.object(SpindleApiClient, "sessions", side_effect=sessions),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        entity_id = registry.async_get_entity_id("sensor", "spindle", f"{entry.entry_id}:alice:current:sessions_7d")
        state = hass.states.get(entity_id)
        assert state.state == "2"
        assert state.name.endswith("Sessions (7d)")
        assert state.attributes["state_class"] == "measurement"
        assert state.attributes["average_minutes"] == 16.9
        assert state.attributes["last_session"] == {
            "started_at": "2026-01-05T07:26:40+00:00",
            "ended_at": "2026-01-05T08:00:00+00:00",
            "tracks": 8,
            "minutes": 30.6,
        }
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == "unavailable"
