"""The edit as Final Cut Pro 7 XML (xmeml 4) — for Premiere Pro (File › Import); Resolve reads it too.

Tracks map one to one. Every clip gives its sequence position (`start`/`end`) and the
frames it uses of its file (`in`/`out`, counted from the file's first frame; the file's
timecode is given separately). Sound tracks are stereo; muted stems are disabled tracks; a
clip's gain is an Audio Levels filter.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

from editkit.edl import Edit, Item, Media, Track, nominal


def _rate(parent: ET.Element, rate: Fraction) -> ET.Element:
    r = ET.SubElement(parent, "rate")
    ET.SubElement(r, "timebase").text = str(nominal(rate))
    ET.SubElement(r, "ntsc").text = "TRUE" if rate.denominator == 1001 else "FALSE"
    return r


def _sub(parent: ET.Element, tag: str, text) -> ET.Element:
    el = ET.SubElement(parent, tag)
    el.text = str(text)
    return el


def _timecode(parent: ET.Element, rate: Fraction, string: str, frame: int, drop: bool):
    tc = ET.SubElement(parent, "timecode")
    _rate(tc, rate)
    _sub(tc, "string", string)
    _sub(tc, "frame", frame)
    _sub(tc, "displayformat", "DF" if drop else "NDF")


def _url(path: Path) -> str:
    return "file://localhost" + path.as_uri()[len("file://"):]


def _fit(parent: ET.Element, scale: float):
    """Basic Motion scale: Premiere shows a clip at its own size, so a 720p or upright phone
    clip is scaled to fit the frame, as the render does (Final Cut and Resolve fit by default)."""
    f = ET.SubElement(parent, "filter")
    eff = ET.SubElement(f, "effect")
    _sub(eff, "name", "Basic Motion")
    _sub(eff, "effectid", "basic")
    _sub(eff, "effectcategory", "motion")
    _sub(eff, "effecttype", "motion")
    _sub(eff, "mediatype", "video")
    p = ET.SubElement(eff, "parameter", authoringApp="PremierePro")
    _sub(p, "parameterid", "scale")
    _sub(p, "name", "Scale")
    _sub(p, "valuemin", 0)
    _sub(p, "valuemax", 1000)
    _sub(p, "value", f"{scale:g}")


def fit_scale(e: Edit, m: Media) -> float | None:
    """Percent that fits the clip's picture in the sequence frame, or None when it already fills it."""
    if not m.has_video or not m.width or not m.height or (m.width, m.height) == (e.width, e.height):
        return None
    return round(min(e.width / m.width, e.height / m.height) * 100, 4)


def _levels(parent: ET.Element, gain_db: float):
    f = ET.SubElement(parent, "filter")
    eff = ET.SubElement(f, "effect")
    _sub(eff, "name", "Audio Levels")
    _sub(eff, "effectid", "audiolevels")
    _sub(eff, "effectcategory", "audiolevels")
    _sub(eff, "effecttype", "audiolevels")
    _sub(eff, "mediatype", "audio")
    p = ET.SubElement(eff, "parameter", authoringApp="PremierePro")
    _sub(p, "parameterid", "level")
    _sub(p, "name", "Level")
    _sub(p, "valuemin", 0)
    _sub(p, "valuemax", "3.98109")
    _sub(p, "value", f"{10 ** (gain_db / 20):.6f}")


class _Files:
    def __init__(self, e: Edit):
        self.e = e
        self.ids: dict[str, str] = {}

    def add(self, parent: ET.Element, m: Media):
        if m.id in self.ids:
            ET.SubElement(parent, "file", id=self.ids[m.id])
            return
        fid = self.ids[m.id] = f"file-{len(self.ids) + 1}"
        f = ET.SubElement(parent, "file", id=fid)
        _sub(f, "name", m.path.name)
        _sub(f, "pathurl", _url(m.path))
        rate = m.rate or self.e.rate
        _rate(f, rate)
        _sub(f, "duration", int(m.seconds * rate))
        if m.has_video:
            _timecode(f, rate, m.tc_string, m.tc_frames, m.tc_drop)
        media = ET.SubElement(f, "media")
        if m.has_video:
            v = ET.SubElement(media, "video")
            sc = ET.SubElement(v, "samplecharacteristics")
            _rate(sc, m.rate)
            _sub(sc, "width", m.width)
            _sub(sc, "height", m.height)
            _sub(sc, "anamorphic", "FALSE")
            _sub(sc, "pixelaspectratio", "square")
            _sub(sc, "fielddominance", "none")
        if m.has_audio:
            a = ET.SubElement(media, "audio")
            sc = ET.SubElement(a, "samplecharacteristics")
            _sub(sc, "depth", 16)
            _sub(sc, "samplerate", m.sample_rate)
            _sub(a, "channelcount", m.channels)


