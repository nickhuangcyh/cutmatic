# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22"]
# ///
"""Generate instrumental background music with ACE-Step 1.5 into the user's music library.

    uv run scripts/generate.py --mood calm --seconds 150 --caption "…" [--bpm 90] [--key "D major"]
                               [--takes 3] [--name 溪邊午後] [--block M2] [--library DIR] [--seed N]
    uv run scripts/generate.py history [--library DIR]

Each take is written as "<library>/AI 生成/<mood folder>/<name> <n>.flac" (artist "ACE-Step 1.5",
so music-library sees where it came from) with "<name> <n>.acestep.json" beside it: caption,
seed, bpm, key, model and ACE-Step version — enough to make it again. Every run is logged in
"<library>/AI 生成/generated.json". `--seconds` is the music block's length: the takes are made
15 s longer so music-library's fit can end them on their own ending.

Then run music-library: `library.py scan`, `library.py list --mood <mood> --json`, pick.
"""

from __future__ import annotations

import argparse
import atexit
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import acestep_env as env  # noqa: E402
from editkit import ffmpeg  # noqa: E402
from editkit.jsonio import read_json  # noqa: E402
from editkit.paths import Workspace, find_root  # noqa: E402

AI_DIR = "AI 生成"
ARTIST = "ACE-Step 1.5"
MARGIN = 15.0
# music-library's moods and the folder name used when the library has none for it
MOOD_FOLDERS = {"calm": "放鬆", "bright": "輕快", "happy": "歡樂", "inspirational": "振奮", "dramatic": "戲劇性",
                "funky": "放克", "dark": "黑暗", "sad": "悲傷", "romantic": "愛情", "angry": "憤怒"}
ALIASES = {"calm": ("calm", "放鬆", "平靜", "relaxed", "chill"), "bright": ("bright", "輕快", "明亮"),
           "happy": ("happy", "歡樂", "快樂"), "inspirational": ("inspirational", "振奮", "勵志", "inspiring"),
           "dramatic": ("dramatic", "戲劇性", "戲劇"), "funky": ("funky", "放克"), "dark": ("dark", "黑暗"),
           "sad": ("sad", "悲傷"), "romantic": ("romantic", "愛情", "浪漫"), "angry": ("angry", "憤怒")}


def mood_key(name: str) -> str | None:
    n = name.strip().lower()
    return next((k for k, v in ALIASES.items() if n in v), None)


def library_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg).expanduser().resolve()
    proj = Workspace(find_root()).project
    lib = (read_json(proj).get("music") or {}).get("library") if proj.exists() else None
    if not lib:
        raise SystemExit("Which music library? Pass --library DIR, or link the footage folder with music-library "
                         "(library.py use DIR).")
    return Path(lib).expanduser()


def mood_folder(lib: Path, key: str) -> str:
    """The user's own folder name for this mood (e.g. 放鬆), so the library stays in one language."""
    for p in sorted(lib.iterdir()) if lib.is_dir() else []:
        if p.is_dir() and mood_key(p.name) == key:
            return p.name
    return MOOD_FOLDERS[key]


def unique_name(folder: Path, name: str, takes: int) -> str:
    n, base = 1, name
    while any((folder / f"{name} {t}.flac").exists() for t in range(1, takes + 1)):
        n += 1
        name = f"{base} ({n})"
    return name


def log_path(lib: Path) -> Path:
    return lib / AI_DIR / "generated.json"


