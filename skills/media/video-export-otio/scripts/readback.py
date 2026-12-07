"""Read the written files back and compare them with the edit, clip by clip and frame by frame.

Each reader turns one format into the same flat list: (track kind, track number, enabled,
start frame, length, frame of the media used, media path, gain dB). export.py runs this
after writing, so a file that would land one clip on the wrong frame is never handed over.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from urllib.parse import unquote, urlparse

from editkit.edl import Edit

Row = tuple[str, int, bool, int, int, int, str, float]


def expected(e: Edit) -> list[Row]:
    rows = []
    for kind in ("video", "audio"):
        for n, t in enumerate(t for t in e.tracks if t.kind == kind):
            for it in t.items:
                rows.append((kind, n, t.enabled, it.start, it.length, it.src, str(e.media[it.media].path),
                             round(it.gain_db, 1)))
    return sorted(rows)


def _frames(seconds: Fraction, rate: Fraction) -> int:
    v = seconds * rate
    if abs(v - round(v)) > Fraction(1, 1000):
        raise ValueError(f"{float(seconds)} s is not on a frame of {rate}")
    return round(v)


def _path(url: str) -> str:
    u = urlparse(url)
    return unquote(u.path) if u.scheme == "file" else url


# ------------------------------------------------------------------ OTIO

def read_otio(path: Path, e: Edit) -> list[Row]:
    import opentimelineio as otio
    tl = otio.adapters.read_from_file(str(path))
    rows = []
    counts = {"video": 0, "audio": 0}
    for tr in tl.tracks:
        kind = "video" if tr.kind == otio.schema.TrackKind.Video else "audio"
        n = counts[kind]
        counts[kind] += 1
        for clip in tr.find_clips():
            rng = clip.range_in_parent()
            ref = clip.media_reference
            tc0 = ref.available_range.start_time.to_seconds()
            src = clip.source_range.start_time.to_seconds() - tc0
            rows.append((kind, n, tr.enabled, round(rng.start_time.to_frames(float(e.rate))),
                         round(rng.duration.to_frames(float(e.rate))), round(src * float(e.rate)),
                         ref.target_url, round(clip.metadata.get("editkit", {}).get("gain_db", 0.0), 1)))
    return sorted(rows)


# ------------------------------------------------------------------ FCPXML

def _t(s: str | None) -> Fraction:
    if not s:
        return Fraction(0)
    s = s.rstrip("s")
    return Fraction(s)


def read_fcpxml(path: Path, e: Edit) -> list[Row]:
    root = ET.parse(path).getroot()
    assets = {a.get("id"): a for a in root.iter("asset")}
    spine = root.find("./event/project/sequence/spine")
    rows = []
    n_video = len(e.video())

    def add(el: ET.Element, abs_start: Fraction, track_kind: str, n: int):
        a = assets[el.get("ref")]
        src = _t(el.get("start")) - _t(a.get("start"))
        vol = el.find("adjust-volume")
        gain = float(vol.get("amount").rstrip("dB")) if vol is not None else 0.0
        rows.append((track_kind, n, el.get("enabled", "1") == "1", _frames(abs_start, e.rate),
                     _frames(_t(el.get("duration")), e.rate), _frames(src, e.rate),
                     _path(a.find("media-rep").get("src")), round(gain, 1)))

    for part in spine:
        if part.tag not in ("asset-clip", "gap"):
            continue
        p_off, p_start = _t(part.get("offset")), _t(part.get("start"))
        if part.tag == "asset-clip":
            add(part, p_off, "video", 0)
        for child in part.findall("asset-clip"):
            lane = int(child.get("lane"))
            start = p_off + _t(child.get("offset")) - p_start
            if lane > 0:
                add(child, start, "video", lane)
            else:
                add(child, start, "audio", -lane - 1)
    if any(r[0] == "video" and r[1] >= n_video for r in rows):
        raise ValueError("a picture lane above the last video track")
    return sorted(rows)


# ------------------------------------------------------------------ FCP7 XML

def read_xmeml(path: Path, e: Edit) -> list[Row]:
    root = ET.parse(path).getroot()
    files: dict[str, str] = {}
    for f in root.iter("file"):
        if f.find("pathurl") is not None:
            files[f.get("id")] = _path(f.find("pathurl").text)
    rows = []
    for kind in ("video", "audio"):
        for n, tr in enumerate(root.findall(f"./sequence/media/{kind}/track")):
            enabled = tr.findtext("enabled", "TRUE") == "TRUE"
            for ci in tr.findall("clipitem"):
                start, end = int(ci.findtext("start")), int(ci.findtext("end"))
                src = int(ci.findtext("in"))
                if int(ci.findtext("out")) - src != end - start:
                    raise ValueError(f"{ci.get('id')}: in/out and start/end differ in length")
                val = next((f.findtext("effect/parameter/value") for f in ci.findall("filter")
                            if f.findtext("effect/effectid") == "audiolevels"), None)
                gain = 0.0
                if val is not None:
                    import math
                    gain = 20 * math.log10(float(val))
                rows.append((kind, n, enabled, start, end - start, src, files[ci.find("file").get("id")],
                             round(gain, 1)))
    return sorted(rows)


READERS = {"otio": read_otio, "fcpxml": read_fcpxml, "xml": read_xmeml}


def check(e: Edit, kind: str, path: Path) -> list[str]:
    """Differences between the file and the edit (empty when they agree)."""
    want = expected(e)
    try:
        got = READERS[kind](path, e)
    except Exception as ex:  # noqa: BLE001 - any parse failure is a failed check
        return [f"{path.name}: cannot be read back ({type(ex).__name__}: {ex})"]
    if got == want:
        return []
    missing = [r for r in want if r not in got]
    extra = [r for r in got if r not in want]
    out = [f"{path.name}: {len(missing)} clip(s) differ from the edit"]
    out += [f"  expected {r}" for r in missing[:3]] + [f"  found    {r}" for r in extra[:3]]
    return out
