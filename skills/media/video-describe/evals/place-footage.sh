#!/usr/bin/env bash
# Shared scaffold: synthetic footage + a clip whose second shot is a summit sign,
# with video-ingest, video-scenes, video-quality and video-transcribe already run.
# Needs macOS (`say` zh voice, STHeiti font) and Homebrew ffmpeg-full (drawtext).
set -eu
REPO="$(cd "$(dirname "$0")/../../../.." && pwd)"
FF=/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg
[ -x "$FF" ] || FF=ffmpeg
FONT="/System/Library/Fonts/STHeiti Medium.ttc"
uv run --project "$REPO" --group dev python "$REPO/tests/fixtures/make_fixtures.py" "$(pwd)" >/dev/null
rm -f script.txt script_zh.txt
# 3 s of "forest trail" texture, hard cut to 3 s of a wooden summit sign.
"$FF" -hide_banner -loglevel error -y \
  -f lavfi -i "mandelbrot=s=1280x720:rate=30,hue=h=95:s=1.2,eq=brightness=-0.1,trim=duration=3,setpts=PTS-STARTPTS" \
  -f lavfi -i "color=c=0x6b8f3a:s=1280x720:r=30:d=3,drawbox=x=390:y=170:w=500:h=300:color=0x7a4a22:t=fill,drawbox=x=620:y=470:w=40:h=250:color=0x5a3415:t=fill,drawtext=fontfile='$FONT':text='七星山主峰':fontsize=88:fontcolor=white:x=(w-text_w)/2:y=215,drawtext=fontfile='$FONT':text='標高 1120 公尺':fontsize=52:fontcolor=white:x=(w-text_w)/2:y=345" \
  -f lavfi -i "anoisesrc=d=6:c=pink:a=0.01:r=48000" \
  -filter_complex "[0:v][1:v]concat=n=2:v=1:a=0[v]" -map "[v]" -map 2:a \
  -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest summit_sign.mp4
S="$REPO/skills/media"
uv run "$S/video-ingest/scripts/ingest.py" --no-proxy >/dev/null 2>&1
uv run "$S/video-scenes/scripts/scenes.py" >/dev/null 2>&1
uv run "$S/video-quality/scripts/quality.py" >/dev/null 2>&1
uv run "$S/video-transcribe/scripts/transcribe.py" >/dev/null 2>&1
