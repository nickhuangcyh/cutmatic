<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# cutmatic

### 你当导演，Agent 来剪。

把一整个文件夹的原始素材，剪成一部完整的 vlog。<br>
想改哪里就开口说，时间轴会当场改给你看。

<img src="assets/demo/studio-demo-zh-TW.gif" alt="实机录屏：一句话开始，Agent 听完、看完 534 段日本旅行视频，先给故事大纲，初剪在时间线上一天一天长出来；说“这段雪景好美，放久一点”，片段就变长；说“配乐小声一点”，配乐就降低；最后补上字幕、配乐和地点卡" width="100%"><br>
<sub>实机录屏（繁体中文界面），素材是 534 段日本旅行视频。等待时间已快进。</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**534 段素材 → 一部 23 分钟的 4K 日本五日游影片。**<br>
短一点的一部，<a href="https://youtu.be/_uz3DvLbr9I">187 段素材剪成 12 分钟</a>，大约一小时：<br>
Agent 自己干 30 分钟，我提意见 30 分钟。以前手动剪要 6 到 18 小时。

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film-zh-CN.jpg" alt="观看成片：日本北陆，赏枫变赏雪" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">看看它剪出来的成片</a>（23:11，4K）</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-全部-25-个视频技能)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-从这里开始)

</div>

## 🎛️ Studio：自己拖，或者直接说

<img src="assets/demo/studio-zh-TW.jpg" alt="Studio：上方是画面和字幕，下方的时间线有场景、地点卡、字幕、B-roll、人声和配乐" width="100%">

说一句 *“打开 Studio”*，剪辑就会在 Chrome 里打开，马上能播。它只在你的电脑上运行，点导出之前都不用渲染。

- **自己动手。** 把片段拉长、切开、删除、移动、换镜头，直接改字幕和地点卡，把配乐调小声。马上看得到、听得到。
- **直接说。** 选一个片段，跟 Agent 说 *“这段放长到讲完”*。它会在你眼前改同一条时间线，撤销也是共用的。
- **最后导出一次。** 配乐、混音、渲染、质量检查一次跑完，只重做改过的部分。一部 12 分钟的影片，改一个片段后重新导出 1080p 不到 3 分钟，导出时还能继续剪。

## ⏱️ 以前 vs 现在

