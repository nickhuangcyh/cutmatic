# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "jsonschema>=4.22",
#   "opencc-python-reimplemented>=0.1.7",
#   "numpy>=1.26",
# ]
# ///
"""Add a line Whisper missed (that the user confirms was said), or remove one added before.

    uv run scripts/patch.py add --media ID --at 1.0-2.6 --text "在這邊躲雨" [--root DIR]
    uv run scripts/patch.py remove --media ID --segment s9000 [--root DIR]

`--media` takes a media id or the clip's file name (DJI_0113.MP4 or DJI_0113). `--at`
is in source seconds of that clip. The line becomes a segment with `added_by:
"user-confirmed"`; its words (one per CJK character, else one per space-separated word)
are spread evenly over the span and get ids from w90000 up, so they never collide with
Whisper's. transcribe.py keeps these segments when it re-transcribes the clip. `remove`
only removes segments that were added this way.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_shared"))
sys.path.insert(0, str(HERE))
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402
from transcribe import write_txt  # noqa: E402

ADDED_BY = "user-confirmed"
FIRST_WORD = 90000
FIRST_SEGMENT = 9000
_CJK = "㐀-鿿豈-﫿"
_TOKEN = re.compile(rf"[{_CJK}]|[^\s{_CJK}]+")
_PUNCT = re.compile(r"^[\W_]+$")


def split_words(text: str) -> list[str]:
    """One word per CJK character, one per space-separated run otherwise; punctuation joins the word before."""
    out: list[str] = []
    for t in _TOKEN.findall(text):
        if out and _PUNCT.match(t):
            out[-1] += t
        else:
            out.append(t)
    return out


def parse_span(at: str) -> tuple[float, float]:
    """'1.0-2.6' -> (1.0, 2.6)."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*", at)
    if not m or float(m[1]) >= float(m[2]):
        raise ValueError(f"--at must be START-END in seconds with START < END, got {at!r}")
    return float(m[1]), float(m[2])


def resolve_media(ws: Workspace, name: str) -> tuple[str, float | None]:
    """(media id, duration) from an id, a file name or a file stem."""
    key = name.lower()
    for m in read_json(ws.media_index)["media"] if ws.media_index.exists() else []:
        p = Path(m.get("path", ""))
        if key in (m["id"].lower(), p.name.lower(), p.stem.lower()):
            return m["id"], m.get("duration")
    if (ws.analysis(name) / "transcript.json").exists():
        return name, None
    raise LookupError(f"no transcript for {name!r}; run transcribe.py first or check the clip name")


def _next(ids: list[str], tag: str, first: int) -> int:
    nums = [int(i.rsplit(":", 1)[-1][1:]) for i in ids if re.search(rf":{tag}\d+$", i)]
    return max([first - 1, *nums]) + 1


def add_line(doc: dict, start: float, end: float, text: str, added_by: str = ADDED_BY) -> dict:
    """Insert a hand-added segment into a transcript in time order; returns the new segment."""
    words = split_words(text.strip())
    if not words:
        raise ValueError("--text is empty")
    media = doc["media"]
    segs = doc["segments"]
    w0 = _next([w["id"] for s in segs for w in s["words"]], "w", FIRST_WORD)
    s0 = _next([s["id"] for s in segs], "s", FIRST_SEGMENT)
    step = (end - start) / len(words)
    seg = {"id": f"{media}:s{s0:04d}", "start": round(start, 3), "end": round(end, 3), "text": text.strip(),
           "words": [{"id": f"{media}:w{w0 + k:05d}", "start": round(start + k * step, 3),
                      "end": round(start + (k + 1) * step, 3), "text": w} for k, w in enumerate(words)],
           "added_by": added_by}
    at = next((i for i, s in enumerate(segs) if s["start"] > start), len(segs))
    segs.insert(at, seg)
    return seg


def remove_line(doc: dict, segment: str) -> dict:
    """Remove a hand-added segment (full id or the short sNNNN); Whisper's own segments are refused."""
    sid = segment if ":" in segment else f"{doc['media']}:{segment}"
    seg = next((s for s in doc["segments"] if s["id"] == sid), None)
    if seg is None:
        raise LookupError(f"no segment {sid}")
    if not seg.get("added_by"):
        raise ValueError(f"{sid} came from transcription, not patch.py; only added lines can be removed")
    doc["segments"].remove(seg)
    return seg


def save(path: Path, doc: dict) -> None:
    write_json(path, doc, schema="transcript")
    write_txt(path.with_name("transcript.txt"), doc["media"], doc["segments"])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="add a line the user confirms was said")
    a.add_argument("--media", required=True)
    a.add_argument("--at", required=True, help="START-END in source seconds, e.g. 1.0-2.6")
    a.add_argument("--text", required=True)
    r = sub.add_parser("remove", help="remove a line added with `add`")
    r.add_argument("--media", required=True)
    r.add_argument("--segment", required=True, help="segment id, e.g. s9000")
    for p in (a, r):
        p.add_argument("--root")
    args = ap.parse_args()

    ws = Workspace(args.root)
    try:
        media, duration = resolve_media(ws, args.media)
        path = ws.analysis(media) / "transcript.json"
        if not path.exists():
            raise LookupError(f"no transcript for {media}; run transcribe.py first")
        doc = read_json(path)
        if args.cmd == "add":
            start, end = parse_span(args.at)
            if duration and end > duration + 0.05:
                raise ValueError(f"--at ends at {end}s but {media} is {duration:.2f}s long")
            seg = add_line(doc, start, end, args.text)
            print(f"added {seg['id']} [{start:.2f}-{end:.2f}] {seg['text']} ({len(seg['words'])} words)")
        else:
            seg = remove_line(doc, args.segment)
            print(f"removed {seg['id']} {seg['text']}")
    except (LookupError, ValueError) as e:
        print(f"error: {e}")
        return 1
    save(path, doc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