def _clipitem(e: Edit, files: _Files, track: ET.Element, it: Item, n: int, kind: str,
              start: int, end: int, src_in: int, src_out: int) -> ET.Element:
    m = e.media[it.media]
    ci = ET.SubElement(track, "clipitem", id=f"clipitem-{n}")
    _sub(ci, "name", it.name)
    _sub(ci, "enabled", "TRUE")
    _sub(ci, "duration", int(m.seconds * e.rate))
    _rate(ci, e.rate)
    _sub(ci, "start", start)
    _sub(ci, "end", end)
    _sub(ci, "in", src_in)
    _sub(ci, "out", src_out)
    files.add(ci, m)
    if kind == "video" and (scale := fit_scale(e, m)) is not None:
        _fit(ci, scale)
    if kind == "audio":
        st = ET.SubElement(ci, "sourcetrack")
        _sub(st, "mediatype", "audio")
        _sub(st, "trackindex", 1)
        if it.gain_db:
            _levels(ci, it.gain_db)
    return ci


def _track(e: Edit, files: _Files, parent: ET.Element, t: Track, counter: list[int]):
    attrs = {"premiereTrackType": "Stereo"} if t.kind == "audio" else {}
    tr = ET.SubElement(parent, "track", **attrs)
    trans = {x.cut: x for x in t.transitions}
    for it in t.items:
        x = trans.get(it.start)
        if x:
            ti = ET.SubElement(tr, "transitionitem")
            _rate(ti, e.rate)
            _sub(ti, "start", x.start)
            _sub(ti, "end", x.start + x.length)
            _sub(ti, "alignment", "center")
            eff = ET.SubElement(ti, "effect")
            _sub(eff, "name", "Cross Dissolve")
            _sub(eff, "effectid", "Cross Dissolve")
            _sub(eff, "effectcategory", "Dissolve")
            _sub(eff, "effecttype", "transition")
            _sub(eff, "mediatype", "video")
        counter[0] += 1
        _clipitem(e, files, tr, it, counter[0], t.kind, it.start, it.end, it.src, it.src + it.length)
    _sub(tr, "enabled", "TRUE" if t.enabled else "FALSE")
    _sub(tr, "locked", "FALSE")


def build(e: Edit) -> ET.ElementTree:
    root = ET.Element("xmeml", version="4")
    seq = ET.SubElement(root, "sequence", id="sequence-1")
    _sub(seq, "name", e.name)
    _sub(seq, "duration", e.frames)
    _rate(seq, e.rate)
    _timecode(seq, e.rate, "00:00:00;00" if e.drop else "00:00:00:00", 0, e.drop)
    media = ET.SubElement(seq, "media")
    video = ET.SubElement(media, "video")
    fmt = ET.SubElement(video, "format")
    sc = ET.SubElement(fmt, "samplecharacteristics")
    _rate(sc, e.rate)
    _sub(sc, "width", e.width)
    _sub(sc, "height", e.height)
    _sub(sc, "anamorphic", "FALSE")
    _sub(sc, "pixelaspectratio", "square")
    _sub(sc, "fielddominance", "none")
    files = _Files(e)
    counter = [0]
    for t in e.video():
        _track(e, files, video, t, counter)
    audio = ET.SubElement(media, "audio")
    _sub(audio, "numOutputChannels", 2)
    afmt = ET.SubElement(audio, "format")
    asc = ET.SubElement(afmt, "samplecharacteristics")
    _sub(asc, "depth", 16)
    _sub(asc, "samplerate", 48000)
    outs = ET.SubElement(audio, "outputs")
    for ch in (1, 2):
        g = ET.SubElement(outs, "group")
        _sub(g, "index", ch)
        _sub(g, "numchannels", 1)
        _sub(g, "downmix", 0)
        c = ET.SubElement(g, "channel")
        _sub(c, "index", ch)
    for t in e.audio():
        _track(e, files, audio, t, counter)
    for mk in e.markers:
        el = ET.SubElement(seq, "marker")
        _sub(el, "name", mk.name)
        _sub(el, "comment", mk.note)
        _sub(el, "in", mk.at)
        _sub(el, "out", -1)
    return ET.ElementTree(root)


def write(e: Edit, path: Path) -> Path:
    tree = build(e)
    ET.indent(tree, "    ")
    body = ET.tostring(tree.getroot(), encoding="unicode")
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + body + "\n", encoding="utf-8")
    return path
