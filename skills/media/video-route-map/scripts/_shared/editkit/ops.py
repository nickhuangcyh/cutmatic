"""Edit commands: the one way the Studio page, the command line and an agent change the edit.

    entry = apply(ws, [{"op": "set_mix", "duck_db": 22}], by="agent", label="music down under talking")
    undo(ws, by="user"); redo(ws, by="user")

A call is one step: all its commands happen or none does, and one undo takes them all back. Each
command is checked against `studio-op.schema.json`. `.edit/studio/ops.jsonl` keeps every step with
the values it changed, before and after; undo puts the old values back only where nobody has changed
them since, so it never throws away someone else's later work.

Captions are built files: they are made again from the cut and the corrections after each step. An
edit to the cut gives the timeline a revision number never used before; undoing it gives the old one
back, so renders of that cut count again.
"""

from __future__ import annotations

import contextlib
import copy
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime

from . import assets, audio, avoid, cues, cutting, library, lock, overlays, schemas, timemap
from .filelock import editing
from .jsonio import read_json, write_json
from .paths import Workspace

BY = ("user", "agent")
MISSING = {"$missing": True}            # "this value did not exist", in the log


class OpError(ValueError):
    """The command cannot be done; the message says why, in words the user can act on."""


# ------------------------------------------------------------------ the documents a step may change

def _paths(ws: Workspace) -> dict:
    return {"timeline": (ws.timeline, "timeline"), "corrections": (cues.corrections_path(ws), "caption-corrections"),
            "music_plan": (ws.music_plan, "music-plan"), "graphics_plan": (ws.graphics_plan, "graphics-plan")}


class Edit:
    """The project's documents while one step runs. Commands change these copies; nothing is
    written until every command of the step has worked."""

    def __init__(self, ws: Workspace, by: str):
        self.ws, self.by = ws, by
        self.docs = {k: read_json(p) if p.exists() else None for k, (p, _) in _paths(ws).items()}
        if self.docs["timeline"] is None:
            raise OpError("No .edit/timeline.json — the first cut comes before editing (vlog-director).")
        self.before = copy.deepcopy(self.docs)
        self._cues: list[dict] | None = None
        self._stale = False
        self._words: dict[str, list[dict]] = {}
        self._media: dict[str, dict] | None = None
        self._heard: dict[str, str] | None = None

    @property
    def timeline(self) -> dict:
        return self.docs["timeline"]

    def clip(self, cid: str) -> dict:
        c = next((c for c in self.timeline["clips"] if c["id"] == cid), None)
        if c is None:
            raise OpError(f"no clip {cid} in the cut")
        return c

    def media(self, mid: str) -> dict:
        if self._media is None:
            self._media = assets.load_media(self.ws)
        return self._media.get(mid) or {}

    def words(self, mid: str) -> list[dict]:
        if mid not in self._words:
            self._words[mid] = cues.load_words(self.ws, [mid]).get(mid, [])
        return self._words[mid]

    @property
    def fps(self) -> float:
        return float(self.timeline["settings"]["fps"])

    def corrections(self) -> dict:
        return self.docs["corrections"] or {"version": 1, "items": []}

    def captions(self) -> list[dict]:
        """The captions as they are now, commands of this step included."""
        if self._cues is None:
            p = self.ws.captions_dir / "cues.json"
            if not p.exists():
                raise OpError("there are no captions yet (video-captions builds them once the picture is locked)")
            if n := cues.unapplied(self.ws):
                raise OpError(f"review.md has {n} edited line(s) that are not applied yet: run captions.py apply first")
            self._cues = read_json(p)["cues"]
        elif self._stale:
            tl = timemap.normalize(copy.deepcopy(self.timeline))
            self._cues, self._stale = cues.compose(self.ws, tl, self.corrections(), self._cues)["cues"], False
        return self._cues

    def heard(self) -> dict[str, str]:
        if self._heard is None:
            self._heard = cues.heard_text(self.ws, self.captions())
        return self._heard

    def recaption(self) -> None:
        """The captions no longer show what the documents say; the next look at them builds them again."""
        self._stale = True


# ------------------------------------------------------------------ commands

COMMANDS: dict[str, Callable] = {}


def command(fn: Callable) -> Callable:
    COMMANDS[fn.__name__] = fn
    return fn


@command
def set_mix(e: Edit, **levels) -> None:
    mix = {**(e.timeline.get("mix") or {}), **levels}
    mix = {k: v for k, v in mix.items() if v is not None}
    if mix:
        e.timeline["mix"] = mix
    else:
        e.timeline.pop("mix", None)


@command
def set_clip_audio(e: Edit, clip: str, gain_db: float | None = None, role: str | None = None) -> None:
    c = e.clip(clip)
    sound = {**(c.get("audio") or {})}
    if role is not None:
        sound["role"] = role
    if gain_db is not None:
        sound["gain_db"] = round(float(gain_db), 2)
    if sound != (c.get("audio") or {}):
        if role is not None:
            e.recaption()                         # a muted clip's words are not heard, so not captioned
        c["audio"] = sound
        e.timeline["edited"] = True


