"""Listening sessions of each listener as a read-only calendar."""

import dataclasses
from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import SpindleEntry
from .api import Session, SpindleApiError, SpindleAuthError
from .const import DOMAIN
from .entity import SpindleUserEntity, async_add_user_entities

PARALLEL_UPDATES = 0
MAX_ARTISTS = 2
MAX_TRACKS = 50


async def async_setup_entry(hass: HomeAssistant, entry: SpindleEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_user_entities(entry, async_add_entities, lambda name: [SpindleSessionsCalendar(entry, name)])


def session_event(user: str, session: Session) -> CalendarEvent | None:
    """Calendar event for a session; None without a start time."""
    if session.started_at is None:
        return None
    start = dt_util.as_local(session.started_at)
    end = dt_util.as_local(session.ended_at or session.started_at)
    if session.last_duration:
        end += timedelta(seconds=session.last_duration)
    end = max(end, start + timedelta(minutes=1))
    summary = ", ".join(session.artists[:MAX_ARTISTS]) or "♪"
    if (extra := len(session.artists) - MAX_ARTISTS) > 0:
        summary += f" +{extra}"
    return CalendarEvent(
        start=start,
        end=end,
        summary=summary,
        description="\n".join(session.tracks[:MAX_TRACKS]) or None,
        uid=f"{user}-{int(session.started_at.timestamp())}",
    )


class SpindleSessionsCalendar(SpindleUserEntity, CalendarEntity):
    """Each listening session is an event; the calendar is on while a session is in progress."""

    _attr_translation_key = "sessions"

    def __init__(self, entry: SpindleEntry, user: str):
        super().__init__(entry, user, "current", "sessions_calendar")
        self._threshold = timedelta(minutes=entry.runtime_data.settings.threshold)

    @property
    def available(self) -> bool:
        snapshot = self.coordinator.data.get(self.user)
        return super().available and snapshot is not None and snapshot.sessions is not None

    @property
    def event(self) -> CalendarEvent | None:
        """The latest session while it is still in progress."""
        snapshot = self.coordinator.data.get(self.user)
        if not snapshot or not snapshot.sessions:
            return None
        session = snapshot.sessions[0]
        event = session_event(self.user, session)
        if event is None:
            return None
        # Like "Listening now": in progress until the threshold passes after the last play started.
        live_end = max(
            event.end_datetime_local, dt_util.as_local(session.ended_at or session.started_at) + self._threshold
        )
        if live_end <= dt_util.now():
            return None
        return dataclasses.replace(event, end=live_end)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        # Privacy: only listeners this entry is authorised for, even if called directly.
        if not self.coordinator.settings.authorises(self.user):
            return []
        end_date = min(end_date, dt_util.now())
        if start_date >= end_date:
            return []
        try:
            sessions = await self.coordinator.api.sessions(self.user, start=start_date, end=end_date)
        except SpindleAuthError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="auth_failed") from err
        except SpindleApiError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="request_failed") from err
        events = [event for session in sessions if (event := session_event(self.user, session))]
        return sorted(events, key=lambda event: event.start_datetime_local)
