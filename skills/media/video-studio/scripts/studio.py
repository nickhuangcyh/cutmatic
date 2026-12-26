# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26", "starlette>=1.0,<2", "uvicorn>=0.30", "jieba>=0.42",
#                 "opencc-python-reimplemented>=0.1.7"]
# ///
"""Open the edit in a browser and play it at once, nothing rendered; change it from here too.

    uv run scripts/studio.py open   [--root DIR] [--no-browser]   # start (or find) the Studio, open it
    uv run scripts/studio.py status [--root DIR]
    uv run scripts/studio.py stop   [--root DIR]

    uv run scripts/studio.py context                    # where the user is, what is there, levels, last steps
    uv run scripts/studio.py find "2:14" | c012 | "words said or shown"
    uv run scripts/studio.py op '[{"op": "set_mix", "duck_db": 22}]' --label "講話時配樂小聲"
    uv run scripts/studio.py undo | redo | commands
    uv run scripts/studio.py export [--preview] [--confirmed] [--no-wait] | --status | --cancel

The page plays `.edit/timeline.json` straight from the proxies and the clips' own sound, and
follows every change to the project's files by itself. `op` works with the page open or closed;
one call is one undo step. `commands` lists what there is. `export` mixes, renders and checks the cut as it is
now (4K; `--preview` 1080p) while editing goes on; it stops first when the user changed something after approving.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit import ops, schemas  # noqa: E402
from editkit.filelock import Busy  # noqa: E402
from editkit.paths import Workspace  # noqa: E402

FIRST_PORT = 4750


def state_file(ws: Workspace) -> Path:
    return ws.edit / "studio" / "server.json"


def forget(ws: Workspace, pid: int) -> None:
    """Remove the state of the server that ended, unless a newer one wrote its own."""
    with contextlib.suppress(OSError, ValueError):
        if json.loads(state_file(ws).read_text(encoding="utf-8")).get("pid") == pid:
            state_file(ws).unlink()


def running(ws: Workspace) -> dict | None:
    """The Studio already serving this project, if it answers."""
    try:
        s = json.loads(state_file(ws).read_text(encoding="utf-8"))
        req = urllib.request.Request(f"http://127.0.0.1:{s['port']}/api/health",
                                     headers={"Authorization": f"Bearer {s['key']}"})
        with urllib.request.urlopen(req, timeout=2) as r:
            return s if json.load(r).get("root") == str(ws.root) else None
    except (OSError, ValueError, KeyError, urllib.error.URLError):
        return None


def free_port() -> socket.socket:
    """A socket on the first free port. It stays bound, so two Studios opened at once never get the same one."""
    for port in [*range(FIRST_PORT, FIRST_PORT + 50), 0]:
        s = socket.socket()
        try:
            s.bind(("127.0.0.1", port))
            return s
        except OSError:
            s.close()
    raise SystemExit("no free port")


def serve(ws: Workspace) -> int:
    import uvicorn
    from server import make_app

    sock, key = free_port(), secrets.token_urlsafe(24)
    port = sock.getsockname()[1]
    path = state_file(ws)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)      # the key lets anyone who has it edit
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"port": port, "key": key, "pid": os.getpid()}, f)
    try:
        with contextlib.suppress(KeyboardInterrupt):
            uvicorn.Server(uvicorn.Config(make_app(ws, key, port), log_level="warning", timeout_graceful_shutdown=1)).run(sockets=[sock])
    finally:
        forget(ws, os.getpid())
    return 0


def start(ws: Workspace) -> dict:
    log = ws.edit / "studio" / "server.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w", encoding="utf-8") as f:
        p = subprocess.Popen([sys.executable, str(HERE / "studio.py"), "serve", "--root", str(ws.root)],
                             stdin=subprocess.DEVNULL, stdout=f, stderr=f, start_new_session=True)
    for _ in range(100):
        if s := running(ws):
            return s
        if p.poll() is not None:
            break
        time.sleep(0.1)
    raise SystemExit(f"The Studio did not start:\n{log.read_text(encoding='utf-8')[-1500:]}")


def edit(ws: Workspace, args) -> int:
    """The commands that read or change the edit, for an agent or a script."""
    import context
    try:
        if args.cmd == "context":
            print(context.show(context.get(ws)))
        elif args.cmd == "find":
            print(context.show(context.find(ws, args.text)))
        elif args.cmd == "op":
            text = sys.stdin.read() if args.json == "-" else args.json
            try:
                asked = json.loads(text)
            except ValueError as ex:
                raise ops.OpError(f"that is not JSON: {ex}") from None
            step = ops.apply(ws, asked if isinstance(asked, list) else [asked], by=args.by, label=args.label)
            print(context.show(ops.summary(step)) if step else "nothing changed: it is already so")
        else:
            step = (ops.undo if args.cmd == "undo" else ops.redo)(ws, by=args.by)
            print(f"{args.cmd}: {context.show(ops.summary(step))}")
    except (ops.OpError, schemas.SchemaError, Busy) as ex:
        print(ex)
        return 1
    return 0


def export(ws: Workspace, args) -> int:
    import exporting
    if args.status:
        print(exporting.dump(exporting.show(exporting.status(ws))))
        return 0
    if args.cancel:
        print("cancelled" if exporting.cancel(ws) else "no export is running")
        return 0
    try:
        exporting.start(ws, "preview" if args.preview else "final", args.confirmed, by="agent")
    except exporting.NotConfirmed as ex:
        print(f"{ex}\n{exporting.dump(ex.changed)}")
        return 1
    except (ops.OpError, Busy) as ex:
        print(ex)
        return 1
    if args.no_wait:
        print("exporting; ask with --status")
        return 0
    st = exporting.follow(ws)
    print(exporting.dump(exporting.show(st)))
    return 0 if st["state"] == "done" and st["report"]["passed"] else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("open", "status", "stop", "serve"):
        p = sub.add_parser(name)
        p.add_argument("--root")
        if name == "open":
            p.add_argument("--no-browser", action="store_true", help="print the address only")
    for name in ("context", "find", "op", "undo", "redo", "commands"):
        p = sub.add_parser(name)
        p.add_argument("--root")
        if name == "find":
            p.add_argument("text")
        if name == "op":
            p.add_argument("json", help="one command or a list of them; - reads it from stdin")
            p.add_argument("--label", help="what this step does, in the user's words (shown next to Undo)")
        if name in ("op", "undo", "redo"):
            p.add_argument("--by", choices=ops.BY, default="agent")
    p = sub.add_parser("export")
    p.add_argument("--root")
    p.add_argument("--preview", action="store_true", help="1080p instead of full size")
    p.add_argument("--confirmed", action="store_true", help="the user saw what changed since they approved, and agrees")
    p.add_argument("--no-wait", action="store_true", help="return at once")
    p.add_argument("--status", action="store_true")
    p.add_argument("--cancel", action="store_true")
    p = sub.add_parser("run-export")                      # what `export` and the page start
    p.add_argument("--root")
    p.add_argument("--id", required=True)
    args = ap.parse_args()
    if args.cmd == "commands":
        print(json.dumps(schemas.load("studio-op")["oneOf"], ensure_ascii=False, indent=1))
        return 0
    ws = Workspace(args.root)
    if args.cmd not in ("status", "stop") and not ws.timeline.exists():
        print("No .edit/timeline.json — the first cut comes before the Studio (vlog-director).")
        return 1
    if args.cmd == "serve":
        return serve(ws)
    if args.cmd == "export":
        return export(ws, args)
    if args.cmd == "run-export":
        import exporting
        return exporting.run(ws, args.id)
    if args.cmd in ("context", "find", "op", "undo", "redo"):
        return edit(ws, args)
    s = running(ws)
    if args.cmd == "status":
        print(f"running on port {s['port']} for {ws.root}" if s else "not running")
        return 0
    if args.cmd == "stop":
        if s:
            os.kill(s["pid"], signal.SIGTERM)
            for _ in range(80):                       # gone before we say so: an `open` right after must start a new one
                if not running(ws):
                    break
                time.sleep(0.05)
            forget(ws, s["pid"])
        print("stopped" if s else "not running")
        return 0
    s = s or start(ws)
    url = f"http://127.0.0.1:{s['port']}/?key={s['key']}"
    print(f"Studio: {url}")
    if not args.no_browser:
        webbrowser.open(url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
