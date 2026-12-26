"""Sound on the timeline: cut each clip's sound window, sum windows into a lane, measure loudness.

Shared by video-render (the rough cut's original sound) and audio-master (voice, ambience
and music stems for the mix). All lanes are 48 kHz stereo 16-bit WAV.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import uuid
import wave
from pathlib import Path

from . import ffmpeg, timemap

SR = 48000
EDGE_FADE = 0.012            # s, fade at every sound edge so cuts don't click


def sound_fades(timeline: dict) -> dict[str, tuple[float, float]]:
    """Per clip: (fade-in, fade-out) seconds. Transition overlaps become crossfades."""
    fades = {c["id"]: (EDGE_FADE, EDGE_FADE) for c in timeline["clips"]}
    main = [c for c in timeline["clips"] if c.get("track", "main") == "main"]
    for prev, cur in zip(main, main[1:]):
        overlap = prev["at"] + timemap.clip_duration(prev) - cur["at"]
        if overlap > EDGE_FADE:
            fades[prev["id"]] = (fades[prev["id"]][0], overlap)
            fades[cur["id"]] = (overlap, fades[cur["id"]][1])
    return fades


def role_of(clip: dict) -> str:
    return (clip.get("audio") or {}).get("role", "voice" if clip.get("track", "main") == "main" else "mute")


def lanes_mix(windows: list[tuple[int, Path]], total: int, out: Path, block: int = SR * 10) -> int:
    """Sum 48 kHz stereo s16 WAVs placed at sample offsets into one WAV of `total` samples.

    Works block by block, so a 60-minute timeline never sits in memory. Returns the
    number of clipped samples (sums that overflowed 16 bits).
    """
    import numpy as np

    readers = []
    for start, path in sorted(windows):
        w = wave.open(str(path), "rb")
        readers.append([start, start + w.getnframes(), w])
    clipped = 0
    with wave.open(str(out), "wb") as o:
        o.setnchannels(2)
        o.setsampwidth(2)
        o.setframerate(SR)
        for b0 in range(0, total, block):
            b1 = min(total, b0 + block)
            acc = np.zeros((b1 - b0, 2), dtype=np.int32)
            for r in readers:
                s, e, w = r
                if e <= b0 or s >= b1:
                    continue
                lo, hi = max(s, b0), min(e, b1)
                w.setpos(lo - s)
                data = np.frombuffer(w.readframes(hi - lo), dtype="<i2").reshape(-1, 2)
                acc[lo - b0:lo - b0 + len(data)] += data
            over = (acc > 32767) | (acc < -32768)
            clipped += int(over.sum())
            o.writeframes(np.clip(acc, -32768, 32767).astype("<i2").tobytes())
    for _, _, w in readers:
        w.close()
    return clipped


def render_window(win: timemap.AudioWindow, src: str, src_dur: float, gain_db: float,
                  fade: tuple[float, float], out: Path) -> bool:
    """Cut one clip's sound window to a 48 kHz stereo WAV (output-time length)."""
    s_in, s_out = win.src_in, min(win.src_out, src_dur) if src_dur else win.src_out
    if s_out - max(s_in, 0.0) <= 0.01:
        return False
    lead = max(0.0, -s_in) / win.speed                   # j-cut reaching before the source starts
    length = (s_out - max(s_in, 0.0)) / win.speed
    af = []
    if abs(win.speed - 1.0) > 1e-3:
        af.append(f"atempo={win.speed}")
    af += [f"aresample={SR}", "aformat=sample_fmts=s16:channel_layouts=stereo",
           f"afade=t=in:st=0:d={min(fade[0], length / 2):.4f}",
           f"afade=t=out:st={max(0.0, length - min(fade[1], length / 2)):.4f}:d={min(fade[1], length / 2):.4f}"]
    if gain_db:
        af.append(f"volume={gain_db}dB")
    if lead > 0:
        af.append(f"adelay={int(lead * 1000)}:all=1")
    # the same window can be cut twice at once (a clip used twice): each writes its own file
    tmp = out.with_name(f"{out.stem}.{uuid.uuid4().hex[:8]}.part.wav")
    r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
                        "-ss", f"{max(s_in, 0.0):.4f}", "-t", f"{s_out - max(s_in, 0.0):.4f}", "-i", src,
                        "-vn", "-af", ",".join(af), "-c:a", "pcm_s16le", "-ar", str(SR), "-ac", "2", str(tmp)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"sound of {win.clip_id} failed: {r.stderr.strip()[-400:]}")
    os.replace(tmp, out)
    return True


_I = re.compile(r"I:\s+(-?[\d.]+|-inf) LUFS")
_LRA = re.compile(r"LRA:\s+(-?[\d.]+) LU")
_TP = re.compile(r"Peak:\s+(-?[\d.]+|-inf) dBFS")


def loudness(path: str | Path, stream: str | None = None) -> dict:
    """EBU R128 of a file's (first) audio: integrated LUFS, true peak dBTP, loudness range LU.

    None for a value ffmpeg could not measure (silence gives -inf / no reading)."""
    cmd = [ffmpeg.require("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path)]
    if stream:
        cmd += ["-map", stream]
    cmd += ["-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    summary = r.stderr[r.stderr.rfind("Summary:"):]

    def num(rx):
        m = rx.search(summary)
        return None if not m or m.group(1) == "-inf" else float(m.group(1))
    return {"integrated_lufs": num(_I), "true_peak_dbtp": num(_TP), "lra": num(_LRA)}


def audio_key(timeline: dict) -> str:
    """Fingerprint of everything a mix depends on: clip sound, music, length. A render or a
    qc report made from a mix with another key is out of date."""
    clips = [{k: c.get(k) for k in ("id", "media", "in", "out", "at", "speed", "track", "audio")}
             for c in timeline.get("clips", [])]
    parts = [clips, timeline.get("music") or [], round(timeline.get("settings", {}).get("duration", 0.0), 3)]
    if timeline.get("mix"):                              # absent on older projects, whose keys stay as they were
        parts.append(timeline["mix"])
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]