@command
def set_music_gain(e: Edit, block: str, gain_db: float) -> None:
    m = next((m for k, m in enumerate(e.timeline.get("music") or []) if (m.get("block") or f"M{k}") == block), None)
    if m is None:
        raise OpError(f"no music block {block} on the timeline")
    m["gain_db"] = round(float(gain_db), 2)
    # music-library place writes the timeline's blocks from the plan: keep both the same
    for b in (e.docs["music_plan"] or {}).get("blocks", []):
        if b["id"] == block:
            b["gain_db"] = m["gain_db"]


@contextlib.contextmanager
def recut(e: Edit, moved: frozenset = frozenset(), rest: dict[str, str] | None = None, swapped: frozenset = frozenset()):
    """Around a change to the main track: B-roll, cards, markers and music follow it."""
    tl = timemap.normalize(e.timeline)
    ties = cutting.Ties(tl)
    yield tl
    ties.rest, ties.swapped = rest or {}, swapped
    if not cutting.main_clips(tl):
        raise OpError("that would leave no clips in the video")
    timemap.normalize(tl)
    cutting.safe_transitions(tl, ties.old, {c["media"]: e.words(c["media"]) for c in cutting.main_clips(tl)
                                            if c.get("transition_in")})
    timemap.normalize(tl)
    cutting.align(tl, ties.old, e.fps, lambda mid: e.media(mid).get("duration"))
    ties.settle(tl, moved)
    _plans(e, ties)
    tl["edited"] = True
    e.recaption()


def _plans(e: Edit, ties: cutting.Ties) -> None:
    """The plans the music and cards came from say the same as the timeline, so placing them again changes nothing."""
    spans = timemap.scene_spans(e.timeline)
    gone = set(ties.scenes) - set(spans)
    if (plan := e.docs["music_plan"]) and gone:
        for b in plan["blocks"]:
            b["scenes"] = [s for s in b["scenes"] if s not in gone]
        plan["blocks"] = [b for b in plan["blocks"] if b["scenes"]]
    if plan := e.docs["graphics_plan"]:
        now, was = ({o.get("id"): o for o in tl.get("overlays") or []} for tl in (e.timeline, ties.old))
        plan["cards"] = [c for c in plan["cards"] if c["id"] in now or c["id"] not in was]
        for c in plan["cards"]:
            if (o := now.get(c["id"])) and o.get("scene") in spans:
                at = round(max(0.0, o["at"] - spans[o["scene"]][0]), 4)
                if c["scene"] != o["scene"] or abs(c["at"] - at) > 1e-3:
                    c["scene"], c["at"] = o["scene"], at


def _cut(fn: Callable, *args) -> None:
    try:
        fn(*args)
    except cutting.CutError as ex:
        raise OpError(str(ex)) from None


@command
def trim_clip(e: Edit, clip: str, snap: bool = True, start_by: float | None = None, end_by: float | None = None,
              **edges) -> None:
    c = e.clip(clip)
    if (start_by is not None and "in" in edges) or (end_by is not None and "out" in edges):
        raise OpError("trim_clip: give in / out or start_by / end_by for an end, not both")
    sp, length = c.get("speed", 1.0), e.media(c["media"]).get("duration")
    want = {"in": edges.get("in", c["in"] - (start_by or 0.0) * sp), "out": edges.get("out", c["out"] + (end_by or 0.0) * sp)}
    past = [k for k, x in (("start", -want["in"]), ("end", want["out"] - (length or want["out"]))) if x > sp / e.fps]
    want = {"in": max(0.0, want["in"]), "out": min(length or want["out"], want["out"])}
    if snap and audio.role_of(c) == "voice" and (words := e.words(c["media"])):
        points = cutting.stops(words, length or max(c["out"], want["out"]))
        for k in ("in", "out"):
            if abs(want[k] - c[k]) > 1e-3 and cutting.cuts_word(words, want[k]):
                want[k] = cutting.nearest(points[k], want[k])
    new = dict(c)
    _cut(cutting.set_edges, new, want["in"], want["out"], e.fps, length)
    if past and (new["in"], new["out"]) == (c["in"], c["out"]):
        raise OpError(f"{clip} already uses its source right to the {' and '.join(past)}: there is nothing more to show")
    if c.get("track", "main") == "main":
        with recut(e):
            c.update({"in": new["in"], "out": new["out"]})
        return
    was = c["in"]
    c.update({"in": new["in"], "out": new["out"]})
    c["at"] = round(max(0.0, c["at"] + (c["in"] - was) / sp), 6)       # what shows later stays where it is
    cutting.end_by(c, cutting.end_of(cutting.main_clips(timemap.normalize(e.timeline))[-1]))
    timemap.normalize(e.timeline)
    e.timeline["edited"] = True


def next_id(e: Edit, prefix: str) -> str:
    """An id never used in this project: the user has learned the old ones."""
    seen = [c["id"] for c in e.timeline["clips"]] + [p.split("/")[1] for x in log(e.ws) for p in x.get("changes", {}).get("timeline", {})
                                                     if p.startswith("clips/") and "#" not in p]
    cut = e.ws.edit / "plan" / "cut.json"
    if cut.exists():
        text = cut.read_text(encoding="utf-8")
        seen += re.findall(r'"id":\s*"([^"]+)"', text)
        seen.append(f"{prefix}{(json.loads(text).get('last_ids') or {}).get(prefix, 0)}")
    n = max([int(i[len(prefix):]) for i in seen if i.startswith(prefix) and i[len(prefix):].isdigit()], default=0)
    return f"{prefix}{n + 1:03d}"


