"""The edit as FCPXML 1.10 — for Final Cut Pro (File › Import › XML); DaVinci Resolve reads it too.

Final Cut has no tracks: V1 becomes the primary storyline (its clips' own sound switched off,
`srcEnable="video"`), everything else is a connected clip on a lane above (pictures) or below
(sound) the storyline clip it starts over. Muted stems are disabled clips, so the project
plays the finished mix; a clip's gain is an `adjust-volume`. Times are exact rationals of
the sequence frame (`1001/30000s` at 29.97).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

from editkit.edl import Edit, Item, Media

CROSS_DISSOLVE = "FxPlug:4731E73A-8DAC-4113-9A30-AE85B1761265"
GAP_START = Fraction(3600)          # Final Cut's own gaps start at 1:00:00:00 inside
ROLES = {"mix": "dialogue.Mix", "voice": "dialogue.Voice", "ambience": "effects.Ambience", "music": "music.Music"}


def t(seconds: Fraction) -> str:
    seconds = Fraction(seconds)
    if seconds == 0:
        return "0s"
    return f"{seconds.numerator}s" if seconds.denominator == 1 else f"{seconds.numerator}/{seconds.denominator}s"


class _Spine:
    """Storyline elements in order: (offset frame, length, local start seconds, element)."""

    def __init__(self):
        self.parts: list[tuple[int, int, Fraction, ET.Element]] = []

    def parent(self, frame: int) -> tuple[int, int, Fraction, ET.Element]:
        hit = self.parts[0]
        for p in self.parts:
            if p[0] <= frame:
                hit = p
        return hit


def build(e: Edit) -> ET.ElementTree:
    root = ET.Element("fcpxml", version="1.10")
    res = ET.SubElement(root, "resources")
    fd = t(1 / e.rate)
    ET.SubElement(res, "format", id="r1", frameDuration=fd, width=str(e.width), height=str(e.height),
                  colorSpace="1-1-1 (Rec. 709)")
    formats = {(e.rate, e.width, e.height): "r1"}
    assets: dict[str, str] = {}
    n = [1]

    def new_id() -> str:
        n[0] += 1
        return f"r{n[0]}"

    def asset(m: Media) -> str:
        if m.id in assets:
            return assets[m.id]
        attrs = {"name": m.path.name, "start": t(m.tc_seconds)}
        if m.has_video:
            key = (m.rate, m.width, m.height)
            if key not in formats:
                formats[key] = new_id()
                ET.SubElement(res, "format", id=formats[key], frameDuration=t(1 / m.rate),
                              width=str(m.width), height=str(m.height))
            frames = int(m.seconds * m.rate)
            attrs.update(duration=t(Fraction(frames) / m.rate), hasVideo="1", format=formats[key], videoSources="1")
        else:
            attrs["duration"] = t(Fraction(round(m.seconds * m.sample_rate), m.sample_rate))
        if m.has_audio:
            attrs.update(hasAudio="1", audioSources="1", audioChannels=str(m.channels), audioRate=str(m.sample_rate))
        aid = new_id()
        el = ET.SubElement(res, "asset", id=aid, **attrs)
        ET.SubElement(el, "media-rep", kind="original-media", src=m.path.as_uri())
        assets[m.id] = aid
        return aid

    fx = None
    if any(tr for tk in e.tracks for tr in tk.transitions):
        fx = new_id()

    ev = ET.SubElement(root, "event", name=e.name)
    proj = ET.SubElement(ev, "project", name=e.name)
    seq = ET.SubElement(proj, "sequence", format="r1", duration=t(e.seconds(e.frames)), tcStart="0s",
                        tcFormat="DF" if e.drop else "NDF", audioLayout="stereo", audioRate="48k")
    spine_el = ET.SubElement(seq, "spine")
    spine = _Spine()

    def gap(start: int, length: int):
        el = ET.SubElement(spine_el, "gap", name="Gap", offset=t(e.seconds(start)), duration=t(e.seconds(length)),
                           start=t(GAP_START))
        spine.parts.append((start, length, GAP_START, el))

    def clip_attrs(it: Item, offset: Fraction, **extra) -> dict:
        m = e.media[it.media]
        return {"ref": asset(m), "name": it.name, **extra, "offset": t(offset),
                "start": t(m.tc_seconds + e.seconds(it.src)), "duration": t(e.seconds(it.length))}

    main = e.tracks[0]
    trans = {tr.cut: tr for tr in main.transitions}
    pos = 0
    for it in main.items:
        if it.start > pos:
            gap(pos, it.start - pos)
        tr = trans.get(it.start)
        if tr and fx:
            tel = ET.SubElement(spine_el, "transition", name="Cross Dissolve", offset=t(e.seconds(tr.start)),
                                duration=t(e.seconds(tr.length)))
            ET.SubElement(tel, "filter-video", ref=fx, name="Cross Dissolve")
        el = ET.SubElement(spine_el, "asset-clip", **clip_attrs(it, e.seconds(it.start), srcEnable="video"))
        m = e.media[it.media]
        spine.parts.append((it.start, it.length, m.tc_seconds + e.seconds(it.src), el))
        pos = it.end
    if pos < e.frames or not spine.parts:
        gap(pos, max(e.frames - pos, 1))

    def connect(it: Item, lane: int, enabled: bool, src_enable: str | None, role: str | None):
        start, _len, local, parent = spine.parent(it.start)
        extra = {"lane": str(lane)}
        if src_enable:
            extra["srcEnable"] = src_enable
        if role:
            extra["audioRole"] = role
        if not enabled:
            extra["enabled"] = "0"
        el = ET.Element("asset-clip", **clip_attrs(it, local + e.seconds(it.start - start), **extra))
        if it.gain_db:
            ET.SubElement(el, "adjust-volume", amount=f"{it.gain_db:+.1f}dB")
        # connected clips go before the parent's markers
        kids = list(parent)
        at = next((i for i, k in enumerate(kids) if k.tag == "marker"), len(kids))
        parent.insert(at, el)

    lane = 0
    for tk in e.video()[1:]:
        lane += 1
        for it in tk.items:
            connect(it, lane, tk.enabled, "video" if e.media[it.media].has_audio else None, None)
    lane = 0
    for tk in e.audio():
        lane -= 1
        for it in tk.items:
            connect(it, lane, tk.enabled, "audio" if e.media[it.media].has_video else None, ROLES.get(tk.role))
    for mk in e.markers:
        start, _len, local, parent = spine.parent(mk.at)
        attrs = {"start": t(local + e.seconds(mk.at - start)), "duration": fd, "value": mk.name}
        if mk.note:
            attrs["note"] = mk.note
        ET.SubElement(parent, "marker", **attrs)
    if fx:
        el = ET.Element("effect", id=fx, name="Cross Dissolve", uid=CROSS_DISSOLVE)
        res.append(el)
    return ET.ElementTree(root)


def write(e: Edit, path: Path) -> Path:
    tree = build(e)
    ET.indent(tree, "    ")
    body = ET.tostring(tree.getroot(), encoding="unicode")
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n\n' + body + "\n", encoding="utf-8")
    return path
