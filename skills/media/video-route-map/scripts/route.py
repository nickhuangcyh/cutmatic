# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "pillow>=10.4", "moderngl>=5.10", "jsonschema>=4.22"]
# ///
"""Animated 3D route maps from a GPX file: one short clip per leg (and an overview).

    uv run scripts/route.py prepare --gpx recorded.gpx [--distance 11.9] [--waypoint "指南宮=10:36:30" "貓空站=DJI_0926"]
    uv run scripts/route.py plan --gpx route.gpx [--legs "二子坪,大屯山西峰,…"] [--stops "二子坪,…"] [--climb 164 184] [--title T] [--root DIR]
    uv run scripts/route.py still route-02 [--t 2.5] [--root DIR]
    uv run scripts/route.py render [--only route-01 …] [--leg-len 5] [--overview-len 6] [--no-overview]

`prepare` (optional) writes a copy of a recorded GPX to `.edit/route/`: smoothed until its
length matches the hiking app's (GPS noise makes a raw track longer), with named waypoints
where the user was at a clock time or when a clip was filmed. Use the copy for the maps and
the place cards, so both show the same numbers. `plan` reads the GPX, fetches open elevation data for the area (cached), checks the GPX
against the terrain (waypoints off their summit, a drawn-not-recorded track, times that
don't match the footage), and writes `.edit/assets/route/plan.json` with each leg's
distance and climb. `still` renders single frames to check the look. `render` makes
`.edit/assets/route/route-NN.mp4` at the timeline's size and frame rate and registers
them in `.edit/assets/index.json`, so vlog-director can cut them in (`{"asset": "route-01"}`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import gpx  # noqa: E402
import numpy as np  # noqa: E402
import overlay as ov  # noqa: E402
import terrain as tr  # noqa: E402
from editkit import assets, ffmpeg, fonts  # noqa: E402
from editkit.jsonio import read_json  # noqa: E402
from editkit.paths import Workspace, short_id  # noqa: E402
from PIL import Image  # noqa: E402

RENDER_VERSION = 1
GENERATOR = "video-route-map"
MARGIN_M = 3000          # terrain around the route, m (fades into haze at the edges)
FOV = 32.0
WARN_OFF_TRACK = 150     # m between a waypoint and the track
WARN_ELEV = 40           # m between a waypoint's stated height and the ground under it
SNAP_RADIUS = 600        # m: how far a slipped summit waypoint may be from the track's high point
SNAP_ELEV = 30           # m: that high point must match the stated height this closely
NEAR_TRACK = timedelta(minutes=30)     # clips filmed this close to the recording belong to it
SNAP_WINDOW = 100        # m along the track: the high point is the highest within ± this


SECTION = re.compile(r"第\s*[0-9０-９一二三四五六七八九十]+\s*段|\b(section|stage|leg)\s*\d+", re.I)


# ---------------------------------------------------------------------- model

def short_title(name: str) -> str:
    return re.sub(r"[（(].*?[）)]", "", name).strip() or name.strip()


def leg_pairs(wps: list[dict], stops: list[str] | None) -> list[tuple[int, int]]:
    """Which waypoints each leg joins: neighbours, or neighbouring `stops` (the others stay labels)."""
    if not stops:
        return [(k, k + 1) for k in range(len(wps) - 1)]
    names = [w["name"] for w in wps]
    missing = [n for n in stops if n not in names]
    if missing:
        raise SystemExit(f"--stops not among the waypoints: {', '.join(missing)} (have: {', '.join(names)})")
    at = [names.index(n) for n in stops]
    if len(at) < 2 or any(b <= a for a, b in zip(at, at[1:])):
        raise SystemExit("--stops needs at least two waypoints, in walking order")
    return list(zip(at, at[1:]))


def above_water(elev: list[float], stated: list[float | None]) -> list[float]:
    """The profile without dips below sea level, unless the GPX itself has a place down there. Under a
    river bridge the elevation grid reads the river bed: a riverside ride showed 海拔 -13 m."""
    if any(e is not None and e < 0 for e in stated):
        return elev
    return [max(0.0, e) for e in elev]


def build_model(ws: Workspace, gpx_path: Path, leg_names: list[str] | None, snap: bool = True,
                stops: list[str] | None = None, app_climb: list[int] | None = None) -> dict:
    g = gpx.parse(gpx_path)
    if len(g["track"]) < 2:
        raise SystemExit(f"{gpx_path}: no track points (<trkpt>) — export the recorded track, not only waypoints.")
    wps = g["waypoints"]
    if leg_names:
        by = {w["name"]: w for w in wps}
        missing = [n for n in leg_names if n not in by]
        if missing:
            raise SystemExit(f"waypoints not in the GPX: {', '.join(missing)} (it has: {', '.join(by)})")
        wps = [by[n] for n in leg_names]
    if len(wps) < 2:
        raise SystemExit("need at least two waypoints (<wpt> with <name>) to make legs — add them in the GPX "
                         "or pass --legs with names that are in it.")
    fr = gpx.frame_for(g["track"])
    raw = [fr.xy(p["lat"], p["lon"]) for p in g["track"]]
    path = gpx.smooth_path(raw)
    dist = gpx.cumulative(path)
    xs, ys = [p[0] for p in path], [p[1] for p in path]
    T = tr.load(fr, (min(xs) - MARGIN_M, max(xs) + MARGIN_M, min(ys) - MARGIN_M, max(ys) + MARGIN_M),
                ws.edit / "cache" / "terrain")
    dem = [float(v) for v in T.sample(np.array(xs), np.array(ys))]
    marks = [fr.xy(w["lat"], w["lon"]) for w in wps]
    moved = {}
    if snap:
        for k, w in enumerate(wps):
            i = summit_on_track(path, dem, marks[k], w["ele"], float(T.sample(*marks[k])))
            if i is not None:
                moved[k] = (marks[k], float(T.sample(*marks[k])))
                marks[k] = path[i]
    near = gpx.nearest_in_order(path, marks)
    elev = above_water(gpx.corrected_profile(dist, dem, [(i, w["ele"]) for (i, _), w in zip(near, wps)]),
                       [w["ele"] for w in wps] + [p["ele"] for p in g["track"]])
    warnings = []
    wp_out = []
    for k, (w, (i, off), (mx, my)) in enumerate(zip(wps, near, marks)):
        ground = float(T.sample(mx, my))
        extra = {}
        if k in moved:
            (ox, oy), oground = moved[k]
            d = math.dist((ox, oy), (mx, my))
            warnings.append(f"{w['name']}: the GPX puts it on a slope {d:.0f} m away (ground {oground:.0f} m, "
                            f"stated {w['ele']:.0f} m); moved it to the track's high point at "
                            f"{ov.fmt_km(dist[i])} ({ground:.0f} m) — pass --no-snap to keep the GPX position")
            lat, lon = fr.latlon(mx, my)
            extra = {"moved_from": {"lat": w["lat"], "lon": w["lon"], "distance": round(d, 1)}}
            w = {**w, "lat": round(lat, 6), "lon": round(lon, 6)}
        if off > WARN_OFF_TRACK:
            warnings.append(f"{w['name']}: {off:.0f} m from the track — is it the right point?")
        if w["ele"] is not None and abs(w["ele"] - ground) > WARN_ELEV:
            hi, hd = highest_near(T, mx, my, 600)
            warnings.append(f"{w['name']}: stated {w['ele']:.0f} m but the ground there is {ground:.0f} m "
                            f"(highest point within 600 m: {hi:.0f} m, {hd:.0f} m away) — the waypoint may be misplaced")
        wp_out.append({"name": w["name"], "lat": w["lat"], "lon": w["lon"], "ele": w["ele"],
                       "ground": round(ground, 1), "index": i, "dist": round(dist[i], 1), "off_track": round(off, 1),
                       **extra})
    warnings += track_warnings(g, raw, ws)
    legs = []
    for k, (ia, ib) in enumerate(leg_pairs(wp_out, stops)):
        a, b = wp_out[ia], wp_out[ib]
        if b["index"] <= a["index"]:
            raise SystemExit(f"{b['name']} comes before {a['name']} along the track — check the --legs order.")
        up, down = gpx.climb(elev[a["index"]:b["index"] + 1])
        legs.append({"id": f"route-{k + 1:02d}", "from": a["name"], "to": b["name"], "i0": a["index"],
                     "i1": b["index"], "distance": round(dist[b["index"]] - dist[a["index"]], 1),
                     "up": round(up), "down": round(down)})
    up, down = app_climb or gpx.climb(elev)
    return {"version": 1, "gpx": str(gpx_path.resolve()), "gpx_sha": sha(gpx_path.read_bytes()),
            "title": short_title(g["name"]) if g["name"] else "", "legs_from": [w["name"] for w in wps], "snap": snap,
            **({"stops": stops} if stops else {}), **({"app_climb": list(app_climb)} if app_climb else {}),
            "distance": round(dist[-1], 1), "up": round(up), "down": round(down),
            "waypoints": wp_out, "legs": legs, "warnings": warnings,
            "_runtime": {"frame": fr, "path": path, "dist": dist, "elev": elev, "terrain": T}}


def summit_on_track(path: list, dem: list[float], mark: tuple[float, float], ele: float | None,
                    ground: float) -> int | None:
    """Where a summit waypoint that slipped off its summit belongs, or None.

    Only for a waypoint that claims to be well above the ground under it (it sits on a
    slope below its summit) when the track, within SNAP_RADIUS, passes a local high point
    whose height matches the stated one. Anything less certain is left alone and warned."""
    if ele is None or ele - ground <= WARN_ELEV:
        return None
    h = np.asarray(dem)
    P = np.asarray(path)
    near = np.hypot(P[:, 0] - mark[0], P[:, 1] - mark[1]) <= SNAP_RADIUS
    w = max(1, int(SNAP_WINDOW / 5))            # smooth_path's 5 m step
    best = None
    for i in np.flatnonzero(near & (np.abs(h - ele) <= SNAP_ELEV)):
        if h[i] >= h[max(0, i - w):i + w + 1].max():
            d = math.dist(path[i], mark)
            if best is None or d < best[0]:
                best = (d, int(i))
    return best[1] if best else None


def highest_near(T, x: float, y: float, radius: float) -> tuple[float, float]:
    rows, cols = T.h.shape
    r0, c0 = int((T.y0 - y) / T.dy), int((x - T.x0) / T.dx)
    k = int(radius / T.dx)
    win = T.h[max(0, r0 - k):min(rows, r0 + k), max(0, c0 - k):min(cols, c0 + k)]
    i = np.unravel_index(int(win.argmax()), win.shape)
    px = T.x0 + (max(0, c0 - k) + i[1]) * T.dx
    py = T.y0 - (max(0, r0 - k) + i[0]) * T.dy
    return float(win.max()), math.dist((x, y), (px, py))


def track_warnings(g: dict, raw: list, ws: Workspace) -> list[str]:
    out = []
    seg = [math.dist(a, b) for a, b in zip(raw, raw[1:])]
    if seg and len(seg) >= 10:
        med = sorted(seg)[len(seg) // 2]
        straight = 0
        for a, b, c in zip(raw, raw[1:], raw[2:]):
            h1 = math.atan2(b[1] - a[1], b[0] - a[0])
            h2 = math.atan2(c[1] - b[1], c[0] - b[0])
            straight += abs((h2 - h1 + math.pi) % (2 * math.pi) - math.pi) < math.radians(2)
        if med > 30 and straight / len(seg) > 0.1:
            out.append(f"the track looks drawn rather than recorded ({len(raw)} points every ~{med:.0f} m, "
                       f"{straight} dead-straight stretches): the line and distances are approximate")
    times = [p["time"] for p in g["track"] if p["time"]]
    clips = filming_times(ws)
    if times and clips:
        t0, t1 = min(times), max(times)
        during = sum(t0 - NEAR_TRACK <= c <= t1 + NEAR_TRACK for c in clips)
        if during < len(clips) / 2:
            out.append(f"only {during} of {len(clips)} clips were filmed during the GPX's times "
                       f"({t0.astimezone():%Y-%m-%d %H:%M}–{t1.astimezone():%H:%M}) — probably not this walk's recording")
    return out


def filming_times(ws: Workspace) -> list[datetime]:
    """When each clip was filmed. Counted clip by clip, so a voiceover recorded the next day or a shot
    borrowed from another trip doesn't stretch the filming over days; voiceover files are left out."""
    if not ws.media_index.exists():
        return []
    ts = []
    for m in read_json(ws.media_index)["media"]:
        if m.get("creation_time_source") == "mtime" or Path(m.get("path", "")).parts[:1] == ("voiceover",):
            continue
        try:
            t = datetime.fromisoformat(m.get("creation_time") or "")
        except ValueError:
            continue
        ts.append(t if t.tzinfo else t.astimezone())
    return ts


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