@command
def split_clip(e: Edit, clip: str, at: float, snap: bool = True) -> None:
    tl, c = timemap.normalize(e.timeline), e.clip(clip)
    sp = c.get("speed", 1.0)
    if snap and audio.role_of(c) == "voice":
        src = cutting.gap_near(e.words(c["media"]), c["in"] + (at - c["at"]) * sp)
        at = c["at"] + (src - c["in"]) / sp
    at = cutting.whole_frames(at, e.fps)
    line = cutting.main_clips(tl)
    after = line[line.index(c) + 1:][:1] if c in line else []
    fade = lambda x: (x.get("transition_in") or {}).get("duration", 0.0)  # noqa: E731
    if not c["at"] + fade(c) + cutting.MIN_CLIP <= at <= cutting.end_of(c) - sum(map(fade, after)) - cutting.MIN_CLIP:
        raise OpError(f"{clip} runs from {c['at']:.2f} to {cutting.end_of(c):.2f} s: {at:.2f} s is not far enough inside it to split there")
    src = round(c["in"] + (at - c["at"]) * sp, 6)
    main = c.get("track", "main") == "main"
    new = {**copy.deepcopy(c), "id": next_id(e, "c" if main else "b"), "in": src, "at": round(at, 6)}
    new.pop("transition_in", None)
    c["out"] = src
    if sound := c.get("audio"):
        sound.pop("l_cut", None)
        new["audio"].pop("j_cut", None)
    tl["clips"].insert(tl["clips"].index(c) + 1, new)
    timemap.normalize(tl)
    tl["edited"] = True
    e.recaption()


@command
def cut_out(e: Edit, clip: str, snap: bool = True, **edges) -> None:
    c = e.clip(clip)
    if c.get("track", "main") != "main":
        raise OpError(f"{clip} is B-roll: trim, split or delete it")
    a, b = max(edges["in"], c["in"]), min(edges["out"], c["out"])
    if snap and audio.role_of(c) == "voice":
        words = e.words(c["media"])
        a, b = (cutting.gap_near(words, x) if c["in"] < x < c["out"] else x for x in (a, b))
    if b - a < 1 / e.fps:
        raise OpError(f"{clip} shows {c['in']:.2f}–{c['out']:.2f} s of its source: nothing between {edges['in']:.2f} and {edges['out']:.2f} s to cut out")
    sp, length = c.get("speed", 1.0), e.media(c["media"]).get("duration")
    least = cutting.MIN_CLIP * sp
    head, tail = a - c["in"] >= least, c["out"] - b >= least
    if not head and not tail:
        return delete_clips(e, [clip])
    rest: dict[str, str] = {}
    with recut(e, rest=rest) as tl:
        if head and tail:
            new = {**copy.deepcopy(c), "id": next_id(e, "c")}
            new.pop("transition_in", None)
            _cut(cutting.set_edges, new, b, c["out"], e.fps, length)
            if sound := c.get("audio"):
                sound.pop("l_cut", None)
                new["audio"].pop("j_cut", None)
            tl["clips"].insert(tl["clips"].index(c) + 1, new)
            rest[clip] = new["id"]
        _cut(cutting.set_edges, c, c["in"] if head else b, a if head else c["out"], e.fps, length)


@command
def delete_clips(e: Edit, clips: list[str]) -> None:
    gone = {e.clip(i)["id"] for i in clips}
    if any(c["id"] in gone for c in cutting.main_clips(e.timeline)):
        with recut(e) as tl:
            tl["clips"] = [c for c in tl["clips"] if c["id"] not in gone]
    else:
        e.timeline["clips"] = [c for c in e.timeline["clips"] if c["id"] not in gone]
        e.timeline["edited"] = True
        e.recaption()


@command
def move_clip(e: Edit, clip: str, after: str | None = None, at: float | None = None) -> None:
    c = e.clip(clip)
    if c.get("track", "main") != "main":
        if at is None:
            raise OpError(f"{clip} is B-roll: say where with `at`")
        end = cutting.end_of(cutting.main_clips(timemap.normalize(e.timeline))[-1])
        at = min(cutting.whole_frames(at, e.fps), end - cutting.MIN_LAID)
        c["at"] = round(max(0.0, at), 6)
        if host := cutting.under(e.timeline, c["at"]):
            c["scene"] = host.get("scene", c.get("scene"))
        cutting.end_by(c, end)
        timemap.normalize(e.timeline)
        e.timeline["edited"] = True
        e.recaption()
        return
    if after is None:
        raise OpError(f"{clip} is on the main track: say which clip it comes after with `after`")
    if after == clip or (after and e.clip(after).get("track", "main") != "main"):
        raise OpError(f"{clip} cannot come after {after}")
    order = [x["id"] for x in cutting.main_clips(e.timeline)]
    k = order.index(clip)
    if (order[k - 1] if k else "") == after:
        return
    with recut(e) as tl:
        tl["clips"].remove(c)
        rest = cutting.main_clips(tl)
        prev = next((x for x in rest if x["id"] == after), None)
        nxt = rest[rest.index(prev) + 1] if prev and rest.index(prev) + 1 < len(rest) else (rest[0] if not prev and rest else None)
        tl["clips"].insert(tl["clips"].index(prev) + 1 if prev else 0, c)
        near = [x.get("scene") for x in (prev, nxt) if x]
        if near and c.get("scene") not in near and near[0]:
            c["scene"] = near[0]


