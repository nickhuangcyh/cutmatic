<div align="center">

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# cutmatic

### You direct. Your agent edits.

Turn a folder of raw footage into a finished vlog.<br>
Say what you want changed, and watch the timeline change.

<img src="assets/demo/studio-demo.gif" alt="A real edit, screen-recorded: one sentence starts the agent on 534 clips from a trip to Japan. It hears every word, looks at every shot, shows an outline, and the first cut grows on the timeline day by day. 'Hold this snow longer' makes a clip longer, 'Music a bit quieter' turns the music down, then captions, music and place cards go in" width="100%"><br>
<sub>A real edit, screen-recorded, on 534 clips from a trip to Japan. The Studio and the chat are in Chinese here. Waits are sped up.</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**534 clips → a 23-minute 4K film of five days in Japan.**<br>
A shorter one, <a href="https://youtu.be/_uz3DvLbr9I">12 minutes from 187 clips</a>, took about an hour:<br>
30 minutes of the agent working, 30 minutes of me giving notes. By hand: 6 to 18 hours.

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film.jpg" alt="Watch the film: autumn leaves turn to snow in Hokuriku, Japan" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">Watch the film it made</a> (23:11, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-all-25-video-skills)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-start-here)

</div>

## 🎛️ The Studio: drag it yourself, or just say it

<img src="assets/demo/studio.jpg" alt="The Studio: the picture and captions on top, and the timeline with scenes, place cards, captions, B-roll, voice and music below" width="100%">

Say *"open the Studio"* and the cut opens in Chrome, ready to play. It runs only on your computer, and nothing is rendered until you export.

- **By hand.** Drag a clip longer, split, delete, move or swap a shot, type over a caption, edit a place card, turn the music down. You see and hear it at once.
- **By talking.** Pick a clip and tell the agent *"let this one run until I finish the sentence"*. It changes the same timeline while you watch, and you both share one undo.
- **Export once.** Music, mix, render and quality check run in one go, and only what changed is made again. On a 12-minute film, a new 1080p export after changing one clip took under 3 minutes. You can keep editing while it runs.

## ⏱️ Before and after

