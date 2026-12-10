<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills：やりたいことを伝えるだけで、エージェントが vlog を編集し、音をミックスし、リサーチまでこなします" width="100%">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語** · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-スキル一覧)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **ひとことで、素材フォルダを完成した vlog に。**
> オープンソースの [Agent Skills](https://github.com/vercel-labs/skills) のセットです。コーディングエージェントがショットを選び、ストーリーを組み立て、字幕を書き、音楽を選んでミックスし、動画をレンダリングして、プロジェクトをそのまま編集者に渡します。投資リサーチ用のスキルも入っています。

```text
あなた:     このフォルダを vlog に編集して。2 日間のハイキングで、最初に短いティザーを入れてね。
エージェント: 構成案 → ラフカット → 字幕 → 完成版。各ステップで止まって、あなたの OK を待ちます
```

## ✨ このリポジトリの特長

- **🎬 おもちゃではない、本格的な編集パイプライン。** 21 個のメディアスキルが、取り込みから納品までをカバーします。ショット検出、品質スコアリング、文字起こし、映像の説明、ストーリー構成、フレーム精度のタイムライン、字幕、音楽、ミックス、モーショングラフィックス、3D ルートマップ、技術 QC、エクスポートまで一通りそろっています。さらに任意の公開ステップとして、YouTube のメタデータ、サムネイル、多言語化、アップロード、アナリティクスもそろっています。
- **🧑‍⚖️ 監督はあなたのまま。** エージェントは 4 つのレビューゲートで必ず止まります。編集の修正は話しかけるだけ（「2 つ目の山頂ショットは削って、私が笑っているところは残して」）。ショット番号とタイムコードはラフカットに焼き込まれるので、どこでも指さして伝えられます。
- **🔒 ローカルと無料が基本。** Apple Silicon 上の Whisper（mlx）、ACE-Step 1.5（MIT）による音楽生成、ffmpeg、OpenCV、librosa は、すべてお使いの Mac 上で動きます。クラウド API は任意です。
- **📏 勘ではなく計測。** `video-qc` はレンダリングのたびに検査します。−14 LUFS のラウドネス、トゥルーピーク、クリッピング、想定外の黒画面やフリーズ、尺、字幕の長さと読む速さ。問題のあるショットと、直すべきスキルを具体的に教えてくれます。
- **🎞️ 本格的な編集ソフトへ引き継ぎ。** DaVinci Resolve（`.otio`）、Final Cut Pro（`.fcpxml`）、Premiere Pro（FCP7 `.xml`）、または CapCut デスクトップのドラフトとして書き出せます。すべてフレーム精度のままで、リミックスしやすいようステムも別に出力します。
- **🧩 小さなスキル、明確なコントラクト。** スキル同士は互いを呼び出しません。`.edit/` ワークスペース内の JSON ファイルを共有し、[スキーマ](shared/schemas)も公開しています。1 つだけ単独で使うことも、自分のものに差し替えることもできます。

## 🚀 クイックスタート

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

対話式の選択画面では、スキルがカテゴリごとにまとめて表示されます（Finance Skills、Media Skills、Social Skills）。Claude Code なら、カテゴリ全体をプラグインとしてインストールすることもできます。

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

あとは素材フォルダでエージェントを開いて、やりたいことを伝えるだけです。

- *「このフォルダを vlog に編集して。2 日間のハイキングで、12 分くらいにまとめたいな。」*
- *「クリップを文字起こしして、トレイルについて話しているところを探して。」*
- *「この GPX から、各区間の前に入れる 3D ルートアニメーションを作って。」*
- *「この編集を DaVinci Resolve に書き出して。」*
- *「今日の米国の自社株買い発表をスキャンして、フォローする価値があるものを教えて。」*

## 🎬 vlog ができるまで

```mermaid
flowchart LR
    A[📁 素材] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{ゲート 1<br/>構成案}}
    G1 --> C[タイムライン +<br/>ラフカット]
    C --> G2{{ゲート 2<br/>映像ロック}}
    G2 --> D[字幕]
    D --> G3{{ゲート 3<br/>字幕レビュー}}
    G3 --> E[音楽 · ミックス<br/>場所カード · ルートマップ]
    E --> G4{{ゲート 4<br/>完成版}}
    G4 --> F[🎞️ 4K 完成版<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.レンダリングごとに検査.-> C
    QC -.-> E
    QC -.-> F
```

| ゲート | 確認するもの | できること |
| --- | --- | --- |
| **1 · 構成案** | ストーリー：シーン、順番、ティザー、音楽プラン、カット方針（トーク主導か映像主導か） | カットを始める前に、シーンの並べ替え、削除、追加ができます |
| **2 · ラフカット** | 元の音声つきの高速 proxy カット。シーン番号とタイムコードが焼き込まれています | 話しかけて修正を伝え、納得するまで繰り返してから映像をロックします |
| **3 · 字幕** | `captions/review.md`（字幕 1 つにつき 1 行） | どの単語でも修正できます。修正は元の単語ごとに保持されるので、再カットしても消えません |
| **4 · 完成版** | 音楽、ミックス、場所カード、字幕つきの 1080p プレビュー | 承認したら、フル解像度の完成版をレンダリングして書き出します |

文字起こしは、編集の*前*に、素材そのままのクリップに対して 1 回だけ実行します。字幕は、映像をロックしたあとに、その単語タイミングから割り当てます。だから二重に文字起こしすることも、ズレることもありません。

## 📚 スキル一覧

### 🎬 メディア：動画編集の自動化 · [`skills/media`](skills/media)

| ステージ | スキル | できること |
| --- | --- | --- |
| 理解 | [`video-ingest`](skills/media/video-ingest) | 各クリップの長さ、フレームレート、回転、時刻、GPS、カメラを読み取り、Rec.709 / HLG / D-Log M を判別し、720p の proxy を作ります |
| | [`video-scenes`](skills/media/video-scenes) | カット点を見つけ、長回しを分割し、キーフレームとラベル付きのコンタクトシートを書き出します |
| | [`video-quality`](skills/media/video-quality) | シャープさ、手ブレ、露出、顔をスコア化し、使えないショットと、長いショットの中のベストな部分をフラグ付けします |
| | [`video-transcribe`](skills/media/video-transcribe) | ローカルの Whisper（mlx / faster-whisper）または Groq で、単語タイミング付きの文字起こしを作ります。用語集のヒントに対応し、フィラー、言い淀み、言い直しにフラグを付けます |
| | [`video-describe`](skills/media/video-describe) | エージェントがすべての候補ショットを見て、被写体、場所、動作、雰囲気、ショットタイプ、ハイライトスコアを記録します。数時間分の素材は並列サブエージェントで処理します |
| | [`music-library`](skills/media/music-library) | 手持ちの音楽フォルダを解析します。BPM、小節、セクション、ラウドネス、話し声の下での合い具合、本当の終わり方、シームレスなループ。各音楽ブロックに曲を当てはめ、クレジットも書き出します |
| 制作 | [`vlog-director`](skills/media/vlog-director) | 編集担当：構成案、フレーム精度のタイムライン（単語と単語の間でカット、フィラー除去、トークに重ねる B-roll、ティザー）、映像ロックまでの修正対応、4 つのゲート |
| | [`video-captions`](skills/media/video-captions) | ロックしたカットから 1 行字幕を作ります。改行は単語の境界で行い、あなたの修正は再カットしても保持されます。出力は SRT |
| | [`music-generate`](skills/media/music-generate) | ライブラリに合う曲がないときに、ACE-Step 1.5（MIT）でインスト曲をローカル生成します。クレジット不要 |
| | [`audio-master`](skills/media/audio-master) | 軽めの声のクリーンアップ、話し声の下で音楽を 18 dB ダッキング、環境音は小さめに残し、YouTube のラウドネス −14 LUFS に仕上げます |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | アニメーションする場所カード（名前と、GPX から取得した標高または距離）を、HyperFrames で透過付きにレンダリングします |
| | [`video-route-map`](skills/media/video-route-map) | GPX から 3D 地形のルートアニメーションを作ります。区間ごとに 1 本と全体図を 1 本、距離と標高のカウンターがリアルタイムで動きます |
| 納品 | [`video-render`](skills/media/video-render) | ラフカット、1080p プレビュー、フル解像度の完成版。変更したセグメントだけを再レンダリングします |
| | [`video-qc`](skills/media/video-qc) | 技術的な検収：ラウドネス、トゥルーピーク、クリッピング、黒画面やフリーズ、尺、字幕の長さと読む速さ。何も変更しません |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve の `.otio`、Final Cut Pro の `.fcpxml`、Premiere Pro の `.xml`。ステム、J/L cut、マーカー、SRT つき |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *実験的：* 新しい CapCut デスクトップのドラフトを書き出します。あなた自身のドラフトには一切触れません |
| 公開 | [`youtube-metadata`](skills/media/youtube-metadata) | 完成した動画からタイトル案、チャプターとクレジット入りの説明、タグ、カテゴリ、各種設定を作ります。まず誰に見つけてほしいかを聞き、YouTube の制限を確認し、OK を待ちます |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 動画の実際の名場面から、クリックしたくなるサムネイルを 1〜3 枚。タイトルを補う大きな文字、スマホとサイドバーのサイズで読めるかを確認。切り抜きや AI 補正は任意 |
| | [`video-localize`](skills/media/video-localize) | 動画と視聴者から言語を提案し、字幕（言語ごとの行の長さと読む速さを確認）、タイトル、説明、サムネイルの文字を翻訳します |
| | [`youtube-publish`](skills/media/youtube-publish) | 承認済みのメタデータ、他言語版、サムネイル、字幕トラック、再生リストを Data API で YouTube の動画に書き込みます。先にすべての呼び出しとクォータを見せ、変更分だけを送ります |
| | [`youtube-analytics`](skills/media/youtube-analytics) | YouTube アナリティクス（視聴維持率、トラフィック、検索語句、国、CTR）を読み、維持率が落ちた箇所をシーン・クリップ・セリフに対応づけます。レポートを書き、次の動画への教訓を残します |

### 📈 ファイナンス：投資リサーチ · [`skills/finance`](skills/finance)

| スキル | できること |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | SEC EDGAR から米国の新しい自社株買い（授権、ASR、公開買付け）をスキャンして規模を見積もり、会社が本当に買うのか、割安に見えるのかを確認します。短期のイベントと長期の価値の両方をスコア化し、エントリーとエグジットの条件も示します |

> ⚠️ ファイナンススキルは、リサーチと学習のためのものです。出力されるものはいずれも投資助言ではありません。

### 💬 ソーシャル：SNS 投稿 · [`skills/social`](skills/social)

| スキル | できること |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | Meta 公式の Threads おすすめの仕組みの説明に基づき、投稿の診断と書き直し、アイデアからの下書き、会話を前に進める返信を作ります。自分の視点、広くより具体的に、合ったトピックタグを一つ。あなたの体験を勝手に作りません |

### 💻 開発 · [`skills/development`](skills/development)

近日公開：コードレビュー、リファクタリング、テスト、Git ワークフローのスキル。

## 🛠️ 必要なもの

| 用途 | インストールするもの |
| --- | --- |
| スクリプトを持つすべてのスキル | [uv](https://docs.astral.sh/uv/)（スクリプトは PEP 723 形式で、依存関係は自前で解決します） |
| メディアスキル | [ffmpeg](https://ffmpeg.org/)。macOS では、字幕の焼き込み、タイムコード、HDR フィルタのために `brew install ffmpeg-full` を使ってください |
| 場所カード | Node.js ≥ 22.19（HyperFrames は `npx` 経由で動きます） |
| ルートマップ | オフスクリーン OpenGL 3.3 に対応した GPU（Apple Silicon の Mac ならどれでも可） |
| 音楽生成 | Apple Silicon または NVIDIA GPU。ACE-Step 1.5 用にディスク容量が約 13 GB |

各スキルには `scripts/check_setup.py` があり、足りないものを正確に教えてくれます。メディアスキルは、RAM 16 GB の Apple Silicon を基準にチューニングしています。

## 🗂️ リポジトリ構成

```text
skills/
├── .claude-plugin/         marketplace.json：カテゴリごとに 1 プラグイン（npx skills のグループ）
├── skills/                 ← npx skills はここをスキャン：skills/<category>/<skill>/SKILL.md
│   ├── media/              動画編集スキル 21 個
│   ├── finance/            投資リサーチ
│   ├── social/             SNS 投稿の執筆
│   └── development/        近日公開
├── shared/
│   ├── py/editkit/         共有 Python コード（パス、タイムライン計算、ffmpeg、ロック…）
│   └── schemas/            .edit/ ワークスペース内の全ファイルの JSON スキーマ
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  合成素材フィクスチャを使った pytest スイート
```

各スキルのフォルダは単体で完結します。`SKILL.md`、`scripts/`、`references/`、`assets/` に加えて、`tools/sync_shared.py` が作る `shared/` のコピーが入っています。CI がコピーの一致を確認します。

## 🤝 スキルを追加する

1. `skills/<category>/<skill-name>/` を作成します。名前は小文字、数字、ハイフンのみで、カテゴリをまたいで一意にしてください。
2. YAML フロントマターつきの `SKILL.md` を追加します。`name` はフォルダ名と一致させます。`description` には、そのスキルが何をするか、どんなときに使うかを書いてください。エージェントはこれを見て読み込むかどうかを判断します。

   ```markdown
   ---
   name: code-review
   description: このスキルが何をするか、そしてエージェントがどんな場面で使うべきか。
   ---

   # Code Review

   エージェントへの指示…
   ```

3. カテゴリの `README.md` に追加します。
4. `.claude-plugin/marketplace.json` の `<category>-skills` プラグインにパスを追加します（新しいカテゴリには新しいプラグインを作ります）。このプラグインが `npx skills add` でのグループになります。追加し忘れたスキルは「Other」に入り、`tests/test_repo.py` が失敗します。
5. ローカルで確認します。

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 ライセンス

[MIT](LICENSE) © 2026 Nick Huang。サードパーティのツールはそれぞれのライセンスに従います：ffmpeg、Whisper、ACE-Step 1.5（MIT）、HyperFrames（Apache-2.0）ほか。

<div align="center">

このスキルが編集の夜を 1 つ節約できたなら、⭐ をいただけると、ほかの人が見つけやすくなります。

</div>