BROLL_LEN, SHOT_LEN = 3.0, 5.0         # s a new clip shows unless told otherwise


def _pick(e: Edit, shot: str, start: float | None, end: float | None, length: float) -> tuple[dict, float, float]:
    """(the shot, in, out): from its best part unless `start` / `end` say otherwise, `length` s where it has that much."""
    e.media("")
    try:
        s = library.find(e.ws, e._media, shot)
    except library.NoShot as ex:
        raise OpError(str(ex)) from None
    top = float(e.media(s["media"]).get("duration") or s["end"])
    if start is None:
        start = s["best"][0] if end is None else end - length
        start = max(0.0, min(start, (s["end"] if s["end"] - s["start"] >= length else top) - length))
    if end is None:
        end = start + length
    end = min(end, top)
    start, end = round(max(0.0, start), 6), round(end, 6)
    n = int((end - start) * e.fps + 1e-3)
    if n < round(cutting.MIN_CLIP * e.fps):
        raise OpError(f"{s['label']} has nothing to show from {start:.2f} s (it is {top:.2f} s long)")
    return s, start, round(start + n / e.fps, 6)


@command
def replace_clip(e: Edit, clip: str, shot: str, **edges) -> None:
    c = e.clip(clip)
    length = timemap.clip_duration(c)
    s, a, b = _pick(e, shot, edges.get("in"), edges.get("out"), length)
    if "out" not in edges and abs(b - a - length) <= 1 / e.fps and a + length <= (e.media(s["media"]).get("duration") or a + length):
        b = round(a + length, 6)                                       # as long as before, to the last digit: nothing else moves
    role = audio.role_of(c)

    def swap() -> None:
        for k in ("speed", "transform", "reason"):
            c.pop(k, None)
        c.update({"media": s["media"], "shot": s["shot"], "in": a, "out": b, "speed": 1.0,
                  "audio": {"role": role if s["sound"] else "mute"}})
    if c.get("track", "main") == "main":
        with recut(e, swapped=frozenset({clip})):
            swap()
        return
    swap()
    cutting.end_by(c, cutting.end_of(cutting.main_clips(timemap.normalize(e.timeline))[-1]))
    timemap.normalize(e.timeline)
    e.timeline["edited"] = True
    e.recaption()


@command
def add_clip(e: Edit, shot: str, at: float | None = None, after: str | None = None, role: str | None = None, **edges) -> None:
    if (at is None) == (after is None):
        raise OpError("add_clip: give `at` to lay it over the picture as B-roll, or `after` to put it between the main clips")
    s, a, b = _pick(e, shot, edges.get("in"), edges.get("out"), BROLL_LEN if after is None else SHOT_LEN)
    if "out" not in edges and (lasts := int((s["end"] - a) * e.fps + 1e-3) / e.fps) >= cutting.MIN_CLIP:
        b = min(b, round(a + lasts, 6))                                # not into the next shot
    new = {"id": "", "media": s["media"], "shot": s["shot"], "in": a, "out": b, "speed": 1.0}
    if after is None:
        main = cutting.main_clips(timemap.normalize(e.timeline))
        end = cutting.end_of(main[-1])
        at = cutting.whole_frames(at, e.fps)
        if at > end - cutting.MIN_LAID:
            raise OpError(f"{at:.2f} s is too close to the end of the video ({end:.2f} s)")
        new.update({"id": next_id(e, "b"), "track": "overlay", "at": round(at, 6), "audio": {"role": role if role and s["sound"] else "mute"}})
        if scene := cutting.under(e.timeline, at).get("scene"):
            new["scene"] = scene
        cutting.end_by(new, end)
        e.timeline["clips"].append(new)
        timemap.normalize(e.timeline)
        e.timeline["edited"] = True
        e.recaption()
        return
    if after and e.clip(after).get("track", "main") != "main":
        raise OpError(f"{after} is B-roll: name the main clip it comes after")
    talks = any(w["start"] < b and w["end"] > a for w in e.words(s["media"]))
    new.update({"id": next_id(e, "c"), "track": "main", "audio": {"role": (role or ("voice" if talks else "ambience")) if s["sound"] else "mute"}})
    with recut(e) as tl:
        main = cutting.main_clips(tl)
        prev = next((x for x in main if x["id"] == after), None)
        if scene := (prev or main[0]).get("scene"):
            new["scene"] = scene
        tl["clips"].insert(tl["clips"].index(prev) + 1 if prev else 0, new)


# ---- cards: the timeline shows them, the plan is what video-motion-graphics renders them from

