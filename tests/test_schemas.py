import json
from pathlib import Path

import jsonschema
import pytest
from editkit import lock, schemas, timemap
from editkit.jsonio import read_json, write_json

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "shared" / "schemas"
NAMES = sorted(p.name.removesuffix(".schema.json") for p in SCHEMA_DIR.glob("*.schema.json"))


@pytest.mark.parametrize("name", NAMES)
def test_schema_is_valid_draft_2020_12(name):
    jsonschema.Draft202012Validator.check_schema(json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text()))


def minimal_timeline():
    t = {"version": 1, "settings": {"width": 1920, "height": 1080, "fps": 30},
         "clips": [{"id": "c1", "media": "DJI_0012", "in": 1.0, "out": 3.5, "scene": "s1"}],
         "scenes": [{"id": "s1", "title": "開場"}]}
    lock.set_lock(t, "picture", False)
    return timemap.normalize(t)


def test_timeline_roundtrip(tmp_path):
    p = write_json(tmp_path / "timeline.json", minimal_timeline(), schema="timeline")
    assert read_json(p, schema="timeline")["clips"][0]["at"] == 0


def test_invalid_timeline_is_rejected(tmp_path):
    bad = minimal_timeline()
    bad["clips"][0]["speed"] = 0
    with pytest.raises(schemas.SchemaError, match="clips/0/speed"):
        write_json(tmp_path / "t.json", bad, schema="timeline")
    assert not (tmp_path / "t.json").exists()


def test_transcript_example():
    schemas.validate({"version": 1, "media": "A", "language": "zh", "backend": "mlx-whisper", "segments": [
        {"id": "A:s0", "start": 0, "end": 1.2, "text": "大家好", "words": [
            {"id": "A:0", "start": 0, "end": 0.4, "text": "大家", "prob": 0.98}]}]}, "transcript")


def test_channel_edit_preferences():
    ch = {"version": 1, "name": "Nick", "edit": {
        "mix": {"duck_db": 22, "music_up_db": 8, "voice": "light"},
        "music": {"genres": ["country", "acoustic"], "notes": "鄉村、木吉他"},
        "never_mute_clips": True,
        "teaser_title_card": {"enabled": True, "background": "#222222"},
        "cards": {"heights": "official"}, "notes": "問句字卡"}}
    schemas.validate(ch, "channel")
    for bad in ({"mix": {"duck_db": "22"}}, {"mix": {"voice": "loud"}}, {"cards": {"heights": "sea"}},
                {"teaser_title_card": {"background": "grey"}}, {"mix": {"dcuk_db": 22}}):
        with pytest.raises(schemas.SchemaError):
            schemas.validate({"version": 1, "name": "Nick", "edit": bad}, "channel")
