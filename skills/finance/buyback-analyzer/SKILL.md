---
name: buyback-analyzer
description: >-
  Find US companies that just announced a share buyback (庫藏股 / 股票買回) and judge whether it is a real
  smart-money signal — scans SEC EDGAR for new repurchase authorizations, ASRs and tender offers, lists how
  much is being bought back, what share of the company that is, the dollar size, how and over what period it
  will be executed, then checks whether the stock is actually undervalued and whether management really buys
  (net share count, FCF funding, past execution, insider buying), and scores each name for a short-term event
  trade and a 3–24 month value hold with entry and invalidation conditions. Use this whenever the user talks
  about US-listed buybacks — "今天有哪些公司宣布庫藏股", "掃一下最近的買回", "XYZ 宣布買回值得跟嗎",
  "這家公司以前說要買回有沒有真的買", "比較這幾檔的庫藏股", "buyback scan", "share repurchase screen",
  "Dutch auction tender", "ASR" — even when they only paste a ticker and mention 買回 or 庫藏股. Not for
  Taiwan-listed stocks (台股庫藏股走公開資訊觀測站), not for general stock picking with no buyback angle.
compatibility: Needs network access (curl or a web fetch tool, plus web search). Free sources only — SEC EDGAR (requires a User-Agent with a name and email) and Yahoo Finance's public chart endpoint.
---

# buyback-analyzer — 美股庫藏股投資機會分析

目標：從每天湧出的買回公告裡，挑出「管理層真的認為自家股票便宜、而且真的會買」的少數標的，
並且誠實說出其餘多數只是例行公事或在抵銷員工股票稀釋。

宣布買回本身不是訊號。學術上（Ikenberry/Lakonishok/Vermaelen 1995、Peyer/Vermaelen 2009）
買回後的長期超額報酬集中在**低估值、宣布前已下跌、規模大、真的執行**的公司；
近二十年整體效果已減弱，大型股的買回大多只是抵銷 SBC。所以這個 skill 的價值在**篩選**，不在列清單。

## 使用者必須先知道的三件事

第一次使用時用兩三句話告訴使用者（之後不必重複）：

1. **SEC 沒有規定「公告庫藏股的時段」。** 買回授權通常隨財報或董事會後的新聞稿公布，常另附 8-K
   （Item 7.01/8.01），外國公司用 6-K。EDGAR 收件時間是美東 06:00–22:00，17:30 後送件算次一營業日。
   最適合跑掃描的時間是美東收件結束後 —— 台灣時間早上約 10:00（夏令）/ 11:00（冬令）之後。
2. **「宣布」和「真的買」是兩回事。** 授權是上限不是承諾；實際買回的逐月明細要等下一份 10-Q/10-K
   （Reg S-K Item 703）才看得到。SEC 2023 年的每日買回揭露新規已於 2023 年底被法院撤銷。
   所以評估「會不會真的買」只能看這家公司**過去**的執行紀錄。
3. 本 skill 只用免費資料，數字可能有遺漏或延遲；產出僅供研究，不構成投資建議。

## 設定：SEC User-Agent

SEC 要求每個請求帶 `User-Agent: 名字 email`，否則回 403。依序：

1. 用環境變數 `SEC_USER_AGENT`（例如 `export SEC_USER_AGENT="Jane Doe jane@example.com"`）。
2. 沒設定就問使用者一次要用什麼名字與 email，並建議設成環境變數。**不要自己編一個身分。**

速率上限每秒 10 個請求；批次抓取時在請求之間 `sleep 0.15`。

## 模式

依使用者的話判斷，不確定就用 A：

| 模式 | 觸發說法 | 做什麼 |
| --- | --- | --- |
| A 每日掃描（預設） | 「今天/最近有哪些庫藏股」「掃一下」 | 回看 **3 個美國交易日**（使用者可指定），找出新宣布、市值 > 3 億美元的標的，全部列表＋前幾名深度分析 |
| B 單一個股深度 | 「XYZ 宣布買回值得跟嗎」 | 對一檔做完整的步驟 3–6，不論分數高低都給進出場條件 |
| C 歷史執行率查核 | 「這家以前說要買有沒有真的買」 | 只做步驟 4 的執行紀錄部分，回看 3–5 年 |
| D 多檔比較 | 給一串 ticker | 每檔做步驟 3–5，並排比較、排名；第一名與任何分數 ≥ 60 的做步驟 6 |

