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


def test_marketplace_lists_every_skill_under_its_category():
    """`npx skills add` groups skills by the plugin that lists them in .claude-plugin/marketplace.json;
    a skill left out shows up under "Other". Each category folder is one plugin named <category>-skills."""
    import json

    manifest = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
    listed = {}
    for plugin in manifest["plugins"]:
        assert plugin["source"] == "./" and plugin["strict"] is False, plugin["name"]
        for path in plugin["skills"]:
            assert path not in listed, f"{path} is listed twice"
            listed[path] = plugin["name"]
    on_disk = {f"./{p.parent.relative_to(REPO).as_posix()}" for p in (REPO / "skills").glob("*/*/SKILL.md")}
    assert set(listed) == on_disk, f"missing: {sorted(on_disk - set(listed))}, stale: {sorted(set(listed) - on_disk)}"
    for path, plugin in listed.items():
        assert plugin == f"{path.split('/')[2]}-skills", f"{path} is listed under {plugin}"
