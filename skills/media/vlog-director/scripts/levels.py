# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26"]
# ///
"""Profile a clip's voice level over time to find a passer-by talking close to the mic;
or (`speech`) measure how loud each talking item of the cut is and suggest its gain.

    uv run scripts/levels.py DJI_0106                 # media id (short or full) or a file path
    uv run scripts/levels.py DJI_0106 --from 2 --to 12 --step 0.25 [--json] [--root DIR]
    uv run scripts/levels.py speech [--target -19] [--items c011,c041] [--apply] [--json] [--root DIR]

`speech` (before showing a rough cut): the integrated loudness (EBU R128, ffmpeg ebur128)
of each speech item's main-track clips in the current timeline, read from the clip's
source file at the clip's in/out. Items more than 4.5 LU under the target get a suggested
`gain_db` = min(16, round(target − I)), so a quiet selfie can be judged next to a close
voiceover (−18 LUFS against −26…−38 is common). `--apply` writes it into the cut.json
items that have no `gain_db` yet; then run build.py. Once the cut was edited in the
Studio or its picture is locked, it changes the timeline instead, as one step the user can
undo, and nothing has to be built again. Only raises, never lowers.

`--from`/`--to` only narrow what is shown; the levels are always judged on the whole clip.

When a stranger films the vlogger, the stranger's voice sits next to the camera mic and
is much louder than the vlogger's a few metres away. Muting the whole clip feels broken;
the fix is to use only the part where the stranger is silent. This script shows where.

How it decides (a heuristic, not speaker recognition):
1. Decode the sound as mono 16 kHz and measure, every `--step` seconds, the level in the
   speech band (300–3400 Hz, by FFT), in dBFS. Wind rumble and hiss mostly fall outside it.
2. Frames more than 6 dB over the quiet floor (10th percentile) count as voiced. The
   clip's typical speaker level is the median of the voiced frames that are not far
   above the quietest voiced ones (the 25th percentile + 10 dB), so a loud passer-by who
   talks for half the clip doesn't become "typical".
3. Frames at least 8 dB over the typical level are loud; quieter gaps of up to 1 s
   between them are bridged (a breath between two phrases). Runs of at least 0.5 s are
   marked LOUD — most likely a voice near the mic. Shorter ones are listed as blips
   (a cough, a bump) and are kept out of clean ranges too.
4. Clean ranges are the stretches of at least 1 s that keep a 0.25 s margin from every
   loud frame. Use them as a picture item's `in`/`out`; if none is long enough, drop
   the clip.

Only reads the clip; writes nothing (except `speech --apply`).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "_shared")]
from editkit import ffmpeg, ops  # noqa: E402
from editkit.jsonio import read_json  # noqa: E402
from editkit.paths import Workspace, short_id  # noqa: E402

SR = 16000
BAND = (300.0, 3400.0)
FLOOR_DB = -90.0
VOICED_OVER_FLOOR = 6.0     # dB over the 10th percentile → voiced
LOUD_OVER_TYPICAL = 8.0     # dB over the typical speaker level → LOUD
VOICE_SPREAD = 10.0         # dB: voiced frames this far over the quietest voices aren't "typical"
BRIDGE = 1.0                # s, quieter gaps up to this long inside a loud stretch are bridged
MIN_LOUD = 0.5              # s, a LOUD run lasts at least this long
MIN_CLEAN = 1.0             # s, shortest clean range worth suggesting
MARGIN = 0.25               # s kept clear of a loud frame on each side


def resolve(ref: str, root: str | None) -> Path:
    """A file path, or a media id (full or short) from `.edit/media/index.json`."""
    p = Path(ref)
    if p.is_file():
        return p
    ws = Workspace(root)
    if not ws.media_index.exists():
        raise SystemExit(f"{ref}: no such file, and no .edit/media/index.json to look the id up in")
    for m in read_json(ws.media_index)["media"]:
        if ref in (m["id"], short_id(m["id"])):
            return ws.root / m["path"]
    raise SystemExit(f"{ref}: not a file or a media id in {ws.media_index}")


def decode(path: Path):
    """The clip's sound as mono 16 kHz float samples."""
    import numpy as np

    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0


