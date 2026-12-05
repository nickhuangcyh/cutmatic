import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_shared_copies_in_sync():
    r = subprocess.run([sys.executable, "tools/sync_shared.py", "--check"], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_skills_valid():
    r = subprocess.run([sys.executable, "tools/validate_skills.py"], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
