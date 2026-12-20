"""Spindle listening statistics."""

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import SpindleEntry
from .api import TOP_KINDS, TopItem
from .const import DOMAIN, RANGE_LABELS

PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: SpindleEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def add_new_users() -> None:
        new = set(coordinator.data).difference(known)
        for name in sorted(new):
            entities = [
                SpindleSensor(entry, name, key, period)
                for period in coordinator.settings.ranges
                for key in ("plays", "seconds", "artists", "albums", "tracks")
            ]
            entities += [
                SpindleTopSensor(entry, name, kind, period)
                for period in coordinator.settings.ranges
                for kind in TOP_KINDS
            ]
            entities += [SpindlePeakHourSensor(entry, name, period) for period in coordinator.settings.ranges]
            entities.append(SpindleSessionsSensor(entry, name))
            entities.append(SpindleSensor(entry, name, "last_track"))
            entities.append(SpindleSensor(entry, name, "last_played_at"))
            async_add_entities(entities)
        known.update(new)

    entry.async_on_unload(coordinator.async_add_listener(add_new_users))
    async_add_entities([SpindleServerStatus(entry), SpindleLastUpdate(entry)])
    add_new_users()


class SpindleSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: SpindleEntry, user: str, key: str, period: str | None = None):
        super().__init__(entry.runtime_data)
        self.user = user
        self.key = key
        self.period = period
        identity = f"{entry.entry_id}:{user}"
        self._attr_unique_id = f"{identity}:{period or 'current'}:{key}"
        self._attr_translation_key = f"{key}_all" if period == "all" else key
        if period:
            self._attr_state_class = (
                SensorStateClass.TOTAL_INCREASING if period == "all" else SensorStateClass.MEASUREMENT
            )
            if period != "all":
                self._attr_translation_placeholders = {"period": RANGE_LABELS[period]}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identity)},
            name=f"Spindle – {user}",
            manufacturer="Spindle",
            configuration_url=entry.data["url"],
        )
        if key == "tracks":
            self._attr_entity_registry_enabled_default = False
        if key == "last_played_at":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        if key == "seconds":
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = UnitOfTime.SECONDS
            self._attr_suggested_unit_of_measurement = UnitOfTime.HOURS
            self._attr_suggested_display_precision = 1

    @property
    def available(self) -> bool:
        snapshot = self.coordinator.data.get(self.user)
        return bool(
            super().available and snapshot and (self.period in snapshot.totals if self.period else snapshot.recent_ok)
        )

    @property
    def native_value(self) -> str | int | float | datetime | None:
        snapshot = self.coordinator.data.get(self.user)
        if not snapshot:
            return None
        if self.period:
            return getattr(snapshot.totals.get(self.period), self.key, None)
        play = snapshot.last
        if self.key == "last_played_at":
            return play.played_at if play else None
        if not play or not play.title:
            return None
        return (f"{play.artist} – {play.title}" if play.artist else play.title)[:255]

    @property
    def extra_state_attributes(self) -> dict | None:
        snapshot = self.coordinator.data.get(self.user)
        if self.key != "last_track" or not snapshot or not (play := snapshot.last):
            return None
        return {
            "track_id": play.track_id,
            "title": play.title,
            "artist": play.artist,
            "album": play.album,
            "played_at": play.played_at.isoformat() if play.played_at else None,
        }

    @property
    def entity_picture(self) -> str | None:
        if self.key != "last_track":
            return None
        snapshot = self.coordinator.data.get(self.user)
        play = snapshot.last if snapshot else None
        return self.coordinator.cover_url(play.cover_id) if play else None


TOP_KEYS = {"artists": "top_artist", "tracks": "top_track", "albums": "top_album"}


def _minutes(seconds: float | None) -> float | None:
    return round(seconds / 60, 1) if seconds is not None else None


