"""Set up the Spindle integration."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SpindleApiClient
from .coordinator import SpindleCoordinator

SpindleEntry = ConfigEntry[SpindleCoordinator]
PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: SpindleEntry) -> bool:
    api = SpindleApiClient(entry.data["url"], entry.data.get("token", ""), async_get_clientsession(hass))
    coordinator = SpindleCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SpindleEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
