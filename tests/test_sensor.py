"""Exercise the real config flow, coordinator, device registry and sensor platform."""

from datetime import UTC, datetime
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.spindle.api import Play, SpindleApiClient, Totals, Users


async def test_all_users_sensor_lifecycle(hass: HomeAssistant):
    catalog = Users(("alice",), "alice")
    timestamp = datetime(2026, 1, 5, 8, tzinfo=UTC)
    play = Play("track1", "Song One", "Artist A", "Album Alpha", timestamp)
    with (
        patch.object(SpindleApiClient, "users", return_value=catalog) as users,
        patch.object(SpindleApiClient, "totals", return_value=Totals(12, 3600, 3, 4, 8)),
        patch.object(SpindleApiClient, "last_play", return_value=play),
    ):
        flow = await hass.config_entries.flow.async_init(
            "spindle",
            context={"source": config_entries.SOURCE_USER},
            data={"url": "http://spindle.invalid:3590"},
        )
        result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"mode": "all"})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert "accounts" not in entry.data
        registry = er.async_get(hass)

        def entity(user, suffix):
            unique_id = f"{entry.entry_id}:{user}:{suffix}"
            entity_id = registry.async_get_entity_id("sensor", "spindle", unique_id)
            assert entity_id is not None
            return registry.async_get(entity_id)

        def state(user, suffix):
            return hass.states.get(entity(user, suffix).entity_id)

        registered = er.async_entries_for_config_entry(registry, entry.entry_id)
        assert len(registered) == 29  # incl. today, streak and the calendar
        assert sum(item.disabled_by is None for item in registered) == 27
        assert entity("alice", "30d:tracks").disabled_by == er.RegistryEntryDisabler.INTEGRATION
        assert state("alice", "7d:tracks") is None
        assert state("alice", "7d:plays").state == "12"
        assert state("alice", "7d:plays").attributes["state_class"] == "measurement"
        assert state("alice", "30d:seconds").attributes["device_class"] == "duration"
        assert state("alice", "current:last_track").state == "Artist A – Song One"
        last = state("alice", "current:last_played_at")
        assert last.attributes["device_class"] == "timestamp"
        assert datetime.fromisoformat(last.state) == timestamp

        users.return_value = Users(("alice", "bob"), "alice")
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert state("bob", "7d:plays").state == "12"
        assert len(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)) == 3  # two users + server

        users.return_value = catalog
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert state("bob", "7d:plays").state == "unavailable"
        assert state("alice", "7d:plays").state == "12"
        assert await hass.config_entries.async_unload(entry.entry_id)
