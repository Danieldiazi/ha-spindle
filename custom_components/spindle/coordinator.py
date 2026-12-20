"""Poll only the accounts authorized for this entry."""
import asyncio
from dataclasses import dataclass
from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Play, SpindleApiClient, SpindleApiError, SpindleAuthError, Totals
from .const import DOMAIN, INTERVAL_MINUTES, RANGES

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Snapshot:
    totals: dict[str, Totals]
    last: Play | None
    recent_ok: bool


class SpindleCoordinator(DataUpdateCoordinator[dict[str, Snapshot]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: SpindleApiClient):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(minutes=INTERVAL_MINUTES))
        self.api = api
        self.settings = entry.data
        self._slots = asyncio.Semaphore(4)

    async def _request(self, method, *args):
        async with self._slots:
            try:
                return await method(*args)
            except SpindleAuthError as err:
                raise ConfigEntryAuthFailed("Spindle rejected the credentials") from err
            except SpindleApiError as err:
                return err

    async def _user(self, name: str) -> Snapshot:
        recent, *totals = await asyncio.gather(
            self._request(self.api.last_play, name),
            *(self._request(self.api.totals, name, period) for period in RANGES),
        )
        return Snapshot({key: value for key, value in zip(RANGES, totals) if isinstance(value, Totals)},
                        recent if isinstance(recent, Play) else None, not isinstance(recent, SpindleApiError))

    async def _async_update_data(self) -> dict[str, Snapshot]:
        users = await self._request(self.api.users)
        if isinstance(users, SpindleApiError):
            raise UpdateFailed("Cannot fetch the Spindle user list") from users
        active = users.names
        if self.settings["mode"] != "all":
            active = tuple(n for n in active if n in self.settings["accounts"])
        snapshots = await asyncio.gather(*(self._user(name) for name in active))
        if active and not any(s.recent_ok or s.totals for s in snapshots):
            raise UpdateFailed("All Spindle data requests failed")
        return dict(zip(active, snapshots))
