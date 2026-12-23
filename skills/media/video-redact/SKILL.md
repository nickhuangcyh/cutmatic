---
name: video-redact
description: >-
  Pixelate faces in chosen clips of a vlog (and, with boxes drawn by hand, licence plates,
  name tags, screens) and make a same-length redacted copy that the rest of the pipeline
  renders from. Finds faces with a local detector on the 720p proxy, follows them through
  the shot, writes a contact sheet with track ids so the user can keep a face (their own,
  someone who agreed) or add a missed one, renders the 720p copy fast for the rough cut and
  the full-size copy after approval. Takes rough-cut clip ids (c062) or file names
  (DJI_0192). Use this whenever someone wants people hidden in their footage, even when
  they only name a clip: "幫我把人臉打碼", "c062 幫我把人臉打馬賽克", "這段有同事的臉，幫我馬賽克",
  "路人的臉要遮", "車牌打碼", "blur the faces", "pixelate faces", "hide bystanders". Not for
  blurring a whole frame or background (that is an edit decision, not redaction).
compatibility: >-
  Needs uv, ffmpeg + ffprobe and `.edit/media/index.json` with proxies (video-ingest).
  OpenCV, numpy and Pillow are installed by uv; the YuNet face model is bundled in
  `assets/models/`. Hardware HEVC (macOS VideoToolbox) makes the full-size copy faster.
---

# video-redact

Hides people who should not be recognisable — a colleague in the background, a
stranger at the next table, a child — in the clips the user names. It never edits the
originals: it writes a pixelated copy of the whole clip into `.edit/redacted/` and
registers it in the media index, and video-render takes the picture from that copy
everywhere the clip is used. The sound still comes from the original, so voices and
names spoken aloud are not hidden — say so if that matters.

A face the detector missed is a privacy leak; a box on a bowl of ramen is only ugly.
So the default settings lean towards hiding too much, and **nothing is done until you
have looked at the sheets**. Never tell the user faces are hidden on the strength of the
numbers alone.

## Where it fits

Any time after video-ingest (it needs the proxies). Usually at review gate 2: the user
watches the rough cut and says "c062 幫我把人臉打碼". Privacy is first asked at gate 1:
if `.edit/project.json` has `privacy.blur_faces` (none, others, strangers, a list of
clips…), follow it without asking again; if the user decides something new, write it
there so later sessions know.

## Steps

1. **First run on a machine:** `uv run scripts/check_setup.py`. Show the `fix:` lines
   and stop if something required is missing.

2. **Which clips.** Take the ids the user gave. Rough-cut ids (c062, b024) come from the
   top band of the rough cut and are looked up in `.edit/timeline.json`; a file name or
   a part of it (DJI_0192, 0192) works too. The whole source clip is redacted, so the
   copy can stand in for the original in every place it is used; the script prints
   which part is in the cut.

3. **Find faces** (from the footage folder; several clips at once is fine):
   ```bash
   uv run scripts/redact.py find c062 b024 b025
   ```
   It detects faces on every frame of the 720p proxy (cached in `<id>.faces.json`, so
   running `find` again with other settings is quick), links them into tracks T1, T2…,
   fills short gaps, holds each box half a second before and after, pads it to cover
   hair and chin, and writes `.edit/redacted/<id>.sheet.jpg`.

4. **Look at the sheet** (Read the jpg). Red = will be pixelated, green = kept, grey =
   dropped. Check:
   - every face that should go has a red box in every tile it appears in — small faces
     far away, faces in profile, people wearing masks are the usual misses;
   - no box sits on food, signs or a pattern (false faces);
   - whose face must stay: the vlogger's own face is usually kept — ask if unsure.
   Then fix it:
   ```bash
   uv run scripts/redact.py edit keep --clip c062 --track T2          # leave this face visible
   uv run scripts/redact.py edit drop --clip c062 --track T5          # not a face
   uv run scripts/redact.py edit drop --clip c062 --from 4 --to 6     # no automatic boxes here
   uv run scripts/redact.py edit add  --clip c062 --from 3.0 --to 5.5 --box 0.62,0.10,0.08,0.15
   uv run scripts/redact.py edit add  --clip c062 --from 3 --to 5.5 --box 0.62,0.10,0.08,0.15 \
       --box-end 0.40,0.12,0.08,0.15 --label face                    # a face that moves
   ```
   Times are seconds in the **source** clip (the `src` timecode in the rough cut's top
   band). Boxes are `x,y,w,h` in proxy pixels or 0–1 fractions of the frame. To place a
   box, write one frame with a 0.1 grid and read the position off it:
   `uv run scripts/redact.py review c062 --at 3.2`. Plates, name tags and screens are
   always added this way (`--label plate`); the detector only finds faces. `edit list`,
   `edit undo`, `edit reset` manage the list. Running `find` again keeps the edits and
   follows kept/dropped faces to their new track ids.

   If many faces are missed, try another pass rather than many hand boxes (table below).

