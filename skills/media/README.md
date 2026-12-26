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
| [`video-scenes`](video-scenes) | 鏡頭切分：偵測切點、把長鏡頭切成小段，產生每個鏡頭的關鍵幀與有標籤的縮圖總覽 |
| [`video-quality`](video-quality) | 技術品質預篩：替每個鏡頭的清晰度、晃動、曝光評分並偵測人臉，標出不能用的鏡頭與長鏡頭中最好的片段 |
| [`video-transcribe`](video-transcribe) | 語音轉逐字稿：本機 Whisper（Apple Silicon 用 mlx）產生字級時間軸，繁體中文、專有名詞詞彙表、人聲偵測避免幻覺、標記贅詞與重講 |
| [`video-describe`](video-describe) | 畫面描述：把候選鏡頭分批拼成縮圖，由 agent（可平行用 subagent）看圖寫下每個鏡頭拍了什麼、鏡頭類型、標籤與精彩度分數 |
| [`video-render`](video-render) | 依時間軸輸出影片：粗剪模式用 proxy 與原音，畫面燒上場次、鏡頭編號與時間碼方便指認修改；預覽（1080p）與成片用原始素材、疊上地點卡、混好的聲音和可開關的字幕軌；只重算改過的片段 |
| [`video-studio`](video-studio) | 剪輯工作室：在瀏覽器直接播放並修改目前的時間軸，不用先輸出影片。拖拉片段、切開、刪除、換鏡頭、改字幕與地點卡、調音量；AI 用 `studio.py op` 或 MCP 改同一份時間軸，復原共用。滿意後按「輸出」，一次跑完配樂、地點卡、混音、渲染與品質檢查，沒變的步驟跳過，輸出時還能繼續剪；只在本機執行 |
| [`video-qc`](video-qc) | 技術驗收：量測時長、解析度、幀率、聲音、意外黑畫面與凍結畫面、成片響度（−14 LUFS）、true peak 與破音，以及字幕的長度、時間與閱讀速度；指出問題來自哪個鏡頭、該由哪個 skill 修正；不修改任何東西 |
| [`video-captions`](video-captions) | 字幕：定剪後從已轉好的字級時間軸產生一行字幕（最多 16 字、去贅詞、停頓用空格、不在詞中間斷行），agent 先校一次再給你改 review.md（關卡 3），修正跟著原始字走、重剪也不會遺失，輸出 SRT |
| [`music-library`](music-library) | 配樂庫：分析你自己的音樂資料夾（子資料夾就是情境標籤），量出 BPM、小節、段落、響度、適不適合墊在講話底下、真正的結尾和可無縫循環的位置，把曲子延長或縮短到剛好的長度但仍收在原曲結尾，把影片的每個配樂段落配好曲、放上時間軸，並產生影片說明欄的出處文字 |
| [`music-generate`](music-generate) | 生成配樂：音樂庫找不到合適的歌時，用 ACE-Step 1.5（MIT、本機執行，Apple Silicon 用 MLX）生成純音樂，每段 3 首、比配樂區塊長 15 秒，存進音樂庫的「AI 生成」資料夾並記下提示詞與 seed，由 music-library 分析、挑選、對齊；不需標示出處 |
| [`audio-master`](audio-master) | 混音與母帶：人聲輕度清理（濾低頻、輕降噪、輕壓縮），依逐字稿在講話時把配樂壓到人聲下 18 dB、沒人講話時讓配樂帶情緒，現場聲音小聲墊底，最後整支調到 YouTube 響度 −14 LUFS |
| [`video-motion-graphics`](video-motion-graphics) | 動態字卡：抵達地點時在左下角出現地點卡（地名＋海拔／里程，數字從 GPX 航點或拍攝當下的航跡帶入），用 HyperFrames 渲染成帶透明的影片疊在成片上；director 提案、你確認文字後才渲染 |
| [`video-route-map`](video-route-map) | 路線動畫：從 GPX 產生每一段的 3D 地形路線動畫與全程總覽（標題卡、山名海拔、即時距離與海拔、高度剖面圖），並檢查 GPX 是否準確 |
| [`video-redact`](video-redact) | 人臉打碼：在選定的片段裡偵測並追蹤人臉（用 720p proxy、YuNet），先產生標出框與編號的確認圖給你看，可保留特定的人（例如自己）、手動補框（車牌、名牌、漏掉的側臉），再輸出同長度的打碼副本並登記在素材目錄，粗剪、預覽與成片都會自動改用它；聲音保留原檔 |
| [`video-export-otio`](video-export-otio) | 交給剪輯軟體：把時間軸輸出成 DaVinci Resolve（.otio）、Final Cut Pro（.fcpxml）、Premiere Pro（FCP7 .xml）可直接打開編輯的專案，精確到幀；主軌與轉場、B-roll、帶透明的地點卡、混好的聲音（播放）與每段原音（含 J/L cut）和配樂分軌（靜音，可重混）、場次標記，附上字幕 SRT；媒體留在原處不複製 |
| [`video-export-capcut`](video-export-capcut) | 交給 CapCut（實驗性）：在 CapCut 桌面版直接建立一份新草稿，精確到幀；主軌（轉場改成硬切）、B-roll、帶透明的地點卡、混好的聲音（播放）與每段原音和配樂分軌（靜音）；不動使用者自己的草稿，重新匯出時舊草稿移到 CapCut 回收桶；字幕不放進草稿 |
| [`youtube-metadata`](youtube-metadata) | YouTube 資訊：先問你想被誰找到、會搜尋什麼，再從成片內容寫 3–5 個標題候選、說明欄（兩行鉤子＋內文＋依剪輯算好的章節時間＋配樂出處＋頻道固定頁尾＋hashtags）、標籤、類別、語言、拍攝日期與 AI 內容揭露；檢查 YouTube 的長度限制，產生可直接貼上的說明；頻道設定（受眾、語氣、頁尾、預設標籤、剪輯偏好）存一次、每支影片共用；也能寫置頂留言、社群測驗（答案附片中時間）與下一集投票 |
| [`video-thumbnail`](video-thumbnail) | 縮圖：從成片挑最強的畫面（精彩度、人臉、每個鏡頭最清晰的一幀，避開地點卡與轉場），先問你想讓觀眾一眼感受到什麼，提出 2–3 個不同概念（大字描邊＋強調字、色帶、數字徽章），和標題互補而不重複；以 1280×720、2 MB 內輸出，並模擬 YouTube 首頁、側欄、手機（含片長標籤）檢查小尺寸是否讀得到；可選本機去背讓人物在字前面、或經你同意用 AI 修飾畫面；可依語言重新產出縮圖 |
| [`video-localize`](video-localize) | 多國語言版本：先依影片內容、頻道受眾與觀眾來源國家，和你討論這支片會吸引哪些外國觀眾並建議語言，你決定後由 agent 翻譯字幕（沿用原字幕時間軸、依各語言每行字數與閱讀速度精簡、可合併兩句）、依當地搜尋習慣改寫標題／說明／章節名稱／標籤，以及縮圖文字；地名用詞表統一，檢查後輸出各語言 SRT，並寫進 YouTube 多語資訊與縮圖計畫 |
| [`video-shorts`](video-shorts) | 直式短片：從通過驗收的成片導出 2–3 支 Shorts／Reels，每支一個鉤子（反轉、辛苦、好笑的一刻），開頭 1–2 秒就給最好的畫面，人物用 4:3、大景與動作用 16:9 的框保留整個畫面，燒上標題（強調字）、天數標籤、字幕與片尾引導看完整版；避開轉場與地點卡、對齊影格；產生確認圖、封面與 Instagram 版本，並寫好每支的標題說明與發佈排程建議 |
| [`youtube-publish`](youtube-publish) | 發佈到 YouTube：用你自己的 Google OAuth（引導設定）透過 YouTube Data API v3，把核准過的標題、說明、標籤、類別、語言與設定、多國語言標題說明、選定的縮圖、原文與各語言字幕軌、播放清單寫到影片上，也能一次更新多支 Shorts 的資訊並排程公開；預設附加到你在 Studio 上傳（私人）的影片（未經審核的 API 專案上傳會被鎖成私人），先列出每個呼叫與配額讓你確認才送出，之後只送有變更的部分，每次送出都留存紀錄 |
| [`youtube-analytics`](youtube-analytics) | 數據檢討：透過 YouTube Analytics API（唯讀）抓觀看、觀看時長、平均觀看時長、留存曲線、流量來源、搜尋字詞、國家、年齡、裝置、訂閱與否、曝光與點閱率；把留存明顯下降或回升的時間點對回場次、clip、鏡頭、當下的字幕與字卡；比對搜尋字詞與標題標籤，和頻道其他影片並排比較；寫出具體的改進報告，經你同意後把可重複使用的經驗寫進頻道的 insights.md |
| [`vlog-retro`](vlog-retro) | 製作檢討：把剪輯過程的對話紀錄整理成一頁（使用者的訊息與修正、各步驟花的時間、工具錯誤、沒用技能而手動完成的事、手改的 .edit 檔），把每一點分成三類：留給頻道的長期選擇（剪輯偏好、系列的縮圖標籤、播放清單、固定上架時間、語言、詞彙表、insights.md）、技能的修正，或不必保留；使用者同意才寫入。比對安裝的技能與 cutmatic repo 的差異，在新分支上起草修正，未經同意不 commit、不 push |
| [`vlog-director`](vlog-director) | 剪輯總監：建立素材目錄、提出大綱（關卡 1）、寫剪輯決定並編成精確到幀的時間軸（切在字與字之間、去贅詞與重講、B-roll 蓋在講話上、開場精彩預告），粗剪後依口頭意見修改直到定剪（關卡 2），再進行字幕校對（關卡 3）；字幕鎖定後依大綱的配樂段落挑曲、配到剛好的長度給你試聽，提議地點卡給你確認，混音後輸出預覽與成片（關卡 4） |

## 自動剪輯 Vlog 套件（開發中）

這些 skills 互相不呼叫，只透過素材目錄中的 `.edit/` 工作區交換 JSON 檔案（schema 見 repo 根目錄的 `shared/schemas/`）。
完整流程為 4 個審核關卡：大綱 → 粗剪（定剪）→ 字幕校對 → 成片。
成片之後是選用的發佈步驟：YouTube 資訊（youtube-metadata）→ 縮圖（video-thumbnail）→ 多國語言（video-localize）→ 直式短片（video-shorts）→ 發佈（youtube-publish）→ 數據檢討（youtube-analytics）→ 製作檢討（vlog-retro）。

## 安裝

```bash
npx skills add nickhuangcyh/cutmatic --skill <skill-name>
```

> 多數 media skills 需要本機安裝 [ffmpeg](https://ffmpeg.org/) 與 [uv](https://docs.astral.sh/uv/)。macOS 建議安裝 `brew install ffmpeg-full`（含字幕燒錄與 HDR 轉換所需的濾鏡）。個別依賴請見各 skill 的 `SKILL.md`，或執行該 skill 的 `scripts/check_setup.py`。
