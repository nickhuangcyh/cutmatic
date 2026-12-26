"""One export: the mix, the render and its checks, from the cut as it was when it was asked for.

The only place where a skill runs other skills: the user presses one button, so nobody is there to run
them in turn. It works on a copy of what the user edits (`.edit/studio/export/`, see EDITKIT_STATE in
editkit.paths), in a process of its own: they go on editing, and may close the page. What it is doing is
in `status.json` next to the copy; the page, the command line and an agent all read that.
"""

from __future__ import annotations

import contextlib
import copy
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from editkit import audio, lock, ops, overlays, timemap
from editkit.filelock import Busy, editing
from editkit.jsonio import read_json, write_json
from editkit.paths import Workspace

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parent.parent
TOOLS = {"captions": "video-qc/scripts/qc.py", "music": "music-library/scripts/library.py", "cards": "video-motion-graphics/scripts/graphics.py",
         "mix": "audio-master/scripts/mix.py", "render": "video-render/scripts/render.py", "qc": "video-qc/scripts/qc.py"}
STEPS = tuple(TOOLS)
KINDS = ("preview", "final")
RUNNING, MUSIC = "studio/export.lock", "studio/music.lock"       # held while an export runs; while music files are written or read
STARTING = 20.0              # s an export may take to come up


class NotConfirmed(ops.OpError):
    """The user has not seen what changed since they approved the edit."""

    def __init__(self, changed: list[dict]):
        super().__init__(f"{len(changed)} change(s) since the user approved the edit: show them and ask, then export with `confirmed`")
        self.changed = changed


def folder(ws: Workspace) -> Path:
    return ws.edit / "studio" / "export"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _free(ws: Workspace, name: str) -> bool:
    try:
        with editing(ws, 0, name):
            return True
    except Busy:
        return False


def _put(ws: Workspace, status: dict) -> None:
    write_json(folder(ws) / "status.json", status)


def status(ws: Workspace) -> dict | None:
    """The export that runs now, or the last one."""
    p = folder(ws) / "status.json"
    try:
        st = read_json(p)
    except (OSError, ValueError):
        return None
    if st["state"] == "running" and _free(ws, RUNNING):
        st = read_json(p)                                  # it may have ended between the two looks
        if st["state"] == "running" and not (st.get("pid") is None and time.time() - p.stat().st_mtime < STARTING):
            st = {**st, "state": "failed", "error": "it stopped before it was done"}
    return st


def running(ws: Workspace) -> bool:
    return (status(ws) or {}).get("state") == "running"


# ------------------------------------------------------------------ starting

def snapshot(ws: Workspace) -> dict:
    """Copy what the user edits. Call it with the project's files locked. Returns the timeline."""
    to = folder(ws)
    shutil.rmtree(to, ignore_errors=True)
    (to / "plan").mkdir(parents=True)
    for p in (ws.timeline, ws.project, ws.music_plan, ws.graphics_plan):
        if p.exists():
            shutil.copy2(p, to / p.relative_to(ws.edit))
    if ws.captions_dir.is_dir():
        shutil.copytree(ws.captions_dir, to / "captions")
    return read_json(to / "timeline.json")


def start(ws: Workspace, kind: str, confirmed: bool, by: str) -> dict:
    """Begin an export and return at once. Raises OpError when it cannot start, NotConfirmed when the user must look first."""
    if kind not in KINDS:
        raise ops.OpError(f"export what? {' or '.join(KINDS)}")
    if missing := sorted({t.split("/")[0] for t in TOOLS.values() if not (MEDIA / t).is_file()} - {"music-library", "video-motion-graphics"}):
        raise ops.OpError(f"the export needs {', '.join(missing)} installed next to video-studio")
    if not shutil.which("uv"):
        raise ops.OpError("the export needs uv")
    if running(ws):
        raise ops.OpError("an export is running already")
    tl = read_json(ws.timeline, schema="timeline")
    if waits := [k for k in lock.KINDS if not lock.is_locked(tl, k)]:
        raise ops.OpError(f"the user has not approved the {' and the '.join(waits)} yet")
    if changed := ops.since_approval(ws, tl):
        if not confirmed:
            raise NotConfirmed(changed)
        ops.approve(ws, lock.KINDS, by)
    with editing(ws):
        tl = snapshot(ws)
        done = ops.stacks(ops.log(ws))[0]
    st = {"id": secrets.token_hex(4), "kind": kind, "state": "running", "pid": None, "started_at": _now(),
          "revision": tl.get("revision"), "step": done[-1]["n"] if done else None,
          "steps": [{"id": s, "state": "wait"} for s in STEPS]}
    _put(ws, st)
    with open(folder(ws) / "export.log", "w", encoding="utf-8") as f:
        subprocess.Popen([sys.executable, str(HERE / "studio.py"), "run-export", "--root", str(ws.root), "--id", st["id"]],
                         stdin=subprocess.DEVNULL, stdout=f, stderr=f, start_new_session=True)
    return st


