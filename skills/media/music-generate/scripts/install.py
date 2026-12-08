# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Install ACE-Step 1.5 for music-generate (once per machine; ~13 GB of disk).

    uv run scripts/install.py            # says what it would do and how much disk it takes
    uv run scripts/install.py --yes      # does it: clone, environment, models

Goes to ~/.cache/editkit/ace-step (or $EDITKIT_ACESTEP_DIR), at the ACE-Step version this
skill was tested with. Ask the user before passing --yes: it downloads ~11 GB.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import acestep_env as env  # noqa: E402


def run(cmd: list[str], cwd: Path | None = None) -> None:
    print("  $ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--yes", action="store_true", help="really download and install")
    a = ap.parse_args()
    ace = env.home()
    s = env.state(ace)
    if env.ready(ace):
        print(f"ACE-Step 1.5 is installed: {ace}")
        return 0
    todo = []
    if not s["cloned"]:
        todo.append(f"clone ACE-Step 1.5 ({env.COMMIT[:7]}) into {ace}")
    if not s["env"]:
        todo.append("create its Python environment with uv (PyTorch, MLX on Apple Silicon: ~1 GB)")
    if s["missing_models"]:
        todo.append(f"download the models ({', '.join(s['missing_models'])}: ~10 GB, from Hugging Face)")
    print("To install ACE-Step 1.5:\n" + "\n".join(f"  - {t}" for t in todo))
    print(f"Disk: {s['free_gb']} GB free, about {env.NEED_GB} GB needed.")
    if s["free_gb"] < env.NEED_GB:
        print("Not enough free disk: free some space, or set EDITKIT_ACESTEP_DIR to a folder on another drive.")
        return 1
    if not a.yes:
        print("Nothing done. Ask the user, then run again with --yes.")
        return 0
    if not shutil.which("git") or not shutil.which("uv"):
        print("git and uv are needed.")
        return 1
    if not s["cloned"]:
        ace.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--quiet", env.REPO, str(ace)])
        run(["git", "checkout", "--quiet", env.COMMIT], cwd=ace)
    if not s["env"]:
        run(["uv", "sync"], cwd=ace)
    if env.models_ready(ace):
        run(["uv", "run", "acestep-download"], cwd=ace)
    missing = env.models_ready(ace)
    if missing:
        print(f"Still missing after the download: {', '.join(missing)}")
        return 1
    print(f"ACE-Step 1.5 is ready: {ace}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