def history(lib: Path) -> int:
    p = log_path(lib)
    runs = json.loads(p.read_text(encoding="utf-8"))["runs"] if p.exists() else []
    if not runs:
        print("Nothing generated yet.")
    for r in runs:
        print(f"{r['made_at'][:10]}  {r['mood']:<13} {r.get('bpm') or '-':>4}  {r['name']}: {r['caption']}")
        for t in r["takes"]:
            print(f"    {t['file']}  seed {t['seed']}")
    return 0


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "history":
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd")
        ap.add_argument("--library")
        return history(library_dir(ap.parse_args().library))

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mood", required=True, help="a music-library mood: calm, bright, happy, inspirational, …")
    ap.add_argument("--seconds", type=float, required=True, help="the music block's length (takes are 15 s longer)")
    ap.add_argument("--caption", required=True, help="style, instruments, feel — English works best (<512 chars)")
    ap.add_argument("--bpm", type=int)
    ap.add_argument("--key", default="", help='e.g. "D major", "A minor"')
    ap.add_argument("--takes", type=int, default=3)
    ap.add_argument("--name", help="file name (default: the block id and mood)")
    ap.add_argument("--block", help="the music block this is for (recorded)")
    ap.add_argument("--library")
    ap.add_argument("--seed", type=int, help="first seed (the others follow); default random")
    ap.add_argument("--think", action="store_true",
                    help="let ACE-Step's 1.7B planner lay out the piece first (about twice as slow; the user heard "
                         "no clear gain on an M1 Pro)")
    a = ap.parse_args()

    key = mood_key(a.mood)
    if not key:
        print(f"Unknown mood {a.mood!r}: one of {', '.join(MOOD_FOLDERS)} (or their folder names)")
        return 1
    if len(a.caption) >= 512:
        print("The caption must be under 512 characters.")
        return 1
    seconds = min(600.0, max(30.0, a.seconds + MARGIN))
    lib = library_dir(a.library)
    if not lib.is_dir():
        print(f"Not a folder: {lib}")
        return 1
    ace = env.home()
    if not env.ready(ace):
        print("ACE-Step 1.5 is not installed. Run `uv run scripts/install.py` and ask the user before --yes "
              "(it needs ~13 GB of disk).")
        return 2
    why = env.room(ace)
    if why:
        print(f"Not now: {why}")
        return 3
    ff = ffmpeg.require("ffmpeg")
    folder = lib / AI_DIR / mood_folder(lib, key)
    folder.mkdir(parents=True, exist_ok=True)
    name = unique_name(folder, a.name or f"{a.block or 'AI'} {MOOD_FOLDERS[key]}", a.takes)
    first = a.seed if a.seed is not None else random.randrange(1, 2**31 - a.takes)
    seeds = [first + n for n in range(a.takes)]
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ace, capture_output=True, text=True).stdout.strip()

    print(f"Generating {a.takes} × {seconds:.0f} s ({key}{f', {a.bpm} BPM' if a.bpm else ''}) with ACE-Step 1.5 — "
          f"about {max(1, round((40 + a.takes * seconds * (1.0 if a.think else 0.5)) / 60))} min on an M1 Pro …", flush=True)
    takes = []
    with tempfile.TemporaryDirectory() as tmp:
        job = {"ace": str(ace), "out": tmp, "caption": a.caption, "seconds": seconds, "bpm": a.bpm,
               "keyscale": a.key, "seeds": seeds, "dit": env.DIT, "lm": env.LM, "steps": 8, "thinking": a.think}
        jp = Path(tmp) / "job.json"
        jp.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        t0 = time.time()
        lock = ace / env.LOCK
        lock.write_text(str(os.getpid()))
        atexit.register(lock.unlink, missing_ok=True)       # also when this script fails or is interrupted
        proc = subprocess.Popen([str(env.python(ace)), str(HERE / "runner.py"), str(jp)], stdout=subprocess.PIPE,
                                stderr=open(Path(tmp) / "ace.log", "w"), text=True, cwd=ace)
        for line in proc.stdout:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" in r:
                print(f"  take {r.get('take', '?')}: {r['error']}")
            elif "path" in r:
                n = r["take"]
                out = folder / f"{name} {n}.flac"
                subprocess.run([ff, "-v", "error", "-y", "-i", r["path"], "-c:a", "flac",
                                "-metadata", f"title={name} {n}", "-metadata", f"artist={ARTIST}",
                                "-metadata", f"comment={a.caption}", str(out)], check=True)
                meta = {"version": 1, "generator": ARTIST, "ace_step_commit": commit, "dit": env.DIT, "lm": env.LM if a.think else None,
                        "planner": a.think, "caption": a.caption, "instrumental": True, "bpm": a.bpm, "key": a.key, "seed": r["seed"],
                        "seconds": seconds, "mood": key, "block": a.block,
                        "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
                        "license": "ACE-Step 1.5 is MIT; its model card allows commercial use of the output"}
                out.with_suffix(".acestep.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                            encoding="utf-8")
                takes.append({"file": str(out.relative_to(lib)), "seed": r["seed"]})
                print(f"  take {n}: {out.relative_to(lib)}  ({r['seconds']:.0f} s)", flush=True)
        proc.wait()
        lock.unlink(missing_ok=True)
        if proc.returncode or not takes:
            print("ACE-Step failed:\n" + "\n".join((Path(tmp) / "ace.log").read_text().splitlines()[-15:]))
            return 1
    took = time.time() - t0
    p = log_path(lib)
    runs = json.loads(p.read_text(encoding="utf-8"))["runs"] if p.exists() else []
    runs.append({"made_at": datetime.now(UTC).isoformat(timespec="seconds"), "name": name, "mood": key,
                 "block": a.block, "caption": a.caption, "bpm": a.bpm, "key": a.key, "seconds": seconds,
                 "footage": str(find_root()), "takes": takes, "took_s": round(took)})
    p.write_text(json.dumps({"version": 1, "runs": runs}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(takes)} take(s) in {took / 60:.1f} min → {folder}")
    print("Next (music-library): library.py scan, then library.py list --mood " + key + " --json to pick one.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
