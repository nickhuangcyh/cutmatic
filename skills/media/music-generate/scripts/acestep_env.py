"""Where ACE-Step 1.5 lives and whether it is ready. ACE-Step runs in its own environment
(PyTorch, MLX, ~1 GB) with its own models (~10 GB), outside the skill: one install per machine."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

REPO = "https://github.com/ace-step/ACE-Step-1.5.git"
COMMIT = "ca1e85fe9430179831e6bc6be790c332190a3866"   # the version this skill was tested with (2026-08-29)
DIT = "acestep-v15-turbo"
LM = "acestep-5Hz-lm-1.7B"
NEED_GB = 13                                          # environment + main models, with room to spare
# One generation peaks near 9 GB resident (macOS reports a ~37 GB footprint, compressed): two at
# once froze a 32 GB Mac with a nearly full disk. So: one at a time, and only with room to spare.
MIN_FREE_RAM_GB = 12
MIN_FREE_DISK_GB = 5
LOCK = ".editkit-generating"


def home() -> Path:
    env = os.environ.get("EDITKIT_ACESTEP_DIR")
    return Path(env).expanduser() if env else Path.home() / ".cache" / "editkit" / "ace-step"


def python(ace: Path) -> Path:
    return ace / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def models_ready(ace: Path, dit: str = DIT, lm: str = LM) -> list[str]:
    """Missing model folders (empty when ready)."""
    ck = ace / "checkpoints"
    want = [dit, lm, "vae", "Qwen3-Embedding-0.6B"]
    return [m for m in want if not (ck / m).is_dir() or not any((ck / m).iterdir())]


def state(ace: Path | None = None) -> dict:
    ace = ace or home()
    return {"dir": str(ace), "cloned": (ace / "acestep").is_dir(), "env": python(ace).exists(),
            "missing_models": models_ready(ace) if (ace / "checkpoints").is_dir() else [DIT, LM, "vae",
                                                                                         "Qwen3-Embedding-0.6B"],
            "free_gb": round(shutil.disk_usage(ace if ace.exists() else ace.parent if ace.parent.exists()
                                               else Path.home()).free / 1e9, 1)}


def ready(ace: Path | None = None) -> bool:
    s = state(ace)
    return s["cloned"] and s["env"] and not s["missing_models"]


def free_ram_gb() -> float | None:
    """Memory macOS can hand out now (free + inactive + speculative + purgeable pages); None elsewhere."""
    try:
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    size = re.search(r"page size of (\d+) bytes", out)
    if not size:
        return None
    pages = 0
    for key in ("free", "inactive", "speculative", "purgeable"):
        m = re.search(rf"Pages {key}:\s+(\d+)", out)
        pages += int(m.group(1)) if m else 0
    return pages * int(size.group(1)) / 2**30


def other_run(ace: Path) -> int | None:
    """The pid of a generation still running on this machine, if any (a stale lock is removed)."""
    lock = ace / LOCK
    if not lock.exists():
        return None
    try:
        pid = int(lock.read_text().strip())
        os.kill(pid, 0)
        return pid
    except (ValueError, ProcessLookupError, PermissionError):
        lock.unlink(missing_ok=True)
        return None


def room(ace: Path) -> str | None:
    """Why a generation must not start now, or None."""
    pid = other_run(ace)
    if pid:
        return (f"another music generation is running (pid {pid}); ACE-Step needs most of the memory — wait for it "
                "to finish. Never run two at once.")
    ram, need = free_ram_gb(), float(os.environ.get("EDITKIT_ACESTEP_MIN_RAM_GB", MIN_FREE_RAM_GB))
    if ram is not None and ram < need:
        return (f"only {ram:.0f} GB of memory is free; ACE-Step needs about {need:.0f} GB — close other apps "
                "(browsers, video editors, other renders) and try again")
    disk = shutil.disk_usage(ace).free / 1e9
    if disk < MIN_FREE_DISK_GB:
        return (f"only {disk:.0f} GB of disk is free; macOS needs room to swap while ACE-Step runs — free at least "
                f"{MIN_FREE_DISK_GB} GB")
    return None
