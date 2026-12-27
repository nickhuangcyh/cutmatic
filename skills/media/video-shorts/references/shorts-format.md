# shorts.json

`.edit/shorts/shorts.json`, schema `references/schemas/shorts.schema.json`. You write the
plan; `render`, `cover` and `full` fill in what they produce; youtube-publish reads
`defaults`, each Short's `meta`, `youtube_id` and `publish_at`, and writes `sent`.

```json
{
  "version": 1,
  "source": ".edit/render/final.mp4",
  "revision": 26,
  "full_video": {"youtube_id": "AbCdEfGhIjK", "url": "https://youtu.be/AbCdEfGhIjK"},
  "defaults": {"category": "19", "language": "zh-TW", "playlist": "旅遊", "privacy": "private"},
  "style": {"font": "Source Han Sans TC Heavy", "accent": "#FFC800"},
  "shorts": [
    {
      "id": "S1",
      "hook": "Came for autumn leaves, got snow: the twist of the trip.",
      "title_lines": ["去日本賞楓", "竟然變{賞雪}"],
      "end": "隔天看到什麼？完整版 ↓",
      "planned_duration": 48,
      "segs": [
        {"a": 918.8, "b": 920.3, "box": "4:3", "why": "payoff first: snow on the red leaves"},
        {"a": 74.4, "b": 77.3, "box": "16:9", "label": "第 1 天", "why": "autumn colours"},
        {"a": 238.8, "b": 242.08, "caps": [[238.8, 240.66, "剛好遇到寒流"], [240.68, 242.08, "才會看到雪景"]]},
        {"a": 889.44, "b": 897.2, "cx": [[889.44, 0.33], [892.5, 0.32], [894.5, 0.6]]},
        {"a": 379.3, "b": 381.8, "vsrc": "DJI_0188", "vin": 0.3, "why": "closer angle of the pastry"}
      ],
      "variants": {"ig": {"end": "完整版在 YouTube\n連結在我的主頁"}},
      "meta": {"title": "…", "description": "…", "tags": ["…"]},
      "pinned_comment": "楓葉跟雪景，你比較想看哪一個？",
      "publish_at": "2027-01-10T20:00:00+08:00"
    }
  ]
}
```

## Fields you write

- `revision`: the timeline revision you planned on (`plan` prints it). If the cut changes,
  `check` refuses until you plan again and update it.
- `title_lines`: one or two lines at the top for the whole Short; mark one accent word
  `{like this}`. ≤ 6 Chinese characters a line at the default size (`check` measures).
- `end`: over the last 2.8 s. A question or promise that points to the full video.
- `segs[]`, in the order they play:
  - `a`, `b`: film seconds (from `plan`). Snapped to whole frames on render.
  - `box`: `4:3` (default, people), `16:9` (wide views, action), `1:1`, `full` (a full-bleed
    9:16 crop: only for a subject that fills the frame; faces get very big).
  - `cx`: `[[film seconds, 0–1], …]` horizontal centre of a 4:3 / 1:1 / full crop, linear
    between keyframes. 0.5 when left out. Use it to keep a face or the action in the box.
  - `label`: shown when the segment starts, ≤ 3 s (第 2 天, 隔天早上…), cut short by the next
    label and the end text. A label that names what is in the picture (第 4 隻) must not run
    on over another shot: `"label_hold": false` ends it with its segment (`check` warns).
  - `caps`: caption overrides `[start, end, text]` in film seconds, instead of the film's
    captions for this segment (a line cut in half by the segment, a shorter wording); `[]`
    shows none. Otherwise film captions that overlap the segment by 0.15 s are shown.
  - `vsrc` + `vin`: picture from a raw clip (media id or path from the footage folder),
    starting `vin` s into it; sound and `cx` times stay the film's. HDR clips are
    tone-mapped; log footage is flagged (ungraded).
  - `why`: what the segment shows and why; helps the user approve the plan.
- `variants`: `{"ig": {"end": …}}` — the same cut with another end text. `ig` defaults to
  完整版在 YouTube / 連結在我的主頁. A `\n` in end text breaks the line.
- `planned_duration`: the length you told the user.
- `meta`, `pinned_comment`, `publish_at`: see `promotion.md`.
- `style.font`: a font file or name; default a heavy CJK font found on the machine.
  `style.accent`: `#RRGGBB` for the accent word and the end text.

## Fields the script writes

`file`, `duration` (measured), `rendered` (key, frames, loudness, revision), the same in
`variants.<name>`, `cover` (`t` in Short seconds, `file`), `full_video` (from `full`).
youtube-publish adds `youtube_id` and `sent`.

## Layout (1080×1920)

| text | style | where |
|---|---|---|
| title | 150 px, white + accent | top, from y 230; above the picture box |
| label | 88 px | from y 600, over the top of the box |
| captions | 92 px | bottom edge at y 1440, under the box: clear of the Shorts title / channel / description |
| end | 104 px, accent colour | from y 600 |

The picture box is centred at y 985: 4:3 is 1080×810, 16:9 is 1080×608. Above and below,
a blurred, darker copy of the same shot.
