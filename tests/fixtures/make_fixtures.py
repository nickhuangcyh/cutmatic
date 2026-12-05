#!/usr/bin/env python3
"""Generate small synthetic footage for tests — no binary files are committed.

    uv run --group dev python tests/fixtures/make_fixtures.py [out_dir]

Creates (default: tests/fixtures/out/footage/):
  cam_a_talk.mp4   10s 1920x1080 30fps, speech (if a TTS is available) else a tone
  cam_b_broll.mov   6s 1920x1080 30fps, two visually distinct shots (hard cut at 3s)
  phone_vert.mp4    4s 1920x1080 + rotation 90 + GPS tag, ambience tone
  bad_black.mp4     5s with 2s of black in the middle (qc must flag it)
  bad_loud.mp4      3s clipping square wave (qc must flag it)
  DJI_20260402101500_0007_D.MP4  4s 10-bit HEVC, flat low-saturation image (should guess dlogm)
  hlg_phone.mov     3s 10-bit HEVC tagged HLG / BT.2020 (should guess hlg)
  bad_blur.mp4      4s heavily defocused (quality must reject: blurry)
  bad_shaky.mp4     4s with per-frame random jitter (quality must reject: shaky)
  talk_zh.mp4       Mandarin speech with a retake (macOS only: needs the zh_TW `say` voice)
  script_zh.txt     the exact text spoken in talk_zh.mp4
  script.txt        the exact text spoken in cam_a_talk.mp4 (ground truth for CER)
  summit_sign.mp4   6s: 3s texture, hard cut to a wooden 七星山主峰 sign (needs drawtext + a CJK font)
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "py"))
from editkit import ffmpeg, fonts  # noqa: E402

SCRIPT_ZH = "大家好，今天我們要去爬七星山。今天我們要去爬七星山，天氣非常好，我們出發吧。"
SCRIPT_EN = "Today we are walking to the old temple in Kyoto. The weather is perfect and the street is quiet."


def ff(*args: str) -> None:
    ffmpeg.run(list(args))


def tts(text: str, wav: Path) -> bool:
    if shutil.which("say"):
        aiff = wav.with_suffix(".aiff")
        subprocess.run(["say", "-o", str(aiff), text], check=True)
        ff("-i", str(aiff), "-ar", "48000", "-ac", "1", str(wav))
        aiff.unlink()
        return True
    if shutil.which("espeak-ng"):
        subprocess.run(["espeak-ng", "-w", str(wav), text], check=True)
        return True
    return False


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "out" / "footage")
    out.mkdir(parents=True, exist_ok=True)
    v = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k"]

    speech = out / "_speech.wav"
    if tts(SCRIPT_EN, speech):
        (out / "script.txt").write_text(SCRIPT_EN + "\n", encoding="utf-8")
        audio = ["-i", str(speech)]
        afilter = ["-af", "apad", "-t", "10"]
    else:
        audio = ["-f", "lavfi", "-i", "sine=frequency=220:duration=10"]
        afilter = []
    ff("-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=10", *audio, *afilter,
       "-shortest", *v, "-metadata", "creation_time=2026-04-02T09:15:00Z", str(out / "cam_a_talk.mp4"))
    speech.unlink(missing_ok=True)

    ff("-f", "lavfi", "-i", "smptehdbars=size=1920x1080:rate=30:duration=3",
       "-f", "lavfi", "-i", "mandelbrot=size=1920x1080:rate=30",
       "-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.05:duration=6",
       "-filter_complex", "[1:v]trim=duration=3,setpts=PTS-STARTPTS[m];[0:v][m]concat=n=2:v=1[v]",
       "-map", "[v]", "-map", "2:a", *v, "-metadata", "creation_time=2026-04-02T09:20:00Z",
       str(out / "cam_b_broll.mov"))

    # Phones store portrait video as landscape pixels plus a rotation tag.
    tmp = out / "_phone.mp4"
    ff("-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=30:duration=4",
       "-f", "lavfi", "-i", "anoisesrc=color=brown:amplitude=0.05:duration=4",
       *v, "-metadata", "creation_time=2026-04-02T10:02:00Z",
       "-metadata", "location=+35.0116+135.7681+050.000/", str(tmp))
    ff("-display_rotation:v:0", "90", "-i", str(tmp), "-c", "copy", "-map_metadata", "0",
       "-movflags", "use_metadata_tags", str(out / "phone_vert.mp4"))
    tmp.unlink()

    ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=5",
       "-f", "lavfi", "-i", "sine=frequency=330:duration=5",
       "-vf", "drawbox=enable='between(t,1.5,3.5)':color=black:t=fill", *v, str(out / "bad_black.mp4"))

    ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=3",
       "-f", "lavfi", "-i", "aevalsrc='if(lt(mod(t*110,1),0.5),1,-1)':s=48000:d=3",
       "-af", "volume=6dB", *v, str(out / "bad_loud.mp4"))
    hevc10 = ["-c:v", "libx265", "-preset", "ultrafast", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1",
              "-x265-params", "log-level=error", "-c:a", "aac"]
    ff("-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=4",
       "-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.03:duration=4",
       "-vf", "eq=saturation=0.04:contrast=0.25:brightness=0.05", *hevc10,
       "-metadata:s:v:0", "handler_name=DJI.AVC", str(out / "DJI_20260402101500_0007_D.MP4"))
    ff("-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=3",
       "-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.03:duration=3", *hevc10,
       "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
       "-x265-params", "log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc",
       "-metadata", "creation_time=2026-04-02T10:30:00Z", str(out / "hlg_phone.mov"))
    # Natural-ish texture: zoomed mandelbrot detail + noise, so focus measures behave like real footage.
    tex = "mandelbrot=size=1920x1080:rate=30:start_scale=0.02:end_scale=0.02,noise=alls=12:allf=t"
    ff("-f", "lavfi", "-i", tex, "-f", "lavfi", "-i", "anoisesrc=amplitude=0.03:duration=4", "-t", "4",
       "-vf", "gblur=sigma=14", *v, "-metadata", "creation_time=2026-04-02T11:00:00Z", str(out / "bad_blur.mp4"))
    ff("-f", "lavfi", "-i", tex, "-f", "lavfi", "-i", "anoisesrc=amplitude=0.03:duration=4", "-t", "4",
       "-vf", "crop=1600:900:'160+120*(random(1)-0.5)':'90+80*(random(2)-0.5)',scale=1920:1080", *v,
       "-metadata", "creation_time=2026-04-02T11:05:00Z", str(out / "bad_shaky.mp4"))
    zh_wav = out / "_speech_zh.wav"
    if shutil.which("say") and "zh_TW" in subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout:
        # The retake: say the first sentence, pause, then the full line again.
        aiff = zh_wav.with_suffix(".aiff")
        subprocess.run(["say", "-v", "Meijia", "-o", str(aiff), SCRIPT_ZH.replace("。", "。[[slnc 900]]")], check=False)
        if not aiff.exists() or aiff.stat().st_size == 0:
            subprocess.run(["say", "-v", "Flo (中文（台灣）)", "-o", str(aiff), SCRIPT_ZH], check=True)
        ff("-i", str(aiff), "-ar", "48000", "-ac", "1", str(zh_wav))
        aiff.unlink()
        ff("-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30", "-i", str(zh_wav), "-shortest", *v,
           "-metadata", "creation_time=2026-04-02T11:10:00Z", str(out / "talk_zh.mp4"))
        zh_wav.unlink()
        (out / "script_zh.txt").write_text(SCRIPT_ZH + "\n", encoding="utf-8")
    font = fonts.cjk_font()
    if font and not ffmpeg.missing_filters(["drawtext"]):
        # A static sign: also what video-qc's freeze check catches (no sensor noise in synthetic footage).
        board = ("color=c=0x6b8f3a:s=1280x720:r=30:d=3,drawbox=x=390:y=170:w=500:h=300:color=0x7a4a22:t=fill,"
                 "drawbox=x=620:y=470:w=40:h=250:color=0x5a3415:t=fill,"
                 f"drawtext=fontfile='{font}':text='七星山主峰':fontsize=88:fontcolor=white:x=(w-text_w)/2:y=215,"
                 f"drawtext=fontfile='{font}':text='標高 1120 公尺':fontsize=52:fontcolor=white:x=(w-text_w)/2:y=345")
        trail = "mandelbrot=s=1280x720:rate=30,hue=h=95:s=1.2,eq=brightness=-0.1,trim=duration=3,setpts=PTS-STARTPTS"
        ff("-f", "lavfi", "-i", trail, "-f", "lavfi", "-i", board,
           "-f", "lavfi", "-i", "anoisesrc=d=6:c=pink:a=0.01:r=48000",
           "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a", *v, "-shortest",
           "-metadata", "creation_time=2026-04-02T12:30:00Z", str(out / "summit_sign.mp4"))
    print(f"fixtures written to {out}")


if __name__ == "__main__":
    main()
