# metadata.json

`.edit/publish/metadata.json`. You write the words. `metadata.py check` adds `compiled`,
which is exactly what goes to YouTube, and `approve` adds `approved`. The schema is
`references/schemas/metadata.schema.json`.

```json
{
  "version": 1,
  "language": "zh-TW",
  "audio_language": "zh-TW",
  "title_candidates": [
    {"title": "七星山小油坑登山｜一小時攻頂台北最高峰", "why": "keyword first: people search 七星山 / 小油坑"},
    {"title": "我低估了台北最高峰…", "why": "curiosity, for the home feed"},
    {"title": "1120m・1 小時・0 元｜七星山最短路線", "why": "numbers sell an easy day hike"}
  ],
  "title": "七星山小油坑登山｜一小時攻頂台北最高峰",
  "description": {
    "hook": "台北最高峰其實一小時就能登頂？這次從小油坑出發，沿路是冒煙的火山地形。",
    "body": "📍 路線：小油坑 → 七星山主峰（往返約 2.5 km）\n🚌 交通：…",
    "chapters": true, "credits": true, "footer": true
  },
  "chapters": [
    {"scene": "S01", "title": "小油坑出發"},
    {"scene": "S03", "title": "硫磺噴氣口"},
    {"scene": "S05", "title": "七星山主峰"}
  ],
  "hashtags": ["#七星山", "#陽明山", "#台北登山"],
  "tags": ["七星山", "小油坑", "陽明山", "台北登山", "七星山主峰", "小百岳", "登山 vlog", "hiking taiwan"],
  "category_id": "19",
  "made_for_kids": false,
  "recording_date": "2026-11-28",
  "contains_synthetic_media": false,
  "paid_promotion": false,
  "playlist": "台北近郊登山",
  "notes": "使用者：想讓新手找到；搜尋詞 七星山 一日遊 / 小油坑步道；不要業配"
}
```

## The composed description

`check` builds it in this order. Blank lines separate the parts, and empty parts are
skipped:

1. `description.hook`
2. `description.body`
3. **Chapters**: a heading in the language (章節 / Chapters / チャプター) and one
   `m:ss title` line per chapter. The first is always `0:00`.
4. **Music credits** from `.edit/music/credits.txt`, under 配樂 / Music.
5. **The channel footer** from `channel.json` (`description_footer`, which can be per
   language).
6. **The hashtags** on one line. The first 3 show above the title.

Set `description.chapters`, `credits` or `footer` to `false` to leave that part out. Don't
type chapters, credits or the footer into `body`: they would go stale after a re-cut or a
music swap.

## Chapters

- An entry is `{scene, title}`. The chapter starts where that scene starts (the first one
  at 0:00) and runs until the next listed scene. Scenes you don't list belong to the
  chapter before them.
- YouTube shows chapters only when there are at least 3, each at least 10 s long and the
  first at 0:00. `check` enforces this. A short teaser belongs inside the first chapter.
- Times are rounded to whole seconds. Use `metadata.py chapters` to see the proposal.

## Limits checked

| what | limit | |
|---|---|---|
| title | 100 characters, no `<` `>` | warning above ~70 display columns (a CJK character is 2) |
| description | 5000 bytes UTF-8, no `<` `>` | a Chinese character is 3 bytes |
| tags | 500 characters total | a tag containing a space counts 2 extra (quotes), commas count |
| hashtags | ≤ 15, no spaces | with more than 15, YouTube ignores every hashtag |
| chapters | ≥ 3, each ≥ 10 s, first at 0:00 | |
| avoid_terms | none in the title, title candidates, description (chapters, footer included), tags or any localization | from `.edit/project.json`; spaces and case ignored, Simplified spellings too |
| category_id | a YouTube category | 19 Travel & Events, 22 People & Blogs, 17 Sports, 26 Howto & Style, 27 Education |

## localizations (written by video-localize)

```json
"localizations": {
  "en": {"title": "…", "hook": "…", "body": "…",
         "chapters": {"S01": "Start at Xiaoyoukeng", "S03": "…", "S05": "…"},
         "footer": "(optional, overrides the channel's)", "tags": ["Taiwan hiking"], "hashtags": ["#Taiwan"]}
}
```

Every chapter needs a title in each language. YouTube has no per-language tags, so a
localization's `tags` are added to the main list, and all tags together must fit in 500
characters.

## Series (`channel.json` → `series`)

What every episode of a series shares, kept in the channel so the next episode starts from it:

```json
"series": [{
  "id": "taipei-grand-trail", "title": "台北大縱走",
  "label": "台北大縱走第{n_zh}段",
  "label_localized": {"en": "Taipei Grand Trail • Section {n}", "ja": "台北大縦走 第{n}区間"},
  "playlist": "一個人大縱走",
  "release": {"weekday": "thu", "time": "19:00", "timezone": "Asia/Taipei"},
  "languages": ["zh-Hans", "en", "ja", "ko"],
  "episodes": [{"n": 4, "title": "【台北大縱走第四段】…", "url": "https://youtu.be/…", "published": "2026-12-17T11:00:00Z"}]
}]
```

- `label`: `{n}` is the episode number (6), `{n_zh}` the Chinese numeral (六). video-thumbnail
  draws it on variants with `"series": true`, in `brand.label`'s colours.
- `release`: `youtube-publish plan attach … --publish-at next` schedules the next slot.
- `languages`: `video-localize prepare` with no languages starts from these; its
  `channel-save` adds the ones used.
- `episodes`: youtube-publish appends each video it sends; `metadata.py series episode` adds
  older ones.
- The video says which series and episode it is in `.edit/project.json` → `series`
  (`{"id": "taipei-grand-trail", "n": 6}`), written by `metadata.py series use`.

`brand.label` (`{"fill": "#1B6E34", "color": "#FFFFFF", "border": "#FFFFFF", "position":
"top-left"}`) is the look of that label. `glossary.json` next to `channel.json` holds the
names every episode shares in each language (video-localize fills and reuses it).
