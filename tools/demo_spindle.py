"""Fake Spindle server with synthetic data, used only to take README screenshots.

Every artist, album, track and user here is invented. Run:

    python tools/demo_spindle.py --port 3590

It implements the read endpoints ha-spindle uses (users, totals, recent, tops,
heatmap, sessions, timeseries, cover, health) with the same response structure as Spindle.
"""

from __future__ import annotations

import argparse
import colorsys
import hashlib
import io
import random
import time

from aiohttp import web
from PIL import Image, ImageDraw, ImageFont

USERS = ["alice", "bob", "admin"]
RANGES = {"7d": 7, "30d": 30, "90d": 90, "year": 365}

CATALOG = {
    "Lumen Drift": ["Glass Harbour", "Night Ferries"],
    "Kite Theory": ["Paper Engines"],
    "Rúa Azul": ["Mareas", "Faro Norte"],
    "Velvet Ferns": ["Moss & Copper"],
    "Coastal Static": ["Low Tide Radio"],
    "Ola Morena": ["Sal"],
    "The Quiet Orbit": ["Satellites Sleep"],
    "Nébula Norte": ["Constelaciones"],
}
TITLES = [
    "Slow Lighthouse",
    "Blue Hour",
    "Northern Wire",
    "Fold the Map",
    "Cardboard Sun",
    "Brétema",
    "Second Window",
    "Harbour Lights",
    "Copper Rain",
    "Static Bloom",
    "Salitre",
    "Tin Moon",
    "Little Gravity",
    "Long Weekend",
    "Paper Boats",
    "Ondas",
    "Quiet Engines",
    "Glasshouse",
    "Late Train",
    "Open Sky",
    "Orballo",
    "Kite String",
    "Small Hours",
    "Driftwood",
    "Lantern Bay",
    "Morning Static",
    "Velvet Road",
    "Areal",
    "Half Light",
    "Signal Fires",
    "Seaglass",
    "Paper Planes",
    "Ventana",
    "Hollow Bell",
    "Last Ferry",
]


def slug(prefix: str, text: str) -> str:
    return prefix + hashlib.sha1(text.encode()).hexdigest()[:10]


def build_tracks() -> list[dict]:
    rnd = random.Random(7)
    titles = iter(rnd.sample(TITLES, len(TITLES)))
    tracks = []
    for artist, albums in CATALOG.items():
        for album in albums:
            for _ in range(3):
                title = next(titles)
                tracks.append(
                    {
                        "id": slug("tr-", artist + album + title + str(len(tracks))),
                        "title": title,
                        "artist": artist,
                        "artistId": slug("ar-", artist),
                        "album": album,
                        "albumId": slug("al-", artist + album),
                        "duration": float(rnd.randint(150, 300)),
                    }
                )
    return tracks


TRACKS = build_tracks()


