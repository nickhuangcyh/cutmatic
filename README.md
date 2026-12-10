<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills — say what you want; the agent edits the vlog, mixes the sound, does the research" width="100%">

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-skill-catalog)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **Turn a folder of raw footage into a finished vlog by saying one sentence.**
> A set of open-source [Agent Skills](https://github.com/vercel-labs/skills) that let your coding agent pick the shots, cut the story, write the captions, score and mix the music, render the video and hand the project to your editor. Plus skills for investment research.

```text
You:   Edit this folder into a vlog. It's a two-day hike; open with a short teaser.
Agent: outline → rough cut → captions → final, and it stops at each step for your OK
```

## ✨ Why this repo

- **🎬 A whole editing pipeline, not a toy.** 21 media skills cover the job from ingest to delivery: shot detection, quality scoring, transcription, visual description, story outline, frame-accurate timeline, captions, music, mixing, motion graphics, 3D route maps, technical QC and export. Plus optional publishing: YouTube metadata, thumbnails, other languages, upload and analytics.
- **🧑‍⚖️ You stay the director.** The agent stops at four review gates. You change the cut by talking ("drop the second summit shot, keep the bit where I laugh"). Shot numbers and timecode are burned into the rough cut so you can point at anything.
- **🔒 Local and free first.** Whisper on Apple Silicon (mlx), music generation with ACE-Step 1.5 (MIT), ffmpeg, OpenCV and librosa all run on your Mac. Cloud APIs are optional.
- **📏 Measured, not guessed.** `video-qc` checks every render: −14 LUFS loudness, true peak, clipping, unexpected black or frozen frames, duration, and caption length and reading speed. It names the shot and the skill that should fix each problem.
- **🎞️ Hand-off to real editors.** Export to DaVinci Resolve (`.otio`), Final Cut Pro (`.fcpxml`), Premiere Pro (FCP7 `.xml`), or as a CapCut desktop draft. Everything stays frame-accurate, with separate stems so you can remix.
- **🧩 Small skills, clear contracts.** Skills never call each other. They share JSON files in a `.edit/` workspace with published [schemas](shared/schemas), so you can use one on its own or swap in your own.

## 🚀 Quick start

```bash
# See every skill in this repo (installs nothing)
npx skills add nickhuangcyh/skills --list

# Pick the skills you want, interactively
npx skills add nickhuangcyh/skills

# Install one skill
npx skills add nickhuangcyh/skills --skill vlog-director

# Install globally for Claude Code
npx skills add nickhuangcyh/skills --skill vlog-director -a claude-code -g
```

The interactive picker groups the skills by category (Finance Skills, Media Skills, Social Skills). On Claude Code you can also install a whole category as a plugin:

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

Then open your agent in a footage folder and say what you want:

- *"Edit this folder into a vlog. It's a two-day hike; keep it around 12 minutes."*
- *"Transcribe my clips and find the parts where I talk about the trail."*
- *"Add a 3D route animation before each leg from this GPX."*
- *"Export the edit to DaVinci Resolve."*
- *"Scan today's US buyback announcements and tell me which ones are worth following."*

## 🎬 How a vlog gets made

```mermaid
flowchart LR
    A[📁 Raw footage] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{Gate 1<br/>Outline}}
    G1 --> C[Timeline +<br/>rough cut]
    C --> G2{{Gate 2<br/>Picture lock}}
    G2 --> D[Captions]
    D --> G3{{Gate 3<br/>Caption review}}
    G3 --> E[Music · mix<br/>cards · route maps]
    E --> G4{{Gate 4<br/>Final}}
    G4 --> F[🎞️ 4K final<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.checks every render.-> C
    QC -.-> E
    QC -.-> F
```

| Gate | You review | What you can do |
| --- | --- | --- |
| **1 · Outline** | The story: scenes, order, teaser, music plan, and the cutting strategy (talk-led or picture-led) | Reorder, drop or add scenes before any cutting |
| **2 · Rough cut** | A fast proxy cut with original sound, plus burned-in scene numbers and timecode | Give notes by talking, repeat until happy, then lock the picture |
| **3 · Captions** | `captions/review.md`, one line per caption | Fix any word. Fixes are kept by source word, so they survive a re-cut |
| **4 · Final** | A 1080p preview with music, mix, place cards and captions | Approve, then render the full-resolution final and export |

Transcription runs once, on the raw clips, *before* editing. Captions are mapped from those word timings after the picture is locked, so nothing is transcribed twice and nothing drifts.

## 📚 Skill catalog

### 🎬 Media: automated video editing · [`skills/media`](skills/media)

| Stage | Skill | What it does |
| --- | --- | --- |
| Understand | [`video-ingest`](skills/media/video-ingest) | Reads every clip's length, frame rate, rotation, time, GPS and camera; detects Rec.709 / HLG / D-Log M; makes 720p proxies |
| | [`video-scenes`](skills/media/video-scenes) | Finds cuts, splits long takes, writes keyframes and labelled contact sheets |
| | [`video-quality`](skills/media/video-quality) | Scores sharpness, shake, exposure and faces; flags unusable shots and the best part of long ones |
| | [`video-transcribe`](skills/media/video-transcribe) | Word-timed transcripts with local Whisper (mlx / faster-whisper) or Groq; glossary hints; flags fillers, stutters and retakes |
| | [`video-describe`](skills/media/video-describe) | The agent looks at every candidate shot and records subject, place, action, mood, shot type and a highlight score; parallel subagents for hours of footage |
| | [`music-library`](skills/media/music-library) | Analyses your own music folder: BPM, bars, sections, loudness, fit under speech, real endings and seamless loops; fits tracks to each music block and writes credits |
| Create | [`vlog-director`](skills/media/vlog-director) | The editor: outline, frame-accurate timeline (cuts between words, no fillers, B-roll over talk, teaser), notes until picture lock, the four gates |
| | [`video-captions`](skills/media/video-captions) | One-line captions from the locked cut, line breaks at word boundaries, your corrections kept across re-cuts; SRT |
| | [`music-generate`](skills/media/music-generate) | Generates instrumental music locally with ACE-Step 1.5 (MIT) when the library has nothing that fits; no credit needed |
| | [`audio-master`](skills/media/audio-master) | Light voice clean-up, music ducked 18 dB under speech, ambience kept low, YouTube loudness −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Animated place cards (name plus altitude or distance from GPX), rendered with transparency via HyperFrames |
| | [`video-route-map`](skills/media/video-route-map) | 3D terrain route animations from a GPX, one per leg plus an overview, with a live distance and altitude counter |
| Deliver | [`video-render`](skills/media/video-render) | Rough cut, 1080p preview or full-resolution final; re-renders only the segments that changed |
| | [`video-qc`](skills/media/video-qc) | Technical acceptance: loudness, true peak, clipping, black or frozen frames, duration, caption length and reading speed; changes nothing |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`, Final Cut Pro `.fcpxml`, Premiere Pro `.xml`, with stems, J/L cuts, markers and SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimental:* writes a new CapCut desktop draft and never touches your own drafts |
| Publish | [`youtube-metadata`](skills/media/youtube-metadata) | Title candidates, description with chapters and credits, tags, category and settings from the finished film; asks who should find it first, checks YouTube's limits, waits for your OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 click-worthy thumbnails from the film's strongest real frames: big text that complements the title, legibility checked at phone and sidebar size; optional cut-out or AI touch-up |
| | [`video-localize`](skills/media/video-localize) | Suggests languages from the film and your audience, then translated captions (line length and reading speed per language), titles, descriptions and thumbnail text |
| | [`youtube-publish`](skills/media/youtube-publish) | Writes the approved metadata, other languages, thumbnail, caption tracks and playlist onto your YouTube video via the Data API; shows every call and its quota first, sends only changes |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Reads YouTube Analytics (retention, sources, search terms, countries, CTR) and maps each drop in retention back to the scene, clip and words; writes a report and keeps lessons for the next video |

### 📈 Finance: investment research · [`skills/finance`](skills/finance)

| Skill | What it does |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | Scans SEC EDGAR for new US share buybacks (authorizations, ASRs, tender offers), sizes them, checks whether the company will really buy and whether it looks cheap, and scores both the short-term event and the long-term value, with entry and exit conditions |

> ⚠️ The finance skills are for research and learning only. Nothing they produce is investment advice.

### 💬 Social: writing for social platforms · [`skills/social`](skills/social)

| Skill | What it does |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | Reviews, rewrites and drafts Threads posts and replies from Meta's own account of how Threads recommends posts: your own perspective, specific over broad, replies that move the conversation forward, one fitting topic tag; never invents your experiences |

### 💻 Development · [`skills/development`](skills/development)

Coming soon: code review, refactoring, testing and Git workflow skills.

## 🛠️ Requirements

| Needed for | What to install |
| --- | --- |
| Every skill with scripts | [uv](https://docs.astral.sh/uv/) (scripts are PEP 723 and bring their own dependencies) |
| Media skills | [ffmpeg](https://ffmpeg.org/). On macOS use `brew install ffmpeg-full` for caption burn-in, timecode and HDR filters |
| Place cards | Node.js ≥ 22.19 (HyperFrames runs through `npx`) |
| Route maps | A GPU with offscreen OpenGL 3.3 (any Apple Silicon Mac) |
| Music generation | Apple Silicon or an NVIDIA GPU, about 13 GB of disk for ACE-Step 1.5 |

Each skill has a `scripts/check_setup.py` that tells you exactly what is missing. Apple Silicon with 16 GB of RAM is the baseline the media skills are tuned for.

## 🗂️ Repository layout

```text
skills/
├── .claude-plugin/         marketplace.json: one plugin per category (the groups in npx skills)
├── skills/                 ← npx skills scans here: skills/<category>/<skill>/SKILL.md
│   ├── media/              21 video-editing skills
│   ├── finance/            investment research
│   ├── social/             writing for social platforms
│   └── development/        coming soon
├── shared/
│   ├── py/editkit/         shared Python (paths, timeline maths, ffmpeg, locks…)
│   └── schemas/            JSON schemas for every file in the .edit/ workspace
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  pytest suite with synthetic footage fixtures
```

Each skill folder stands alone: `SKILL.md`, `scripts/`, `references/`, `assets/`, plus a copy of `shared/` made by `tools/sync_shared.py`. CI checks that the copies match.

## 🤝 Adding a skill

1. Create `skills/<category>/<skill-name>/` with lowercase letters, digits and hyphens. Names must be unique across categories.
2. Add a `SKILL.md` with YAML frontmatter. `name` must match the folder name. `description` should say what the skill does and when to use it, because that is how the agent decides to load it.

   ```markdown
   ---
   name: code-review
   description: What this skill does, and the situations in which the agent should use it.
   ---

   # Code Review

   Instructions for the agent…
   ```

3. Add it to the category's `README.md`.
4. List its path under the `<category>-skills` plugin in `.claude-plugin/marketplace.json` (a new category gets a new plugin). That plugin is the skill's group in `npx skills add`. A skill left out lands in "Other" and fails `tests/test_repo.py`.
5. Check it locally:

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 License

[MIT](LICENSE) © 2026 Nick Huang. Third-party tools keep their own licenses: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) and others.

<div align="center">

If these skills save you an evening of editing, a ⭐ helps other people find them.

</div>
