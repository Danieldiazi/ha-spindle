"""Cover proxy: entity pictures without exposing the read token."""

from datetime import UTC, datetime
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import Play, SpindleApiClient, TopItem, Totals, Users

URL = "http://spindle.invalid:3590"
TOKEN = "read-token-0123456789abcdefghij"
PLAY = Play("trk1", "Song", "Artist", "Album", datetime(2026, 1, 5, tzinfo=UTC), "trk1")


@pytest.fixture
async def entry(hass: HomeAssistant):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": TOKEN, "mode": "all"})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(SpindleApiClient, "last_play", return_value=PLAY),
        patch.object(SpindleApiClient, "tops", return_value=[TopItem("Artist", None, 3, 600, "ar-x1")]),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def _state(hass, entry, suffix):
    entity_id = er.async_get(hass).async_get_entity_id("sensor", "spindle", f"{entry.entry_id}:alice:{suffix}")
    return hass.states.get(entity_id)


async def test_cover_proxy(hass, aioclient_mock, hass_client_no_auth, entry):
    picture = _state(hass, entry, "current:last_track").attributes["entity_picture"]
    assert picture.startswith(f"/api/spindle/cover/{entry.entry_id}/trk1?token=")
    assert TOKEN not in picture
    top = _state(hass, entry, "7d:top_artist")
    assert top.attributes["entity_picture"].startswith(f"/api/spindle/cover/{entry.entry_id}/ar-x1?token=")
    assert top.attributes["top_5"][0]["image"] == top.attributes["entity_picture"]

    aioclient_mock.get(
        f"{URL}/api/cover/trk1", params={"size": "300"}, content=b"jpeg-bytes", headers={"Content-Type": "image/jpeg"}
    )
    aioclient_mock.get(f"{URL}/api/cover/ar-x1", params={"size": "300"}, status=404)
    client = await hass_client_no_auth()

    response = await client.get(picture)
    assert response.status == 200
    assert await response.read() == b"jpeg-bytes"
    assert response.headers["Content-Type"] == "image/jpeg"
    assert aioclient_mock.mock_calls[-1][3]["Authorization"] == f"Bearer {TOKEN}"

    good_token = picture.split("token=")[1]
    for path in (
        f"/api/spindle/cover/{entry.entry_id}/trk1?token=wrong",  # wrong key
        f"/api/spindle/cover/{entry.entry_id}/trk1",  # no key
        f"/api/spindle/cover/{entry.entry_id}/unknown1?token={good_token}",  # not in current data
        f"/api/spindle/cover/{entry.entry_id}/bad%2Eid?token={good_token}",  # malformed
        f"/api/spindle/cover/missing/trk1?token={good_token}",  # unknown entry
        f"/api/spindle/cover/{entry.entry_id}/ar-x1?token={good_token}",  # Spindle has no image
    ):
        response = await client.get(path)
        assert response.status == 404, path
    calls_to_spindle = [call for call in aioclient_mock.mock_calls if "/api/cover/" in str(call[1])]
    assert len(calls_to_spindle) == 2  # rejected requests never reach Spindle


async def test_no_picture_without_cover(hass: HomeAssistant):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all"})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), "alice")),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(
            SpindleApiClient,
            "last_play",
            return_value=Play("trk2", "Song", "Artist", "Album", datetime(2026, 1, 5, tzinfo=UTC)),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert "entity_picture" not in _state(hass, entry, "current:last_track").attributes