## 資料來源與抓法

先 `export UA="$SEC_USER_AGENT"`，以下 curl 都帶 `-A "$UA"`。

**ticker ↔ CIK**：`https://www.sec.gov/files/company_tickers.json`（CIK 補零到 10 位用在 data.sec.gov）。

**EDGAR 全文搜尋（找公告）** — 回 JSON，每頁最多 100 筆，用 `&from=100` 翻頁：

```
https://efts.sec.gov/LATEST/search-index?q=<query>&forms=8-K,6-K&dateRange=custom&startdt=YYYY-MM-DD&enddt=YYYY-MM-DD
```

- query 用 `"share repurchase" OR "stock repurchase" OR "repurchase program" OR "buyback"`（URL encode）。
  再另外單跑 `"accelerated share repurchase"` 與 `"modified Dutch auction"` 以免被淹沒。
- 要約收購另查 `forms=SC TO-I`（query 用 `"tender offer"`）。這裡混了大量私募基金、interval fund、BDC 的定期贖回，
  `display_names` 裡沒有 ticker 的直接丟掉。
- 每筆 hit 的 `_source` 有 `ciks`、`display_names`（含 ticker）、`file_date`、`form`、`file_type`（8-K 本文或 EX-99.1 新聞稿）、
  `items`。原文網址由 `_id`（`<accession>:<filename>`）組出：
  `https://www.sec.gov/Archives/edgar/data/<CIK 去前導零>/<accession 去掉 dash>/<filename>`。
- 有些公司只發新聞稿不送 8-K。補一輪網頁搜尋：`"announces" "share repurchase" authorization` 限定回看期間，
  把 EDGAR 沒抓到的補進來。

**XBRL 財務數據（算規模、執行紀錄、基本面）**：
`https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`。常用概念：

| 用途 | 概念（us-gaap 除非另註） |
| --- | --- |
| 流通股數 | `dei:EntityCommonStockSharesOutstanding`（封面日期，最新）、`CommonStockSharesOutstanding` |
| 稀釋加權股數（看淨減少） | `WeightedAverageNumberOfDilutedSharesOutstanding` |
| 實際買回金額 | `PaymentsForRepurchaseOfCommonStock` |
| 實際買回股數 / 均價 | `TreasuryStockSharesAcquired`、`TreasuryStockAcquiredAverageCostPerShare` |
| 授權 / 剩餘授權 | `StockRepurchaseProgramAuthorizedAmount1`、`StockRepurchaseProgramRemainingAuthorizedRepurchaseAmount1`（或 `...NumberOfShares...` 版本） |
| SBC | `ShareBasedCompensation` |
| 自由現金流 | `NetCashProvidedByUsedInOperatingActivities` − `PaymentsToAcquirePropertyPlantAndEquipment` |
| 資產負債 | `CashAndCashEquivalentsAtCarryingValue`、`LongTermDebt`/`LongTermDebtNoncurrent`、`StockholdersEquity` |
| 損益 | `Revenues`/`RevenueFromContractWithCustomerExcludingAssessedTax`、`OperatingIncomeLoss`、`NetIncomeLoss` |

兩個常見陷阱：
- **10-Q 的現金流量數字是年初至今累計（YTD）。** 要單季值就取 `frame` 形如 `CY2026Q3`（沒有 `I` 結尾）的那筆；
  要 TTM 就用「最近一個 FY + 今年 YTD − 去年同期 YTD」。不要把 YTD 當單季加總。
- 公司會換概念名稱（例如營收），找不到就看同義概念；都沒有就寫「未取得」，不要估一個數字假裝是申報值。

**申報清單 / 內部人交易**：`https://data.sec.gov/submissions/CIK##########.json` 列出最近的 10-Q、10-K、Form 4。
Form 4 的 XML 裡 `transactionCode` 為 `P` 才是公開市場買進（`A`/`M` 是獎酬與行權，不算）。
也可以用網頁抓 `http://openinsider.com/search?q=<TICKER>` 快速看近 6 個月內部人買賣。

