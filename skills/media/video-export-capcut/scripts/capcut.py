# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Put the edit into CapCut (desktop) as a new draft.

    uv run scripts/capcut.py [--root DIR] [--name NAME] [--drafts DIR] [--dry-run]

Creates the draft "<footage folder>（自動剪輯）" in CapCut's draft folder (it shows up in
CapCut's project list, even while CapCut is open). Existing drafts are never touched; an
earlier draft made by this script under the same name is moved to CapCut's
`.recycle_bin` first. Writes `.edit/export/capcut.json` (where the draft is, tracks,
warnings, the timeline it belongs to).

Tracks: main clips, B-roll above, the place cards (alpha) on top; the finished mix plays,
each clip's own sound (J/L cuts, gain) and the music are on muted tracks. Captions stay
out of the draft (CapCut would burn them in): upload `.edit/captions/captions.srt` to
YouTube, or import it in CapCut.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import plistlib
import re
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import draft  # noqa: E402
from editkit import edl, lock  # noqa: E402
from editkit.exportkey import export_key  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

MARKER = ".editkit-export.json"
TESTED_MAJOR = 9


def drafts_dir() -> Path | None:
    env = os.environ.get("EDITKIT_CAPCUT_DRAFTS")
    if env:
        return Path(env).expanduser()
    if platform.system() == "Darwin":
        p = Path.home() / "Movies/CapCut/User Data/Projects/com.lveditor.draft"
    elif platform.system() == "Windows":
        p = Path(os.environ.get("LOCALAPPDATA", "")) / "CapCut/User Data/Projects/com.lveditor.draft"
    else:
        return None
    return p if p.is_dir() else None


def capcut_version() -> str | None:
    plist = Path("/Applications/CapCut.app/Contents/Info.plist")
    if plist.exists():
        return plistlib.loads(plist.read_bytes()).get("CFBundleShortVersionString")
    return None


def safe_name(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", name).strip(" .") or "edit"


def make_room(folder: Path, root: Path) -> str | None:
    """Clear the way for the new draft, or say why not."""
    if not folder.exists():
        return None
    if not (folder / MARKER).exists():
        return (f"a CapCut draft named \"{folder.name}\" already exists and was not made by this skill — "
                "pass another --name")
    if (folder / ".locked").exists():
        return f"the draft \"{folder.name}\" is open in CapCut: go back to CapCut's home screen (or quit it) and run again"
    bin_ = root / ".recycle_bin"
    bin_.mkdir(exist_ok=True)
    dest = bin_ / folder.name
    n = 1
    while dest.exists():
        dest = bin_ / f"{folder.name} ({n})"
        n += 1
    entry = _index_entry(root, folder)
    shutil.move(str(folder), str(dest))
    if entry:
        _list_in_bin(bin_, entry, folder, dest)
    return None


def _index_entry(root: Path, folder: Path) -> dict | None:
    """CapCut's home-screen entry for a draft (root_meta_info.json), if it has one."""
    try:
        index = json.loads((root / "root_meta_info.json").read_text(encoding="utf-8"))
        return next(e for e in index["all_draft_store"] if Path(e["draft_fold_path"]) == folder)
    except (OSError, ValueError, KeyError, StopIteration):
        return None


def _list_in_bin(bin_: Path, entry: dict, old: Path, new: Path) -> None:
    """Add the moved draft to CapCut's trash list, as CapCut does when a draft is deleted, so the
    user can restore it from CapCut. Best effort: the folder is in the bin either way."""
    path = bin_ / "root_meta_info.json"
    try:
        index = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
            "all_draft_store": [], "draft_ids": 0, "root_path": str(bin_)}
        e = {k: (str(new) + v[len(str(old)):] if isinstance(v, str) and v.startswith(str(old)) else v)
             for k, v in entry.items()}
        e.update(draft_name=new.name, tm_draft_removed=int(time.time() * 1000))
        index["all_draft_store"] = [x for x in index["all_draft_store"] if x.get("draft_fold_path") != str(new)]
        index["all_draft_store"].append(e)
        tmp = path.with_suffix(".editkit.tmp")
        tmp.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except (OSError, ValueError, KeyError):
        pass


