# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "pillow>=10.1", "httpx>=0.27"]
# ///
"""An AI-touched version of a candidate frame (optional, only when the user asks for it).

    uv run scripts/ai.py F03 --provider openai|gemini --prompt "brighter sky, warmer light" [--model M]
                         [--confirmed] [--root DIR]

The frame is SENT to the provider (OpenAI or Google). Without `--confirmed` the script only says
what it would send. The result is a new candidate `A01` … marked as AI-made, which a variant
uses like any frame; the text is still drawn by thumbnail.py (image models garble text).
Keys: OPENAI_API_KEY, or GEMINI_API_KEY (GOOGLE_API_KEY). The edit is kept honest by a fixed
instruction: same place, people and landmarks; nothing added or removed.
"""

from __future__ import annotations

import argparse
import base64
import io
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "_shared")]
from editkit.jsonio import read_json, write_json  # noqa: E402
from editkit.paths import Workspace  # noqa: E402
from PIL import Image  # noqa: E402

MODELS = {"openai": "gpt-image-1", "gemini": "gemini-2.5-flash-image"}
KEYS = {"openai": ["OPENAI_API_KEY"], "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY"]}
GUARD = ("Edit this photo for a YouTube video thumbnail. Keep it the same real photo: the same place, the same "
         "people with the same faces and expressions, the same landmarks, signs and composition. Do not add or "
         "remove any object, person, animal, text, logo or watermark, and do not change what the place looks like. "
         "Only adjust: {ask}. Photorealistic, no text.")


def key_for(provider: str) -> str | None:
    return next((os.environ[k] for k in KEYS[provider] if os.environ.get(k)), None)


def png_bytes(img: Image.Image, max_w: int = 1536) -> bytes:
    if img.width > max_w:
        img = img.resize((max_w, round(img.height * max_w / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def call_openai(key: str, model: str, prompt: str, png: bytes) -> bytes:
    import httpx
    r = httpx.post("https://api.openai.com/v1/images/edits", headers={"Authorization": f"Bearer {key}"},
                   data={"model": model, "prompt": prompt, "size": "1536x1024", "n": "1"},
                   files={"image": ("frame.png", png, "image/png")}, timeout=300)
    if r.status_code != 200:
        raise SystemExit(f"OpenAI answered {r.status_code}: {r.text[:400]}")
    return base64.b64decode(r.json()["data"][0]["b64_json"])


def call_gemini(key: str, model: str, prompt: str, png: bytes) -> bytes:
    import httpx
    body = {"contents": [{"parts": [{"text": prompt},
                                    {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(png).decode()}}]}]}
    r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                   headers={"x-goog-api-key": key}, json=body, timeout=300)
    if r.status_code != 200:
        raise SystemExit(f"Gemini answered {r.status_code}: {r.text[:400]}")
    for part in r.json()["candidates"][0]["content"]["parts"]:
        data = (part.get("inline_data") or part.get("inlineData") or {}).get("data")
        if data:
            return base64.b64decode(data)
    raise SystemExit("Gemini returned no image (it may have refused the edit)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frame")
    ap.add_argument("--provider", choices=sorted(MODELS), required=True)
    ap.add_argument("--prompt", required=True, help="what to adjust (light, sky, clarity …)")
    ap.add_argument("--model")
    ap.add_argument("--confirmed", action="store_true", help="the user agreed to send this frame to the provider")
    ap.add_argument("--root")
    a = ap.parse_args()
    ws = Workspace(a.root) if a.root else Workspace()
    rec_f = ws.publish_dir / "thumbnails" / "thumbnails.json"
    rec = read_json(rec_f, "thumbnails") if rec_f.exists() else None
    c = next((c for c in (rec or {}).get("candidates", []) if c["id"] == a.frame), None)
    if c is None:
        print(f"no candidate {a.frame} — run thumbnail.py candidates first")
        return 1
    model = a.model or MODELS[a.provider]
    key = key_for(a.provider)
    if not key:
        print(f"no API key: set {' or '.join(KEYS[a.provider])}")
        return 1
    prompt = GUARD.format(ask=a.prompt.strip())
    if not a.confirmed:
        print(f"would send {c['file']} to {a.provider} ({model}) with:\n  {prompt}\n"
              "Ask the user; run again with --confirmed once they agree.")
        return 2
    img = Image.open(ws.root / c["file"]).convert("RGB")
    raw = (call_openai if a.provider == "openai" else call_gemini)(key, model, prompt, png_bytes(img))
    out_img = Image.open(io.BytesIO(raw)).convert("RGB")
    n = [int(x["id"][1:]) for x in rec["candidates"] if x["id"].startswith("A")] + [rec.get("last_ids", {}).get("A", 0)]
    aid = f"A{max(n) + 1:02d}"
    rec.setdefault("last_ids", {})["A"] = max(n) + 1
    f = ws.publish_dir / "thumbnails" / "candidates" / f"{aid}.jpg"
    f.parent.mkdir(parents=True, exist_ok=True)
    out_img.save(f, "JPEG", quality=95)
    rec["candidates"].append({"id": aid, "origin": "ai", "from": a.frame, "provider": a.provider, "model": model,
                              "prompt": a.prompt.strip(), "at": c.get("at"), "scene": c.get("scene"),
                              "summary": f"AI version of {a.frame}: {a.prompt.strip()}", "faces": c.get("faces", 0),
                              "highlight": c.get("highlight", 0.0), "file": str(f.relative_to(ws.root)),
                              "width": out_img.width, "height": out_img.height,
                              "made_at": datetime.now(UTC).isoformat(timespec="seconds")})
    write_json(rec_f, rec, "thumbnails")
    print(f"{aid} ← {a.frame} ({a.provider} {model}, {out_img.width}×{out_img.height}) → {f.relative_to(ws.root)}\n"
          "Compare it with the original side by side: same place, same faces, nothing added? If not, don't use it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
