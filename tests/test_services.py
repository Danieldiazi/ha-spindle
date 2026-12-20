"""spindle.get_stats response action."""
from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Play, SpindleApiClient, SpindleConnectionError, Totals, Users

URL = "http://spindle.invalid:3590"


@pytest.fixture
async def entry(hass: HomeAssistant):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "selected",
                                                    "accounts": ["alice"]})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice", "bob"), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "last_play",
                     return_value=Play("a1", "Song", "Artist", "Album", datetime(2026, 1, 5, tzinfo=UTC))),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def _call(hass, entry, **data):
    return await hass.services.async_call(
        "spindle", "get_stats", {"config_entry_id": entry.entry_id, **data}, blocking=True, return_response=True)


async def test_get_stats_types(hass, entry):
    calls = []

    async def raw(path, **params):
        calls.append((path, params))
        return {"path": path}

    with patch.object(SpindleApiClient, "raw", side_effect=raw):
        result = await _call(hass, entry, user="alice", type="totals", range="30d")
        assert result == {"user": "alice", "range": "30d", "type": "totals", "data": {"path": "totals"}}
        result = await _call(hass, entry, user="alice", type="tops")
        assert set(result["data"]) == {"artists", "tracks", "albums"}
        await _call(hass, entry, user="alice", type="heatmap")
        await _call(hass, entry, user="alice", type="sessions")
    assert calls[0] == ("totals", {"user": "alice", "range": "30d"})
    assert ("tops/artists", {"user": "alice", "range": "7d"}) in calls
    heatmap = next(params for path, params in calls if path == "heatmap")
    assert "tz" in heatmap
    assert ("sessions", {"user": "alice", "range": "7d", "limit": "200"}) in calls


async def test_get_stats_privacy_and_errors(hass, entry):
    with patch.object(SpindleApiClient, "raw") as raw:
        with pytest.raises(ServiceValidationError) as err:
            await _call(hass, entry, user="bob", type="totals")
        assert err.value.translation_key == "user_not_authorised"
        raw.assert_not_called()
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("spindle", "get_stats", {"config_entry_id": "missing", "user": "alice",
                                                                "type": "totals"}, blocking=True, return_response=True)
    with patch.object(SpindleApiClient, "raw", side_effect=SpindleConnectionError):
        with pytest.raises(HomeAssistantError) as err:
            await _call(hass, entry, user="alice", type="totals")
        assert err.value.translation_key == "request_failed"
