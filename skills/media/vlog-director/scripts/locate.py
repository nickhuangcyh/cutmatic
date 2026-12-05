# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Find what the user is pointing at in the rough cut.

    uv run scripts/locate.py 02:14        # output timecode (mm:ss, h:mm:ss or seconds)
    uv run scripts/locate.py c012 S03     # clip ids, scene ids

For each match prints the scene, clip, source clip and range, what is said or shown,
and the neighbouring clips — so a verbal note ("the shot after the sign is too long")
maps to an exact cut.json item.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit import timemap  # noqa: E402
from editkit.jsonio import read_json  # noqa: E402
from footage import Footage  # noqa: E402


def parse_tc(s: str) -> float | None:
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    m = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:\.\d+)?)", s)
    if not m:
        return None
    h, mi, se = m.groups()
    return int(h or 0) * 3600 + int(mi) * 60 + float(se)


def fmt(t: float) -> str:
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m):02d}:{s:04.1f}"


def describe_clip(fx: Footage, c: dict) -> str:
    if c["media"] in fx.assets:
        what = fx.assets[c["media"]].get("title", "")
    elif c.get("shot") or c.get("track") == "overlay":
        what = (fx.describe.get(c.get("shot", "")) or {}).get("summary", "")
    else:
        what = "「" + "".join(w["text"] for w in fx.words.get(c["media"], [])
                             if c["in"] <= (w["start"] + w["end"]) / 2 < c["out"]).strip() + "」"
    kind = "B-roll" if c.get("track") == "overlay" else "main"
    return (f"{fmt(c['at'])}–{fmt(c['at'] + timemap.clip_duration(c))} {c['id']} [{kind}, scene {c.get('scene', '-')}] "
            f"{fx.sid(c['media'])} {c['in']:.2f}-{c['out']:.2f}s {what}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("refs", nargs="+")
    ap.add_argument("--root")
    args = ap.parse_args()
    fx = Footage(args.root)
    if not fx.ws.timeline.exists():
        print("No timeline yet.")
        return 1
    tl = timemap.normalize(read_json(fx.ws.timeline, schema="timeline"))
    clips = tl["clips"]
    main = sorted([c for c in clips if c.get("track", "main") == "main"], key=lambda c: c["at"])
    print(f"timeline revision {tl.get('revision')}, {fmt(tl['settings']['duration'])}")
    for ref in args.refs:
        t = parse_tc(ref)
        if t is not None:
            hits = [c for c in clips if c["at"] - 1e-6 <= t < c["at"] + timemap.clip_duration(c)]
            print(f"\n{ref} ({t:.2f}s):")
        else:
            hits = [c for c in clips if c["id"] == ref or c["id"].startswith(ref + "-") or c.get("scene") == ref]
            print(f"\n{ref}:")
        if not hits:
            print("  nothing there")
            continue
        for c in hits:
            print("  " + describe_clip(fx, c))
        if t is not None or len(hits) == 1:
            m = next((c for c in hits if c.get("track", "main") == "main"), None)
            if m:
                i = main.index(m)
                for label, j in (("before", i - 1), ("after", i + 1)):
                    if 0 <= j < len(main):
                        print(f"    {label}: " + describe_clip(fx, main[j]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
