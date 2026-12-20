"""Whether each listener is playing music right now."""

from datetime import datetime, timedelta

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from . import SpindleEntry
from .entity import SpindleUserEntity, async_add_user_entities

PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: SpindleEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_user_entities(entry, async_add_entities, lambda name: [SpindleListeningNow(entry, name)])


class SpindleListeningNow(SpindleUserEntity, BinarySensorEntity):
    """On while the last play is more recent than the configured threshold.

    A timer turns it off exactly when the threshold expires instead of waiting
    for the next poll.
    """

    _attr_translation_key = "listening_now"

    def __init__(self, entry: SpindleEntry, user: str):
        super().__init__(entry, user, "current", "listening_now")
        self._threshold = timedelta(minutes=entry.runtime_data.settings.threshold)
        self._unsub_timer: CALLBACK_TYPE | None = None

    def _played_at(self) -> datetime | None:
        snapshot = self.coordinator.data.get(self.user)
        return snapshot.last.played_at if snapshot and snapshot.last else None

    @property
    def available(self) -> bool:
        snapshot = self.coordinator.data.get(self.user)
        return bool(super().available and snapshot and snapshot.recent_ok)

    @property
    def is_on(self) -> bool:
        played_at = self._played_at()
        return played_at is not None and dt_util.utcnow() - played_at < self._threshold

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._cancel_timer)
        self._schedule_off()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._schedule_off()
        super()._handle_coordinator_update()

    @callback
    def _cancel_timer(self) -> None:
        if self._unsub_timer:
            self._unsub_timer()
            self._unsub_timer = None

    @callback
    def _schedule_off(self) -> None:
        self._cancel_timer()
        played_at = self._played_at()
        if played_at is None:
            return
        expires = played_at + self._threshold
        if expires > dt_util.utcnow():
            self._unsub_timer = async_track_point_in_utc_time(self.hass, self._expired, expires)

    @callback
    def _expired(self, _now: datetime) -> None:
        self._unsub_timer = None
        self.async_write_ha_state()
