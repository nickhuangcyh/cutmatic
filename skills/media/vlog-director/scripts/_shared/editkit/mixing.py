"""How loud everything is meant to be: the levels, the clean-up chains and where each setting
comes from. audio-master mixes with these; video-studio plays the timeline with the same
numbers, so what the user hears while editing is what the mix will sound like.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from . import ffmpeg
from .audio import loudness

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
DEFAULTS = {"duck": 18.0, "music_up": 4.0, "ambience": 12.0, "voice": "light"}
SETTING = {"duck": "duck_db", "music_up": "music_up_db", "ambience": "ambience_db", "voice": "voice"}
CHOSEN = ("flag", "video")  # sources that mean the user asked for it on this video


_S = re.compile(r"\bS:\s*(-?[\d.]+)")


def loud_part(path: Path) -> float | None:
    """A music block's level where it is loud: the 90th percentile of its 3-second loudness.
    The integrated loudness would let a quiet intro or a long fading ending push the loud
    bars up over the voice."""
    import numpy as np

    r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-nostats", "-i", str(path),
                        "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"measuring {path.name} failed: {r.stderr.strip()[-500:]}")
    st = [float(x) for x in _S.findall(r.stderr)]
    st = [x for x in st[30:] if x > -70]                 # the first 3 s are still filling the window
    return float(np.percentile(st, 90)) if st else loudness(path)["integrated_lufs"]


def resolve_settings(flags: dict, prev: dict, chan: dict, mine: dict | None = None) -> tuple[dict, dict]:
    """Each level from: the command-line flag → `mine`, the timeline's own `mix` (set in the Studio
    or by an earlier flag) → this video's earlier mix → the channel's `edit.mix` → the built-in default. Returns (values, where each came from) keyed like
    DEFAULTS. An earlier mix only counts where the user chose the value for this video
    (an old mix.json without sources: where it differs from the default)."""
    src = prev.get("source") or {}
    values, sources = {}, {}
    for k, default in DEFAULTS.items():
        name = SETTING[k]
        earlier = name in prev and (src.get(name) in CHOSEN if src else prev[name] != default)
        if flags.get(k) is not None:
            values[k], sources[k] = flags[k], "flag"
        elif (mine or {}).get(name) is not None:
            values[k], sources[k] = mine[name], "video"
        elif earlier:
            values[k], sources[k] = prev[name], "video"
        elif chan.get(name) is not None:
            values[k], sources[k] = chan[name], "channel"
        else:
            values[k], sources[k] = default, "default"
        if not isinstance(default, str):
            values[k] = float(values[k])
    return values, sources


FROM = {"flag": "flag", "video": "chosen for this video", "channel": "channel", "default": "default"}


def describe_settings(values: dict, sources: dict) -> str:
    """One line: every level and where it came from."""
    def show(v):
        return v if isinstance(v, str) else f"{v:g}"
    return "mix settings: " + ", ".join(f"{k.replace('_', '-')} {show(values[k])} ({FROM[sources[k]]})" for k in DEFAULTS)
