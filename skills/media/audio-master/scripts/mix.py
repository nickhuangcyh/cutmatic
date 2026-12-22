# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26"]
# ///
"""Mix the video's sound: cleaned voice, natural sound, and the music ducked under talking,
mastered to YouTube loudness.

    uv run scripts/mix.py [--root DIR] [--duck 18] [--music-up 4] [--ambience 12]
                          [--voice light|none|strong] [--jobs N]

Needs the captions locked (review gate 3) and the music placed (music-library place), so
the picture and the music no longer move. Output in `.edit/audio/`: `mix.wav` (48 kHz,
24-bit, −14 LUFS integrated, true peak ≤ −3 dBTP) and `mix.json` (levels used, what was
measured, the timeline it belongs to), plus the cleaned stems (`stems/voice.wav`, `stems/ambience.wav`) for an editor who wants
to remix.

Levels are relative to the voice: music `--duck` dB below it while someone talks (from the
transcript's words, so wind and footsteps never move the music), `--music-up` dB below it
where nobody talks, natural sound `--ambience` dB below it. Then the whole mix is shifted
to −14 LUFS in one linear step (two-pass loudnorm), so the balance stays as set. A level
not given keeps what the user chose on this video's earlier mix, else the channel's
`edit.mix` (metadata.py channel edit), else the built-in default.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import duck  # noqa: E402
import numpy as np  # noqa: E402
from editkit import assets, channel, ffmpeg, lock, timemap  # noqa: E402
from editkit.audio import SR, audio_key, lanes_mix, loudness, render_window, role_of, sound_fades  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

VOICE_REF = -16.0         # LUFS the voice stem is set to before mastering (the mix is shifted later)
TARGET = -14.0            # LUFS, YouTube's playback reference
TRUE_PEAK = -3.0          # dBTP in the master: AAC encoding adds 0.5–1.5 dB (1.5 measured on a voiceover in a 23-min vlog), video-qc allows −1.0
VOICE_CHAIN = {
    # rumble and handling noise out, a light noise reduction that tracks the wind, gentle
    # levelling: natural, never the "underwater" sound of heavy denoising
    "light": "highpass=f=80,afftdn=nr=10:nf=-45:tn=1,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=150",
    "strong": "highpass=f=100,afftdn=nr=20:nf=-40:tn=1,acompressor=threshold=-24dB:ratio=3:attack=6:release=120",
    "none": "",
}
AMBIENCE_CHAIN = "highpass=f=60"
BLOCK = SR * 10
VOICED = 10 ** (-40 / 20)  # 10 ms RMS above −40 dBFS (voice set to −16 LUFS) counts as the voice sounding
DEFAULTS = {"duck": 18.0, "music_up": 4.0, "ambience": 12.0, "voice": "light"}
SETTING = {"duck": "duck_db", "music_up": "music_up_db", "ambience": "ambience_db", "voice": "voice"}
CHOSEN = ("flag", "video")  # sources that mean the user asked for it on this video


def ff(*args: str, what: str) -> subprocess.CompletedProcess:
    r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", *args],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{what} failed: {r.stderr.strip()[-500:]}")
    return r


def key_of(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


# ------------------------------------------------------------------ stems

def clip_stems(ws: Workspace, tl: dict, jobs: int, stems: Path, warnings: list[str]) -> dict[str, Path | None]:
    """voice_raw / ambience_raw: every clip's sound window of that role, summed in place."""
    index = assets.load_media(ws)
    clips = {c["id"]: c for c in tl["clips"]}
    fades = sound_fades(tl)
    cache = ws.edit / "cache" / "audio"
    cache.mkdir(parents=True, exist_ok=True)
    work = {"voice": [], "ambience": []}
    for win in timemap.audio_windows(tl):
        role = role_of(clips[win.clip_id])
        e = index.get(win.media) or {}
        if role not in work or not e.get("audio"):
            continue
        src = str(ws.root / e["path"])
        gain = float((clips[win.clip_id].get("audio") or {}).get("gain_db", 0.0))
        out = cache / f"a-{key_of(src, e.get('fingerprint'), win.src_in, win.src_out, win.speed, gain, fades[win.clip_id])}.wav"
        work[role].append((win, src, e.get("duration") or 0.0, gain, fades[win.clip_id], out, round(win.out_at * SR)))

    def do(job):
        win, src, dur, gain, fade, out, start = job
        return (max(start, 0), out) if out.exists() or render_window(win, src, dur, gain, fade, out) else None

    total = round(tl["settings"]["duration"] * SR)
    result = {}
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for role, js in work.items():
            placed = [r for r in pool.map(do, js) if r]
            if not placed:
                result[role] = None
                continue
            path = stems / f"{role}_raw.wav"
            if lanes_mix(placed, total, path):
                warnings.append(f"{role}: clip sounds overlapping at a J/L cut clipped; lower their audio.gain_db")
            result[role] = path
    return result


