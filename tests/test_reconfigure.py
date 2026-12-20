"""Reconfigure flow: change the Spindle URL without losing entities."""

from datetime import UTC, datetime
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Play, SpindleApiClient, SpindleConnectionError, Totals, Users

OLD_URL = "http://spindle.invalid:3590"
NEW_URL = "https://music.invalid:8443"
TOKEN = "stored-token-0000000000000000"
PLAY = Play("track1", "Song One", "Artist A", "Album Alpha", datetime(2026, 1, 5, 8, tzinfo=UTC))


@pytest.fixture
def api():
    seen = []

    async def users(self):
        seen.append((self.base_url, self._headers.get("Authorization")))
        return Users(("alice",), "alice")

    with (
        patch.object(SpindleApiClient, "users", users),
        patch.object(SpindleApiClient, "totals", return_value=Totals(3, 600, 2, 2, 3)),
        patch.object(SpindleApiClient, "last_play", return_value=PLAY),
    ):
        yield seen


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain="spindle", data={"url": OLD_URL, "token": TOKEN, "mode": "all"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _ids(hass, entry):
    return {e.unique_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}


async def test_reconfigure_keeps_ids_and_token(hass, api):
    entry = await _setup(hass)
    before = _ids(hass, entry)
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": NEW_URL + "/"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data["url"] == NEW_URL
    assert entry.data["token"] == TOKEN
    assert (NEW_URL, f"Bearer {TOKEN}") in api
    assert _ids(hass, entry) == before
    device = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)[0]
    assert device.configuration_url == NEW_URL


async def test_reconfigure_rejects_a_url_used_by_another_entry(hass, api):
    entry = await _setup(hass)
    MockConfigEntry(domain="spindle", data={"url": NEW_URL, "token": "", "mode": "all"}).add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": NEW_URL})
    assert result["errors"] == {"url": "already_configured"}
    assert entry.data["url"] == OLD_URL


async def test_reconfigure_same_url_and_errors(hass, api):
    entry = await _setup(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": "ftp://nope"})
    assert result["errors"] == {"url": "invalid_url"}
    with patch.object(SpindleApiClient, "users", side_effect=SpindleConnectionError):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": NEW_URL})
    assert result["errors"] == {"base": "cannot_connect"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": OLD_URL, "token": "replacement-token-1111111111"}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    data = {k: v for k, v in entry.data.items() if k != "known_users"}
    assert data == {"url": OLD_URL, "token": "replacement-token-1111111111", "mode": "all"}
