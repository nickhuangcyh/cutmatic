# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Where is this edit? Pipeline progress per step and the next thing to do.

    uv run scripts/status.py [--root DIR]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit.paths import Workspace  # noqa: E402


def load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except (OSError, json.JSONDecodeError):
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root")
    args = ap.parse_args()
    ws = Workspace(args.root)
    idx = load(ws.media_index)
    if not idx:
        print("1. video-ingest: not run  → next: run video-ingest in this folder")
        return 0
    vids = [m["id"] for m in idx["media"] if m["kind"] == "video"]
    voiced = [m["id"] for m in idx["media"] if m["kind"] == "video" and m.get("audio")]
    have = {k: sum((ws.analysis(m) / f"{k}.json").exists() for m in (voiced if k == "transcript" else vids))
            for k in ("scenes", "quality", "transcript", "describe")}

    def nothing_to_describe(m: str) -> bool:
        """video-describe skips clips whose every shot video-quality rejected."""
        q = load(ws.analysis(m) / "quality.json")
        return bool(q and q.get("shots")) and not any(s.get("usable", True) for s in q["shots"])

    have["describe"] = sum((ws.analysis(m) / "describe.json").exists() or nothing_to_describe(m) for m in vids)
    plan = ws.edit / "plan"
    steps = [
        ("video-ingest", len(vids), len(vids)),
        ("video-scenes", have["scenes"], len(vids)),
        ("video-quality", have["quality"], len(vids)),
        ("video-transcribe", have["transcript"], len(voiced)),
        ("video-describe", have["describe"], len(vids)),
    ]
    nxt = None
    for i, (name, done, total) in enumerate(steps, 1):
        mark = "done" if done >= total else f"{done}/{total} clips"
        print(f"{i}. {name}: {mark}")
        if done < total and nxt is None:
            nxt = f"run {name}" + (" (it skips clips already done)" if done else "")
    cat = plan / "catalog.md"
    outline = plan / "outline.md"
    cut = plan / "cut.json"
    tl = load(ws.timeline)
    side = load(ws.render_dir / "roughcut.json")
    qc = load(ws.qc_dir / "roughcut.json")
    rev = (tl or {}).get("revision")
    print(f"6. catalog: {'built' if cat.exists() else 'not built'}")
    print(f"7. outline (gate 1): {'written' if outline.exists() else 'not written'}")
    print(f"8. cut / timeline: {'revision ' + str(rev) if tl else ('cut.json written' if cut.exists() else 'none')}")
    r_ok = side and side.get("timeline_revision") == rev
    print(f"9. rough cut render: {'current' if r_ok else ('stale (revision ' + str(side.get('timeline_revision')) + ')' if side else 'none')}")
    q_ok = qc and qc.get("timeline_revision") == rev
    print(f"10. video-qc: {('passed' if qc['passed'] else 'FAILED') if q_ok else ('stale' if qc else 'none')}")
    locked = (tl or {}).get("lock", {})
    print(f"11. picture lock (gate 2): {'locked' if locked.get('picture') else 'open'}")
    cues = load(ws.captions_dir / "cues.json")
    cqc = load(ws.qc_dir / "captions.json")
    c_ok = cues and cues.get("timeline_revision") == rev
    print(f"12. captions: {('built, ' + str(len(cues['cues'])) + ' captions') if c_ok else ('stale' if cues else 'none')}")
    cq_ok = cqc and cqc.get("timeline_revision") == rev and c_ok and \
        (ws.qc_dir / "captions.json").stat().st_mtime >= (ws.captions_dir / "cues.json").stat().st_mtime
    print(f"13. captions qc: {('passed' if cqc['passed'] else 'FAILED') if cq_ok else ('stale' if cqc else 'none')}")
    print(f"14. captions lock (gate 3): {'locked' if locked.get('captions') else 'open'}")
    mplan = load(ws.music_plan)
    music = (tl or {}).get("music") or []
    m_rough = [m["block"] for m in music if m.get("clean") is False]
    print(f"15. music: {str(len(music)) + ' blocks placed' + (' (NOT clean: ' + ', '.join(m_rough) + ')' if m_rough else '') if music else ('blocks planned, not placed' if mplan else 'none')}")
    if nxt is not None and tl and locked.get("picture"):
        nxt = None          # the cut is locked: unanalysed clips are ones the edit didn't need
    if nxt is None:
        if not cat.exists():
            nxt = "build the catalog (scripts/catalog.py)"
        elif not outline.exists():
            nxt = "write the outline and show it to the user (gate 1)"
        elif not tl:
            nxt = "write cut.json from the approved outline and run scripts/build.py"
        elif not r_ok:
            nxt = "render the rough cut (video-render --roughcut)"
        elif not q_ok:
            nxt = "run video-qc on the rough cut"
        elif not qc["passed"]:
            nxt = "fix what video-qc reported, rebuild, render, qc again"
        elif not locked.get("picture"):
            nxt = "show the rough cut to the user; apply their notes, or lock the picture when they approve"
        elif not c_ok:
            nxt = "build captions (video-captions), do the agent pass, then show review.md (gate 3)"
        elif not cq_ok:
            nxt = "run video-qc --captions"
        elif not cqc["passed"]:
            nxt = "fix what qc --captions reported (review.md, then captions.py apply)"
        elif not locked.get("captions"):
            nxt = "gate 3: the user reviews .edit/captions/review.md; apply their edits, or lock captions when approved"
        elif not mplan or not all(b.get("track") for b in mplan.get("blocks", [])):
            nxt = "gate 4, music: write .edit/plan/music.json from the outline's music blocks and pick a track per block (step 7)"
        elif not music:
            nxt = "fit the music: music-library place, then let the user listen to each block"
        else:
            nxt = "music placed — next: mix (audio-master), colour, final render (Phase 2, in progress)"
    print(f"\nNext: {nxt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