def band_levels(samples, step: float = 0.25, band: tuple[float, float] = BAND) -> list[float]:
    """Speech-band RMS level in dBFS for each `step`-second frame (a last partial frame too)."""
    import numpy as np

    n = max(1, int(round(step * SR)))
    out = []
    for i in range(0, len(samples), n):
        x = samples[i:i + n]
        if len(x) < n // 2 and out:
            break
        spec = np.fft.rfft(x * np.hanning(len(x)), n=n)
        freqs = np.fft.rfftfreq(n, 1 / SR)
        sel = (freqs >= band[0]) & (freqs <= band[1])
        # Parseval with the Hann window's power (mean w² = 3/8): band RMS of the frame
        power = 2.0 * np.sum(np.abs(spec[sel]) ** 2) / (len(x) ** 2 * 0.375)
        out.append(max(FLOOR_DB, 10 * np.log10(power + 1e-20)))
    return out


def analyse(levels: list[float], step: float, offset: float = 0.0, duration: float | None = None) -> dict:
    """Typical speaker level, LOUD runs, short blips and clean ranges (seconds into the clip)."""
    import numpy as np

    lv = np.asarray(levels, dtype=float)
    floor = float(np.percentile(lv, 10))
    voiced = lv[lv > floor + VOICED_OVER_FLOOR]
    if len(voiced):
        base = voiced[voiced <= np.percentile(voiced, 25) + VOICE_SPREAD]
        typical = float(np.median(base))
    else:
        typical = float(np.median(lv))
    loud = lv >= typical + LOUD_OVER_TYPICAL
    # bridge short dips inside a loud stretch (a breath between two phrases)
    gap = max(1, int(round(BRIDGE / step)))
    idx = np.flatnonzero(loud)
    for a, b in zip(idx, idx[1:]):
        if 1 < b - a <= gap + 1:
            loud[a:b] = True
    runs, i = [], 0
    while i < len(loud):
        if loud[i]:
            j = i
            while j < len(loud) and loud[j]:
                j += 1
            runs.append((i, j))
            i = j
        else:
            i += 1
    t = lambda k: round(offset + k * step, 3)  # noqa: E731
    long_runs = [(a, b) for a, b in runs if (b - a) * step >= MIN_LOUD - 1e-9]
    blips = [(a, b) for a, b in runs if (b - a) * step < MIN_LOUD - 1e-9]
    end = offset + (duration if duration is not None else len(lv) * step)
    clean, cur = [], offset
    for a, b in runs:
        s, e = offset + a * step - MARGIN, offset + b * step + MARGIN
        if s - cur >= MIN_CLEAN - 1e-9:
            clean.append([round(cur, 3), round(s, 3)])
        cur = max(cur, e)
    if end - cur >= MIN_CLEAN - 1e-9:
        clean.append([round(cur, 3), round(end, 3)])
    return {
        "floor_db": round(floor, 1),
        "typical_db": round(typical, 1),
        "loud": [{"start": t(a), "end": t(b), "peak_db": round(float(lv[a:b].max()), 1)} for a, b in long_runs],
        "blips": [{"start": t(a), "end": t(b), "peak_db": round(float(lv[a:b].max()), 1)} for a, b in blips],
        "clean": clean,
    }


def window(res: dict, start: float = 0.0, end: float | None = None) -> dict:
    """Keep what overlaps [start, end); clean ranges are cut to it (and still ≥ MIN_CLEAN)."""
    hi = float("inf") if end is None else end
    keep = lambda rs: [r for r in rs if r["end"] > start and r["start"] < hi]  # noqa: E731
    clean = [[max(s, start), min(e, hi)] for s, e in res["clean"]]
    clean = [[round(s, 3), round(e, 3)] for s, e in clean if e - s >= MIN_CLEAN - 1e-9]
    return {**res, "loud": keep(res["loud"]), "blips": keep(res["blips"]), "clean": clean}


