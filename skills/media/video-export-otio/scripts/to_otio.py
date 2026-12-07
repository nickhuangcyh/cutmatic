"""The edit as OpenTimelineIO (.otio) — for DaVinci Resolve (File › Import › Timeline).

Source ranges are in the media's timecode (Resolve conforms by timecode), muted tracks are
disabled, and each clip's gain is kept in its metadata (OTIO has no standard for levels).
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import opentimelineio as otio
from editkit.edl import Edit, Item, Media, Track

RT = otio.opentime.RationalTime
TR = otio.opentime.TimeRange


def _rt(seconds: Fraction, rate: Fraction) -> RT:
    v = seconds * rate
    return RT(float(v) if v.denominator != 1 else int(v), float(rate))


def _reference(m: Media, rate: Fraction) -> otio.schema.ExternalReference:
    r = m.rate or rate
    return otio.schema.ExternalReference(
        target_url=str(m.path),
        available_range=TR(_rt(m.tc_seconds, r), _rt(m.seconds, r)))


def _clip(e: Edit, it: Item, refs: dict) -> otio.schema.Clip:
    m = e.media[it.media]
    if it.media not in refs:
        refs[it.media] = _reference(m, e.rate)
    start = m.tc_seconds + e.seconds(it.src)
    clip = otio.schema.Clip(name=it.name, media_reference=refs[it.media].clone(),
                            source_range=TR(_rt(start, e.rate), RT(it.length, float(e.rate))))
    clip.metadata["editkit"] = {"media": it.media, "clip": it.clip, "gain_db": it.gain_db}
    return clip


def _track(e: Edit, t: Track, refs: dict) -> otio.schema.Track:
    kind = otio.schema.TrackKind.Video if t.kind == "video" else otio.schema.TrackKind.Audio
    out = otio.schema.Track(name=t.name, kind=kind)
    out.enabled = t.enabled
    out.metadata["editkit"] = {"role": t.role}
    trans = {tr.cut: tr for tr in t.transitions}
    pos = 0
    for it in t.items:
        if it.start > pos:
            out.append(otio.schema.Gap(source_range=TR(RT(0, float(e.rate)), RT(it.start - pos, float(e.rate)))))
        tr = trans.get(it.start)
        if tr and len(out) and isinstance(out[-1], otio.schema.Clip):
            half = RT(tr.length // 2, float(e.rate))
            out.append(otio.schema.Transition(name=f"{tr.was} {tr.clip}",
                                              transition_type=otio.schema.TransitionTypes.SMPTE_Dissolve,
                                              in_offset=half, out_offset=half))
        out.append(_clip(e, it, refs))
        pos = it.end
    return out


def build(e: Edit) -> otio.schema.Timeline:
    tl = otio.schema.Timeline(name=e.name, global_start_time=RT(0, float(e.rate)))
    tl.metadata["editkit"] = {"revision": e.revision, "frames": e.frames, "rate": str(e.rate),
                              "width": e.width, "height": e.height}
    refs: dict = {}
    for t in e.tracks:
        tl.tracks.append(_track(e, t, refs))
    for mk in e.markers:
        tl.tracks.markers.append(otio.schema.Marker(
            name=mk.name, marked_range=TR(RT(mk.at, float(e.rate)), RT(0, float(e.rate))),
            color=otio.schema.MarkerColor.BLUE, metadata={"note": mk.note} if mk.note else {}))
    return tl


def write(e: Edit, path: Path) -> Path:
    otio.adapters.write_to_file(build(e), str(path), adapter_name="otio_json")
    return path
