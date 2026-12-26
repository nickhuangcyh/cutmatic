# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "numpy>=1.26", "starlette>=1.0,<2", "uvicorn>=0.30"]
# ///
"""Open the edit in a browser and play it at once, nothing rendered.

    uv run scripts/studio.py open   [--root DIR] [--no-browser]   # start (or find) the Studio, open it
    uv run scripts/studio.py status [--root DIR]
    uv run scripts/studio.py stop   [--root DIR]

The page plays `.edit/timeline.json` straight from the proxies and the clips' own sound, and
follows every change to the project's files by itself.
"""

from __future__ import annotations

import argparse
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
from editkit.paths import Workspace  # noqa: E402

FIRST_PORT = 4750


def state_file(ws: Workspace) -> Path:
    return ws.edit / "studio" / "server.json"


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


def free_port() -> int:
    for port in [*range(FIRST_PORT, FIRST_PORT + 50), 0]:
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise SystemExit("no free port")


def serve(ws: Workspace) -> int:
    import uvicorn
    from server import make_app

    port, key = free_port(), secrets.token_urlsafe(24)
    path = state_file(ws)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)      # the key lets anyone who has it edit
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"port": port, "key": key, "pid": os.getpid()}, f)
    try:
        uvicorn.run(make_app(ws, key, port), host="127.0.0.1", port=port, log_level="warning",
                    timeout_graceful_shutdown=1)
    finally:
        path.unlink(missing_ok=True)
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("open", "status", "stop", "serve"):
        p = sub.add_parser(name)
        p.add_argument("--root")
        if name == "open":
            p.add_argument("--no-browser", action="store_true", help="print the address only")
    args = ap.parse_args()
    ws = Workspace(args.root)
    if args.cmd in ("open", "serve") and not ws.timeline.exists():
        print("No .edit/timeline.json — the first cut comes before the Studio (vlog-director).")
        return 1
    if args.cmd == "serve":
        return serve(ws)
    s = running(ws)
    if args.cmd == "status":
        print(f"running on port {s['port']} for {ws.root}" if s else "not running")
        return 0
    if args.cmd == "stop":
        if s:
            os.kill(s["pid"], signal.SIGTERM)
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