# ---------------------------------------------------------------------- animation

class Clip:
    """One animation: an overview of the whole route or one leg."""

    def __init__(self, model: dict, leg: dict | None, seconds: float, lang: str):
        rt = model["_runtime"]
        self.model, self.leg, self.T = model, leg, seconds
        self.path = np.asarray(rt["path"])
        self.dist = np.asarray(rt["dist"])
        self.elev = np.asarray(rt["elev"])
        self.i0 = leg["i0"] if leg else 0
        self.i1 = leg["i1"] if leg else len(self.path) - 1
        self.lang = lang
        t = ov.TEXT["zh" if lang.startswith("zh") else "en"]
        n = len(model["legs"])
        if leg:
            k = int(leg["id"].split("-")[1])
            # 「台北大縱走第八段 · 第 1 段」 reads as two sections: the trail's own number stands alone
            count = "" if SECTION.search(model["title"] or "") else t["leg"].format(i=k, n=n)
            self.card = {"line1": " · ".join(x for x in (model["title"], count) if x),
                         "title": f"{leg['from']} → {leg['to']}",
                         # with the app's total climb on the overview, computed climbs would not add up to it
                         "stats": ov.fmt_km(leg["distance"]) + ("" if model.get("app_climb") else
                                  f"  ·  {t['up']} {ov.fmt_m(leg['up'])}  ·  {t['down']} {ov.fmt_m(leg['down'])}")}
        else:
            first, last = model["waypoints"][0]["name"], model["waypoints"][-1]["name"]
            self.card = {"line1": model["title"] or f"{first} → {last}",
                         "title": f"{first} → {last}",
                         "stats": f"{ov.fmt_km(model['distance'])}  ·  {t['up']} {ov.fmt_m(model['up'])}  ·  "
                                  f"{t['down']} {ov.fmt_m(model['down'])}"}

    # timing ------------------------------------------------------------
    def progress(self, t: float) -> float:
        start, end = (0.35, self.T - 1.15) if self.leg else (0.45, self.T - 1.0)
        return ov.ease((t - start) / max(end - start, 0.1))

    def head_index(self, p: float) -> float:
        return self.i0 + (self.i1 - self.i0) * p

    def at_index(self, arr: np.ndarray, fi: float):
        i = int(math.floor(fi))
        j = min(i + 1, len(arr) - 1)
        w = fi - i
        return arr[i] * (1 - w) + arr[j] * w

    # camera ------------------------------------------------------------
    def camera(self, R, t: float):
        import scene3d as S
        u = t / self.T
        q = self.path[self.i0:self.i1 + 1]
        lo, hi = q.min(axis=0), q.max(axis=0)
        center = (lo + hi) / 2
        extent = max(hi[0] - lo[0], hi[1] - lo[1], 700.0)
        d = q[-1] - q[0]
        if np.linalg.norm(d) < 50:
            d = np.array([1.0, 0.0])
        d = d / np.linalg.norm(d)
        f = np.array([-d[1], d[0]])
        ang = math.radians(-8 + 16 * u)
        f = np.array([f[0] * math.cos(ang) - f[1] * math.sin(ang), f[0] * math.sin(ang) + f[1] * math.cos(ang)])
        head = self.at_index(self.path, self.head_index(self.progress(t)))
        follow = 0.22 if self.leg else 0.0
        txy = center * (1 - follow) + head * follow
        tz = float(np.median(R.terrain.sample(q[:, 0], q[:, 1]))) * S.VE
        dist = extent * (2.7 if self.leg else 2.15) * (1.05 - 0.09 * ov.ease(u))
        pitch = math.radians(44 if self.leg else 52) - math.radians(4) * ov.ease(u)
        eye = np.r_[txy - f * dist * math.cos(pitch), tz + dist * math.sin(pitch)]
        cam = S.Camera(eye, np.r_[txy, tz], FOV, R.w / R.h, 30.0, dist * 8)
        fwd = np.r_[f, 0.0]
        right = np.cross(fwd, [0, 0, 1.0])
        sun = fwd * 0.55 - right * 0.65 + np.array([0, 0, 0.9])
        return cam, sun / np.linalg.norm(sun), dist * 2.6

    # one frame ---------------------------------------------------------
    def frame(self, R, hud: ov.Overlay, t: float, vig) -> np.ndarray:
        s = R.h / 1080
        cam, sun, fog = self.camera(R, t)
        p = self.progress(t)
        hi = self.head_index(p)
        P = R.ground(self.path)
        n = len(P)
        k = int(math.floor(hi))
        head = R.ground(self.at_index(self.path, hi)[None, :])[0]
        cur = np.vstack([P[self.i0:k + 1], head[None, :]])
        accent = np.array([*(c / 255 for c in ov.ACCENT), 1.0])
        light = np.array([*(c / 255 for c in ov.ACCENT_LIGHT), 1.0])
        layers = [
            {"verts": R.strip(cam, P, 3 * s, np.tile([1, 1, 1, 0.26], (n, 1)))},
            {"verts": R.strip(cam, P, 3 * s, np.tile([1, 1, 1, 0.10], (n, 1))), "hidden": True},
        ]
        if self.i0 > 0:
            past = P[:self.i0 + 1]
            layers.append({"verts": R.strip(cam, past, 4 * s, np.tile(light * [1, 1, 1, 0.8], (len(past), 1)))})
        if len(cur) >= 2:
            m = len(cur)
            layers += [
                {"verts": R.strip(cam, cur, 18 * s, np.tile(accent * [1, 1, 1, 0.20], (m, 1))), "additive": True},
                {"verts": R.strip(cam, cur, 6 * s, np.tile(accent, (m, 1)))},
                {"verts": R.strip(cam, cur, 6 * s, np.tile(accent * [1, 1, 1, 0.35], (m, 1))), "hidden": True},
            ]
        arrive = max(0.0, (t - (self.T - 1.15)) / 0.7) if self.leg else 0.0
        if 0 < arrive < 1:
            layers.append({"verts": R.disc(cam, head, (14 + 70 * arrive) * s, (*accent[:3], 0.45 * (1 - arrive))),
                           "additive": True})
        layers += [{"verts": R.disc(cam, head, 20 * s, (*accent[:3], 0.35)), "additive": True},
                   {"verts": R.disc(cam, head, 7.5 * s, (1, 1, 1, 1))}]
        img = R.frame(cam, sun, fog, layers)

        # overlay state
        labels = []
        wps = self.model["waypoints"]
        gp = R.ground(np.array([[*gpx_xy(self.model, w)] for w in wps]), lift=0.0)
        px, _, front = cam.project(gp, R.w, R.h)
        for w, (x, y), ok in zip(wps, px, front):
            if not ok or not (-0.1 * R.w < x < 1.1 * R.w and -0.1 * R.h < y < 1.1 * R.h):
                continue
            is_end = self.leg and w["name"] == self.leg["to"]
            is_start = self.leg and w["name"] == self.leg["from"]
            if self.leg:
                alpha = 1.0 if (is_end or is_start) else 0.5
            else:   # overview: each label appears when the line reaches it
                reach = (w["index"] - self.i0) / max(self.i1 - self.i0, 1)
                alpha = ov.ease((p - reach) / 0.06 + 1) if p > reach - 0.06 else 0.0
            pulse = math.sin(math.pi * min(arrive, 1.0)) if (is_end and arrive > 0) else 0.0
            elev = ov.fmt_m(w["ele"]) if w["ele"] is not None else ""
            labels.append({"x": float(x), "y": float(y), "name": w["name"], "elev": elev, "alpha": alpha,
                           "emphasis": bool(is_end), "pulse": pulse})
        labels.sort(key=lambda lab: (lab["emphasis"], lab["alpha"]))
        ca = ov.ease(t / 0.45)
        st = {"card": {**self.card, "alpha": ca, "dx": (1 - ca) * -28 * s},
              "progress": {"d_head": float(self.at_index(self.dist, hi)), "d_leg0": float(self.dist[self.i0])},
              "head_elev": float(self.at_index(self.elev, hi)), "labels": labels}
        return ov.composite(img, hud.draw(st), vig)


