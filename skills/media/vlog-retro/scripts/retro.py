# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Look back at how a vlog was made, so the next episode starts from what this one taught.

    uv run scripts/retro.py digest [--session FILE …] [--all-sessions]   the editing sessions in one page:
                                                                         .edit/retro/digest.md
    uv run scripts/retro.py skills [--repo DIR]      installed skills vs the cutmatic repo: which are older,
                                                     which files differ, what the repo changed since
    uv run scripts/retro.py insight "lesson" [--tag thumbnail]   append a lesson to the channel's insights.md

All take `--root DIR` (the footage folder; default: here). `digest` reads Claude Code's session
transcripts (~/.claude/projects/<folder>/<session>.jsonl, often tens of MB) so the agent never has
to: the user's messages with their times, the skills run, errors from tools, scripts the agent wrote
by hand instead of using a skill, hand edits to `.edit/` files, and the time between the user's
messages. Only reads, except `.edit/retro/digest.md` and (`insight`) the channel's insights.md.
"""

from __future__ import annotations

import argparse
import filecmp
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

PROJECTS = Path(os.environ.get("CLAUDE_PROJECTS_DIR", "~/.claude/projects")).expanduser()
# a line that starts like an error (the skills print "ERROR …"; Python, ffmpeg and uv their own)
ERR = re.compile(r"(^|\n)\s*(ERROR\b|FAIL(ED)?\b|Traceback|[A-Za-z]*Error:|error:|Exit code [1-9])")
ADHOC = re.compile(r"python3? - <<|python3? -c |uv run --with|<<'?(EOF|PY)'?|\bffmpeg\b|\bsed -i|\bjq\b")
SKILL_RUN = re.compile(r"skills/([a-z0-9-]+)/scripts/([a-z0-9_]+\.py)(?:\s+([a-z-]+))?")
EDIT_WRITE = re.compile(r"\.edit/[^\s'\"`;|&)]+")
# words that often mark a correction or a request to change something (zh / en)
CORRECTION = re.compile(r"不要|不用|改成|改為|應該|為什麼|怎麼|不是|太|沒有|搞錯|換|再|\?|？|instead|wrong|why|don't|should")
SKIP_USER = ("<command-message>", "<local-command", "<task-notification", "[SYSTEM NOTIFICATION", "<system-reminder")


# ------------------------------------------------------------------ finding the transcripts

def project_dir_for(root: Path) -> Path:
    """Claude Code keeps a folder's sessions in ~/.claude/projects/<path with every non [A-Za-z0-9] as '-'>."""
    return PROJECTS / re.sub(r"[^A-Za-z0-9]", "-", str(root.resolve()))


def sessions_for(root: Path) -> list[Path]:
    d = project_dir_for(root)
    if not d.is_dir():
        return []
    return sorted(d.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)