CARD_LEN, CARD_MIN, CARD_TAIL = 4.0, 1.0, 0.5
FIELD = re.compile(r"\{\w+\}")


def _card(e: Edit, cid: str) -> dict:
    o = next((o for o in e.timeline.get("overlays") or [] if o.get("id") == cid), None)
    if o is None:
        raise OpError(f"no card {cid} on the timeline")
    return o


def plan_of(tl: dict, but: str | None = None) -> dict:
    """A plan that says what the cards already on the timeline say, so rendering from it keeps them."""
    spans, cards = timemap.scene_spans(tl), []
    for x in tl["overlays"]:
        scene = x["scene"] if x.get("scene") in spans else next((s for s, (a, b) in spans.items() if a <= x["at"] < b), None)
        if x.get("id") and x["id"] != but and scene:
            cards.append({"id": x["id"], "scene": scene, "at": round(max(0.0, x["at"] - spans[scene][0]), 4), "duration": x["duration"],
                          **({"template": x["template"]} if x["template"] != "place" else {}), "title": x["params"].get("title", ""),
                          **({"subtitle": x["params"]["subtitle"]} if x["params"].get("subtitle") else {})})
    return {"version": 1, "cards": cards}


def _place_card(e: Edit, o: dict) -> None:
    """Check a new or changed card and write it to the plan too."""
    tl = timemap.normalize(e.timeline)
    end, params = tl["settings"]["duration"], o["params"]
    if o["duration"] < CARD_MIN:
        raise OpError(f"a card needs at least {CARD_MIN:g} s to be read")
    if o["at"] + o["duration"] > end + 1e-3:
        raise OpError(f"the card would run past the end of the video ({end:.2f} s)")
    if not params.get("title"):
        raise OpError("a card needs a title; delete_card takes it away")
    if hits := avoid.find([(k, params.get(k, "")) for k in ("title", "subtitle")], avoid.load(e.ws.root)):
        raise OpError("; ".join(avoid.describe(hits)))
    for x in tl["overlays"]:
        if x is not o and x["at"] < o["at"] + o["duration"] - 1e-3 and o["at"] < x["at"] + x["duration"] - 1e-3:
            raise OpError(f"card {x.get('id')} ({(x.get('params') or {}).get('title', '')}) is on screen from {x['at']:.2f} to "
                          f"{x['at'] + x['duration']:.2f} s: two cards cannot show at once")
    tl["overlays"].sort(key=lambda x: x["at"])
    host = cutting.under(tl, o["at"])
    if scene := host.get("scene"):
        a, b = timemap.scene_spans(tl)[scene]
        if o["at"] > b - CARD_TAIL:
            raise OpError(f"the card starts less than {CARD_TAIL:g} s before {scene} ends: put it a little earlier or later")
        o["scene"] = scene
        plan = e.docs["graphics_plan"] = e.docs["graphics_plan"] or plan_of(tl, but=o["id"])
        p = next((p for p in plan["cards"] if p["id"] == o["id"]), None)
        if p is None:
            plan["cards"].append(p := {"id": o["id"], "title": ""})
            if o["template"] != "place":
                p["template"] = o["template"]
        p.update({"scene": scene, "at": round(max(0.0, o["at"] - a), 4), "duration": o["duration"]})
    e.timeline["edited"] = True


@command
def set_card(e: Edit, card: str, title: str | None = None, subtitle: str | None = None, at: float | None = None,
             duration: float | None = None) -> None:
    o = _card(e, card)
    was, params = copy.deepcopy(o), {**(o.get("params") or {})}
    planned = next((p for p in (e.docs["graphics_plan"] or {}).get("cards", []) if p["id"] == card), {})
    numbers = bool(FIELD.search(planned.get("subtitle") or ""))        # {ele}, {km}: worked out from the GPX when it is rendered
    if title is not None:
        params["title"] = title.strip()
    if subtitle is not None:
        if FIELD.search(subtitle):
            raise OpError("write the number itself; {fields} are filled in only by video-motion-graphics from graphics.json")
        params["subtitle"] = subtitle.strip()
    o["params"] = params
    o.update({k: round(cutting.whole_frames(x, e.fps), 4) for k, x in (("at", at), ("duration", duration)) if x is not None})
    _place_card(e, o)
    planned = planned or next((p for p in (e.docs["graphics_plan"] or {}).get("cards", []) if p["id"] == card), {})
    if planned:
        planned.setdefault("title", "")
        if params["title"] != (was.get("params") or {}).get("title") or not planned["title"]:
            if numbers:
                planned.setdefault("waypoint", planned["title"])       # its numbers came from the place it was named after
            planned["title"] = params["title"]
        if params.get("subtitle", "") != (was.get("params") or {}).get("subtitle", "") or ("subtitle" not in planned and params.get("subtitle")):
            planned["subtitle"], numbers = params["subtitle"], False
    if o["params"] != was.get("params") or o["duration"] != was["duration"] or (numbers and o["at"] != was["at"]):
        o.pop("file", None)                                            # the rendered card shows the old text: made again for the export


