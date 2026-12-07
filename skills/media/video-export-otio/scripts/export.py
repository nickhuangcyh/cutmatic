# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "opentimelineio>=0.17,<0.19"]
# ///
"""Hand the edit to DaVinci Resolve, Final Cut Pro or Premiere Pro.

    uv run scripts/export.py [--root DIR] [--name NAME] [--formats otio,fcpxml,xml]

Writes `.edit/export/<name>.otio` (Resolve), `<name>.fcpxml` (Final Cut; Resolve reads it
too), `<name>.xml` (FCP7 XML for Premiere; Resolve reads it too), the captions as
`<name>.srt`, and `export.json` (what is on which track, warnings, the timeline it belongs
to). The media is linked where it is, never copied.

Tracks: V1 main clips (transitions as cross dissolves), V2… B-roll and maps, then the cards
with alpha. A1 the finished mix (audio-master) plays; the clips' own sound (with their J/L
cuts and gain) on Voice/Ambience tracks and the music on Music tracks are muted, ready
to remix. Without a current mix the stems play instead.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import edl  # noqa: E402
import readback  # noqa: E402
from editkit import lock  # noqa: E402
from editkit.exportkey import export_key  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

FORMATS = ("otio", "fcpxml", "xml")
EDITORS = {"otio": "DaVinci Resolve", "fcpxml": "Final Cut Pro (Resolve too)", "xml": "Premiere Pro (Resolve too)"}


def safe_name(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", name).strip(" .") or "edit"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--name", help="timeline and file name (default: the footage folder's name)")
    ap.add_argument("--formats", default=",".join(FORMATS), help="comma list of otio, fcpxml, xml (default: all)")
    args = ap.parse_args()
    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    bad = [f for f in formats if f not in FORMATS]
    if bad or not formats:
        print(f"unknown format(s): {', '.join(bad) or '(none)'} — use {', '.join(FORMATS)}")
        return 2

    ws = Workspace(args.root)
    if not ws.timeline.exists():
        print("No .edit/timeline.json — run this in the footage folder (vlog-director builds the timeline).")
        return 1
    timeline = read_json(ws.timeline, schema="timeline")
    name = args.name or ws.root.name
    try:
        e = edl.build(ws, name)
    except ValueError as ex:
        print(f"ERROR: {ex}")
        return 1
    if not lock.is_locked(timeline, "picture"):
        e.warnings.insert(0, "the picture is not locked yet (review gate 2): this is a snapshot of a cut that may "
                             "still change")

    out = ws.export_dir
    out.mkdir(parents=True, exist_ok=True)
    stem = safe_name(name)
    files: dict[str, str] = {}
    if "otio" in formats:
        import to_otio
        files["otio"] = to_otio.write(e, out / f"{stem}.otio")
    if "fcpxml" in formats:
        import to_fcpxml
        files["fcpxml"] = to_fcpxml.write(e, out / f"{stem}.fcpxml")
    if "xml" in formats:
        import to_xmeml
        files["xml"] = to_xmeml.write(e, out / f"{stem}.xml")
    problems = [ln for k, p in files.items() for ln in readback.check(e, k, p)]
    if problems:
        print("ERROR: a written file does not match the edit (a bug in video-export-otio — please report it):")
        print("\n".join(problems))
        return 1
    srt = ws.captions_dir / "captions.srt"
    if srt.exists():
        files["srt"] = Path(shutil.copyfile(srt, out / f"{stem}.srt"))
        if not lock.is_locked(timeline, "captions"):
            e.warnings.append("the captions are not proofread yet (review gate 3): the .srt may still change")
    else:
        e.warnings.append("no captions yet (video-captions): no .srt")

    side = {
        "version": 1, "timeline_revision": timeline.get("revision"), "export_key": export_key(ws, timeline),
        "made_at": datetime.now(UTC).isoformat(timespec="seconds"), "name": name,
        "fps": f"{e.rate.numerator}/{e.rate.denominator}", "frames": e.frames,
        "files": {k: str(p.relative_to(ws.root)) for k, p in files.items()},
        "tracks": [{"name": t.name, "kind": t.kind, "role": t.role, "enabled": t.enabled, "clips": len(t.items)}
                   for t in e.tracks],
        "mix": e.mix, "warnings": e.warnings,
    }
    write_json(out / "export.json", side, schema="export")

    secs = float(e.seconds(e.frames))
    print(f"{name}: {e.width}x{e.height} {float(e.rate):.3f} fps, {int(secs // 60)}:{secs % 60:06.3f} "
          f"({e.frames} frames), {len(e.media)} media files linked in place")
    for t in e.tracks:
        state = "" if t.enabled else "  (muted)"
        print(f"  {t.name:<16} {len(t.items):>4} clips{state}" +
              (f", {len(t.transitions)} transition(s)" if t.transitions else ""))
    print(f"  markers: {len(e.markers)}")
    for k, p in files.items():
        print(f"→ {p.relative_to(ws.root)}" + (f"   for {EDITORS[k]}" if k in EDITORS else "   captions"))
    for w in e.warnings:
        print(f"  warning: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