def bar(db: float, lo: float = -70.0, hi: float = -10.0, width: int = 30) -> str:
    k = int(round((min(max(db, lo), hi) - lo) / (hi - lo) * width))
    return "#" * k


# ------------------------------------------------------------------ speech loudness of the cut

TARGET_LUFS = -19.0     # where a talking item should sit in the rough cut (a close voiceover is about −18)
SLACK = 4.5             # LU under the target that is still fine
MAX_GAIN = 16.0         # dB; more than this only raises the noise
MIN_CLIP = 0.4          # s; shorter clips don't give a loudness reading


def loudness(path: Path, start: float, end: float) -> float | None:
    """Integrated loudness (LUFS) of [start, end) s of a file's sound; None when silent or unreadable."""
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-nostats", "-ss", f"{start:.3f}",
           "-t", f"{max(0.0, end - start):.3f}", "-i", str(path), "-vn", "-af", "ebur128", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    if not found:
        return None
    v = float(found[-1])
    return v if v > -70 else None


def suggest_gain(lufs: float | None, target: float = TARGET_LUFS, slack: float = SLACK,
                 max_gain: float = MAX_GAIN) -> int:
    """dB to add so an item `lufs` loud reaches the target; 0 when close enough (or silent)."""
    if lufs is None or lufs >= target - slack:
        return 0
    return int(min(max_gain, round(target - lufs)))


def talking_items(cut: dict) -> dict[str, dict]:
    """cut.json items whose sound is talking: speech items and picture items with `audio: voice`."""
    return {it["id"]: it for sc in cut.get("scenes", []) for it in sc.get("items", [])
            if it.get("id") and ("say" in it or it.get("audio") == "voice")}


def measure(tl: dict, cut: dict, source: Callable[[str], Path | None],
            loud: Callable[[Path, float, float], float | None] = loudness, target: float = TARGET_LUFS,
            slack: float = SLACK, max_gain: float = MAX_GAIN, only: set[str] | None = None) -> list[dict]:
    """One row per talking item: its loudness (duration-weighted over its clips, before its
    current gain), the gain it has, and the gain suggested on top of nothing."""
    items = talking_items(cut)
    clips: dict[str, list[dict]] = {}
    for c in tl.get("clips", []):
        base = c["id"].split("-")[0]
        if c.get("track", "main") == "main" and base in items and (not only or base in only) \
                and c["out"] - c["in"] >= MIN_CLIP:
            clips.setdefault(base, []).append(c)
    rows = []
    for iid, cs in clips.items():
        total = acc = 0.0
        for c in cs:
            path = source(c["media"])
            v = loud(path, c["in"], c["out"]) if path else None
            if v is not None:
                d = c["out"] - c["in"]
                total, acc = total + d, acc + d * v
        lufs = round(acc / total, 1) if total else None
        has = items[iid].get("gain_db")
        if on_timeline(tl):
            has = next((g for c in cs if (g := (c.get("audio") or {}).get("gain_db"))), None)
        heard = None if lufs is None else lufs + float(has or 0)
        rows.append({"id": iid, "why": items[iid].get("why", ""), "seconds": round(sum(c["out"] - c["in"] for c in cs), 1),
                     "lufs": lufs, "gain_db": has, "suggest": suggest_gain(lufs, target, slack, max_gain),
                     "still_quiet": has is not None and suggest_gain(heard, target, slack, max_gain) > 0})
    return rows