@command
def add_card(e: Edit, title: str, at: float, subtitle: str = "", duration: float = CARD_LEN) -> None:
    if FIELD.search(subtitle):
        raise OpError("write the number itself; {fields} are filled in only by video-motion-graphics from graphics.json")
    used = [str(x.get("id")) for x in [*(e.timeline.get("overlays") or []), *(e.docs["graphics_plan"] or {}).get("cards", [])]]
    used += [p.split("/")[1] for x in log(e.ws) for d in x.get("changes", {}).values() for p in d if p.startswith(("overlays/", "cards/"))]
    n = max([int(i[1:]) for i in used if re.fullmatch(r"P\d+", i)], default=0) + 1
    o = {"id": f"P{n}", "template": "place", "params": {"title": title.strip(), "subtitle": subtitle.strip()},
         **{k: round(cutting.whole_frames(x, e.fps), 4) for k, x in (("at", at), ("duration", duration))}}
    e.timeline["overlays"] = [*(e.timeline.get("overlays") or []), o]
    _place_card(e, o)
    for p in (e.docs["graphics_plan"] or {}).get("cards", []):
        if p["id"] == o["id"]:
            p.update({k: v for k, v in o["params"].items() if v})


@command
def delete_card(e: Edit, card: str) -> None:
    e.timeline["overlays"].remove(_card(e, card))
    if plan := e.docs["graphics_plan"]:
        plan["cards"] = [p for p in plan["cards"] if p["id"] != card]
    e.timeline["edited"] = True


@command
def set_caption(e: Edit, id: str, text: str) -> None:  # noqa: A002 - the command's own word
    lines = e.captions()
    if not any(c["id"] == id for c in lines):
        raise OpError(f"no caption {id}")
    corr = e.corrections()
    if cues.set_text(corr, lines, id, text, e.heard(), e.by):
        e.docs["corrections"] = corr
        e.recaption()


# ------------------------------------------------------------------ what changed, and putting it back

FOLLOWS = re.compile(r"music/[^/]+/(at|out)$|overlays/[^/]+/(at|file)$|settings$|revision$")     # placed again by other skills, or counted
DERIVED = re.compile(r"music/[^/]+/fitted$")


def _ident(x) -> str | None:
    return str(x.get("id") or x.get("block") or "") or None if isinstance(x, dict) else None


def _keyed(v) -> dict | None:
    """A list of things with their own ids, by id; None for anything else."""
    if not isinstance(v, list) or not v:
        return None
    ids = [_ident(x) for x in v]
    return dict(zip(ids, v)) if None not in ids and len(set(ids)) == len(ids) else None


def _keep(v):
    return MISSING if v is None else v


def diff(old: dict | None, new: dict | None) -> dict:
    """{path: [before, after]}. A path is `section`, `section/id` for a thing that came or went,
    `section/id/key` for a value of a thing that stayed, or `section/#order` where the order changed."""
    out: dict[str, list] = {}
    old, new = old or {}, new or {}
    for sec in dict.fromkeys([*old, *new]):
        a, b = old.get(sec), new.get(sec)
        if a == b and (sec in old) == (sec in new):
            continue
        ka, kb = _keyed(a), _keyed(b)
        if ka is None or kb is None:
            out[sec] = [_keep(a), _keep(b)]
            continue
        for i in dict.fromkeys([*ka, *kb]):
            x, y = ka.get(i), kb.get(i)
            if x is None or y is None:
                out[f"{sec}/{i}"] = [_keep(x), _keep(y)]
            else:
                for k in dict.fromkeys([*x, *y]):
                    if x.get(k) != y.get(k) and not DERIVED.match(f"{sec}/{i}/{k}"):
                        out[f"{sec}/{i}/{k}"] = [_keep(x.get(k)), _keep(y.get(k))]
        if list(ka) != list(kb):
            out[f"{sec}/#order"] = [list(ka), list(kb)]
    return copy.deepcopy(out)


def patch(doc: dict | None, changes: dict, back: bool) -> dict:
    """`doc` with the changes put back (`back`) or made again. Raises OpError where the value now is
    not the one the step left: someone changed it since."""
    doc = copy.deepcopy(doc or {})
    was, to = (1, 0) if back else (0, 1)
    lists: dict[str, dict] = {}
    for path, pair in changes.items():
        sec, _, rest = path.partition("/")
        if rest == "#order":
            continue
        item, _, key = rest.partition("/")
        home, name = doc, sec
        if item:
            home, name = lists.setdefault(sec, _keyed(doc.get(sec)) or {}), item
        if key:
            home, name = home.get(item) or {}, key
        if _keep(home.get(name)) != pair[was] and not FOLLOWS.match(path):
            raise OpError(f"{item or sec} was changed again since")
        if pair[to] == MISSING:
            home.pop(name, None)
        else:
            home[name] = copy.deepcopy(pair[to])
    for sec, have in lists.items():
        order = changes.get(f"{sec}/#order")
        ids = order[to] if order else list(_keyed(doc.get(sec)) or have)
        rest = [i for i in have if i not in ids]           # added by others meanwhile
        doc[sec] = [have[i] for i in [*ids, *rest] if i in have]
    return doc


# ------------------------------------------------------------------ the log

def log_path(ws: Workspace):
    return ws.edit / "studio" / "ops.jsonl"


