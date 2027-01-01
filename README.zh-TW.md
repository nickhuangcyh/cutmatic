<div align="center">

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# cutmatic

### 你當導演，Agent 來剪。

把一整個資料夾的原始素材，剪成一支完整的 vlog。<br>
想改哪裡就用說的，時間軸會當場改給你看。

<img src="assets/demo/studio-demo-zh-TW.gif" alt="實機錄影：一句話開始，agent 聽完、看完 534 支日本旅行影片，先給故事大綱，初剪在時間軸上一天一天長出來；說「這段雪景好美，放久一點」，片段就變長；說「配樂小聲一點」，配樂就降低；最後補上字幕、配樂和地點卡" width="100%"><br>
<sub>實機錄影，素材是 534 支日本旅行影片。等待時間已快轉。</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**534 段素材 → 一支 23 分鐘的 4K 日本五日遊影片。**<br>
比較短的一支，<a href="https://youtu.be/_uz3DvLbr9I">187 段素材剪成 12 分鐘</a>，大約一小時：<br>
agent 自己跑 30 分鐘，我給意見 30 分鐘。以前自己剪要 6 到 18 小時。

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film-zh-TW.jpg" alt="觀看成片：日本北陸，賞楓變賞雪" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">看它剪出來的成片</a>（23:11，4K）</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-全部-25-個影片-skill)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-從這裡開始)

</div>

## 🎛️ Studio：自己拖，或用說的

<img src="assets/demo/studio-zh-TW.jpg" alt="Studio：上方是畫面和字幕，下方的時間軸有場次、地點卡、字幕、B-roll、人聲和配樂" width="100%">

說一句 *「打開 Studio」*，剪輯就會在 Chrome 打開，馬上能播。它只在你的電腦上執行，按下輸出前都不用渲染。

- **自己動手。** 把片段拉長、切開、刪除、搬移、換鏡頭，直接改字幕和地點卡，把配樂調小聲。馬上看得到、聽得到。
- **用說的。** 選一個片段，跟 agent 說 *「這段放長到講完」*。它會在你眼前改同一條時間軸，復原也是共用的。
- **最後輸出一次。** 配樂、混音、渲染、品質檢查一次跑完，只重做有改到的部分。一支 12 分鐘的影片，改一個片段後重新輸出 1080p 不到 3 分鐘，輸出時還能繼續剪。

## ⏱️ 以前 vs 現在

