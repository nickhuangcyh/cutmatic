"""video-redact: track/box logic on synthetic detections, the mosaic, and a small end-to-end render."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "media" / "video-redact"
sys.path.insert(0, str(SKILL / "scripts"))
redact = pytest.importorskip("redact")
np = pytest.importorskip("numpy")

from editkit import ffmpeg  # noqa: E402
from editkit.jsonio import read_json  # noqa: E402

W, H = 1280, 720


def face(x, y, w=40, h=50, s=0.9):
    return [x, y, w, h, s]


def walking_face(n=60, every=1, x0=100.0, dx=2.0, y=100.0, score=0.9):
    """One face moving right by dx px per frame, detected every `every` frames."""
    return [[face(x0 + dx * i, y, s=score)] if i % every == 0 else [] for i in range(n)]


# ------------------------------------------------------------------ tracking


def test_link_fills_gaps_and_holds_ends():
    frames = walking_face(60, every=10)              # detected at 0, 10, …, 50
    tracks = redact.link_tracks(frames, max_gap=30)
    assert len(tracks) == 1 and sorted(tracks[0]) == [0, 10, 20, 30, 40, 50]
    named = redact.name_tracks(tracks)
    per = redact.interpolate(named[0]["keys"], n=80, hold=15)
    assert per[5][0] == pytest.approx(110.0)         # halfway between x=100 and x=120
    assert max(per) == 65 and per[65] == per[50]     # last box held 15 frames
    assert min(per) == 0


def test_gap_longer_than_max_gap_splits_track():
    frames = [[face(100, 100)] if i in (0, 1, 2, 3, 60, 61, 62, 63) else [] for i in range(70)]
    tracks = redact.link_tracks(frames, max_gap=30)
    assert len(tracks) == 2


def test_far_or_very_different_size_detections_do_not_link():
    frames = [[face(100, 100)], [face(900, 400)], [face(100, 100)], [face(102, 100, w=160, h=200)]]
    tracks = redact.link_tracks(frames)
    assert sorted(len(t) for t in tracks) == [1, 1, 2]


def test_two_faces_stay_on_their_own_tracks():
    frames = [[face(100 + i, 100), face(600 - i, 100)] for i in range(10)]
    tracks = redact.name_tracks(redact.link_tracks(frames))
    assert len(tracks) == 2
    assert [k[1] for k in tracks[0]["keys"]] == [100 + i for i in range(10)]
    assert tracks[0]["id"] == "T1" and tracks[1]["id"] == "T2"


def test_filter_drops_short_and_oversized_tracks():
    short = {0: [10, 10, 40, 50], 1: [10, 10, 40, 50]}
    good = {i: [100, 100, 40, 50] for i in range(6)}
    huge = {i: [100, 100, 200, 220] for i in range(6)}            # 200 px > 10 % of 1280
    kept = redact.filter_tracks([short, good, huge], W, min_detections=4, max_track_width=0.10)
    assert kept == [good]
    assert len(redact.filter_tracks([short, good, huge], W, 4, 0)) == 2   # 0 = no width limit


def test_low_threshold_only_counts_inside_region():
    frames = [[face(600, 50, s=0.3), face(600, 600, s=0.3), face(600, 600, s=0.8)]]
    sel = redact.select_detections(frames, W, H, threshold=0.45, low_threshold=0.2, region=[0, 0, 1, 0.34])
    assert [(d[1], d[4]) for d in sel[0]] == [(50, 0.3), (600, 0.8)]   # low face at the top, strong one anywhere
    none = redact.select_detections(frames, W, H, 0.45, None, None)
    assert [(d[1], d[4]) for d in none[0]] == [(600, 0.8)]


def test_build_tracks_merges_low_pass_into_normal_pass():
    # A far face at the top scores 0.3 (only the low pass sees it); a strong face below.
    frames = [[face(600, 40, w=20, h=24, s=0.3), face(300, 400, s=0.9)] for _ in range(10)]
    raw = {"w": W, "h": H, "frames": frames}
    s = redact.settings_of({})
    tracks, _ = redact.build_tracks(raw, s)
    assert len(tracks) == 2
    s_no_low = redact.settings_of({"settings": {"low_region": None}})
    assert len(redact.build_tracks(raw, s_no_low)[0]) == 1


def test_union_mode_covers_window_around_flickering_detections():
    keys = [[10, 100, 100, 20, 20], [30, 110, 100, 20, 20]]
    per = redact.union_track(keys, n=100, window=8)
    assert min(per) == 2 and max(per) == 38
    assert 19 not in per and 20 not in per                  # gap between detections > 2 x window
    assert 18 in per and 22 in per


def doc_with(tracks, edits=(), n=60, settings=None):
    return {"frames": n, "w": W, "h": H, "fps": 30.0, "tracks": tracks, "edits": list(edits),
            "settings": settings or {}}


def test_compose_pads_drops_oversized_and_honours_keep_drop_add():
    t1 = redact.name_tracks([{i: [100.0, 100.0, 40.0, 50.0] for i in range(0, 60, 5)}])[0]
    t2 = dict(redact.name_tracks([{i: [600.0, 100.0, 40.0, 50.0] for i in range(0, 60, 5)}])[0], id="T2")
    big = dict(redact.name_tracks([{i: [900.0, 100.0, 300.0, 300.0] for i in range(0, 60, 5)}])[0], id="T3")
    edits = [{"op": "keep", "track": "T2"},
             {"op": "drop", "track": "T1", "from": 1.0, "to": 1.5},
             {"op": "add", "id": "M1", "from": 0.0, "to": 1.0, "box": [0, 0, 100, 100], "box_end": [100, 0, 100, 100]}]
    comp = redact.compose(doc_with([t1, t2, big], edits))
    f0 = {lab: (b, st) for b, lab, st in comp[0]}
    assert "T3" not in f0                                   # 300 px wide > 14 % of the frame
    b, st = f0["T1"]
    assert st == "hide" and b == [82.0, 73.0, 76.0, 104.0]  # 45 % each side, x1.2 vertically
    assert f0["T2"][1] == "keep"
    assert {lab: st for _b, lab, st in comp[40]}["T1"] == "drop"   # frame 40 = 1.33 s
    m15 = next(b for b, lab, _ in comp[15] if lab == "M1")
    assert m15[0] == pytest.approx(50.0)                     # moving box, halfway
    hidden = redact.hidden_boxes(comp)
    assert len(hidden[0]) == 2 and len(hidden[40]) == 0       # T1 + M1 / T1 dropped, M1 ended, T2 kept


def test_range_drop_spares_manual_boxes_and_remap_follows_a_face():
    t1 = redact.name_tracks([{i: [100.0, 100.0, 40.0, 50.0] for i in range(60)}])[0]
    edits = [{"op": "drop", "track": None, "from": 0.0, "to": 2.0},
             {"op": "add", "id": "M1", "from": None, "to": None, "box": [640.0, 360.0, 100.0, 100.0]}]
    comp = redact.compose(doc_with([t1], edits))
    assert [lab for _b, lab, st in comp[10] if st == "hide"] == ["M1"]
    # After another `find`, the same face has another id: the ref follows it.
    ref = redact.track_ref(t1)
    other = dict(redact.name_tracks([{i: [500.0, 300.0, 40.0, 50.0] for i in range(60)}])[0], id="T1")
    same = dict(redact.name_tracks([{i: [101.0, 99.0, 40.0, 50.0] for i in range(2, 58)}])[0], id="T2")
    assert redact.remap_track(ref, [other, same]) == "T2"
    assert redact.remap_track(ref, [other]) is None


def test_parse_box_fractions_and_pixels():
    assert redact.parse_box("0.5,0.25,0.1,0.2", W, H) == [640.0, 180.0, 128.0, 144.0]
    assert redact.parse_box("10, 20, 30, 40", W, H) == [10.0, 20.0, 30.0, 40.0]
    with pytest.raises(ValueError):
        redact.parse_box("1,2,3", W, H)


def test_box_frame_maps_higher_output_rate():
    assert redact.box_frame(10, 29.97, 29.97, 100) == 10
    assert redact.box_frame(11, 60.0, 30.0, 100) == 5
    assert redact.box_frame(500, 30.0, 30.0, 100) == 99


def test_resolve_clip_by_timeline_id_short_id_and_part():
    index = {"media": [{"id": "DJI_20261120195706_0192_D", "path": "a/DJI_20261120195706_0192_D.MP4", "kind": "video"},
                       {"id": "DJI_20261120195800_0193_D", "path": "a/DJI_20261120195800_0193_D.MP4", "kind": "video"}]}
    tl = {"clips": [{"id": "c062", "media": "DJI_20261120195800_0193_D", "in": 1, "out": 2}]}
    assert redact.resolve_clip("c062", index, tl) == "DJI_20261120195800_0193_D"
    assert redact.resolve_clip("DJI_0192", index, tl) == "DJI_20261120195706_0192_D"
    assert redact.resolve_clip("0192", index, tl) == "DJI_20261120195706_0192_D"
    with pytest.raises(SystemExit):
        redact.resolve_clip("DJI_2026", index, tl)


# ------------------------------------------------------------------ mosaic


def test_mosaic_is_blocky_inside_and_untouched_outside():
    rng = np.random.default_rng(1)
    img = rng.integers(0, 256, (120, 160, 3), dtype=np.uint8)
    before = img.copy()
    redact.mosaic_frame(img, [[20, 30, 70, 50]], blocks=7)        # block = max(6, 70 // 7) = 10
    inside = img[30:80, 20:90]
    for by in range(0, 50, 10):
        for bx in range(0, 70, 10):
            cell = inside[by:by + 10, bx:bx + 10].reshape(-1, 3)
            assert (cell == cell[0]).all()
            assert np.abs(cell[0].astype(int) - before[30 + by:40 + by, 20 + bx:30 + bx].reshape(-1, 3).mean(0)).max() <= 1
    mask = np.ones(img.shape[:2], bool)
    mask[30:80, 20:90] = False
    assert (img[mask] == before[mask]).all()
    assert not (inside == before[30:80, 20:90]).all()


def test_mosaic_scales_boxes_and_handles_ragged_edges():
    img = np.tile(np.arange(100, dtype=np.uint8)[None, :, None], (100, 1, 3))
    redact.mosaic_frame(img, [[5, 5, 11, 11]], sx=2.0, sy=2.0)     # 22 px box at 2x, block 6, last cell 4 px
    assert (img[10:16, 10:16] == img[10, 10]).all()
    assert (img[28:32, 28:32] == img[28, 28]).all()
    assert (img[40:, 40:] == np.arange(40, 100, dtype=np.uint8)[None, :, None]).all()


# ------------------------------------------------------------------ end to end

needs_ffmpeg = pytest.mark.skipif(ffmpeg.find("ffmpeg") is None, reason="ffmpeg not installed")


def _make(path: Path, size: str, dur: float = 2.0):
    subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", f"testsrc=s={size}:r=30:d={dur}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:d={dur}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-colorspace", "bt709", "-c:a", "aac", "-shortest", str(path)], check=True)


def _frame(path: Path, n: int, w: int, h: int):
    raw = subprocess.run([ffmpeg.require("ffmpeg"), "-hide_banner", "-loglevel", "error", "-i", str(path),
                          "-vf", f"select='eq(n,{n})',scale=in_color_matrix=bt709", "-fps_mode", "passthrough",
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(int)


def _streams(path: Path) -> dict:
    out = subprocess.run([ffmpeg.require("ffprobe"), "-v", "error", "-count_packets", "-show_entries",
                          "stream=codec_type,nb_read_packets,r_frame_rate:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@needs_ffmpeg
def test_manual_box_render_end_to_end(tmp_path):
    _make(tmp_path / "clip.mp4", "640x360")
    (tmp_path / ".edit" / "proxies").mkdir(parents=True)
    _make(tmp_path / ".edit" / "proxies" / "clip.mp4", "320x180")
    st = (tmp_path / "clip.mp4").stat()
    media = [{"id": "clip", "path": "clip.mp4", "kind": "video", "duration": 2.0, "fps": 30.0, "width": 640,
              "height": 360, "fingerprint": f"{st.st_size}:{st.st_mtime_ns}", "proxy": ".edit/proxies/clip.mp4",
              "color": {"guess": "rec709", "confidence": 1.0, "evidence": "test"}}]
    (tmp_path / ".edit" / "media").mkdir()
    (tmp_path / ".edit" / "media" / "index.json").write_text(json.dumps({"version": 1, "media": media}))
    tl = {"version": 1, "settings": {"width": 1280, "height": 720, "fps": 30}, "lock": {"picture": False, "captions": False},
          "clips": [{"id": "c062", "media": "clip", "in": 0.2, "out": 1.8}]}
    (tmp_path / ".edit" / "timeline.json").write_text(json.dumps(tl))

    def run(*a):
        r = subprocess.run([sys.executable, str(SKILL / "scripts" / "redact.py"), "--root", str(tmp_path), *a],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout

    run("edit", "add", "--clip", "c062", "--from", "0.5", "--to", "1.5", "--box", "0.25,0.25,0.5,0.5", "--label", "face")
    run("render", "c062")
    red = tmp_path / ".edit" / "redacted"
    proxy_copy, full_copy = red / "clip.proxy.mp4", red / "clip.MP4"
    s = _streams(proxy_copy)
    v = next(x for x in s["streams"] if x["codec_type"] == "video")
    assert int(v["nb_read_packets"]) == 60 and v["r_frame_rate"] == "30/1"
    assert any(x["codec_type"] == "audio" for x in s["streams"])
    assert abs(float(s["format"]["duration"]) - 2.0) < 0.05
    index = read_json(tmp_path / ".edit" / "media" / "index.json", schema="media-index")
    entry = index["media"][0]["redacted"]
    assert entry["path"] == entry["proxy"] == ".edit/redacted/clip.proxy.mp4"   # until the full copy exists
    assert entry["what"] == "face" and entry["boxes"] == ".edit/redacted/clip.boxes.json"

    # inside the box (frame 30 = 1.0 s) the picture changed, outside and before 0.5 s it did not
    src = tmp_path / ".edit" / "proxies" / "clip.mp4"
    a, b = _frame(src, 30, 320, 180), _frame(proxy_copy, 30, 320, 180)
    assert np.abs(a[52:128, 88:232] - b[52:128, 88:232]).mean() > 8
    out = np.ones((180, 320), bool)
    out[40:140, 75:245] = False
    assert np.abs(a[out] - b[out]).mean() < 4                   # also catches a colour-matrix mismatch
    assert np.abs(_frame(src, 5, 320, 180) - _frame(proxy_copy, 5, 320, 180)).mean() < 4

    run("render", "c062", "--full")
    s = _streams(full_copy)
    v = next(x for x in s["streams"] if x["codec_type"] == "video")
    assert int(v["nb_read_packets"]) == 60 and any(x["codec_type"] == "audio" for x in s["streams"])
    entry = read_json(tmp_path / ".edit" / "media" / "index.json", schema="media-index")["media"][0]["redacted"]
    assert entry["path"] == ".edit/redacted/clip.MP4"
    fa, fb = _frame(tmp_path / "clip.mp4", 30, 640, 360), _frame(full_copy, 30, 640, 360)
    assert np.abs(fa[105:255, 175:465] - fb[105:255, 175:465]).mean() > 8

    status = json.loads(run("status", "--json"))
    assert status[0]["proxy"] == "fresh" and status[0]["full"] == "fresh" and "problem" not in status[0]
    assert status[0]["uses"][0]["clip"] == "c062"

    pytest.importorskip("PIL")
    run("review", "c062", "--rendered")
    run("review", "c062", "--at", "1.0")
    assert (red / "clip.check.jpg").exists() and (red / "clip.at-1.jpg").exists()

    # editing the boxes makes both copies stale; a proxy re-render points the index back at it
    run("edit", "drop", "--clip", "c062", "--track", "M1", "--from", "1.0", "--to", "1.5")
    status = json.loads(run("status", "--json"))
    assert status[0]["proxy"] == "stale" and status[0]["full"] == "stale" and "problem" in status[0]
    run("render", "c062")
    entry = read_json(tmp_path / ".edit" / "media" / "index.json")["media"][0]["redacted"]
    assert entry["path"] == entry["proxy"]

    run("clear", "c062", "--delete")
    assert "redacted" not in read_json(tmp_path / ".edit" / "media" / "index.json")["media"][0]
    assert not any(red.glob("clip.*"))


def test_yunet_loads_when_opencv_is_present():
    cv2 = pytest.importorskip("cv2")
    if not hasattr(cv2, "FaceDetectorYN"):
        pytest.skip("OpenCV without FaceDetectorYN")
    det = cv2.FaceDetectorYN.create(str(redact.MODEL), "", (320, 240), score_threshold=0.45)
    _, faces = det.detect(np.zeros((240, 320, 3), np.uint8))
    assert faces is None or len(faces) == 0