def process(src: Path | None, chain: str, out: Path) -> Path | None:
    if src is None:
        return None
    if not chain:
        os.replace(src, out)
        return out
    ff("-i", str(src), "-af", chain, "-c:a", "pcm_s16le", "-ar", str(SR), "-ac", "2", str(out), what=f"processing {out.stem}")
    src.unlink(missing_ok=True)
    return out


_S = re.compile(r"\bS:\s*(-?[\d.]+)")


def loud_part(path: Path) -> float | None:
    """A music block's level where it is loud: the 90th percentile of its 3-second loudness.
    The integrated loudness would let a quiet intro or a long fading ending push the loud
    bars up over the voice."""
    r = ff("-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-", what=f"measuring {path.name}")
    st = [float(x) for x in _S.findall(r.stderr)]
    st = [x for x in st[30:] if x > -70]                 # the first 3 s are still filling the window
    return float(np.percentile(st, 90)) if st else loudness(path)["integrated_lufs"]


def music_blocks(ws: Workspace, tl: dict) -> list[dict]:
    blocks = []
    for m in tl.get("music") or []:
        path = ws.root / m["track"]
        if not path.exists():
            raise SystemExit(f"music file {m['track']} is missing — run music-library place again.")
        blocks.append({**m, "path": path, "loudness": loud_part(path)})
    return blocks


def words_by_media(ws: Workspace, tl: dict) -> dict[str, list[dict]]:
    out = {}
    for mid in {c["media"] for c in tl["clips"]}:
        p = ws.analysis(mid) / "transcript.json"
        if p.exists():
            out[mid] = [w for seg in read_json(p).get("segments", []) for w in seg.get("words", [])]
    return out


# ------------------------------------------------------------------ mixing

class Lane:
    """A 48 kHz stereo s16 WAV placed at a sample offset, read block by block."""

    def __init__(self, path: Path, start: int = 0, gain_db: float = 0.0, ducked: bool = False):
        self.w = wave.open(str(path), "rb")
        self.start, self.end = start, start + self.w.getnframes()
        self.gain = 10 ** (gain_db / 20)
        self.ducked = ducked

    def read(self, b0: int, b1: int) -> tuple[int, np.ndarray] | None:
        lo, hi = max(self.start, b0), min(self.end, b1)
        if hi <= lo:
            return None
        self.w.setpos(lo - self.start)
        x = np.frombuffer(self.w.readframes(hi - lo), dtype="<i2").reshape(-1, 2).astype(np.float32) / 32768
        return lo - b0, x * self.gain


def _add(lanes: list[Lane], b0: int, b1: int) -> np.ndarray:
    acc = np.zeros((b1 - b0, 2), np.float32)
    for lane in lanes:
        got = lane.read(b0, b1)
        if got:
            acc[got[0]:got[0] + len(got[1])] += got[1]
    return acc


def combine(voice: list[Lane], ambience: list[Lane], music: list[Lane], amount: np.ndarray, total: int,
            duck_db: float, up_db: float, out: Path) -> dict:
    """Sum the lanes into a float32 raw file; ducked music follows the curve. Returns the
    voice-over-music balance while talking."""
    pv = pm = 0.0
    talk = 0
    ducked = [m for m in music if m.ducked]
    steady = [m for m in music if not m.ducked]
    with open(out, "wb") as f:
        for b0 in range(0, total, BLOCK):
            b1 = min(total, b0 + BLOCK)
            n = b1 - b0
            vo = _add(voice, b0, b1)
            mu = _add(ducked, b0, b1) * duck.gain_curve(amount, b0 / SR, n, SR, -up_db, -duck_db)[:, None]
            mu += _add(steady, b0, b1) * np.float32(10 ** (-up_db / 20))
            t = (b0 + np.arange(n)) / SR * duck.RATE
            # the balance is measured where the voice actually sounds, not in the pauses
            # between sentences that the ducking bridges
            talking = np.interp(t, np.arange(len(amount)), amount) > 0.99
            hop = SR // 100
            m = n // hop * hop
            rms = np.sqrt((vo[:m].reshape(-1, hop, 2) ** 2).mean(axis=(1, 2)))
            sounding = np.zeros(n, bool)
            sounding[:m] = np.repeat(rms > VOICED, hop)
            talking &= sounding
            if talking.any():
                pv += float((vo[talking] ** 2).sum())
                pm += float((mu[talking] ** 2).sum())
                talk += int(talking.sum())
            f.write((vo + _add(ambience, b0, b1) + mu).astype("<f4").tobytes())
    ratio = 10 * np.log10(pv / pm) if pv > 0 and pm > 0 else None
    return {"voice_over_music_db": round(float(ratio), 1) if ratio is not None else None,
            "speech_seconds": round(talk / SR, 1)}


