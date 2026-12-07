"""The edit as an editor sees it: tracks of clips placed on whole frames.

One neutral model, built once from `.edit/timeline.json`, that the three writers (OTIO,
FCPXML, FCP7 XML) only translate. Every time is a whole frame of the sequence rate, so the
three files agree with each other and with the rendered video frame for frame.

Picture: V1 the main clips (cut to cut; a transition sits centred on its cut), then the
overlay clips (B-roll, maps) on the tracks above, then the cards (alpha) on top. A later
overlay that overlaps an earlier one goes on a higher track, as in the render.

Sound: A1 the finished mix (`.edit/audio/mix.wav`, playing), then every clip's own sound
window (with its J/L cut and gain) on Voice and Ambience tracks, and the music blocks on
Music tracks — all muted while the mix is there, so the editor hears the finished sound
and can switch to the parts to remix.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from editkit import audio, overlays, probe, timemap
from editkit.assets import load_media
from editkit.jsonio import read_json
from editkit.paths import Workspace

TRANSITION_KINDS = {"xfade": "dissolve", "wipe": "dissolve", "dip_black": "dissolve", "dip_white": "dissolve"}


# ------------------------------------------------------------------ rates and timecode

def rate_of(fps: float) -> Fraction:
    """29.97 -> 30000/1001, 25 -> 25. The NTSC rates are exact so an hour does not drift."""
    for base in (24, 30, 48, 60, 120):
        if abs(fps - base * 1000 / 1001) < 0.01:
            return Fraction(base * 1000, 1001)
    return Fraction(round(fps * 1000), 1000)


def nominal(rate: Fraction) -> int:
    """The timecode base: 30 for 29.97."""
    return round(rate)


def is_ntsc(rate: Fraction) -> bool:
    return rate.denominator == 1001


def tc_to_frames(tc: str, rate: Fraction) -> tuple[int, bool]:
    """'23:13:24;18' -> (frame count, drop-frame). ';' or '.' before the frames means drop-frame."""
    m = re.fullmatch(r"(\d+):(\d\d):(\d\d)([:;.,])(\d+)", tc.strip())
    if not m:
        raise ValueError(f"not a timecode: {tc!r}")
    h, mi, s, sep, f = int(m[1]), int(m[2]), int(m[3]), m[4], int(m[5])
    base = nominal(rate)
    drop = sep in ";.," and is_ntsc(rate) and base in (30, 60)
    frames = ((h * 60 + mi) * 60 + s) * base + f
    if drop:
        minutes = h * 60 + mi
        frames -= (2 if base == 30 else 4) * (minutes - minutes // 10)
    return frames, drop


def frames_to_tc(frames: int, rate: Fraction, drop: bool) -> str:
    base = nominal(rate)
    if drop:
        d = 2 if base == 30 else 4
        per10 = base * 600 - d * 9
        per1 = base * 60 - d
        tens, rem = divmod(frames, per10)
        frames += d * 9 * tens + (d * ((rem - d) // per1) if rem > d else 0)
    f = frames % base
    s = frames // base
    sep = ";" if drop else ":"
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}{sep}{f:02d}"


# ------------------------------------------------------------------ the model

@dataclass
class Media:
    id: str
    path: Path                   # absolute
    rate: Fraction | None        # picture rate (None: sound only)
    seconds: Fraction            # length
    tc_frames: int = 0           # source timecode at the first frame, in the media's own rate
    tc_drop: bool = False
    width: int = 0
    height: int = 0
    channels: int = 0
    sample_rate: int = 48000
    alpha: bool = False

    @property
    def has_video(self) -> bool:
        return self.rate is not None

    @property
    def has_audio(self) -> bool:
        return self.channels > 0

    @property
    def tc_seconds(self) -> Fraction:
        return Fraction(self.tc_frames) / self.rate if self.rate else Fraction(0)

    @property
    def tc_string(self) -> str:
        return frames_to_tc(self.tc_frames, self.rate, self.tc_drop) if self.rate else "00:00:00:00"


@dataclass
class Item:
    name: str
    media: str
    start: int                   # sequence frame where it starts
    length: int                  # frames
    src: int                     # sequence-rate frames into the media (from its first frame, not its timecode)
    gain_db: float = 0.0
    clip: str | None = None      # timeline clip / card / music block it came from

    @property
    def end(self) -> int:
        return self.start + self.length


@dataclass
class Transition:
    cut: int                     # sequence frame of the cut it sits on
    length: int                  # frames, even: half before the cut, half after
    kind: str                    # "dissolve"
    was: str                     # the timeline's transition type
    clip: str                    # the incoming clip

    @property
    def start(self) -> int:
        return self.cut - self.length // 2


@dataclass
class Track:
    kind: str                    # "video" | "audio"
    name: str
    role: str                    # main / overlay / cards / mix / voice / ambience / music
    enabled: bool = True
    items: list[Item] = field(default_factory=list)
    transitions: list[Transition] = field(default_factory=list)


@dataclass
class Marker:
    at: int
    name: str
    note: str = ""


@dataclass
class Edit:
    name: str
    rate: Fraction
    width: int
    height: int
    frames: int
    drop: bool
    media: dict[str, Media]
    tracks: list[Track]
    markers: list[Marker]
    warnings: list[str]
    revision: int | None = None
    mix: bool = False

    def seconds(self, frames: int) -> Fraction:
        return Fraction(frames) / self.rate

    def video(self) -> list[Track]:
        return [t for t in self.tracks if t.kind == "video"]

    def audio(self) -> list[Track]:
        return [t for t in self.tracks if t.kind == "audio"]


# ------------------------------------------------------------------ probing

ALPHA = re.compile(r"^(yuva|rgba|argb|bgra|abgr|gbrap|ya)")


def probe_media(mid: str, path: Path) -> Media:
    info = probe.ffprobe(str(path))
    streams = info.get("streams", [])
    vids = [s for s in streams if s.get("codec_type") == "video"
            and not (s.get("disposition") or {}).get("attached_pic")]
    v = next((s for s in vids if s.get("codec_name") not in ("mjpeg", "png")), vids[0] if vids else None)
    a = probe.first_stream(info, "audio")
    fmt = info.get("format", {})
    seconds = Fraction(str(fmt.get("duration") or (v or a or {}).get("duration") or "0")).limit_denominator(1_000_000)
    m = Media(id=mid, path=path, rate=None, seconds=seconds)
    r = (probe.rate(v.get("r_frame_rate")) or probe.rate(v.get("avg_frame_rate"))) if v else None
    if r:
        m.rate = rate_of(r)
        m.width, m.height = int(v.get("width") or 0), int(v.get("height") or 0)
        if abs(_rotation(v)) % 180 == 90:                     # a phone shot upright: shown as tall
            m.width, m.height = m.height, m.width
        m.alpha = bool(ALPHA.match(v.get("pix_fmt") or ""))
        m.tc_drop = is_ntsc(m.rate) and nominal(m.rate) in (30, 60)
        tc = _timecode(info)
        if tc:
            try:
                m.tc_frames, m.tc_drop = tc_to_frames(tc, m.rate)
            except ValueError:
                pass
    if a:
        m.channels = int(a.get("channels") or 2)
        m.sample_rate = int(a.get("sample_rate") or 48000)
    return m


def _rotation(v: dict) -> float:
    for sd in v.get("side_data_list") or []:
        if "rotation" in sd:
            return float(sd["rotation"])
    try:
        return float((v.get("tags") or {}).get("rotate", 0))
    except ValueError:
        return 0.0


def _timecode(info: dict) -> str | None:
    for s in info.get("streams", []):
        tc = (s.get("tags") or {}).get("timecode")
        if tc and s.get("codec_type") in ("video", "data"):
            return tc
    return (info.get("format", {}).get("tags") or {}).get("timecode")


# ------------------------------------------------------------------ building

def stack(items: list[Item], on_top: bool) -> list[list[Item]]:
    """Put items on as few tracks as possible without overlaps.

    on_top: an item that overlaps an earlier one always goes on a higher track than it
    (later overlays cover earlier ones, as in the render); otherwise the lowest free track.
    """
    lanes: list[list[Item]] = []
    for it in items:
        if on_top:
            hit = [i for i, lane in enumerate(lanes) if any(o.start < it.end and it.start < o.end for o in lane)]
            k = max(hit) + 1 if hit else 0
            while k < len(lanes) and any(o.start < it.end and it.start < o.end for o in lanes[k]):
                k += 1
        else:
            k = next((i for i, lane in enumerate(lanes) if all(o.end <= it.start or it.end <= o.start
                                                               for o in lane)), len(lanes))
        if k == len(lanes):
            lanes.append([])
        lanes[k].append(it)
    for lane in lanes:
        lane.sort(key=lambda i: i.start)
    return lanes


def mix_status(ws: Workspace, timeline: dict, tl: dict) -> tuple[Path | None, str | None]:
    """The finished mix if it belongs to this timeline, else why it is left out."""
    side = ws.edit / "audio" / "mix.json"
    if not side.exists():
        return None, "no mix yet (audio-master): the clips' own sound and the music play instead"
    mix = read_json(side)
    if mix.get("audio_key") != audio.audio_key(tl) or mix.get("timeline_revision") != timeline.get("revision"):
        return None, ("the mix is out of date (the sound or music changed since audio-master ran): left out, "
                      "the clips' own sound and the music play instead — run audio-master and export again")
    path = ws.root / mix["file"]
    if not path.exists():
        return None, f"{mix['file']} is missing: the clips' own sound and the music play instead"
    return path, None


def build(ws: Workspace, name: str | None = None, prober=probe_media) -> Edit:
    timeline = read_json(ws.timeline, schema="timeline")
    tl = timemap.normalize(copy.deepcopy(timeline))
    st = tl["settings"]
    rate = rate_of(st["fps"])
    warnings: list[str] = []
    index = load_media(ws)
    media: dict[str, Media] = {}

    def use(mid: str, path: Path | None = None) -> Media:
        if mid not in media:
            if path is None:
                e = index.get(mid)
                if e is None:
                    raise ValueError(f"media {mid} is not in .edit/media/index.json or .edit/assets/index.json")
                path = ws.root / e["path"]
            if not path.exists():
                raise ValueError(f"media {mid}: {path} does not exist")
            media[mid] = prober(mid, path.resolve())
        return media[mid]

    def fr(seconds: float) -> int:
        return round(Fraction(str(round(seconds, 6))) * rate)

    for c in tl["clips"]:
        if abs(c.get("speed", 1.0) - 1.0) > 1e-6:
            warnings.append(f"{c['id']} plays at {c['speed']:g}× in the render: exported at normal speed from the "
                            "same first frame and the same length — set the speed in the editor")
        if (c.get("transform") or {}).get("zoom") or (c.get("transform") or {}).get("crop"):
            warnings.append(f"{c['id']} has a zoom/crop in timeline.json that the render does not draw either: not exported")

    # V1: main clips cut to cut, transitions centred on the cuts
    v1 = Track("video", "V1 Main", "main")
    for c in (c for c in tl["clips"] if c["track"] == "main"):
        use(c["media"])
        start, end, src = fr(c["at"]), fr(c["at"] + timemap.clip_duration(c)), fr(c["in"])
        tr = c.get("transition_in") or {}
        if v1.items:
            prev = v1.items[-1]
            overlap = prev.end - start                    # > 0 only where a transition overlaps the clips
            if overlap >= 2 and tr.get("type", "cut") != "cut":
                cut = start + overlap // 2
                v1.transitions.append(Transition(cut, overlap - overlap % 2,
                                                 TRANSITION_KINDS.get(tr["type"], "dissolve"), tr["type"], c["id"]))
                if tr["type"] != "xfade":
                    warnings.append(f"{c['id']}: the {tr['type']} transition is exported as a cross dissolve — "
                                    "change it in the editor")
                prev.length = cut - prev.start
                src += cut - start
                start = cut
            else:
                src += prev.end - start                   # a hard cut: no gap, no overlap
                start = prev.end
        v1.items.append(Item(c["id"], c["media"], start, end - start, src, clip=c["id"]))

    # overlays (B-roll, maps) above, later ones on top
    ov = []
    for c in tl["clips"]:
        if c["track"] != "overlay":
            continue
        use(c["media"])
        ov.append(Item(c["id"], c["media"], fr(c["at"]), fr(timemap.clip_duration(c)), fr(c["in"]), clip=c["id"]))
    ov_lanes = stack(sorted(ov, key=lambda i: i.start), on_top=True)

    # cards (alpha) on top of everything
    cards = []
    stale = overlays.stale_reason(ws, timeline) if tl.get("overlays") else None
    if stale:
        warnings.append(f"cards left out: {stale}")
    else:
        for o in tl.get("overlays") or []:
            if not o.get("file"):
                continue
            mid = f"card-{o.get('id') or len(cards) + 1}"
            m = use(mid, ws.root / o["file"])
            if not m.alpha:
                warnings.append(f"card {o.get('id')}: {o['file']} has no alpha channel")
            title = (o.get("params") or {}).get("title") or o.get("id") or "card"
            cards.append(Item(f"{o.get('id')} {title}".strip(), mid, fr(o["at"]), fr(o["duration"]), 0,
                              clip=o.get("id")))
    card_lanes = stack(sorted(cards, key=lambda i: i.start), on_top=True)

    frames = max([fr(st["duration"])] + [it.end for t in [v1.items] + ov_lanes + card_lanes for it in t])
    tracks = [v1]
    for k, lane in enumerate(ov_lanes):
        tracks.append(Track("video", f"V{len(tracks) + 1} B-roll" + (f" {k + 1}" if len(ov_lanes) > 1 else ""),
                            "overlay", items=lane))
    for k, lane in enumerate(card_lanes):
        tracks.append(Track("video", f"V{len(tracks) + 1} Cards" + (f" {k + 1}" if len(card_lanes) > 1 else ""),
                            "cards", items=lane))

    # sound
    mix_path, why = mix_status(ws, timeline, tl)
    if why:
        warnings.append(why)
    stems_on = mix_path is None
    atracks: list[Track] = []
    if mix_path:
        m = use("mix", mix_path)
        atracks.append(Track("audio", "Mix", "mix", True,
                             [Item("mix", "mix", 0, min(frames, fr(float(m.seconds))), 0)]))
    by_id = {c["id"]: c for c in tl["clips"]}
    roles: dict[str, list[Item]] = {"voice": [], "ambience": []}
    for w in timemap.audio_windows(tl):
        c = by_id[w.clip_id]
        role = audio.role_of(c)
        m = use(c["media"])
        if not m.has_audio:
            warnings.append(f"{c['id']}: {m.path.name} has no sound")
            continue
        s_in, s_out = w.src_in, min(w.src_out, float(m.seconds))
        start = fr(w.out_at)
        if s_in < 0:                                       # a J cut reaching before the file starts
            start += fr(-s_in)
            s_in = 0.0
        length = fr(s_out) - fr(s_in)
        if length <= 0:
            continue
        gain = float((c.get("audio") or {}).get("gain_db", 0.0))
        roles.setdefault(role, []).append(Item(c["id"], c["media"], start, length, fr(s_in), gain, clip=c["id"]))
    music = []
    for blk in tl.get("music") or []:
        path = ws.root / blk["track"]
        mid = f"music-{blk.get('block') or len(music) + 1}"
        m = use(mid, path)
        s_in = float(blk.get("in", 0.0))
        s_out = min(float(blk["out"]), float(m.seconds)) if blk.get("out") is not None else float(m.seconds)
        length = fr(s_out) - fr(s_in)
        if length > 0:
            music.append(Item(blk.get("block") or path.stem, mid, fr(blk["at"]), length, fr(s_in),
                              float(blk.get("gain_db", 0.0)), clip=blk.get("block")))
    for role, label in (("voice", "Voice"), ("ambience", "Ambience")):
        lanes = stack(sorted(roles[role], key=lambda i: i.start), on_top=False)
        for k, lane in enumerate(lanes):
            atracks.append(Track("audio", label + (f" {k + 1}" if len(lanes) > 1 else ""), role, stems_on, lane))
    m_lanes = stack(sorted(music, key=lambda i: i.start), on_top=False)
    for k, lane in enumerate(m_lanes):
        atracks.append(Track("audio", "Music" + (f" {k + 1}" if len(m_lanes) > 1 else ""), "music", stems_on, lane))

    # markers: each scene's start, then the timeline's own markers
    titles = {s["id"]: s.get("title", "") for s in tl.get("scenes") or []}
    markers = [Marker(fr(a), f"{sid} {titles.get(sid, '')}".strip())
               for sid, (a, _b) in sorted(timemap.scene_spans(tl).items(), key=lambda kv: kv[1][0])]
    for mk in tl.get("markers") or []:
        markers.append(Marker(fr(mk["at"]), mk.get("chapter") or mk.get("note") or "marker",
                              mk.get("note", "") if mk.get("chapter") else ""))
    markers.sort(key=lambda m: m.at)

    drop = is_ntsc(rate) and nominal(rate) in (30, 60)
    for t in tracks + atracks:
        for it in t.items:
            if it.end > frames:
                it.length = frames - it.start
        t.items = [it for it in t.items if it.length > 0]
    return Edit(name=name or ws.root.name, rate=rate, width=int(st["width"]), height=int(st["height"]),
                frames=frames, drop=drop, media=media, tracks=tracks + atracks, markers=markers,
                warnings=warnings, revision=timeline.get("revision"), mix=mix_path is not None)
