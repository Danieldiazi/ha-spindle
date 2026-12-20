"""New-play events: bus event, event entity, deduplication and persistence."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.spindle.api import Play, SpindleApiClient, Totals, Users
from custom_components.spindle.events import EVENT_NEW_PLAY, NewPlayTracker

URL = "http://spindle.invalid:3590"
T0 = datetime(2026, 1, 5, 8, 0, tzinfo=UTC)


def play(track: str, minutes: int) -> Play:
    return Play(track, f"Title {track}", "Artist A", "Album Alpha", T0 + timedelta(minutes=minutes))


async def _setup(hass, entry, history):
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice", "bob"), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "recent", side_effect=lambda user, limit=100: list(history[user])),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


async def _refresh(hass, entry, history):
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice", "bob"), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "recent", side_effect=lambda user, limit=100: list(history[user])),
    ):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()


async def test_events_dedup_and_restart(hass: HomeAssistant, hass_storage):
    events = async_capture_events(hass, EVENT_NEW_PLAY)
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "selected", "accounts": ["alice"]})
    entry.add_to_hass(hass)
    history = {"alice": [play("a1", 0)], "bob": [play("b1", 0)]}
    await _setup(hass, entry, history)
    assert events == []  # first start: baseline only

    # The same track scrobbled twice, plus another track at the same second as the second one.
    history["alice"] = [play("a1", 7), play("a2", 7), play("a1", 3), play("a1", 0)]
    await _refresh(hass, entry, history)
    assert [(e.data["track_id"], e.data["played_at"]) for e in events] == [
        ("a1", (T0 + timedelta(minutes=3)).isoformat()),
        ("a1", (T0 + timedelta(minutes=7)).isoformat()),
        ("a2", (T0 + timedelta(minutes=7)).isoformat()),
    ]
    assert events[0].data == {
        "user": "alice",
        "track_id": "a1",
        "title": "Title a1",
        "artist": "Artist A",
        "album": "Album Alpha",
        "played_at": (T0 + timedelta(minutes=3)).isoformat(),
    }
    entity_id = er.async_get(hass).async_get_entity_id("event", "spindle", f"{entry.entry_id}:alice:current:new_play")
    state = hass.states.get(entity_id)
    assert state.attributes["event_type"] == "new_play"
    assert state.attributes["track_id"] == "a2"
    assert state.name.endswith("New play")

    await _refresh(hass, entry, history)
    assert len(events) == 3  # nothing new

    assert all(e.data["user"] == "alice" for e in events)  # bob is not authorised
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    # Restart: the stored marker prevents duplicates, a newer play still fires.
    history["alice"] = [play("a3", 9), *history["alice"]]
    await _setup(hass, entry, history)
    assert [e.data["track_id"] for e in events[3:]] == ["a3"]
    stored = next(value for key, value in hass_storage.items() if key == f"spindle.{entry.entry_id}.plays")
    assert set(stored["data"]) == {"alice"}


async def test_tracker_forgets_removed_users(hass: HomeAssistant):
    tracker = NewPlayTracker(hass, "entry")
    assert tracker.new_plays("alice", [play("a1", 0)]) == []
    assert tracker.new_plays("bob", [play("b1", 0)]) == []
    tracker.forget_except(["alice"])
    assert tracker.new_plays("bob", [play("b2", 5)]) == []  # baseline again, no event
    assert tracker.new_plays("alice", [play("a2", 5), play("a1", 0)]) == [play("a2", 5)]
    assert tracker.new_plays("alice", []) == []


async def test_event_entity_gets_plays_found_at_startup(hass: HomeAssistant, hass_storage):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all"})
    entry.add_to_hass(hass)
    # Marker stored before a restart; a play happened while Home Assistant was down.
    hass_storage[f"spindle.{entry.entry_id}.plays"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"spindle.{entry.entry_id}.plays",
        "data": {"alice": {"played_at": int(T0.timestamp()), "ids": ["a1"]}},
    }
    events = async_capture_events(hass, EVENT_NEW_PLAY)
    history = {"alice": [play("a2", 4), play("a1", 0)], "bob": []}
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "recent", side_effect=lambda user, limit=100: list(history[user])),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert [e.data["track_id"] for e in events] == ["a2"]
    entity_id = er.async_get(hass).async_get_entity_id("event", "spindle", f"{entry.entry_id}:alice:current:new_play")
    state = hass.states.get(entity_id)
    assert state.attributes["event_type"] == "new_play"
    assert state.attributes["track_id"] == "a2"
