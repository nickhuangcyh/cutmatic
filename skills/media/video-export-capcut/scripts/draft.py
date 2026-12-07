"""The edit as a CapCut (desktop, 9.x) draft folder.

Built from the neutral edit (editkit.edl) and templates taken from a draft CapCut 9 wrote
itself (assets/capcut-9/template.json: CapCut's own field defaults, scrubbed of ids, paths
and machine ids). Like CapCut, every segment gets its own material and its own speed /
canvas / sound-mapping / … entries. Times are microseconds of whole frames.

CapCut has no generic cross dissolve (its transitions are downloaded effects), so a
transition becomes a hard cut where the render cuts: at the start of the overlap.
"""

from __future__ import annotations

import copy
import json
import uuid
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from editkit.edl import Edit, Item, Track

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "capcut-9" / "template.json"
MUTED = 1                    # track attribute bit: sound off (bit 2 hides a track)
OVERLAY_FLAG = 2             # flag CapCut gives a video track above the main one


def uid() -> str:
    return str(uuid.uuid4()).upper()


def load_template() -> dict:
    return json.loads(TEMPLATE.read_text(encoding="utf-8"))


def us(e: Edit, frames: int) -> int:
    """Microseconds of a whole number of sequence frames."""
    return round(Fraction(frames) * 1_000_000 / e.rate)


def gain(db: float) -> float:
    return round(10 ** (db / 20), 6)


def hard_cuts(main: Track) -> list[Item]:
    """V1 with every transition turned into a cut at the start of its overlap (as the render shows it)."""
    items = [replace(i) for i in main.items]
    for tr in main.transitions:
        k = next(n for n, i in enumerate(items) if i.start == tr.cut)
        half = tr.length // 2
        prev, cur = items[k - 1], items[k]
        prev.length -= half
        cur.start -= half
        cur.src -= half
        cur.length += half
    return items


