---
name: video-describe
description: >-
  Look at every candidate shot of a footage folder and write down what it shows — summary, subject, location, action, mood, shot type, tags and a 0–1 highlight score — into `.edit/analysis/<clip>/describe.json`. Works at scale (hours of footage) by batching shots into labelled contact sheets and describing batches in parallel with subagents; skips shots video-quality rejected and shots already described. Use this whenever footage needs to be understood by content: before writing an edit outline or choosing B-roll, or when someone asks "what's in my footage", "find the shots of the summit / the sign / the food", "which clips are the best", "rate my shots", "幫我看素材拍了什麼", "找出精彩的鏡頭". Part of the vlog editing pipeline (after video-scenes and video-quality). Not for cutting shots (video-scenes) or technical quality (video-quality).
compatibility: Needs uv and the `.edit/` workspace from video-ingest + video-scenes (video-quality and video-transcribe are used when present). The describing is done by the agent's own vision — no model download or API key. Parallel subagents are used when the agent has a subagent tool.
---

# video-describe

Turns pictures into searchable text so the director can plan an edit from one line per
shot instead of looking at hundreds of frames again. The script prepares and checks the
work; **you** (and your subagents) do the looking.

## Steps

1. Check the inputs exist: `.edit/media/index.json` (video-ingest) and
   `.edit/analysis/<id>/scenes.json` (video-scenes). If scenes are missing, run that
   skill first. video-quality is optional but saves work: its rejected shots (blurry,
   shaky, black) are not described. video-transcribe is optional too: speech heard
   during a shot is shown next to it, which makes talking shots and place names clear.
2. If `.edit/project.json` has a `brief`, it is passed to every batch. If there is none
   and the user told you what the trip is, it's worth writing it there first — it helps
   recognise places and what matters.
3. Prepare the batches, from the footage folder:
   ```bash
   uv run scripts/describe.py prepare
   ```
   It prints how many shots will be described, the batch task files
   (`.edit/describe/batch-NN.md`) and a token estimate (about 17k tokens per batch of 20, measured with subagents —
   roughly 170k for half an hour of footage).
   Options: `--media ID ...` for some clips, `--include-rejects`, `--redo` to describe
   again, `--batch-size N`.
4. Describe every batch. Each task file is self-contained: it names its image, lists the
   shots with length, clock time, quality, faces and speech, embeds the scoring rubric
   (`references/rubric.md`) and says where to write the result. For one batch:
   read the `.md`, read the `.jpg` once, write the `.result.json`.
   - **4 batches or fewer:** do them yourself, one after another.
   - **More:** if you can start subagents, split the batches into groups of about 3–5
     and start one subagent per group in parallel. Give each only this instruction:
     *"For each of these task files: read it, look at the image it names, and write the
     result JSON it asks for. Follow its rubric. Reply only with the batch ids you wrote."*
     plus the absolute task paths. Don't paste results into your own context.
   - Hours of footage (20+ batches): tell the user the estimate from step 3 before
     starting, since it is a real token cost; offer `--media` to do one day at a time.
5. Merge and check:
   ```bash
   uv run scripts/describe.py merge
   ```
   It validates every entry (known shot id, summary present, highlight 0–1, valid
   shot type) and writes `describe.json` per clip. If it lists missing or invalid
   entries, fix those result files (or rerun those batches) and merge again — a clip
   with gaps makes the director blind to those shots.
6. Report briefly: how many shots were described, the top highlights
   (`uv run scripts/describe.py status` lists them) and anything odd you noticed
   (footage that seems to be from another trip, a long stretch with the lens covered).
   Don't paste the JSON.

## Writing good descriptions

The rubric in each task file is the contract; the points that matter most:

- **Summaries are for finding shots again.** "二子坪步道入口木牌，往前走" beats
  "美麗的步道". Concrete nouns, what happens, read any visible sign.
- **Use the whole highlight range.** Most shots of a day are 0.2–0.5; reserve ≥ 0.8 for
  the few that carry the video. Scores from different subagents must mean the same thing,
  which is why the scale is spelled out — stick to it rather than grading on a curve
  within a batch.
- **Speech decides `talking`.** The speech column comes from video-transcribe; a selfie
  where the vlogger explains the route is `talking`, a silent one is `selfie`.
- **Never invent a place.** Use the brief, signs, speech and GPS; if none of them say
  where it is, leave `location` out.

## Reading the output

`.edit/analysis/<id>/describe.json` (schema `references/schemas/describe.schema.json`):
`shots[]` with `shot`, `summary`, `subject`, `location`, `action`, `mood`,
`shot_type`, `highlight`, `tags`. `scenes_signature` ties it to the scenes.json it
described — if video-scenes re-cuts a clip, the next `prepare` re-describes that clip.

## Notes

- Shots, not clips, are described: a 3-minute walk split into 15 s sub-shots gets one
  line per sub-shot, so the director can pick the good part.
- The batch images keep the same layout as video-scenes' sheets (three frames per shot)
  but mix clips in shooting order, so consecutive moments land in the same batch and the
  describer sees context.
- A local vision model backend (mlx-vlm) for a free first pass is planned; for now the
  agent's own vision does the work.
