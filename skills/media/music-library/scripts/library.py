# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "librosa>=0.11", "jsonschema>=4.22"]
# ///
"""The user's music library: analyse it once, then find and fit tracks for a video.

    uv run scripts/library.py scan [DIR]            analyse new/changed files, report gaps
    uv run scripts/library.py list [--mood calm] [--genre country] [--min-len 120] [--bed] [--json]
    uv run scripts/library.py fit TRACK SECONDS [--render out.wav] [--last] [--json]
    uv run scripts/library.py place [--dry-run]     (in a footage folder) fit .edit/plan/music.json's blocks
    uv run scripts/library.py credits TRACK …       attribution lines for a video description
    uv run scripts/library.py attribution TRACK (--required [--text T] | --not-required)
    uv run scripts/library.py use DIR               (in a footage folder) link this project to DIR

The library is any folder of audio files; sub-folder names are the user's mood labels
(YouTube Audio Library moods, in Chinese or English) or, for any other name, genres
(`Country/`, `鄉村/`, `Lo-Fi/`); nested folders give both. Results live in `DIR/.library/`
(`index.json` + one `tracks/<id>.json` per track), shared by every project. A project
finds its library through `.edit/project.json` → `music.library`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import numpy as np  # noqa: E402
from editkit import channel, ffmpeg  # noqa: E402
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace, find_root  # noqa: E402

ANALYSIS_VERSION = 4
AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".aif", ".aiff"}
MOODS = {
    "calm": ("calm", "放鬆", "平靜", "relaxed", "chill"),
    "bright": ("bright", "輕快", "明亮"),
    "happy": ("happy", "歡樂", "快樂"),
    "inspirational": ("inspirational", "振奮", "勵志", "inspiring"),
    "dramatic": ("dramatic", "戲劇性", "戲劇"),
    "funky": ("funky", "放克"),
    "dark": ("dark", "黑暗"),
    "sad": ("sad", "悲傷"),
    "romantic": ("romantic", "愛情", "浪漫"),
    "angry": ("angry", "憤怒"),
}
SFX_DIRS = {"音效", "sfx", "sound effects", "soundeffects", "effects"}
# Folder names that are neither a mood nor a genre (music-generate's output folder).
NOT_GENRES = SFX_DIRS | {"ai 生成", "ai generated", "generated"}
# Any other folder name is a genre, lowercase; a few common names map to one spelling.
GENRES = {
    "鄉村": "country", "鄉村音樂": "country",
    "lofi": "lo-fi", "lo fi": "lo-fi", "lo-fi": "lo-fi",
    "民謠": "folk", "爵士": "jazz", "原聲": "acoustic", "木吉他": "acoustic",
}
# What a vlog usually needs (vlog-director's music blocks): the scan reports shortfalls.
WANTED = {"calm": 8, "inspirational": 4, "bright": 3, "happy": 5, "dramatic": 3, "funky": 2}
# Artists whose YouTube Audio Library tracks are Creative Commons Attribution.
CC_BY = {"kevin macleod": "{title} by Kevin MacLeod is licensed under a Creative Commons Attribution 4.0 "
                          "license. https://creativecommons.org/licenses/by/4.0/\nArtist: http://incompetech.com/"}


PLACE_SR = 48000          # the timeline's audio rate (video-render, audio-master)
SILENT_MSG = ("silence of 2 s or more inside the block (times above): the video has no music there. "
              "Pick another track for those blocks (or a longer one), then place again.")

PRIVACY_HINT = ("macOS may hide ~/Music and ~/Documents from the terminal app — give it Full Disk Access "
                "(System Settings → Privacy & Security), quit it completely and open it again")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ------------------------------------------------------------------ library location

def library_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg).expanduser().resolve()
    proj = Workspace(find_root()).project
    lib = (read_json(proj).get("music") or {}).get("library") if proj.exists() else None
    if not lib:
        last = channel.defaults().get("music_library")
        raise SystemExit("Which folder is the music library? Pass it (library.py scan DIR), or link the project: "
                         "library.py use DIR" + (f" — the one used last is {last} (confirm with the user)" if last else ""))
    return Path(lib).expanduser()


def meta_dir(lib: Path) -> Path:
    return lib / ".library"


def load_index(lib: Path) -> dict:
    p = meta_dir(lib) / "index.json"
    if p.exists():
        return read_json(p, schema="music-library")
    return {"version": 1, "library": str(lib), "tracks": []}


def load_track(lib: Path, tid: str) -> tuple[dict, dict]:
    idx = load_index(lib)
    entry = next((t for t in idx["tracks"] if t["id"] == tid), None)
    if entry is None:
        close = [t["id"] for t in idx["tracks"] if tid.lower() in t["id"]]
        raise SystemExit(f"No track {tid!r} in {lib}." + (f" Did you mean: {', '.join(close[:5])}" if close else
                                                            " Run: library.py list"))
    return entry, read_json(meta_dir(lib) / "tracks" / f"{tid}.json")


# ------------------------------------------------------------------ audio

def decode(path: Path, channels: int = 1, sr: int = 22050) -> np.ndarray:
    exe = ffmpeg.find("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg not found — run scripts/check_setup.py")
    raw = subprocess.run([exe, "-v", "error", "-i", str(path), "-ac", str(channels), "-ar", str(sr),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.float32)
    return y.reshape(-1, channels) if channels > 1 else y


def loudness(path: Path) -> tuple[float | None, float | None]:
    r = subprocess.run([ffmpeg.find("ffmpeg"), "-nostats", "-i", str(path), "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    summary = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    p = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    return (float(i.group(1)) if i else None,
            float(p.group(1)) if p and p.group(1) != "-inf" else None)


def sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tags(path: Path) -> dict:
    exe = ffmpeg.find("ffprobe")
    if not exe:
        return {}
    r = subprocess.run([exe, "-v", "error", "-show_entries", "format_tags=title,artist", "-of", "json", str(path)],
                       capture_output=True, text=True)
    try:
        return {k.lower(): v for k, v in json.loads(r.stdout).get("format", {}).get("tags", {}).items()}
    except json.JSONDecodeError:
        return {}


# ------------------------------------------------------------------ naming and labels

def slug(text: str) -> str:
    s = re.sub(r"[^\w]+", "-", text.lower(), flags=re.UNICODE).strip("-")
    return s or "track"


def artist_title(path: Path) -> tuple[str, str]:
    t = tags(path)
    if t.get("title"):
        return t.get("artist", ""), t["title"]
    stem = path.stem
    if " - " in stem:                      # YouTube Audio Library: "Artist - Title"
        a, b = stem.split(" - ", 1)
        return a.strip(), b.strip()
    return "", stem


def mood_of(folder: str) -> str | None:
    f = folder.strip().lower()
    for key, names in MOODS.items():
        if f in names:
            return key
    return None


def genre_of(folder: str) -> str | None:
    f = re.sub(r"\s+", " ", folder.strip().lower())
    if not f or mood_of(f) or f in NOT_GENRES:
        return None
    return GENRES.get(f, f)


def attribution_for(path: Path, artist: str, title: str) -> dict:
    side = path.with_suffix(".txt")
    if side.exists():
        return {"required": True, "text": side.read_text(encoding="utf-8").strip(), "source": side.name}
    if artist.lower().startswith("ace-step"):            # made by music-generate
        return {"required": False, "text": "", "source": "generated with ACE-Step (MIT; its model card allows "
                                                            "commercial use of the output)"}
    tpl = CC_BY.get(artist.lower())
    if tpl:
        return {"required": True, "text": tpl.format(title=title),
                "source": "assumed: this artist publishes under CC BY — check the Audio Library and put its exact "
                          "text in a .txt next to the file"}
    return {"required": False, "text": "", "source": "assumed: downloaded as 'no attribution required'"}


def talk_bed(a: dict) -> float | None:
    """0..1, how well a track sits under talking: steady loudness, little energy in the voice
    band, not busy. The director prefers high values for blocks with speech."""
    if a.get("speech_band_share") is None:
        return None
    clip = lambda v: max(0.0, min(1.0, v))  # noqa: E731
    parts = [clip((9 - a["dynamics_db"]) / 8), clip((0.6 - a["speech_band_share"]) / 0.45),
             clip((5.5 - a["onsets_per_s"]) / 4)]
    return round(sum(parts) / 3, 2)


# ------------------------------------------------------------------ scan

def scan(lib: Path, quiet: bool = False) -> dict:
    import analyze as an
    if not lib.is_dir():
        raise SystemExit(f"Not a folder: {lib}")
    idx = load_index(lib)
    old = {t["sha1"]: t for t in idx["tracks"]}
    tdir = meta_dir(lib) / "tracks"
    try:
        files = sorted(p for p in lib.rglob("*") if p.suffix.lower() in AUDIO and ".library" not in p.parts
                       and not p.name.startswith("."))
    except PermissionError as e:
        raise SystemExit(f"Can't read {e.filename or lib}: {PRIVACY_HINT}") from e
    if not files and sys.platform == "darwin":
        print(f"No audio files found in {lib}. If there are some: {PRIVACY_HINT}", file=sys.stderr)
    by_hash: dict[str, dict] = {}
    analysed = reused = 0
    for f in files:
        rel = f.relative_to(lib)
        folders = list(rel.parts[:-1])
        h = sha1(f)
        if h in by_hash:                    # the same file in two folders: one track, both labels
            t = by_hash[h]
            t["files"].append(str(rel))
            t["folders"] = sorted(set(t["folders"]) | set(folders))
            continue
        prev = old.get(h)
        artist, title = artist_title(f)
        t = {"id": None, "file": str(rel), "files": [str(rel)], "sha1": h, "title": title, "artist": artist,
             "folders": folders}
        if prev and prev.get("analysis_version") == ANALYSIS_VERSION and (tdir / f"{prev['id']}.json").exists():
            keep = {k: v for k, v in prev.items() if k not in t}
            t.update(keep)
            t["id"] = prev["id"]
            reused += 1
        else:
            if not quiet:
                print(f"  analysing {rel} …", flush=True)
            sfx = any(x.strip().lower() in SFX_DIRS for x in folders)
            y = decode(f)
            a = an.analyze(y) if not sfx else {"duration": round(len(y) / an.SR, 3)}
            lufs, peak = loudness(f)
            t.update({"kind": "sfx" if sfx else "music", "duration": a["duration"], "loudness_lufs": lufs,
                      "peak_db": peak, "analysis_version": ANALYSIS_VERSION, "analyzed_at": now()})
            if not sfx:
                t.update({k: a.get(k) for k in ("bpm", "steady_tempo", "meter", "dynamics_db", "speech_band_share",
                                                "percussive_share", "onsets_per_s", "intro_end")})
                t["talk_bed"] = talk_bed(a)
                t["ending"] = {k: a["ending"].get(k) for k in ("kind", "start", "last_sound")}
                t["sections"] = "".join(s["label"] for s in a.get("sections", []))
                t["loops"] = len(a.get("loops", []))
            t["_detail"] = a
            analysed += 1
        t.setdefault("attribution", attribution_for(f, artist, title))
        by_hash[h] = t
    # ids: readable and stable — kept from before, else slug of artist + title
    taken = {t["id"] for t in by_hash.values() if t["id"]}
    for t in by_hash.values():
        if not t["id"]:
            base = slug(f"{t['artist']} {t['title']}")
            tid = base if base not in taken else f"{base}-{t['sha1'][:4]}"
            t["id"] = tid
            taken.add(tid)
        t["moods"] = sorted({m for x in t["folders"] for m in [mood_of(x)] if m})
        t["genres"] = sorted({g for x in t["folders"] for g in [genre_of(x)] if g})
    tracks = sorted(by_hash.values(), key=lambda t: t["id"])
    for t in tracks:
        detail = t.pop("_detail", None)
        if detail is not None:
            write_json(tdir / f"{t['id']}.json", {"id": t["id"], "file": t["file"], **detail})
    for gone in set(old) - set(by_hash):     # files removed from the library
        (tdir / f"{old[gone]['id']}.json").unlink(missing_ok=True)
    idx = {"version": 1, "library": str(lib), "scanned_at": now(), "tracks": tracks}
    write_json(meta_dir(lib) / "index.json", idx, schema="music-library")
    if not quiet:
        print(f"{len(tracks)} tracks ({analysed} analysed, {reused} unchanged) → {meta_dir(lib) / 'index.json'}")
        for line in gaps(tracks):
            print(line)
    return idx


def gaps(tracks: list[dict]) -> list[str]:
    music = [t for t in tracks if t.get("kind") == "music"]
    out = []
    counts = {m: sum(m in t["moods"] for t in music) for m in MOODS}
    short = [t for t in music if t["duration"] < 120]
    stretchy = [t for t in short if t.get("loops")]
    dup = [t for t in tracks if len(t["files"]) > 1]
    unl = [t for t in music if not t["moods"] and not t.get("genres")]
    genres: dict[str, int] = {}
    for t in music:
        for g in t.get("genres", []):
            genres[g] = genres.get(g, 0) + 1
    out.append("  moods: " + ", ".join(f"{m} {counts[m]}" for m in MOODS if counts[m]))
    if genres:
        out.append("  genres: " + ", ".join(f"{g} {n}" for g, n in sorted(genres.items())))
    for m, want in WANTED.items():
        if counts[m] < want:
            out.append(f"  fewer {m} tracks than a vlog usually needs: {counts[m]} of {want}")
    if short:
        out.append(f"  {len(short)} tracks under 2:00 ({len(stretchy)} can be lengthened at a clean loop)")
    if dup:
        out.append("  same file in several folders (kept as one track with all moods): "
                   + ", ".join(t["id"] for t in dup))
    if unl:
        out.append("  no mood folder (put them in a mood sub-folder): " + ", ".join(t["id"] for t in unl[:8]))
    need = [t for t in tracks if t["attribution"]["required"]]
    if need:
        out.append("  need attribution in the video description: " + ", ".join(t["id"] for t in need))
    if not any(t.get("kind") == "sfx" for t in tracks):
        out.append("  no sound effects folder (音效/): ambience and whooshes are optional")
    return out


# ------------------------------------------------------------------ list

def fmt_len(s: float) -> str:
    return f"{int(s // 60)}:{int(round(s % 60)):02d}"


def labels(t: dict) -> str:
    """The moods/genres column: moods, then genres after a slash; `mood ?` when no mood folder."""
    moods = ",".join(t["moods"]) or "mood ?"
    return moods + ("/" + ",".join(t["genres"]) if t.get("genres") else "")


def listing(lib: Path, mood: str | None, min_len: float, bed: bool, as_json: bool,
            genre: str | None = None) -> int:
    idx = load_index(lib)
    if not idx["tracks"]:
        raise SystemExit("The library has not been scanned yet — run: library.py scan")
    rows = [dict(t, genres=t.get("genres", [])) for t in idx["tracks"] if t.get("kind") == "music"]
    if genre:
        g = genre_of(genre) or genre.strip().lower()
        rows = [t for t in rows if g in t["genres"]]
    if mood:
        key = mood_of(mood) or mood.lower()
        # tracks with no mood folder may fit too: listed after the real matches
        rows = [t for t in rows if key in t["moods"]] + [t for t in rows if not t["moods"]]
    rows = [t for t in rows if t["duration"] >= min_len]
    if bed:
        rows.sort(key=lambda t: (mood is not None and not t["moods"], -(t.get("talk_bed") or 0)))
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    print(f"{'id':38} {'moods/genres':24} {'len':>5} {'bpm':>5} {'LUFS':>6} {'dyn':>5} {'bed':>4} {'end':6} "
          f"{'loops':>5}  credit")
    for t in rows:
        print(f"{t['id'][:38]:38} {labels(t)[:24]:24} {fmt_len(t['duration']):>5} "
              f"{t.get('bpm') or 0:5.0f} {t.get('loudness_lufs') or 0:6.1f} {t.get('dynamics_db') or 0:5.1f} "
              f"{t.get('talk_bed') or 0:4.2f} {(t.get('ending') or {}).get('kind', ''):6} {t.get('loops') or 0:5}  "
              f"{'yes' if t['attribution']['required'] else ''}")
    print("bed: 0–1, how well it sits under talking · dyn: loudness range in dB · end: ending/fade/cut")
    if any(not t["moods"] for t in rows):
        print("mood ? = no mood folder: listen before picking")
    return 0


# ------------------------------------------------------------------ fit

def best_fit(stereo: np.ndarray, sr: int, detail: dict, length: float,
             last: bool = False) -> tuple[dict, np.ndarray]:
    """Render the best few plans, measure their seams, keep the cleanest. `last`: the block ends
    the video, so a short one ends on the track's own ending rather than a teaser excerpt."""
    import fit as ft
    import librosa
    best = None
    for p in ft.plans(detail, length, last=last):
        audio = ft.render(stereo, sr, p)
        mono = librosa.resample(audio.mean(axis=1), orig_sr=sr, target_sr=22050)
        p["seam_jumps"] = ft.seam_jumps(mono, 22050, p, ft.bars_out(p["spans"], detail.get("bars", [])))
        worst = max(p["seam_jumps"], default=0.0)
        p["silent"] = ft.silent_stretches(audio, sr)
        p["clean"] = p["clean"] and worst <= 1.8 and not p["silent"]
        rank = (not p["clean"], worst > 1.5, p["cost"])
        if best is None or rank < best[0]:
            best = (rank, p, audio)
    return best[1], best[2]


