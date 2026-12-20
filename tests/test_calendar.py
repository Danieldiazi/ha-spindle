"""Listening sessions calendar."""

import dataclasses
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import (
    Play,
    Session,
    SpindleApiClient,
    SpindleAuthError,
    SpindleConnectionError,
    Totals,
    Users,
)
from custom_components.spindle.calendar import session_event

URL = "http://spindle.invalid:3590"
START = datetime(2026, 12, 18, 20, 0, tzinfo=UTC)
PAST = Session(
    START,
    START + timedelta(minutes=40),
    9,
    2400.0,
    ("Artist A", "Artist B", "Artist C", "Artist D"),
    ("Artist A – Song One", "Artist B – Song Two"),
    200.0,
)


def test_session_event():
    event = session_event("alice", PAST)
    assert event.summary == "Artist A, Artist B +2"
    assert event.description == "Artist A – Song One\nArtist B – Song Two"
    assert event.start == dt_util.as_local(START)
    # Spindle's endedAt is the start of the last play: its duration is added.
    assert event.end == dt_util.as_local(START + timedelta(minutes=40, seconds=200))
    assert event.uid == f"alice-{int(START.timestamp())}"

    single = session_event("alice", Session(START, START, 1, None, (), ()))
    assert single.summary == "♪" and single.description is None
    assert single.end - single.start == timedelta(minutes=1)
    assert session_event("alice", Session(None, None, 1, None)) is None


async def setup(hass, sessions_side_effect, now):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "selected", "accounts": ["alice"]})
    entry.add_to_hass(hass)
    patches = (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice", "bob"), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(
            SpindleApiClient, "last_play", return_value=Play("a01", "Song One", "Artist A", "Album Alpha", now)
        ),
        patch.object(SpindleApiClient, "sessions", side_effect=sessions_side_effect),
    )
    return entry, patches


async def test_calendar_state_and_events(hass: HomeAssistant):
    now = dt_util.utcnow()
    ongoing = Session(now - timedelta(minutes=30), now - timedelta(minutes=3), 6, 1600.0, ("Artist A",), (), 180.0)
    windows = []

    def sessions(user, period="7d", start=None, end=None):
        assert user == "alice"
        if start is not None:
            windows.append((start, end))
            return [ongoing, PAST]
        return [ongoing, PAST]

    entry, patches = await setup(hass, sessions, now)
    with patches[0], patches[1], patches[2], patches[3]:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        entity_id = registry.async_get_entity_id(
            "calendar", "spindle", f"{entry.entry_id}:alice:current:sessions_calendar"
        )
        assert (
            registry.async_get_entity_id("calendar", "spindle", f"{entry.entry_id}:bob:current:sessions_calendar")
            is None
        )
        state = hass.states.get(entity_id)
        assert state.state == "on"
        assert state.name.endswith("Listening sessions")
        assert state.attributes["message"] == "Artist A"

        entity = hass.data["entity_components"]["calendar"].get_entity(entity_id)
        start, end = now - timedelta(days=30), now + timedelta(days=30)
        events = await entity.async_get_events(hass, start, end)
        assert [e.summary for e in events] == ["Artist A, Artist B +2", "Artist A"]
        # The window is clipped to now: Spindle has no future sessions.
        assert len(windows) == 1 and windows[0][0] == start and windows[0][1] <= dt_util.now()
        assert await entity.async_get_events(hass, now + timedelta(days=1), now + timedelta(days=2)) == []


async def test_calendar_off_and_errors(hass: HomeAssistant):
    now = dt_util.utcnow()
    errors = [SpindleAuthError, SpindleConnectionError]

    def sessions(user, period="7d", start=None, end=None):
        if start is not None:
            raise errors.pop(0)
        return [PAST]

    entry, patches = await setup(hass, sessions, now)
    with patches[0], patches[1], patches[2], patches[3]:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        entity_id = registry.async_get_entity_id(
            "calendar", "spindle", f"{entry.entry_id}:alice:current:sessions_calendar"
        )
        assert hass.states.get(entity_id).state == "off"
        entity = hass.data["entity_components"]["calendar"].get_entity(entity_id)
        window = (now - timedelta(days=1), now)
        with pytest.raises(HomeAssistantError) as err:
            await entity.async_get_events(hass, *window)
        assert err.value.translation_key == "auth_failed"
        with pytest.raises(HomeAssistantError) as err:
            await entity.async_get_events(hass, *window)
        assert err.value.translation_key == "request_failed"
        # Privacy: a listener no longer authorised is never queried.
        settings = entity.coordinator.settings
        entity.coordinator.settings = dataclasses.replace(settings, accounts=("bob",))
        assert await entity.async_get_events(hass, *window) == []
        entity.coordinator.settings = settings


async def test_calendar_unavailable_without_sessions(hass: HomeAssistant):
    now = dt_util.utcnow()

    def sessions(user, period="7d", start=None, end=None):
        raise SpindleConnectionError

    entry, patches = await setup(hass, sessions, now)
    with patches[0], patches[1], patches[2], patches[3]:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        entity_id = er.async_get(hass).async_get_entity_id(
            "calendar", "spindle", f"{entry.entry_id}:alice:current:sessions_calendar"
        )
        assert hass.states.get(entity_id).state == "unavailable"