The same [12-minute hiking film](https://youtu.be/_uz3DvLbr9I), cut from 187 clips on an M1 Pro MacBook Pro.

| Step | By hand | With cutmatic |
| --- | --- | --- |
| Watch the footage | Scrub through every clip and take notes | The agent reads, transcribes and describes every shot |
| Rough cut | Hours on the timeline | The agent proposes a story and a cut. You give notes by talking |
| Music and sound | Hunt for tracks, ride the levels | Tracks fitted from your library or generated, music ducked under speech, −14 LUFS |
| Captions and place cards | Type and time each line | Built from word timings. Place cards and 3D route maps from your GPX |
| Color and export | Convert log footage, render, check | HLG and D-Log M tone-mapped, 4K render, automatic QC |
| YouTube | Write titles, chapters, translations, upload | Drafted for your OK, then written to your video in one step |
| **Total** | **6–18 hours over 2–4 days** | **About 1 hour, half of it the agent working alone** |

## 🚀 Start here

**Never used a coding agent?** You don't need to code. You type two commands once, then you talk.

**1. Get an agent.** Any one of these works. They have all made a full film with cutmatic, each on its maker's $20/month plan:

| Agent | Plan |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. Install cutmatic.** Open Terminal and paste:

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

The first line installs the video tools ([Homebrew](https://brew.sh) needed). The second adds the skills to your agent.

**3. Open the agent in your footage folder and say what the film is.**

```bash
cd ~/Movies/my-hike
claude        # or: codex, gemini
```

> *"Edit this folder into a vlog. It's a day hike; keep it 10 to 15 minutes and open with a short teaser. The GPX is in the folder."*

The agent reads every clip, transcribes what you said and looks at every shot. Then it comes back with a story outline. Nothing gets cut until you say OK.

<details>
<summary>Other ways to install</summary>

**As a Claude Code plugin:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**More `npx skills` options:**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 Why I built this

I hike, and I film the whole trail on a pocket camera. Filming a hike takes a day. Editing it took me 2 to 4 days of evenings, so my footage kept piling up.

I didn't want an app that makes a video *for* me, its way. I wanted an editor I could direct: someone who watches everything, makes the first cut, and takes notes the way a person would. So I built one out of Agent Skills. [This 12-minute hiking film](https://youtu.be/_uz3DvLbr9I) is one result. I gave every note in plain Chinese, and I never opened an editing app.

## 🎬 How it works

It works like an assistant editor. The agent does the work. You make the calls at four gates.

1. **The agent watches everything.** It reads each clip (length, rotation, GPS, Rec.709 / HLG / D-Log M), finds the cuts, scores sharpness and shake, transcribes every word with timestamps, and describes every shot.
2. **Gate 1 · Outline.** You get the story: scenes, teaser, music plan, and whether the cut follows your talking or the pictures. Change it before anything is cut.
   > *"Put the toilets, the vending machine and the eco-pond junction back in."*
3. **Gate 2 · Rough cut.** A first cut with every scene and shot numbered, so you can point at anything. Play it at once in the Studio, or watch a quick render. Give notes and repeat until you're happy. The hiking film took 7 rounds.
   > *"c002: a passer-by coughs behind the buffalo bath. Use the part without the cough."*<br>
   > *"c096 is too quiet, and 'sheltering from the rain here' gets cut off. Keep it whole."*
4. **Gate 3 · Captions.** Click a caption in the Studio, or edit `review.md`, one line per caption. Fix any word, like a place name Whisper couldn't know. Your fixes are tied to the spoken word, so they survive a re-cut.
5. **Gate 4 · Final.** The whole film with music, mix, place cards and captions, in the Studio or as a 1080p preview.
   > *"The background music is a bit loud."*
6. **Done.** The agent renders the 4K final and checks it (loudness, peaks, black or frozen frames, caption reading speed). It can export the edit to your editor, and publish to YouTube when you say so.

The notes above are real, translated from the session that made the hiking film.

## ✨ What you get

- **Notes by talking, as many rounds as you need.** It isn't one-click generation. You say what's wrong in your own words, and the next cut fixes it. Cuts land between words. Fillers, stutters and retakes go (the last take stays). B-roll covers the talking, and a teaser opens the film.
- **Your film, your editor.** Export a frame-accurate project, with separate stems, to DaVinci Resolve, Final Cut Pro, Premiere Pro or CapCut at any point. Finish it there if you like.
- **On your computer, no extra subscription.** No credits, no watermark, no upload. The heavy work runs locally.
- **The whole pipeline, from footage to the next video.**
  - *Captions for every audience:* one-line SRT captions from the original word timings, translated with line length and reading speed set for each language.
  - *Music that fits:* tracks from your own library, matched by tempo, sections and real endings. Or instrumentals generated on your Mac with ACE-Step 1.5, with no credit needed.
  - *Sound that holds up:* light voice clean-up, music ducked 18 dB under speech, −14 LUFS for YouTube, measured on every render.
  - *Maps and place cards from your GPX:* 3D terrain route animations for each leg, and place cards with the real altitude and distance.
  - *Publish in one step:* titles, descriptions, chapters, thumbnails and captions in every language you choose, written to your YouTube video through the YouTube Data API after you approve them.
  - *Learn for the next one:* YouTube Analytics retention, watch time and audience, mapped back to the exact scene, clip and words where viewers left, with suggestions for your next video.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Contact sheet of shots the agent described" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Rough cut frame with scene, shot and timecode burned in" width="100%"> |
| The agent looks at every shot | Rough cut: point at any shot by number |
| <img src="assets/demo/route-map.jpg" alt="3D terrain route animation built from a GPX track" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Place card showing a mountain viewpoint's name and altitude" width="100%"> |
| 3D route map from your GPX<br><sub>Line © OpenStreetMap contributors</sub> | Place card with the real altitude |

**One video, a thumbnail in every language.** `video-localize` translates the thumbnail text and `video-thumbnail` draws it, so viewers see the title in their own language.

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>6 more languages</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 How it's different

| | One-click auto-edit apps | Transcript-based editors | cutmatic |
| --- | --- | --- | --- |
| Who decides the cut | The app, from a template | You, line by line in the text | The agent proposes, you approve at four gates |
| How you change it | Regenerate, or fix it by hand | Edit the text, then fine-tune the timeline | Say it: *"c096 gets cut off. Keep it whole."* Or drag it yourself in the Studio |
| Where your footage goes | Often uploaded to the cloud | Depends on the app | Stays on your computer |
| What it costs | Subscription or credits | Subscription | The AI plan you may already have. The tools are free |
| Finishing elsewhere | Often stuck in the app | Depends on the app | Resolve, Final Cut, Premiere or CapCut, with stems |

## 🔒 Local and free first

Transcription (Whisper on Apple Silicon), music generation (ACE-Step 1.5, MIT), ffmpeg, OpenCV and librosa all run on your computer. There's no subscription, no credits and no watermark. Your video files are processed locally. Your agent's model sees transcripts and small contact sheets, never the video files. Cloud services (Groq or OpenAI transcription, the YouTube API) are optional.

## 📚 All 25 video skills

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
| Create | [`vlog-director`](skills/media/vlog-director) | The editor: outline, frame-accurate timeline (cuts between words, no fillers, B-roll over talk, teaser), notes until picture lock, the four gates; lists any talking it left out |
| | [`video-captions`](skills/media/video-captions) | One-line captions from the locked cut, line breaks at word boundaries, your corrections kept across re-cuts; SRT |
| | [`music-generate`](skills/media/music-generate) | Generates instrumental music locally with ACE-Step 1.5 (MIT) when the library has nothing that fits; no credit needed |
| | [`audio-master`](skills/media/audio-master) | Light voice clean-up, music ducked 18 dB under speech, ambience kept low, YouTube loudness −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Animated place cards (name plus altitude or distance from GPX), rendered with transparency via HyperFrames; warns when a card would cover a face |
| | [`video-route-map`](skills/media/video-route-map) | 3D terrain route animations from a GPX, one per leg plus an overview, with a live distance and altitude counter; can smooth a noisy GPX first |
| | [`video-redact`](skills/media/video-redact) | Pixelates faces (and boxes you draw for plates or name tags) in chosen clips; tracks faces, shows a review sheet first, and the rest of the pipeline uses the redacted copy |
| | [`video-studio`](skills/media/video-studio) | Plays the cut in your browser at once, without rendering, and lets you change it there: drag clips, fix captions, turn the music down, swap shots. Your agent edits the same timeline, with one shared undo; you export once, when it's right. Runs only on your computer (Chrome) |
| Deliver | [`video-render`](skills/media/video-render) | Rough cut, 1080p preview or full-resolution final; re-renders only the segments that changed |
| | [`video-qc`](skills/media/video-qc) | Technical acceptance: loudness, true peak, clipping, black or frozen frames, duration, caption length and reading speed; changes nothing; also makes contact sheets of any part of the film |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`, Final Cut Pro `.fcpxml`, Premiere Pro `.xml`, with stems, J/L cuts, markers and SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimental:* writes a new CapCut desktop draft and never touches your own drafts |
| Publish | [`youtube-metadata`](skills/media/youtube-metadata) | Title candidates, description with chapters and credits, tags, category and settings from the finished film; checks YouTube's limits, waits for your OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 thumbnails from the film's strongest real frames, big text that complements the title, legibility checked at phone and sidebar size; shows your clearest frames so you can pick the face |
| | [`video-localize`](skills/media/video-localize) | Suggests languages from the film and your audience, then translated captions, titles, descriptions and thumbnail text |
| | [`video-shorts`](skills/media/video-shorts) | Directs 2–3 vertical Shorts / Reels from the finished film: one hook each, boxed 4:3 / 16:9 framing, burned-in title and captions, an end line pointing to the full video, covers and an Instagram version |
| | [`youtube-publish`](skills/media/youtube-publish) | Writes the approved metadata, languages, thumbnail, captions and playlist to your YouTube video; shows every API call and its quota first; also pushes and schedules your Shorts |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Maps each drop in audience retention back to the scene, clip and words; keeps lessons for the next video |
| | [`vlog-retro`](skills/media/vlog-retro) | Reads the editing session (your corrections, errors, steps done by hand) and keeps the lessons: channel and series settings for the next episode, fixes for the skills |

</details>

## 🛠️ Requirements

| Needed for | What to install |
| --- | --- |
| Talking to the editor | One agent: Claude Code, Codex or Gemini CLI, on its $20/month plan or higher |
| Every skill with scripts | [uv](https://docs.astral.sh/uv/) (scripts are PEP 723 and bring their own dependencies) |
| Video skills | [ffmpeg](https://ffmpeg.org/). On macOS use `brew install ffmpeg-full` for caption burn-in, timecode and HDR filters |
| Place cards | Node.js ≥ 22.19 (HyperFrames runs through `npx`) |
| The Studio | [Google Chrome](https://www.google.com/chrome/) |
| Route maps | A GPU with offscreen OpenGL 3.3 (any Apple Silicon Mac) |
| Music generation | Apple Silicon or an NVIDIA GPU, and about 13 GB of disk for ACE-Step 1.5 |

Each skill has a `scripts/check_setup.py` that tells you exactly what's missing. The video skills are tuned for Apple Silicon with 16 GB of RAM.

## ❓ FAQ

**Do I need to know how to code?** No. You paste two commands once to install it. After that you talk to the agent in plain words, in your own language.

**What does it cost?** The $20/month plan of the agent you use (Claude Pro, ChatGPT Plus or Google AI Pro), which you may already have. Everything else is free and runs on your computer.

**How long does it take?** The [12-minute hiking film](https://youtu.be/_uz3DvLbr9I) took about an hour on an M1 Pro MacBook Pro: 30 minutes of the agent working and 30 minutes of me reviewing and giving notes. By hand it took me 6 to 18 hours over 2 to 4 days.

**Which agents does it work with?** Claude Code, Codex and Gemini CLI have each made a full film with it. The skills follow the open [Agent Skills](https://github.com/vercel-labs/skills) format, so other agents that support it may work too.

**Is it only for hiking films?** No. Any footage where you talk to the camera or show a place works: travel, vlogs, walkthroughs. GPX maps and place cards are optional extras.

**Does my footage get uploaded?** No. The heavy work runs locally. Your agent's model sees transcripts and small contact sheets, not your video files.

**Do I need a Mac?** Apple Silicon is what the video skills are tuned for. Most scripts run anywhere uv and ffmpeg run (CI runs on Linux). Route maps need OpenGL 3.3, and music generation needs Apple Silicon or an NVIDIA GPU.

**Can I finish the edit myself?** Yes. Drag, trim and fix captions in the Studio, or export to DaVinci Resolve, Final Cut Pro, Premiere Pro or CapCut at any point and keep going there.

## 💬 Community

- 🎬 **Made a film with it?** Share it in [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). I'd love to see it.
- ▶️ More films on [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Behind the scenes on [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the repo layout and how to add a skill.

<sub>Looking for my other skills, like the share buyback analyzer and the Threads post coach? They're in [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills).</sub>

## 📄 License

[MIT](LICENSE) © 2026 Nick Huang. Third-party tools keep their own licenses: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) and others.

<div align="center">

If cutmatic saves you an evening of editing, a ⭐ helps other creators find it.

</div>
