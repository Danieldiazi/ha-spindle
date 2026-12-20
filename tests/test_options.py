"""Options flow: polling, ranges, user selection and registry cleanup."""

from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Play, SpindleApiClient, SpindleConnectionError, Totals, Users

URL = "http://spindle.invalid:3590"
PLAY = Play("track1", "Song One", "Artist A", "Album Alpha", datetime(2026, 1, 5, 8, tzinfo=UTC))
COMPONENT = Path(__file__).parents[1] / "custom_components" / "spindle"


@pytest.fixture
def api():
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("admin", "alice", "bob"), "alice")) as users,
        patch.object(SpindleApiClient, "totals", return_value=Totals(12, 3600, 3, 4, 8)) as totals,
        patch.object(SpindleApiClient, "last_play", return_value=PLAY) as last_play,
    ):
        yield users, totals, last_play


async def _setup(hass: HomeAssistant, **data) -> MockConfigEntry:
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", **data})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _unique_ids(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    return {e.unique_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}


def _users_with_devices(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return {value.split(":", 1)[1] for device in devices for _, value in device.identifiers if ":" in value}


async def _options(hass, entry, user_input):
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["step_id"] == "init"
    return await hass.config_entries.options.async_configure(flow["flow_id"], user_input)


async def test_defaults_shown(hass, api):
    entry = await _setup(hass, mode="selected", accounts=["alice"])
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    defaults = {str(key): key.default() for key in flow["data_schema"].schema}
    assert defaults == {"mode": "selected", "ranges": ["7d", "30d"], "interval": 5, "listening_threshold": 10}


async def test_ranges_interval_and_threshold(hass, api):
    _, totals, _ = api
    entry = await _setup(hass, mode="all")
    result = await _options(
        hass, entry, {"mode": "all", "ranges": ["all", "7d", "90d"], "interval": 2, "listening_threshold": 15}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {"mode": "all", "ranges": ["7d", "90d", "all"], "interval": 2, "listening_threshold": 15}
    coordinator = entry.runtime_data
    assert coordinator.update_interval == timedelta(minutes=2)
    ids = _unique_ids(hass, entry)
    prefix = f"{entry.entry_id}:alice"
    assert f"{prefix}:90d:plays" in ids and f"{prefix}:all:plays" in ids
    assert not any(":30d:" in unique_id for unique_id in ids)
    assert f"{prefix}:current:last_track" in ids
    registry = er.async_get(hass)
    lifetime = hass.states.get(registry.async_get_entity_id("sensor", "spindle", f"{prefix}:all:plays"))
    assert lifetime.attributes["state_class"] == "total_increasing"
    assert lifetime.name.endswith("Plays (all time)")
    ninety = hass.states.get(registry.async_get_entity_id("sensor", "spindle", f"{prefix}:90d:plays"))
    assert ninety.name.endswith("Plays (90d)")
    assert {call.args[1] for call in totals.await_args_list[-6:]} <= {"7d", "90d", "all"}


async def test_deselecting_a_user_removes_it(hass, api):
    users, totals, _ = api
    entry = await _setup(hass, mode="selected", accounts=["alice", "bob"])
    assert _users_with_devices(hass, entry) == {"alice", "bob"}
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"mode": "selected", "ranges": ["7d", "30d"], "interval": 5, "listening_threshold": 10}
    )
    assert flow["step_id"] == "accounts"
    defaults = {str(key): key.default() for key in flow["data_schema"].schema}
    assert defaults == {"accounts": ["alice", "bob"]}
    totals.reset_mock()
    result = await hass.config_entries.options.async_configure(flow["flow_id"], {"accounts": ["alice"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert _users_with_devices(hass, entry) == {"alice"}
    assert not any(":bob:" in unique_id for unique_id in _unique_ids(hass, entry))
    assert all(call.args[0] == "alice" for call in totals.await_args_list)


async def test_all_to_selected_never_adds_others(hass, api):
    users, totals, last_play = api
    entry = await _setup(hass, mode="all")
    assert _users_with_devices(hass, entry) == {"admin", "alice", "bob"}
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"mode": "selected", "ranges": ["7d"], "interval": 5, "listening_threshold": 10}
    )
    await hass.config_entries.options.async_configure(flow["flow_id"], {"accounts": ["alice"]})
    await hass.async_block_till_done()
    assert "accounts" in entry.options and entry.options["accounts"] == ["alice"]
    users.return_value = Users(("admin", "alice", "bob", "carol"), "alice")
    totals.reset_mock()
    last_play.reset_mock()
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert _users_with_devices(hass, entry) == {"alice"}
    queried = {call.args[0] for call in totals.await_args_list + last_play.await_args_list}
    assert queried == {"alice"}


async def test_default_mode_keeps_the_authorised_account(hass, api):
    users, _, _ = api
    entry = await _setup(hass, mode="default", accounts=["alice"])
    users.return_value = Users(("alice", "bob"), "bob")
    users.reset_mock()
    await _options(hass, entry, {"mode": "default", "ranges": ["7d"], "interval": 5, "listening_threshold": 10})
    await hass.async_block_till_done()
    assert entry.options["accounts"] == ["alice"]
    assert _users_with_devices(hass, entry) == {"alice"}


async def test_switching_to_default_uses_the_current_default(hass, api):
    entry = await _setup(hass, mode="all")
    await _options(hass, entry, {"mode": "default", "ranges": ["7d"], "interval": 5, "listening_threshold": 10})
    await hass.async_block_till_done()
    assert entry.options["accounts"] == ["alice"]
    assert _users_with_devices(hass, entry) == {"alice"}


async def test_validation_errors(hass, api):
    users, _, _ = api
    entry = await _setup(hass, mode="default", accounts=["alice"])
    result = await _options(hass, entry, {"mode": "all", "ranges": [], "interval": 5, "listening_threshold": 10})
    assert result["errors"] == {"ranges": "choose_ranges"}
    users.side_effect = SpindleConnectionError
    result = await _options(
        hass, entry, {"mode": "selected", "ranges": ["7d"], "interval": 5, "listening_threshold": 10}
    )
    assert result["errors"] == {"base": "cannot_connect"}
    assert entry.options == {}


def _keys(node, prefix=""):
    if isinstance(node, dict):
        return {k for key, value in node.items() for k in _keys(value, f"{prefix}{key}.")}
    return {prefix.rstrip(".")}


def test_translations_in_sync():
    strings = json.loads((COMPONENT / "strings.json").read_text())
    assert strings == json.loads((COMPONENT / "translations" / "en.json").read_text())
    for language in ("es", "gl"):
        translated = json.loads((COMPONENT / "translations" / f"{language}.json").read_text())
        assert _keys(strings) == _keys(translated), language
