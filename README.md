<div align="center">

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# You direct. Your agent edits.

Turn a folder of raw footage into a finished vlog.<br>
Your coding agent picks the shots, cuts the story, scores and mixes it.<br>
You approve every step by talking.

<img src="assets/demo/making-of.gif" alt="Making of a real vlog: 187 raw clips, a request to the agent, a note on the rough cut, then the finished film with 3D route maps and place cards" width="100%">

**187 clips → a 12-minute 4K film. No editing app opened.**

<a href="https://youtu.be/_uz3DvLbr9I"><img src="assets/demo/watch-the-film.jpg" alt="Watch the film: Taipei Grand Trail, Section 3" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/_uz3DvLbr9I">Watch the film it made</a> (12:08, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-all-21-video-skills)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

## 🚀 Quick start

You need [uv](https://docs.astral.sh/uv/) and [ffmpeg](https://ffmpeg.org/) (on macOS: `brew install uv ffmpeg-full`). Then install the skills either way:

**With `npx skills`** (Claude Code, Cursor, Codex and other agents):

```bash
npx skills add nickhuangcyh/skills
```

**Or as a Claude Code plugin:**

```text
/plugin marketplace add nickhuangcyh/skills
/plugin install media-skills@nickhuangcyh-skills
```

<details>
<summary>More <code>npx skills</code> options</summary>

```bash
npx skills add nickhuangcyh/skills --list              # see every skill, install nothing
npx skills add nickhuangcyh/skills --skill vlog-director  # install one skill
npx skills add nickhuangcyh/skills -a claude-code -g   # install globally for Claude Code
```

The interactive picker groups the skills by category: Media, Finance and Social.

</details>

Open your agent in a folder of footage and say what the film is:

> *"Edit this folder into a vlog. It's a day hike; keep it 10 to 15 minutes and open with a short teaser. The GPX is in the folder."*

The agent reads every clip, transcribes what you said and looks at every shot. Then it comes back with a story outline. Nothing gets cut until you say OK.

## 🥾 Why I built this

I hike, and I film the whole trail on a pocket camera. Filming a hike takes a day. Editing it took so many evenings that my footage kept piling up.

I didn't want an app that makes a video *for* me, its way. I wanted an editor I could direct: someone who watches everything, makes the first cut, and takes notes the way a person would. So I built one out of Agent Skills. The film above is the result. I gave every note in plain Chinese, and I never opened an editing app.

## 🎬 How it works

The agent does the work. You make the calls at four gates.

1. **The agent watches everything.** It reads each clip (length, rotation, GPS, Rec.709 / HLG / D-Log M), finds the cuts, scores sharpness and shake, transcribes every word with timestamps, and describes every shot.
2. **Gate 1 · Outline.** You get the story: scenes, teaser, music plan, and whether the cut follows your talking or the pictures. Change it before anything is cut.
   > *"Put the toilets, the vending machine and the eco-pond junction back in."*
3. **Gate 2 · Rough cut.** A fast cut with scene and shot numbers burned in, so you can point at anything. Give notes and repeat until you're happy. This film took 7 rounds.
   > *"c002: a passer-by coughs behind the buffalo bath. Use the part without the cough."*<br>
   > *"c096 is too quiet, and 'sheltering from the rain here' gets cut off. Keep it whole."*
4. **Gate 3 · Captions.** One line per caption in `review.md`. Fix any word, like a place name Whisper couldn't know. Your fixes are tied to the spoken word, so they survive a re-cut.
5. **Gate 4 · Final.** A 1080p preview with music, mix, place cards and captions.
   > *"The background music is a bit loud."*
6. **Done.** The agent renders the 4K final and checks it (loudness, peaks, black or frozen frames, caption reading speed). It can export the edit to your editor, and if you want, write the YouTube title, description, chapters, thumbnail and translated captions.

The notes above are real, translated from the session that made the film.

## ✨ What you get

- **A story, not a highlight reel.** Cuts land between words. Fillers, stutters and retakes go (the last take stays). B-roll covers the talking, and a teaser opens the film.
- **Captions for every audience.** One-line SRT captions built from the original word timings, then translated with line length and reading speed set for each language.
- **Music that fits.** Tracks from your own library, matched by tempo, sections and real endings. Or instrumentals generated on your Mac with ACE-Step 1.5, with no credit needed.
- **Sound that holds up.** Light voice clean-up, music ducked 18 dB under speech, and −14 LUFS for YouTube, measured on every render.
- **Maps and place cards from your GPX.** 3D terrain route animations for each leg, and place cards showing the real altitude and distance.
- **Your film, your editor.** Export a frame-accurate project, with separate stems, to DaVinci Resolve, Final Cut Pro, Premiere Pro or CapCut. Finish it there if you like.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Contact sheet of shots the agent described" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Rough cut frame with scene, shot and timecode burned in" width="100%"> |
| The agent looks at every shot | Rough cut: point at any shot by number |
| <img src="assets/demo/route-map.jpg" alt="3D terrain route animation built from a GPX track" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Place card showing the summit name and altitude" width="100%"> |
| 3D route map from your GPX | Place card with the real altitude |

## 🔒 Local and free first

Transcription (Whisper on Apple Silicon), music generation (ACE-Step 1.5, MIT), ffmpeg, OpenCV and librosa all run on your computer. There's no subscription, no credits and no watermark. Your video files are processed locally. Your agent's model sees transcripts and small contact sheets, never the video files. Cloud services (Groq or OpenAI transcription, the YouTube API) are optional.

## 📚 All 21 video skills

Each skill works on its own and shares plain JSON files in a `.edit/` folder, so you can use one, some or all of them.

<details>
<summary><b>Show the full catalog</b></summary>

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
| Publish | [`youtube-metadata`](skills/media/youtube-metadata) | Title candidates, description with chapters and credits, tags, category and settings from the finished film; checks YouTube's limits, waits for your OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 thumbnails from the film's strongest real frames, big text that complements the title, legibility checked at phone and sidebar size |
| | [`video-localize`](skills/media/video-localize) | Suggests languages from the film and your audience, then translated captions, titles, descriptions and thumbnail text |
| | [`youtube-publish`](skills/media/youtube-publish) | Writes the approved metadata, languages, thumbnail, captions and playlist to your YouTube video; shows every API call and its quota first |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Maps each drop in audience retention back to the scene, clip and words; keeps lessons for the next video |

</details>

## 🧰 Also in this repo

| Skill | What it does |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | Scans SEC EDGAR for new US share buybacks, sizes them, checks whether the company will really buy and whether it looks cheap, and scores the short-term event and long-term value. *For research only, not investment advice.* |
| [`threads-post-coach`](skills/social/threads-post-coach) | Reviews, rewrites and drafts Threads posts and replies from Meta's own account of how Threads recommends posts. Never invents your experiences. |

Install them the same way: `npx skills add nickhuangcyh/skills --skill buyback-analyzer`, or as the `finance-skills` / `social-skills` Claude Code plugin.

## 🛠️ Requirements

| Needed for | What to install |
| --- | --- |
| Every skill with scripts | [uv](https://docs.astral.sh/uv/) (scripts are PEP 723 and bring their own dependencies) |
| Video skills | [ffmpeg](https://ffmpeg.org/). On macOS use `brew install ffmpeg-full` for caption burn-in, timecode and HDR filters |
| Place cards | Node.js ≥ 22.19 (HyperFrames runs through `npx`) |
| Route maps | A GPU with offscreen OpenGL 3.3 (any Apple Silicon Mac) |
| Music generation | Apple Silicon or an NVIDIA GPU, and about 13 GB of disk for ACE-Step 1.5 |

Each skill has a `scripts/check_setup.py` that tells you exactly what's missing. The video skills are tuned for Apple Silicon with 16 GB of RAM.

## ❓ FAQ

**Which agents does it work with?** It's built and tested with Claude Code, which made the film above. The skills follow the open [Agent Skills](https://github.com/vercel-labs/skills) format, so Cursor, Codex and other agents that support it can load them too.

**Is it only for hiking films?** No. Any footage where you talk to the camera or show a place works: travel, vlogs, walkthroughs. GPX maps and place cards are optional extras.

**Does my footage get uploaded?** No. The heavy work runs locally. Your agent's model sees transcripts and small contact sheets, not your video files.

**Do I need a Mac?** Apple Silicon is what the video skills are tuned for. Most scripts run anywhere uv and ffmpeg run (CI runs on Linux). Route maps need OpenGL 3.3, and music generation needs Apple Silicon or an NVIDIA GPU.

**Can I finish the edit myself?** Yes. Export to DaVinci Resolve, Final Cut Pro, Premiere Pro or CapCut at any point and keep going there.

## 💬 Community

- 🎬 **Made a film with it?** Share it in [Discussions](https://github.com/nickhuangcyh/skills/discussions). I'd love to see it.
- ▶️ More films on [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Behind the scenes on [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the repo layout and how to add a skill.

## 📄 License

[MIT](LICENSE) © 2026 Nick Huang. Third-party tools keep their own licenses: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) and others.

<div align="center">

If these skills save you an evening of editing, a ⭐ helps other creators find them.

</div>
