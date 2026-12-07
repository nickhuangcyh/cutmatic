# CapCut drafts

## For the user

- **Where the draft is.** macOS: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/<name>/`;
  Windows: `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\<name>\` (untested).
  If CapCut keeps its drafts elsewhere (Settings › Draft location), pass `--drafts <that folder>`
  or set `EDITKIT_CAPCUT_DRAFTS`.
- **The draft is not on the home screen.** Open CapCut (or go back to its home screen); if
  it still does not show, quit and reopen CapCut.
- **Media offline** (red clips): the footage folder was moved or renamed. Move it back, or
  export again from the new place. CapCut can also relink a clip to its file by hand.
- **A card shows a black box**: the card file is missing (`.edit/graphics/`); run
  video-motion-graphics again, then export again.
- **The draft does not open, or opens empty**: a CapCut update changed the draft format.
  Report the CapCut version (`check_setup.py` prints it); meanwhile export with
  video-export-otio and use DaVinci Resolve, or render the video with video-render.
- **Restore a replaced draft**: it is in CapCut's trash (回收桶) on the home screen; restore it from there.
- **Captions**: 文字 › 本機字幕 › 匯入檔案 (Text › Local captions › Import file), pick `.edit/captions/captions.srt`.

## Format notes (CapCut desktop 9.x, macOS) — for maintainers

Found by reading drafts CapCut wrote and checked by opening generated drafts in CapCut
9.8 (it opened, played the voice, showed the cards translucent, and kept every field
below after saving).

- A draft is a folder of plain JSON (not encrypted on 9.x desktop):
  `draft_info.json` (the timeline), a copy at `Timelines/<timeline id>/draft_info.json`,
  `Timelines/project.json` (`main_timeline_id`), `draft_meta_info.json` (name, dates,
  media pool, `draft_fold_path`, `draft_root_path`), `timeline_layout.json`,
  `draft_settings` (INI). CapCut fills in the cover, thumbnails and the rest on first open,
  and adds the folder to `root_meta_info.json` itself.
- Times are microseconds; this skill writes whole frames (`round(frames × 10⁶ / rate)`),
  and the read-back check turns them back into frames.
- `source_timerange` is from the start of the file (CapCut ignores the file's timecode).
- Each segment has its own material and its own `speeds`, `placeholder_infos`,
  `canvases`, `sound_channel_mappings`, `material_colors`, `vocal_separations` (video) or
  `speeds`, `placeholder_infos`, `beats`, `sound_channel_mappings`, `vocal_separations`
  (audio) entries, listed in `extra_material_refs`. CapCut writes it that way; sharing
  them between segments is untested.
- Track `attribute` bit 1 mutes a track (bit 2 hides it); a video track above the main
  one has `flag` 2. Segment `volume` is linear (10^(dB/20)).
- A sound segment can use a video file directly: material type `extract_music` with the
  `.mp4` path plays its audio.
- `.locked` exists in a draft folder while CapCut has it open; writing to it then is lost
  or corrupts it, so the script refuses.
- `.recycle_bin/` in the draft folder is CapCut's trash, with its own `root_meta_info.json`: a draft
  moved there shows in CapCut's trash only once it is listed in that index (the script adds the
  draft's home-screen entry with its paths rewritten and `tm_draft_removed` in ms; checked in 9.8).
- The template carries CapCut's defaults; its `platform` blocks were emptied of the
  machine's device, disk and MAC ids, and all ids and paths were removed. Keep it that
  way when refreshing it for a new CapCut version (`tests/test_export_capcut.py` checks).
