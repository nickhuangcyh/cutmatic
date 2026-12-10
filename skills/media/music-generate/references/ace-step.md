# ACE-Step 1.5 in music-generate

## What it is

ACE-Step 1.5 (ACE Studio and StepFun) is an open music model: a diffusion transformer
(DiT) that turns a caption into audio, with an optional 5 Hz "planner" language model
(Qwen3-based) that lays the piece out first. Code and weights are MIT; the model card
says the output may be used commercially and that it was trained on licensed,
royalty-free and synthetic data. No credit line is needed in the video description.
The authors ask users to check that a take does not imitate a protected work too closely
and to disclose AI involvement where appropriate.

- Repository: https://github.com/ace-step/ACE-Step-1.5
- Models: https://huggingface.co/ACE-Step/Ace-Step1.5

## Install (scripts/install.py)

One install per machine, outside the skill, at `~/.cache/editkit/ace-step` (or
`$EDITKIT_ACESTEP_DIR`, e.g. on an external drive):

1. `git clone` the repository and check out the tested commit (`acestep_env.COMMIT`);
2. `uv sync` — its own Python 3.12 environment: PyTorch (MPS), MLX and mlx-lm on Apple
   Silicon, ~1.1 GB;
3. `uv run acestep-download` — the main model set, ~9.4 GB: `acestep-v15-turbo` (DiT,
   4.5 GB), `acestep-5Hz-lm-1.7B` (planner, 3.5 GB), `Qwen3-Embedding-0.6B` (text encoder,
   1.1 GB), `vae` (0.3 GB).

`scripts/runner.py` runs inside that environment (its `.venv/bin/python`), never with the
skill's `uv run`, so the skill's own scripts stay light.

## Settings used

- DiT `acestep-v15-turbo`, 8 steps, shift 3.0, guidance 1.0 (turbo's recommended values).
- Instrumental: `instrumental=True`, lyrics `[Instrumental]`.
- Planner off by default (`thinking=False`); `--think` turns it on (MLX on Apple Silicon).
- Duration: the block's length + 15 s, between 30 and 600 s. ACE-Step hits the requested
  length exactly (to the sample in tests).
- Output: 48 kHz WAV from ACE-Step, stored as FLAC.

## Speed and memory (M1 Pro, 32 GB, 2026-12)

| | 165 s take |
|---|---|
| load (DiT only / with planner) | 15 s / 40–50 s |
| without planner | 70–85 s |
| with planner | 155–170 s (≈2 min of planner tokens at ~28 tok/s, then 42 s of diffusion) |

Resident memory ~8 GB; macOS reported a peak footprint of ~37 GB with the planner (it
compresses / swaps), so close heavy apps on a 16 GB machine or skip the planner (the
default). A first diffusion step is slow (~20 s, Metal warm-up), later ones ~3 s.

Listening test (the user, 2026-12-08): takes with and without the planner sounded about
equally good, and good enough for vlog background music.

## What music-library made of the test takes

Five calm acoustic-folk takes at 92 BPM: tempo detected 89–92, `bed` 0.54–0.68, loudness
−14.8 to −16.7 LUFS, endings mostly `fade` (one `ending`) even with "gentle ending" in the
caption; `fit` to 150 s was clean for both takes tried (start later, own ending).

## If something goes wrong

- "ACE-Step failed": `generate.py` prints the last lines of ACE-Step's log. Out of memory →
  close other apps, fewer `--takes`, no `--think`.
- A different ACE-Step version may change its Python API: `install.py` pins the tested
  commit; to update, change `acestep_env.COMMIT` and test `runner.py` again.
- Remove it all: delete `~/.cache/editkit/ace-step`.
