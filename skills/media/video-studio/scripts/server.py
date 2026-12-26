"""The local web server behind the Studio page.

Only this computer can reach it (127.0.0.1), and only with the random key in the address
studio.py opens: the first visit turns it into a cookie. Requests that name another host or
come from another site are refused, so a web page open in the same browser cannot reach in.
Media is served by id from this project's own indexes; no path is ever taken from a request.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import secrets
import sys
import threading
from pathlib import Path

import view as V
from editkit import cardhtml
from editkit.paths import Workspace
from media import Media, NotFound
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    StreamingResponse,
)
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

APP = Path(__file__).resolve().parent.parent / "assets" / "app"
POLL = 0.25                  # s between looks at the project's files


class Guard:
    """Host, origin and key checks on every request."""

    def __init__(self, app, token: str, port: int):
        self.app, self.token = app, token
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.cookie = f"studio_{port}"

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send) if scope["type"] == "lifespan" else None
        req = Request(scope)
        host, origin = req.headers.get("host", ""), req.headers.get("origin")
        if host not in self.hosts or (origin and origin.removeprefix("http://") not in self.hosts):
            return await PlainTextResponse("wrong host", 403)(scope, receive, send)
        same = lambda s: secrets.compare_digest((s or "").encode(), self.token.encode())  # noqa: E731
        if req.url.path == "/" and same(req.query_params.get("key")):
            r = RedirectResponse("/", 303)
            r.set_cookie(self.cookie, self.token, httponly=True, samesite="strict")
            return await r(scope, receive, send)
        if not (same(req.cookies.get(self.cookie)) or same(req.headers.get("authorization", "").removeprefix("Bearer "))):
            return await PlainTextResponse("Open the Studio again with: studio.py open", 401)(scope, receive, send)
        await self.app(scope, receive, send)


class Studio:
    def __init__(self, ws: Workspace):
        self.ws, self.media = ws, Media(ws)
        self.seq = 0
        self.changed = asyncio.Condition()
        self.levels: dict | None = None
        self._measuring = threading.Lock()
        self._again = False
        self.stopping = False

    def stamps(self) -> list:
        out = []
        for p in V.watched(self.ws):
            try:
                st = p.stat()
                out.append((st.st_mtime_ns, st.st_size))
            except OSError:
                out.append(None)
        return out

    async def bump(self) -> None:
        async with self.changed:
            self.seq += 1
            self.changed.notify_all()

    async def watch(self) -> None:
        last = self.stamps()
        while True:
            await asyncio.sleep(POLL)
            now = await run_in_threadpool(self.stamps)
            if now != last:
                last = now
                await self.bump()

    def view(self) -> dict:
        v = V.build(self.ws)
        v["levels"] = self.levels
        return v

    def prepare(self, loop) -> None:
        """Media, then levels, for the current cut. One run at a time; a change meanwhile runs it once more."""
        if not self._measuring.acquire(blocking=False):
            self._again = True
            return
        try:
            while True:
                self._again = False
                v = V.build(self.ws)
                self.media.warm(v)
                new = self.media.levels(v)
                if new != self.levels:
                    self.levels = new
                    asyncio.run_coroutine_threadsafe(self.bump(), loop)
                if not self._again:
                    return
        except Exception as ex:  # noqa: BLE001 - a half-written file: the next change tries again
            print(f"studio: preparing media: {ex}", file=sys.stderr)
        finally:
            self._measuring.release()

    async def prepare_on_change(self) -> None:
        loop, seen = asyncio.get_running_loop(), None
        while True:
            if seen != self.seq:
                seen = self.seq
                await run_in_threadpool(self.prepare, loop)
            async with self.changed:
                if seen == self.seq:
                    await self.changed.wait()


def make_app(ws: Workspace, token: str, port: int) -> Starlette:
    studio = Studio(ws)
    fonts = cardhtml.card_font()

    def handler(fn):
        async def run(req: Request):
            try:
                return await run_in_threadpool(fn, req)
            except NotFound:
                return PlainTextResponse("not found", 404)
            except (ValueError, OSError, RuntimeError) as ex:
                return JSONResponse({"error": str(ex)}, 500)
        return run

    def file(path: Path, kind: str) -> FileResponse:
        return FileResponse(path, media_type=kind, headers={"Cache-Control": "no-cache"})

    def get_view(_req):
        seq = studio.seq
        return JSONResponse({**studio.view(), "seq": seq})

    def picture(req):
        return file(studio.media.picture(req.path_params["mid"]), "video/mp4")

    def sound(req):
        return file(studio.media.sound(req.path_params["sid"]), "application/octet-stream")

    def thumb(req):
        r = file(studio.media.thumb(req.path_params["mid"], float(req.query_params.get("t", 0))), "image/jpeg")
        r.headers["Cache-Control"] = "private, max-age=3600"
        return r

    def peaks(req):
        out = {}
        for sid in req.query_params.getlist("s")[:200]:
            try:
                out[sid] = base64.b64encode(studio.media.peaks(sid)).decode()
            except (NotFound, RuntimeError):
                out[sid] = ""
        return JSONResponse(out)

    def card(req):
        html = V.card_page(ws, req.path_params["cid"], [(f"/card-font/{i}", w) for i, (_, w) in enumerate(fonts)])
        return HTMLResponse(html) if html else PlainTextResponse("not found", 404)

    def font(req):
        i = req.path_params["i"]
        if i >= len(fonts):
            raise NotFound(str(i))
        return FileResponse(fonts[i][0], headers={"Cache-Control": "private, max-age=86400"})

    async def events(req: Request):
        async def stream():
            seen = -1
            while not studio.stopping:
                if seen != studio.seq:
                    seen = studio.seq
                    yield f"data: {json.dumps({'seq': seen})}\n\n"
                with contextlib.suppress(TimeoutError):
                    async with asyncio.timeout(15):
                        async with studio.changed:
                            await studio.changed.wait_for(lambda s=seen: studio.seq != s or studio.stopping)
                yield ": here\n\n"
        return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    async def health(_req):
        return JSONResponse({"studio": True, "root": str(ws.root)})

    @contextlib.asynccontextmanager
    async def life(_app):
        tasks = [asyncio.create_task(studio.watch()), asyncio.create_task(studio.prepare_on_change())]
        yield
        studio.stopping = True
        for t in tasks:
            t.cancel()

    app = Starlette(lifespan=life, middleware=[Middleware(Guard, token=token, port=port)], routes=[
        Route("/api/health", health), Route("/api/view", handler(get_view)), Route("/api/events", events),
        Route("/api/peaks", handler(peaks)),
        Route("/media/picture/{mid}", handler(picture)), Route("/media/sound/{sid}", handler(sound)),
        Route("/media/thumb/{mid}", handler(thumb)),
        Route("/card/{cid}", handler(card)), Route("/card-font/{i:int}", handler(font)),
        Mount("/", StaticFiles(directory=APP, html=True, check_dir=False)),
    ])
    app.state.studio = studio
    return app