同一部 [12 分钟的登山片](https://youtu.be/_uz3DvLbr9I)，187 段素材，在 M1 Pro MacBook Pro 上剪。

| 步骤 | 手动剪 | 用 cutmatic |
| --- | --- | --- |
| 看素材 | 每段素材拖一遍，边看边记 | Agent 读取、转录并描述每一个镜头 |
| 粗剪 | 在时间线上耗好几个小时 | Agent 提出故事和剪法，你开口提意见 |
| 音乐和声音 | 找曲子，一段段调音量 | 从你的曲库匹配曲目或直接生成，讲话时音乐自动压低，−14 LUFS |
| 字幕和地点卡 | 一句一句打字、对时间 | 根据词级时间戳生成。地点卡和 3D 路线图用你的 GPX 制作 |
| 调色和导出 | 转换 log 素材、渲染、检查 | HLG 和 D-Log M 自动色调映射，4K 渲染，自动质检 |
| YouTube | 写标题、章节、翻译、上传 | 先起草好等你确认，再一步写到你的视频上 |
| **合计** | **6–18 小时，分 2–4 天** | **约 1 小时，其中一半是 Agent 自己在干活** |

## 🚀 从这里开始

**从没用过编程 Agent？** 你不需要会写代码。只要输入两条命令一次，之后开口说就行。

**1. 准备一个 Agent。** 下面任选一个都可以。每一个都用 cutmatic 实际剪完过一整部片，用的都是各家每月 20 美元的方案：

| Agent | 方案 |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. 安装 cutmatic。** 打开“终端”，粘贴：

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

第一行安装视频工具（需要先装好 [Homebrew](https://brew.sh)）。第二行把技能添加到你的 Agent。

**3. 在素材文件夹里打开 Agent，告诉它这是一部什么样的片子。**

```bash
cd ~/Movies/my-hike
claude        # or: codex, gemini
```

> *“把这个文件夹剪成 vlog。这是一次一日徒步，时长控制在 10 到 15 分钟，开头放一段简短的预告。GPX 文件就在文件夹里。”*

Agent 会读完每一段素材，把你说的话转录成文字，再看过每一个镜头。然后它会带着故事大纲回来找你。你说 OK 之前，什么都不会剪。

<details>
<summary>其他安装方式</summary>

**作为 Claude Code plugin 安装：**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**更多 `npx skills` 选项：**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 我为什么做这个

我喜欢徒步，整条步道都用口袋相机拍下来。拍一趟只要一天，剪却要花掉我 2 到 4 天的晚上，结果素材越积越多。

我不想要一个按它自己的方式*替*我做视频的 App。我想要的是一个能听我指挥的剪辑师：把素材全部看一遍，剪出第一版，然后像真人一样听取修改意见。所以我用 Agent Skills 做了一个。[这部 12 分钟的登山片](https://youtu.be/_uz3DvLbr9I)就是成果之一。每一条修改意见我都是用大白话的中文说的，从头到尾没打开过剪辑软件。

## 🎬 工作原理

就像跟剪辑助理合作。Agent 负责干活，你在四个关卡拍板。

1. **Agent 把素材全部看一遍。** 它会读取每段素材（时长、旋转、GPS、Rec.709 / HLG / D-Log M），找出剪辑点，为清晰度和抖动打分，把每个字连同时间戳转录出来，并描述每个镜头。
2. **关卡 1 · 大纲。** 你会拿到故事：场景、预告、配乐方案，以及剪辑是跟着你的讲话走还是跟着画面走。动刀之前都可以改。
   > *“厕所、贩卖机、生态池岔路也放回来。”*
3. **关卡 2 · 粗剪。** 每个场景、每个镜头都有编号的第一版，想指哪里都行。在 Studio 里马上播放，或者看快速渲染的视频文件。提意见、再改，直到满意为止。登山片改了 7 轮。
   > *“c002 DJI_0965 水牛洗澡背景有个路人咳痰声，请剪这段没有咳痰声的。”*<br>
   > *“c096 声音有点小，然后后面‘在这边躲雨’被截掉了，要完整。”*
4. **关卡 3 · 字幕。** 在 Studio 里点一下字幕就能改，或者改 `review.md`，每条字幕一行。哪个字都能改，比如 Whisper 不可能认识的地名。你的修改绑定在说出口的那个词上，重新剪辑也不会丢。
5. **关卡 4 · 成片。** 带配乐、混音、地点卡和字幕的完整影片，在 Studio 里看，或者看 1080p 预览文件。
   > *“背景音乐好像有点大声。”*
6. **完成。** Agent 渲染 4K 成片并做检查（响度、峰值、黑场或冻结画面、字幕阅读速度）。它可以把剪辑导出到你的剪辑软件，等你发话再发布到 YouTube。

以上都是剪登山片时我实际说的话，原文照录（转为简体）。

## ✨ 你能得到什么

- **开口提意见，想改几轮就改几轮。** 这不是一键生成。你用自己的话说哪里不对，下一版就改好。剪辑点落在词与词之间。语气词、口吃和重说都会去掉（保留最后一遍）。B-roll 盖在讲话上，开头还有一段预告。
- **你的片子，你的剪辑软件。** 随时把帧级精确、带独立分轨的工程导出到 DaVinci Resolve、Final Cut Pro、Premiere Pro 或剪映（CapCut）。愿意的话，可以在那里收尾。
- **在你的电脑上运行，无需额外订阅。** 没有点数，没有水印，不用上传。繁重的处理都在本地完成。
- **整条流程全包，从素材一直到下一部视频。**
  - *给每一类观众的字幕：* 根据原始的词级时间戳生成单行 SRT 字幕，翻译时按每种语言设定行长和阅读速度。
  - *合拍的配乐：* 从你自己的曲库里选曲，按节奏、段落和真正的结尾来匹配。也可以用 ACE-Step 1.5 在你的 Mac 上生成纯音乐，无需署名。
  - *经得起检验的声音：* 轻度人声清理，讲话时音乐压低 18 dB，响度按 YouTube 标准调到 −14 LUFS，每次渲染都实际测量。
  - *用你的 GPX 做地图和地点卡：* 每段行程都有 3D 地形路线动画，地点卡显示真实的海拔和距离。
  - *一步发布：* 你选择的每种语言的标题、说明、章节、缩略图和字幕，经你确认后，通过 YouTube Data API 写到你的 YouTube 视频上。
  - *为下一部积累经验：* 用 YouTube Analytics 的留存、观看时长和观众数据，精确对回观众离开时的场景、片段和台词，并为你的下一部视频给出建议。

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Agent 描述过的镜头联系表" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="烧录了场景、镜头编号和时间码的粗剪画面" width="100%"> |
| Agent 会看过每一个镜头 | 粗剪：按编号指出任何镜头 |
| <img src="assets/demo/route-map.jpg" alt="根据 GPX 轨迹生成的 3D 地形路线动画" width="100%"> | <img src="assets/demo/place-card.jpg" alt="显示山上观景点名称与海拔的地点卡" width="100%"> |
| 用你的 GPX 生成的 3D 路线图<br><sub>Line © OpenStreetMap contributors</sub> | 带真实海拔的地点卡 |

**一个视频，每种语言一张缩略图。** `video-localize` 翻译缩略图文字，`video-thumbnail` 把字画上去，观众看到的是自己语言的标题。

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>另外 6 种语言</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 有什么不同

| | 一键自动剪辑 App | 基于文稿的剪辑软件 | cutmatic |
| --- | --- | --- | --- |
| 谁决定怎么剪 | App 按模板决定 | 你在文稿里逐行决定 | Agent 提方案，你在四个关卡拍板 |
| 怎么修改 | 重新生成，或者手动修 | 改文字，再到时间线上微调 | 直接说：*“c096 后面被截掉了，要完整。”* 或者在 Studio 里自己拖 |
| 素材去哪里 | 经常要上传到云端 | 看具体软件 | 留在你的电脑上 |
| 费用 | 订阅或点数 | 订阅 | 你可能已经有的 AI 方案，工具本身免费 |
| 换到别处收尾 | 经常被锁在 App 里 | 看具体软件 | Resolve、Final Cut、Premiere 或剪映（CapCut），带分轨 |

## 🔒 本地、免费优先

转录（Apple Silicon 上的 Whisper）、音乐生成（ACE-Step 1.5，MIT）、ffmpeg、OpenCV 和 librosa 全部在你的电脑上运行。没有订阅，没有点数，也没有水印。视频文件都在本地处理。你的 Agent 所用的模型只会看到转录文本和小尺寸的联系表，不会看到视频文件。云服务（Groq 或 OpenAI 转录、YouTube API）都是可选的。

## 📚 全部 25 个视频技能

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
| 创作 | [`vlog-director`](skills/media/vlog-director) | 剪辑师：大纲、帧级精确的时间线（在词与词之间剪切、去除语气词、讲话上盖 B-roll、预告）、按修改意见改到画面锁定、四个关卡；会列出没有剪进去的讲话 |
| | [`video-captions`](skills/media/video-captions) | 根据锁定的剪辑生成单行字幕，在词边界处换行，你的修改在重新剪辑后依然保留；输出 SRT |
| | [`music-generate`](skills/media/music-generate) | 当曲库里没有合适的曲子时，用 ACE-Step 1.5（MIT）在本地生成纯音乐；无需署名 |
| | [`audio-master`](skills/media/audio-master) | 轻度人声清理，讲话时音乐压低 18 dB，环境声保持在低音量，达到 YouTube 响度 −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | 动画地点卡（名称加上来自 GPX 的海拔或距离），通过 HyperFrames 渲染为带透明通道的素材；地点卡会挡住人脸时提醒你 |
| | [`video-route-map`](skills/media/video-route-map) | 根据 GPX 生成 3D 地形路线动画，每段行程一个，另有一个总览，并带有实时的距离和海拔计数器；GPX 有噪声时可以先做平滑 |
| | [`video-redact`](skills/media/video-redact) | 给选定片段里的人脸打马赛克（车牌、名牌可手动框选）；追踪人脸、先给你看确认图，之后整个流程都用打码后的副本 |
| | [`video-studio`](skills/media/video-studio) | 无需导出就能在浏览器里播放剪辑，并直接修改：拖动片段、改字幕、调低配乐、换镜头。AI 改的是同一条时间线，撤销也共用；满意了再导出一次。只在你的电脑上运行（Chrome） |
| 交付 | [`video-render`](skills/media/video-render) | 粗剪、1080p 预览或全分辨率成片；只重新渲染有改动的片段 |
| | [`video-qc`](skills/media/video-qc) | 技术验收：响度、真峰值、削波、黑场或冻结画面、时长、字幕长度和阅读速度；不会修改任何内容；也能把影片任意一段做成缩略图总览 |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`、Final Cut Pro `.fcpxml`、Premiere Pro `.xml`，附带分轨、J/L cut、标记和 SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *实验性：* 写入一份全新的剪映（CapCut）桌面版草稿，绝不会动你自己的草稿 |
| 发布 | [`youtube-metadata`](skills/media/youtube-metadata) | 根据成片生成标题候选、带章节和署名的说明、标签、分类和设置；检查 YouTube 的限制，等你确认 |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 从成片最强的真实画面做 1–3 张缩略图，大字与标题互补，并在手机和侧栏尺寸下检查可读性；列出你最清晰的画面，让你挑选用哪张脸 |
| | [`video-localize`](skills/media/video-localize) | 根据视频内容和你的观众建议语言，再翻译字幕、标题、说明和缩略图文字 |
| | [`video-shorts`](skills/media/video-shorts) | 从成片剪出 2–3 支竖屏 Shorts / Reels：每支一个钩子，人物 4:3、大景 16:9 的框内画面，烧录标题与字幕，片尾一句引导去看完整版，附封面与 Instagram 版本 |
| | [`youtube-publish`](skills/media/youtube-publish) | 把确认过的元数据、多语言、缩略图、字幕和播放列表写到你的 YouTube 视频上；先列出每个 API 调用及其配额；也能更新 Shorts 信息并排程发布 |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 把观众留存的每个下滑点对回场景、片段和台词；为下一支视频积累经验 |
| | [`vlog-retro`](skills/media/vlog-retro) | 回顾剪辑过程（你的修改、报错、手动完成的步骤），把经验留下来：频道与系列设置留给下一集，并改进 skills |

</details>

## 🛠️ 环境要求

| 用途 | 需要安装 |
| --- | --- |
| 跟剪辑师对话 | 一个 Agent：Claude Code、Codex 或 Gemini CLI，搭配每月 20 美元或更高的方案 |
| 所有带脚本的技能 | [uv](https://docs.astral.sh/uv/)（脚本遵循 PEP 723，自带依赖） |
| 视频技能 | [ffmpeg](https://ffmpeg.org/)。macOS 上请用 `brew install ffmpeg-full`，以支持字幕烧录、时间码和 HDR 滤镜 |
| 地点卡 | Node.js ≥ 22.19（HyperFrames 通过 `npx` 运行） |
| Studio | [Google Chrome](https://www.google.com/chrome/) |
| 路线图 | 支持离屏 OpenGL 3.3 的 GPU（任何 Apple Silicon Mac 都可以） |
| 音乐生成 | Apple Silicon 或 NVIDIA GPU，ACE-Step 1.5 约需 13 GB 磁盘空间 |

每个技能都带有 `scripts/check_setup.py`，会明确告诉你缺了什么。视频技能以 16 GB 内存的 Apple Silicon 作为调优基准。

## ❓ 常见问题

**需要会写代码吗？** 不需要。安装时粘贴两条命令一次就行。之后用大白话跟 Agent 交流，用你自己的语言。

**要花多少钱？** 你所用 Agent 的每月 20 美元方案（Claude Pro、ChatGPT Plus 或 Google AI Pro），你可能已经有了。其他一切都免费，在你的电脑上运行。

**要花多长时间？** [12 分钟的登山片](https://youtu.be/_uz3DvLbr9I)在 M1 Pro MacBook Pro 上大约用了一小时：Agent 自己干 30 分钟，我审片、提意见 30 分钟。以前手动剪要 6 到 18 小时，分 2 到 4 天。

**支持哪些 Agent？** Claude Code、Codex 和 Gemini CLI 都用它实际剪完过一整部片。技能遵循开放的 [Agent Skills](https://github.com/vercel-labs/skills) 格式，所以其他支持该格式的 Agent 可能也能用。

**只能剪徒步视频吗？** 不是。只要是对着镜头说话或展示某个地方的素材都可以：旅行、vlog、实地导览。GPX 地图和地点卡是可选的附加功能。

**我的素材会被上传吗？** 不会。繁重的处理都在本地运行。你的 Agent 所用的模型只看得到转录文本和小尺寸的联系表，看不到你的视频文件。

**必须用 Mac 吗？** 视频技能是针对 Apple Silicon 调优的。大多数脚本在能运行 uv 和 ffmpeg 的地方都能跑（CI 跑在 Linux 上）。路线图需要 OpenGL 3.3，音乐生成需要 Apple Silicon 或 NVIDIA GPU。

**剩下的剪辑能自己来吗？** 可以。在 Studio 里直接拖拉、修剪、改字幕，或者随时导出到 DaVinci Resolve、Final Cut Pro、Premiere Pro 或剪映（CapCut），在那里接着剪。

## 💬 社区

- 🎬 **用它剪了片子？** 欢迎在 [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions) 分享，我很想看看。
- ▶️ 更多视频在 [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 幕后花絮在 [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

欢迎贡献。仓库结构和添加技能的方法见 [CONTRIBUTING.md](CONTRIBUTING.md)。

<sub>想找我的其他技能，比如股票回购分析器和 Threads 发帖教练？都在 [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills)。</sub>

## 📄 许可证

[MIT](LICENSE) © 2026 Nick Huang。第三方工具沿用各自的许可证：ffmpeg、Whisper、ACE-Step 1.5（MIT）、HyperFrames（Apache-2.0）等。

<div align="center">

如果 cutmatic 帮你省下了一晚上的剪辑时间，点个 ⭐ 能让更多创作者发现它。

</div>
