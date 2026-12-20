"""Phase one tests with synthetic Spindle data."""

from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import (
    SpindleApiClient,
    SpindleAuthError,
    SpindleConnectionError,
    Totals,
    Users,
)
from custom_components.spindle.coordinator import SpindleCoordinator

URL = "http://spindle.invalid:3590"
USERS = Users(("admin", "alice", "bob"), "alice")


async def test_default_and_duplicate(hass):
    with (
        patch.object(SpindleApiClient, "users", return_value=USERS),
        patch("custom_components.spindle.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(
            "spindle", context={"source": config_entries.SOURCE_USER}, data={"url": URL + "/"}
        )
        assert result["step_id"] == "users"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"mode": "default"})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["data"]["accounts"] == ["alice"]
        assert result["result"].unique_id is None
        await hass.async_block_till_done()
        duplicate = await hass.config_entries.flow.async_init(
            "spindle", context={"source": config_entries.SOURCE_USER}, data={"url": URL}
        )
        assert duplicate["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("exc", "error"),
    [
        (SpindleAuthError, "invalid_auth"),
        (SpindleConnectionError, "cannot_connect"),
    ],
)
async def test_setup_errors(hass, exc, error):
    with patch.object(SpindleApiClient, "users", side_effect=exc):
        result = await hass.config_entries.flow.async_init(
            "spindle", context={"source": config_entries.SOURCE_USER}, data={"url": URL}
        )
    assert result["errors"] == {"base": error}


@pytest.mark.real_api
async def test_totals_and_recent():
    client = SpindleApiClient(URL, "", AsyncMock())
    with patch.object(
        client,
        "_get",
        side_effect=[
            {
                "plays": 42,
                "seconds": 9876.54321,
                "distinctTracks": 35,
                "distinctArtists": 31,
                "distinctAlbums": 29,
                "avgPlaysPerActiveDay": 8.4,
            },
            [{"id": "abc", "title": "Song One", "artist": "Artist A", "album": "Album Alpha", "playedAt": 1767600000}],
            [],
            {"plays": False, "seconds": 0, "distinctArtists": 0},
        ],
    ):
        assert await client.totals("alice", "7d") == Totals(42, 9876.543, 31, 29, 35)
        play = await client.last_play("alice")
        assert play.track_id == "abc"
        assert play.played_at.timestamp() == 1767600000
        assert await client.last_play("alice") is None
        assert await client.totals("alice", "7d") == Totals(None, 0, 0, None)


async def test_poll_scope_and_failures(hass):
    entry = MockConfigEntry(domain="spindle", data={"mode": "selected", "accounts": ["alice", "bob"]})
    entry.add_to_hass(hass)
    api = AsyncMock(spec=SpindleApiClient)
    api.users.return_value = USERS

    async def totals(name, period):
        if name == "bob":
            raise SpindleConnectionError
        return Totals(1, 120, 1, 1)

    api.totals.side_effect = totals
    api.last_play.side_effect = SpindleConnectionError
    coordinator = SpindleCoordinator(hass, entry, api)
    data = await coordinator._async_update_data()
    assert set(data) == {"alice", "bob"}
    assert data["alice"].totals["7d"].plays == 1
    assert not data["bob"].totals and not data["bob"].recent_ok
    assert all(call.args[0] != "admin" for call in api.totals.await_args_list + api.last_play.await_args_list)
    api.totals.side_effect = SpindleConnectionError
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_rejected_token_requests_reauth(hass):
    entry = MockConfigEntry(domain="spindle", data={"mode": "all"})
    entry.add_to_hass(hass)
    api = AsyncMock(spec=SpindleApiClient)
    api.users.side_effect = SpindleAuthError
    coordinator = SpindleCoordinator(hass, entry, api)
    with pytest.raises(ConfigEntryAuthFailed) as err:
        await coordinator._async_update_data()
    assert err.value.translation_key == "auth_failed"
