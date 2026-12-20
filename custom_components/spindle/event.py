"""Per-user event entity fired for each new play."""

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import SpindleEntry
from .const import DOMAIN
from .coordinator import play_event_data

PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: SpindleEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def add_new_users() -> None:
        new = set(coordinator.data).difference(known)
        async_add_entities(SpindleNewPlay(entry, name) for name in sorted(new))
        known.update(new)

    entry.async_on_unload(coordinator.async_add_listener(add_new_users))
    add_new_users()


class SpindleNewPlay(CoordinatorEntity, EventEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "new_play"
    _attr_event_types = ["new_play"]

    def __init__(self, entry: SpindleEntry, user: str):
        super().__init__(entry.runtime_data)
        self.user = user
        identity = f"{entry.entry_id}:{user}"
        self._attr_unique_id = f"{identity}:current:new_play"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identity)},
            name=f"Spindle – {user}",
            manufacturer="Spindle",
            configuration_url=entry.data["url"],
        )

    @property
    def available(self) -> bool:
        snapshot = self.coordinator.data.get(self.user)
        return bool(super().available and snapshot and snapshot.recent_ok)

    @callback
    def _handle_coordinator_update(self) -> None:
        snapshot = self.coordinator.data.get(self.user)
        for play in snapshot.new_plays if snapshot else ():
            data = play_event_data(self.user, play)
            data.pop("user")
            self._trigger_event("new_play", data)
            self.async_write_ha_state()
        super()._handle_coordinator_update()
