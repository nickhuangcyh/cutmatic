"""Where a clip may be cut, and what follows when the cut changes. Pure functions on a timeline dict.

Cuts land between words. What sits on the main track (B-roll, cards, markers) is tied to the
moment of the clip under it, so it stays with that moment when clips before it get longer, move or
go; music follows its scenes. Lengths change by whole output frames, so later pictures keep their
exact frames and a render can reuse them.
"""

from __future__ import annotations

import bisect
import copy

from . import timemap

LEAD = 0.10         # s of room before the first word of a sentence
TAIL = 0.18         # s after the last word
GUARD = 0.03        # s kept clear of a neighbouring word
MIN_CLIP = 0.2      # s, the shortest clip an edit may leave
MIN_LAID = 0.3      # s, B-roll cut shorter than this goes away
EPS = 1e-6


class CutError(ValueError):
    pass


# ------------------------------------------------------------------ between words

def bounds(words: list[dict], first: dict, last: dict, duration: float | None) -> tuple[float, float]:
    """In/out around the words `first` … `last` of a clip, kept clear of the words next to them.
    `words`: every word of the clip."""
    before = [w for w in words if w["end"] <= first["start"] + EPS and w["id"] != first["id"]]
    after = [w for w in words if w["start"] >= last["end"] - EPS and w["id"] != last["id"]]
    lo, hi = first["start"] - LEAD, last["end"] + TAIL
    if before:
        lo = min(max(lo, before[-1]["end"] + GUARD), first["start"])
    if after:
        hi = max(min(hi, after[0]["start"] - GUARD), last["end"])
    return round(max(0.0, lo), 3), round(min(hi if duration is None else duration, hi), 3)


def stops(words: list[dict], duration: float) -> dict[str, list[float]]:
    """Source seconds where a clip may start (`in`) or end (`out`) without cutting a word, its own ends included."""
    ws = sorted(words, key=lambda w: w["start"])
    ins, outs = {0.0}, {round(duration, 3)}
    for k, w in enumerate(ws):
        near = ws[max(0, k - 1):k + 2]
        lo, hi = bounds(near, w, w, duration)
        ins.add(lo)
        outs.add(hi)
    return {"in": sorted(ins), "out": sorted(outs)}


def nearest(points: list[float], t: float) -> float:
    k = bisect.bisect_left(points, t)
    return min(points[max(0, k - 1):k + 1], key=lambda p: abs(p - t))


def cuts_word(words: list[dict], t: float) -> bool:
    return any(w["start"] + GUARD < t < w["end"] - GUARD for w in words)


def gap_near(words: list[dict], t: float) -> float:
    """`t`, or the middle of the nearest gap between words if `t` is inside one."""
    if not cuts_word(words, t):
        return t
    ws = sorted(words, key=lambda w: w["start"])
    mids = [(a["end"] + b["start"]) / 2 for a, b in zip(ws, ws[1:]) if b["start"] - a["end"] > -GUARD]
    return min([ws[0]["start"] - GUARD, ws[-1]["end"] + GUARD, *mids], key=lambda m: abs(m - t))


# ------------------------------------------------------------------ what is tied to what

def main_clips(tl: dict) -> list[dict]:
    return [c for c in tl["clips"] if c.get("track", "main") == "main"]


def end_of(c: dict) -> float:
    return c["at"] + timemap.clip_duration(c)


def end_by(c: dict, t: float) -> bool:
    """Shorten a B-roll clip so it is over at output second `t`. False when too little is left to show."""
    if end_of(c) <= t + 1e-5:
        return True
    c["out"] = round(c["in"] + max(0.0, t - c["at"]) * c.get("speed", 1.0), 6)
    return timemap.clip_duration(c) >= MIN_LAID


def under(tl: dict, t: float) -> dict | None:
    """The main clip playing at output second `t` (the last one for the very end)."""
    hit = timemap.output_to_source(tl, t)
    main = main_clips(tl)
    return hit[0] if hit else (main[-1] if main and t >= end_of(main[-1]) - EPS else None)


