#!/usr/bin/env python3
"""Validate every SKILL.md against the Agent Skills rules that `npx skills` relies on.

Checks: frontmatter present; every value is valid in strict YAML (`npx skills` skips a
skill whose frontmatter its YAML parser rejects); `name` matches the folder, is
lowercase-hyphen and unique across categories; `description` present and <= 1024 chars;
body < 500 lines; every relative file referenced in backticks under scripts/ references/
assets/ exists.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
REF_RE = re.compile(r"`((?:scripts|references|assets)/[^`\s*<>]+)`")


INDICATORS = tuple("-?:,[]{}#&*!%@`")


def plain_scalar_problem(value: str) -> str | None:
    """Why an unquoted one-line YAML value breaks a strict parser, or None. `: ` reads as a
    nested mapping and ` #` starts a comment; quote the value or fold it (`key: >-`)."""
    if not value or value[0] in "'\"" or value in (">", "|", ">-", "|-", ">+", "|+"):
        return None
    if ": " in value or value.endswith(":"):
        return "contains ': ' (strict YAML reads a nested mapping)"
    if " #" in value:
        return "contains ' #' (strict YAML starts a comment there)"
    if value.startswith(INDICATORS):
        return f"starts with '{value[0]}', a YAML indicator"
    return None


def yaml_problems(text: str) -> list[str]:
    out = []
    end = text.find("\n---", 4)
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m and (why := plain_scalar_problem(m.group(2).strip())):
            out.append(f"`{m.group(1)}` {why} — write it as `{m.group(1)}: >-` with the text indented below")
    return out


def frontmatter(text: str) -> tuple[dict, str] | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    meta: dict[str, str] = {}
    key = None
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            meta[key] = val.strip("'\"") if val not in (">", "|", ">-", "|-") else ""
        elif key and line.startswith((" ", "\t")):
            meta[key] = (meta[key] + " " + line.strip()).strip()
    return meta, text[end + 4:]


def main() -> int:
    errors, seen = [], {}
    skills = sorted(REPO.glob("skills/*/*/SKILL.md"))
    for md in skills:
        folder = md.parent
        rel = md.relative_to(REPO)
        parsed = frontmatter(md.read_text(encoding="utf-8"))
        if not parsed:
            errors.append(f"{rel}: missing YAML frontmatter")
            continue
        meta, body = parsed
        errors += [f"{rel}: {p}" for p in yaml_problems(md.read_text(encoding="utf-8"))]
        name, desc = meta.get("name", ""), meta.get("description", "")
        if name != folder.name:
            errors.append(f"{rel}: name '{name}' must equal folder '{folder.name}'")
        if not NAME_RE.match(name) or len(name) > 64:
            errors.append(f"{rel}: name must be lowercase letters, digits and single hyphens (<= 64)")
        if name in seen:
            errors.append(f"{rel}: name '{name}' already used by {seen[name]}")
        seen[name] = rel
        if not desc:
            errors.append(f"{rel}: description is required")
        elif len(desc) > 1024:
            errors.append(f"{rel}: description is {len(desc)} chars (max 1024)")
        if body.count("\n") > 500:
            errors.append(f"{rel}: body has {body.count(chr(10))} lines (keep under 500; move detail to references/)")
        for ref in set(REF_RE.findall(body)):
            if not (folder / ref.split("#")[0]).exists():
                errors.append(f"{rel}: references missing file `{ref}`")
    for e in errors:
        print(e)
    print(f"{len(skills)} skills checked, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