同一支 [12 分鐘的登山片](https://youtu.be/_uz3DvLbr9I)，187 段素材，在 M1 Pro MacBook Pro 上剪。

| 步驟 | 自己剪 | 用 cutmatic |
| --- | --- | --- |
| 看素材 | 每段素材拉過一遍、邊看邊記 | agent 讀過、轉逐字稿、描述每一個鏡頭 |
| 粗剪 | 在時間軸上耗好幾個小時 | agent 提出故事和剪法，你用說的給意見 |
| 配樂與音效 | 找曲子、一段段調音量 | 從你的音樂庫配曲或直接生成，講話時配樂自動壓低，−14 LUFS |
| 字幕與地點卡 | 一句一句打字、對時間 | 從字級時間軸產生。地點卡與 3D 路線地圖用你的 GPX 做 |
| 色彩與輸出 | 轉 log 素材、算圖、檢查 | HLG 與 D-Log M 自動 tone-map，輸出 4K，自動品檢 |
| YouTube | 寫標題、章節、翻譯、上傳 | 先擬好給你確認，再一次寫進你的影片 |
| **合計** | **6–18 小時，分 2–4 天** | **約 1 小時，其中一半是 agent 自己在跑** |

## 🚀 從這裡開始

**沒用過 coding agent？** 你不需要會寫程式。只要貼兩行指令一次，之後用講的就好。

**1. 準備一個 agent。** 下面任選一個都可以。每一個都實際用 cutmatic 剪完過一整支片，用的都是各家 20 美元的月費方案：

| Agent | 方案 |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. 安裝 cutmatic。** 打開「終端機」，貼上：

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

第一行安裝影片工具（需要先裝好 [Homebrew](https://brew.sh)），第二行把 skills 加進你的 agent。

**3. 在素材資料夾裡打開 agent，說說這是一支什麼樣的片。**

```bash
cd ~/Movies/my-hike
claude        # 或：codex、gemini
```

> *「把這個資料夾剪成 vlog。這是一趟單日登山，長度控制在 10 到 15 分鐘，開頭放一段短預告。GPX 在資料夾裡。」*

agent 會讀過每一段素材，把你說的話轉成逐字稿，再看過每一個鏡頭。接著它會帶著故事大綱回來找你。你說 OK 之前，什麼都不會剪。

<details>
<summary>其他安裝方式</summary>

**當成 Claude Code plugin 安裝：**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**更多 `npx skills` 選項：**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 我為什麼做這個

我喜歡爬山，整條步道都用口袋相機拍下來。爬一趟山只要一天，剪片卻要花我 2 到 4 天的晚上，結果素材越積越多。

我不想要一個照它自己的方式*幫*我做影片的 app。我想要的是一個能讓我指揮的剪輯師：會把素材全部看過、剪出第一版，然後像人一樣聽意見修改。所以我用 Agent Skills 做了一個。[這支 12 分鐘的登山片](https://youtu.be/_uz3DvLbr9I)就是成果之一。每一則意見我都是用平常講話的中文說的，從頭到尾沒打開過剪輯軟體。

## 🎬 怎麼運作

就像跟剪輯助理合作。agent 負責動手，你在四個關卡做決定。

1. **agent 把素材全部看過。** 它會讀取每段素材（長度、旋轉、GPS、Rec.709 / HLG / D-Log M）、找出切點、替清晰度和晃動評分、把每個字連同時間碼轉成逐字稿，並描述每個鏡頭。
2. **關卡 1 · 大綱。** 你會拿到故事：場次、開場預告、配樂規劃，以及剪輯要跟著你講的話走、還是跟著畫面走。在動刀之前都能改。
   > *「廁所、販賣機、生態池岔路也放回來。」*
3. **關卡 2 · 粗剪。** 每一場、每個鏡頭都有編號的初版，想指哪裡都行。在 Studio 馬上播，或看快速輸出的影片檔。給意見、再修，直到滿意為止。登山片修了 7 輪。
   > *「c002 DJI_0965 水牛洗澡背景有個路人咳痰聲，請剪這段沒有咳痰聲的。」*<br>
   > *「c096 聲音有點小，然後後面『在這邊躲雨』被截掉了，要完整。」*
4. **關卡 3 · 字幕。** 在 Studio 點一下字幕就能改，或改 `review.md`，一行一句。任何字都能改，例如 Whisper 不可能知道的地名。你的修正綁在說出口的那個字上，重剪也不會不見。
5. **關卡 4 · 成片。** 有配樂、混音、地點卡和字幕的完整影片，在 Studio 看，或看 1080p 預覽檔。
   > *「背景音樂好像有點大聲。」*
6. **完成。** agent 輸出 4K 成片並做檢查（響度、峰值、黑畫面或凍結畫面、字幕閱讀速度）。它可以把剪輯匯出到你的剪輯軟體，等你說可以，再發佈到 YouTube。

以上都是剪登山片時我實際講的話，原文照錄。

## ✨ 你會得到什麼

- **用說的給意見，想修幾輪就修幾輪。** 不是一鍵生成。你用自己的話說哪裡不對，下一版就改好。切點落在字與字之間。贅詞、口吃和重講都會拿掉（保留最後一次）。B-roll 蓋在講話上，開頭再放一段預告。
- **你的片，你的剪輯軟體。** 隨時把精確到幀、聲音分軌的專案匯出到 DaVinci Resolve、Final Cut Pro、Premiere Pro 或 CapCut。想的話，最後在那邊收尾。
- **在你的電腦上跑，不用額外訂閱。** 沒有點數、沒有浮水印、不用上傳。吃重的工作都在本機完成。
- **整條產線包辦，從素材一路到下一支片。**
  - *給每一種觀眾的字幕：* 從原始的字級時間軸產生一行 SRT 字幕，翻譯時依各語言設定每行長度與閱讀速度。
  - *合適的配樂：* 從你自己的音樂庫挑曲，依速度、段落和真正的結尾來配。或是用 ACE-Step 1.5 在你的 Mac 上生成純音樂，不需標示出處。
  - *經得起檢驗的聲音：* 人聲輕度清理，講話時配樂壓低 18 dB，響度調到 YouTube 的 −14 LUFS，每次渲染都實際量測。
  - *用你的 GPX 做地圖和地點卡：* 每一段都有 3D 地形路線動畫，地點卡顯示真實的海拔與距離。
  - *一次發佈完成：* 你選的每一種語言的標題、說明、章節、縮圖和字幕，經你核准後，透過 YouTube Data API 寫進你的影片。
  - *為下一支片學習：* 用 YouTube Analytics 的留存率、觀看時間和受眾資料，對回觀眾離開的那一場、那個 clip、那句話，並給出下一支片的建議。

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="agent 描述過的鏡頭縮圖總覽" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="燒上場次、鏡頭編號與時間碼的粗剪畫面" width="100%"> |
| agent 看過每一個鏡頭 | 粗剪：用編號指出任何鏡頭 |
| <img src="assets/demo/route-map.jpg" alt="用 GPX 軌跡做成的 3D 地形路線動畫" width="100%"> | <img src="assets/demo/place-card.jpg" alt="顯示山上觀景點名稱與海拔的地點卡" width="100%"> |
| 用你的 GPX 做的 3D 路線地圖<br><sub>Line © OpenStreetMap contributors</sub> | 標出真實海拔的地點卡 |

**一支影片，每種語言一張縮圖。** `video-localize` 翻譯縮圖文字，`video-thumbnail` 把字畫上去，觀眾看到的是自己語言的標題。

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>另外 6 種語言</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 有什麼不一樣

| | 一鍵自動剪輯 app | 逐字稿剪輯軟體 | cutmatic |
| --- | --- | --- | --- |
| 誰決定怎麼剪 | app 依範本決定 | 你在文字上一行一行決定 | agent 提案，你在四個關卡拍板 |
| 怎麼修改 | 重新生成，或自己手動改 | 改文字，再到時間軸上微調 | 用說的：*「c096 後面被截掉了，要完整。」* 或在 Studio 自己拖 |
| 素材去哪裡 | 常常要上傳到雲端 | 看是哪一套 | 留在你的電腦上 |
| 費用 | 訂閱或點數 | 訂閱 | 你可能已經有的 AI 方案，工具本身免費 |
| 換到別處收尾 | 常常被綁在 app 裡 | 看是哪一套 | Resolve、Final Cut、Premiere 或 CapCut，含聲音分軌 |

## 🔒 本機、免費優先

語音轉文字（Apple Silicon 上的 Whisper）、生成配樂（ACE-Step 1.5，MIT）、ffmpeg、OpenCV 和 librosa 全部在你的電腦上跑。不用訂閱、不用點數，也沒有浮水印。影片檔都在本機處理。你的 agent 背後的模型只會看到逐字稿和小張的縮圖總覽，不會看到影片檔。雲端服務（Groq 或 OpenAI 語音轉文字、YouTube API）都是選用。

## 📚 全部 25 個影片 skill

每個 skill 都能單獨運作，彼此只透過 `.edit/` 資料夾裡的純 JSON 檔案交換資料，所以可以只用一個、用幾個，或全部都用。

<details>
<summary><b>展開完整清單</b></summary>

| 階段 | Skill | 做什麼 |
| --- | --- | --- |
| 理解素材 | [`video-ingest`](skills/media/video-ingest) | 讀取每支素材的長度、幀率、旋轉、拍攝時間、GPS 與機型；判讀 Rec.709 / HLG / D-Log M；產生 720p proxy |
| | [`video-scenes`](skills/media/video-scenes) | 偵測切點、把長鏡頭切成小段，產生關鍵幀與有標籤的縮圖總覽 |
| | [`video-quality`](skills/media/video-quality) | 替清晰度、晃動、曝光與人臉評分；標出不能用的鏡頭，以及長鏡頭中最好的片段 |
| | [`video-transcribe`](skills/media/video-transcribe) | 用本機 Whisper（mlx / faster-whisper）或 Groq 產生字級時間軸逐字稿；支援專有名詞詞彙表；標記贅詞、口吃與重講 |
| | [`video-describe`](skills/media/video-describe) | 由 agent 看過每個候選鏡頭，記下主體、地點、動作、氣氛、鏡頭類型與精彩度；素材長達數小時也能用 subagent 平行處理 |
| | [`music-library`](skills/media/music-library) | 分析你自己的音樂資料夾：BPM、小節、段落、響度、適不適合墊在講話底下、真正的結尾與可無縫循環的位置；把曲子配到每個配樂段落並產生出處文字 |
| 創作 | [`vlog-director`](skills/media/vlog-director) | 剪輯師：寫大綱、做精確到幀的時間軸（切在字與字之間、去贅詞、B-roll 蓋在講話上、開場預告），依意見修到定剪，負責 4 個關卡；會列出沒剪進去的講話 |
| | [`video-captions`](skills/media/video-captions) | 從定剪產生一行字幕，不在詞中間斷行，你的校對結果重剪也會保留；輸出 SRT |
| | [`music-generate`](skills/media/music-generate) | 音樂庫找不到合適的曲子時，用 ACE-Step 1.5（MIT）在本機生成純音樂；不需標示出處 |
| | [`audio-master`](skills/media/audio-master) | 人聲輕度清理，講話時配樂壓低 18 dB，現場聲音小聲墊底，整支調到 YouTube 響度 −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | 動態地點卡（地名加上從 GPX 帶入的海拔或里程），用 HyperFrames 渲染成帶透明的影片；地點卡會擋到臉時提醒你 |
| | [`video-route-map`](skills/media/video-route-map) | 從 GPX 產生 3D 地形路線動畫，每一段一支，外加全程總覽，附即時距離與海拔；GPX 有雜訊時可以先平滑化 |
| | [`video-redact`](skills/media/video-redact) | 幫選定片段裡的人臉打馬賽克（車牌、名牌可手動框選）；追蹤人臉、先給你看確認圖，之後整個流程都用打碼後的副本 |
| | [`video-studio`](skills/media/video-studio) | 不用輸出就能在瀏覽器播放剪輯，並直接修改：拖拉片段、改字幕、調低配樂、換鏡頭。AI 改的是同一條時間軸，復原也共用；滿意了再輸出一次。只在你的電腦上執行（Chrome） |
| 交付 | [`video-render`](skills/media/video-render) | 輸出粗剪、1080p 預覽或原解析度成片；只重算改過的片段 |
| | [`video-qc`](skills/media/video-qc) | 技術驗收：響度、true peak、破音、黑畫面或凍結畫面、時長、字幕長度與閱讀速度；不修改任何東西；也能把影片任一段做成縮圖總覽 |
| | [`video-export-otio`](skills/media/video-export-otio) | 匯出 DaVinci Resolve `.otio`、Final Cut Pro `.fcpxml`、Premiere Pro `.xml`，含聲音分軌、J/L cut、標記與 SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *實驗性：* 在 CapCut 桌面版建立一份新草稿，絕不動你自己的草稿 |
| 發佈 | [`youtube-metadata`](skills/media/youtube-metadata) | 從成片產出標題候選、含章節與出處的說明、標籤、類別和設定；檢查 YouTube 的限制，等你確認 |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 從成片最強的真實畫面做 1–3 張縮圖，大字與標題互補，並在手機與側欄尺寸檢查可讀性；列出你最清楚的畫面，讓你挑要用哪張臉 |
| | [`video-localize`](skills/media/video-localize) | 依影片內容和你的觀眾建議語言，再翻譯字幕、標題、說明與縮圖文字 |
| | [`video-shorts`](skills/media/video-shorts) | 從成片剪出 2–3 支直式 Shorts / Reels：每支一個鉤子，人物 4:3、大景 16:9 的框內畫面，燒上標題與字幕，片尾一句引導去看完整版，附封面與 Instagram 版本 |
| | [`youtube-publish`](skills/media/youtube-publish) | 把核准的資訊、多國語言、縮圖、字幕與播放清單寫到你的 YouTube 影片；先列出每個 API 呼叫與它的配額；也能更新 Shorts 資訊並排程發佈 |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 把每個觀眾留存的下降點對回場次、clip 與台詞；把經驗留給下一支片 |
| | [`vlog-retro`](skills/media/vlog-retro) | 回顧剪輯過程（你的修正、錯誤、手動完成的步驟），把經驗留下來：頻道與系列設定給下一集用，並改進 skills |

</details>

## 🛠️ 環境需求

| 用途 | 需要安裝 |
| --- | --- |
| 跟剪輯師對話 | 一個 agent：Claude Code、Codex 或 Gemini CLI，搭配 20 美元以上的月費方案 |
| 所有附腳本的 skill | [uv](https://docs.astral.sh/uv/)（腳本採 PEP 723，會自動帶齊依賴） |
| 影片 skills | [ffmpeg](https://ffmpeg.org/)。macOS 建議 `brew install ffmpeg-full`，才有字幕燒錄、時間碼與 HDR 需要的濾鏡 |
| 地點卡 | Node.js ≥ 22.19（HyperFrames 透過 `npx` 執行） |
| Studio | [Google Chrome](https://www.google.com/chrome/) |
| 路線地圖 | 支援離屏 OpenGL 3.3 的 GPU（任何 Apple Silicon Mac 都可以） |
| 生成配樂 | Apple Silicon 或 NVIDIA GPU，ACE-Step 1.5 約需 13 GB 硬碟空間 |

每個 skill 都有 `scripts/check_setup.py`，會明確告訴你還缺什麼。影片 skills 以 Apple Silicon、16 GB 記憶體為基準調校。

## ❓ 常見問題

**需要會寫程式嗎？** 不需要。安裝時貼兩行指令一次就好。之後用平常講話的方式跟 agent 溝通，用你自己的語言。

**要花多少錢？** 你用的 agent 的 20 美元月費方案（Claude Pro、ChatGPT Plus 或 Google AI Pro），你可能本來就有。其他全部免費，在你的電腦上跑。

**要花多久？** [12 分鐘的登山片](https://youtu.be/_uz3DvLbr9I)在 M1 Pro MacBook Pro 上大約花了一小時：agent 自己跑 30 分鐘，我看片、給意見 30 分鐘。以前自己剪要 6 到 18 小時，分 2 到 4 天。

**可以搭配哪些 agent？** Claude Code、Codex 和 Gemini CLI 都實際用它剪完過一整支片。skills 採用開放的 [Agent Skills](https://github.com/vercel-labs/skills) 格式，其他支援這個格式的 agent 也可能可以用。

**只能剪登山影片嗎？** 不是。只要是對著鏡頭講話或帶大家看一個地方的素材都行：旅遊、vlog、實地導覽。GPX 地圖和地點卡是選用的額外功能。

**我的素材會被上傳嗎？** 不會。吃重的工作都在本機跑。你的 agent 背後的模型只看得到逐字稿和小張的縮圖總覽，看不到你的影片檔。

**一定要用 Mac 嗎？** 影片 skills 是針對 Apple Silicon 調校的。大部分腳本在能跑 uv 和 ffmpeg 的地方都能跑（CI 跑在 Linux 上）。路線地圖需要 OpenGL 3.3，生成配樂需要 Apple Silicon 或 NVIDIA GPU。

**剩下的剪輯可以自己來嗎？** 可以。在 Studio 直接拖拉、修剪、改字幕，或隨時匯出到 DaVinci Resolve、Final Cut Pro、Premiere Pro 或 CapCut，接著在那邊繼續剪。

## 💬 社群

- 🎬 **用它剪了片？** 歡迎分享到 [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions)，我很想看看。
- ▶️ 更多影片在 [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 幕後花絮在 [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

歡迎貢獻。repo 結構和新增 skill 的方式請看 [CONTRIBUTING.md](CONTRIBUTING.md)。

<sub>想找我其他的 skill，像是庫藏股分析和 Threads 貼文教練？都在 [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills)。</sub>

## 📄 授權

[MIT](LICENSE) © 2026 Nick Huang。第三方工具沿用各自的授權：ffmpeg、Whisper、ACE-Step 1.5（MIT）、HyperFrames（Apache-2.0）等。

<div align="center">

如果 cutmatic 幫你省下一個晚上的剪片時間，給個 ⭐ 能讓更多創作者找到它。

</div>