def apply_gains(cut_path: Path, gains: dict[str, int]) -> list[str]:
    """Write `gain_db` into the cut.json items that have none; keeps ids, order and indentation."""
    text = cut_path.read_text(encoding="utf-8")
    cut = json.loads(text)
    m = re.search(r"\n([ \t]+)\S", text)
    indent = None if m is None else ("\t" if "\t" in m.group(1) else len(m.group(1)))
    done = []
    for it in talking_items(cut).values():
        if it["id"] in gains and gains[it["id"]] > 0 and "gain_db" not in it:
            it["gain_db"] = gains[it["id"]]
            done.append(it["id"])
    if done:
        cut_path.write_text(json.dumps(cut, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")
    return done


def on_timeline(tl: dict) -> bool:
    """Is the timeline, not cut.json, what the video is made from now?"""
    return bool(tl.get("edited") or (tl.get("lock") or {}).get("picture"))


def clip_gains(tl: dict, gains: dict[str, int]) -> list[dict]:
    """The commands that give each talking item's clips its gain."""
    return [{"op": "set_clip_audio", "clip": c["id"], "gain_db": gains[c["id"].split("-")[0]]} for c in tl["clips"]
            if c.get("track", "main") == "main" and c["id"].split("-")[0] in gains and not (c.get("audio") or {}).get("gain_db")]


def speech_main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="levels.py speech",
                                 description="Loudness of each talking item of the cut, and the gain_db to raise the quiet ones.")
    ap.add_argument("--target", type=float, default=TARGET_LUFS, help=f"LUFS (default {TARGET_LUFS:g})")
    ap.add_argument("--slack", type=float, default=SLACK, help=f"LU under the target that is fine (default {SLACK:g})")
    ap.add_argument("--max-gain", type=float, default=MAX_GAIN, help=f"dB (default {MAX_GAIN:g})")
    ap.add_argument("--items", help="only these item ids, comma-separated")
    ap.add_argument("--apply", action="store_true", help="write the suggested gain_db into cut.json items that have none")
    ap.add_argument("--root", default=None, help="footage folder (default: find .edit/ upward)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    ws = Workspace(a.root)
    cut_path = ws.edit / "plan" / "cut.json"
    if not ws.timeline.exists() or not cut_path.exists():
        raise SystemExit("Needs .edit/plan/cut.json and a built timeline — run build.py first.")
    if cut_path.stat().st_mtime > ws.timeline.stat().st_mtime + 1:
        print("note: cut.json is newer than timeline.json — run build.py first for current numbers")
    tl = read_json(ws.timeline)
    cut = json.loads(cut_path.read_text(encoding="utf-8"))
    index = {m["id"]: m for m in read_json(ws.media_index)["media"]} if ws.media_index.exists() else {}

    def source(mid: str) -> Path | None:
        m = index.get(mid) or {}
        for key in ("path", "proxy"):
            if m.get(key) and (ws.root / m[key]).exists():
                return ws.root / m[key]
        return None

    only = set(a.items.split(",")) if a.items else None
    rows = measure(tl, cut, source, target=a.target, slack=a.slack, max_gain=a.max_gain, only=only)
    if a.json:
        print(json.dumps({"target": a.target, "items": rows}, ensure_ascii=False, indent=2))
    else:
        print(f"target {a.target:g} LUFS; items under {a.target - a.slack:g} get a gain (at most +{a.max_gain:g} dB)\n")
        print(f"{'item':<7}{'sec':>6}{'LUFS':>8}{'gain now':>10}{'suggest':>9}  why")
        for r in rows:
            lu = "silent" if r["lufs"] is None else f"{r['lufs']:.1f}"
            now = "—" if r["gain_db"] is None else f"{r['gain_db']:+g}"
            sug = (f"+{r['suggest']}" if r["suggest"] and r["gain_db"] is None else
                   "still low" if r["still_quiet"] else "")
            print(f"{r['id']:<7}{r['seconds']:>6.1f}{lu:>8}{now:>10}{sug:>9}  {r['why'][:40]}")
    todo = {r["id"]: r["suggest"] for r in rows if r["suggest"] and r["gain_db"] is None}
    if not a.apply:
        if todo:
            print(f"\n{len(todo)} quiet items. --apply " + ("raises them on the timeline." if on_timeline(tl) else
                  "writes their gain_db into cut.json; then build.py and render."))
        return 0
    if on_timeline(tl):
        steps = clip_gains(tl, todo)
        if steps:
            ops.apply(ws, steps, by="agent", label="raise the quiet talking")
        print(f"\nraised {len(steps)} clips on the timeline: {', '.join(s['clip'] for s in steps) or '—'}"
              + (" (one step in the Studio: undo takes it back)" if steps else ""))
        return 0
    done = apply_gains(cut_path, todo)
    print(f"\nwrote gain_db to {len(done)} items: {', '.join(done) or '—'}" + ("; now run build.py" if done else ""))
    return 0


def main() -> None:
    if sys.argv[1:2] == ["speech"]:
        raise SystemExit(speech_main(sys.argv[2:]))
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("clip", help="media id (short or full) or a file path; or `speech` (levels.py speech --help)")
    ap.add_argument("--from", dest="start", type=float, default=0.0, help="seconds into the clip")
    ap.add_argument("--to", dest="end", type=float, default=None, help="seconds into the clip")
    ap.add_argument("--step", type=float, default=0.25, help="frame length in seconds (default 0.25)")
    ap.add_argument("--root", default=None, help="footage folder (default: find .edit/ upward)")
    ap.add_argument("--json", action="store_true", help="print JSON instead of the table")
    a = ap.parse_args()

    path = resolve(a.clip, a.root)
    samples = decode(path)                 # the whole clip: the typical level needs all of it
    if not len(samples):
        raise SystemExit(f"{path.name}: no sound")
    levels = band_levels(samples, a.step)
    res = window(analyse(levels, a.step, 0.0, len(samples) / SR), a.start, a.end)
    frames = [(round(i * a.step, 3), d) for i, d in enumerate(levels)]
    frames = [(t, d) for t, d in frames if a.start <= t + 1e-9 and (a.end is None or t < a.end - 1e-9)]
    times, levels = [t for t, _ in frames], [d for _, d in frames]

    if a.json:
        print(json.dumps({"clip": path.name, "step": a.step, "band_hz": list(BAND), **res,
                          "frames": [{"t": t, "db": round(d, 1)} for t, d in zip(times, levels)]},
                         ensure_ascii=False, indent=2))
        return

    in_loud = lambda t: any(r["start"] <= t < r["end"] for r in res["loud"])  # noqa: E731
    in_blip = lambda t: any(r["start"] <= t < r["end"] for r in res["blips"])  # noqa: E731
    print(f"{path.name}  speech band {BAND[0]:.0f}–{BAND[1]:.0f} Hz, {a.step:g} s steps")
    print(f"floor {res['floor_db']} dBFS · typical speaker {res['typical_db']} dBFS · "
          f"LOUD = ≥ {LOUD_OVER_TYPICAL:g} dB over typical for ≥ {MIN_LOUD:g} s\n")
    for t, d in zip(times, levels):
        mark = "  LOUD" if in_loud(t) else ("  loud blip" if in_blip(t) else "")
        print(f"{t:7.2f}s {d:6.1f}  {bar(d):<30}{mark}")
    print()
    for r in res["loud"]:
        print(f"LOUD (near-mic voice? passer-by) {r['start']:.2f}–{r['end']:.2f} s, peak {r['peak_db']} dBFS")
    for r in res["blips"]:
        print(f"loud blip {r['start']:.2f}–{r['end']:.2f} s, peak {r['peak_db']} dBFS (cough, bump?)")
    if not res["loud"] and not res["blips"]:
        print("No loud runs: the level is even.")
    if res["clean"]:
        print("Clean ranges (in/out): " + ", ".join(f"{s:.2f}–{e:.2f} s" for s, e in res["clean"]))
    else:
        print(f"No clean range of ≥ {MIN_CLEAN:g} s here — use another part, or drop the clip rather than mute it.")


if __name__ == "__main__":
    main()
