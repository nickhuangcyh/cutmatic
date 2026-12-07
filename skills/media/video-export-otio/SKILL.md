---
name: video-export-otio
description: >-
  Hand a vlog's edit to a real editor — writes the timeline as OpenTimelineIO (.otio) for DaVinci Resolve, FCPXML for
  Final Cut Pro and FCP7 XML for Premiere Pro, frame-exact, with the main cut and its transitions, B-roll and maps,
  the place cards (with alpha), the finished mix playing and every clip's own sound (J/L cuts, gain) and the music on
  muted tracks for remixing, scene markers and the captions .srt. Use this whenever the user wants to open or finish
  the edit in another app — "匯出到 DaVinci", "給 Final Cut 用", "輸出 Premiere 的 XML", "我想自己微調剪輯",
  "export to Resolve", "send this edit to FCP", "OTIO / FCPXML". Not for rendering a video file (video-render),
  not for CapCut drafts (video-export-capcut), not for changing the cut (vlog-director).
compatibility: Needs uv and ffprobe (ffmpeg). Uses OpenTimelineIO (Apache-2.0, installed by uv). Reads `.edit/timeline.json`, the media index, and when present the mix (audio-master), the cards (video-motion-graphics) and the captions.
---

# video-export-otio

Turns `.edit/timeline.json` into files that DaVinci Resolve, Final Cut Pro and Premiere
Pro open as an editable timeline. It never changes the edit and never copies media: the
files link the original footage where it is.

## Steps

1. First run on a machine: `uv run scripts/check_setup.py`.
2. In the footage folder: `uv run scripts/export.py` (optional `--name "台北大縱走 第二段"`,
   `--formats otio,fcpxml,xml`). It prints the tracks, and every file it writes is read
   back and compared with the edit frame by frame before it is handed over.
3. Tell the user, in their language, **which file to open in which app and how** (below),
   what is on each track, that the mix plays while the stems are muted, and every warning
   the script printed (a stale mix or cards left out, transitions changed to dissolves,
   speed changes not carried over).
4. Ask them to say what looks wrong after the import (offline media, a shifted clip, a
   missing card): that is the only check no script can do.

The export is one way: what the user changes in Resolve, Final Cut or Premiere stays
there and never comes back into `.edit/timeline.json`. Say so when they export to keep
editing by hand, especially before the picture is locked — a later change made through
vlog-director means exporting again, and their hand edits in the editor would have to be
redone on top.

Any stage works. Before the picture is locked the export is a snapshot of a cut that may
still change (the script says so); the full export, with mix and cards, comes after gate 4.
Export again after any change: vlog-director's status line 20 says when it is stale.

## What is in the files (`.edit/export/`)

| File | Open in | How |
|---|---|---|
| `<name>.otio` | DaVinci Resolve 18.5+ | File › Import › Timeline… |
| `<name>.fcpxml` | Final Cut Pro 10.6+ (Resolve too) | File › Import › XML… |
| `<name>.xml` | Premiere Pro (Resolve too) | File › Import… |
| `<name>.srt` | any | import as captions / subtitles, place at the start |
| `export.json` | — | tracks, warnings, the timeline revision it came from |

Tracks, bottom to top:

- **V1 Main** — the main clips, cut to cut; a transition sits centred on its cut (every
  type becomes a cross dissolve; dips and wipes are named in the warnings).
- **V2… B-roll** — overlay clips and route maps; a later one that overlaps an earlier one
  goes on a higher track, so the picture matches the render.
- **Cards** — the place cards as ProRes 4444 with alpha, on top.
- **Mix** (A1) — `.edit/audio/mix.wav`, the finished −14 LUFS soundtrack. Plays.
- **Voice / Ambience** — each clip's own sound with its J/L cut and gain. **Muted.**
- **Music** — each music block from its fitted file, with its gain. **Muted.**

Without a current mix (none yet, or the cut changed after audio-master), the Mix track is
left out and the stems play instead; the warning says why. Final Cut has no tracks: V1 is
the primary storyline (its clips' own sound switched off), the rest are connected clips
on lanes, the muted stems are disabled clips, and the roles are Dialogue.Mix,
Dialogue.Voice, Effects.Ambience and Music.Music.

A clip whose picture is not the sequence size (a 720p clip, an upright phone clip) is fitted
into the frame as the render does: Final Cut and Resolve do that on their own; the
Premiere XML sets its Scale (150 % for 720p in 1080p, 56.25 % for an upright phone clip).

Times are whole frames of the sequence rate (30000/1001 for 29.97), the timeline starts
at 00:00:00;00 (drop-frame at 29.97 / 59.94) and source ranges follow each file's own
timecode (DJI files carry one), so Resolve conforms the right frames. Scenes and the
timeline's chapter markers become markers.

## Not carried over

- Speed changes and zoom/crop keyframes (the render does not draw zoom/crop either): the
  warning names the clip.
- The mix's automation (ducking, fades): it is baked into `mix.wav`; the stems are raw.
- Colour: the media is linked as shot. Footage shot in D-Log M needs its LUT in the editor.

See `references/editors.md` for each editor's import notes and what to do when media
shows offline.
