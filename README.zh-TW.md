<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills：說一句話，agent 幫你剪 vlog、混音、做研究" width="100%">

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-skill-清單)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **說一句話，就把一整個資料夾的原始素材剪成完整的 vlog。**
> 這是一套開源的 [Agent Skills](https://github.com/vercel-labs/skills)，讓你的 coding agent 幫你選鏡頭、剪故事、上字幕、配樂混音、輸出成片，再把專案交給你的剪輯軟體。另外也有投資研究用的 skills。

```text
你：    幫我把這個資料夾剪成 vlog，這是兩天的登山行程，開頭放一段精彩預告
Agent： 大綱 → 粗剪 → 字幕 → 成片，每一步都會停下來等你確認
```

## ✨ 為什麼用這個 repo

- **🎬 完整的剪輯流程。** 21 個 media skills 從素材建檔做到交付：鏡頭切分、品質評分、語音轉逐字稿、畫面描述、故事大綱、精確到幀的時間軸、字幕、配樂、混音、動態字卡、3D 路線動畫、技術驗收與匯出。另有選用的發佈步驟：YouTube 資訊、縮圖、多國語言、上傳與數據檢討。
- **🧑‍⚖️ 你永遠是導演。** agent 會在 4 個審核關卡停下來等你。想改剪輯，用說的就好（「拿掉第二個山頂鏡頭，留下我在笑的那段」）。粗剪畫面燒上了場次編號與時間碼，要指哪裡都很方便。
- **🔒 本機、免費優先。** Whisper（Apple Silicon 用 mlx）、ACE-Step 1.5 生成配樂（MIT）、ffmpeg、OpenCV、librosa 全部在你的 Mac 上跑。雲端 API 只是選項。
- **📏 用量測的，不用猜。** 每次渲染後，`video-qc` 都會檢查：響度 −14 LUFS、true peak、破音、意外的黑畫面或凍結畫面、時長，以及字幕長度與閱讀速度。發現問題時，會指出是哪個鏡頭、該由哪個 skill 修正。
- **🎞️ 交給真正的剪輯軟體。** 可以匯出成 DaVinci Resolve（`.otio`）、Final Cut Pro（`.fcpxml`）、Premiere Pro（FCP7 `.xml`）的專案，或 CapCut 桌面版草稿。全部精確到幀，聲音分軌保留，可以重新混音。
- **🧩 小而專一的 skills，介面清楚。** skill 之間互不呼叫，只透過 `.edit/` 工作區交換 JSON 檔案，格式都有公開的 [schema](shared/schemas)。可以單獨用其中一個，也可以換成你自己的版本。

## 🚀 快速開始

```bash
# 列出此 repo 中所有可用的 skills（不安裝）
npx skills add nickhuangcyh/skills --list

# 互動式選擇要安裝的 skills
npx skills add nickhuangcyh/skills

# 只安裝指定的 skill
npx skills add nickhuangcyh/skills --skill vlog-director

# 安裝到 Claude Code（全域）
npx skills add nickhuangcyh/skills --skill vlog-director -a claude-code -g
```

互動式選單會依分類分組顯示（Finance Skills、Media Skills、Social Skills）。用 Claude Code 的話，也可以把整個分類當成 plugin 安裝：

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

接著在素材資料夾裡打開你的 agent，直接說出你要什麼：

- *「幫我把這個資料夾剪成 vlog，兩天的登山行程，長度大約 12 分鐘。」*
- *「幫我轉逐字稿，找出我在講步道狀況的片段。」*
- *「用這個 GPX，在每一段出發前放 3D 路線動畫。」*
- *「把剪好的時間軸匯出到 DaVinci Resolve。」*
- *「掃一下今天的美股庫藏股公告，告訴我哪些值得追蹤。」*

## 🎬 一支 vlog 是怎麼剪出來的

```mermaid
flowchart LR
    A[📁 原始素材] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{關卡 1<br/>大綱}}
    G1 --> C[時間軸 +<br/>粗剪]
    C --> G2{{關卡 2<br/>定剪}}
    G2 --> D[字幕]
    D --> G3{{關卡 3<br/>字幕校對}}
    G3 --> E[配樂 · 混音<br/>地點卡 · 路線動畫]
    E --> G4{{關卡 4<br/>成片}}
    G4 --> F[🎞️ 4K 成片<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.每次渲染都檢查.-> C
    QC -.-> E
    QC -.-> F
```

| 關卡 | 你要看什麼 | 你可以做什麼 |
| --- | --- | --- |
| **1 · 大綱** | 故事結構：場次、順序、開場預告、配樂規劃，以及剪輯策略（以講話為主或以畫面為主） | 在開剪之前調整順序、刪掉或加入場次 |
| **2 · 粗剪** | 用 proxy 與原音快速輸出的粗剪，畫面燒上場次編號與時間碼 | 用說的給修改意見，反覆修到滿意後定剪 |
| **3 · 字幕** | `captions/review.md`，一行一句字幕 | 直接改任何字。修正會跟著原始素材的字走，重剪也不會遺失 |
| **4 · 成片** | 有配樂、混音、地點卡與字幕的 1080p 預覽 | 確認後輸出原解析度成片並匯出 |

語音轉文字只在剪輯**之前**、對原始素材跑一次。定剪後，字幕直接從這些字級時間軸映射過去，不用轉第二次，時間也不會跑掉。

## 📚 Skill 清單

### 🎬 Media：剪輯自動化 · [`skills/media`](skills/media)

| 階段 | Skill | 做什麼 |
| --- | --- | --- |
| 理解素材 | [`video-ingest`](skills/media/video-ingest) | 讀取每支素材的長度、幀率、旋轉、拍攝時間、GPS 與機型；判讀 Rec.709／HLG／D-Log M；產生 720p proxy |
| | [`video-scenes`](skills/media/video-scenes) | 偵測切點、把長鏡頭切成小段，產生關鍵幀與有標籤的縮圖總覽 |
| | [`video-quality`](skills/media/video-quality) | 替清晰度、晃動、曝光與人臉評分；標出不能用的鏡頭，以及長鏡頭中最好的片段 |
| | [`video-transcribe`](skills/media/video-transcribe) | 用本機 Whisper（mlx／faster-whisper）或 Groq 產生字級時間軸逐字稿；支援專有名詞詞彙表；標記贅詞、口吃與重講 |
| | [`video-describe`](skills/media/video-describe) | 由 agent 看過每個候選鏡頭，記下主體、地點、動作、氣氛、鏡頭類型與精彩度；素材長達數小時也能用 subagent 平行處理 |
| | [`music-library`](skills/media/music-library) | 分析你自己的音樂資料夾：BPM、小節、段落、響度、適不適合墊在講話底下、真正的結尾與可無縫循環的位置；把曲子配到每個配樂段落並產生出處文字 |
| 創作 | [`vlog-director`](skills/media/vlog-director) | 剪輯總監：寫大綱、做精確到幀的時間軸（切在字與字之間、去贅詞、B-roll 蓋在講話上、開場預告），依意見修到定剪，負責 4 個關卡 |
| | [`video-captions`](skills/media/video-captions) | 從定剪產生一行字幕，不在詞中間斷行，你的校對結果重剪也會保留；輸出 SRT |
| | [`music-generate`](skills/media/music-generate) | 音樂庫找不到合適的曲子時，用 ACE-Step 1.5（MIT）在本機生成純音樂；不需標示出處 |
| | [`audio-master`](skills/media/audio-master) | 人聲輕度清理，講話時配樂壓低 18 dB，現場聲音小聲墊底，整支調到 YouTube 響度 −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | 動態地點卡（地名加上從 GPX 帶入的海拔或里程），用 HyperFrames 渲染成帶透明的影片 |
| | [`video-route-map`](skills/media/video-route-map) | 從 GPX 產生 3D 地形路線動畫，每一段一支，外加全程總覽，附即時距離與海拔 |
| 交付 | [`video-render`](skills/media/video-render) | 輸出粗剪、1080p 預覽或原解析度成片；只重算改過的片段 |
| | [`video-qc`](skills/media/video-qc) | 技術驗收：響度、true peak、破音、黑畫面與凍結畫面、時長、字幕長度與閱讀速度；不修改任何東西 |
| | [`video-export-otio`](skills/media/video-export-otio) | 匯出 DaVinci Resolve `.otio`、Final Cut Pro `.fcpxml`、Premiere Pro `.xml`，含聲音分軌、J/L cut、場次標記與 SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *實驗性：* 在 CapCut 桌面版建立一份新草稿，絕不動你自己的草稿 |
| 發佈 | [`youtube-metadata`](skills/media/youtube-metadata) | 從成片產出標題候選、含章節與配樂出處的說明、標籤、類別和設定；先問清楚想被誰找到，檢查 YouTube 的限制，等你確認 |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 從成片最強的真實畫面做 1–3 張吸引點擊的縮圖：大字與標題互補，在手機與側欄尺寸檢查可讀性；可選去背或 AI 加強 |
| | [`video-localize`](skills/media/video-localize) | 依影片和觀眾建議語言，再翻譯字幕（依語言檢查每行長度與閱讀速度）、標題、說明與縮圖文字 |
| | [`youtube-publish`](skills/media/youtube-publish) | 透過 Data API 把核准的資訊、多國語言、縮圖、字幕軌與播放清單寫到你的 YouTube 影片；先列出每個呼叫與配額，只送有變更的部分 |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 讀取 YouTube 數據分析（留存、流量來源、搜尋字詞、國家、點閱率），把每個留存下降點對回場次、clip 與台詞；寫出報告，並把經驗留給下一支片 |

### 📈 Finance：投資研究 · [`skills/finance`](skills/finance)

| Skill | 做什麼 |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | 掃描 SEC EDGAR 的美股庫藏股公告（新授權、ASR、要約收購），計算規模，查核公司是否真的會買、股價是否被低估，替短線事件與中長期價值分別評分，並給出進出場條件 |

> ⚠️ Finance 分類的 skills 僅供研究與學習用途，產出內容不構成任何投資建議。

### 💬 Social：社群貼文 · [`skills/social`](skills/social)

| Skill | 做什麼 |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | 依 Meta 官方說明的 Threads 推薦機制，健檢並改寫貼文、從想法引導出草稿、寫能推進對話的回覆：自己的觀點、具體勝過廣泛、一個合適的主題標籤；不替你編造經驗 |

### 💻 Development · [`skills/development`](skills/development)

即將推出：程式碼審查、重構、測試與 Git 工作流程相關的 skills。

## 🛠️ 環境需求

| 用途 | 需要安裝 |
| --- | --- |
| 所有附腳本的 skill | [uv](https://docs.astral.sh/uv/)（腳本採 PEP 723，會自動帶齊依賴） |
| Media skills | [ffmpeg](https://ffmpeg.org/)。macOS 建議 `brew install ffmpeg-full`，才有字幕燒錄、時間碼與 HDR 轉換需要的濾鏡 |
| 地點卡 | Node.js ≥ 22.19（HyperFrames 透過 `npx` 執行） |
| 路線動畫 | 支援離屏 OpenGL 3.3 的 GPU（任何 Apple Silicon Mac 都可以） |
| 生成配樂 | Apple Silicon 或 NVIDIA GPU，ACE-Step 1.5 約需 13 GB 硬碟空間 |

每個 skill 都有 `scripts/check_setup.py`，會明確告訴你還缺什麼。media skills 以 Apple Silicon、16 GB 記憶體為基準調校。

## 🗂️ 目錄結構

```text
skills/
├── .claude-plugin/         marketplace.json：一個分類一個 plugin，也就是 npx skills 的分組
├── skills/                 ← npx skills 會掃描這裡：skills/<分類>/<skill>/SKILL.md
│   ├── media/              21 個剪輯 skills
│   ├── finance/            投資研究
│   ├── social/             社群貼文寫作
│   └── development/        即將推出
├── shared/
│   ├── py/editkit/         共用 Python（路徑、時間軸換算、ffmpeg、鎖定狀態…）
│   └── schemas/            .edit/ 工作區每個檔案的 JSON schema
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  pytest 測試，使用合成的測試素材
```

每個 skill 資料夾都能獨立運作：`SKILL.md`、`scripts/`、`references/`、`assets/`，以及由 `tools/sync_shared.py` 複製進來的 `shared/`。CI 會檢查這些副本是否一致。

## 🤝 新增 Skill

1. 建立 `skills/<分類>/<skill-name>/`，名稱只用小寫英文、數字與連字號。**跨分類也不可重名**。
2. 新增 `SKILL.md`，開頭要有 YAML frontmatter。`name` 必須與資料夾名稱一致。`description` 要寫清楚「做什麼」與「何時使用」，agent 就是靠它判斷要不要載入這個 skill。

   ```markdown
   ---
   name: code-review
   description: 這個 skill 做什麼、以及在什麼情境下應該被觸發使用。
   ---

   # Code Review

   給 agent 的具體操作指示……
   ```

3. 更新該分類的 `README.md` 清單。
4. 在 `.claude-plugin/marketplace.json` 的 `<分類>-skills` plugin 底下加上它的路徑（新分類就新增一個 plugin）。這個 plugin 就是它在 `npx skills add` 裡的分組；漏加的 skill 會被歸到「Other」，`tests/test_repo.py` 也會失敗。
5. 本機驗證：

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 授權

[MIT](LICENSE) © 2026 Nick Huang。第三方工具沿用各自的授權：ffmpeg、Whisper、ACE-Step 1.5（MIT）、HyperFrames（Apache-2.0）等。

<div align="center">

如果這些 skills 幫你省下一個晚上的剪片時間，給個 ⭐ 能讓更多人找到它們。

</div>
