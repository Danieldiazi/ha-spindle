"""Read-only asynchronous Spindle client."""

from dataclasses import dataclass
from datetime import UTC, datetime
import logging
import math
import re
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
    cover_id: str | None = None
    """Spindle cover identifier (the track ID when Navidrome has art for it)."""


COVER_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
COVER_SIZE = 300


@dataclass(frozen=True)
class TopItem:
    """One row of a Spindle top list (artist, track or album)."""

    name: str | None
    artist: str | None
    plays: int | None
    seconds: float | None
    cover_id: str | None
    """Spindle cover identifier, kept for the phase 3 cover proxy; never sent to the frontend."""


@dataclass(frozen=True)
class Heatmap:
    """Plays per local hour and weekday, built from Spindle's sparse heatmap."""

    hourly: tuple[int, ...]
    """24 values, index 0 = 00:00 local time."""
    weekday: tuple[int, ...]
    """7 values, Monday first."""
    grid: tuple[tuple[int, ...], ...] = ()
    """7 rows (Monday first) of 24 hourly values; empty when not built from cells."""

    @property
    def peak_hour(self) -> int | None:
        """Hour with most plays; the earliest wins a tie. None without plays."""
        best = max(self.hourly)
        return self.hourly.index(best) if best > 0 else None


@dataclass(frozen=True)
class Session:
    started_at: datetime | None
    ended_at: datetime | None
    """Start of the last play in the session (Spindle does not add its duration)."""
    track_count: int | None
    seconds: float | None
    artists: tuple[str, ...] = ()
    """Artists of the session, most played first."""
    tracks: tuple[str, ...] = ()
    """"Artist – Title" of each distinct track, in play order."""
    last_duration: float | None = None
    """Duration of the last track, to estimate when the session ended."""


@dataclass(frozen=True)
class Day:
    """Plays of one local calendar day."""

    day: int
    """Days since the epoch in local time (Spindle's ``(played_at + tz) // 86400``)."""
    plays: int
    seconds: float | None


SESSION_LIMIT = 200
RECENT_LIMIT = 100


