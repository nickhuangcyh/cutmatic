# Music for a personal travel vlog

What to pick per block, and what to tell the user when the library lacks it. Read this
before proposing tracks for a travel, food or city vlog.

## A modern base, with local colour as an accent

| the block shows | genre | mood folders to look in |
|---|---|---|
| travelling, walking around, food, getting somewhere | light acoustic guitar or ukulele, light percussion | 輕快 bright, 歡樂 happy |
| a city, nights, hotels, a long stretch of talking | lo-fi / chillhop (soft beat, warm keys) | 放鬆 calm |
| big views, snow, mountains, the ending | piano with strings (cinematic), slow build | 振奮 inspirational, 戲劇性 dramatic, 放鬆 calm |
| the place itself (a temple, an old town) | local colour: koto or shakuhachi for Japan, erhu for China, gamelan for Bali … | — 1–2 blocks at most |

Change the timbre between neighbouring blocks (guitar → lo-fi → piano), not only the
track.

Why, from a real 23-min vlog of a trip to Japan: the user first asked for traditional
Japanese music everywhere, listened, and said "我覺得這些日本配樂好像不太適合我的
vlog". Three reasons:

- **The tone clashes.** A personal vlog is casual talk and jokes. Solemn traditional
  music under "結果又走錯路了 😂" sounds like a documentary about someone else.
- **One timbre tires the ear.** Twenty minutes of koto all sound the same; viewers stop
  hearing the music change between parts of the story.
- **Plucked strings sit in the voice's range.** Koto and shamisen fill the same
  frequencies as speech, so they fight the talking even when ducked (`bed` in `list` is
  low for most of them). Guitar and lo-fi beds leave the voice room.

So the base is modern, and the local instrument is an accent: the teaser or the arrival at
the most traditional place, 1–2 blocks in the whole film.

## The teaser's music matches the teaser's pictures

The teaser is cut from the film's most beautiful or surprising shots. Pick its track for
those pictures, not for "a teaser should be exciting": a calm, beautiful teaser gets a calm,
beautiful track. The user rejected a drum-driven track for exactly this: "我的預告明明很平靜
優美". Ask the user what the teaser should feel like when you are unsure, and render the
`fit` for them to hear.

## When the library lacks something

Don't settle for a track that is wrong for the block. Give the user a short search list for
the **YouTube Audio Library** (YouTube Studio → Audio Library; free for YouTube videos):

```text
區塊 M3（夜晚・飯店，講話多）
  - 搜尋：lo-fi / chill；心情 Calm（放鬆）
  - 長度 ≥ 2:30；速度約 70–90 BPM
  - 篩選「不需要姓名標示」(Attribution not required)
區塊 M5（雪景大景・結尾）
  - 搜尋：cinematic piano / strings；心情 Inspirational（振奮）
  - 長度 ≥ 3:00；慢，漸強
  - 篩選「不需要姓名標示」
```

One entry per missing block: mood, genre words to search, minimum length (the block's
length, or 70% of it: `fit` loops whole bars), tempo, and the attribution filter (a track
that needs a credit is fine, but `credits` must then go into the description).

Then tell the user where to put the downloads: into the library's folders, a mood folder
and/or a genre folder (`放鬆/Lo-Fi/…` or `Lo-Fi/…`), next to their other tracks; keep the
`.txt` the Audio Library shows for a track that needs attribution, with the same name.
Then scan again so the new tracks are analysed:

```bash
uv run scripts/library.py scan "<music folder>"
```

## macOS: permission to read the library

A library under `~/Music` or `~/Documents` may be invisible to the terminal app (the scan
finds 0 files, or "Operation not permitted"). Give the terminal app (Terminal, iTerm,
VS Code, the Claude app …) **Full Disk Access** in System Settings → Privacy & Security, then
**quit it completely and open it again**: the permission is read only when the app starts,
so a new tab is not enough.
