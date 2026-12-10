"""music-generate: where takes go (the library's own mood folder), names that never overwrite,
the install / ready checks, and the whole generate run against a stand-in ACE-Step (a fake
environment whose "python" writes a tone per seed), so CI never needs the 10 GB model."""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "media" / "music-generate" / "scripts"
sys.path[:0] = [str(SCRIPTS)]
import acestep_env  # noqa: E402
import generate  # noqa: E402
from editkit import ffmpeg  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")


def test_moods_and_the_users_folder_names(tmp_path):
    assert generate.mood_key("放鬆") == "calm" and generate.mood_key("Bright") == "bright"
    assert generate.mood_key("振奮") == "inspirational" and generate.mood_key("jazz") is None
    (tmp_path / "Calm").mkdir()
    assert generate.mood_folder(tmp_path, "calm") == "Calm"          # the library's own name wins
    assert generate.mood_folder(tmp_path, "happy") == "歡樂"


def test_names_never_overwrite_a_take(tmp_path):
    assert generate.unique_name(tmp_path, "M2 放鬆", 3) == "M2 放鬆"
    (tmp_path / "M2 放鬆 2.flac").touch()
    assert generate.unique_name(tmp_path, "M2 放鬆", 3) == "M2 放鬆 (2)"


def fake_ace(root: Path) -> Path:
    """An ACE-Step install whose python, given runner.py job.json, writes one tone per seed."""
    ace = root / "ace"
    (ace / "acestep").mkdir(parents=True)
    for m in (acestep_env.DIT, acestep_env.LM, "vae", "Qwen3-Embedding-0.6B"):
        (ace / "checkpoints" / m).mkdir(parents=True)
        (ace / "checkpoints" / m / "model.bin").write_text("x")
    py = acestep_env.python(ace)
    py.parent.mkdir(parents=True)
    py.write_text(f"""#!{sys.executable}
import json, subprocess, sys
job = json.load(open(sys.argv[2]))
assert job["seconds"] >= 30 and job["caption"] and job["thinking"] in (True, False)
for n, seed in enumerate(job["seeds"], 1):
    out = f"{{job['out']}}/t{{n}}.wav"
    subprocess.run([{ffmpeg.find('ffmpeg')!r}, "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"sine=f={{200 + 50 * n}}:d={{job['seconds']}}", "-ac", "2", "-ar", "48000", out], check=True)
    print(json.dumps({{"take": n, "seed": seed, "path": out, "seconds": 1.0}}), flush=True)
print(json.dumps({{"done": True}}))
""")
    py.chmod(py.stat().st_mode | stat.S_IEXEC)
    return ace


def test_not_ready_until_cloned_with_env_and_models(tmp_path):
    assert not acestep_env.ready(tmp_path / "none")
    ace = fake_ace(tmp_path)
    assert acestep_env.ready(ace)
    for f in (ace / "checkpoints" / "vae").iterdir():
        f.unlink()
    assert acestep_env.models_ready(ace) == ["vae"] and not acestep_env.ready(ace)


def run(args, ace, cwd):
    envv = {**os.environ, "EDITKIT_ACESTEP_DIR": str(ace), "EDITKIT_ACESTEP_MIN_RAM_GB": "0"}  # the fake needs none
    return subprocess.run(["uv", "run", "--quiet", str(SCRIPTS / "generate.py"), *args], capture_output=True,
                          text=True, env=envv, cwd=cwd)


def test_generate_refuses_without_ace_step(tmp_path):
    (tmp_path / "lib").mkdir()
    r = run(["--library", str(tmp_path / "lib"), "--mood", "calm", "--seconds", "60", "--caption", "x"],
            tmp_path / "none", tmp_path)
    assert r.returncode == 2 and "install.py" in r.stdout
    r = run(["--library", str(tmp_path / "lib"), "--mood", "jazz", "--seconds", "60", "--caption", "x"],
            tmp_path / "none", tmp_path)
    assert r.returncode == 1 and "Unknown mood" in r.stdout


@needs_ffmpeg
def test_generate_into_the_library(tmp_path):
    ace = fake_ace(tmp_path)
    lib = tmp_path / "music library"
    (lib / "放鬆").mkdir(parents=True)
    args = ["--library", str(lib), "--mood", "calm", "--seconds", "40", "--caption", "calm acoustic guitar",
            "--bpm", "90", "--block", "M2", "--name", "溪邊", "--seed", "100"]
    r = run(args, ace, tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    folder = lib / "AI 生成" / "放鬆"
    assert sorted(p.name for p in folder.iterdir()) == ["溪邊 1.acestep.json", "溪邊 1.flac", "溪邊 2.acestep.json",
                                                        "溪邊 2.flac", "溪邊 3.acestep.json", "溪邊 3.flac"]
    meta = json.loads((folder / "溪邊 2.acestep.json").read_text())
    assert (meta["seed"], meta["seconds"], meta["bpm"], meta["block"], meta["planner"]) == (101, 55.0, 90, "M2", False)
    probe = subprocess.run([ffmpeg.find("ffprobe"), "-v", "error", "-show_entries",
                            "format=duration:format_tags=artist,title", "-of", "json", str(folder / "溪邊 1.flac")],
                           capture_output=True, text=True)
    fmt = json.loads(probe.stdout)["format"]
    tags = {k.lower(): v for k, v in fmt["tags"].items()}
    assert tags == {"artist": "ACE-Step 1.5", "title": "溪邊 1"} and abs(float(fmt["duration"]) - 55) < 0.1
    log = json.loads((lib / "AI 生成" / "generated.json").read_text())
    assert [t["seed"] for t in log["runs"][0]["takes"]] == [100, 101, 102]
    r = run(args, ace, tmp_path)                                    # again: new names, nothing overwritten
    assert r.returncode == 0 and (folder / "溪邊 (2) 1.flac").exists()
    h = run(["history", "--library", str(lib)], ace, tmp_path)
    assert h.stdout.count("calm acoustic guitar") == 2


def test_music_library_needs_no_credit_for_generated_tracks(tmp_path):
    lib_scripts = REPO / "skills" / "media" / "music-library" / "scripts"
    sys.path.insert(0, str(lib_scripts))
    library = pytest.importorskip("library")
    a = library.attribution_for(tmp_path / "x.flac", "ACE-Step 1.5", "溪邊 1")
    assert a["required"] is False and "ACE-Step" in a["source"]


def test_one_generation_at_a_time_and_only_with_room(tmp_path, monkeypatch):
    ace = fake_ace(tmp_path)
    monkeypatch.setattr(acestep_env, "free_ram_gb", lambda: 20.0)
    assert acestep_env.room(ace) is None
    (ace / acestep_env.LOCK).write_text(str(os.getpid()))             # a live generation
    assert "another music generation" in acestep_env.room(ace)
    (ace / acestep_env.LOCK).write_text("999999")                     # a dead one: the lock is stale
    assert acestep_env.room(ace) is None and not (ace / acestep_env.LOCK).exists()
    monkeypatch.setattr(acestep_env, "free_ram_gb", lambda: 6.0)
    assert "memory" in acestep_env.room(ace)


def test_free_ram_reads_vm_stat():
    ram = acestep_env.free_ram_gb()
    assert ram is None or 0 < ram < 4096