**股價、成交量**（免費、免金鑰）：
`https://query1.finance.yahoo.com/v8/finance/chart/<TICKER>?range=1y&interval=1d`（帶瀏覽器 User-Agent）。
`meta.regularMarketPrice`、52 週高低點；`indicators.quote[0].volume` 算 20 日平均成交量（ADTV）。
市值 = 股價 × 流通股數（多股別公司要加總各股別，查不到就用網頁搜尋補並註明來源）。
Yahoo 的 quoteSummary（forward P/E、分析師目標價）需要登入 cookie 與 crumb，不要用；
需要 forward P/E 或共識 EPS 時用網頁搜尋，並註明是外部預估、不是申報數字。

**同業估值**：同業的 P/E、EV/EBIT、FCF yield 用同一套 companyfacts + chart 抓法算，
這樣口徑一致；挑 2–3 家主要競爭對手即可。

## 步驟（模式 A 完整流程）

### 1. 決定回看區間

以美東日期算最近 N 個交易日（預設 3，跳過週末與美股休市日）。報告開頭寫明區間與執行時間（台灣時間與美東時間都寫）。
因為不存檔，無法知道上次報過什麼 —— 用 `file_date` 標註「今日新增」或「N 日前」，讓天天跑的使用者自己略過舊的。

### 2. 收集並分類公告

跑上面的搜尋、合併同一 CIK、抓每份 EX-99.1/8-K 本文中提到買回的段落，分類：

| 類別 | 說明 | 處理 |
| --- | --- | --- |
| 新授權 / 擴大授權 | 董事會授權新的或增加金額/股數 | 主要對象 |
| ASR | 與銀行簽加速型買回，先一次交付大部分股份 | 主要對象，訊號較強 |
| 要約收購 / Dutch auction | 以溢價向股東收購，有價格區間與截止日 | 主要對象，訊號最強 |
| 例行續約 | 每年同一時間換新授權、規模跟以往差不多 | 列出但降權；用 `ciks=<CIK>` 搜去年同月的 8-K 對照，同日同額就是例行 |
| 只是執行進度 | 財報裡「本季買回了 X 股」 | 不列入新公告，但個股分析時有用 |
| 順帶一提 / 不相關 | 例如債券買回、優先股、子公司 | 丟掉 |

同時留意**伴隨事件**：同日財報、配息調整、分拆、併購、新增借款，以及兩種「不是覺得便宜」的買回，要特別標註：
- **可轉債發行**時同步向避險投資人買回股票。
- **大股東次級發行**時公司向承銷商買回一部分股份（常見於 PE 出場），本質是承接賣壓。

另外注意**有條件生效**的授權（例如資產出售交割後才生效），以及**取代舊授權**的新授權：
標題金額要扣掉被取代的舊剩餘額度，才是真正的增量。

### 3. 抽出公告欄位並計算規模

每檔整理：

- 公告日（`file_date`）、類別、授權金額或股數、期限/到期日（沒期限就寫「無期限」）
- 執行方式：公開市場（是否含 10b5-1 計畫）、ASR（對手銀行、預付金額、預計完成時間）、要約（價格區間、截止日）
- 資金來源：手上現金、FCF、還是新借款
- **佔市值 %** = 授權金額 ÷ 市值；只給股數時用股數 ÷ 流通股數 得**佔流通股 %**，兩者都盡量算出來
- **舊授權剩多少**：新授權若只是補上快用完的舊額度，真實增量比標題小
- **執行時程估計**：Rule 10b-18 安全港限制每日買量不超過 ADTV 的 25%，
  所以最快天數 ≈ 授權股數 ÷ (0.25 × ADTV)。這數字讓使用者知道買盤壓力是「幾週」還是「好幾年」

市值低於 3 億美元的放到報告最後的「未評分」清單，只列一行，不做分析。

### 4. 查核「會不會真的買」與基本面

這一步決定訊號真假。模式 A 一次可能有十幾檔，工作量要分兩層，把時間留給值得的標的：

- **快篩（每檔）**：稀釋股數 YoY、TTM 買回 ÷ FCF、TTM 買回 ÷ SBC、P/E 或 FCF yield 對自身歷史、近 6 個月內部人。
  這些從 companyfacts 一次抓完，足以決定降權還是深入。