def cancel(ws: Workspace) -> bool:
    """Stop the export and what it runs. The last finished video stays."""
    st = status(ws)
    if not st or st["state"] != "running" or not st.get("pid"):
        return False
    with contextlib.suppress(ProcessLookupError):
        if os.name == "nt":  # pragma: no cover - Windows
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(st["pid"])], capture_output=True)
        else:
            os.killpg(st["pid"], signal.SIGTERM)           # it leads a group of its own: ffmpeg goes too
    with editing(ws, 10, RUNNING):
        _put(ws, {**read_json(folder(ws) / "status.json"), "state": "cancelled", "ended_at": _now()})
    return True


# ------------------------------------------------------------------ the process that does it

class Failed(RuntimeError):
    pass


class Export:
    def __init__(self, ws: Workspace, st: dict):
        self.ws, self.st = ws, st
        self.env = {**os.environ, "EDITKIT_STATE": str(folder(ws)), "EDITKIT_ROOT": str(ws.root)}
        self.snap = Workspace(ws.root)
        self.snap.state = folder(ws)

    def step(self, name: str, **more) -> None:
        for s in self.st["steps"]:
            if s["id"] == name:
                s.update(more)
        _put(self.ws, self.st)

    def tool(self, name: str, *args: str, ok: tuple[int, ...] = (0,)) -> list[str]:
        """Run another skill's program on the copy, showing how far it is."""
        self.step(name, state="run", started_at=_now())
        p = subprocess.Popen(["uv", "run", "-q", str(MEDIA / TOOLS[name]), *args], cwd=self.ws.root, env=self.env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        said = []
        for line in p.stdout:
            print(line, end="", flush=True)
            if m := re.fullmatch(r"rendered (\d+)/(\d+)\s*", line):
                self.step(name, done=int(m[1]), of=int(m[2]))
            elif line.strip():
                said.append(line.strip())
        if p.wait() not in ok:
            self.step(name, state="failed")
            raise Failed("\n".join(said[-6:]) or f"{TOOLS[name].split('/')[0]} failed")
        self.st.setdefault("warnings", []).extend(x.removeprefix("warning: ") for x in said if x.startswith(("warning: ", "NOT clean")))
        self.step(name, state="done")
        return said

    def report(self, name: str) -> dict:
        """What a check found, short enough to show: the failures and where they are."""
        rep = read_json(self.ws.qc_dir / f"{name}.json")
        return {"passed": rep["passed"], "failed": [
            {"id": c["id"], "details": c.get("details", ""), "at": [round(e["start"], 2) for e in c.get("events", [])[:5] if "start" in e]}
            for c in rep["checks"] if not c["passed"]]}

    # -- the steps; what is up to date is not made again

    def captions(self) -> None:
        self.tool("captions", "--captions", "--root", str(self.ws.root), ok=(0, 1))
        rep = self.report("captions")
        if not rep["passed"]:
            self.st["report"] = rep
            self.step("captions", state="failed")
            raise Failed("the captions did not pass their checks")

    def music(self) -> None:
        tl = read_json(self.snap.timeline)
        blocks = tl.get("music") or []
        if all(m.get("fitted") is None and (self.ws.root / m["track"]).exists() for m in blocks):
            return self.step("music", state="skip")
        self.need("music")
        self.tool("music", "place")
        self.give_back(tl)

    def cards(self) -> None:
        tl = read_json(self.snap.timeline)
        if overlays.stale_reason(self.snap, tl) is None:
            return self.step("cards", state="skip")
        self.need("cards")
        if not self.snap.graphics_plan.exists():           # cards that came without a plan: they are drawn as they are
            plan = ops.plan_of(timemap.normalize(copy.deepcopy(tl)))
            if len(plan["cards"]) < len(tl["overlays"]):
                self.step("cards", state="failed")
                raise Failed("some cards on the timeline have no id or lie outside every scene: delete them and add them again")
            write_json(self.snap.graphics_plan, plan, schema="graphics-plan")
        self.tool("cards", "render", "--root", str(self.ws.root))
        self.give_back(tl)

    def mix(self) -> None:
        tl = read_json(self.snap.timeline)
        side = self.ws.edit / "audio" / "mix.json"
        have = read_json(side) if side.exists() else {}
        if (have.get("timeline_revision") == tl.get("revision") and (self.ws.root / have.get("file", "")).exists()
                and have.get("audio_key") == audio.audio_key(timemap.normalize(copy.deepcopy(tl)))):
            return self.step("mix", state="skip")
        self.tool("mix", "--root", str(self.ws.root))

    def render(self) -> None:
        self.tool("render", f"--{self.st['kind']}", "--root", str(self.ws.root))

    def qc(self) -> None:
        video = self.ws.render_dir / f"{self.st['kind']}.mp4"
        self.tool("qc", str(video), "--root", str(self.ws.root), ok=(0, 1))
        rep = self.report(self.st["kind"])
        self.st["report"] = rep
        if not rep["passed"]:
            self.step("qc", state="failed")                # the video is there; the user decides what to do about it

    def need(self, name: str) -> None:
        if not (MEDIA / TOOLS[name]).is_file():
            self.step(name, state="failed")
            raise Failed(f"this edit needs {TOOLS[name].split('/')[0]} installed next to video-studio")

    def give_back(self, before: dict) -> None:
        """Put the fitted music and the rendered cards into the user's edit too, where they have not changed it since."""
        made = read_json(self.snap.timeline)
        with editing(self.ws):
            now = read_json(self.ws.timeline, schema="timeline")
            was = copy.deepcopy(now)
            for sec, key in (("music", "block"), ("overlays", "id")):
                old = {x.get(key): x for x in before.get(sec) or []}
                new = {x.get(key): x for x in made.get(sec) or []}
                if now.get(sec):
                    now[sec] = [new[x[key]] if x.get(key) in new and old.get(x[key]) == x else x for x in now[sec]]
                elif new and not old:
                    now[sec] = made[sec]
            if now != was:
                write_json(self.ws.timeline, now, schema="timeline")

    def run(self) -> None:
        self.captions()
        with editing(self.ws, 600, MUSIC):                 # the Studio may be fitting music for the user's own cut
            self.music()
            self.cards()
            self.mix()
        self.render()
        self.qc()


def run(ws: Workspace, ident: str) -> int:
    with editing(ws, 5, RUNNING):
        st = read_json(folder(ws) / "status.json")
        if st["id"] != ident or st.get("pid"):
            return 1
        st["pid"] = os.getpid()
        _put(ws, st)
        try:
            Export(ws, st).run()
            st["state"] = "done"
            st["file"] = f".edit/render/{st['kind']}.mp4"
        except Exception as ex:  # noqa: BLE001 - whatever it is, the user must hear of it
            st["state"], st["error"] = "failed", str(ex) or type(ex).__name__
        st["ended_at"] = _now()
        _put(ws, st)
    return 0 if st["state"] == "done" else 1


# ------------------------------------------------------------------ telling

def show(st: dict | None) -> dict:
    """The status for an agent: what it is doing, or what came out."""
    if not st:
        return {"export": "none yet"}
    now = next((s for s in st["steps"] if s["state"] == "run"), None)
    out = {"export": st["kind"], "state": st["state"], "revision": st["revision"], "started_at": st["started_at"],
           "ended_at": st.get("ended_at"), "doing": now and " ".join([now["id"], *([f"{now['done']}/{now['of']}"] if "of" in now else [])]),
           "file": st.get("file"), "checks": st.get("report"), "warnings": st.get("warnings"), "error": st.get("error")}
    return {k: v for k, v in out.items() if v not in (None, [])}


def follow(ws: Workspace) -> dict:
    """Print each step as it comes, until the export has ended."""
    seen = {}
    while True:
        st = status(ws)
        for s in st["steps"]:
            if s["state"] != seen.get(s["id"]) and s["state"] != "wait":
                seen[s["id"]] = s["state"]
                print(f"{s['id']}: {dict(run='…', done='done', skip='unchanged', failed='FAILED')[s['state']]}", flush=True)
        if st["state"] != "running":
            return st
        time.sleep(0.5)


def dump(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1)