5. **Render the 720p copy** and check it:
   ```bash
   uv run scripts/redact.py render c062 b024 b025
   uv run scripts/redact.py review c062 --rendered
   ```
   Look at `<id>.check.jpg`: each tile has the hidden areas enlarged beneath it; a face
   there must be unreadable. If it is not, render with coarser cells (`--blocks 5`).
   The copy is registered at once, so video-render picks it up.

6. **Show the user.** Re-render the rough cut (video-render `--roughcut`), tell them which
   clips were redacted and the sheet paths, and that the copy covers the whole clip.

7. **Full-size copy — only after the user approves the look:**
   ```bash
   uv run scripts/redact.py render c062 --full
   ```
   A 4K clip takes minutes; run it in the background and pass on the progress lines.
   Until it exists the index points at the 720p copy, so a preview or final render shows
   that clip soft rather than unredacted. Log/HDR clips get no full copy: video-render
   uses their (converted) proxy anyway, so the redacted proxy is what it shows.

8. **Later:** `status` lists every redacted clip and whether its copies are out of date
   (boxes edited after rendering, footage or proxy changed). `clear c062` goes back to
   the original; `--delete` also removes its files.

## Detection options (`find`)

| Option | Default | When to change |
|---|---|---|
| `--threshold` | 0.45 | Face score anywhere in the frame. Lower finds more, with more false boxes. |
| `--low-threshold`, `--low-region` | 0.2, `0,0,1,0.34` | A looser second pass only inside a region (x,y,w,h fractions; default the upper third where heads are). Finds far, small and profile faces without boxing food and signs on the table. Move or widen the region to where the people are; `--no-low` turns it off. |
| `--mode union` | track | Instead of following faces and interpolating, covers every frame within ±`--union-window` (8) frames of a detection. Better for small faces that flicker in and out of detection (a crowd, an audience). |
| `--max-width`, `--max-track-width` | 0.14, 0.10 | Boxes wider than 14 % of the frame, and tracks whose faces average over 10 %, are dropped: across far-apart detections they were mostly false. A face near the camera (a selfie, someone at the same table) is larger — raise both (e.g. 0.5 and 0.4) when such a face must go, and check the sheet for big false boxes. |
| `--min-detections`, `--max-gap`, `--hold`, `--pad` | 4, 30, 15, 0.45 | Shortest track kept, frames a face may be missed inside a track, frames held at each end, padding each side. |
| `--step N` | 1 | Detect every Nth frame — faster on long clips, more misses on fast movement. |

## Files

All in `.edit/redacted/`: `<id>.boxes.json` (source proxy size and frame rate, the
settings, tracks, the user's edits and the per-frame boxes in proxy pixels — the
render reads only `boxes`), `<id>.faces.json` (raw detections), `<id>.proxy.mp4` and
`<id>.MP4` (same frame count and rate as the proxy / original; sound copied), the sheets.
The media index entry gets `redacted: {path, proxy, boxes, what, at}` (schema
`references/schemas/media-index.schema.json`).

## Limits worth telling the user

- OTIO / FCPXML / CapCut exports and the thumbnail frames do not use the redacted copies
  yet — say so when the user exports or picks a thumbnail from a redacted clip.
- Detection is not perfect: very small, blurred, turned-away or covered faces can be
  missed in some frames. The sheet samples frames; for a sensitive clip, look at the
  rendered rough cut around the people too.
- Pixelation with fewer cells (`--blocks 5`) hides more; 7 cells across a padded face is
  unreadable in practice but not a guarantee against someone who knows the person.
