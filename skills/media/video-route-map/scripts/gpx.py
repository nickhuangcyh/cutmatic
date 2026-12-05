"""Route geometry from a GPX file: waypoints, a smooth path, legs between waypoints, stats.

Pure Python (no third-party packages) so it is easy to test. Coordinates become local
metres (x east, y north) around the route's centre.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

R_EARTH = 6371008.8
STEP = 5.0          # m between resampled path points
CLIMB_HYST = 4.0    # m; elevation changes smaller than this don't count as climb


def _ns(tag: str) -> str:
    return tag.split("}", 1)[0] + "}" if tag.startswith("{") else ""


def _time(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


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


class Frame:
    """Equirectangular local metres around (lat0, lon0) — exact enough for a 20 km area."""

    def __init__(self, lat0: float, lon0: float):
        self.lat0, self.lon0 = lat0, lon0
        self.kx = math.radians(1) * R_EARTH * math.cos(math.radians(lat0))
        self.ky = math.radians(1) * R_EARTH

    def xy(self, lat: float, lon: float) -> tuple[float, float]:
        return (lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky

    def latlon(self, x: float, y: float) -> tuple[float, float]:
        return self.lat0 + y / self.ky, self.lon0 + x / self.kx


def frame_for(points: list[dict]) -> Frame:
    lats, lons = [p["lat"] for p in points], [p["lon"] for p in points]
    return Frame((min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2)


def _catmull(p0, p1, p2, p3, n):
    """Centripetal Catmull-Rom between p1 and p2, n samples (excluding p2)."""
    def tj(ti, a, b):
        return ti + max(math.dist(a, b), 1e-6) ** 0.5
    t0 = 0.0
    t1 = tj(t0, p0, p1)
    t2 = tj(t1, p1, p2)
    t3 = tj(t2, p2, p3)
    out = []
    for k in range(n):
        t = t1 + (t2 - t1) * k / n

        def lerp(a, b, ta, tb, t=t):
            w = (t - ta) / (tb - ta)
            return tuple(a[i] + (b[i] - a[i]) * w for i in range(len(a)))
        a1, a2, a3 = lerp(p0, p1, t0, t1), lerp(p1, p2, t1, t2), lerp(p2, p3, t2, t3)
        b1, b2 = lerp(a1, a2, t0, t2), lerp(a2, a3, t1, t3)
        out.append(lerp(b1, b2, t1, t2))
    return out


def smooth_path(xy: list[tuple[float, float]], step: float = STEP) -> list[tuple[float, float]]:
    """A smooth curve through the track points, resampled every `step` metres."""
    pts = [xy[0]] + [p for a, p in zip(xy, xy[1:]) if math.dist(a, p) > 0.5]
    if len(pts) < 2:
        return pts
    ext = [(2 * pts[0][0] - pts[1][0], 2 * pts[0][1] - pts[1][1]), *pts,
           (2 * pts[-1][0] - pts[-2][0], 2 * pts[-1][1] - pts[-2][1])]
    dense = []
    for i in range(1, len(ext) - 2):
        n = max(2, int(math.dist(ext[i], ext[i + 1]) / (step / 2)))
        dense += _catmull(ext[i - 1], ext[i], ext[i + 1], ext[i + 2], n)
    dense.append(pts[-1])
    # resample at equal arc length
    out, carry = [dense[0]], 0.0
    for a, b in zip(dense, dense[1:]):
        seg = math.dist(a, b)
        d = step - carry
        while d <= seg:
            w = d / seg
            out.append((a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w))
            d += step
        carry = seg - (d - step)
    if math.dist(out[-1], dense[-1]) > step * 0.3:
        out.append(dense[-1])
    return out


def cumulative(xy: list[tuple[float, float]]) -> list[float]:
    s = [0.0]
    for a, b in zip(xy, xy[1:]):
        s.append(s[-1] + math.dist(a, b))
    return s


def nearest_in_order(path: list[tuple[float, float]], marks: list[tuple[float, float]]) -> list[tuple[int, float]]:
    """Index of the path point nearest each mark, never going backwards (an out-and-back
    route passes some places twice). Returns (index, distance in m) per mark."""
    out, lo = [], 0
    for k, m in enumerate(marks):
        # leave room for the marks still to come
        hi = len(path) - (len(marks) - 1 - k)
        best = min(range(lo, max(lo + 1, hi)), key=lambda i: math.dist(path[i], m))
        out.append((best, math.dist(path[best], m)))
        lo = best
    return out


def climb(elev: list[float], hyst: float = CLIMB_HYST) -> tuple[float, float]:
    """Total ascent and descent, ignoring wiggles smaller than `hyst`."""
    up = down = 0.0
    ref = elev[0] if elev else 0.0
    for e in elev[1:]:
        if e - ref >= hyst:
            up += e - ref
            ref = e
        elif ref - e >= hyst:
            down += ref - e
            ref = e
    return up, down


def corrected_profile(dist: list[float], elev: list[float], anchors: list[tuple[int, float | None]]) -> list[float]:
    """Shift a terrain-sampled profile so it passes through the waypoints' stated heights
    (a summit post says 1076 m; a 30 m elevation grid says 1061 m). The correction is
    interpolated linearly between waypoints."""
    pts = [(dist[i], ele - elev[i]) for i, ele in anchors if ele is not None]
    if not pts:
        return list(elev)
    out = []
    for d, e in zip(dist, elev):
        if d <= pts[0][0]:
            c = pts[0][1]
        elif d >= pts[-1][0]:
            c = pts[-1][1]
        else:
            j = next(k for k in range(1, len(pts)) if pts[k][0] >= d)
            (d0, c0), (d1, c1) = pts[j - 1], pts[j]
            c = c0 + (c1 - c0) * ((d - d0) / (d1 - d0) if d1 > d0 else 0)
        out.append(e + c)
    return out
