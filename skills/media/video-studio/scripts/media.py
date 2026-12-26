"""Files the player streams: 720p pictures, clip sound cleaned the way the mix cleans it,
waveforms, thumbnails. Made on first use, kept in `.edit/cache/studio/` (safe to delete)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
import uuid
from pathlib import Path

from editkit import assets, audio, ffmpeg, mixing
from editkit.jsonio import read_json, write_json
from editkit.paths import Workspace

SR = audio.SR
BYTES = 4                     # one stereo s16 sample
PEAK_RATE = 50                # waveform points per second
MAX_H = 720
VERSION = 2


class NotFound(LookupError):
    pass


def _key(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _stamp(p: Path) -> str:
    st = p.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


class Media:
    def __init__(self, ws: Workspace):
        self.ws = ws
        self.dir = ws.edit / "cache" / "studio"
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        self._ffmpeg = threading.Semaphore(max(2, (os.cpu_count() or 4) // 2))

    def _make(self, out: Path, args) -> Path:
        """Run ffmpeg once per file however many requests ask for it."""
        if out.exists():
            return out
        with self._guard:
            lk = self._locks.setdefault(str(out), threading.Lock())
        with lk:
            if out.exists():
                return out
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_name(f"{out.stem}.{uuid.uuid4().hex[:8]}.part{out.suffix}")
            with self._ffmpeg:
                r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
                                    *args, str(tmp)], capture_output=True, text=True)
            if r.returncode != 0:
                tmp.unlink(missing_ok=True)
                raise RuntimeError(f"{out.name}: {r.stderr.strip()[-400:]}")
            os.replace(tmp, out)
        return out

    def _entry(self, mid: str) -> dict:
        e = assets.load_media(self.ws).get(mid)
        if e is None:
            raise NotFound(mid)
        return e

    # ------------------------------------------------------------------ picture

    def picture(self, mid: str) -> Path:
        """An H.264 file of at most 720p a browser decodes easily: the proxy (the pixelated one for a
        redacted clip), else one made here (generated clips such as 4K route maps have none)."""
        e = assets.picture_entry(self.ws, self._entry(mid))
        if e.get("proxy") and (self.ws.root / e["proxy"]).exists():
            return self.ws.root / e["proxy"]
        src = self.ws.root / e["path"]
        if not src.exists():
            raise NotFound(mid)
        enc = (["-c:v", "h264_videotoolbox", "-b:v", "5M", "-allow_sw", "1"] if sys.platform == "darwin" else
               ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"])
        return self._make(self.dir / "picture" / f"{_key(VERSION, str(src), _stamp(src))}.mp4", [
            "-i", str(src), "-map", "0:v:0", "-an", "-sn", "-dn",
            "-vf", f"scale='if(gt(iw,ih),-2,min({MAX_H},iw))':'if(gt(iw,ih),min({MAX_H},ih),-2)',format=yuv420p",
            *enc, "-g", "15", "-bf", "0", "-movflags", "+faststart"])

    def thumb(self, mid: str, t: float) -> Path:
        src = self.picture(mid)
        t = round(max(t, 0.0), 1)
        return self._make(self.dir / "thumb" / f"{_key(VERSION, str(src), _stamp(src), t)}.jpg", [
            "-ss", f"{t}", "-i", str(src), "-frames:v", "1", "-vf", "scale=-2:90", "-q:v", "5"])

    # ------------------------------------------------------------------ sound

    def sound(self, sid: str) -> Path:
        """Raw 48 kHz stereo s16 of a whole clip (or music block), processed for its role."""
        mid, *rest = sid.split("~")
        fmt = ["-vn", "-f", "s16le", "-ar", str(SR), "-ac", "2"]
        if mid == "music":
            blocks = read_json(self.ws.timeline).get("music") or []
            k = int(rest[0]) if rest and rest[0].isdigit() else -1
            src = (self.ws.root / blocks[k]["track"]).resolve() if 0 <= k < len(blocks) else None
            if src is None or not src.is_relative_to(self.ws.root.resolve()) or not src.exists():
                raise NotFound(sid)
            import view
            if sid != view.music_sound(k, src):            # the page asks for the block as it was a moment ago
                raise NotFound(sid)
            return self._make(self.dir / "sound" / f"{_key(VERSION, str(src), _stamp(src))}.s16", ["-i", str(src), *fmt])
        try:
            role, speed, gain = rest[0], float(rest[1]), float(rest[2])
        except (IndexError, ValueError):
            raise NotFound(sid) from None
        if role not in ("voice", "ambience") or not 0.05 <= speed <= 20 or not -90 <= gain <= 60:
            raise NotFound(sid)
        src = self.ws.root / self._entry(mid)["path"]          # the original's sound, never the proxy's AAC
        if not src.exists():
            raise NotFound(mid)
        chain = mixing.VOICE_CHAIN[self.voice_cleanup()] if role == "voice" else mixing.AMBIENCE_CHAIN
        af = [f"atempo={speed}"] if abs(speed - 1) > 1e-3 else []
        af += [f"aresample={SR}:async=1:first_pts=0", "aformat=sample_fmts=s16:channel_layouts=stereo"]
        af += [f"volume={gain}dB"] if gain else []
        af += [chain] if chain else []
        return self._make(self.dir / "sound" / f"{_key(VERSION, str(src), _stamp(src), af)}.s16",
                          ["-i", str(src), "-map", "0:a:0", "-af", ",".join(af), *fmt])

    def voice_cleanup(self) -> str:
        import view
        return view.mix_settings(self.ws, read_json(self.ws.timeline))["voice"]

    def peaks(self, sid: str) -> bytes:
        """One byte (0–255) per 1/50 s: the loudest sample there."""
        import numpy as np

        src = self.sound(sid)
        out = src.with_suffix(".peaks")
        if not out.exists():
            x = np.abs(np.fromfile(src, dtype="<i2").astype(np.int32))
            hop = SR // PEAK_RATE * 2
            x = np.pad(x, (0, -len(x) % hop)).reshape(-1, hop).max(axis=1) if len(x) else x
            tmp = out.with_name(f"{out.name}.{uuid.uuid4().hex[:8]}")
            tmp.write_bytes((np.sqrt(np.clip(x, 0, 32767) / 32767) * 255).astype(np.uint8).tobytes())
            os.replace(tmp, out)
        return out.read_bytes()

    # ------------------------------------------------------------------ levels

    def levels(self, v: dict) -> dict:
        """Gains that put voice, natural sound and music at the voice's level, measured on this cut the
        way audio-master measures: {voice_db, ambience_db, music_db: {block: dB}, master_db}. How far below
        the voice each one sits (`mix`) is added by the page, so a slider is heard before this is measured again."""
        import numpy as np

        s = v["mix"]
        path = self.dir / "levels.json"
        key = _key(VERSION, v["sounds"], v["music"], v["duck"], s)
        if path.exists() and (old := read_json(path)).get("key") == key:
            return old
        total = round(v["duration"] * SR)
        stems = {}
        for role in ("voice", "ambience"):
            acc = np.zeros((total, 2), np.float32)
            for w in (w for w in v["sounds"] if w["role"] == role):
                x = self.window(w)
                a = round(w["at"] * SR)
                lo, hi = max(a, 0), min(a + len(x), total)
                acc[lo:hi] += x[lo - a:hi - a]
            stems[role] = acc
        lv, la = (self._lufs(stems[r]) for r in ("voice", "ambience"))
        voice = mixing.VOICE_REF - lv if lv is not None else 0.0
        amb = mixing.VOICE_REF - la if la is not None else 0.0
        out = {"key": key, "voice_db": round(voice, 2), "ambience_db": round(amb, 2), "music_db": {}}
        mix = stems["voice"] * 10 ** (voice / 20) + stems["ambience"] * 10 ** ((amb - s["ambience"]) / 20)
        pts = np.array(v["duck"])
        for m in v["music"]:
            src = self.ws.root / m["file"]
            cache = self.dir / "loud" / f"{_key(VERSION, str(src), _stamp(src))}.json"
            if not cache.exists():
                write_json(cache, {"loud": mixing.loud_part(src)})
            loud = read_json(cache)["loud"]
            if loud is None:
                continue
            out["music_db"][m["block"]] = g = round(mixing.VOICE_REF - loud, 2)
            x = self.window({**m, "fade_in": 0, "fade_out": 0})
            a = round(m["at"] * SR)
            x = x[:total - a]
            down = np.interp((a + np.arange(0, len(x), 480)) / SR, pts[:, 0], pts[:, 1]) if m["ducked"] else np.zeros(1)
            db = -s["music_up"] + (s["music_up"] - s["duck"]) * down + g + m["gain_db"]
            mix[a:a + len(x)] += x * np.repeat(10 ** (db / 20), 480 if m["ducked"] else len(x))[:len(x), None].astype(np.float32)
        whole = self._lufs(mix)
        out["master_db"] = round(mixing.TARGET - whole, 2) if whole is not None else 0.0
        write_json(path, out)
        return out

    def window(self, w: dict):
        """A sound window as float samples with its fades and own gain."""
        import numpy as np

        a, n = round(w["offset"] * SR), round(w["length"] * SR)
        with open(self.sound(w["sound"]), "rb") as f:
            f.seek(a * BYTES)
            x = np.frombuffer(f.read(n * BYTES), dtype="<i2").reshape(-1, 2).astype(np.float32) / 32768
        for d, part in ((w["fade_in"], slice(None)), (w["fade_out"], slice(None, None, -1))):
            k = min(round(d * SR), len(x))
            if k:
                x[part][:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]
        return x * np.float32(10 ** ((w["gain_db"] if "clip" in w else 0.0) / 20))

    def _lufs(self, x) -> float | None:
        import re

        r = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(SR),
                            "-ac", "2", "-i", "-", "-af", "ebur128", "-f", "null", "-"],
                           input=x.astype("<f4").tobytes(), capture_output=True)
        text = r.stderr.decode(errors="replace")
        m = re.search(r"I:\s+(-?[\d.]+) LUFS", text[text.rfind("Summary:"):])
        v = float(m.group(1)) if m else None
        return None if v is None or v <= -70 else v

    def warm(self, v: dict) -> None:
        """Make what the first play needs before anybody presses play."""
        from concurrent.futures import ThreadPoolExecutor

        jobs = [lambda m=m: self.picture(m) for m in {s["media"] for s in v["spans"] if s["media"]}]
        jobs += [lambda s=s: self.sound(s) for s in {w["sound"] for w in v["sounds"] + v["music"]}]
        with ThreadPoolExecutor(4) as pool:
            for f in [pool.submit(j) for j in jobs]:
                if (ex := f.exception()) is not None:
                    print(f"studio: {ex}", file=sys.stderr)


