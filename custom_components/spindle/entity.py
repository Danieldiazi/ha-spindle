"""Shared base for entities that belong to one listener."""

from collections.abc import Callable, Iterable

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import SpindleEntry
from .const import DOMAIN
from .coordinator import SpindleCoordinator


class SpindleUserEntity(CoordinatorEntity[SpindleCoordinator]):
    """Entity of a listener's device, with unique ID ``{entry_id}:{user}:{period_or_current}:{key}``."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: SpindleEntry, user: str, period: str, key: str):
        super().__init__(entry.runtime_data)
        self.user = user
        identity = f"{entry.entry_id}:{user}"
        self._attr_unique_id = f"{identity}:{period}:{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identity)},
            name=f"Spindle – {user}",
            manufacturer="Spindle",
            configuration_url=entry.data["url"],
        )


def async_add_user_entities(
    entry: SpindleEntry,
    async_add_entities: AddEntitiesCallback,
    factory: Callable[[str], Iterable[Entity]],
) -> None:
    """Add a listener's entities now and whenever a new listener appears ("all" mode)."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def add_new_users() -> None:
        new = set(coordinator.data).difference(known)
        for name in sorted(new):
            async_add_entities(list(factory(name)))
        known.update(new)

    entry.async_on_unload(coordinator.async_add_listener(add_new_users))
    add_new_users()
