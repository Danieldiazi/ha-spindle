"""Repair issues for users that appear after setup."""

from datetime import UTC, datetime
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Play, SpindleApiClient, Totals, Users
from custom_components.spindle.repairs import async_create_fix_flow, issue_id

URL = "http://spindle.invalid:3590"
PLAY = Play("a1", "Song", "Artist", "Album", datetime(2026, 1, 5, tzinfo=UTC))


async def test_new_user_issue_and_fix(hass: HomeAssistant):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "default", "accounts": ["alice"]})
    entry.add_to_hass(hass)
    registry = ir.async_get(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("admin", "alice"), "alice")) as users,
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)) as totals,
        patch.object(SpindleApiClient, "last_play", return_value=PLAY),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        # Existing accounts at the first poll are only recorded, never reported.
        assert entry.data["known_users"] == ["admin", "alice"]
        assert not [i for i in registry.issues.values() if i.domain == "spindle"]

        users.return_value = Users(("admin", "alice", "carol"), "alice")
        totals.reset_mock()
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        issue = registry.async_get_issue("spindle", issue_id(entry.entry_id, "carol"))
        assert issue is not None and issue.is_fixable
        assert issue.translation_placeholders == {"user": "carol"}
        assert all(call.args[0] == "alice" for call in totals.await_args_list)  # carol is not queried

        # A second poll does not duplicate it.
        await entry.runtime_data.async_refresh()
        assert len([i for i in registry.issues.values() if i.domain == "spindle"]) == 1

        flow = await async_create_fix_flow(hass, issue.issue_id, issue.data)
        flow.hass = hass
        result = await flow.async_step_confirm({})
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        assert entry.options["mode"] == "selected"
        assert entry.options["accounts"] == ["alice", "carol"]
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert registry.async_get_issue("spindle", issue_id(entry.entry_id, "carol")) is None


async def test_all_mode_creates_no_issue(hass: HomeAssistant):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all", "known_users": ["alice"]})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice", "bob"), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "last_play", return_value=PLAY),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert not [i for i in ir.async_get(hass).issues.values() if i.domain == "spindle"]
