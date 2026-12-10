---
name: music-generate
description: >-
  Generate new instrumental background music for a vlog with ACE-Step 1.5 (free, MIT, runs locally; on Apple Silicon
  through MLX) when the user's own music library has nothing that fits a music block — three takes per block at the
  block's length plus a margin, saved into the library's "AI 生成" folder with the prompt and seed, so music-library
  analyses, fits and places them like any other track and no credit is needed. Use this when a block has no fitting
  library track, or when the user asks for music to be made — "幫我生一首配樂", "音樂庫沒有適合的，用 AI 做一首",
  "生成一段輕快的 BGM", "generate background music", "make a track for M2", "AI 配樂". Not for picking, fitting or
  placing music from the library (music-library), not for songs with vocals or lyrics, not for mixing (audio-master).
compatibility: Needs uv, git, ffmpeg and ACE-Step 1.5 (installed once by scripts/install.py into ~/.cache/editkit/ace-step, ~13 GB; asks first). Apple Silicon with 16 GB+ recommended (an NVIDIA GPU also works; CPU is very slow). Works with music-library, which analyses and fits the takes.
---

# music-generate

Makes instrumental music with ACE-Step 1.5 and puts it in the user's music library, where
music-library treats it like a downloaded track. The library stays the first choice: this
skill is for the block the library cannot serve.

## When

vlog-director picks a library track for each music block (its step 7). When no track fits a
block — wrong mood, too short (under ~60% of the block), or too busy under talking (`bed`
below 0.6 for a block with speech) — **propose** generating one instead of settling. The
proposal, in the user's language, says which block, why the library has nothing (what
`library.py list` showed), and the prompt you would use (below). Generate only after they
say yes; they may edit the prompt. When the user asks for music directly, go ahead.

## Steps

1. **Ready?** `uv run scripts/check_setup.py`. If ACE-Step is missing, `uv run scripts/install.py`
   prints what it would download and the disk it needs (~13 GB) — tell the user, and only
   with their OK run it with `--yes` (10–20 min on a fast connection).
2. **Prompt.** Write the caption in English (ACE-Step follows English best), under 512
   characters: genre, lead instruments, feel, energy, and "instrumental". For a block with
   talking, ask for a steady, sparse bed (no lead melody fighting the voice: soft pads,
   fingerpicked guitar, light percussion, no drum fills); for the teaser or a montage,
   something punchier. Add a BPM when the cut has a pace to match (calm 70–95, bright /
   happy 100–125), and a key if the user wants one. Ask for "a clear ending"; most takes
   still end on a fade, which music-library's fit lands cleanly on the block's last frame. `generate.py history` shows
   the prompts made before; reuse what the user liked.
3. **One at a time.** ACE-Step takes most of the machine's memory (~9 GB resident, far
   more at its peak): never start two generations together, never in parallel agents, and
   not while a render runs. Two at once froze a 32 GB Mac. `generate.py` refuses while
   another generation runs, when less than 12 GB of memory is free (ask the user to close
   heavy apps), or when the disk has under 5 GB free (macOS needs room to swap).
4. **Generate** (in the footage folder, so the library is found from the project):
   `uv run scripts/generate.py --mood <mood> --seconds <block length> --caption "…" [--bpm N]
   [--key "D major"] --block <M2> --name "<short name>"`. Three takes by default
   (`--takes`). It prints each take as it finishes. On an M1 Pro a 2¾-minute take is about
   1¼ minutes, plus half a minute to load (three takes for a 2½-minute block: ~5 min) —
   tell the user how long to expect before starting. `--think` lets ACE-Step's planner lay
   the piece out first: twice as slow, and on the user's test no better to the ear.
   Outside a footage folder (no `.edit/project.json` linking the library), pass
   `--library "<music folder>"` here and to music-library's commands below.
5. **Analyse and pick** with music-library: `library.py scan`, then
   `library.py list --mood <mood> --json` and look at the new takes (their ids start with
   `ace-step-1-5-`). Pick the best for the block, by the same rules as library tracks: for
   talking `bed` ≥ 0.6 first; then an `ending` of kind `ending` over `fade` over `cut`;
   steady tempo; then loudness range. Put it in `.edit/plan/music.json` as the block's
   `track` with a `why` that names it as generated, and `library.py place`.
   When the user only wants to listen first (no block yet), give them each take cut to the
   length they asked for: `library.py fit <id> <seconds> --render "<listen folder>/<name>.wav"`
   — the full takes stay in the library.
6. **Tell the user**: which take went into the block and why, that the other two are in
   the library under `AI 生成/` to swap in, and that no credit line is needed. They hear
   it in the gate-4 preview; "M2 換一首" means another take, "再生一次" means new takes
   (the old ones stay in the library unless the user wants them deleted).

## Files

- `<library>/AI 生成/<mood folder>/<name> <n>.flac` — the takes, 48 kHz FLAC, tagged with
  artist "ACE-Step 1.5". The mood folder uses the library's own folder name (放鬆, 輕快 …).
- `<name> <n>.acestep.json` beside each — caption, seed, BPM, key, model, ACE-Step
  version: the same inputs make the same take again.
- `<library>/AI 生成/generated.json` — every run, for `generate.py history`.

See `references/ace-step.md` for the install, the models, speed and memory, and licensing.
