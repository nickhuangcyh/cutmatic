# .edit/plan/thumbnails.json

```json
{
  "version": 1,
  "variants": [
    {"id": "T1", "frame": "F03", "template": "bold", "text": "一小時[登頂]", "subtext": "台北最高峰",
     "position": "auto", "why": "the payoff; title carries 七星山 / 小油坑"},
    {"id": "T2", "frame": "F01", "template": "badge", "badge": "1120m", "text": "我低估了[七星山]",
     "cutout": "outline", "crop": {"x": 0.45, "y": 0.5, "zoom": 1.2}, "why": "her reaction at the top"},
    {"id": "T3", "frame": "F07", "template": "band", "text": "七星山最短路線", "accent": "#2E7D32",
     "why": "clean, for search viewers"}
  ],
  "localized": {
    "en": {"T1": {"text": "Summit in [1 hour]", "subtext": "Taipei's highest"},
           "T2": {"badge": "1120m", "text": "I underestimated [this]"},
           "T3": {"text": "Shortest route up"}}
  }
}
```

| field | meaning |
|---|---|
| `id` | `T1`–`T6`; `choose` takes up to 3 (YouTube's Test & Compare) |
| `frame` | a candidate id from the sheet: `F..` film, `P..` photo, `A..` AI version |
| `template` | `bold` (huge outlined text on a shaded side, optional subtext in an accent pill), `band` (a colour band with the text), `badge` (a pill with a short label + text at the bottom), `clean` (picture only). `bold` and `band` need `text`; `badge` needs `text` or `badge` |
| `text` | headline. ` / ` or a newline breaks the line (otherwise one long line is wrapped once). `[word]` is drawn in the accent colour |
| `subtext` | `bold`: a smaller line in the accent pill. `band`: a second part of the band |
| `badge` | `badge` template: the pill's label (a number works best) |
| `accent` | `#RRGGBB` (a CSS colour name also works). The default is the channel's first brand colour, otherwise yellow `#FFD400`. Text on an accent is black or white, whichever reads better |
| `position` | `bold`: `auto` (text on the calmer side), `left`, `right`, `center` (bottom centre). `band`: `auto` (= `bottom`), `top`, `bottom`. `badge`: `auto` (= `left`), `left`, `right`. Any other is a plan error |
| `valign` | `bold` on the `left` or `right`: `middle` (default), `top`, `bottom`. `top` and `bottom` keep the text in one line when it can be and leave the other half of the picture free |
| `shade` | `bold`: `false` leaves the picture behind the headline undarkened (the outline carries it on most pictures) |
| `person` | the person cut out of another frame of the film: `{"frame": "C07", "x": 0.8, "height": 0.85, "outline": true, "erase": [[[0.59, 0.42], …]]}`. `x` = their centre, `height` = share of the picture's height (they stand on the bottom edge), `erase` = polygons to take out of the mask, as fractions of their frame. Needs `scripts/cutout.py C07` first. Drawn under the text; the headline takes the room beside them |
| `crop` | `x`, `y`: centre of the 16:9 window as fractions of the frame; `zoom` ≥ 1 to go closer |
| `enhance` | 0–2: the contrast, colour and sharpness lift (default 1; 0 leaves the picture as shot) |
| `cutout` | `true` puts the subject in front of the text, `"outline"` adds a white edge. Needs `scripts/cutout.py <frame>` first |
| `series` | `true`: the channel's series label in a top corner (`channel.json` → `series[].label` with this episode's number from `.edit/project.json` → `series`, coloured by `brand.label`). The headline moves below it |
| `label` | the label's text, when it should differ from the channel's (rare) |
| `pill` | a short fact in a pill above the bottom-right corner, clear of the length badge (「攻頂九五峯 375m」) |
| `pill_position` | `right` (default, above the length badge), `center` or `left` (at the bottom): keep it off a face |
| `pill_color` | `#RRGGBB`, default red `#DC2626` |
| `why` | one line for the user |

`localized.<lang>.<id>` replaces `text`, `subtext`, `badge` and `pill` for `render --lang <lang>`; the series label comes from `series[].label_localized.<lang>` (or a `label` here): a key it leaves out is left off that language's thumbnail (render warns), never drawn in the original language. The font must have the language's characters, or render stops and names them.
Everything else (frame, template, crop) is shared, so every language gets the same design.