class Ties:
    """What B-roll, cards, markers and music were tied to before an edit; `settle` puts them back
    on the same moments after it."""

    def __init__(self, tl: dict):
        """`tl`: normalized, before the edit."""
        self.old = copy.deepcopy(tl)
        self.clips = {c["id"]: c for c in self.old["clips"]}
        self.scenes = timemap.scene_spans(self.old)
        self.order = [c["id"] for c in main_clips(self.old)]
        self.swapped: frozenset = frozenset()                          # clips that show another source now
        self.rest: dict[str, str] = {}                                 # clip a middle was cut out of -> the new clip after the hole

    def _home(self, tl: dict, t: float) -> dict | None:
        """The clip that has the moment shown at output second `t` of the old cut."""
        c = under(self.old, t)
        have = {x["id"]: x for x in tl["clips"]}
        now = have.get(c["id"]) if c else None
        if now is not None and c["id"] in self.rest and c["in"] + (t - c["at"]) * c.get("speed", 1.0) >= now["out"] - EPS:
            return have.get(self.rest[c["id"]], now)
        return now

    def _moment(self, tl: dict, t: float) -> tuple[float, bool]:
        """Where output second `t` of the old cut is now, and whether its clip is still there."""
        c = under(self.old, t)
        if c is None:
            return t, True
        now = self._home(tl, t)
        if now is not None:
            sp = c.get("speed", 1.0)
            if c["id"] in self.swapped:
                return min(now["at"] + t - c["at"], end_of(now)), True
            if c["id"] in self.rest and now["in"] > c["in"] + (t - c["at"]) * sp:
                return now["at"], False                                # in the hole
            if now["in"] == c["in"]:                                   # exact: no way through source seconds and back
                shift, last = now["at"] - c["at"], end_of(now)
                return (t + shift if t + shift < last or t >= end_of(c) - EPS else last), True
            src = c["in"] + (t - c["at"]) * sp
            return now["at"] + (min(max(src, now["in"]), now["out"]) - now["in"]) / sp, True
        have = {x["id"]: x for x in main_clips(tl)}
        later = next((have[i] for i in self.order[self.order.index(c["id"]):] if i in have), None)
        return (later["at"] if later else tl["settings"]["duration"]), False

    def settle(self, tl: dict, moved: frozenset = frozenset()) -> None:
        """Re-place everything tied to the main track. `tl`: after the edit; `moved`: overlay clips
        the edit itself placed. Mutates."""
        main_only = {**tl, "clips": main_clips(tl), "settings": dict(tl["settings"])}
        timemap.normalize(main_only)
        tl["settings"]["duration"] = main_only["settings"]["duration"]
        keep = []
        for c in tl["clips"]:
            old = self.clips.get(c["id"])
            if c.get("track", "main") == "main" or c["id"] in moved or old is None:
                keep.append(c)
                continue
            at, there = self._moment(tl, old["at"])
            if not there:
                continue                                               # B-roll goes with the clip it was laid over
            if abs(at - old["at"]) > EPS:
                c["at"] = round(at, 6)
            if not end_by(c, tl["settings"]["duration"]):
                continue
            host_old = under(self.old, old["at"])
            host = self._home(tl, old["at"])
            if host is not None and end_of(old) <= end_of(host_old) + EPS and not end_by(c, end_of(host)):   # it ended inside its clip
                continue
            keep.append(c)
        tl["clips"] = keep
        self._scene_of_overlays(tl)
        timemap.normalize(tl)
        self._cards(tl)
        for m in tl.get("markers") or []:
            m["at"] = self._shifted(tl, m["at"])
        self._music(tl)

    def _shifted(self, tl: dict, t: float) -> float:
        at, _ = self._moment(tl, t)
        return t if abs(at - t) < EPS else round(at, 4)

    @staticmethod
    def _scene_of_overlays(tl: dict) -> None:
        for c in tl["clips"]:
            if c.get("track", "main") != "main" and (host := under(tl, c["at"])) and host.get("scene"):
                c["scene"] = host["scene"]

    def _cards(self, tl: dict) -> None:
        end, cards = tl["settings"]["duration"], tl.get("overlays") or []
        for o in cards:
            at = self._shifted(tl, o["at"])
            was = under(self.old, o["at"])
            host = self._home(tl, o["at"])
            if host and at >= end_of(host) - EPS and o["at"] < end_of(was) - EPS:      # its moment was cut off: the clip's last seconds
                at = round(max(host["at"], end_of(host) - o["duration"]), 4)
            at = min(at, max(0.0, round(end - o["duration"], 4)))
            if at != o["at"]:
                o["at"] = at
            if o.get("scene") and (host := under(tl, o["at"])) and host.get("scene"):
                o["scene"] = host["scene"]
        cards.sort(key=lambda o: o["at"])
        for a, b in zip(cards, cards[1:]):                             # never two at once
            if b["at"] < a["at"] + a["duration"] - EPS:
                b["at"] = round(a["at"] + a["duration"], 4)
        if cards and cards[-1]["at"] + cards[-1]["duration"] > end + EPS:
            cards[:] = [o for o in cards if o["at"] + o["duration"] <= end + EPS]

    def _music(self, tl: dict) -> None:
        """Blocks start with the scene they started with and run to the next one. `fitted` keeps the
        length the file was made for while it differs from the block's."""
        blocks, spans = tl.get("music") or [], timemap.scene_spans(tl)
        if not blocks:
            return
        old_end, end = self.old["settings"]["duration"], tl["settings"]["duration"]
        scenes = sorted(self.scenes, key=lambda s: self.scenes[s][0])
        starts = []
        for m in blocks:
            sid = next((s for s in reversed(scenes) if self.scenes[s][0] <= m["at"] + 0.02), None)
            if m["at"] <= EPS or sid is None:
                starts.append(0.0)
                continue
            after = next((s for s in scenes[scenes.index(sid):] if s in spans), None)      # its scene is gone: the next one
            offset = m["at"] - self.scenes[sid][0]
            starts.append(end if after is None else max(0.0, spans[after][0] + (offset if after == sid else 0.0)))
        old = [(m["at"], block_length(m)) for m in blocks]
        kept = []
        for k, m in enumerate(blocks):
            at, was = old[k]
            until = starts[k + 1] if k + 1 < len(blocks) else end
            next_old = old[k + 1][0] if k + 1 < len(blocks) else old_end
            length = until - starts[k] if abs(at + was - next_old) < 0.05 else min(was, end - starts[k])
            if length < MIN_LAID:
                continue
            if abs(starts[k] - at) > 1e-4:
                m["at"] = round(starts[k], 4)
            if abs(length - was) > 2e-3:
                resize(m, length)
            kept.append(m)
        tl["music"] = kept