def gpx_xy(model: dict, w: dict) -> tuple[float, float]:
    return model["_runtime"]["frame"].xy(w["lat"], w["lon"])


def overlay_route(model: dict) -> dict:
    rt = model["_runtime"]
    e = rt["elev"]
    lo, hi = min(e), max(e)
    pad = max(20.0, (hi - lo) * 0.12)
    return {"dist": rt["dist"][::4] + [rt["dist"][-1]], "elev": e[::4] + [e[-1]], "elev_range": (lo - pad, hi + pad),
            "waypoints": [{"name": w["name"], "dist": w["dist"]} for w in model["waypoints"]]}


# ---------------------------------------------------------------------- output settings

def output_settings(ws: Workspace, size: str | None, fps: float | None) -> tuple[int, int, float]:
    st = {}
    if ws.timeline.exists():
        st = read_json(ws.timeline).get("settings", {})
    elif ws.project.exists():
        st = read_json(ws.project).get("output") or {}
    w, h = st.get("width", 1920), st.get("height", 1080)
    if size:
        w, h = (int(v) for v in size.lower().split("x"))
    return int(w), int(h), float(fps or st.get("fps") or 30.0)


def fps_arg(fps: float) -> str:
    for num, den in ((24000, 1001), (30000, 1001), (60000, 1001)):
        if abs(fps - num / den) < 0.01:
            return f"{num}/{den}"
    return f"{fps:g}"


