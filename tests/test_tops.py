"""Top artist, track and album sensors."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import (
    Play,
    SpindleApiClient,
    SpindleConnectionError,
    TopItem,
    Totals,
    Users,
)
from custom_components.spindle.sensor import SpindleTopSensor

URL = "http://spindle.invalid:3590"

# Structure of Spindle's real responses, fictitious values.
ARTISTS = [
    {"artistId": "b01", "name": "Artist A", "plays": 7, "seconds": 1402.25, "coverArt": "a01", "image": "ar-b01"},
    {"artistId": "b02", "name": "Artist B", "plays": 5, "seconds": 1180.5, "coverArt": "a02", "image": "ar-b02"},
    {"artistId": "b04", "name": "Artist D", "plays": 1, "seconds": 231.75, "coverArt": None, "image": None},
]
TRACKS = [
    {
        "id": "a01",
        "title": "Song One",
        "artist": "Artist A",
        "artistId": "b01",
        "artists": [{"id": "b01", "name": "Artist A"}],
        "album": "Album Alpha",
        "plays": 6,
        "seconds": 1290.0,
        "hasCoverArt": True,
    },
    {
        "id": "a02",
        "title": "Song Two",
        "artist": "Artist B feat. Artist C",
        "artistId": "b02",
        "artists": [{"id": "b02", "name": "Artist B"}, {"id": "b03", "name": "Artist C"}],
        "album": "Album Beta",
        "plays": 4,
        "seconds": 944.4,
        "hasCoverArt": False,
    },
]
ALBUMS = [
    {
        "albumId": "c01",
        "name": "Album Alpha",
        "artist": "Artist A",
        "artistId": "b01",
        "plays": 7,
        "seconds": 1402.25,
        "hasCoverArt": True,
    },
]


@pytest.mark.real_api
async def test_parsing_and_request_parameters():
    client = SpindleApiClient(URL, "", AsyncMock())
    with patch.object(client, "_get", side_effect=[ARTISTS, TRACKS, ALBUMS, [None, {"name": 3}], {}]) as get:
        artists = await client.tops("alice", "30d", "artists")
        tracks = await client.tops("alice", "30d", "tracks")
        albums = await client.tops("alice", "30d", "albums")
        broken = await client.tops("alice", "30d", "albums")
        with pytest.raises(Exception, match="Invalid albums"):
            await client.tops("alice", "30d", "albums")
    get.assert_any_await("tops/artists", user="alice", range="30d", limit="5")
    assert artists[0] == TopItem("Artist A", None, 7, 1402.25, "ar-b01")
    assert artists[2].cover_id is None
    assert tracks[1] == TopItem("Song Two", "Artist B feat. Artist C", 4, 944.4, None)
    assert albums == [TopItem("Album Alpha", "Artist A", 7, 1402.25, "c01")]
    assert broken == [TopItem(None, None, None, None, None)]


def test_top_five_is_not_recorded():
    assert "top_5" in SpindleTopSensor._unrecorded_attributes


async def test_top_sensors(hass: HomeAssistant):
    def tops(user, period, kind, limit=5):
        if period == "30d" and kind == "albums":
            raise SpindleConnectionError
        if period == "30d":
            return []
        return {"artists": ARTISTS_ITEMS, "tracks": TRACK_ITEMS, "albums": ALBUM_ITEMS}[kind]

    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all"})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(
            SpindleApiClient,
            "last_play",
            return_value=Play("a01", "Song One", "Artist A", "Album Alpha", datetime(2026, 1, 5, tzinfo=UTC)),
        ),
        patch.object(SpindleApiClient, "tops", side_effect=tops),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)

    def state(suffix):
        entity_id = registry.async_get_entity_id("sensor", "spindle", f"{entry.entry_id}:alice:{suffix}")
        return hass.states.get(entity_id)

    artist = state("7d:top_artist")
    assert artist.state == "Artist A"
    assert artist.name.endswith("Top artist (7d)")
    assert "state_class" not in artist.attributes
    assert artist.attributes["plays"] == 7
    assert artist.attributes["minutes"] == 23.4
    assert "artist" not in artist.attributes
    second = dict(artist.attributes["top_5"][1])
    assert second.pop("image").startswith(f"/api/spindle/cover/{entry.entry_id}/ar-b02?token=")
    assert second == {"name": "Artist B", "artist": None, "plays": 5, "minutes": 19.7}
    track = state("7d:top_track")
    assert track.state == "Song One"
    assert track.attributes["artist"] == "Artist A"
    assert [row["name"] for row in track.attributes["top_5"]] == ["Song One", "Song Two"]
    assert state("30d:top_artist").state == "unknown"
    assert state("30d:top_artist").attributes["top_5"] == []
    assert state("30d:top_album").state == "unavailable"


ARTISTS_ITEMS = [TopItem("Artist A", None, 7, 1402.25, "ar-b01"), TopItem("Artist B", None, 5, 1180.5, "ar-b02")]
TRACK_ITEMS = [
    TopItem("Song One", "Artist A", 6, 1290.0, "a01"),
    TopItem("Song Two", "Artist B feat. Artist C", 4, 944.4, None),
]
ALBUM_ITEMS = [TopItem("Album Alpha", "Artist A", 7, 1402.25, "c01")]
