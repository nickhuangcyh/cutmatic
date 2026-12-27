# Sorting findings: examples from real edits

Each row is something that happened during an edit, what kind of finding it is, and where it
went. Use them to calibrate, not as a checklist.

## Lasting choices → the channel

| What happened | Why it lasts | Where it goes |
|---|---|---|
| 「縮圖要有人, 然後…要改成跟我之前大縱走影片縮圖一樣有一行綠底的字寫台北大縱走第x段」 | "跟之前一樣": it is the series' look | `series[].label` = `台北大縱走第{n_zh}段`, `brand.label` = `{"fill": "#1B6E34", "border": "#FFFFFF"}`, insights: "series thumbnails show the person" |
| 「大部分人都是直接看縮圖點進去，應該寫"挑戰一天走兩段?"」 | a rule about how their viewers choose | insights.md `[thumbnail]`: the thumbnail text must make sense without the title |
| 「一樣週四晚上 19:00 上架」 | "一樣": the series' slot | `series[].release` = `{"weekday": "thu", "time": "19:00", "timezone": "Asia/Taipei"}` |
| the same 8 languages as the last episode | repeated across episodes | `localize.py channel-save` (languages, glossary names, footers) |
| the playlist found in the last episode's metadata | every episode goes there | `series[].playlist` |
| the music folder and channel folder found by searching earlier footage folders | asked every episode | `library.py use` / `channel use` remember them in `~/.config/cutmatic/defaults.json` |
| 「音樂再小聲一點，以後都這樣」 | said as a rule | `metadata.py channel edit --set mix.duck_db=22` |
| 「說中文」 | the user's language | no setting needed: the skills already say to reply in it. Note it only if the agent kept slipping |

## Gaps in a skill → a fix

| What happened | The gap | The fix that was made |
|---|---|---|
| no music under the 7 s end photo; the track's file had 5 s of silence after its last note | music-library fitted the file's end, not the audible end, and nothing checked the result | fit to the audible end; `place` flags any ≥ 2 s silence in a block as NOT clean |
| the agent wrote ffmpeg by hand for the end photo, registered it in assets/index.json by hand, then redid it because QC's freeze check would fail | no skill makes a photo shot | video-motion-graphics `asset --template photo` (blur fill, slow push-in, registered) |
| 「c059 開始聲音才比較正常，前面好像都偏小聲?」; the agent measured every clip with an inline script | `levels.py speech` only raised quiet items and was not part of every rough cut | lowering too, peak limit, spread warning; run before every rough cut |
| a correction left a stray one-character caption 「峰」 that was found 3 hours later by translators | `apply` printed only a count | `apply` lists new and changed captions and flags 1-character ones |
| the user gave caption fixes by clip id (c006, c021) and the agent grepped to map them | review.md showed no clip ids | `[c006]` on each review line |
| a thumbnail script exec'd from the channel folder to draw the green series label | the thumbnail templates had no series label | `"series": true` and `pill` in video-thumbnail |
| tags 894/500 found only at metadata check, after all languages were written | nothing showed the shared budget while translating | `localize.py apply` prints the budget per language |
| two translation subagents overwrote each other's helper scripts in a shared scratchpad | no rule for parallel translators | video-localize: one folder per language, only the main agent applies |
| two place cards covered the vlogger's chin; found in the finished preview | `check` read the card's text and time, never the picture under it | video-motion-graphics `check` finds faces under a card and gives a clear start |
| 「我覺得縮圖我的人像沒有很帥，請幫我挑一張最好看的」; the agent scanned every clip for faces with an inline script | video-thumbnail only looked at one moment the agent already had in mind | `thumbnail.py faces`: every clip's best face per second on sheets |
| the user's recorded voiceover was transcribed as the placeholder's words | the audio was cached by clip id, not by the file behind it | the cache is stamped with the file and made again when it changes |
| three night clips were guessed to be log, so the 4K final drew them from their 720p proxies | the colour guess only looked at how flat the picture is | dark shadows with bright lamps are a night scene; `--assume-color --media` corrects one clip |

## Nothing to keep

- The user gave a photo from the wrong episode once. The agent noticed because it read the
  photo (keep doing that; it's already in the guidance).
- Shell slips the agent caused itself (zsh without `awk`, an f-string with a backslash).
- A one-off creative call ("c068 用 0550 的 0–4 秒") — it belongs to this video's cut.
