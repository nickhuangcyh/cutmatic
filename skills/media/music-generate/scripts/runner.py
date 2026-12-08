"""Runs inside ACE-Step 1.5's own environment (its .venv python), never with `uv run`.

    <ace-step>/.venv/bin/python runner.py job.json

job.json: {"ace": dir, "out": dir, "caption": str, "seconds": float, "bpm": int|null,
           "keyscale": str, "seeds": [int, …], "dit": "acestep-v15-turbo", "lm": "acestep-5Hz-lm-1.7B",
           "steps": 8, "thinking": true}
Prints one JSON line per finished take: {"take": n, "path": …, "seed": …, "seconds": …},
then {"done": true, "load_s": …, "gen_s": …}.
"""

import json
import os
import platform
import sys
import time

for v in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
    os.environ.pop(v, None)
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def say(obj):
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def main():
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    ace = job["ace"]
    sys.path.insert(0, ace)
    from loguru import logger
    logger.remove()
    logger.add(sys.stderr, level="WARNING")
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler

    apple = platform.system() == "Darwin" and platform.machine() == "arm64"
    t0 = time.time()
    dit = AceStepHandler()
    msg, ok = dit.initialize_service(project_root=ace, config_path=job.get("dit", "acestep-v15-turbo"),
                                     device="auto", offload_to_cpu=False)
    if not ok:
        say({"error": f"DiT: {msg}"})
        return 1
    llm = LLMHandler()
    if job.get("thinking", True):
        msg, ok = llm.initialize(checkpoint_dir=os.path.join(ace, "checkpoints"),
                                 lm_model_path=job.get("lm", "acestep-5Hz-lm-1.7B"),
                                 backend="mlx" if apple else "pt", device="auto", offload_to_cpu=False, dtype=None)
        if not ok:
            say({"error": f"LM: {msg}"})
            return 1
    load_s = time.time() - t0
    os.makedirs(job["out"], exist_ok=True)
    gen_s = 0.0
    for n, seed in enumerate(job["seeds"], start=1):
        params = GenerationParams(
            task_type="text2music", caption=job["caption"], lyrics="[Instrumental]", instrumental=True,
            bpm=job.get("bpm"), keyscale=job.get("keyscale", ""), timesignature=job.get("timesignature", ""),
            duration=float(job["seconds"]), inference_steps=int(job.get("steps", 8)), guidance_scale=1.0,
            shift=float(job.get("shift", 3.0)), seed=int(seed), thinking=bool(job.get("thinking", True)),
            vocal_language="unknown")
        config = GenerationConfig(batch_size=1, audio_format="wav", use_random_seed=False, seeds=[int(seed)])
        t = time.time()
        r = generate_music(dit, llm, params=params, config=config, save_dir=job["out"])
        dt = time.time() - t
        gen_s += dt
        if not r.success or not r.audios:
            say({"take": n, "seed": seed, "error": r.status_message})
            continue
        a = r.audios[0]
        say({"take": n, "seed": seed, "path": a.get("path"), "seconds": round(dt, 1),
             "sample_rate": a.get("sample_rate"), "meta": {k: a.get("params", {}).get(k)
                                                          for k in ("bpm", "keyscale", "duration", "timesignature")}})
    say({"done": True, "load_s": round(load_s, 1), "gen_s": round(gen_s, 1)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
