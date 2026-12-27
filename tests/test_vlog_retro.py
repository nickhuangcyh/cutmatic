"""vlog-retro: the session transcript read into one page — the user's messages (not tool results,
notifications or meta lines), tool errors, hand-written scripts, hand edits to .edit/ — and
lessons appended to the channel's insights.md."""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "skills" / "media" / "vlog-retro" / "scripts" / "retro.py"


def line(**kw):
    return json.dumps(kw, ensure_ascii=False)


def transcript(root: Path) -> list[str]:
    cwd = str(root)
    return [
        line(type="user", timestamp="2026-12-19T02:51:00Z", cwd=cwd, origin={"kind": "human"},
             message={"role": "user", "content": "<command-message>vlog-director</command-message>\n"
                      "<command-name>/vlog-director</command-name>\n<command-args>幫我剪第六段</command-args>"}),
        line(type="assistant", timestamp="2026-12-19T02:52:00Z", cwd=cwd,
             message={"role": "assistant", "content": [
                 {"type": "tool_use", "id": "t1", "name": "Bash", "input": {
                     "command": f'cd "{cwd}" && uv run .claude/skills/video-thumbnail/scripts/thumbnail.py render',
                     "description": "Render thumbnails"}},
                 {"type": "tool_use", "id": "t2", "name": "Bash", "input": {
                     "command": "ffmpeg -y -loop 1 -i IMG_4386.jpg -t 7 .edit/assets/still/still-01.mp4",
                     "description": "Make end-image clip"}},
                 {"type": "tool_use", "id": "t3", "name": "Edit", "input": {
                     "file_path": f"{cwd}/.edit/plan/thumbnails.json", "old_string": "a", "new_string": "b"}},
                 {"type": "tool_use", "id": "t4", "name": "Skill", "input": {"skill": "video-localize"}}]}),
        line(type="user", timestamp="2026-12-19T02:53:00Z", cwd=cwd,
             message={"role": "user", "content": [
                 {"type": "tool_result", "tool_use_id": "t1",
                  "content": "ERROR 4 variants — YouTube's Test & Compare takes 3; keep the best 3"},
                 {"type": "tool_result", "tool_use_id": "t2", "content": "ok"}]}),
        line(type="user", timestamp="2026-12-19T03:30:00Z", cwd=cwd, origin={"kind": "task-notification"},
             message={"role": "user", "content": "<task-notification>done</task-notification>"}),
        line(type="user", timestamp="2026-12-19T03:40:00Z", cwd=cwd, isMeta=True, origin={"kind": "human"},
             message={"role": "user", "content": "meta line"}),
        line(type="user", timestamp="2026-12-19T04:00:00Z", cwd=cwd, origin={"kind": "human"},
             message={"role": "user", "content": "最後片尾的圖片那段怎麼沒有音樂"}),
        "not json",
    ]


def test_digest(tmp_path, monkeypatch):
    root = tmp_path / "ep6 第六段"
    (root / ".edit").mkdir(parents=True)
    projects = tmp_path / "projects"
    import re
    d = projects / re.sub(r"[^A-Za-z0-9]", "-", str(root.resolve()))
    d.mkdir(parents=True)
    (d / "s1.jsonl").write_text("\n".join(transcript(root.resolve())) + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), "digest"], capture_output=True, text=True,
                       env={"CLAUDE_PROJECTS_DIR": str(projects), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stdout + r.stderr
    md = (root / ".edit" / "retro" / "digest.md").read_text(encoding="utf-8")
    users = md.split("## The user's messages")[1].split("## Skills run")[0]
    assert "/vlog-director 幫我剪第六段" in users
    assert "* " in users and "最後片尾的圖片那段怎麼沒有音樂" in users      # a question: flagged as a correction
    assert "task-notification" not in users and "meta line" not in users
    assert "video-thumbnail thumbnail.py render" in md and "video-localize ×1" in md
    assert "4 variants" in md.split("## Tool errors")[1]
    assert "Make end-image clip" in md.split("## Done by hand")[1]
    assert ".edit/plan/thumbnails.json ×1" in md and ".edit/assets/still/still-01.mp4" in md
    assert "2 user messages" in r.stdout


def test_digest_without_transcripts(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(tmp_path), "digest"], capture_output=True,
                       text=True, env={"CLAUDE_PROJECTS_DIR": str(tmp_path / "none"), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 1 and "--session" in r.stdout


def test_insight_appends_once(tmp_path):
    ch = tmp_path / "channel"
    ch.mkdir()
    root = tmp_path / "ep6"
    (root / ".edit").mkdir(parents=True)
    (root / ".edit" / "project.json").write_text(json.dumps({"version": 1, "channel": str(ch)}))
    for _ in range(2):
        r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), "insight",
                            "縮圖文字要自己就看得懂", "--tag", "thumbnail"], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
    text = (ch / "insights.md").read_text(encoding="utf-8")
    assert text.count("[thumbnail] 縮圖文字要自己就看得懂") == 1 and "(vlog-retro)" in text


def test_skills_compares_with_repo(tmp_path):
    root = tmp_path / "ep6"
    inst = root / ".claude" / "skills" / "youtube-publish"
    inst.mkdir(parents=True)
    (inst / "SKILL.md").write_text("old")
    r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), "skills", "--repo", str(REPO)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "youtube-publish" in r.stdout and "differ" in r.stdout and "not installed here" in r.stdout


def test_digest_of_two_sessions_is_in_time_order(tmp_path):
    root = tmp_path / "ep8"
    (root / ".edit").mkdir(parents=True)
    cwd = str(root.resolve())

    def said(hhmm, text):
        return line(type="user", timestamp=f"2026-12-26T{hhmm}:00Z", cwd=cwd, origin={"kind": "human"},
                    message={"role": "user", "content": text})
    long = "我改完 review.md 了，幫我套用到字幕，然後把第三段的配樂換成比較安靜的一首，音量也再小一點，"
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text("\n".join([said("01:00", "第一句"), said("05:00", long + "還有"), said("05:02", long + "最後輸出預覽")]), encoding="utf-8")
    b.write_text(said("03:00", "打開 Studio"), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), "digest", "--session", str(a), "--session", str(b), "--root", str(root)],
                       capture_output=True, text=True, env={"CLAUDE_PROJECTS_DIR": str(tmp_path / "none"), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stdout + r.stderr
    md = (root / ".edit" / "retro" / "digest.md").read_text(encoding="utf-8")
    assert md.index("第一句") < md.index("打開 Studio") < md.index("最後輸出預覽") and "+-" not in md
    assert "3 user messages" in r.stdout                     # the message sent again counts once
