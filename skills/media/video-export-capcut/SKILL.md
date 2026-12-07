---
name: video-export-capcut
description: >-
  Put a vlog's edit into CapCut (剪映國際版, desktop) as a new draft that shows up in CapCut's project list — the main
  cut, B-roll and maps, the place cards with alpha, the finished mix playing and every clip's own sound (J/L cuts,
  gain) and the music on muted tracks — frame-exact, linking the footage where it is, never touching the user's own
  drafts. Use this whenever the user wants to keep working on the edit in CapCut — "匯出到 CapCut", "做成 CapCut
  草稿", "我想在剪映裡調", "丟進 CapCut 加特效", "open this edit in CapCut", "CapCut draft". Not for DaVinci
  Resolve, Final Cut or Premiere (video-export-otio), not for rendering a video file (video-render), not for
  changing the cut (vlog-director).
compatibility: Experimental. Needs CapCut desktop 9.x (macOS; Windows paths are known but untested), uv and ffprobe. Reads `.edit/timeline.json`, the media index, and when present the mix (audio-master) and the cards (video-motion-graphics).
---

# video-export-capcut

Turns `.edit/timeline.json` into a CapCut draft: a folder in CapCut's own draft folder,
which CapCut lists on its home screen at once, even while it is open. It never changes
the edit and never copies media: the draft links the original footage where it is.

CapCut's draft format is not public. This skill writes what CapCut 9 itself writes
(`assets/capcut-9/template.json`, taken from a draft CapCut made), and it is
**experimental**: a CapCut update can change the format. Say so the first time.

## Steps

1. First run on a machine: `uv run scripts/check_setup.py` — it finds CapCut's draft
   folder and says whether the installed CapCut is the tested 9.x.
2. In the footage folder: `uv run scripts/capcut.py` (optional `--name "台北大縱走 第二段"`;
   `--dry-run` builds and checks without writing). The draft is read back and compared
   with the edit frame by frame before it is written.
3. Tell the user, in their language:
   - the draft's name (default `<footage folder>（自動剪輯）`) and that it is on CapCut's
     home screen — if CapCut was open on the home screen, it is already there; otherwise
     open CapCut;
   - what is on each track (below), that the mix plays while the other sound tracks are
     muted;
   - that captions are not in the draft, and where the `.srt` is;
   - every warning the script printed — above all, each transition became a hard cut.
     Adding a CapCut transition there keeps the clips in place (checked in CapCut 9.8),
     but the sound tracks do not follow the main track: trimming or deleting on it
     shifts the clips after it while the Mix and the stems stay where they were. Tell
     them to move the sound by the same amount after such a change.
4. Ask them to open it and say what looks wrong (a missing clip, offline media, a card
   with a black box): that is the only check no script can do.

The export is one way: what the user changes in CapCut stays in CapCut and never comes
back into `.edit/timeline.json`. Say so when they export to keep editing by hand,
especially before the picture is locked (the script warns) — a later change made through
vlog-director means exporting again and redoing the hand edits on top.

## Exporting again

Running again replaces the draft: the earlier one (same name, made by this skill — it
carries `.editkit-export.json`) goes to CapCut's recycle bin, where the user can still
restore it. The script stops instead of replacing when:

- a draft with that name exists that this skill did not make (the user's own): it is never
  touched — pass another `--name`;
- that draft is open in CapCut (CapCut keeps a `.locked` file in it): ask the user to go
  back to CapCut's home screen, then run again.

Hand edits the user made inside the old draft are not carried over; if they want to keep
them, export under a new `--name` instead. vlog-director's status says when the draft is
stale (`.edit/export/capcut.json` holds the export key).

## What is in the draft

Tracks, bottom to top:

- **Main video** — the main clips, cut to cut. CapCut's transitions are downloaded
  effects, so every transition becomes a hard cut where the render cuts (the start of the
  overlap); the warnings name each one so the user can add a CapCut transition there.
- **Overlay video tracks** — B-roll and route maps (a later overlap goes on a higher
  track), then the place cards (ProRes 4444 with alpha) on top.
- **Mix** — `.edit/audio/mix.wav`, the finished −14 LUFS soundtrack. Plays.
- **Voice / Ambience** — each clip's own sound with its J/L cut and gain. **Muted.**
- **Music** — each music block from its fitted file, with its gain. **Muted.**

The video clips themselves are silent (volume 0): all sound is on the sound tracks, so
unmuting a Voice track is how to hear a clip's own sound. Without a current mix (none
yet, or the cut changed after audio-master), the Mix track is left out and the stems play.

The canvas is the timeline's size and rate (3840×2160, 29.97 for DJI 4K). Clips of
another size are fitted in by CapCut, as the render does.

## Not carried over

- Transitions (hard cuts, above), speed changes, zoom/crop keyframes.
- Captions: CapCut would burn them into the picture. Upload `.edit/captions/captions.srt`
  to YouTube, or import it in CapCut (文字 › 本機字幕 › 匯入檔案; Text › Local captions › Import file).
- The mix's automation (ducking, fades): it is baked into `mix.wav`; the stems are raw.
- Colour: the media is linked as shot (D-Log M footage needs its LUT in CapCut).

See `references/capcut.md` for what to do when media is offline or a draft does not open,
and for the draft format notes.
