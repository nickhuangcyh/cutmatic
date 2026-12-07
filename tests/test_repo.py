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


def test_frontmatter_values_a_strict_yaml_parser_rejects_are_caught():
    sys.path.insert(0, str(REPO / "tools"))
    import validate_skills as v
    assert "nested mapping" in v.plain_scalar_problem('Mix the sound when it needs finishing: "混音", "duck"')
    assert "comment" in v.plain_scalar_problem("Render it #2 times")
    assert v.plain_scalar_problem("`--list` first") is not None
    for ok in (">-", '"quoted: fine"', "plain text, no colon-space", "time 10:30 is fine"):
        assert v.plain_scalar_problem(ok) is None, ok
    text = "---\nname: x\ndescription: >-\n  a: b\n---\nbody\n"
    assert v.yaml_problems(text) == [] and v.frontmatter(text)[0]["description"] == "a: b"
