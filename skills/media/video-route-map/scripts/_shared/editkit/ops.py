"""Edit commands: the one way the Studio page, the command line and an agent change the edit.

    entry = apply(ws, [{"op": "set_mix", "duck_db": 22}], by="agent", label="music down under talking")
    undo(ws, by="user"); redo(ws, by="user")

A call is one step: all its commands happen or none does, and one undo takes them all back. Each
command is checked against `studio-op.schema.json`. `.edit/studio/ops.jsonl` keeps every step with
the values it changed, before and after; undo puts the old values back only where nobody has changed
them since, so it never throws away someone else's later work.

Captions are built files: they are made again from the cut and the corrections after each step.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from datetime import UTC, datetime

from . import audio, cues, schemas, timemap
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
            "music_plan": (ws.music_plan, "music-plan")}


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
        self._heard: dict[str, str] | None = None

    @property
    def timeline(self) -> dict:
        return self.docs["timeline"]

    def clip(self, cid: str) -> dict:
        c = next((c for c in self.timeline["clips"] if c["id"] == cid), None)
        if c is None:
            raise OpError(f"no clip {cid} in the cut")
        return c

    def corrections(self) -> dict:
        if self.docs["corrections"] is None:
            self.docs["corrections"] = {"version": 1, "items": []}
        return self.docs["corrections"]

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


@command
def set_caption(e: Edit, id: str, text: str) -> None:  # noqa: A002 - the command's own word
    lines = e.captions()
    if not any(c["id"] == id for c in lines):
        raise OpError(f"no caption {id}")
    corr = e.docs["corrections"] or {"version": 1, "items": []}
    if cues.set_text(corr, lines, id, text, e.heard(), e.by):
        e.docs["corrections"] = corr
        e.recaption()


# ------------------------------------------------------------------ what changed, and putting it back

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
                    if x.get(k) != y.get(k):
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
        if _keep(home.get(name)) != pair[was]:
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
    _write_log(ws, entry)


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
            for k, changes in target["changes"].items():
                e.docs[k] = patch(e.docs[k], changes, back)
                if not e.docs[k] and k != "timeline":
                    e.docs[k] = None                                   # the step had made this file
        except OpError as ex:
            _write_log(ws, _entry(ws, by, drop=target["n"]))
            raise OpError(f"step {target['n']} cannot be {'undone' if back else 'redone'}: {ex}. "
                          f"It stays as it is; {word} again takes the step before it.") from None
        gone = [c for x in entries if target["n"] in (x["n"], x.get("undo"), x.get("redo")) for c in x.get("gone", [])]
        _save(ws, e, _entry(ws, by, **{word: target["n"]}), gone)
    return target


def undo(ws: Workspace, by: str) -> dict:
    """Take back the last step, whoever made it. Returns that step."""
    return _step(ws, by, True)


def redo(ws: Workspace, by: str) -> dict:
    return _step(ws, by, False)


def summary(entry: dict) -> dict:
    """A step without its stored values: for lists and answers."""
    return {k: entry[k] for k in ("n", "at", "by", "label", "ops") if k in entry}


def close_log(ws: Workspace, revision: int) -> None:
    """A new cut was built from cut.json: steps made on the old one cannot be undone any more."""
    p = log_path(ws)
    if p.exists():
        p.replace(p.with_name(f"ops-before-r{revision}.jsonl"))