def build_plays(user: str, now: int) -> list[dict]:
    """Plays for the last year, oldest first, with daily habits and favourites."""
    rnd = random.Random(user)
    weights = [rnd.random() ** 3 + 0.02 for _ in TRACKS]
    habits = {"alice": (8, 13, 19, 22), "bob": (7, 18, 21, 23)}.get(user, (20,))
    plays = []
    day0 = (now // 86400 - 365) * 86400  # midnight UTC
    for day in range(365):
        if rnd.random() < 0.35:
            continue
        for _ in range(rnd.randint(1, 2)):
            hour = rnd.choice(habits) + rnd.choice((-1, 0, 0, 1))
            t = day0 + day * 86400 + (hour % 24) * 3600 + rnd.randint(0, 2400)
            for _ in range(rnd.randint(3, 12)):
                track = rnd.choices(TRACKS, weights)[0]
                plays.append({"track": track, "playedAt": t})
                t += int(track["duration"]) + rnd.randint(2, 20)
    plays = [p for p in plays if p["playedAt"] < now - 600]
    if user == "alice":  # a session in progress, so "Listening now" is on
        t = now - 1500
        for track in rnd.sample(TRACKS, 6):
            plays.append({"track": track, "playedAt": t})
            t += int(track["duration"])
    return sorted(plays, key=lambda p: p["playedAt"])


NOW = int(time.time())
PLAYS = {u: build_plays(u, NOW) for u in USERS if u != "admin"} | {"admin": []}


def in_range(user: str, rng: str, start: str | None = None, end: str | None = None) -> list[dict]:
    plays = PLAYS[user]
    if start is not None and end is not None:
        return [p for p in plays if int(start) <= p["playedAt"] <= int(end)]
    if rng == "all":
        return plays
    since = int(time.time()) - RANGES.get(rng, 7) * 86400
    return [p for p in plays if p["playedAt"] >= since]


def user_of(request: web.Request) -> str:
    user = request.query.get("user", "alice")
    if user not in PLAYS:
        raise web.HTTPNotFound()
    return user


async def users(_request):
    return web.json_response({"users": USERS, "default": "alice"})


async def totals(request):
    plays = in_range(user_of(request), request.query.get("range", "7d"))
    return web.json_response(
        {
            "plays": len(plays),
            "seconds": float(sum(p["track"]["duration"] for p in plays)),
            "distinctArtists": len({p["track"]["artist"] for p in plays}),
            "distinctAlbums": len({p["track"]["albumId"] for p in plays}),
            "distinctTracks": len({p["track"]["id"] for p in plays}),
        }
    )


def play_row(p: dict) -> dict:
    t = p["track"]
    return {
        "id": t["id"],
        "title": t["title"],
        "artist": t["artist"],
        "album": t["album"],
        "albumId": t["albumId"],
        "duration": t["duration"],
        "playedAt": p["playedAt"],
        "hasCoverArt": True,
    }


async def recent(request):
    limit = min(int(request.query.get("limit", 50)), 200)
    plays = PLAYS[user_of(request)][::-1][:limit]
    return web.json_response([play_row(p) for p in plays])


async def tops(request):
    kind = request.match_info["kind"]
    plays = in_range(user_of(request), request.query.get("range", "7d"))
    limit = min(int(request.query.get("limit", 50)), 200)
    key = {"artists": "artist", "tracks": "id", "albums": "albumId"}[kind]
    groups: dict[str, list[dict]] = {}
    for p in plays:
        groups.setdefault(p["track"][key], []).append(p["track"])
    rows = []
    for items in groups.values():
        t = items[0]
        row = {"plays": len(items), "seconds": float(sum(i["duration"] for i in items))}
        if kind == "artists":
            row |= {"name": t["artist"], "image": t["artistId"]}
        elif kind == "tracks":
            row |= {"id": t["id"], "title": t["title"], "artist": t["artist"], "album": t["album"], "hasCoverArt": True}
        else:
            row |= {"albumId": t["albumId"], "name": t["album"], "artist": t["artist"], "hasCoverArt": True}
        rows.append(row)
    rows.sort(key=lambda r: (-r["plays"], -r["seconds"]))
    return web.json_response(rows[:limit])


async def heatmap(request):
    plays = in_range(user_of(request), request.query.get("range", "7d"))
    tz = int(request.query.get("tz", 0))
    cells: dict[tuple[int, int], int] = {}
    for p in plays:
        local = time.gmtime(p["playedAt"] + tz)
        key = ((local.tm_wday + 1) % 7, local.tm_hour)  # 0 = Sunday, as in Spindle
        cells[key] = cells.get(key, 0) + 1
    return web.json_response([{"weekday": d, "hour": h, "plays": n} for (d, h), n in sorted(cells.items())])


async def sessions(request):
    q = request.query
    plays = in_range(user_of(request), q.get("range", "7d"), q.get("from"), q.get("to"))
    out, current = [], []
    for p in plays:
        if current and p["playedAt"] - (current[-1]["playedAt"] + current[-1]["track"]["duration"]) > 1800:
            out.append(current)
            current = []
        current.append(p)
    if current:
        out.append(current)
    rows = [
        {
            "startedAt": s[0]["playedAt"],
            "endedAt": int(s[-1]["playedAt"] + s[-1]["track"]["duration"]),
            "trackCount": len(s),
            "seconds": float(sum(p["track"]["duration"] for p in s)),
            "tracks": [
                {
                    "id": p["track"]["id"],
                    "title": p["track"]["title"],
                    "artist": p["track"]["artist"],
                    "albumId": p["track"]["albumId"],
                    "hasCoverArt": True,
                    "duration": p["track"]["duration"],
                    "plays": 1,
                }
                for p in s
            ],
        }
        for s in out
    ]
    return web.json_response(rows[::-1][: int(request.query.get("limit", 50))])


def cover_image(cover_id: str, size: int) -> bytes:
    """A gradient tile with initials, standing in for real cover art."""
    names = {t["id"]: t["album"] for t in TRACKS} | {t["albumId"]: t["album"] for t in TRACKS}
    names |= {t["artistId"]: t["artist"] for t in TRACKS}
    if cover_id not in names:
        raise web.HTTPNotFound(text='{"error":"no cover"}', content_type="application/json")
    name = names[cover_id]
    hue = int(hashlib.sha1(name.encode()).hexdigest()[:4], 16) / 0xFFFF
    top = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(hue, 0.55, 0.95))
    bottom = tuple(int(c * 255) for c in colorsys.hsv_to_rgb((hue + 0.12) % 1, 0.75, 0.45))
    img = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(img)
    for y in range(size):
        f = y / max(size - 1, 1)
        draw.line([(0, y), (size, y)], fill=tuple(int(a + (b - a) * f) for a, b in zip(top, bottom, strict=True)))
    initials = "".join(w[0] for w in name.replace("&", "").split()[:2]).upper()
    font = ImageFont.load_default(size=int(size * 0.38))
    draw.text((size / 2, size / 2), initials, fill=(255, 255, 255), font=font, anchor="mm")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


async def timeseries(request):
    plays = in_range(user_of(request), request.query.get("range", "30d"))
    tz = int(request.query.get("tz", 0))
    buckets: dict[int, dict] = {}
    for p in plays:
        b = buckets.setdefault((p["playedAt"] + tz) // 86400, {"plays": 0, "seconds": 0.0})
        b["plays"] += 1
        b["seconds"] += p["track"]["duration"]
    return web.json_response([{"bucket": k, **v} for k, v in sorted(buckets.items())])


async def cover(request):
    size = min(int(request.query.get("size", 300)), 1000)
    return web.Response(body=cover_image(request.match_info["id"], size), content_type="image/jpeg")


async def health(_request):
    return web.json_response({"status": "ok"})


def make_app() -> web.Application:
    app = web.Application()
    app.add_routes(
        [
            web.get("/health", health),
            web.get("/api/users", users),
            web.get("/api/totals", totals),
            web.get("/api/recent", recent),
            web.get("/api/tops/{kind}", tops),
            web.get("/api/heatmap", heatmap),
            web.get("/api/sessions", sessions),
            web.get("/api/timeseries", timeseries),
            web.get("/api/cover/{id}", cover),
        ]
    )
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=3590)
    web.run_app(make_app(), host="127.0.0.1", port=parser.parse_args().port)