class SpindleTopSensor(CoordinatorEntity, SensorEntity):
    """Most played artist, track or album in a range, with the top five as an attribute."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    # The list changes often and is only useful for dashboards: keep it out of the recorder.
    _unrecorded_attributes = frozenset({"top_5"})

    def __init__(self, entry: SpindleEntry, user: str, kind: str, period: str):
        super().__init__(entry.runtime_data)
        self.user = user
        self.kind = kind
        self.period = period
        key = TOP_KEYS[kind]
        identity = f"{entry.entry_id}:{user}"
        self._attr_unique_id = f"{identity}:{period}:{key}"
        self._attr_translation_key = f"{key}_all" if period == "all" else key
        if period != "all":
            self._attr_translation_placeholders = {"period": RANGE_LABELS[period]}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identity)},
            name=f"Spindle – {user}",
            manufacturer="Spindle",
            configuration_url=entry.data["url"],
        )

    def _items(self) -> list[TopItem] | None:
        snapshot = self.coordinator.data.get(self.user)
        return snapshot.tops.get(self.period, {}).get(self.kind) if snapshot else None

    @property
    def available(self) -> bool:
        return super().available and self._items() is not None

    @property
    def native_value(self) -> str | None:
        items = self._items()
        if not items or not items[0].name:
            return None
        return items[0].name[:255]

    @property
    def extra_state_attributes(self) -> dict | None:
        items = self._items()
        if items is None:
            return None
        first = items[0] if items else None
        attributes = {
            "plays": first.plays if first else None,
            "minutes": _minutes(first.seconds) if first else None,
        }
        if self.kind != "artists":
            attributes["artist"] = first.artist if first else None
        attributes["top_5"] = [
            {
                "name": item.name,
                "artist": item.artist,
                "plays": item.plays,
                "minutes": _minutes(item.seconds),
                "image": self.coordinator.cover_url(item.cover_id),
            }
            for item in items[:5]
        ]
        return attributes

    @property
    def entity_picture(self) -> str | None:
        items = self._items()
        return self.coordinator.cover_url(items[0].cover_id) if items else None


class SpindlePeakHourSensor(CoordinatorEntity, SensorEntity):
    """Local hour with most plays in a range, with hourly and weekday distributions."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"hourly_plays", "weekday_plays"})

    def __init__(self, entry: SpindleEntry, user: str, period: str):
        super().__init__(entry.runtime_data)
        self.user = user
        self.period = period
        identity = f"{entry.entry_id}:{user}"
        self._attr_unique_id = f"{identity}:{period}:peak_hour"
        self._attr_translation_key = "peak_hour_all" if period == "all" else "peak_hour"
        if period != "all":
            self._attr_translation_placeholders = {"period": RANGE_LABELS[period]}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identity)},
            name=f"Spindle – {user}",
            manufacturer="Spindle",
            configuration_url=entry.data["url"],
        )

    def _heatmap(self):
        snapshot = self.coordinator.data.get(self.user)
        return snapshot.heatmaps.get(self.period) if snapshot else None

    @property
    def available(self) -> bool:
        return super().available and self._heatmap() is not None

    @property
    def native_value(self) -> str | None:
        heatmap = self._heatmap()
        if heatmap is None or heatmap.peak_hour is None:
            return None
        return f"{heatmap.peak_hour:02d}:00"

    @property
    def extra_state_attributes(self) -> dict | None:
        heatmap = self._heatmap()
        if heatmap is None:
            return None
        return {"hourly_plays": list(heatmap.hourly), "weekday_plays": list(heatmap.weekday)}


class SpindleSessionsSensor(CoordinatorEntity, SensorEntity):
    """Listening sessions in the last 7 days."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "sessions_7d"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"last_session"})

    def __init__(self, entry: SpindleEntry, user: str):
        super().__init__(entry.runtime_data)
        self.user = user
        identity = f"{entry.entry_id}:{user}"
        self._attr_unique_id = f"{identity}:current:sessions_7d"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identity)},
            name=f"Spindle – {user}",
            manufacturer="Spindle",
            configuration_url=entry.data["url"],
        )

    def _sessions(self):
        snapshot = self.coordinator.data.get(self.user)
        return snapshot.sessions if snapshot else None

    @property
    def available(self) -> bool:
        return super().available and self._sessions() is not None

    @property
    def native_value(self) -> int | None:
        sessions = self._sessions()
        return len(sessions) if sessions is not None else None

    @property
    def extra_state_attributes(self) -> dict | None:
        sessions = self._sessions()
        if sessions is None:
            return None
        durations = [s.seconds for s in sessions if s.seconds is not None]
        last = sessions[0] if sessions else None
        return {
            "average_minutes": _minutes(sum(durations) / len(durations)) if durations else None,
            "last_session": {
                "started_at": last.started_at.isoformat() if last.started_at else None,
                "ended_at": last.ended_at.isoformat() if last.ended_at else None,
                "tracks": last.track_count,
                "minutes": _minutes(last.seconds),
            }
            if last
            else None,
        }


def server_device(entry: SpindleEntry) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name="Spindle",
        manufacturer="Spindle",
        configuration_url=entry.data["url"],
    )


class SpindleServerStatus(CoordinatorEntity, SensorEntity):
    """Whether the Spindle server answers its health check."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["ok", "unreachable"]
    _attr_translation_key = "server_status"

    def __init__(self, entry: SpindleEntry):
        super().__init__(entry.runtime_data)
        # Usernames are never empty, so the empty user slot cannot collide with a listener.
        self._attr_unique_id = f"{entry.entry_id}::current:server_status"
        self._attr_device_info = server_device(entry)

    @property
    def available(self) -> bool:
        return self.coordinator.server_ok is not None

    @property
    def native_value(self) -> str | None:
        if self.coordinator.server_ok is None:
            return None
        return "ok" if self.coordinator.server_ok else "unreachable"


class SpindleLastUpdate(CoordinatorEntity, SensorEntity):
    """Time of the last successful update from Spindle."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "last_update"

    def __init__(self, entry: SpindleEntry):
        super().__init__(entry.runtime_data)
        self._attr_unique_id = f"{entry.entry_id}::current:last_update"
        self._attr_device_info = server_device(entry)

    @property
    def available(self) -> bool:
        return self.coordinator.last_success is not None

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.last_success
