# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "jieba>=0.42", "opencc-python-reimplemented>=0.1.7"]
# ///
"""Captions for a picture-locked timeline (review gate 3).

    uv run scripts/captions.py build    [--root DIR]
    uv run scripts/captions.py apply    [--root DIR] [--by user|agent]
    uv run scripts/captions.py terms    [--root DIR]
    uv run scripts/captions.py glossary TERM [TERM ...] [--root DIR]

build  : words heard in the cut (video-transcribe words mapped through timeline.json)
         → one-line captions → `.edit/captions/cues.json`, `captions.srt` and the
         editable `review.md`. Corrections in `corrections.json` are applied again.
apply  : read the edited review.md, record each changed caption as a correction keyed
         by its source word ids (so it survives re-cuts), then build again.
terms  : words that corrections replaced (candidates for project.json glossary).
glossary: add terms to project.json `glossary` (helps the next transcription).

Needs timeline.lock.picture (set by vlog-director after gate 2).
"""

from __future__ import annotations

import argparse
import difflib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit import captioning as sg  # noqa: E402
from editkit import cues, ffmpeg, lock, timemap  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

# ------------------------------------------------------------------ inputs

def load_timeline(ws: Workspace) -> dict:
    if not ws.timeline.exists():
        raise SystemExit("No .edit/timeline.json — the cut comes first (vlog-director).")
    tl = read_json(ws.timeline, schema="timeline")
    try:
        lock.require(tl, "picture", skill="video-captions")
    except lock.LockError as e:
        raise SystemExit(str(e)) from None
    return timemap.normalize(tl)


# ------------------------------------------------------------------ notes

def note(ws: Workspace, media: str, src: float, length: float, text: str, by: str) -> int:
    idx = {m["id"]: m for m in read_json(ws.edit / "media" / "index.json")["media"]}
    full = media if media in idx else next((k for k in idx if k.endswith(media.split("_")[-1] + "_D")
                                            or media.split("_")[-1] in k.split("_")), None)
    if full is None:
        raise SystemExit(f"unknown media {media}")
    corr = cues.load_corrections(ws)
    notes = corr.setdefault("notes", [])
    nid = f"n{1 + max((int(x['id'][1:]) for x in notes), default=0):04d}"
    notes.append({"id": nid, "media": full, "src": src, "len": length, "text": text, "by": by, "at": cues.now()})
    write_json(cues.corrections_path(ws), corr, schema="caption-corrections")
    print(f"note {nid}: 「{text}」 at {full} {src:.2f}s for {length:.1f}s")
    build(ws)
    return 0


# ------------------------------------------------------------------ build

def build(ws: Workspace, quiet: bool = False) -> dict:
    tl = load_timeline(ws)
    path = ws.captions_dir / "cues.json"
    before = read_json(path)["cues"] if path.exists() else []
    data = cues.rebuild(ws, tl, before)
    note = preview(ws, data, cues.project(ws))
    if not quiet:
        report(ws, data, timemap.cut_points(tl))
        show_changes(before, data["cues"])
        print(note)
    return data


LANG3 = {"zh": "chi", "en": "eng", "ja": "jpn", "ko": "kor", "fr": "fre", "de": "ger", "es": "spa"}


def preview(ws: Workspace, data: dict, proj: dict) -> str:
    """The rough cut with the captions as a switchable subtitle track (streams copied, nothing
    re-encoded), so the user can check them against picture and voice in any player —
    QuickTime can't load a side-car .srt."""
    out = ws.render_dir / "roughcut_captions.mp4"
    src, meta = ws.render_dir / "roughcut.mp4", ws.render_dir / "roughcut.json"
    rev = read_json(meta).get("timeline_revision") if meta.exists() else None
    if not src.exists() or rev != data["timeline_revision"]:
        out.unlink(missing_ok=True)
        return "  (no captioned preview: the rough cut is not rendered for this timeline revision)"
    exe = ffmpeg.find("ffmpeg")
    if not exe:
        return "  (no captioned preview: ffmpeg not found)"
    lang = LANG3.get(str(proj.get("language", ""))[:2].lower(), "und")
    r = subprocess.run([exe, "-v", "error", "-y", "-i", str(src), "-i", str(ws.captions_dir / "captions.srt"),
                        "-map", "0", "-map", "1", "-c", "copy", "-c:s", "mov_text",
                        "-metadata:s:s:0", f"language={lang}", "-disposition:s:0", "default", str(out)],
                       capture_output=True, text=True)
    if r.returncode:
        out.unlink(missing_ok=True)
        return f"  (no captioned preview: ffmpeg failed — {r.stderr.strip()[:200]})"
    return "→ .edit/render/roughcut_captions.mp4 (rough cut + these captions, to watch in any player)"


def report(ws: Workspace, data: dict, cuts: list[float]) -> None:
    lines, st = data["cues"], data["settings"]
    long_ = [c for c in lines if sg.width(c["text"]) > st["max_chars"]]
    fast = [c for c in lines if sg.cps(c) > st["cps_warn"]]
    low = [c for c in lines if c.get("low")]
    chars = sum(len(c["text"]) for c in lines)
    print(f"{len(lines)} captions, {chars} characters (timeline revision {data['timeline_revision']})")
    print("→ .edit/captions/review.md (edit this), captions.srt, cues.json")
    if low:
        print(f"  {len(low)} marked ? (low recognition confidence) — check these first")
    if fast:
        print(f"  {len(fast)} faster than {st['cps_warn']:g} characters/s (warning only; text is never shortened)")
    if long_:
        print(f"  {len(long_)} longer than {st['max_chars']} characters — shorten or split with ' / ': "
              + ", ".join(c["id"] for c in long_[:10]))
    if data["dropped_corrections"]:
        print(f"  {len(data['dropped_corrections'])} corrections no longer match the cut (listed at the top of review.md)")
    for c in cues.stubs(lines):
        print(f"  WARNING {c['id']} {cues.tc(c['start'])}{cues.clip_label(c)} | {c['text']}  ← a single character: "
              "a leftover from a fix? Clear it in review.md unless it was really said alone")