def check(e: edl.Edit, parts: dict) -> list[str]:
    """Read the draft back: every segment on the frame and source frame of the edit."""
    d = parts["draft"]
    mats = {m["id"]: m for k in ("videos", "audios") for m in d["materials"][k]}
    got = []
    for n, t in enumerate(d["tracks"]):
        for s in t["segments"]:
            f = lambda us: round(us * e.rate / 1_000_000)  # noqa: E731
            got.append((n, f(s["target_timerange"]["start"]), f(s["target_timerange"]["duration"]),
                        f(s["source_timerange"]["start"]), mats[s["material_id"]]["path"]))
    want = []
    tracks = [draft.hard_cuts(e.video()[0])] + [t.items for t in e.video()[1:]] + [t.items for t in e.audio()]
    for n, items in enumerate(tracks):
        for it in items:
            want.append((n, it.start, it.length, it.src, str(e.media[it.media].path)))
    if sorted(got) == sorted(want):
        return []
    bad = [w for w in want if w not in got]
    return [f"{len(bad)} segment(s) differ from the edit"] + [f"  expected {b}" for b in bad[:3]]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--name", help="draft name (default: '<footage folder>（自動剪輯）')")
    ap.add_argument("--drafts", help="CapCut's draft folder (default: found automatically; or EDITKIT_CAPCUT_DRAFTS)")
    ap.add_argument("--dry-run", action="store_true", help="build and check the draft, write nothing")
    args = ap.parse_args()

    ws = Workspace(args.root)
    if not ws.timeline.exists():
        print("No .edit/timeline.json — run this in the footage folder (vlog-director builds the timeline).")
        return 1
    root = Path(args.drafts).expanduser() if args.drafts else drafts_dir()
    if root is None or not root.is_dir():
        print("CapCut's draft folder was not found (is CapCut desktop installed and opened once?). "
              "Pass --drafts \"<CapCut>/User Data/Projects/com.lveditor.draft\".")
        return 1
    timeline = read_json(ws.timeline, schema="timeline")
    name = args.name or f"{ws.root.name}（自動剪輯）"
    try:
        e = edl.build(ws, name)
    except ValueError as ex:
        print(f"ERROR: {ex}")
        return 1
    warnings = [w for w in e.warnings if "exported as a cross dissolve" not in w]  # all transitions: below
    if not lock.is_locked(timeline, "picture"):
        warnings.insert(0, "the picture is not locked yet (review gate 2): this draft is a snapshot of a cut that "
                           "may still change")
    for tr in e.video()[0].transitions:
        warnings.append(f"{tr.clip}: the {tr.was} transition is a hard cut in CapCut (where the render cuts) — "
                        "add a CapCut transition there if you want one")
    ver = capcut_version()
    if ver and int(ver.split(".")[0]) != TESTED_MAJOR:
        warnings.append(f"CapCut {ver} is installed; the draft format was tested with CapCut {TESTED_MAJOR}.x")

    parts = draft.build(e, name, int(time.time() * 1_000_000))
    problems = check(e, parts)
    if problems:
        print("ERROR: the draft does not match the edit (a bug in video-export-capcut — please report it):")
        print("\n".join(problems))
        return 1
    folder = root / safe_name(name)
    if not args.dry_run:
        why = make_room(folder, root)
        if why:
            print(f"ERROR: {why}")
            return 1
        draft.write(parts, folder, root)
        key = export_key(ws, timeline)
        (folder / MARKER).write_text(json.dumps({"footage": str(ws.root), "export_key": key,
                                                 "timeline_revision": timeline.get("revision")},
                                                ensure_ascii=False), encoding="utf-8")
        ws.ensure(ws.export_dir)
        write_json(ws.export_dir / "capcut.json", {
            "version": 1, "timeline_revision": timeline.get("revision"), "export_key": key,
            "made_at": datetime.now(UTC).isoformat(timespec="seconds"), "name": name, "draft": str(folder),
            "capcut_version": ver,
            "tracks": [{"name": t.name, "kind": t.kind, "role": t.role, "enabled": t.enabled, "clips": len(t.items)}
                       for t in e.tracks],
            "mix": e.mix, "warnings": warnings}, schema="capcut-export")

    secs = float(e.seconds(e.frames))
    print(f"{name}: {e.width}x{e.height} {float(e.rate):.3f} fps, {int(secs // 60)}:{secs % 60:06.3f}, "
          f"{len(e.media)} media files linked in place")
    for t in e.tracks:
        print(f"  {t.name:<16} {len(t.items):>4} clips{'' if t.enabled else '  (muted)'}")
    print(("(dry run, nothing written) " if args.dry_run else "→ CapCut draft: ") + str(folder))
    srt = ws.captions_dir / "captions.srt"
    if srt.exists():
        print(f"  captions are not in the draft: {srt.relative_to(ws.root)} (upload it, or import it in CapCut)")
    for w in warnings:
        print(f"  warning: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
