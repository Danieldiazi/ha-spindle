"""HTTP behaviour of SpindleApiClient against a mocked server."""

import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

from custom_components.spindle.api import (
    SpindleApiClient,
    SpindleApiError,
    SpindleAuthError,
    SpindleConnectionError,
    timestamp,
)

URL = "http://spindle.invalid:3590"
pytestmark = pytest.mark.real_api


async def test_token_header_and_parsing(hass, aioclient_mock):
    aioclient_mock.get(f"{URL}/api/users", json={"users": ["admin", "alice", "alice", 3, ""], "default": "zoe"})
    aioclient_mock.get(f"{URL}/health", json={"status": "ok"})
    aioclient_mock.get(
        f"{URL}/api/recent",
        json=[{"id": "a1", "title": "T", "artist": "A", "album": "B", "playedAt": 1767600000}, "junk"],
    )
    aioclient_mock.get(
        f"{URL}/api/sessions", json=["junk", {"startedAt": 1, "endedAt": 2, "trackCount": 1, "seconds": 10}]
    )
    aioclient_mock.get(f"{URL}/api/totals", json={"plays": 1})
    client = SpindleApiClient(f"{URL}/", "tok-123456789012345678901234", async_get_clientsession(hass))
    users = await client.users()
    assert users.names == ("admin", "alice") and users.default is None
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == "Bearer tok-123456789012345678901234"
    assert await client.health() is True
    plays = await client.recent("alice")
    assert len(plays) == 1 and plays[0].played_at.timestamp() == 1767600000
    assert len(await client.sessions("alice")) == 1
    assert await client.raw("totals", user="alice", range="7d") == {"plays": 1}


async def test_no_header_without_token(hass, aioclient_mock):
    aioclient_mock.get(f"{URL}/api/users", json={"users": [], "default": None})
    await SpindleApiClient(URL, "", async_get_clientsession(hass)).users()
    assert "Authorization" not in (aioclient_mock.mock_calls[0][3] or {})


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"status": 401}, SpindleAuthError),
        ({"status": 403}, SpindleAuthError),
        ({"status": 500}, SpindleApiError),
        ({"status": 302}, SpindleApiError),
        ({"text": "not json"}, SpindleApiError),
        ({"exc": aiohttp.ClientError()}, SpindleConnectionError),
        ({"exc": TimeoutError()}, SpindleConnectionError),
    ],
)
async def test_errors(hass, aioclient_mock, kwargs, error):
    aioclient_mock.get(f"{URL}/api/users", **kwargs)
    with pytest.raises(error):
        await SpindleApiClient(URL, "", async_get_clientsession(hass)).users()


async def test_invalid_shapes(hass, aioclient_mock):
    aioclient_mock.get(f"{URL}/api/users", json=["not", "a", "dict"])
    aioclient_mock.get(f"{URL}/api/recent", json={"not": "a list"})
    aioclient_mock.get(f"{URL}/api/totals", json=[])
    aioclient_mock.get(f"{URL}/health", json={"status": "down"})
    client = SpindleApiClient(URL, "", async_get_clientsession(hass))
    with pytest.raises(SpindleApiError):
        await client.users()
    with pytest.raises(SpindleApiError):
        await client.recent("alice")
    with pytest.raises(SpindleApiError):
        await client.totals("alice", "7d")
    assert await client.health() is False
    with pytest.raises(ValueError):
        await client.tops("alice", "7d", "genres")


def test_timestamp_out_of_range():
    assert timestamp({"playedAt": 10**20}, "playedAt") is None
    assert timestamp({}, "playedAt") is None


async def test_cover_transport(hass, aioclient_mock):
    client = SpindleApiClient(URL, "", async_get_clientsession(hass))
    aioclient_mock.get(
        f"{URL}/api/cover/a1", params={"size": "300"}, content=b"x", headers={"Content-Type": "image/png"}
    )
    aioclient_mock.get(f"{URL}/api/cover/a2", params={"size": "300"}, status=401)
    aioclient_mock.get(f"{URL}/api/cover/a3", params={"size": "300"}, json={"error": "nope"})
    aioclient_mock.get(f"{URL}/api/cover/a4", params={"size": "300"}, exc=aiohttp.ClientError())
    assert await client.cover("a1") == (b"x", "image/png")
    with pytest.raises(SpindleAuthError):
        await client.cover("a2")
    with pytest.raises(SpindleApiError):
        await client.cover("a3")
    with pytest.raises(SpindleConnectionError):
        await client.cover("a4")
    with pytest.raises(ValueError):
        await client.cover("../etc")
