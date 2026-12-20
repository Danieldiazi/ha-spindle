"""Poll only the accounts authorized for this entry."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
import secrets

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    TOP_KINDS,
    Day,
    Heatmap,
    Play,
    Session,
    SpindleApiClient,
    SpindleApiError,
    SpindleAuthError,
    TopItem,
    Totals,
)
from .const import DOMAIN
from .events import EVENT_NEW_PLAY, NewPlayTracker
from .repairs import async_update_new_user_issues
from .settings import entry_settings

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Daily:
    plays_today: int
    seconds_today: float | None
    streak: int
    """Consecutive local days with plays, ending today (or yesterday while today has none yet)."""
    listened_today: bool


def daily_stats(days: list[Day], today: int) -> Daily:
    active = {d.day for d in days if d.plays > 0}
    current = next((d for d in days if d.day == today), None)
    last = today if today in active else today - 1
    streak = 0
    while last - streak in active:
        streak += 1
    return Daily(
        current.plays if current else 0,
        current.seconds if current else 0.0,
        streak,
        today in active,
    )


@dataclass(frozen=True)
class Snapshot:
    totals: dict[str, Totals]
    last: Play | None
    recent_ok: bool
    # period -> kind ("artists", "tracks", "albums") -> items; a missing key means the request failed.
    tops: dict[str, dict[str, list[TopItem]]] = field(default_factory=dict)
    # period -> heatmap in local time; a missing key means the request failed.
    heatmaps: dict[str, Heatmap] = field(default_factory=dict)
    # Sessions of the last 7 days, most recent first; None if the request failed.
    sessions: list[Session] | None = None
    # Plays that appeared since the previous poll, oldest first (empty on first sight).
    new_plays: list[Play] = field(default_factory=list)
    # Today's plays and the listening streak; None if the request failed.
    daily: Daily | None = None


class SpindleCoordinator(DataUpdateCoordinator[dict[str, Snapshot]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: SpindleApiClient):
        self.settings = entry_settings(entry)
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=timedelta(minutes=self.settings.interval)
        )
        self.api = api
        self._slots = asyncio.Semaphore(4)
        self.tracker = NewPlayTracker(hass, entry.entry_id)
        # Short-lived key for the cover proxy URLs; never the Spindle read token.
        self.cover_token = secrets.token_urlsafe(32)
        self.cover_ids: frozenset[str] = frozenset()
        self.server_ok: bool | None = None
        self.last_success: datetime | None = None

    async def _request(self, method, *args):
        async with self._slots:
            try:
                return await method(*args)
            except SpindleAuthError as err:
                # Never include the token: the message is shown in the UI and logs.
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
            except SpindleApiError as err:
                return err

    async def _user(self, name: str) -> Snapshot:
        ranges = self.settings.ranges
        pairs = [(period, kind) for period in ranges for kind in TOP_KINDS]
        now = dt_util.now()
        offset = int(now.utcoffset().total_seconds())
        today = (int(now.timestamp()) + offset) // 86400
        recent, sessions, days, *rest = await asyncio.gather(
            self._request(self.api.recent, name),
            self._request(self.api.sessions, name, "7d"),
            self._request(self.api.daily, name, offset),
            *(self._request(self.api.totals, name, period) for period in ranges),
            *(self._request(self.api.heatmap, name, period, offset) for period in ranges),
            *(self._request(self.api.tops, name, period, kind) for period, kind in pairs),
        )
        count = len(ranges)
        totals, heat_results, top_results = rest[:count], rest[count : 2 * count], rest[2 * count :]
        heatmaps = {
            period: result for period, result in zip(ranges, heat_results, strict=True) if isinstance(result, Heatmap)
        }
        tops: dict[str, dict[str, list[TopItem]]] = {}
        for (period, kind), result in zip(pairs, top_results, strict=True):
            if isinstance(result, list):
                tops.setdefault(period, {})[kind] = result
        plays = recent if isinstance(recent, list) else None
        new = self.tracker.new_plays(name, plays) if plays is not None else []
        return Snapshot(
            {key: value for key, value in zip(ranges, totals, strict=True) if isinstance(value, Totals)},
            plays[0] if plays else None,
            plays is not None,
            tops,
            heatmaps,
            sessions if isinstance(sessions, list) else None,
            new,
            daily_stats(days, today) if isinstance(days, list) else None,
        )

    async def _async_update_data(self) -> dict[str, Snapshot]:
        health = await self._request(self.api.health)
        self.server_ok = health is True
        users = await self._request(self.api.users)
        if isinstance(users, SpindleApiError):
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="users_failed") from users
        async_update_new_user_issues(self.hass, self.config_entry, users.names)
        active = tuple(name for name in users.names if self.settings.authorises(name))
        snapshots = await asyncio.gather(*(self._user(name) for name in active))
        if active and not any(s.recent_ok or s.totals for s in snapshots):
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="update_failed")
        self.last_success = dt_util.utcnow()
        self.cover_ids = frozenset(_cover_ids(snapshots))
        for name, snapshot in zip(active, snapshots, strict=True):
            for play in snapshot.new_plays:
                self.hass.bus.async_fire(EVENT_NEW_PLAY, play_event_data(name, play))
        return dict(zip(active, snapshots, strict=True))

    def cover_url(self, cover_id: str | None) -> str | None:
        """Home Assistant URL serving a cover through the authenticated proxy."""
        if not cover_id or cover_id not in self.cover_ids:
            return None
        return f"/api/spindle/cover/{self.config_entry.entry_id}/{cover_id}?token={self.cover_token}"


def play_event_data(user: str, play: Play) -> dict:
    return {
        "user": user,
        "track_id": play.track_id,
        "title": play.title,
        "artist": play.artist,
        "album": play.album,
        "played_at": play.played_at.isoformat() if play.played_at else None,
    }


def _cover_ids(snapshots):
    for snapshot in snapshots:
        if snapshot.last and snapshot.last.cover_id:
            yield snapshot.last.cover_id
        for kinds in snapshot.tops.values():
            for items in kinds.values():
                for item in items:
                    if item.cover_id:
                        yield item.cover_id