def read_lines(p: Path):
    with p.open(encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def ts(x: dict) -> datetime | None:
    t = x.get("timestamp")
    try:
        return datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone() if t else None
    except ValueError:
        return None


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""


def result_text(c: dict) -> str:
    v = c.get("content")
    return v if isinstance(v, str) else text_of(v)


def command_arg(text: str) -> str:
    """The text a user typed after a /skill command (`<command-args>…</command-args>`)."""
    m = re.search(r"<command-name>([^<]*)</command-name>.*?<command-args>(.*?)</command-args>", text, re.S)
    return f"{m.group(1)} {m.group(2)}".strip() if m else ""


# ------------------------------------------------------------------ digest

def drop_resent(users: list[dict]) -> list[dict]:
    """A long message sent again within minutes with its end changed (stopped, fixed, sent again): keep the last."""
    out = []
    for u in users:
        if out and u["t"] and out[-1]["t"] and (u["t"] - out[-1]["t"]).total_seconds() < 600:
            a, b = out[-1]["text"], u["text"]
            same = len(os.path.commonprefix([a, b]))
            if same >= 40 and same >= 0.6 * len(a):
                out[-1] = u
                continue
        out.append(u)
    return out


def scan(paths: list[Path], root: Path) -> dict:
    users, errors, adhoc, edits, skills = [], [], [], [], Counter()
    skill_times = defaultdict(list)
    uses = {}
    first = last = None
    for p in paths:
        for x in read_lines(p):
            t = ts(x)
            if t:
                first = t if first is None or t < first else first
                last = t if last is None or t > last else last
            msg = x.get("message") or {}
            if x.get("type") == "user" and not x.get("isSidechain"):
                content = msg.get("content")
                if isinstance(content, list):
                    for c in content:
                        if isinstance(c, dict) and c.get("type") == "tool_result":
                            use = uses.get(c.get("tool_use_id"))
                            out = result_text(c)
                            if use and (c.get("is_error") or ERR.search(out[:4000])):
                                line = next((ln.strip() for ln in out.splitlines() if ERR.search("\n" + ln)), "")
                                errors.append({"t": t, "tool": use["name"], "what": use["what"][:220],
                                               "error": (line or out.strip().splitlines()[0] if out.strip() else "")[:300]})
                origin = (x.get("origin") or {}).get("kind")
                txt = text_of(content)
                if origin == "human" and not x.get("isMeta"):
                    shown = command_arg(txt) if txt.startswith("<command-message>") else txt
                    if shown and not shown.startswith(SKIP_USER):
                        users.append({"t": t, "text": shown.strip()})
            elif x.get("type") == "assistant" and not x.get("isSidechain"):
                for c in msg.get("content") or []:
                    if not isinstance(c, dict) or c.get("type") != "tool_use":
                        continue
                    name, inp = c.get("name", ""), c.get("input") or {}
                    what = inp.get("command") or inp.get("file_path") or inp.get("skill") or inp.get("description") or ""
                    uses[c.get("id")] = {"name": name, "what": str(what)}
                    if name == "Skill":
                        skills[inp.get("skill", "?")] += 1
                        skill_times[inp.get("skill", "?")].append(t)
                    if name == "Bash":
                        cmd = inp.get("command", "")
                        for m in SKILL_RUN.finditer(cmd):
                            key = f"{m.group(1)} {m.group(2)}" + (f" {m.group(3)}" if m.group(3) else "")
                            skills[key] += 1
                            skill_times[m.group(1)].append(t)
                        if ADHOC.search(cmd) and not SKILL_RUN.search(cmd.split("\n")[0]):
                            adhoc.append({"t": t, "what": cmd.strip().splitlines()[0][:200],
                                          "lines": cmd.count("\n") + 1, "desc": inp.get("description", "")})
                        if EDIT_WRITE.search(cmd) and re.search(r"sed -i|> *\S*\.edit/|write_text|json\.dump|open\([^)]*['\"]w", cmd):
                            edits.append({"t": t, "file": EDIT_WRITE.search(cmd).group(0), "how": "Bash",
                                          "desc": inp.get("description", "")})
                    if name in ("Write", "Edit", "NotebookEdit"):
                        f = str(inp.get("file_path", ""))
                        if "/.edit/" in f:
                            edits.append({"t": t, "file": ".edit/" + f.split("/.edit/", 1)[1], "how": name, "desc": ""})
                        elif f.endswith((".py", ".sh")) and "/skills/" not in f:
                            adhoc.append({"t": t, "what": f"wrote {f}", "lines": str(inp.get("content", "")).count("\n") + 1,
                                          "desc": ""})
    for rows in (users, errors, adhoc, edits):      # several sessions: one story, in time order
        rows.sort(key=lambda r: r["t"].timestamp() if r["t"] else 0)
    users = drop_resent(users)
    return {"sessions": [str(p) for p in paths], "first": first, "last": last, "users": users, "errors": errors,
            "adhoc": adhoc, "edits": edits, "skills": skills, "skill_times": skill_times}


def hm(t: datetime | None) -> str:
    return t.strftime("%m-%d %H:%M") if t else "?"


def dur(a: datetime | None, b: datetime | None) -> str:
    if not (a and b):
        return "?"
    m = int((b - a).total_seconds() // 60)
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def render(d: dict, root: Path) -> str:
    out = [f"# How this video was made — {root.name}", "",
           f"{len(d['sessions'])} session(s), {hm(d['first'])} → {hm(d['last'])} ({dur(d['first'], d['last'])}); "
           f"{len(d['users'])} messages from the user, {len(d['errors'])} tool errors, "
           f"{len(d['adhoc'])} hand-written scripts or commands, {len(d['edits'])} hand edits to .edit/.", ""]
    out += ["## The user's messages", "",
            "Each one with the time since the previous one (roughly how long that step took). "
            "`*` marks a message that looks like a correction or a change request: read those first.", ""]
    prev = d["first"]
    for u in d["users"]:
        mark = "*" if CORRECTION.search(u["text"]) else " "
        body = re.sub(r"\s+", " ", u["text"])[:400]
        out.append(f"- {mark} {hm(u['t'])} (+{dur(prev, u['t'])}) {body}")
        prev = u["t"] or prev
    out += ["", "## Skills run", ""]
    spans = {k: (min(v), max(v)) for k, v in d["skill_times"].items() if v and all(v)}
    for k, n in d["skills"].most_common():
        s = k.split()[0]
        a, b = spans.get(s, (None, None))
        out.append(f"- {k} ×{n}" + (f"  ({hm(a)} → {hm(b)})" if a and " " not in k else ""))
    out += ["", "## Tool errors", "", "Each is a candidate for a clearer message or a fix in the skill that printed it.", ""]
    for e in d["errors"][:80]:
        out.append(f"- {hm(e['t'])} {e['tool']}: `{e['what'][:140]}` → {e['error']}")
    if len(d["errors"]) > 80:
        out.append(f"- … {len(d['errors']) - 80} more")
    out += ["", "## Done by hand instead of by a skill", "",
            "Scripts and commands the agent wrote itself. Several on the same step mean the skill is missing a "
            "command or an option.", ""]
    for a in d["adhoc"][:80]:
        out.append(f"- {hm(a['t'])} {a['desc'] + ': ' if a['desc'] else ''}`{a['what']}` ({a['lines']} lines)")
    out += ["", "## Hand edits to .edit/", "",
            "Files a skill owns, edited outside it. A file edited again and again is a step the skill should do.", ""]
    by_file = Counter(e["file"] for e in d["edits"])
    for f, n in by_file.most_common(40):
        out.append(f"- {f} ×{n}")
    out += ["", "## Sessions", ""] + [f"- {s}" for s in d["sessions"]]
    return "\n".join(out) + "\n"


def cmd_digest(root: Path, a) -> int:
    paths = [Path(p).expanduser() for p in a.session] if a.session else sessions_for(root)
    if not paths:
        print(f"no session transcripts for {root} in {project_dir_for(root)} — pass --session FILE "
              "(Claude Code keeps them in ~/.claude/projects/<folder>/<id>.jsonl)")
        return 1
    if not a.session and not a.all_sessions:
        # sessions that touched this footage folder (cwd), all of them: a video often takes several
        paths = [p for p in paths if any(str(root.resolve()) in str(x.get("cwd", "")) for x in _head(p))] or paths
    d = scan(paths, root)
    md = render(d, root)
    out = root / ".edit" / "retro" / "digest.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    flagged = sum(1 for u in d["users"] if CORRECTION.search(u["text"]))
    print(f"wrote {out.relative_to(root)} — {len(paths)} session(s), {dur(d['first'], d['last'])}")
    print(f"  {len(d['users'])} user messages ({flagged} look like corrections), {len(d['errors'])} tool errors, "
          f"{len(d['adhoc'])} things done by hand, {len(d['edits'])} hand edits to .edit/")
    print("read it, then sort each finding: a lasting choice (channel), a fix for a skill, or nothing to keep")
    return 0


def _head(p: Path, n: int = 40):
    for i, x in enumerate(read_lines(p)):
        if i >= n:
            break
        yield x


# ------------------------------------------------------------------ installed skills vs the repo

def installed_skills(root: Path) -> dict[str, Path]:
    out = {}
    for d in (root / ".claude" / "skills", root / ".agents" / "skills", Path("~/.claude/skills").expanduser()):
        if d.is_dir():
            for s in sorted(d.iterdir()):
                if (s / "SKILL.md").exists() and s.name not in out:
                    out[s.name] = s.resolve()
    return out


def repo_dir(arg: str | None) -> Path | None:
    for c in (arg, os.environ.get("CUTMATIC_REPO"), _defaults().get("cutmatic_repo")):
        if c and (Path(c).expanduser() / "skills").is_dir():
            return Path(c).expanduser().resolve()
    return None


def _defaults() -> dict:
    base = os.environ.get("CUTMATIC_CONFIG")
    f = (Path(base).expanduser() if base else Path("~/.config/cutmatic").expanduser()) / "defaults.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def differing(a: Path, b: Path) -> list[str]:
    """Files that differ between two skill folders (caches and shared copies left out)."""
    out = []

    def walk(c: filecmp.dircmp, rel: str):
        for f in c.diff_files + c.left_only + c.right_only:
            if f in ("__pycache__", ".DS_Store") or f.endswith(".pyc"):
                continue
            out.append(f"{rel}{f}")
        for name, sub in c.subdirs.items():
            if name in ("__pycache__", "_shared", "schemas"):
                continue
            walk(sub, f"{rel}{name}/")

    walk(filecmp.dircmp(a, b), "")
    return out


def cmd_skills(root: Path, a) -> int:
    inst = installed_skills(root)
    repo = repo_dir(a.repo)
    if repo is None:
        print("where is the cutmatic repo? pass --repo DIR (or set CUTMATIC_REPO); without it only the installed "
              "skills are listed")
        for k, p in inst.items():
            print(f"  {k}: {p}")
        return 1
    rskills = {p.parent.name: p.parent for p in (repo / "skills").glob("*/*/SKILL.md")}
    oldest = None
    print(f"repo: {repo}")
    for name, p in inst.items():
        if name not in rskills:
            continue
        diff = differing(p, rskills[name])
        mt = datetime.fromtimestamp((p / "SKILL.md").stat().st_mtime)
        oldest = mt if oldest is None or mt < oldest else oldest
        print(f"  {name:<24} {'same as the repo' if not diff else str(len(diff)) + ' file(s) differ: ' + ', '.join(diff[:6])}")
    new = sorted(set(rskills) - set(inst))
    if new:
        print(f"  in the repo, not installed here: {', '.join(new)}")
    if oldest:
        try:
            log = subprocess.run(["git", "-C", str(repo), "log", "--oneline", "--no-merges",
                                  f"--since={oldest.isoformat()}"], capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            log = ""
        if log.strip():
            print(f"\nrepo commits since these skills were installed ({oldest:%Y-%m-%d}) — a problem met here may "
                  "already be fixed there:")
            print("\n".join("  " + ln for ln in log.strip().splitlines()[:30]))
    print("\nA file that differs only because the repo is newer is no finding. A file changed in the installed "
          "copy (newer than the install) is a fix made during the edit: bring it back to the repo.")
    return 0


# ------------------------------------------------------------------ insights

def channel_dir(root: Path) -> Path | None:
    p = root / ".edit" / "project.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8")).get("channel")
    except (OSError, ValueError):
        return None
    return Path(d).expanduser() if d else None


def cmd_insight(root: Path, a) -> int:
    d = channel_dir(root)
    if d is None:
        print("this project is not linked to a channel folder (youtube-metadata: metadata.py channel use DIR)")
        return 1
    f = d / "insights.md"
    head = f"## {datetime.now():%Y-%m-%d} · {root.name} (vlog-retro)"
    text = f.read_text(encoding="utf-8") if f.exists() else "# Channel insights\n"
    if head not in text:
        text = text.rstrip() + f"\n\n{head}\n"
    line = f"- {'[' + a.tag + '] ' if a.tag else ''}{a.text.strip()}"
    if line in text:
        print(f"already in {f}")
        return 0
    f.write_text(text.rstrip() + "\n" + line + "\n", encoding="utf-8")
    print(f"added to {f}: {line}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", help="the footage folder (default: here)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("digest")
    s.add_argument("--session", action="append", help="a session transcript (.jsonl); repeat for several")
    s.add_argument("--all-sessions", action="store_true", help="every session of this folder, not only those "
                   "whose working directory is it")
    s = sub.add_parser("skills")
    s.add_argument("--repo")
    s = sub.add_parser("insight")
    s.add_argument("text")
    s.add_argument("--tag", help="title, thumbnail, edit, music, captions, localize, publish …")
    for s in sub.choices.values():      # `digest --root DIR` works as well as `--root DIR digest`
        s.add_argument("--root", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    a = ap.parse_args()
    root = Path(a.root).expanduser().resolve() if a.root else Path.cwd()
    return {"digest": cmd_digest, "skills": cmd_skills, "insight": cmd_insight}[a.cmd](root, a)


if __name__ == "__main__":
    sys.exit(main())