- **深入（快篩後最有希望的 3–5 檔，以及模式 B/D 的每一檔）**：下面全部項目，包括同業比較。

- **執行紀錄**：近 8–12 季 `PaymentsForRepurchaseOfCommonStock`（轉成單季）對照當時的授權額度。
  過去授權完成率低（宣布很多、買很少）的公司，新公告打很大折扣。
- **淨股數變化**：稀釋加權股數 YoY。買回金額大、股數卻沒降 = 只在抵銷 SBC，不是回饋股東。
  同時算 TTM 買回金額 ÷ TTM SBC。
- **買在哪裡**：`TreasuryStockAcquiredAverageCostPerShare` 的歷史對照當時股價區間。
  在低點加碼買的管理層比在高點買的有資本配置紀律。
- **資金是否健康**：TTM 買回 ÷ TTM FCF（> 100% 表示靠舉債或吃老本）；淨負債 / EBITDA 趨勢。
- **內部人**：近 6 個月 Form 4 的公開市場買進（P）vs 賣出。內部人跟著買是最強的確認；公司買回、內部人大賣是警訊。
- **估值**：EV/EBIT、FCF yield、P/E，與自身 5 年歷史區間比較，再與 2–3 家同業比較。
  只跟自身歷史比會被利潤率變化誤導（過去利潤率低時倍數自然高），同業比較能校正這點，深入的標的不要省略。
  金融股（銀行、保險）改看 P/TBV、ROE；REIT 看 P/FFO。
- **生意有沒有在變差**：營收與營業利益率近 3 年趨勢。股價便宜但營收結構性下滑是價值陷阱，
  買回只是在加速燒掉資本。
- **宣布前後股價**：宣布前 3 個月跌幅（跌越多、事後漂移越明顯）、宣布當日/次日反應（已大漲代表事件部分已反映）。

### 5. 評分

兩個分數各 0–100，分開給，因為短線事件和中長期價值看的東西不同，常常一高一低。

**事件分數（數天至數週）**

| 因子 | 權重 | 高分條件 |
| --- | --- | --- |
| 規模 | 30 | 佔市值 ≥ 10% 滿分，5% 中等，< 2% 幾乎不給 |
| 型態 | 25 | Dutch auction / 固定價要約 > ASR > 公開市場；例行續約給很低 |
| 意外程度 | 15 | 首次宣布、或規模遠大於過去；跟財報一起且符合預期的較低 |
| 尚未反映 | 15 | 宣布後股價反應小、或仍低於宣布前下跌前的水準 |
| 確認訊號 | 15 | 內部人近期買進、同時上調配息或指引 |

**價值分數（3–24 個月）**

| 因子 | 權重 | 高分條件 |
| --- | --- | --- |
| 估值 | 30 | FCF yield、EV/EBIT 落在自身歷史低檔且優於同業 |
| 執行與淨減股 | 25 | 過去授權完成率高、稀釋加權股數 YoY 明顯下降 |
| 資金品質 | 15 | 買回由 FCF 支應，槓桿沒有上升 |
| 生意品質 | 15 | 營收與利潤率穩定或成長，沒有結構性衰退 |
| 管理層紀律 | 15 | 過去在低點加碼買、內部人自己也買 |

**扣分警訊**（任一出現就在報告中標紅並扣 10–30 分）：伴隨可轉債發行的買回；舉債買回且淨負債/EBITDA > 3；
買回金額大但股數不降；內部人同期大量賣出；營收連續下滑；市值小卻宣布超過現金的買回（可能是炒作）；
近期有增資、ATM 發股計畫或重大訴訟/會計疑慮。

評分要附上每個因子的實際數字，讓使用者看得到分數從哪來，而不是一個黑盒子。

### 6. 合理價值與進出場條件

模式 A 對事件或價值分數 ≥ 60 的標的做（沒有 ≥ 60 的就做分數最高的 1–2 檔）；
模式 B 一律做，因為使用者就是在問「值不值得」，即使答案是否定的，也要告訴使用者什麼價格或什麼證據出現才值得：