def project_lang(ws: Workspace) -> str:
    return (read_json(ws.project).get("language") if ws.project.exists() else None) or "zh"


# ---------------------------------------------------------------------- commands

def plan_path(ws: Workspace) -> Path:
    return ws.assets_dir / "route" / "plan.json"


def save_plan(ws: Workspace, model: dict) -> None:
    plan_path(ws).parent.mkdir(parents=True, exist_ok=True)
    out = {k: v for k, v in model.items() if not k.startswith("_")}
    plan_path(ws).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


def load_model(ws: Workspace) -> dict:
    if not plan_path(ws).exists():
        raise SystemExit("No route plan yet — run: route.py plan --gpx <file>")
    plan = json.loads(plan_path(ws).read_text(encoding="utf-8"))
    g = Path(plan["gpx"])
    if not g.exists():
        raise SystemExit(f"the GPX {g} is gone — run plan again with its new path")
    if sha(g.read_bytes()) != plan["gpx_sha"]:
        print("the GPX changed since plan — re-planning", file=sys.stderr)
    model = build_model(ws, g, plan.get("legs_from"), snap=plan.get("snap", True),
                        stops=plan.get("stops"), app_climb=plan.get("app_climb"))
    model["title"] = plan.get("title", model["title"])
    return model


def parse_zone(ws: Workspace):
    """project.json `timezone` like "+08:00", else this machine's zone."""
    project = read_json(ws.project) if ws.project.exists() else {}
    if re.fullmatch(r"[+-]\d{2}:\d{2}", str(project.get("timezone", ""))):
        return datetime.fromisoformat(f"2000-01-01T00:00:00{project['timezone']}").tzinfo
    return datetime.now().astimezone().tzinfo


