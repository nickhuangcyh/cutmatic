# Nick's Agent Skills

個人整理的 AI Agent Skills 集合，可透過 [`npx skills`](https://github.com/vercel-labs/skills) 一鍵安裝到 Claude Code、Cursor、Codex 等支援 Agent Skills 的工具中。

## 快速開始

```bash
# 列出此 repo 中所有可用的 skills（不安裝）
npx skills add nickhuangcyh/skills --list

# 互動式選擇要安裝的 skills
npx skills add nickhuangcyh/skills

# 只安裝指定的 skill
npx skills add nickhuangcyh/skills --skill <skill-name>

# 安裝到 Claude Code（全域）
npx skills add nickhuangcyh/skills --skill <skill-name> -a claude-code -g
```

## 分類

| 分類 | 說明 | 目錄 |
| --- | --- | --- |
| 💻 Development | 程式開發：程式碼審查、重構、測試、Git 工作流程、專案腳手架等 | [`skills/development`](skills/development) |
| 🎬 Media | 剪輯自動化：影片剪輯、字幕、音訊處理、縮圖與多平台發佈等 | [`skills/media`](skills/media) |
| 📈 Finance | 投資研究：財報分析、個股研究、總經數據、投資組合追蹤等 | [`skills/finance`](skills/finance) |

## 目錄結構

```
skills/                      ← repo 根目錄
├── README.md
└── skills/                  ← npx skills 會掃描此目錄（最多三層）
    ├── development/
    │   ├── README.md
    │   └── <skill-name>/
    │       ├── SKILL.md     ← 必要
    │       ├── scripts/     ← 選用：可執行腳本
    │       ├── references/  ← 選用：參考文件
    │       └── assets/      ← 選用：模板、圖片等資源
    ├── media/
    │   └── README.md
    └── finance/
        └── README.md
```

`npx skills` 會自動走訪 `skills/<category>/<skill-name>/SKILL.md` 這種分類結構，因此不需要額外設定檔。

## 新增 Skill

1. 在對應分類下建立資料夾，名稱使用小寫英文與連字號（例如 `skills/development/code-review`）。
2. 新增 `SKILL.md`，開頭必須包含 YAML frontmatter：

   ```markdown
   ---
   name: code-review
   description: 這個 skill 做什麼、以及在什麼情境下應該被觸發使用。
   ---

   # Code Review

   給 Agent 的具體操作指示……
   ```

3. 更新該分類的 `README.md` 清單。
4. 本地驗證：

   ```bash
   npx skills add ./ --list
   ```

### 命名規則

- `name` 必須與資料夾名稱一致，僅使用小寫英文、數字與連字號。
- 安裝時是以 `name` 指定 skill，**跨分類也不可重名**。
- `description` 是 Agent 判斷是否觸發的依據，請寫清楚「做什麼」與「何時使用」。

## 授權

[MIT](LICENSE)