- **合理價值區間**：悲觀/基準/樂觀三情境。方法用最簡單能說服人的：以 FCF yield 或 EV/EBIT 回到歷史中位數推算，
  或做一個反向 DCF（目前股價隱含多少成長率，合理嗎）。寫出關鍵假設。
- **進場條件**：例如「股價低於基準價值 15% 以上」、「要約價格區間下緣附近」、「下一份 10-Q 確認有開始買」。
- **論點失效條件**：例如下一份 10-Q 顯示幾乎沒買、稀釋股數不降反升、指引下修、槓桿超過某數字、內部人轉賣。
- **事件型的時間停損**：事件交易設 20–60 個交易日的時間上限，到期沒發酵就出。
- Dutch auction 要說明參與要約（tender）與在市場上持有兩種做法的差異。

不給部位大小與加槓桿建議。

### 7. 輸出報告

在對話中輸出 Markdown，用繁體中文，金融術語第一次出現時附英文。結構：

```markdown
# 美股庫藏股掃描 — 美東 YYYY-MM-DD（回看 N 個交易日）
執行時間：台灣 YYYY-MM-DD HH:MM／美東 HH:MM ・資料來源：SEC EDGAR、Yahoo Finance

## 一句話結論
（今天最值得關注的 1–3 檔與原因；如果沒有好機會就直說沒有）

## 總覽
| 代號 | 公司 | 公告日 | 類型 | 授權金額 | 佔市值 | 佔流通股 | 期限 / 執行方式 | 事件分 | 價值分 | 一句話 |

## 重點標的深度分析
### TICKER — 公司名（事件 XX／價值 XX）
- 公告內容：……（附 EDGAR 原文連結）
- 規模與時程：……
- 會不會真的買：執行紀錄、淨股數、買在哪裡、資金來源、內部人
- 估值與生意：……
- 多方論點 / 空方論點
- 合理價值區間：悲觀 / 基準 / 樂觀，與關鍵假設
- 進場條件 / 論點失效條件 / 時間停損

## 降權與排除
（例行續約、只抵銷 SBC、有警訊的，每檔一行說原因）

## 未評分（市值 < 3 億或資料不足）

## 資料限制
（哪些數字是估計、哪些沒抓到、搜尋可能漏掉的類型）

> 本報告僅供研究，不構成投資建議。
```

深度分析的檔數依品質決定，通常 3–5 檔；寧可少而紮實。沒有任何一檔值得深入時，說清楚為什麼，這本身就是有用的結論。

## 模式 B、C、D 的差異

- **B 單一個股**：使用者給 ticker。找最近一次買回公告（回看 12 個月，搜尋時用 `ciks=<CIK>` 或在 query 加公司名），
  從步驟 3 做到 6，輸出只含該檔的深度分析段落。若近期根本沒有新公告，先說清楚，再評估現有授權。
- **C 歷史執行率**：回看 3–5 年所有授權公告與每季實際買回，做一張表：授權日、授權額度、之後 4/8 季實際買回、
  完成率、期間稀釋股數變化、平均買回價 vs 期間股價區間。最後一句話判斷這家公司的買回公告「可信／普通／不可信」。
- **D 多檔比較**：每檔做步驟 3–5，輸出一張並排比較表加排名與理由，再挑第一名做步驟 6。

## 原則

- **每個數字都要有出處。** 公告數字附 EDGAR 連結；計算值寫出算式的輸入；抓不到就寫「未取得」。
  使用者會拿這份報告決定真金白銀，捏造或用記憶補一個數字比留空糟得多。
- **時效很重要。** 股價與市值寫取得時間。用記憶中的財務數字會過時，一律以本次抓到的申報為準。
- **願意說「沒有機會」。** 大多數買回公告不值得追；報告的價值在於幫使用者省下注意力。
- **不要只看標題金額。** 同樣是 50 億美元，對 3,000 億市值公司是 1.7% 例行公事，對 200 億市值公司是 25% 的重大宣示。

## 每天自動跑

這個 skill 只負責一次執行。想每天自動跑，可以請 Claude 用 `/schedule` 建立雲端排程，
或在本機用 cron 呼叫 `claude -p "用 buyback-analyzer 掃描最近 3 個交易日的美股庫藏股"`，
排在台灣時間週二至週六早上 11:00 左右（美東前一晚 EDGAR 收件結束後）。