def master(raw: Path, out: Path) -> None:
    """Two-pass loudnorm to TARGET / TRUE_PEAK, linear when the peaks allow it."""
    inp = ["-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", str(raw)]
    r = ff(*inp, "-af", f"loudnorm=I={TARGET}:TP={TRUE_PEAK}:LRA=20:print_format=json", "-f", "null", "-",
           what="measuring the mix")
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr).group(0))
    af = (f"loudnorm=I={TARGET}:TP={TRUE_PEAK}:LRA=20:linear=true:measured_I={m['input_i']}:"
          f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
          f"offset={m['target_offset']},aresample={SR}")
    tmp = out.with_name(out.stem + ".part.wav")
    ff(*inp, "-af", af, "-c:a", "pcm_s24le", "-ar", str(SR), str(tmp), what="mastering")
    os.replace(tmp, out)


# ------------------------------------------------------------------ settings

def resolve_settings(flags: dict, prev: dict, chan: dict) -> tuple[dict, dict]:
    """Each level from: the command-line flag → this video's earlier mix → the channel's
    `edit.mix` → the built-in default. Returns (values, where each came from) keyed like
    DEFAULTS. An earlier mix only counts where the user chose the value for this video
    (an old mix.json without sources: where it differs from the default)."""
    src = prev.get("source") or {}
    values, sources = {}, {}
    for k, default in DEFAULTS.items():
        name = SETTING[k]
        earlier = name in prev and (src.get(name) in CHOSEN if src else prev[name] != default)
        if flags.get(k) is not None:
            values[k], sources[k] = flags[k], "flag"
        elif earlier:
            values[k], sources[k] = prev[name], "video"
        elif chan.get(name) is not None:
            values[k], sources[k] = chan[name], "channel"
        else:
            values[k], sources[k] = default, "default"
        if not isinstance(default, str):
            values[k] = float(values[k])
    return values, sources


FROM = {"flag": "flag", "video": "kept from the earlier mix", "channel": "channel", "default": "default"}


def describe_settings(values: dict, sources: dict) -> str:
    """One line: every level and where it came from."""
    def show(v):
        return v if isinstance(v, str) else f"{v:g}"
    return "mix settings: " + ", ".join(f"{k.replace('_', '-')} {show(values[k])} ({FROM[sources[k]]})" for k in DEFAULTS)