def show_changes(before: list[dict], after: list[dict]) -> None:
    """Every caption that is new, changed or gone since the previous build, one per line —
    a count alone ("117 captions") hides a leftover word that became its own caption."""
    if not before:
        return
    old = {c["id"]: c for c in before}
    new_ids = {c["id"] for c in after}
    added = [c for c in after if c["id"] not in old]
    changed = [c for c in after if c["id"] in old and c["text"] != old[c["id"]]["text"]]
    gone = [c for c in before if c["id"] not in new_ids]
    if not (added or changed or gone):
        print("  no caption text changed since the previous build")
        return
    print(f"  since the previous build: {len(added)} new, {len(changed)} changed, {len(gone)} removed")
    for c in changed:
        print(f"  ~ {c['id']} {cues.tc(c['start'])}{cues.clip_label(c)} | {old[c['id']]['text']} → {c['text']}")
    for c in added:
        warn = "   ← NEW single-character caption: a leftover?" if sg.is_stub(c["text"]) else ""
        print(f"  + {c['id']} {cues.tc(c['start'])}{cues.clip_label(c)} | {c['text']}{warn}")
    for c in gone:
        print(f"  - {c['id']} {cues.tc(c['start'])}{cues.clip_label(c)} | {c['text']}")


# ------------------------------------------------------------------ apply

def apply(ws: Workspace, by: str) -> int:
    review_p = ws.captions_dir / "review.md"
    if not (ws.captions_dir / "cues.json").exists() or not review_p.exists():
        raise SystemExit("Nothing to apply — run: captions.py build")
    data = read_json(ws.captions_dir / "cues.json", schema="captions")
    stamp, edits = cues.parse_review(review_p)
    if stamp != data.get("build_id"):
        raise SystemExit("review.md is not from the latest build (cues.json is newer). Rebuild, then edit "
                         "the new review.md — your earlier fixes are kept in corrections.json.")
    corr = cues.load_corrections(ws)
    heard = cues.heard_text(ws, data["cues"])
    changed = sum(cues.set_text(corr, data["cues"], c["id"], edits[c["id"]], heard, by)
                  for c in data["cues"] if c["id"] in edits)
    missing = [c["id"] for c in data["cues"] if c["id"] not in edits]
    write_json(cues.corrections_path(ws), corr, schema="caption-corrections")
    print(f"{changed} caption(s) changed by {by} → .edit/captions/corrections.json")
    if missing:
        print(f"  note: {len(missing)} line(s) missing from review.md were left as they were "
              "(to remove a caption, keep its line and clear the text)")
    build(ws)
    return 0


# ------------------------------------------------------------------ glossary

def term_changes(items: list[dict]) -> list[tuple[str, str, str]]:
    out = []
    for i in items:
        a, b = i["orig"], i["text"]
        for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op in ("replace", "insert"):
                old, new = a[a0:a1].strip(), b[b0:b1].strip()
                if sum(sg.is_cjk(ch) or ch.isalnum() for ch in new) >= 2 and old != new:
                    out.append((old, new, i["by"]))
    return out


def terms(ws: Workspace) -> int:
    ch = term_changes(cues.load_corrections(ws)["items"])
    if not ch:
        print("No word replacements in corrections.json yet.")
        return 0
    known = {g["term"] for g in cues.project(ws).get("glossary", [])}
    for old, new, by in ch:
        print(f"  {old or '∅'} → {new}  ({by}){'  [in glossary]' if new in known else ''}")
    print("Add proper nouns with: captions.py glossary TERM …  (they help the next transcription)")
    return 0


def glossary(ws: Workspace, new_terms: list[str]) -> int:
    proj = cues.project(ws)
    if not proj:
        raise SystemExit("No .edit/project.json")
    g = proj.setdefault("glossary", [])
    have = {x["term"] for x in g}
    added = [t for t in new_terms if t not in have]
    g += [{"term": t} for t in added]
    write_json(ws.project, proj, schema="project")
    print(f"added {len(added)}: {', '.join(added) or '—'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    p = sub.add_parser("apply")
    p.add_argument("--by", choices=["user", "agent"], default="user")
    sub.add_parser("terms")
    p = sub.add_parser("glossary")
    p.add_argument("terms", nargs="+")
    p = sub.add_parser("note", help="add a caption where nobody speaks, anchored to a source moment")
    p.add_argument("--media", required=True, help="clip id, short ids like DJI_0387 work")
    p.add_argument("--at", type=float, required=True, help="seconds into that source clip")
    p.add_argument("--len", type=float, default=2.5)
    p.add_argument("--by", choices=["user", "agent"], default="user")
    p.add_argument("text")
    args = ap.parse_args()
    ws = Workspace(args.root)
    if args.cmd == "build":
        build(ws)
        return 0
    if args.cmd == "apply":
        return apply(ws, args.by)
    if args.cmd == "terms":
        return terms(ws)
    if args.cmd == "note":
        return note(ws, args.media, args.at, args.len, args.text, args.by)
    return glossary(ws, args.terms)


if __name__ == "__main__":
    sys.exit(main())