def timestamp(row: dict, key: str) -> datetime | None:
    stamp = field(row, key, float)
    try:
        return datetime.fromtimestamp(stamp, UTC) if stamp is not None else None
    except (OSError, OverflowError, ValueError):
        _LOGGER.debug("Invalid Spindle timestamp %s", key)
        return None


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
        """GET a read endpoint; ``path`` is relative to /api unless it starts with a slash."""
        url = f"{self.base_url}{path}" if path.startswith("/") else f"{self.base_url}/api/{path}"
        try:
            async with self._session.get(
                url,
                params=params,
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=10),
                allow_redirects=False,
            ) as response:
                if response.status in (401, 403):
                    raise SpindleAuthError
                if response.status != 200:
                    raise SpindleApiError(f"HTTP {response.status}")
                try:
                    return await response.json(content_type=None)
                except (ValueError, UnicodeError) as err:
                    raise SpindleApiError("Invalid JSON") from err
        except (TimeoutError, aiohttp.ClientError) as err:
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
        return Totals(
            field(row, "plays", int),
            round(seconds, 3) if seconds is not None else None,
            field(row, "distinctArtists", int),
            field(row, "distinctAlbums", int),
            field(row, "distinctTracks", int),
        )

    async def last_play(self, user: str) -> Play | None:
        plays = await self.recent(user, 1)
        return plays[0] if plays else None

    async def recent(self, user: str, limit: int = RECENT_LIMIT) -> list[Play]:
        """Return the latest plays, most recent first."""
        rows = await self._get("recent", user=user, limit=str(limit))
        if not isinstance(rows, list) or (rows and not isinstance(rows[0], dict)):
            raise SpindleApiError("Invalid recent response")
        return [
            Play(
                field(row, "id", str),
                field(row, "title", str),
                field(row, "artist", str),
                field(row, "album", str),
                timestamp(row, "playedAt"),
                field(row, "id", str) if row.get("hasCoverArt") is True else None,
            )
            for row in rows[:limit]
            if isinstance(row, dict)
        ]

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
                items.append(
                    TopItem(
                        field(row, "name", str),
                        None,
                        field(row, "plays", int),
                        seconds,
                        cover if isinstance(cover, str) else None,
                    )
                )
            elif kind == "tracks":
                cover = field(row, "id", str) if row.get("hasCoverArt") is True else None
                items.append(
                    TopItem(
                        field(row, "title", str), field(row, "artist", str), field(row, "plays", int), seconds, cover
                    )
                )
            else:
                cover = field(row, "albumId", str) if row.get("hasCoverArt") is True else None
                items.append(
                    TopItem(
                        field(row, "name", str), field(row, "artist", str), field(row, "plays", int), seconds, cover
                    )
                )
        return items

    async def heatmap(self, user: str, period: str, tz_offset: int) -> Heatmap:
        """Return plays per hour and weekday in local time.

        Spindle groups plays by ``played_at + tz`` (seconds), so passing the
        current UTC offset of Home Assistant's time zone yields local hours.
        A range spanning a daylight-saving change uses this single offset.
        Spindle's ``weekday`` is 0 = Sunday; the result is Monday first.
        """
        rows = await self._get("heatmap", user=user, range=period, tz=str(int(tz_offset)))
        if not isinstance(rows, list):
            raise SpindleApiError("Invalid heatmap response")
        hourly = [0] * 24
        weekday = [0] * 7
        grid = [[0] * 24 for _ in range(7)]
        for row in rows:
            if not isinstance(row, dict):
                continue
            day, hour, plays = row.get("weekday"), row.get("hour"), row.get("plays")
            if (
                not all(type(v) is int for v in (day, hour, plays))
                or not (0 <= day <= 6 and 0 <= hour <= 23)
                or plays < 0
            ):
                _LOGGER.debug("Skipping an invalid heatmap cell")
                continue
            hourly[hour] += plays
            weekday[(day + 6) % 7] += plays
            grid[(day + 6) % 7][hour] += plays
        return Heatmap(tuple(hourly), tuple(weekday), tuple(tuple(row) for row in grid))

    async def sessions(
        self, user: str, period: str = "7d", start: datetime | None = None, end: datetime | None = None
    ) -> list[Session]:
        """Return listening sessions, most recent first.

        With ``start`` and ``end`` the explicit window replaces ``period``.
        """
        window = (
            {"from": str(int(start.timestamp())), "to": str(int(end.timestamp()))}
            if start and end
            else {"range": period}
        )
        rows = await self._get("sessions", user=user, limit=str(SESSION_LIMIT), **window)
        if not isinstance(rows, list):
            raise SpindleApiError("Invalid sessions response")
        sessions = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            seconds = field(row, "seconds", float)
            tracks = (
                [t for t in row.get("tracks") or () if isinstance(t, dict)]
                if isinstance(row.get("tracks"), list)
                else []
            )
            sessions.append(
                Session(
                    timestamp(row, "startedAt"),
                    timestamp(row, "endedAt"),
                    field(row, "trackCount", int),
                    round(seconds, 3) if seconds is not None else None,
                    _session_artists(tracks),
                    tuple(_track_label(t) for t in tracks if _track_label(t)),
                    field(tracks[-1], "duration", float) if tracks else None,
                )
            )
        return sessions

    async def daily(self, user: str, tz_offset: int) -> list[Day]:
        """Return plays per local day over the last year, oldest first (days without plays are absent)."""
        rows = await self._get("timeseries", user=user, range="year", bucket="day", tz=str(int(tz_offset)))
        if not isinstance(rows, list):
            raise SpindleApiError("Invalid timeseries response")
        days = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            day, plays = row.get("bucket"), row.get("plays")
            if type(day) is not int or type(plays) is not int or plays < 0:
                _LOGGER.debug("Skipping an invalid timeseries bucket")
                continue
            seconds = field(row, "seconds", float)
            days.append(Day(day, plays, round(seconds, 3) if seconds is not None else None))
        return sorted(days, key=lambda d: d.day)

    async def health(self) -> bool:
        """Return whether Spindle answers its unauthenticated health check."""
        data = await self._get("/health")
        return isinstance(data, dict) and data.get("status") == "ok"

    async def raw(self, path: str, **params: str):
        """Return a read endpoint's JSON unchanged (used by the get_stats action)."""
        return await self._get(path, **params)

    async def cover(self, cover_id: str, size: int = COVER_SIZE) -> tuple[bytes, str] | None:
        """Return (image bytes, content type) for a validated cover ID, or None if Spindle has none."""
        if not COVER_ID.fullmatch(cover_id):
            raise ValueError("Invalid cover ID")
        try:
            async with self._session.get(
                f"{self.base_url}/api/cover/{cover_id}",
                params={"size": str(size)},
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=10),
                allow_redirects=False,
            ) as response:
                if response.status in (401, 403):
                    raise SpindleAuthError
                if response.status == 404:
                    return None
                content_type = response.headers.get("Content-Type", "")
                if response.status != 200 or not content_type.startswith("image/"):
                    raise SpindleApiError(f"HTTP {response.status}")
                return await response.read(), content_type
        except (aiohttp.ClientError, TimeoutError) as err:
            raise SpindleConnectionError from err


def _track_label(track: dict) -> str | None:
    title, artist = field(track, "title", str), field(track, "artist", str)
    if not title:
        return None
    return f"{artist} – {title}" if artist else title


def _session_artists(tracks: list[dict]) -> tuple[str, ...]:
    counts: dict[str, int] = {}
    for track in tracks:
        if artist := field(track, "artist", str):
            plays = field(track, "plays", int) or 1
            counts[artist] = counts.get(artist, 0) + plays
    return tuple(sorted(counts, key=lambda a: -counts[a]))