def log(ws: Workspace) -> list[dict]:
    p = log_path(ws)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:                         # a line cut short by a crash: the step it logs is lost, not the rest
            continue
    return out


def stacks(entries: list[dict]) -> tuple[list[dict], list[dict]]:
    """(steps that can be undone, steps that can be redone), the next one last."""
    done, undone = [], []
    by_n = {e["n"]: e for e in entries}
    for e in entries:
        if "approve" in e:
            continue
        if "drop" in e:
            done, undone = ([x for x in pile if x["n"] != e["drop"]] for pile in (done, undone))
        elif "undo" in e:
            done = [x for x in done if x["n"] != e["undo"]]
            undone.append(by_n[e["undo"]])
        elif "redo" in e:
            undone = [x for x in undone if x["n"] != e["redo"]]
            done.append(by_n[e["redo"]])
        else:
            done.append(e)
            undone = []
    return done, undone


def _heard_parts(tl: dict) -> list:
    """What the captions depend on in the cut: which words are heard, and when."""
    return [tl.get("settings"), [[{k: c.get(k) for k in ("id", "scene", "media", "in", "out", "at", "speed", "track",
                                                         "transition_in")}, audio.role_of(c)] for c in tl["clips"]]]


def _save(ws: Workspace, e: Edit, entry: dict, gone: list[dict]) -> None:
    """Write the changed documents and the captions built from them, then the log line. `gone`:
    captions a step took away that may come back now, so they get their old ids."""
    changed = {k for k, d in e.docs.items() if d != e.before[k]}
    names = _paths(ws)
    for k in changed:                               # all of them must be valid before the first is written
        if e.docs[k] is not None:
            schemas.validate(e.docs[k], names[k][1])
    old = None
    if (ws.captions_dir / "cues.json").exists() and (
            "corrections" in changed or _heard_parts(e.before["timeline"]) != _heard_parts(e.timeline)):
        if n := cues.unapplied(ws):
            raise OpError(f"review.md has {n} edited line(s) that are not applied yet: run captions.py apply first")
        old = read_json(ws.captions_dir / "cues.json")["cues"]
    cards_fresh = _cards_fresh(ws, e.before)
    for k in sorted(changed):
        path = names[k][0]
        if e.docs[k] is None:
            path.unlink(missing_ok=True)
        else:
            write_json(path, e.docs[k])
    if old is not None:
        now = cues.rebuild(ws, timemap.normalize(copy.deepcopy(e.timeline)), [*gone, *old])["cues"]
        have = {c["id"] for c in now}
        if left := [{k: c[k] for k in ("id", "start", "words")} for c in old if c["id"] not in have]:
            entry["gone"] = left
        (ws.render_dir / "roughcut_captions.mp4").unlink(missing_ok=True)       # it shows the captions before this step
    if (cards_fresh and changed & {"timeline", "graphics_plan"} and e.docs["graphics_plan"]
            and all(o.get("file") for o in e.timeline.get("overlays") or [])):  # the card files still fit: only times moved
        p = ws.graphics_dir / "placement.json"
        write_json(p, {**read_json(p), **_card_keys(e.docs)})
    _write_log(ws, entry)


def _card_keys(docs: dict) -> dict:
    return {"plan_key": overlays.plan_key(docs["graphics_plan"]), "overlays_key": overlays.overlays_key(docs["timeline"])}


def _cards_fresh(ws: Workspace, docs: dict) -> bool:
    p = ws.graphics_dir / "placement.json"
    if not docs["graphics_plan"] or not p.exists():
        return False
    done, now = read_json(p), _card_keys(docs)
    return all(done.get(k) == v for k, v in now.items())


