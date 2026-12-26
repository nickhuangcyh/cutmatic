# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2.4,<3", "jsonschema>=4.22", "numpy>=1.26", "jieba>=0.42", "opencc-python-reimplemented>=0.1.7"]
# ///
"""The Studio's edit commands as MCP tools, for an agent working next to the user.

    claude mcp add video-studio -- uv run <this skill>/scripts/mcp_server.py [--root DIR]

Same commands, checks, log and undo as the page and `studio.py op`. It works on the project in
the folder the agent runs in, whether the Studio is open or not.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
import context  # noqa: E402
import exporting  # noqa: E402
from editkit import ops, schemas  # noqa: E402
from editkit.paths import Workspace  # noqa: E402
from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--root")
ROOT = ap.parse_args().root if __name__ == "__main__" else None

server = MCPServer("video-studio", instructions=(
    "Edit the vlog that is open in the Studio. The user sees each change within a second, nothing is rendered. "
    "Call get_context first when they say 'this', 'here' or 'that part'. Put everything one request needs into one "
    "apply_ops call: it is one undo step."))


def commands() -> str:
    out = []
    for s in schemas.load("studio-op")["oneOf"]:
        args = [f"{k}{'' if k in s.get('required', []) else '?'}" + (f" ({p['description']})" if p.get("description") else "")
                for k, p in s["properties"].items() if k != "op"]
        out.append(f"- {s['title']}: {s['description']} Arguments: {', '.join(args)}")
    return "\n".join(out)


def project() -> Workspace:
    ws = Workspace(ROOT)
    if not ws.timeline.exists():
        raise ToolError("No .edit/timeline.json here: run the agent in the footage folder, after the first cut.")
    return ws


def attempt(fn) -> Any:
    try:
        return fn()
    except (ops.OpError, schemas.SchemaError, RuntimeError) as ex:
        raise ToolError(str(ex)) from None


@server.tool(description="Where the user is in the Studio: the playhead, the selected clip or music block, what is said and "
                         "shown there; also the levels, the last steps and whether they can be undone.")
def get_context() -> dict[str, Any]:
    return context.get(project())


@server.tool(description="Find places in the cut: a time ('2:14'), an id (c012, k0034, S03, M2), or words that are said, "
                         "shown, captioned or on a card.")
def find(text: str) -> dict[str, Any]:
    return context.find(project(), text)


@server.tool(description="Change the edit. All commands happen as one step, or none does. `label`: what this step does, in "
                         "the user's language, a few words; it is shown next to Undo.\nCommands ({\"op\": name, …}):\n" + commands())
def apply_ops(ops_list: list[dict[str, Any]], label: str) -> dict[str, Any]:
    done = attempt(lambda: ops.apply(project(), ops_list, by="agent", label=label))
    return {"step": ops.summary(done)} if done else {"step": None, "note": "nothing changed: it is already so"}


@server.tool(description="Take back the last step, whoever made it (the user or you).")
def undo() -> dict[str, Any]:
    return {"undone": ops.summary(attempt(lambda: ops.undo(project(), by="agent")))}


@server.tool(description="Do the step that was last undone again.")
def redo() -> dict[str, Any]:
    return {"redone": ops.summary(attempt(lambda: ops.redo(project(), by="agent")))}


@server.tool(description="Mix, render and check the video as the cut is now. Only when the user asks for the file. It runs in the "
                         "background (minutes); they can go on editing. If the answer lists changes since they approved the edit, show "
                         "them that list and call again with confirmed=true only after they agree. size: 'final' (full) or 'preview' (1080p).")
def export(size: str = "final", confirmed: bool = False) -> dict[str, Any]:
    ws = project()
    try:
        return exporting.show(exporting.start(ws, size, confirmed, by="agent"))
    except exporting.NotConfirmed as ex:
        return {"not_started": str(ex), "changed_since_approval": ex.changed}
    except (ops.OpError, schemas.SchemaError, RuntimeError) as ex:
        raise ToolError(str(ex)) from None


@server.tool(description="How far the export is, or what came out: the file, and the checks that failed with their times.")
def export_status() -> dict[str, Any]:
    return exporting.show(exporting.status(project()))


if __name__ == "__main__":
    server.run()
