"""Building blocks for each skill's `scripts/check_setup.py`.

Every check prints one line: `[ok|missing|warn] name: detail`, plus a fix when
something is missing. The process exits non-zero if any required check failed,
so the agent can stop early with an actionable message instead of failing mid-edit.
"""

from __future__ import annotations

import importlib.util
import os
import platform
import shutil
import sys
from dataclasses import dataclass, field

from . import ffmpeg


@dataclass
class Report:
    skill: str
    results: list[tuple[str, str, str, str]] = field(default_factory=list)  # status, name, detail, fix

    def add(self, ok: bool, name: str, detail: str = "", fix: str = "", required: bool = True) -> bool:
        status = "ok" if ok else ("missing" if required else "warn")
        self.results.append((status, name, detail, fix))
        return ok

    @property
    def ok(self) -> bool:
        return all(s != "missing" for s, *_ in self.results)

    def finish(self) -> None:
        for status, name, detail, fix in self.results:
            line = f"[{status}] {name}"
            if detail:
                line += f": {detail}"
            print(line)
            if status != "ok" and fix:
                print(f"         fix: {fix}")
        print(f"\n{self.skill}: {'ready' if self.ok else 'not ready — fix the items above and run again'}")
        sys.exit(0 if self.ok else 1)


def check_ffmpeg(r: Report, filters: list[str] | None = None, required_filters: bool = True) -> None:
    hint = ffmpeg.INSTALL_HINT.get(sys.platform, "install ffmpeg")
    for tool in ("ffmpeg", "ffprobe"):
        path = ffmpeg.find(tool)
        r.add(bool(path), tool, path or "not found", hint)
    if filters and ffmpeg.find("ffmpeg"):
        miss = ffmpeg.missing_filters(filters)
        r.add(not miss, "ffmpeg filters",
              "all present: " + ", ".join(filters) if not miss else "missing: " + ", ".join(miss),
              hint, required=required_filters)


def check_module(r: Report, module: str, purpose: str, required: bool = True) -> bool:
    ok = importlib.util.find_spec(module) is not None
    return r.add(ok, module, purpose if ok else f"needed for {purpose}",
                 "it is declared in the script header; run scripts with `uv run`", required)


def check_binary(r: Report, name: str, purpose: str, fix: str, required: bool = True) -> bool:
    path = shutil.which(name)
    return r.add(bool(path), name, path or f"needed for {purpose}", fix, required)


def check_env(r: Report, var: str, purpose: str) -> bool:
    return r.add(bool(os.environ.get(var)), var, "set" if os.environ.get(var) else f"optional: {purpose}",
                 f"export {var}=...", required=False)


def machine() -> str:
    return f"{platform.system()} {platform.machine()}, Python {platform.python_version()}"