def silence_note(silent: list[list[float]], length: float, at: float | None = None) -> str:
    """'silent 54.2–61.4 s (the last 7.2 s)' for the stretches silent_stretches() found."""
    parts = []
    for a, b in silent:
        where = f"{a:.1f}–{b:.1f} s" + (f" (video {fmt_len(at + a)}–{fmt_len(at + b)})" if at is not None else "")
        parts.append(where + (f", the last {b - a:.1f} s" if b >= length - 0.05 else ""))
    return "silent " + "; ".join(parts)


def write_audio(out: Path, audio: np.ndarray, sr: int) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".part" + out.suffix)
    subprocess.run([ffmpeg.find("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2",
                    "-i", "-", str(tmp)], input=np.clip(audio, -1, 1).astype(np.float32).tobytes(), check=True)
    tmp.replace(out)


def fit_track(lib: Path, tid: str, length: float, render_to: str | None, as_json: bool, last: bool = False,
              sr: int | None = None) -> int:
    sr = sr or PLACE_SR                  # the timeline's rate: a rendered preview drops straight in
    entry, detail = load_track(lib, tid)
    stereo = decode(lib / entry["file"], channels=2, sr=sr)
    p, audio = best_fit(stereo, sr, detail, length, last)
    p = {"track": tid, "file": entry["file"], **p}
    if render_to:
        write_audio(Path(render_to), audio, sr)
        p["rendered"] = str(render_to)
        p["sample_rate"] = sr
    if as_json:
        print(json.dumps(p, ensure_ascii=False, indent=1))
        return 0
    print(f"{tid}: {fmt_len(entry['duration'])} → {fmt_len(length)} ({length:.2f} s) by {p['how']}")
    print("  plays: " + " + ".join(f"{a:.2f}–{b:.2f}" for a, b in p["spans"])
          + (f", fade in {p['fade_in']} s" if p["fade_in"] else "")
          + (f", fade out {p['fade_out']} s" if p["fade_out"] else ""))
    if p["seam_jumps"]:
        print(f"  seams (1.0 = as smooth as a bar line): {', '.join(map(str, p['seam_jumps']))}")
    if p.get("dropped_silence"):
        print(f"  the file runs on {p['dropped_silence']:.1f} s in silence after its last sound: dropped, "
              "so the last sound lands on the last frame")
    if p.get("silent"):
        print(f"  NOT clean — {silence_note(p['silent'], length)}: no music there; pick another track")
    elif not p["clean"]:
        print("  NOT clean — audible loop or seam; pick a longer track or another block length")
    elif p["how"].startswith("excerpt"):
        print("  clean — a stretch from a bar line, stopping on the beat (short block: not the track's own ending)")
    else:
        print("  clean — ends on the track's own ending")
    if render_to:
        print(f"→ {render_to} ({sr} Hz; listen to the seams)")
    return 0


# ------------------------------------------------------------------ credits, attribution, use

def credit_lines(lib: Path, ids: list[str]) -> tuple[list[str], list[str]]:
    """(credit texts, tracks whose attribution is an unchecked assumption)."""
    lines, assumed = [], []
    for tid in ids:
        entry, _ = load_track(lib, tid)
        a = entry["attribution"]
        if a["required"]:
            lines.append(a["text"])
        if a.get("source", "").startswith("assumed"):
            assumed.append(f"{tid} ({'credit' if a['required'] else 'no credit'}: {a['source']})")
    return lines, assumed


def credits(lib: Path, ids: list[str]) -> int:
    lines, assumed = credit_lines(lib, ids)
    print("\n\n".join(lines) if lines else "(none of these tracks needs attribution)")
    if assumed:
        print("\nnot checked by the user — " + "; ".join(assumed), file=sys.stderr)
    return 0


def set_attribution(lib: Path, tid: str, required: bool, text: str | None) -> int:
    idx = load_index(lib)
    t = next((t for t in idx["tracks"] if t["id"] == tid), None)
    if t is None:
        raise SystemExit(f"No track {tid!r}")
    if required and not (text or t["attribution"].get("text")):
        raise SystemExit("Give the credit text: --text '…' (copy it from the Audio Library)")
    t["attribution"] = {"required": required, "text": (text or t["attribution"].get("text", "")) if required else "",
                        "source": "user"}
    write_json(meta_dir(lib) / "index.json", idx, schema="music-library")
    print(f"{tid}: attribution {'required' if required else 'not required'}")
    return 0


def use(lib: Path) -> int:
    ws = Workspace(find_root())
    if not ws.edit.is_dir():
        raise SystemExit("Run this in the footage folder (the one with .edit/) to link it to the library.")
    proj = read_json(ws.project) if ws.project.exists() else {"version": 1, "brief": ""}
    proj.setdefault("music", {})["library"] = str(lib)
    write_json(ws.project, proj, schema="project")
    print(f"{ws.project}: music.library = {lib}")
    channel.remember("music_library", str(lib))
    if not (meta_dir(lib) / "index.json").exists():
        print("  not scanned yet — run: library.py scan")
    return 0


# ------------------------------------------------------------------ place (a video's music blocks)


def place_cmd(lib_arg: str | None, dry_run: bool) -> int:
    import copy

    import fit as ft
    import place as pl
    from editkit import lock, timemap
    from editkit.filelock import editing
    ws = Workspace(find_root())
    if not ws.timeline.exists():
        print("No .edit/timeline.json here — run this in the footage folder after the cut is built.")
        return 1
    raw = read_json(ws.timeline, schema="timeline")
    try:
        lock.require(raw, "captions", skill="music-library place")
    except lock.LockError as ex:
        print(ex)
        return 1
    if not ws.music_plan.exists():
        print("No .edit/plan/music.json — vlog-director writes the music blocks first (its SKILL.md, step 7).")
        return 1
    plan = read_json(ws.music_plan, schema="music-plan")
    lib = library_dir(lib_arg)
    tracks = {t["id"]: t for t in load_index(lib)["tracks"]}
    tl = timemap.normalize(copy.deepcopy(raw))
    blocks, errors, warnings = pl.blocks(plan, tl, tracks)
    for b in blocks:
        print(f"{b['id']:4} {b.get('title', '')[:12]:12} {'+'.join(b['scenes'])[:18]:18} "
              f"{fmt_len(b['start']):>5}–{fmt_len(b['end']):>5} {b['length']:6.1f} s  voice {b['voice_share']:4.0%}  "
              f"{b.get('track') or '(no track)'}")
    if errors:
        print("Fix .edit/plan/music.json:\n  " + "\n  ".join(errors))
        return 1
    for w in warnings:
        print(f"  warning: {w}")
    if dry_run:
        print("(dry run: nothing fitted)")
        return 0

    state_path = ws.music_dir / "placement.json"
    old = {b["id"]: b for b in (read_json(state_path).get("blocks", []) if state_path.exists() else [])}
    state, entries, rough, quiet = [], [], [], []
    for b in blocks:
        t = tracks[b["track"]]
        last = b is blocks[-1]                           # ends the video: end on the track's own ending
        key = hashlib.sha1(json.dumps([t["sha1"], b["length"], ANALYSIS_VERSION, ft.VERSION, PLACE_SR]
                                      + ([True] if last else [])).encode()).hexdigest()[:16]
        out = ws.music_dir / f"{b['id']}-{b['track']}.wav"
        prev = old.get(b["id"])
        if prev and prev["key"] == key and prev["file"] == out.name and out.exists():
            p = prev["fit"]
        else:
            _, detail = load_track(lib, b["track"])
            stereo = decode(lib / t["file"], channels=2, sr=PLACE_SR)
            p, audio = best_fit(stereo, PLACE_SR, detail, b["length"], last)
            write_audio(out, audio, PLACE_SR)
        # measure the file as it will play: a block that goes silent (a track that fades out
        # early, a gap) must never pass as clean
        p["silent"] = ft.silent_stretches(decode(out, channels=2, sr=PLACE_SR), PLACE_SR)
        if p["silent"]:
            p["clean"] = False
        state.append({"id": b["id"], "track": b["track"], "key": key, "file": out.name, "fit": p})
        entries.append({"block": b["id"], "source": b["track"], "track": str(out.relative_to(ws.root)),
                        "at": round(b["start"], 4), "in": 0.0, "out": b["length"],
                        "gain_db": float(b.get("gain_db", 0.0)), "fade_in": 0.0, "fade_out": 0.0,
                        "duck_under_voice": True, "how": p["how"], "clean": bool(p["clean"])})
        seams = f", seams {', '.join(map(str, p['seam_jumps']))}" if p.get("seam_jumps") else ""
        print(f"  {b['id']}: {b['track']} {fmt_len(t['duration'])} → {b['length']:.1f} s by {p['how']}{seams}"
              + ("" if p["clean"] else "  ← NOT clean"))
        if p.get("dropped_silence"):
            print(f"      dropped {p['dropped_silence']:.1f} s of silence after the track's last sound")
        if p["silent"]:
            print(f"      {b['id']} is {silence_note(p['silent'], b['length'], b['start'])} — no music there")
            quiet.append(b["id"])
        elif not p["clean"]:
            rough.append(b["id"])
    for gone in {o["file"] for o in old.values()} - {s["file"] for s in state}:
        (ws.music_dir / gone).unlink(missing_ok=True)
    write_json(state_path, {"version": 1, "library": str(lib), "blocks": state})
    with editing(ws):                                    # fitting took a while: change only the music of the cut as it is now
        now = read_json(ws.timeline, schema="timeline")
        if [now.get("clips"), now.get("scenes")] != [raw.get("clips"), raw.get("scenes")]:
            print("The cut changed while the music was being fitted: run place again.")
            return 1
        levels = {b["id"]: float(b.get("gain_db", 0.0)) for b in read_json(ws.music_plan)["blocks"]}
        for x in entries:
            x["gain_db"] = levels.get(x["block"], x["gain_db"])
        raw = {**now, "music": entries}
        write_json(ws.timeline, raw, schema="timeline")

    lines, assumed = credit_lines(lib, [b["track"] for b in blocks])
    (ws.music_dir / "credits.txt").write_text(("\n\n".join(lines) or "(no credit needed)") + "\n", encoding="utf-8")
    print(f"\ntimeline.json: {len(entries)} music blocks (timeline revision {raw.get('revision')} unchanged)")
    print("listen (one file per block, as it will play):\n  "
          + "\n  ".join(str((ws.music_dir / x["file"]).relative_to(ws.root)) for x in state))
    print(f"credits for the description: {(ws.music_dir / 'credits.txt').relative_to(ws.root)} "
          f"({len(lines)} of {len(blocks)} tracks need one)")
    if assumed:
        print("  attribution not checked by the user: " + "; ".join(assumed))
    if rough:
        print(f"NOT clean: {', '.join(rough)} — an audible loop or seam. Pick a longer track for "
              "those blocks, or move a block boundary to another scene cut, then place again.")
    if quiet:
        print(f"NOT clean: {', '.join(quiet)} — {SILENT_MSG}")
    print("Next: audio-master mixes voice, ambience and these blocks (ducked under talking).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("dir", nargs="?")
    s = sub.add_parser("list")
    s.add_argument("--library")
    s.add_argument("--mood", help="also lists tracks with no mood folder (mood ?), after the real matches")
    s.add_argument("--genre", help="a genre folder, e.g. country")
    s.add_argument("--min-len", type=float, default=0)
    s.add_argument("--bed", action="store_true", help="sort by how well a track sits under talking")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("fit")
    s.add_argument("track")
    s.add_argument("seconds", type=float)
    s.add_argument("--library")
    s.add_argument("--render")
    s.add_argument("--json", action="store_true")
    s.add_argument("--last", action="store_true", help="the block ends the video: end on the track's own ending")
    s.add_argument("--sr", type=int, help=f"sample rate of --render (default {PLACE_SR}, the timeline's)")
    s = sub.add_parser("place", help="fit and lay the music blocks of .edit/plan/music.json on the timeline")
    s.add_argument("--library")
    s.add_argument("--dry-run", action="store_true", help="show the blocks and check the plan, fit nothing")
    s = sub.add_parser("credits")
    s.add_argument("tracks", nargs="+")
    s.add_argument("--library")
    s = sub.add_parser("attribution")
    s.add_argument("track")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--required", action="store_true")
    g.add_argument("--not-required", action="store_true")
    s.add_argument("--text")
    s.add_argument("--library")
    s = sub.add_parser("use")
    s.add_argument("dir")
    a = ap.parse_args()
    if a.cmd == "scan":
        scan(library_dir(a.dir))
        return 0
    if a.cmd == "use":
        return use(library_dir(a.dir))
    lib = library_dir(a.library)
    if a.cmd == "list":
        return listing(lib, a.mood, a.min_len, a.bed, a.json, a.genre)
    if a.cmd == "fit":
        return fit_track(lib, a.track, a.seconds, a.render, a.json, a.last, a.sr)
    if a.cmd == "place":
        return place_cmd(a.library, a.dry_run)
    if a.cmd == "credits":
        return credits(lib, a.tracks)
    return set_attribution(lib, a.track, a.required, a.text)


if __name__ == "__main__":
    sys.exit(main())
