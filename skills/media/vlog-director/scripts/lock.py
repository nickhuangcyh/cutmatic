# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Set or release the picture lock (review gate 2) or the captions lock (gate 3) on timeline.json.

    uv run scripts/lock.py picture             # the user approved the rough cut
    uv run scripts/lock.py picture --release   # the user wants to change the picture again
    uv run scripts/lock.py captions            # the user approved the caption text
    uv run scripts/lock.py captions --release

Locking the picture requires a rough-cut render of the current revision that passed
video-qc, so the user approved what the timeline actually says. Locking captions
requires captions built for the current revision and a passing `qc.py --captions`.
Releasing the picture also releases the captions lock (caption timing depends on it).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import lock  # noqa: E402
from editkit.filelock import editing  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402


def store(ws: Workspace, kind: str, value: bool) -> None:
    """Change only the lock, on the timeline as it is now (video-studio may be open)."""
    with editing(ws):
        tl = read_json(ws.timeline, schema="timeline")
        lock.set_lock(tl, kind, value)
        write_json(ws.timeline, tl, schema="timeline")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["picture", "captions"])
    ap.add_argument("--release", action="store_true")
    ap.add_argument("--root")
    ap.add_argument("--force", action="store_true", help="lock without a passing qc report (say why to the user)")
    args = ap.parse_args()
    ws = Workspace(args.root)
    if not ws.timeline.exists():
        print("No timeline.json.")
        return 1
    tl = read_json(ws.timeline, schema="timeline")
    if args.release:
        store(ws, args.kind, False)
        print(f"{args.kind} lock released (revision {tl.get('revision')})"
              + ("; captions lock released too." if args.kind == "picture" else "."))
        return 0
    if args.kind == "captions":
        return lock_captions(ws, tl, args.force)
    rev = tl.get("revision")
    side = ws.render_dir / "roughcut.json"
    qc = ws.qc_dir / "roughcut.json"
    problems = []
    if not side.exists() or read_json(side).get("timeline_revision") != rev:
        problems.append(f"no rough-cut render of revision {rev} (render it and show it to the user first)")
    if not qc.exists():
        problems.append("no video-qc report for the rough cut")
    else:
        rep = read_json(qc)
        if rep.get("timeline_revision") != rev:
            problems.append(f"the qc report is for revision {rep.get('timeline_revision')}, not {rev}")
        elif not rep.get("passed"):
            failed = [c["id"] for c in rep["checks"] if not c["passed"]]
            problems.append(f"video-qc failed: {', '.join(failed)}")
    if problems and not args.force:
        print("Not locking:\n  " + "\n  ".join(problems))
        return 1
    store(ws, "picture", True)
    print(f"picture locked at revision {rev}. Captions (gate 3) can start; further picture changes need --release."
          + (" (forced past: " + "; ".join(problems) + ")" if problems else ""))
    return 0


def lock_captions(ws: Workspace, tl: dict, force: bool) -> int:
    rev = tl.get("revision")
    problems = []
    if not lock.is_locked(tl, "picture"):
        print("Not locking: the picture is not locked (gate 2 first).")
        return 1
    cues = ws.captions_dir / "cues.json"
    qc = ws.qc_dir / "captions.json"
    if not cues.exists() or read_json(cues).get("timeline_revision") != rev:
        problems.append(f"captions are not built for revision {rev} (video-captions build)")
    if not qc.exists():
        problems.append("no `qc.py --captions` report")
    else:
        rep = read_json(qc)
        if rep.get("timeline_revision") != rev:
            problems.append(f"the captions qc report is for revision {rep.get('timeline_revision')}, not {rev}")
        elif not rep.get("passed"):
            problems.append("captions qc failed: " + ", ".join(c["id"] for c in rep["checks"] if not c["passed"]))
        elif cues.exists() and qc.stat().st_mtime < cues.stat().st_mtime:
            problems.append("captions changed after the qc report: run qc.py --captions again")
    if problems and not force:
        print("Not locking:\n  " + "\n  ".join(problems))
        return 1
    store(ws, "captions", True)
    print(f"captions locked at revision {rev}. Next: the music (SKILL.md step 7)."
          + (" (forced past: " + "; ".join(problems) + ")" if problems else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
