<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills：说出你想要的，Agent 帮你剪 vlog、混音、做调研" width="100%">

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-技能目录)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **一句话，把一整个素材文件夹变成成片 vlog。**
> 这是一组开源的 [Agent Skills](https://github.com/vercel-labs/skills)，让你的编程 Agent 帮你挑镜头、剪故事、写字幕、配乐混音、渲染成片，再把工程交给你的剪辑师。另外还有投资研究类的技能。

```text
你：    把这个文件夹剪成 vlog。这是两天的徒步，开头放一段简短的预告。
Agent： 大纲 → 粗剪 → 字幕 → 成片，每一步都会停下来等你确认
```

## ✨ 为什么选这个仓库

- **🎬 完整的剪辑流程，不是玩具。** 21 个媒体技能覆盖从导入到交付的全部环节：镜头检测、质量评分、转录、画面描述、故事大纲、帧级精确的时间线、字幕、配乐、混音、动态图形、3D 路线图、技术 QC 和导出。另有可选的发布环节：YouTube 信息、缩略图、多语言、上传和数据分析。
- **🧑‍⚖️ 导演始终是你。** Agent 会在四个审核关卡停下来。你用说话来修改剪辑（“去掉第二个山顶镜头，保留我笑的那一段”）。镜头编号和时间码会直接烧录进粗剪，方便你指出任何一处。
- **🔒 本地、免费优先。** Apple Silicon 上的 Whisper（mlx）、ACE-Step 1.5（MIT）音乐生成、ffmpeg、OpenCV 和 librosa 全部在你的 Mac 上运行。云端 API 只是可选项。
- **📏 用测量代替猜测。** `video-qc` 会检查每一次渲染：−14 LUFS 响度、真峰值、削波、意外的黑场或冻结画面、时长，以及字幕长度和阅读速度。它会指出哪个镜头有问题、该由哪个技能来修。
- **🎞️ 无缝交给专业剪辑软件。** 可导出到 DaVinci Resolve（`.otio`）、Final Cut Pro（`.fcpxml`）、Premiere Pro（FCP7 `.xml`），或导出为剪映（CapCut）桌面版草稿。全程保持帧级精确，并附带独立分轨，方便你重新混音。
- **🧩 技能小而精，契约清晰。** 技能之间从不互相调用，只通过 `.edit/` 工作区里的 JSON 文件交换数据，并有公开的 [schemas](shared/schemas)。你可以单独使用某一个技能，也可以换成自己的实现。

## 🚀 快速开始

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

交互式选择界面会按分类分组显示（Finance Skills、Media Skills、Social Skills）。用 Claude Code 的话，也可以把整个分类作为 plugin 安装：

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

然后在素材文件夹里打开你的 Agent，直接说你想要什么：

- *“把这个文件夹剪成 vlog。这是两天的徒步，控制在 12 分钟左右。”*
- *“帮我转录这些片段，找出我聊到山路的部分。”*
- *“根据这个 GPX，在每一段行程前加一段 3D 路线动画。”*
- *“把这个剪辑导出到 DaVinci Resolve。”*
- *“扫描今天美股的回购公告，告诉我哪些值得跟踪。”*

## 🎬 vlog 是怎么做出来的

```mermaid
flowchart LR
    A[📁 原始素材] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{关卡 1<br/>大纲}}
    G1 --> C[时间线 +<br/>粗剪]
    C --> G2{{关卡 2<br/>画面锁定}}
    G2 --> D[字幕]
    D --> G3{{关卡 3<br/>字幕审核}}
    G3 --> E[配乐 · 混音<br/>地点卡 · 路线图]
    E --> G4{{关卡 4<br/>成片}}
    G4 --> F[🎞️ 4K 成片<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.检查每一次渲染.-> C
    QC -.-> E
    QC -.-> F
```

| 关卡 | 你要审核什么 | 你可以做什么 |
| --- | --- | --- |
| **1 · 大纲** | 故事：场景、顺序、预告、配乐方案，以及剪辑策略（以讲话为主还是以画面为主） | 在开始剪辑之前调整顺序、删除或新增场景 |
| **2 · 粗剪** | 保留原声的快速 proxy 粗剪，并烧录场景编号和时间码 | 用说话提修改意见，反复调整到满意，再锁定画面 |
| **3 · 字幕** | `captions/review.md`，每条字幕一行 | 想改哪个字都行。修改按源词保存，重新剪辑后依然有效 |
| **4 · 成片** | 带配乐、混音、地点卡和字幕的 1080p 预览 | 确认通过后，渲染全分辨率成片并导出 |

转录只会在剪辑*之前*对原始素材跑一次。画面锁定后，再根据这些词级时间戳生成字幕，所以不会重复转录，也不会出现错位。

## 📚 技能目录

### 🎬 媒体：自动化视频剪辑 · [`skills/media`](skills/media)

| 阶段 | 技能 | 功能 |
| --- | --- | --- |
| 理解 | [`video-ingest`](skills/media/video-ingest) | 读取每个片段的时长、帧率、旋转、时间、GPS 和相机信息；识别 Rec.709 / HLG / D-Log M；生成 720p proxy |
| | [`video-scenes`](skills/media/video-scenes) | 找出剪辑点，拆分长镜头，输出关键帧和带标签的联系表 |
| | [`video-quality`](skills/media/video-quality) | 为清晰度、抖动、曝光和人脸打分；标出不可用的镜头，以及长镜头中最好的一段 |
| | [`video-transcribe`](skills/media/video-transcribe) | 使用本地 Whisper（mlx / faster-whisper）或 Groq 生成词级时间戳转录；支持术语表提示；标记语气词、口吃和重说 |
| | [`video-describe`](skills/media/video-describe) | Agent 会看过每个候选镜头，记录主体、地点、动作、氛围、景别和精彩度评分；数小时的素材可用并行子 Agent 处理 |
| | [`music-library`](skills/media/music-library) | 分析你自己的音乐文件夹：BPM、小节、段落、响度、在人声下的适配度、真正的结尾和无缝循环；为每个配乐段落匹配曲目并生成版权署名 |
| 创作 | [`vlog-director`](skills/media/vlog-director) | 剪辑师：大纲、帧级精确的时间线（在词与词之间剪切、去除语气词、讲话上盖 B-roll、预告）、修改意见直到画面锁定、四个关卡 |
| | [`video-captions`](skills/media/video-captions) | 根据锁定的剪辑生成单行字幕，在词边界处换行，你的修改在重新剪辑后依然保留；输出 SRT |
| | [`music-generate`](skills/media/music-generate) | 当曲库里没有合适的曲子时，用 ACE-Step 1.5（MIT）在本地生成纯音乐；无需署名 |
| | [`audio-master`](skills/media/audio-master) | 轻度人声降噪整理，人声出现时音乐压低 18 dB，保留低音量环境声，达到 YouTube 响度 −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | 动画地点卡（名称加上来自 GPX 的海拔或距离），通过 HyperFrames 渲染为带透明通道的素材 |
| | [`video-route-map`](skills/media/video-route-map) | 根据 GPX 生成 3D 地形路线动画，每段行程一个，另有一个总览，并带有实时的距离和海拔计数器 |
| 交付 | [`video-render`](skills/media/video-render) | 粗剪、1080p 预览或全分辨率成片；只重新渲染有改动的片段 |
| | [`video-qc`](skills/media/video-qc) | 技术验收：响度、真峰值、削波、黑场或冻结画面、时长、字幕长度和阅读速度；不会修改任何内容 |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`、Final Cut Pro `.fcpxml`、Premiere Pro `.xml`，附带分轨、J/L cut、标记和 SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *实验性：* 写入一份全新的剪映（CapCut）桌面版草稿，绝不会动你自己的草稿 |
| 发布 | [`youtube-metadata`](skills/media/youtube-metadata) | 根据成片生成标题候选、带章节和配乐出处的说明、标签、分类和设置；先问清楚想被谁找到，检查 YouTube 的限制，等你确认 |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 从成片最强的真实画面做 1–3 张吸引点击的缩略图：大字与标题互补，在手机和侧栏尺寸下检查可读性；可选抠图或 AI 润色 |
| | [`video-localize`](skills/media/video-localize) | 根据影片和观众建议语言，再翻译字幕（按语言检查每行长度和阅读速度）、标题、说明和缩略图文字 |
| | [`youtube-publish`](skills/media/youtube-publish) | 通过 Data API 把确认过的信息、多语言、缩略图、字幕轨和播放列表写到你的 YouTube 视频上；先列出每个调用和配额，只发送有变动的部分 |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 读取 YouTube 数据分析（留存、流量来源、搜索词、国家、点击率），把每个留存下滑点对回场次、片段和台词；写出报告，并为下一支视频积累经验 |

### 📈 金融：投资研究 · [`skills/finance`](skills/finance)

| 技能 | 功能 |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | 扫描 SEC EDGAR 上新的美股回购（授权、ASR、要约收购），估算规模，判断公司是否真的会买、估值是否便宜，并对短期事件和长期价值分别打分，同时给出入场和离场条件 |

> ⚠️ 金融类技能仅供研究和学习使用，其产出的任何内容都不构成投资建议。

### 💬 社交：社交平台写作 · [`skills/social`](skills/social)

| 技能 | 功能 |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | 根据 Meta 官方对 Threads 推荐机制的说明，诊断并改写帖子、从想法引导出草稿、写出能推动对话的回复：自己的观点、具体胜过宽泛、一个合适的话题标签；不替你编造经历 |

### 💻 开发 · [`skills/development`](skills/development)

即将推出：代码审查、重构、测试和 Git 工作流相关技能。

## 🛠️ 环境要求

| 用途 | 需要安装 |
| --- | --- |
| 所有带脚本的技能 | [uv](https://docs.astral.sh/uv/)（脚本遵循 PEP 723，自带依赖） |
| 媒体技能 | [ffmpeg](https://ffmpeg.org/)。macOS 上请用 `brew install ffmpeg-full`，以支持字幕烧录、时间码和 HDR 滤镜 |
| 地点卡 | Node.js ≥ 22.19（HyperFrames 通过 `npx` 运行） |
| 路线图 | 支持离屏 OpenGL 3.3 的 GPU（任何 Apple Silicon Mac 都可以） |
| 音乐生成 | Apple Silicon 或 NVIDIA GPU，ACE-Step 1.5 约需 13 GB 磁盘空间 |

每个技能都带有 `scripts/check_setup.py`，会明确告诉你缺了什么。媒体技能以 16 GB 内存的 Apple Silicon 作为调优基准。

## 🗂️ 仓库结构

```text
skills/
├── .claude-plugin/         marketplace.json：每个分类一个 plugin，即 npx skills 的分组
├── skills/                 ← npx skills 从这里扫描：skills/<category>/<skill>/SKILL.md
│   ├── media/              21 个视频剪辑技能
│   ├── finance/            投资研究
│   ├── social/             社交平台写作
│   └── development/        即将推出
├── shared/
│   ├── py/editkit/         共用的 Python 代码（路径、时间线运算、ffmpeg、锁……）
│   └── schemas/            .edit/ 工作区中每个文件的 JSON schema
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  使用合成素材夹具的 pytest 测试
```

每个技能文件夹都可以独立使用：`SKILL.md`、`scripts/`、`references/`、`assets/`，外加由 `tools/sync_shared.py` 生成的 `shared/` 副本。CI 会检查这些副本是否一致。

## 🤝 添加一个技能

1. 创建 `skills/<category>/<skill-name>/`，名称只能用小写字母、数字和连字符。名称在所有分类中必须唯一。
2. 添加带 YAML frontmatter 的 `SKILL.md`。`name` 必须与文件夹名一致。`description` 应说明这个技能做什么、什么时候该用，因为 Agent 就是靠它来决定是否加载该技能。

   ```markdown
   ---
   name: code-review
   description: 说明这个技能做什么，以及 Agent 应该在哪些情况下使用它。
   ---

   # Code Review

   给 Agent 的指令……
   ```

3. 把它加进所在分类的 `README.md`。
4. 在 `.claude-plugin/marketplace.json` 的 `<category>-skills` plugin 下加上它的路径（新分类就新增一个 plugin）。这个 plugin 就是它在 `npx skills add` 里的分组；漏加的 skill 会被归到“Other”，`tests/test_repo.py` 也会失败。
5. 在本地检查：

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 许可证

[MIT](LICENSE) © 2026 Nick Huang。第三方工具沿用各自的许可证：ffmpeg、Whisper、ACE-Step 1.5（MIT）、HyperFrames（Apache-2.0）等。

<div align="center">

如果这些技能帮你省下了一晚上的剪辑时间，点个 ⭐ 能让更多人发现它们。

</div>
