"""Per-user event entity fired for each new play."""

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SpindleEntry
from .coordinator import play_event_data
from .entity import SpindleUserEntity, async_add_user_entities

PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: SpindleEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_user_entities(entry, async_add_entities, lambda name: [SpindleNewPlay(entry, name)])


class SpindleNewPlay(SpindleUserEntity, EventEntity):
    _attr_translation_key = "new_play"
    _attr_event_types = ["new_play"]

    def __init__(self, entry: SpindleEntry, user: str):
        super().__init__(entry, user, "current", "new_play")
        self._handled: object | None = None

    @property
    def available(self) -> bool:
        snapshot = self.coordinator.data.get(self.user)
        return bool(super().available and snapshot and snapshot.recent_ok)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Plays found by the refresh that ran before this entity existed (for
        # example right after a restart) would otherwise only reach the bus.
        self._trigger_new_plays()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._trigger_new_plays()
        super()._handle_coordinator_update()

    @callback
    def _trigger_new_plays(self) -> None:
        data = self.coordinator.data
        if data is None or data is self._handled:
            return
        self._handled = data
        snapshot = data.get(self.user)
        for play in snapshot.new_plays if snapshot else ():
            event = play_event_data(self.user, play)
            event.pop("user")
            self._trigger_event("new_play", event)
            self.async_write_ha_state()
