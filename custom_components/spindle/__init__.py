"""Set up the Spindle integration."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .api import SpindleApiClient
from .const import DOMAIN
from .coordinator import SpindleCoordinator
from .cover import SpindleCoverView
from .events import STORAGE_VERSION
from .services import async_setup_services
from .settings import Settings, entry_settings

SpindleEntry = ConfigEntry[SpindleCoordinator]
PLATFORMS = [Platform.BINARY_SENSOR, Platform.CALENDAR, Platform.EVENT, Platform.SENSOR]

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    async_setup_services(hass)
    hass.http.register_view(SpindleCoverView(hass))
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SpindleEntry) -> bool:
    _async_remove_stale_registry_entries(hass, entry, entry_settings(entry))
    api = SpindleApiClient(entry.data["url"], entry.data.get("token", ""), async_get_clientsession(hass))
    coordinator = SpindleCoordinator(hass, entry, api)
    await coordinator.tracker.async_load()
    if coordinator.settings.mode != "all":
        coordinator.tracker.forget_except(coordinator.settings.accounts)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SpindleEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.tracker.async_flush()
    return unloaded


@callback
def _async_remove_stale_registry_entries(hass: HomeAssistant, entry: ConfigEntry, settings: Settings) -> None:
    """Remove devices of deauthorised users and entities of disabled ranges.

    A user who is still authorised but temporarily absent from Spindle keeps
    its device and history; its entities only become unavailable.
    """
    prefix = f"{entry.entry_id}:"
    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        identity = next((value for domain, value in device.identifiers if domain == DOMAIN), None)
        if identity is None or not identity.startswith(prefix):
            continue
        if not settings.authorises(identity.removeprefix(prefix)):
            _LOGGER.debug("Removing the device of a user no longer selected")
            device_registry.async_update_device(device.id, remove_config_entry_id=entry.entry_id)

    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        parts = entity.unique_id.rsplit(":", 2)
        if len(parts) != 3 or not parts[0].startswith(prefix):
            continue
        period = parts[1]
        if period != "current" and period not in settings.ranges:
            entity_registry.async_remove(entity.entity_id)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the stored new-play markers together with the entry."""
    await Store(hass, STORAGE_VERSION, f"spindle.{entry.entry_id}.plays").async_remove()
