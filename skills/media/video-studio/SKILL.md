---
name: video-studio
description: >-
  Open the edit in a browser and play it at once, without rendering: `.edit/timeline.json` straight from the proxies, with B-roll, captions, place cards, voice, natural sound and ducked music at the levels of the real mix. Shows scenes, clip ids, waveforms and captions on a timeline, and follows every change to the project by itself, so the user sees an edit as soon as it is made. Use this whenever the user wants to watch or check the current cut quickly, or is tired of waiting for renders: "打開 Studio", "開編輯器", "讓我看現在的剪輯", "不要輸出直接播", "open the studio", "preview without rendering", "play the timeline". Needs a built timeline (vlog-director). Not for making the video file (video-render) or exporting to another editor (video-export-otio, video-export-capcut).
compatibility: Needs uv, ffmpeg and Google Chrome. Runs on this computer only; nothing is uploaded. Place cards show their text live when video-motion-graphics is installed alongside.
---

# video-studio

Plays the timeline as it is now. Nothing is rendered, so a changed cut is on screen in
well under a second.

## Steps

1. First run on a machine: `uv run scripts/check_setup.py`.
2. From the footage folder: `uv run scripts/studio.py open`. It starts a small local server
   (or finds the one already running), opens the page and returns. `--no-browser` only
   prints the address. The address holds a key: give it to the user, nobody else.
3. Tell the user it is open. Leave it running while you work: the page picks up changes to
   the timeline, captions, cards and mix settings by itself.
4. `uv run scripts/studio.py stop` when the user is done.

## What it shows

- Picture from the 720p proxies (the pixelated copy where video-redact made one).
- Sound from the original files, cleaned and levelled like audio-master: music goes down
  under talking by the same curve. The first opening measures the levels in the background.
- Transitions play as cuts with crossfaded sound, as in the rough cut.
- Keys: space plays and stops, ← → one frame, shift + ← → one second, ↑ ↓ previous / next cut.

What the page shows is for judging the edit. The finished loudness, 4K picture and colour are
checked on the rendered file (video-render, video-qc).
