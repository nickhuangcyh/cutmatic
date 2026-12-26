"""Timeline arithmetic: fill in clip positions and map times between source media and the output.

Timeline model (see shared/schemas/timeline.schema.json):

* ``track: "main"`` clips play one after another. Their ``at`` (output start) may be
  omitted; :func:`normalize` computes it, so the agent never does the arithmetic by hand.
  A ``transition_in`` of duration *d* overlaps the clip with the previous one by *d*.
* ``track: "overlay"`` clips (B-roll) cover the main track's picture from ``at`` for
  their duration. They carry no audio unless ``audio.role`` says otherwise, so the
  main track's sound (the voice) keeps playing underneath.
* A clip's audio window may extend before its picture (``audio.j_cut``) or after it
  (``audio.l_cut``), in output seconds.

All times are seconds (floats). Frame alignment happens in video-render.
"""

from __future__ import annotations

from dataclasses import dataclass

EPS = 1e-6


def clip_duration(clip: dict) -> float:
    return (clip["out"] - clip["in"]) / clip.get("speed", 1.0)


def normalize(timeline: dict) -> dict:
    """Fill ``at`` for main-track clips (in list order) and ``settings.duration``. Mutates and returns."""
    t = 0.0
    prev = None
    for clip in timeline.get("clips", []):
        clip.setdefault("track", "main")
        clip.setdefault("speed", 1.0)
        if clip["out"] <= clip["in"]:
            raise ValueError(f"clip {clip.get('id')}: out ({clip['out']}) must be greater than in ({clip['in']})")
        if clip["track"] != "main":
            if "at" not in clip:
                raise ValueError(f"overlay clip {clip.get('id')} needs an explicit 'at'")
            continue
        overlap = 0.0
        tr = clip.get("transition_in")
        if tr and prev is not None:
            overlap = min(tr.get("duration", 0.0), clip_duration(prev), clip_duration(clip))
        clip["at"] = round(t - overlap, 6)
        t = clip["at"] + clip_duration(clip)
        prev = clip
    end = t
    for clip in timeline.get("clips", []):
        if clip["track"] != "main":
            end = max(end, clip["at"] + clip_duration(clip))
    timeline.setdefault("settings", {})["duration"] = round(end, 6)
    return timeline


@dataclass(frozen=True)
class AudioWindow:
    clip_id: str
    media: str
    src_in: float   # source seconds where the audible part starts
    src_out: float
    out_at: float   # output seconds where it starts
    speed: float

    def to_output(self, src_t: float) -> float:
        return self.out_at + (src_t - self.src_in) / self.speed


def audio_windows(timeline: dict) -> list[AudioWindow]:
    """Where each clip's sound is heard in the output. Muted clips are skipped."""
    wins = []
    for clip in timeline.get("clips", []):
        audio = clip.get("audio") or {}
        role = audio.get("role", "voice" if clip.get("track", "main") == "main" else "mute")
        if role == "mute":
            continue
        speed = clip.get("speed", 1.0)
        j = float(audio.get("j_cut", 0.0))
        l_ = float(audio.get("l_cut", 0.0))
        wins.append(AudioWindow(
            clip_id=clip["id"], media=clip["media"],
            src_in=clip["in"] - j * speed, src_out=clip["out"] + l_ * speed,
            out_at=clip["at"] - j, speed=speed,
        ))
    return wins


def source_to_output(timeline: dict, media: str, src_t: float) -> list[float]:
    """All output times where source moment ``src_t`` of ``media`` is heard (a moment can be reused)."""
    return [w.to_output(src_t) for w in audio_windows(timeline)
            if w.media == media and w.src_in - EPS <= src_t <= w.src_out + EPS]


def output_to_source(timeline: dict, out_t: float) -> tuple[dict, float] | None:
    """The main-track clip whose picture shows at ``out_t`` and the matching source time.

    During a transition overlap the incoming clip wins.
    """
    hit = None
    for clip in timeline.get("clips", []):
        if clip.get("track", "main") != "main":
            continue
        if clip["at"] - EPS <= out_t < clip["at"] + clip_duration(clip) - EPS:
            hit = clip
    if hit is None:
        return None
    return hit, hit["in"] + (out_t - hit["at"]) * hit.get("speed", 1.0)