def _write_log(ws: Workspace, entry: dict) -> None:
    p = log_path(ws)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _entry(ws: Workspace, by: str, **more) -> dict:
    if by not in BY:
        raise ValueError(by)
    return {"n": 1 + max((e["n"] for e in log(ws)), default=0), "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "by": by, **more}


def check(op) -> None:
    """Say what is wrong with one command in a line, not a schema dump."""
    names = {s["title"]: s for s in schemas.load("studio-op")["oneOf"]}
    name = op.get("op") if isinstance(op, dict) else None
    if name not in names or name not in COMMANDS:
        raise OpError(f"unknown command {name!r}; there are: {', '.join(COMMANDS)}")
    try:
        import jsonschema
    except ImportError:  # pragma: no cover - every caller declares it
        return
    if errors := sorted(jsonschema.Draft202012Validator(names[name]).iter_errors(op), key=lambda x: list(x.path)):
        x = errors[0]
        raise OpError(f"{name}: {'/'.join(map(str, x.path))}{': ' if x.path else ''}{x.message}")


def _new_revision(ws: Workspace, tl: dict) -> int:
    """One more than any this project ever had, so nothing made from an undone cut passes for a new one."""
    used = [r for x in log(ws) for r in [*x.get("changes", {}).get("timeline", {}).get("revision", []), x.get("revision")]
            if isinstance(r, int)]
    return max([tl.get("revision", 0), *used]) + 1


def apply(ws: Workspace, ops: list[dict], by: str, label: str | None = None) -> dict | None:
    """Do the commands as one step. Returns the log entry, or None if nothing changed."""
    if not ops:
        raise OpError("no commands")
    for op in ops:
        check(op)
    with editing(ws):
        e = Edit(ws, by)
        for op in ops:
            COMMANDS[op["op"]](e, **{k: v for k, v in op.items() if k != "op"})
        changes = {k: d for k in e.docs if (d := diff(e.before[k], e.docs[k]))}
        if not changes:
            return None
        if _heard_parts(e.before["timeline"]) != _heard_parts(e.timeline):
            changes["timeline"]["revision"] = [_keep(e.timeline.get("revision")), _new_revision(ws, e.timeline)]
            e.timeline["revision"] = changes["timeline"]["revision"][1]
        entry = _entry(ws, by, **({"label": label} if label else {}), ops=ops, changes=changes)
        _save(ws, e, entry, [])
    return entry


def _step(ws: Workspace, by: str, back: bool) -> dict:
    word = "undo" if back else "redo"
    with editing(ws):
        entries = log(ws)
        pile = stacks(entries)[0 if back else 1]
        if not pile:
            raise OpError(f"nothing to {word}")
        target, e = pile[-1], Edit(ws, by)
        try:
            made_for = {m.get("block"): m.get("fitted", round(cutting.block_length(m), 3)) for m in e.timeline.get("music") or []}
            left = target["changes"].get("timeline", {}).get("revision", [None, None])[1 if back else 0]
            exact = left in (None, _keep(e.timeline.get("revision")))
            for k, changes in target["changes"].items():
                e.docs[k] = patch(e.docs[k], changes, back)
                if not e.docs[k] and k != "timeline":
                    e.docs[k] = None                                   # the step had made this file
            if not exact:                                              # a step between was left out: this is a cut of its own
                timemap.normalize(e.timeline)
                e.timeline["revision"] = _new_revision(ws, e.before["timeline"])
        except OpError as ex:
            _write_log(ws, _entry(ws, by, drop=target["n"]))
            raise OpError(f"step {target['n']} cannot be {'undone' if back else 'redone'}: {ex}. "
                          f"It stays as it is; {word} again takes the step before it.") from None
        entry = _entry(ws, by, **{word: target["n"]})
        for m in e.timeline.get("music") or []:                        # the files stay as they are now
            if m.get("block") in made_for:
                cutting.mark_fitted(m, made_for[m["block"]])
        if not exact:
            entry["revision"] = e.timeline["revision"]
        gone = [c for x in entries if target["n"] in (x["n"], x.get("undo"), x.get("redo")) for c in x.get("gone", [])]
        _save(ws, e, entry, gone)
    return target


def undo(ws: Workspace, by: str) -> dict:
    """Take back the last step, whoever made it. Returns that step."""
    return _step(ws, by, True)


def redo(ws: Workspace, by: str) -> dict:
    return _step(ws, by, False)


def summary(entry: dict) -> dict:
    """A step without its stored values: for lists and answers. `made`: ids of the clips and cards it added."""
    out = {k: entry[k] for k in ("n", "at", "by", "label", "ops") if k in entry}
    made = []
    for path, (was, now) in entry.get("changes", {}).get("timeline", {}).items():
        sec, _, item = path.partition("/")
        if sec in ("clips", "overlays") and was in (MISSING, []) and now != MISSING and not item.count("/"):
            made += [item] if item else [x.get("id") for x in now]
    return {**out, **({"made": made} if made else {})}


def approve(ws: Workspace, kinds: tuple[str, ...], by: str) -> dict:
    """The user approved the cut as it is now: set the locks, and remember where the steps were."""
    with editing(ws):
        tl = read_json(ws.timeline, schema="timeline")
        for k in sorted(kinds, key=lock.KINDS.index):
            try:
                lock.set_lock(tl, k, True)
            except lock.LockError as ex:
                raise OpError(str(ex)) from None
        write_json(ws.timeline, tl, schema="timeline")
        _write_log(ws, _entry(ws, by, approve=[k for k in lock.KINDS if k in kinds]))
    return tl


def since_approval(ws: Workspace, tl: dict) -> list[dict]:
    """Steps done after the user approved the captions (the last gate before the export), and steps
    they had approved that were taken back since (`undone`). Empty while that gate is open."""
    at = (tl.get("lock") or {}).get("captions_locked_at")
    if not lock.is_locked(tl, "captions"):
        return []
    entries = log(ws)
    now = stacks(entries)[0]
    marks = [i for i, e in enumerate(entries) if "captions" in e.get("approve", [])]
    if marks:
        then = {e["n"] for e in stacks(entries[:marks[-1]])[0]}
    else:                                                  # locked before approvals were logged: go by the clock
        then = {e["n"] for e in now if at and e["at"] <= at}
    here = {e["n"] for e in now}
    return [*({**summary(e), "undone": True} for e in entries if e["n"] in then - here), *(summary(e) for e in now if e["n"] not in then)]


def close_log(ws: Workspace, revision: int) -> None:
    """A new cut was built from cut.json: steps made on the old one cannot be undone any more."""
    p = log_path(ws)
    if p.exists():
        p.replace(p.with_name(f"ops-before-r{revision}.jsonl"))