# ------------------------------------------------------------------ main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--duck", type=float, help="music below the voice while talking (dB; default: channel's, else 18)")
    ap.add_argument("--music-up", type=float, help="music below the voice where nobody talks (dB; default: channel's, else 4)")
    ap.add_argument("--ambience", type=float, help="natural sound below the voice (dB; default: channel's, else 12)")
    ap.add_argument("--voice", choices=list(VOICE_CHAIN), help="voice cleanup (default: channel's, else light)")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()

    ws = Workspace(args.root)
    if not ws.timeline.exists():
        print("No .edit/timeline.json — run this in the footage folder.")
        return 1
    timeline = read_json(ws.timeline, schema="timeline")
    try:
        lock.require(timeline, "captions", skill="audio-master")
    except lock.LockError as ex:
        print(ex)
        return 1
    tl = timemap.normalize(copy.deepcopy(timeline))
    warnings: list[str] = []
    # what the user asked for earlier on this video stays until they ask for something else;
    # where they never did, the channel's preferences (metadata.py channel edit) apply
    adir = ws.edit / "audio"
    prev = (read_json(adir / "mix.json").get("settings") or {}) if (adir / "mix.json").exists() else {}
    chan = channel.edit_prefs(ws).get("mix") or {}
    values, sources = resolve_settings({k: getattr(args, k) for k in DEFAULTS}, prev, chan)
    for k, v in values.items():
        setattr(args, k, v)
    print(describe_settings(values, sources), file=sys.stderr)
    if not tl.get("music"):
        warnings.append("no music on the timeline (music-library place): mixed voice and natural sound only")

    stems = adir / "stems"
    stems.mkdir(parents=True, exist_ok=True)
    print("cutting the clips' sound…", file=sys.stderr)
    raw = clip_stems(ws, tl, args.jobs, stems, warnings)
    print("cleaning the voice…", file=sys.stderr)
    voice = process(raw["voice"], VOICE_CHAIN[args.voice], stems / "voice.wav")
    ambience = process(raw["ambience"], AMBIENCE_CHAIN, stems / "ambience.wav")
    blocks = music_blocks(ws, tl)

    lv = loudness(voice)["integrated_lufs"] if voice else None
    la = loudness(ambience)["integrated_lufs"] if ambience else None
    if voice and lv is None:
        warnings.append("the voice track is silent")
    v_gain = VOICE_REF - lv if lv is not None else 0.0
    lanes_v = [Lane(voice, 0, v_gain)] if voice else []
    lanes_a = [Lane(ambience, 0, VOICE_REF - args.ambience - la)] if ambience and la is not None else []
    lanes_m = []
    for b in blocks:
        if b["loudness"] is None:
            warnings.append(f"music block {b.get('block')} is silent")
            continue
        # every block's loud bars sit at the same level whatever the track; the curve then
        # takes it from `music_up` (nobody talking) down to `duck` while someone talks
        lanes_m.append(Lane(b["path"], round(b["at"] * SR), VOICE_REF - b["loudness"] + float(b.get("gain_db", 0.0)),
                            ducked=b.get("duck_under_voice", True)))
    ranges = duck.speech_ranges(tl, words_by_media(ws, tl))
    seconds = tl["settings"]["duration"]
    amount = duck.duck_amount(ranges, seconds)
    total = round(seconds * SR)
    print(f"mixing {len(lanes_m)} music blocks under {sum(b - a for a, b in ranges):.0f} s of talking…", file=sys.stderr)
    pre = adir / "mix_pre.f32"
    balance = combine(lanes_v, lanes_a, lanes_m, amount, total, args.duck, args.music_up, pre)
    for lane in lanes_v + lanes_a + lanes_m:
        lane.w.close()
    print("mastering…", file=sys.stderr)
    out = adir / "mix.wav"
    master(pre, out)
    pre.unlink(missing_ok=True)
    measured = {**loudness(out), **balance}
    if measured["integrated_lufs"] is not None and abs(measured["integrated_lufs"] - TARGET) > 0.5:
        warnings.append(f"integrated loudness {measured['integrated_lufs']} LUFS, not {TARGET}")
    if measured["true_peak_dbtp"] is not None and measured["true_peak_dbtp"] > TRUE_PEAK + 0.3:
        warnings.append(f"true peak {measured['true_peak_dbtp']} dBTP above {TRUE_PEAK}")
    if balance["voice_over_music_db"] is not None and balance["voice_over_music_db"] < args.duck - 4:
        warnings.append(f"while talking the voice is only {balance['voice_over_music_db']} dB over the music "
                        f"(aimed at {args.duck}): a loud, busy block — lower its gain_db in music.json")
    side = {
        "version": 1, "file": str(out.relative_to(ws.root)), "timeline_revision": timeline.get("revision"),
        "audio_key": audio_key(tl), "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "duration": round(seconds, 3),
        "settings": {"target_lufs": TARGET, "true_peak_max": TRUE_PEAK, "duck_db": args.duck,
                     "music_up_db": args.music_up, "ambience_db": args.ambience, "voice": args.voice,
                     "source": {SETTING[k]: v for k, v in sources.items()}},
        "measured": measured,
        "stems": {k: str(p.relative_to(ws.root)) for k, p in (("voice", voice), ("ambience", ambience)) if p},
        "warnings": warnings,
    }
    write_json(adir / "mix.json", side, schema="mix")
    print(f"{side['file']}: {measured['integrated_lufs']} LUFS, true peak {measured['true_peak_dbtp']} dBTP, "
          f"range {measured['lra']} LU")
    if balance["voice_over_music_db"] is not None:
        print(f"  while talking ({balance['speech_seconds']:.0f} s) the voice is {balance['voice_over_music_db']} dB "
              f"over the music (aimed at {args.duck:g})")
    for w in warnings:
        print(f"  warning: {w}")
    print("Next: video-render --preview, then video-qc on it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
