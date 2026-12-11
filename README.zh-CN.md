<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# 你当导演，Agent 来剪。

把一整个文件夹的原始素材，剪成一部完整的 vlog。<br>
你的编程 Agent 负责挑镜头、剪故事、配乐和混音。<br>
每一步都由你开口确认。

<img src="assets/demo/making-of.gif" alt="一部真实 vlog 的制作过程：187 段原始素材、对 Agent 提的一个需求、对粗剪的一条修改意见，最后是带 3D 路线图和地点卡的成片" width="100%">

**187 段素材 → 一部 12 分钟的 4K 成片。全程没打开剪辑软件。**

<a href="https://youtu.be/_uz3DvLbr9I"><img src="assets/demo/watch-the-film.jpg" alt="观看成片：台北大纵走第三段" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/_uz3DvLbr9I">看看它剪出来的成片</a>（12:08，4K）</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-全部-21-个视频技能)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

## 🚀 快速开始

你需要 [uv](https://docs.astral.sh/uv/) 和 [ffmpeg](https://ffmpeg.org/)（macOS 上：`brew install uv ffmpeg-full`）。然后任选一种方式安装技能：

**用 `npx skills`**（Claude Code、Cursor、Codex 等 Agent）：

```bash
npx skills add nickhuangcyh/cutmatic
```

**或者作为 Claude Code plugin 安装：**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@nickhuangcyh-skills
```

<details>
<summary>更多 <code>npx skills</code> 选项</summary>

```bash
npx skills add nickhuangcyh/cutmatic --list              # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director  # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g   # install globally for Claude Code
```

交互式选择界面会按分类分组显示：Media、Finance 和 Social。

</details>

在素材文件夹里打开你的 Agent，告诉它这是一部什么样的片子：

> *“把这个文件夹剪成 vlog。这是一次一日徒步，时长控制在 10 到 15 分钟，开头放一段简短的预告。GPX 文件就在文件夹里。”*

Agent 会读完每一段素材，把你说的话转录成文字，再看过每一个镜头。然后它会带着故事大纲回来找你。你说 OK 之前，什么都不会剪。

## 🥾 我为什么做这个

我喜欢徒步，一路都用口袋相机拍下来。拍一趟只要一天，剪却要花好几个晚上，结果素材越积越多。

我不想要一个按它自己的方式*替*我做视频的 App。我想要的是一个能听我指挥的剪辑师：把素材全部看一遍，剪出第一版，然后像真人一样听取修改意见。所以我用 Agent Skills 做了一个。上面那部片就是成果。每一条修改意见我都是用大白话的中文说的，从头到尾没打开过剪辑软件。

## 🎬 工作原理

Agent 负责干活，你在四个关卡拍板。

1. **Agent 把素材全部看一遍。** 它会读取每段素材（时长、旋转、GPS、Rec.709 / HLG / D-Log M），找出剪辑点，为清晰度和抖动打分，把每个字连同时间戳转录出来，并描述每个镜头。
2. **关卡 1 · 大纲。** 你会拿到故事：场景、预告、配乐方案，以及剪辑是跟着你的讲话走还是跟着画面走。动刀之前都可以改。
   > *“厕所、贩卖机、生态池岔路也放回来。”*
3. **关卡 2 · 粗剪。** 快速出一版粗剪，画面上烧录了场景和镜头编号，想指哪里都行。提意见、再改，直到满意为止。这部片改了 7 轮。
   > *“c002 DJI_0965 水牛洗澡背景有个路人咳痰声，请剪这段没有咳痰声的。”*<br>
   > *“c096 声音有点小，然后后面‘在这边躲雨’被截掉了，要完整。”*
4. **关卡 3 · 字幕。** `review.md` 里每条字幕一行。哪个字都能改，比如 Whisper 不可能认识的地名。你的修改绑定在说出口的那个词上，重新剪辑也不会丢。
5. **关卡 4 · 成片。** 带配乐、混音、地点卡和字幕的 1080p 预览。
   > *“背景音乐好像有点大声。”*
6. **完成。** Agent 渲染 4K 成片并做检查（响度、峰值、黑场或冻结画面、字幕阅读速度）。它可以把剪辑导出到你的剪辑软件；如果需要，还能写好 YouTube 标题、说明、章节、缩略图和翻译字幕。

以上都是剪这部片时我实际说的话，原文照录（转为简体）。

## ✨ 你能得到什么

- **讲一个故事，而不是堆一段集锦。** 剪辑点落在词与词之间。语气词、口吃和重说都会去掉（保留最后一遍）。B-roll 盖在讲话上，开头还有一段预告。
- **给每一类观众的字幕。** 根据原始的词级时间戳生成单行 SRT 字幕，翻译时按每种语言设定行长和阅读速度。
- **合拍的配乐。** 从你自己的曲库里选曲，按节奏、段落和真正的结尾来匹配。也可以用 ACE-Step 1.5 在你的 Mac 上生成纯音乐，无需署名。
- **经得起检验的声音。** 轻度人声清理，讲话时音乐压低 18 dB，响度按 YouTube 标准调到 −14 LUFS，每次渲染都实际测量。
- **用你的 GPX 做地图和地点卡。** 每段行程都有 3D 地形路线动画，地点卡显示真实的海拔和距离。
- **你的片子，你的剪辑软件。** 把帧级精确、带独立分轨的工程导出到 DaVinci Resolve、Final Cut Pro、Premiere Pro 或剪映（CapCut）。愿意的话，可以在那里收尾。

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Agent 描述过的镜头联系表" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="烧录了场景、镜头编号和时间码的粗剪画面" width="100%"> |
| Agent 会看过每一个镜头 | 粗剪：按编号指出任何镜头 |
| <img src="assets/demo/route-map.jpg" alt="根据 GPX 轨迹生成的 3D 地形路线动画" width="100%"> | <img src="assets/demo/place-card.jpg" alt="显示山顶名称和海拔的地点卡" width="100%"> |
| 用你的 GPX 生成的 3D 路线图 | 带真实海拔的地点卡 |

## 🔒 本地、免费优先

转录（Apple Silicon 上的 Whisper）、音乐生成（ACE-Step 1.5，MIT）、ffmpeg、OpenCV 和 librosa 全部在你的电脑上运行。没有订阅，没有点数，也没有水印。视频文件都在本地处理。你的 Agent 所用的模型只会看到转录文本和小尺寸的联系表，不会看到视频文件。云服务（Groq 或 OpenAI 转录、YouTube API）都是可选的。

## 📚 全部 21 个视频技能

每个技能都可以单独使用，彼此通过 `.edit/` 文件夹里的纯 JSON 文件共享数据，所以你可以只用一个、用几个，或者全部都用。

<details>
<summary><b>展开完整目录</b></summary>

| 阶段 | 技能 | 功能 |
| --- | --- | --- |
| 理解 | [`video-ingest`](skills/media/video-ingest) | 读取每个片段的时长、帧率、旋转、时间、GPS 和相机信息；识别 Rec.709 / HLG / D-Log M；生成 720p proxy |
| | [`video-scenes`](skills/media/video-scenes) | 找出剪辑点，拆分长镜头，输出关键帧和带标签的联系表 |
| | [`video-quality`](skills/media/video-quality) | 为清晰度、抖动、曝光和人脸打分；标出不可用的镜头，以及长镜头中最好的一段 |
| | [`video-transcribe`](skills/media/video-transcribe) | 使用本地 Whisper（mlx / faster-whisper）或 Groq 生成词级时间戳转录；支持术语表提示；标记语气词、口吃和重说 |
| | [`video-describe`](skills/media/video-describe) | Agent 会看过每个候选镜头，记录主体、地点、动作、氛围、景别和精彩度评分；数小时的素材可用并行子 Agent 处理 |
| | [`music-library`](skills/media/music-library) | 分析你自己的音乐文件夹：BPM、小节、段落、响度、在人声下的适配度、真正的结尾和无缝循环；为每个配乐段落匹配曲目并生成署名信息 |
| 创作 | [`vlog-director`](skills/media/vlog-director) | 剪辑师：大纲、帧级精确的时间线（在词与词之间剪切、去除语气词、讲话上盖 B-roll、预告）、按修改意见改到画面锁定、四个关卡 |
| | [`video-captions`](skills/media/video-captions) | 根据锁定的剪辑生成单行字幕，在词边界处换行，你的修改在重新剪辑后依然保留；输出 SRT |
| | [`music-generate`](skills/media/music-generate) | 当曲库里没有合适的曲子时，用 ACE-Step 1.5（MIT）在本地生成纯音乐；无需署名 |
| | [`audio-master`](skills/media/audio-master) | 轻度人声清理，讲话时音乐压低 18 dB，环境声保持在低音量，达到 YouTube 响度 −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | 动画地点卡（名称加上来自 GPX 的海拔或距离），通过 HyperFrames 渲染为带透明通道的素材 |
| | [`video-route-map`](skills/media/video-route-map) | 根据 GPX 生成 3D 地形路线动画，每段行程一个，另有一个总览，并带有实时的距离和海拔计数器 |
| 交付 | [`video-render`](skills/media/video-render) | 粗剪、1080p 预览或全分辨率成片；只重新渲染有改动的片段 |
| | [`video-qc`](skills/media/video-qc) | 技术验收：响度、真峰值、削波、黑场或冻结画面、时长、字幕长度和阅读速度；不会修改任何内容 |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`、Final Cut Pro `.fcpxml`、Premiere Pro `.xml`，附带分轨、J/L cut、标记和 SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *实验性：* 写入一份全新的剪映（CapCut）桌面版草稿，绝不会动你自己的草稿 |
| 发布 | [`youtube-metadata`](skills/media/youtube-metadata) | 根据成片生成标题候选、带章节和署名的说明、标签、分类和设置；检查 YouTube 的限制，等你确认 |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 从成片最强的真实画面做 1–3 张缩略图，大字与标题互补，并在手机和侧栏尺寸下检查可读性 |
| | [`video-localize`](skills/media/video-localize) | 根据视频内容和你的观众建议语言，再翻译字幕、标题、说明和缩略图文字 |
| | [`youtube-publish`](skills/media/youtube-publish) | 把确认过的元数据、多语言、缩略图、字幕和播放列表写到你的 YouTube 视频上；先列出每个 API 调用及其配额 |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 把观众留存的每个下滑点对回场景、片段和台词；为下一支视频积累经验 |

</details>

## 🧰 仓库里还有

| 技能 | 功能 |
| --- | --- |
| [`buyback-analyzer`](https://github.com/nickhuangcyh/skills/tree/main/skills/finance/buyback-analyzer) | 扫描 SEC EDGAR 上新的美股回购，估算规模，判断公司是否真的会买、估值看起来是否便宜，并对短期事件和长期价值打分。*仅供研究，不构成投资建议。* |
| [`threads-post-coach`](https://github.com/nickhuangcyh/skills/tree/main/skills/social/threads-post-coach) | 根据 Meta 官方对 Threads 推荐机制的说明，诊断、改写和起草 Threads 帖子与回复。绝不替你编造经历。 |

安装方式相同：`npx skills add nickhuangcyh/skills --skill buyback-analyzer`，或者作为 Claude Code 的 `finance-skills` / `social-skills` plugin 安装。

## 🛠️ 环境要求

| 用途 | 需要安装 |
| --- | --- |
| 所有带脚本的技能 | [uv](https://docs.astral.sh/uv/)（脚本遵循 PEP 723，自带依赖） |
| 视频技能 | [ffmpeg](https://ffmpeg.org/)。macOS 上请用 `brew install ffmpeg-full`，以支持字幕烧录、时间码和 HDR 滤镜 |
| 地点卡 | Node.js ≥ 22.19（HyperFrames 通过 `npx` 运行） |
| 路线图 | 支持离屏 OpenGL 3.3 的 GPU（任何 Apple Silicon Mac 都可以） |
| 音乐生成 | Apple Silicon 或 NVIDIA GPU，ACE-Step 1.5 约需 13 GB 磁盘空间 |

每个技能都带有 `scripts/check_setup.py`，会明确告诉你缺了什么。视频技能以 16 GB 内存的 Apple Silicon 作为调优基准。

## ❓ 常见问题

**支持哪些 Agent？** 这些技能是用 Claude Code 开发和测试的，上面那部片就是它剪的。技能遵循开放的 [Agent Skills](https://github.com/vercel-labs/skills) 格式，所以 Cursor、Codex 等支持该格式的 Agent 也能加载。

**只能剪徒步视频吗？** 不是。只要是对着镜头说话或展示某个地方的素材都可以：旅行、vlog、实地导览。GPX 地图和地点卡是可选的附加功能。

**我的素材会被上传吗？** 不会。繁重的处理都在本地运行。你的 Agent 所用的模型只看得到转录文本和小尺寸的联系表，看不到你的视频文件。

**必须用 Mac 吗？** 视频技能是针对 Apple Silicon 调优的。大多数脚本在能运行 uv 和 ffmpeg 的地方都能跑（CI 跑在 Linux 上）。路线图需要 OpenGL 3.3，音乐生成需要 Apple Silicon 或 NVIDIA GPU。

**剩下的剪辑能自己来吗？** 可以。随时都能导出到 DaVinci Resolve、Final Cut Pro、Premiere Pro 或剪映（CapCut），在那里接着剪。

## 💬 社区

- 🎬 **用它剪了片子？** 欢迎在 [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions) 分享，我很想看看。
- ▶️ 更多视频在 [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 幕后花絮在 [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

欢迎贡献。仓库结构和添加技能的方法见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 📄 许可证

[MIT](LICENSE) © 2026 Nick Huang。第三方工具沿用各自的许可证：ffmpeg、Whisper、ACE-Step 1.5（MIT）、HyperFrames（Apache-2.0）等。

<div align="center">

如果这些技能帮你省下了一晚上的剪辑时间，点个 ⭐ 能让更多创作者发现它们。

</div>
