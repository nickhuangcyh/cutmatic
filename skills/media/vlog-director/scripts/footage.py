"""Load everything the perception skills wrote into one in-memory view for the director.

Short ids: camera file names are long (DJI_20261128114925_0655_D), so the catalog and
cut.json use `DJI_0655:s001` (shot) and `DJI_0655:s0003` (sentence). `Footage.resolve`
maps either form back to the full id. When two clips share a short name (two cameras
both at file 0655), those clips keep their full id everywhere.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit.assets import load_assets  # noqa: E402
from editkit.jsonio import read_json  # noqa: E402
from editkit.paths import Workspace, short_id  # noqa: E402


def _load(path: Path) -> dict | None:
    try:
        return read_json(path) if path.exists() else None
    except (OSError, json.JSONDecodeError):
        return None


def parse_time(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)



def local_tz(project: dict):
    """project.json `timezone` like "+08:00", else this machine's zone."""
    tz = (project or {}).get("timezone")
    if isinstance(tz, str) and len(tz) == 6 and tz[0] in "+-":
        h, m = int(tz[1:3]), int(tz[4:6])
        sign = 1 if tz[0] == "+" else -1
        return timezone(sign * timedelta(hours=h, minutes=m))
    return datetime.now().astimezone().tzinfo


def gps_km(a: dict | None, b: dict | None) -> float | None:
    if not a or not b or "lat" not in a or "lat" not in b:
        return None
    r = 6371.0
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(h)))


class Footage:
    def __init__(self, root: str | None = None):
        self.ws = Workspace(root)
        if not self.ws.media_index.exists():
            raise SystemExit("No .edit/media/index.json — run video-ingest first.")
        self.project = _load(self.ws.project) or {}
        self.tz = local_tz(self.project)
        self.media = {m["id"]: m for m in read_json(self.ws.media_index)["media"]}
        # generated clips (route maps …): cut in like footage, but no shots, speech or clock
        self.assets = {a["id"]: a for a in load_assets(self.ws) if a["id"] not in self.media}
        self.playable = {**self.media, **self.assets}
        self.scenes, self.quality, self.describe, self.transcript = {}, {}, {}, {}
        self.shots: dict[str, dict] = {}       # shot id -> scenes shot + media
        self.sentences: dict[str, dict] = {}   # transcript segment id -> segment + media
        self.words: dict[str, list[dict]] = {}  # media -> all words, source order
        for mid in self.media:
            a = self.ws.analysis(mid)
            sc = _load(a / "scenes.json")
            if sc:
                self.scenes[mid] = sc
                for s in sc["shots"]:
                    self.shots[s["id"]] = {**s, "media": mid}
            q = _load(a / "quality.json")
            if q:
                self.quality.update({s["shot"]: s for s in q.get("shots", [])})
            d = _load(a / "describe.json")
            if d:
                self.describe.update({s["shot"]: s for s in d.get("shots", [])})
            t = _load(a / "transcript.json")
            if t:
                self.transcript[mid] = t
                ws_ = []
                for seg in t.get("segments", []):
                    self.sentences[seg["id"]] = {**seg, "media": mid}
                    ws_ += seg.get("words", [])
                self.words[mid] = sorted(ws_, key=lambda w: w["start"])
        # short names, unless ambiguous
        counts: dict[str, int] = {}
        for mid in self.media:
            counts[short_id(mid)] = counts.get(short_id(mid), 0) + 1
        self.short = {mid: (short_id(mid) if counts[short_id(mid)] == 1 else mid) for mid in self.media}
        self.long = {v: k for k, v in self.short.items()}

    # ---------------------------------------------------------------- ids
    def sid(self, full: str) -> str:
        """Full shot/sentence/media id -> short form."""
        media, _, rest = full.rpartition(":")
        if not media:
            return self.short.get(full, full)
        return f"{self.short.get(media, media)}:{rest}"

    def resolve(self, ref: str) -> str:
        """Short or full id -> full id (unchanged if unknown)."""
        media, _, rest = ref.rpartition(":")
        if not media:
            return self.long.get(ref, ref)
        return f"{self.long.get(media, media)}:{rest}"

    # ---------------------------------------------------------------- time
    def clip_time(self, mid: str) -> datetime | None:
        m = self.media[mid]
        if m.get("creation_time_source") == "mtime":
            return None
        return parse_time(m.get("creation_time"))

    def abs_time(self, mid: str, t: float = 0.0) -> float | None:
        ct = self.clip_time(mid)
        return ct.timestamp() + t if ct else None

    def clock(self, mid: str, t: float = 0.0) -> str:
        ct = self.clip_time(mid)
        return (ct + timedelta(seconds=t)).astimezone(self.tz).strftime("%H:%M") if ct else "--:--"

    # ---------------------------------------------------------------- content
    def usable(self, shot_id: str) -> bool:
        q = self.quality.get(shot_id)
        return True if q is None else bool(q.get("usable", True))

    def sentences_in(self, mid: str, start: float, end: float) -> list[dict]:
        """Sentences that *start* inside [start, end) of a media file."""
        t = self.transcript.get(mid)
        if not t:
            return []
        return [self.sentences[s["id"]] for s in t.get("segments", []) if start <= s["start"] < end]

    def speech_seconds(self) -> float:
        return sum(s["end"] - s["start"] for s in self.sentences.values())