def map_words(timeline: dict, words_by_media: dict[str, list[dict]], min_keep: float = 0.6) -> list[dict]:
    """Project source words onto the output timeline.

    ``words_by_media`` maps media id -> words ``{"id", "start", "end", "text", ...}`` in source seconds.
    A word is kept in a window if at least ``min_keep`` of its length is audible there
    (cuts are meant to land on word boundaries; this tolerates small misalignment).
    Returns words sorted by output time with ``out_start``/``out_end``/``clip`` added;
    the original ``id`` is preserved so caption corrections survive re-cuts.
    """
    out = []
    for w in audio_windows(timeline):
        for word in words_by_media.get(w.media, []):
            s, e = word["start"], word["end"]
            length = max(e - s, EPS)
            inter = min(e, w.src_out) - max(s, w.src_in)
            if inter / length < min_keep:
                continue
            cs, ce = max(s, w.src_in), min(e, w.src_out)
            out.append({**word, "clip": w.clip_id,
                        "out_start": round(w.to_output(cs), 4), "out_end": round(w.to_output(ce), 4)})
    out.sort(key=lambda x: (x["out_start"], x["out_end"]))
    return out


def cut_points(timeline: dict) -> list[float]:
    """Output times where the visible picture changes (main boundaries + overlay edges)."""
    pts = set()
    for clip in timeline.get("clips", []):
        pts.add(round(clip["at"], 4))
        pts.add(round(clip["at"] + clip_duration(clip), 4))
    pts.discard(0.0)
    end = round(timeline.get("settings", {}).get("duration", 0.0), 4)
    pts.discard(end)
    return sorted(pts)


def scene_spans(timeline: dict) -> dict[str, tuple[float, float]]:
    """Output range ``(start, end)`` of each scene's main-track clips. Expects a normalized timeline."""
    spans: dict[str, list[float]] = {}
    for c in timeline.get("clips", []):
        if c.get("track", "main") != "main" or not c.get("scene"):
            continue
        a, b = c["at"], c["at"] + clip_duration(c)
        s = spans.setdefault(c["scene"], [a, b])
        s[0], s[1] = min(s[0], a), max(s[1], b)
    return {k: (round(a, 6), round(b, 6)) for k, (a, b) in spans.items()}


def picture_spans(timeline: dict) -> list[dict]:
    """Split the output into spans that each show one source picture (or nothing).

    Overlay clips sit on top of the main track (later overlays on top of earlier
    ones); during a transition overlap the incoming main clip wins, as in
    :func:`output_to_source`. Spans with no clip are gaps (render shows black).
    Expects a normalized timeline. Returns
    ``[{"start", "end", "clip", "media", "src_in", "speed"}]`` with ``clip`` = None for gaps.
    """
    clips = timeline.get("clips", [])
    end = timeline.get("settings", {}).get("duration")
    if end is None:
        end = max((c["at"] + clip_duration(c) for c in clips), default=0.0)
    edges = {0.0, round(end, 6)}
    for c in clips:
        edges.add(round(c["at"], 6))
        edges.add(round(c["at"] + clip_duration(c), 6))
    edges = sorted(e for e in edges if 0.0 <= e <= end + EPS)

    def visible(t: float) -> dict | None:
        hit = None
        for track in ("main", "overlay"):          # overlays are checked last, so they win
            for c in clips:
                if c.get("track", "main") == track and c["at"] - EPS <= t < c["at"] + clip_duration(c) - EPS:
                    hit = c
        return hit

    spans: list[dict] = []
    for a, b in zip(edges, edges[1:]):
        if b - a <= EPS:
            continue
        c = visible((a + b) / 2)
        if spans and spans[-1]["clip"] == (c["id"] if c else None) and abs(spans[-1]["end"] - a) < EPS:
            spans[-1]["end"] = b                     # same picture continues across an unrelated edge
            continue
        if c is None:
            spans.append({"start": a, "end": b, "clip": None, "media": None, "src_in": 0.0, "speed": 1.0})
        else:
            sp = c.get("speed", 1.0)
            spans.append({"start": a, "end": b, "clip": c["id"], "media": c["media"],
                          "src_in": round(c["in"] + (a - c["at"]) * sp, 6), "speed": sp})
    return spans


def frame_spans(spans: list[dict], fps: float) -> list[dict]:
    """Snap span edges to frames so segment lengths add up exactly to the total."""
    out = []
    for s in spans:
        fa, fb = round(s["start"] * fps), round(s["end"] * fps)
        if fb > fa:
            out.append({**s, "f0": fa, "frames": fb - fa})
    return out