def parse_when(ws: Workspace, text: str, track: list[dict]) -> datetime:
    """"10:36[:30]" on the day of the track, an ISO date-time with a zone, or a clip id (when it was filmed)."""
    index = read_json(ws.media_index)["media"] if ws.media_index.exists() else []
    if m := re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", text):
        first = next((p["time"] for p in track if p["time"]), None)
        if first is None:
            raise SystemExit("the GPX has no times — a waypoint can't be placed by clock time or clip")
        if int(m[1]) > 23 or int(m[2]) > 59 or int(m[3] or 0) > 59:
            raise SystemExit(f"{text}: not a time of day")
        return first.astimezone(parse_zone(ws)).replace(hour=int(m[1]), minute=int(m[2]), second=int(m[3] or 0), microsecond=0)
    hits = [c for c in index if text in (c["id"], short_id(c["id"]))]
    if len(hits) == 1:
        if not hits[0].get("creation_time") or hits[0].get("creation_time_source") == "mtime":
            raise SystemExit(f"{text}: the clip has no recording time — give the clock time instead")
        return datetime.fromisoformat(hits[0]["creation_time"])
    try:
        t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        t = None
    if t is None or t.tzinfo is None:
        raise SystemExit(f"{text}: give HH:MM[:SS], a date-time with a zone, or one clip id"
                         + (f" ({len(hits)} clips match)" if hits else ""))
    return t


