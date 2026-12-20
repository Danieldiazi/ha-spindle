"""Reauthentication when Spindle rejects the read token."""

from datetime import UTC, datetime
from unittest.mock import patch

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import (
    Play,
    SpindleApiClient,
    SpindleAuthError,
    SpindleConnectionError,
    Totals,
    Users,
)

URL = "http://spindle.invalid:3590"
OLD = "old-token-000000000000000000"
NEW = "new-token-111111111111111111"
PLAY = Play("track1", "Song One", "Artist A", "Album Alpha", datetime(2026, 1, 5, 8, tzinfo=UTC))


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": OLD, "mode": "default", "accounts": ["alice"]})
    entry.add_to_hass(hass)
    return entry


def _patched(users):
    return (
        patch.object(SpindleApiClient, "users", users),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "last_play", return_value=PLAY),
    )


async def test_rejected_token_starts_reauth_and_new_token_recovers(hass, entry, caplog):
    tokens_seen = []

    async def users(self):
        tokens_seen.append(self._headers.get("Authorization"))
        if self._headers.get("Authorization") != f"Bearer {NEW}":
            raise SpindleAuthError
        return Users(("alice",), "alice")

    a, b, c = _patched(users)
    with a, b, c:
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.SETUP_ERROR
        flows = hass.config_entries.flow.async_progress_by_handler("spindle")
        assert len(flows) == 1 and flows[0]["context"]["source"] == SOURCE_REAUTH
        flow_id = flows[0]["flow_id"]

        result = await hass.config_entries.flow.async_configure(flow_id, {"token": "wrong-token-22222222222222"})
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "invalid_auth"}

        result = await hass.config_entries.flow.async_configure(flow_id, {"token": f"  {NEW}  "})
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "reauth_successful"
        await hass.async_block_till_done()

    assert entry.data["token"] == NEW
    assert entry.data["accounts"] == ["alice"]
    assert entry.state is ConfigEntryState.LOADED
    for secret in (OLD, NEW):
        assert secret not in caplog.text


async def test_reauth_connection_error_keeps_token(hass, entry):
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    with patch.object(SpindleApiClient, "users", side_effect=SpindleConnectionError):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"token": NEW})
    assert result["errors"] == {"base": "cannot_connect"}
    assert entry.data["token"] == OLD


async def test_reauth_accepts_an_empty_token(hass, entry):
    result = await entry.start_reauth_flow(hass)
    a, b, c = _patched(lambda self: _users())
    with a, b, c:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data["token"] == ""


async def _users():
    return Users(("alice",), "alice")
