"""Diagnostics redaction and diagnostic entities."""
from datetime import UTC, datetime
import json
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Play, SpindleApiClient, SpindleConnectionError, Totals, Users
from custom_components.spindle.diagnostics import async_get_config_entry_diagnostics

URL = "http://spindle-host.invalid:3590"
TOKEN = "secret-token-9f8e7d6c5b4a39281706"


async def test_diagnostics_hide_secrets_and_listening_data(hass: HomeAssistant):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": TOKEN, "mode": "selected",
                                                    "accounts": ["alice"]},
                            options={"mode": "selected", "accounts": ["alice"], "ranges": ["7d"],
                                     "interval": 5, "listening_threshold": 10})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice", "bob"), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "last_play",
                     return_value=Play("trk42", "Secret Song", "Secret Artist", "Secret Album",
                                       datetime(2026, 1, 5, tzinfo=UTC))),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    dump = json.dumps(diagnostics)
    for secret in (TOKEN, URL, "spindle-host", "alice", "bob", "Secret", "trk42"):
        assert secret not in dump
    assert diagnostics["settings"]["authorised_accounts"] == 1
    assert diagnostics["coordinator"]["active_users"] == 1
    assert diagnostics["coordinator"]["server_ok"] is True


async def test_diagnostic_entities(hass: HomeAssistant):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all"})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "last_play", return_value=None),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        status_id = registry.async_get_entity_id("sensor", "spindle", f"{entry.entry_id}::current:server_status")
        update_id = registry.async_get_entity_id("sensor", "spindle", f"{entry.entry_id}::current:last_update")
        assert registry.async_get(status_id).entity_category == "diagnostic"
        assert hass.states.get(status_id).state == "ok"
        first = hass.states.get(update_id).state
        assert datetime.fromisoformat(first)

        with patch.object(SpindleApiClient, "health", side_effect=SpindleConnectionError):
            await entry.runtime_data.async_refresh()
            await hass.async_block_till_done()
        assert hass.states.get(status_id).state == "unreachable"