def cmd_prepare(args, ws: Workspace) -> int:
    src = Path(args.gpx).expanduser()
    g = gpx.parse(src)
    track = g["track"]
    if len(track) < 2:
        raise SystemExit(f"{src}: no track points")
    raw = [(p["lat"], p["lon"]) for p in track]
    pts, k = raw, 0
    if args.distance:
        pts, k = gpx.smooth_to(raw, args.distance * 1000)
    add = []
    for spec in args.waypoint or []:
        name, _, when = spec.rpartition("=")
        if not name.strip():
            raise SystemExit(f"{spec}: write NAME=TIME or NAME=CLIP")
        i = {"start": 0, "end": len(track) - 1}.get(when.strip())
        if i is None:
            t = parse_when(ws, when.strip(), track)
            i = gpx.index_at(track, t)
            if i is None:
                raise SystemExit(f"{name}: {when} is outside the recorded track ({track[0]['time']} – {track[-1]['time']}), "
                                 "or the track has no times")
        add.append((name.strip(), i))
    out = Path(args.out).expanduser() if args.out else ws.edit / "route" / f"{src.stem}-prepared.gpx"
    if out.resolve() == src.resolve():
        raise SystemExit("--out is the recorded GPX itself — write the copy somewhere else")
    out.parent.mkdir(parents=True, exist_ok=True)
    gpx.write_prepared(src, out, pts, sorted(add, key=lambda x: x[1]))
    d0, d1 = gpx.length(raw), gpx.length(pts)
    print(f"track {ov.fmt_km(d0)} as recorded" + (f" → {ov.fmt_km(d1)} (mean of {2 * k + 1} points)" if k else ""))
    if args.distance and abs(d1 - args.distance * 1000) > 0.03 * args.distance * 1000:
        print(f"  warning: that is not {args.distance:g} km — " + (
            "the app's distance is longer than the track: is it the same recording?" if d0 < args.distance * 1000 else
            "smoothing this far is no longer GPS noise: was the recording paused or trimmed in the app?"))
    dist = gpx.cumulative([gpx.Frame(*pts[0]).xy(*p) for p in pts])
    for name, i in sorted(add, key=lambda x: x[1]):
        t = track[i]["time"]
        print(f"  {name}: {ov.fmt_km(dist[i])}" + (f", {track[i]['ele']:.0f} m" if track[i]["ele"] is not None else "")
              + (f", {t.astimezone(parse_zone(ws)):%H:%M:%S}" if t and t.tzinfo else ""))
    if g["waypoints"] and add:
        print("  the GPX's own waypoints come first in the file: give plan --legs the names in walking order")
    print(f"→ {out}. Next: route.py plan --gpx with this file (and use it for the place cards).")
    return 0


