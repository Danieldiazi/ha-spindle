"""Read-only asynchronous Spindle client."""
import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
import logging
import math
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)


class SpindleApiError(Exception):
    """Invalid response from Spindle."""


class SpindleAuthError(SpindleApiError):
    """Credentials were rejected."""


class SpindleConnectionError(SpindleApiError):
    """The server could not be reached."""


@dataclass(frozen=True)
class Users:
    names: tuple[str, ...]
    default: str | None


@dataclass(frozen=True)
class Totals:
    plays: int | None
    seconds: float | None
    artists: int | None
    albums: int | None
    tracks: int | None = None


@dataclass(frozen=True)
class Play:
    track_id: str | None
    title: str | None
    artist: str | None
    album: str | None
    played_at: datetime | None


@dataclass(frozen=True)
class TopItem:
    """One row of a Spindle top list (artist, track or album)."""

    name: str | None
    artist: str | None
    plays: int | None
    seconds: float | None
    cover_id: str | None
    """Spindle cover identifier, kept for the phase 3 cover proxy; never sent to the frontend."""


TOP_KINDS = ("artists", "tracks", "albums")
TOP_LIMIT = 5


def field(row: dict, key: str, kind: type) -> Any:
    value = row.get(key)
    if type(value) is kind or (kind is float and type(value) is int):
        if kind is str or (value >= 0 and math.isfinite(value)):
            return value
    _LOGGER.debug("Missing or invalid Spindle field %s", key)
    return None


class SpindleApiClient:
    def __init__(self, base_url: str, token: str, session: aiohttp.ClientSession):
        self.base_url = base_url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}"} if token else {}
        self._session = session

    async def _get(self, path: str, **params: str) -> Any:
        try:
            async with self._session.get(
                f"{self.base_url}/api/{path}", params=params, headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=10), allow_redirects=False,
            ) as response:
                if response.status in (401, 403):
                    raise SpindleAuthError
                if response.status != 200:
                    raise SpindleApiError(f"HTTP {response.status}")
                try:
                    return await response.json(content_type=None)
                except (ValueError, UnicodeError) as err:
                    raise SpindleApiError("Invalid JSON") from err
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise SpindleConnectionError from err

    async def users(self) -> Users:
        data = await self._get("users")
        if not isinstance(data, dict) or not isinstance(data.get("users"), list):
            raise SpindleApiError("Invalid users response")
        names = tuple(dict.fromkeys(n for n in data["users"] if isinstance(n, str) and n))
        default = data.get("default")
        return Users(names, default if default in names else None)

    async def totals(self, user: str, period: str) -> Totals:
        row = await self._get("totals", user=user, range=period)
        if not isinstance(row, dict):
            raise SpindleApiError("Invalid totals response")
        seconds = field(row, "seconds", float)
        return Totals(field(row, "plays", int), round(seconds, 3) if seconds is not None else None,
                      field(row, "distinctArtists", int), field(row, "distinctAlbums", int),
                      field(row, "distinctTracks", int))

    async def last_play(self, user: str) -> Play | None:
        rows = await self._get("recent", user=user)
        if not isinstance(rows, list) or (rows and not isinstance(rows[0], dict)):
            raise SpindleApiError("Invalid recent response")
        if not rows:
            return None
        row = rows[0]
        stamp = field(row, "playedAt", float)
        try:
            when = datetime.fromtimestamp(stamp, UTC) if stamp is not None else None
        except (OSError, OverflowError, ValueError):
            _LOGGER.debug("Invalid Spindle timestamp")
            when = None
        return Play(field(row, "id", str), field(row, "title", str), field(row, "artist", str),
                    field(row, "album", str), when)

    async def tops(self, user: str, period: str, kind: str, limit: int = TOP_LIMIT) -> list[TopItem]:
        """Return the most played artists, tracks or albums, most played first."""
        if kind not in TOP_KINDS:
            raise ValueError(kind)
        rows = await self._get(f"tops/{kind}", user=user, range=period, limit=str(limit))
        if not isinstance(rows, list):
            raise SpindleApiError(f"Invalid {kind} response")
        items = []
        for row in rows[:limit]:
            if not isinstance(row, dict):
                _LOGGER.debug("Skipping an invalid %s row", kind)
                continue
            seconds = field(row, "seconds", float)
            seconds = round(seconds, 3) if seconds is not None else None
            if kind == "artists":
                cover = row.get("image") or row.get("coverArt")
                items.append(TopItem(field(row, "name", str), None, field(row, "plays", int), seconds,
                                     cover if isinstance(cover, str) else None))
            elif kind == "tracks":
                cover = field(row, "id", str) if row.get("hasCoverArt") is True else None
                items.append(TopItem(field(row, "title", str), field(row, "artist", str),
                                     field(row, "plays", int), seconds, cover))
            else:
                cover = field(row, "albumId", str) if row.get("hasCoverArt") is True else None
                items.append(TopItem(field(row, "name", str), field(row, "artist", str),
                                     field(row, "plays", int), seconds, cover))
        return items
