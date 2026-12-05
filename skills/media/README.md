# 🎬 Media — 剪輯自動化

影音內容製作與後製自動化相關的 skills。

## 涵蓋範圍

- 影片剪輯（去除靜音、贅詞、跳剪）
- 字幕產生與翻譯（SRT / VTT）
- 音訊處理（降噪、音量標準化）
- 縮圖、短影音（直式）版本產生
- 多平台發佈流程（YouTube、Shorts、Reels 等）

## Skills

| Skill | 說明 |
| --- | --- |
| [`video-ingest`](video-ingest) | 素材建檔：讀取每支素材的長度、幀率、旋轉、拍攝時間、GPS、機型，判讀色彩模式（Rec.709 / HLG / D-Log M），並產生 720p proxy |

## 自動剪輯 Vlog 套件（開發中）

這些 skills 互相不呼叫，只透過素材目錄中的 `.edit/` 工作區交換 JSON 檔案（schema 見 repo 根目錄的 `shared/schemas/`）。
完整流程為 4 個審核關卡：大綱 → 粗剪（定剪）→ 字幕校對 → 成片。

## 安裝

```bash
npx skills add nickhuangcyh/skills --skill <skill-name>
```

> 多數 media skills 需要本機安裝 [ffmpeg](https://ffmpeg.org/) 與 [uv](https://docs.astral.sh/uv/)。macOS 建議安裝 `brew install ffmpeg-full`（含字幕燒錄與 HDR 轉換所需的濾鏡）。個別依賴請見各 skill 的 `SKILL.md`，或執行該 skill 的 `scripts/check_setup.py`。