class Builder:
    def __init__(self, e: Edit, tpl: dict, now_us: int):
        self.e, self.t, self.now = e, tpl, now_us
        self.materials = copy.deepcopy(tpl["materials_empty"])
        self.tracks: list[dict] = []
        self.pool: dict[str, dict] = {}            # media id -> media-pool entry (draft_meta_info)

    def _extra(self, kind: str) -> str:
        m = copy.deepcopy(self.t["extra"][kind])
        m["id"] = uid()
        self.materials[kind].append(m)
        return m["id"]

    def _pool(self, mid: str, kind: str):
        if mid in self.pool:
            return
        m = self.e.media[mid]
        p = copy.deepcopy(self.t["meta_material"])
        p.update(id=str(uuid.uuid4()), file_Path=str(m.path), extra_info=m.path.name, metetype=kind,
                 duration=round(m.seconds * 1_000_000), width=m.width, height=m.height,
                 create_time=self.now // 1_000_000, import_time=self.now // 1_000_000, import_time_ms=self.now)
        p["roughcut_time_range"] = {"duration": round(m.seconds * 1_000_000), "start": 0}
        self.pool[mid] = p

    def _segment(self, kind: str, it: Item, material_id: str, refs: list[str], volume: float,
                 track_index: int, render_index: int) -> dict:
        s = copy.deepcopy(self.t["video_segment" if kind == "video" else "audio_segment"])
        s.update(id=uid(), material_id=material_id, extra_material_refs=refs, volume=volume,
                 last_nonzero_volume=volume or 1.0, render_index=render_index, track_render_index=track_index)
        s["source_timerange"] = {"start": us(self.e, it.src), "duration": us(self.e, it.length)}
        s["target_timerange"] = {"start": us(self.e, it.start), "duration": us(self.e, it.length)}
        return s

    def video_track(self, items: list[Item], main: bool, render_index: int) -> dict:
        tr = copy.deepcopy(self.t["track"])
        tr.update(id=uid(), type="video", flag=0 if main else OVERLAY_FLAG, attribute=0)
        segs = []
        for it in items:
            m = self.e.media[it.media]
            mat = copy.deepcopy(self.t["video_material"])
            mat.update(id=uid(), type="video", path=str(m.path), material_name=m.path.name,
                       duration=round(m.seconds * 1_000_000), width=m.width, height=m.height,
                       has_audio=m.has_audio, local_material_id=self._pool_id(it.media, "video"))
            self.materials["videos"].append(mat)
            refs = [self._extra(k) for k in ("speeds", "placeholder_infos", "canvases", "sound_channel_mappings",
                                             "material_colors", "vocal_separations")]
            # the picture only: every clip's sound is on the sound tracks below
            segs.append(self._segment("video", it, mat["id"], refs, 0.0, len(self.tracks), render_index))
        tr["segments"] = segs
        self.tracks.append(tr)
        return tr

    def _pool_id(self, mid: str, kind: str) -> str:
        self._pool(mid, kind)
        return self.pool[mid]["id"]

    def audio_track(self, t: Track) -> dict:
        tr = copy.deepcopy(self.t["track"])
        tr.update(id=uid(), type="audio", flag=0, attribute=0 if t.enabled else MUTED, name=t.name,
                  is_default_name=False)
        segs = []
        for it in t.items:
            m = self.e.media[it.media]
            mat = copy.deepcopy(self.t["audio_material"])
            mat.update(id=uid(), type="extract_music", name=f"{it.name} · {m.path.name}", path=str(m.path),
                       duration=round(m.seconds * 1_000_000), music_id=str(uuid.uuid4()),
                       local_material_id=self._pool_id(it.media, "music"))
            self.materials["audios"].append(mat)
            refs = [self._extra(k) for k in ("speeds", "placeholder_infos", "beats", "sound_channel_mappings",
                                             "vocal_separations")]
            segs.append(self._segment("audio", it, mat["id"], refs, gain(it.gain_db), len(self.tracks), 0))
        tr["segments"] = segs
        self.tracks.append(tr)
        return tr


def build(e: Edit, name: str, now_us: int, tpl: dict | None = None) -> dict:
    """{"draft": draft_info.json, "meta": draft_meta_info.json, "project": Timelines/project.json,
    "timeline_id": …} for the edit."""
    tpl = tpl or load_template()
    b = Builder(e, tpl, now_us)
    video = e.video()
    b.video_track(hard_cuts(video[0]), True, 0)
    for n, t in enumerate(video[1:], start=1):
        b.video_track(t.items, False, n)
    for t in e.audio():
        b.audio_track(t)

    draft = copy.deepcopy(tpl["draft"])
    tid = uid()
    draft.update(id=tid, name="", duration=us(e, e.frames), create_time=0, update_time=0,
                 fps=round(float(e.rate), 3), tracks=b.tracks, materials=b.materials)
    draft["canvas_config"] = {**draft.get("canvas_config", {}), "width": e.width, "height": e.height,
                              "ratio": "original"}
    draft["config"]["video_mute"] = False

    meta = copy.deepcopy(tpl["meta"])
    meta.update(draft_id=uid(), draft_name=name, tm_draft_create=now_us, tm_draft_modified=now_us,
                tm_duration=us(e, e.frames), draft_cover="draft_cover.jpg")
    for group in meta["draft_materials"]:
        if group["type"] == 0:
            group["value"] = list(b.pool.values())
    project = copy.deepcopy(tpl["project"])
    tl = copy.deepcopy(tpl["project_timeline"])
    tl.update(id=tid, create_time=now_us, update_time=now_us, name="時間軸 01")
    project.update(id=uid(), main_timeline_id=tid, create_time=now_us, update_time=now_us, timelines=[tl])
    return {"draft": draft, "meta": meta, "project": project, "timeline_id": tid}


def write(parts: dict, folder: Path, root: Path) -> Path:
    """Write the draft folder (CapCut reads draft_info.json and its copy under Timelines/)."""
    folder.mkdir(parents=True)
    tid = parts["timeline_id"]
    meta = {**parts["meta"], "draft_fold_path": str(folder), "draft_root_path": str(root)}
    body = json.dumps(parts["draft"], ensure_ascii=False, separators=(",", ":"))
    (folder / "draft_info.json").write_text(body, encoding="utf-8")
    (folder / "draft_meta_info.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")),
                                                 encoding="utf-8")
    tdir = folder / "Timelines" / tid
    tdir.mkdir(parents=True)
    (tdir / "draft_info.json").write_text(body, encoding="utf-8")
    (folder / "Timelines" / "project.json").write_text(json.dumps(parts["project"], ensure_ascii=False,
                                                                  separators=(",", ":")), encoding="utf-8")
    (folder / "timeline_layout.json").write_text(json.dumps({"dockItems": [{"dockIndex": 0, "ratio": 1,
                                                 "timelineIds": [tid], "timelineNames": ["時間軸 01"]}],
                                                 "layoutOrientation": 1}, ensure_ascii=False), encoding="utf-8")
    secs = parts["meta"]["tm_draft_create"] // 1_000_000
    (folder / "draft_settings").write_text(f"[General]\ndraft_create_time={secs}\ndraft_last_edit_time={secs}\n"
                                           "real_edit_keys=0\nreal_edit_seconds=0\n", encoding="utf-8")
    return folder