def block_length(m: dict) -> float:
    return float(m["out"]) - float(m.get("in", 0.0)) if m.get("out") is not None else 0.0


def resize(m: dict, length: float) -> None:
    made_for = m.get("fitted", round(block_length(m), 3))
    m["out"] = round(float(m.get("in", 0.0)) + length, 3)
    mark_fitted(m, made_for)


def mark_fitted(m: dict, made_for: float) -> None:
    if abs(made_for - block_length(m)) < 5e-4:
        m.pop("fitted", None)
    else:
        m["fitted"] = made_for


# ------------------------------------------------------------------ the edits themselves

def whole_frames(seconds: float, fps: float) -> float:
    return round(seconds * fps) / fps


def set_edges(c: dict, new_in: float, new_out: float, fps: float, duration: float | None) -> None:
    """New source in/out for a clip, each moved by whole output frames, inside the source."""
    sp, frame = c.get("speed", 1.0), c.get("speed", 1.0) / fps

    def step(old: float, new: float, lo: float, hi: float) -> float:
        k = round((new - old) / frame)
        while k and old + k * frame < lo - EPS:
            k += 1
        while k and old + k * frame > hi + EPS:
            k -= 1
        return round(old + k * frame, 6) if k else old
    top = duration if duration else max(c["out"], new_out)
    a, b = step(c["in"], new_in, 0.0, top), step(c["out"], new_out, 0.0, max(top, c["out"]))
    if (b - a) / sp < MIN_CLIP - EPS:
        raise CutError(f"{c['id']} would be shorter than {MIN_CLIP} s; delete it instead")
    c["in"], c["out"] = a, b


def align(tl: dict, before: dict, fps: float, duration_of) -> None:
    """Make every main clip's move a whole number of frames, by giving the clip before a new cut up to half
    a frame more or less: the pictures after it stay the very same frames. Both normalized. Mutates."""
    old = {c["id"]: c["at"] for c in main_clips(before)}
    main, prev = main_clips(tl), None
    for c in main:
        if prev is not None and c["id"] in old:
            off = (c["at"] - old[c["id"]]) * fps
            off -= round(off)
            if abs(off) > 2e-3:
                sp, top = prev.get("speed", 1.0), duration_of(prev["media"])
                out = prev["out"] - off / fps * sp
                if top and out > top:
                    out -= sp / fps
                if (out - prev["in"]) / sp >= MIN_CLIP / 2:
                    prev["out"] = round(out, 6)
                    timemap.normalize(tl)
        prev = c


def safe_transitions(tl: dict, before: dict, words: dict[str, list[dict]]) -> None:
    """A transition whose clips changed must not fade speech or take up most of a clip: then it becomes a cut.
    The first clip has none."""
    joint = lambda a, b: (a["id"], b["id"], a["in"], a["out"], b["in"], b["out"])  # noqa: E731
    old = {joint(a, b) for a, b in zip(main_clips(before), main_clips(before)[1:])}
    main = main_clips(tl)
    if main:
        main[0].pop("transition_in", None)
    for a, b in zip(main, main[1:]):
        tr = b.get("transition_in")
        if not tr or tr["type"] == "cut" or joint(a, b) in old:
            continue
        d = tr.get("duration", 0.0)
        if (min(timemap.clip_duration(a), timemap.clip_duration(b)) < d + MIN_CLIP
                or speech_between(words, a, a["out"] - d, a["out"]) or speech_between(words, b, b["in"], b["in"] + d)):
            del b["transition_in"]


def speech_between(words: dict[str, list[dict]], c: dict, a: float, b: float) -> bool:
    return any(w["end"] > a + GUARD and w["start"] < b - GUARD for w in words.get(c["media"], []))