def cmd_plan(args, ws: Workspace) -> int:
    model = build_model(ws, Path(args.gpx).expanduser(),
                        [n.strip() for n in args.legs.split(",")] if args.legs else None, snap=not args.no_snap,
                        stops=[n.strip() for n in args.stops.split(",")] if args.stops else None, app_climb=args.climb)
    if args.title is not None:
        model["title"] = args.title
    save_plan(ws, model)
    print(f"{model['title'] or '(no title)'}: {ov.fmt_km(model['distance'])}, up {model['up']} m, "
          f"down {model['down']} m, {len(model['legs'])} legs")
    for leg in model["legs"]:
        print(f"  {leg['id']}  {leg['from']} → {leg['to']}  {ov.fmt_km(leg['distance'])}"
              + ("" if model.get("app_climb") else f"  +{leg['up']} m / -{leg['down']} m"))
    for w in model["warnings"]:
        print(f"  warning: {w}")
    print(f"→ {plan_path(ws).relative_to(ws.root)}. Next: route.py still route-01 (check the look), then render.")
    return 0


def make_clips(model: dict, args, lang: str) -> list[tuple[str, Clip]]:
    clips = [] if args.no_overview else [("route-00", Clip(model, None, args.overview_len, lang))]
    clips += [(leg["id"], Clip(model, leg, args.leg_len, lang)) for leg in model["legs"]]
    if args.only:
        clips = [c for c in clips if c[0] in args.only]
        if not clips:
            raise SystemExit(f"no such clip: {', '.join(args.only)}")
    return clips


def cmd_still(args, ws: Workspace) -> int:
    import scene3d as S
    model = load_model(ws)
    w, h, _ = output_settings(ws, args.size or "1920x1080", None)
    args.only = [args.clip]
    clip = make_clips(model, args, project_lang(ws))[0][1]
    R = S.Renderer(model["_runtime"]["terrain"], w, h)
    hud = ov.Overlay(w, h, fonts.cjk_font() or fonts.any_font(), overlay_route(model), project_lang(ws))
    times = [float(x) for x in args.t.split(",")] if args.t else [0.6, clip.T * 0.5, clip.T - 0.3]
    out_dir = ws.assets_dir / "route" / "stills"
    out_dir.mkdir(parents=True, exist_ok=True)
    vig = ov.vignette_mask(w, h)
    for t in times:
        p = out_dir / f"{args.clip}_{t:.2f}.png"
        Image.fromarray(clip.frame(R, hud, t, vig)).save(p)
        print(p.relative_to(ws.root))
    return 0


