"""Detect new plays between polls and remember them across restarts."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .api import RECENT_LIMIT, Play

_LOGGER = logging.getLogger(__name__)

EVENT_NEW_PLAY = "spindle_new_play"
STORAGE_VERSION = 1
SAVE_DELAY = 10


class NewPlayTracker:
    """Remember the newest play seen per user and return the plays after it.

    A play is identified by ``(track id, playedAt)``: repeated scrobbles of the
    same track at different times are separate plays. The first time a user is
    seen only a baseline is stored, so no events are emitted for history.
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"spindle.{entry_id}.plays")
        self._seen: dict[str, dict[str, Any]] = {}
        self._gap_warned: set[str] = set()

    async def async_load(self) -> None:
        self._seen = await self._store.async_load() or {}

    async def async_flush(self) -> None:
        """Write pending changes now (on unload/reload, so no duplicate events follow)."""
        await self._store.async_save(self._seen)

    def forget_except(self, users) -> None:
        """Drop the stored state of users that are no longer authorised."""
        keep = set(users)
        removed = [user for user in self._seen if user not in keep]
        for user in removed:
            del self._seen[user]
        if removed:
            self._store.async_delay_save(lambda: self._seen, SAVE_DELAY)

    def new_plays(self, user: str, plays: list[Play]) -> list[Play]:
        """Return unseen plays, oldest first, and remember the newest one."""
        dated = [p for p in plays if p.played_at is not None]
        if not dated:
            return []
        newest = max(int(p.played_at.timestamp()) for p in dated)
        marker = {
            "played_at": newest,
            "ids": sorted({p.track_id or "" for p in dated if int(p.played_at.timestamp()) == newest}),
        }
        previous = self._seen.get(user)
        self._seen[user] = marker
        self._store.async_delay_save(lambda: self._seen, SAVE_DELAY)
        if previous is None:
            return []
        last, last_ids = previous["played_at"], set(previous["ids"])
        fresh = [
            p
            for p in dated
            if (ts := int(p.played_at.timestamp())) > last or (ts == last and (p.track_id or "") not in last_ids)
        ]
        if len(fresh) >= RECENT_LIMIT and user not in self._gap_warned:
            self._gap_warned.add(user)
            _LOGGER.warning(
                "More than %s new plays since the last poll; some new-play events were skipped", RECENT_LIMIT
            )
        return sorted(fresh, key=lambda p: p.played_at)
