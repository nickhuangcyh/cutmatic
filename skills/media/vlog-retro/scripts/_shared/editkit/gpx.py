"""Numbers from a GPX file for on-screen cards: the height and the distance walked, at a
named waypoint or at the moment a shot was filmed.

Pure Python (no third-party packages). Distances are great-circle metres along the track
points in file order.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from bisect import bisect_left
from datetime import datetime, timedelta
from pathlib import Path

R_EARTH = 6371008.8
TIME_SLACK = timedelta(minutes=2)   # a shot this close outside the recorded track still counts
SPARSE = 40.0                       # m; mean point spacing above this = a drawn track, distances approximate


def _ns(tag: str) -> str:
    return tag.split("}", 1)[0] + "}" if tag.startswith("{") else ""


def _time(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        t = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else None          # a time without a zone can't be matched to footage


def parse(path: str | Path) -> dict:
    """{'name', 'waypoints': [{name, lat, lon, ele, desc}], 'track': [{lat, lon, ele, time}]}."""
    root = ET.parse(path).getroot()
    ns = _ns(root.tag)

    def pt(e):
        ele = e.findtext(f"{ns}ele")
        return {"lat": float(e.get("lat")), "lon": float(e.get("lon")),
                "ele": float(ele) if ele not in (None, "") else None, "time": _time(e.findtext(f"{ns}time"))}
    wpts = [{**pt(w), "name": (w.findtext(f"{ns}name") or "").strip(), "desc": (w.findtext(f"{ns}desc") or "").strip()}
            for w in root.findall(f"{ns}wpt")]
    track = [pt(p) for p in root.iter(f"{ns}trkpt")] or [pt(p) for p in root.iter(f"{ns}rtept")]
    name = root.findtext(f"{ns}metadata/{ns}name") or root.findtext(f"{ns}trk/{ns}name") or ""
    return {"name": name.strip(), "waypoints": wpts, "track": track}


def haversine(a: dict, b: dict) -> float:
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH * math.asin(min(1.0, math.sqrt(h)))


def along(track: list[dict]) -> list[float]:
    """Cumulative metres from the first track point."""
    out = [0.0]
    for a, b in zip(track, track[1:]):
        out.append(out[-1] + haversine(a, b))
    return out


def sparse(track: list[dict]) -> float | None:
    """Mean metres between points when the track looks drawn rather than recorded, else None."""
    if len(track) < 2:
        return None
    gap = along(track)[-1] / (len(track) - 1)
    return gap if gap > SPARSE else None


def nearest(track: list[dict], dists: list[float], lat: float, lon: float) -> tuple[float, float]:
    """(metres along the track, metres off it) of the track point closest to lat/lon."""
    best = min(range(len(track)), key=lambda i: haversine(track[i], {"lat": lat, "lon": lon}))
    return dists[best], haversine(track[best], {"lat": lat, "lon": lon})


def timed(track: list[dict]) -> bool:
    """Every point has a time and the times never go back."""
    ts = [p["time"] for p in track]
    return len(ts) > 1 and all(ts) and all(a <= b for a, b in zip(ts, ts[1:]))


def at_time(track: list[dict], dists: list[float], t: datetime) -> dict | None:
    """Height and distance walked at moment t (linear between points), or None when t is
    outside the recording (more than TIME_SLACK before its start or after its end)."""
    if not timed(track):
        return None
    ts = [p["time"] for p in track]
    if t < ts[0] - TIME_SLACK or t > ts[-1] + TIME_SLACK:
        return None
    t = min(max(t, ts[0]), ts[-1])
    i = bisect_left(ts, t)
    if i == 0:
        return {"ele": track[0]["ele"], "dist": 0.0}
    a, b = track[i - 1], track[i]
    span = (ts[i] - ts[i - 1]).total_seconds()
    f = (t - ts[i - 1]).total_seconds() / span if span > 0 else 1.0
    ele = None if a["ele"] is None or b["ele"] is None else a["ele"] + f * (b["ele"] - a["ele"])
    return {"ele": ele, "dist": dists[i - 1] + f * (dists[i] - dists[i - 1])}