def cmd_render(args, ws: Workspace) -> int:
    import scene3d as S
    model = load_model(ws)
    for wmsg in model["warnings"]:
        print(f"warning: {wmsg}", file=sys.stderr)
    w, h, fps = output_settings(ws, args.size, args.fps)
    lang = project_lang(ws)
    clips = make_clips(model, args, lang)
    R = S.Renderer(model["_runtime"]["terrain"], w, h)
    font = fonts.cjk_font() or fonts.any_font()
    hud = ov.Overlay(w, h, font, overlay_route(model), lang)
    vig = ov.vignette_mask(w, h)
    out_dir = ws.assets_dir / "route"
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = {a["id"]: a for a in assets.load_assets(ws) if a.get("generator") == GENERATOR}
    for cid, clip in clips:
        frames = round(clip.T * fps)
        out = out_dir / f"{cid}.mp4"
        tmp = out.with_suffix(".part.mp4")
        cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", fps_arg(fps), "-i", "-",
               "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-movflags", "+faststart", str(tmp)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(frames):
            proc.stdin.write(clip.frame(R, hud, i / fps, vig).tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            print(f"{cid}: encoding failed")
            return 1
        tmp.replace(out)
        leg = clip.leg
        title = (f"路線動畫：{leg['from']} → {leg['to']}（{ov.fmt_km(leg['distance'])}）" if leg else
                 f"路線總覽：{model['waypoints'][0]['name']} → {model['waypoints'][-1]['name']}"
                 f"（{ov.fmt_km(model['distance'])}）")
        entries[cid] = {"id": cid, "path": str(out.relative_to(ws.root)), "title": title,
                        "duration": round(frames / fps, 4), "fps": fps, "width": w, "height": h,
                        "display_width": w, "display_height": h, "audio": None,
                        "fingerprint": sha(f"{RENDER_VERSION}|{model['gpx_sha']}|{cid}|{w}x{h}|{fps}|{clip.T}|"
                                           f"{out.stat().st_size}".encode()),
                        "params": {"leg": leg or "overview", "seconds": clip.T}}
        print(f"{entries[cid]['path']}: {entries[cid]['duration']:.2f}s  {title}")
    assets.register(ws, GENERATOR, list(entries.values()))
    print(f"registered in {ws.assets_index.relative_to(ws.root)} — cut them in with "
          '{"asset": "route-01"} items (vlog-director).')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="a copy of a recorded GPX: the app's distance, waypoints by time or clip")
    p.add_argument("--gpx", required=True)
    p.add_argument("--distance", type=float, help="km the hiking app shows for this recording")
    p.add_argument("--waypoint", nargs="+", metavar="NAME=WHEN", help="WHEN: 10:36[:30], a clip id, start or end")
    p.add_argument("--out", help="default .edit/route/<name>-prepared.gpx")
    p = sub.add_parser("plan", help="read the GPX, check it, compute legs")
    p.add_argument("--gpx", required=True)
    p.add_argument("--legs", help="comma-separated waypoint names, in walking order (default: all, file order)")
    p.add_argument("--stops", help="comma-separated waypoints where a leg starts or ends; the others stay on the "
                                   "map as labels (default: every waypoint is a stop)")
    p.add_argument("--climb", nargs=2, type=int, metavar=("UP", "DOWN"),
                   help="total climb and descent in m as the hiking app shows them (GPS and terrain noise add up on a "
                        "flat route); leg cards then show the distance only")
    p.add_argument("--title", help="route name on the cards (default: the GPX name)")
    p.add_argument("--no-snap", action="store_true",
                   help="keep summit waypoints where the GPX puts them, even when they slipped off the summit")
    for name in ("still", "render"):
        q = sub.add_parser(name)
        if name == "still":
            q.add_argument("clip", help="route-00 (overview) or route-01 …")
            q.add_argument("--t", help="seconds, comma-separated (default: start, middle, end)")
        else:
            q.add_argument("--only", nargs="+")
            q.add_argument("--fps", type=float)
        q.add_argument("--size", help="WxH (default: the timeline's)")
        q.add_argument("--leg-len", type=float, default=5.0)
        q.add_argument("--overview-len", type=float, default=6.0)
        q.add_argument("--no-overview", action="store_true")
    args = ap.parse_args()
    ws = Workspace(args.root)
    if args.cmd == "prepare":
        return cmd_prepare(args, ws)
    if args.cmd == "plan":
        return cmd_plan(args, ws)
    if args.cmd == "still":
        args.no_overview = False
        return cmd_still(args, ws)
    return cmd_render(args, ws)


if __name__ == "__main__":
    sys.exit(main())
