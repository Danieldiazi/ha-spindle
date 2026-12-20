"""Listening-now binary sensor."""

from datetime import timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.spindle.api import Play, SpindleApiClient, SpindleConnectionError, Totals, Users

URL = "http://spindle.invalid:3590"


async def test_turns_off_when_the_threshold_expires(hass: HomeAssistant, freezer):
    now = dt_util.utcnow()
    play = Play("a01", "Song One", "Artist A", "Album Alpha", now - timedelta(minutes=3))
    entry = MockConfigEntry(
        domain="spindle",
        data={"url": URL, "token": "", "mode": "all"},
        options={"mode": "all", "ranges": ["7d"], "interval": 60, "listening_threshold": 10},
    )
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "last_play", return_value=play) as last_play,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        entity_id = er.async_get(hass).async_get_entity_id(
            "binary_sensor", "spindle", f"{entry.entry_id}:alice:current:listening_now"
        )
        assert hass.states.get(entity_id).state == "on"
        assert hass.states.get(entity_id).name.endswith("Listening now")

        # 6 minutes later, well before the next 60-minute poll, the 10-minute threshold has expired.
        freezer.tick(timedelta(minutes=7, seconds=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == "off"

        last_play.return_value = Play("a02", "Song Two", "Artist B", "Album Beta", dt_util.utcnow())
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == "on"

        last_play.side_effect = SpindleConnectionError
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == "unavailable"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_off_without_history(hass: HomeAssistant):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all"})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(0, 0, 0, 0, 0)),
        patch.object(SpindleApiClient, "last_play", return_value=None),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id(
        "binary_sensor", "spindle", f"{entry.entry_id}:alice:current:listening_now"
    )
    assert hass.states.get(entity_id).state == "off"
