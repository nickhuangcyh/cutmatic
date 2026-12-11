<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語** · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# 監督はあなた。編集はエージェント。

撮りっぱなしの素材フォルダを、完成した vlog に。<br>
コーディングエージェントがショットを選び、ストーリーを組み、音楽をつけてミックスします。<br>
あなたは話しかけて、各ステップを承認するだけです。

<img src="assets/demo/making-of.gif" alt="実際の vlog ができるまで：187 本の素材クリップ、エージェントへの依頼、ラフカットへの修正指示、そして 3D ルートマップと場所カード入りの完成版" width="100%">

**187 クリップ → 12 分の 4K 作品。編集ソフトは一度も開いていません。**

<a href="https://youtu.be/_uz3DvLbr9I"><img src="assets/demo/watch-the-film.jpg" alt="作品を見る：台北大縦走 第三段" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/_uz3DvLbr9I">できあがった作品を見る</a>（12:08、4K）</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-動画スキル全-21-種)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

## 🚀 クイックスタート

[uv](https://docs.astral.sh/uv/) と [ffmpeg](https://ffmpeg.org/) が必要です（macOS なら `brew install uv ffmpeg-full`）。あとは、どちらかの方法でスキルをインストールします。

**`npx skills` で**（Claude Code、Cursor、Codex などのエージェント）：

```bash
npx skills add nickhuangcyh/cutmatic
```

**または Claude Code プラグインとして：**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@nickhuangcyh-skills
```

<details>
<summary><code>npx skills</code> のその他のオプション</summary>

```bash
npx skills add nickhuangcyh/cutmatic --list              # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director  # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g   # install globally for Claude Code
```

対話式の選択画面では、スキルがカテゴリごとにまとめて表示されます：Media、Finance、Social。

</details>

素材フォルダでエージェントを開き、どんな作品にしたいかを伝えます。

> *「このフォルダを vlog に編集して。日帰りハイキングだから 10〜15 分にまとめて、最初に短いティザーを入れて。GPX はフォルダに入ってる。」*

エージェントはすべてのクリップを読み込み、あなたが話した内容を文字起こしし、すべてのショットに目を通します。そのうえで、ストーリーの構成案を持って戻ってきます。あなたが OK を出すまで、何もカットされません。

## 🥾 これを作った理由

私は山歩きが好きで、トレイルを最初から最後までポケットカメラで撮っています。撮影は 1 日で終わります。でも編集には何晩もかかり、素材はたまる一方でした。

欲しかったのは、アプリが自分のやり方で動画を*作ってくれる*ことではありません。指示を出せる編集者でした。素材を全部見て、最初のカットを作り、人と同じように修正指示を受けてくれる存在です。そこで Agent Skills で作りました。上の作品がその成果です。修正指示はすべてふだんの中国語で出し、編集ソフトは一度も開いていません。

## 🎬 しくみ

作業はエージェントが進めます。判断するのは、4 つのゲートでのあなたです。

1. **エージェントが素材をすべて見る。** 各クリップ（長さ、回転、GPS、Rec.709 / HLG / D-Log M）を読み取り、カット点を見つけ、シャープさと手ブレをスコア化し、すべての言葉をタイムスタンプ付きで文字起こしし、すべてのショットを説明します。
2. **ゲート 1 · 構成案。** シーン、ティザー、音楽プラン、そしてカットをあなたの話に合わせるか映像に合わせるか。ストーリーの全体像が届きます。カットが始まる前に変更できます。
   > *「トイレ、自販機、生態池の分かれ道も戻して。」*
3. **ゲート 2 · ラフカット。** シーン番号とショット番号を焼き込んだ手早いカットなので、どこでも番号で指させます。修正を伝え、納得いくまで繰り返します。この作品では 7 回やり取りしました。
   > *「c002 DJI_0965、水牛の水浴びの後ろで通行人が痰を切る音がしている。その音が入っていない部分を使って。」*<br>
   > *「c096 は音が少し小さい。それと後ろの『ここで雨宿り』が切れているから、最後まで入れて。」*
4. **ゲート 3 · 字幕。** `review.md` に字幕 1 つにつき 1 行。Whisper が知りようのない地名など、どの言葉でも直せます。修正は話された言葉にひもづくので、カットし直しても消えません。
5. **ゲート 4 · 完成版。** 音楽、ミックス、場所カード、字幕が入った 1080p プレビュー。
   > *「BGM がちょっと大きい気がする。」*
6. **完了。** エージェントが 4K の完成版をレンダリングし、チェックします（ラウドネス、ピーク、黒画面やフリーズ、字幕の読む速さ）。編集をお使いの編集ソフトに書き出せるほか、必要なら YouTube のタイトル、説明、チャプター、サムネイル、翻訳字幕も用意します。

上の修正指示は、この作品を作ったときに実際に出したものです（原文は中国語、ここでは日本語訳）。

## ✨ できること

- **ハイライト集ではなく、ストーリーに。** カットは言葉と言葉の間に入ります。フィラー、言い淀み、言い直しは取り除きます（最後のテイクを残します）。トークには B-roll を重ね、冒頭にはティザーを置きます。
- **どの視聴者にも字幕を。** 元の単語タイミングから 1 行の SRT 字幕を作り、言語ごとに行の長さと読む速さを合わせて翻訳します。
- **映像に合う音楽。** 手持ちのライブラリから、テンポ、セクション、本当の終わり方を見て曲を合わせます。または ACE-Step 1.5 で Mac 上にインスト曲を生成。クレジット表記は不要です。
- **しっかり聞ける音。** 声は軽くクリーンアップ、話し声の下では音楽を 18 dB ダッキング、YouTube 向けに −14 LUFS。レンダリングのたびに計測します。
- **GPX から地図と場所カードを。** 区間ごとの 3D 地形ルートアニメーションと、実際の標高と距離を示す場所カード。
- **あなたの作品を、あなたの編集ソフトで。** フレーム精度でステムを分けたプロジェクトを、DaVinci Resolve、Final Cut Pro、Premiere Pro、CapCut に書き出せます。仕上げはそちらで行っても構いません。

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="エージェントが説明したショットのコンタクトシート" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="シーン、ショット、タイムコードを焼き込んだラフカットの画面" width="100%"> |
| エージェントがすべてのショットを見る | ラフカット：番号でどのショットでも指せる |
| <img src="assets/demo/route-map.jpg" alt="GPX トラックから作った 3D 地形ルートアニメーション" width="100%"> | <img src="assets/demo/place-card.jpg" alt="山頂の名前と標高を表示する場所カード" width="100%"> |
| GPX から作る 3D ルートマップ | 実際の標高入りの場所カード |

## 🔒 ローカルと無料が基本

文字起こし（Apple Silicon 上の Whisper）、音楽生成（ACE-Step 1.5、MIT）、ffmpeg、OpenCV、librosa は、すべてお使いのコンピューター上で動きます。サブスクリプションも、従量課金のクレジットも、透かしもありません。動画ファイルはローカルで処理されます。エージェントのモデルが見るのは文字起こしと小さなコンタクトシートだけで、動画ファイルそのものは見ません。クラウドサービス（Groq や OpenAI の文字起こし、YouTube API）は任意です。

## 📚 動画スキル全 21 種

どのスキルも単体で動き、`.edit/` フォルダ内のプレーンな JSON ファイルでデータを共有します。1 つだけでも、いくつかでも、全部でも使えます。

<details>
<summary><b>全スキルを表示</b></summary>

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
| 公開 | [`youtube-metadata`](skills/media/youtube-metadata) | 完成した動画からタイトル案、チャプターとクレジット入りの説明、タグ、カテゴリ、各種設定を作ります。YouTube の制限を確認し、OK を待ちます |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 動画の中で特に力のある実際のフレームから、サムネイルを 1〜3 枚。タイトルを補う大きな文字を入れ、スマホとサイドバーのサイズで読めるかを確認します |
| | [`video-localize`](skills/media/video-localize) | 動画の内容と視聴者から言語を提案し、字幕、タイトル、説明、サムネイルの文字を翻訳します |
| | [`youtube-publish`](skills/media/youtube-publish) | 承認済みのメタデータ、他言語版、サムネイル、字幕、再生リストを YouTube の動画に書き込みます。先にすべての API 呼び出しとそのクォータを見せます |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 視聴維持率が落ちた箇所を、シーン・クリップ・セリフに対応づけます。次の動画への教訓を残します |

</details>

## 🧰 このリポジトリのほかのスキル

| スキル | できること |
| --- | --- |
| [`buyback-analyzer`](https://github.com/nickhuangcyh/skills/tree/main/skills/finance/buyback-analyzer) | SEC EDGAR から米国企業の新しい自社株買いをスキャンして規模を見積もり、会社が本当に買うのか、割安に見えるのかを確認し、短期のイベントと長期の価値をスコア化します。*リサーチ専用で、投資助言ではありません。* |
| [`threads-post-coach`](https://github.com/nickhuangcyh/skills/tree/main/skills/social/threads-post-coach) | Threads が投稿をおすすめする仕組みについての Meta 自身の説明に基づき、Threads の投稿と返信をレビュー、書き直し、下書きします。あなたの体験をでっち上げることはありません。 |

インストール方法は同じです：`npx skills add nickhuangcyh/skills --skill buyback-analyzer`、または Claude Code の `finance-skills` / `social-skills` プラグインとして。

## 🛠️ 必要なもの

| 用途 | インストールするもの |
| --- | --- |
| スクリプトを持つすべてのスキル | [uv](https://docs.astral.sh/uv/)（スクリプトは PEP 723 形式で、依存関係は自前で解決します） |
| 動画スキル | [ffmpeg](https://ffmpeg.org/)。macOS では、字幕の焼き込み、タイムコード、HDR フィルタのために `brew install ffmpeg-full` を使ってください |
| 場所カード | Node.js ≥ 22.19（HyperFrames は `npx` 経由で動きます） |
| ルートマップ | オフスクリーン OpenGL 3.3 に対応した GPU（Apple Silicon の Mac ならどれでも可） |
| 音楽生成 | Apple Silicon または NVIDIA GPU。ACE-Step 1.5 用にディスク容量が約 13 GB |

各スキルには `scripts/check_setup.py` があり、足りないものを正確に教えてくれます。動画スキルは、RAM 16 GB の Apple Silicon を基準にチューニングしています。

## ❓ よくある質問

**どのエージェントで使えますか？** Claude Code で開発・テストしていて、上の作品も Claude Code で作りました。スキルはオープンな [Agent Skills](https://github.com/vercel-labs/skills) 形式に従っているので、Cursor、Codex など、この形式に対応したエージェントでも読み込めます。

**登山の動画専用ですか？** いいえ。カメラに向かって話す映像や、場所を見せる映像なら何でも使えます：旅行、vlog、現地の紹介など。GPX の地図と場所カードはオプションです。

**素材はアップロードされますか？** いいえ。重い処理はローカルで動きます。エージェントのモデルが見るのは文字起こしと小さなコンタクトシートで、動画ファイルは見ません。

**Mac は必要ですか？** 動画スキルは Apple Silicon 向けにチューニングしています。ほとんどのスクリプトは uv と ffmpeg が動く環境ならどこでも動きます（CI は Linux で実行）。ルートマップには OpenGL 3.3、音楽生成には Apple Silicon か NVIDIA GPU が必要です。

**編集の仕上げは自分でできますか？** はい。いつでも DaVinci Resolve、Final Cut Pro、Premiere Pro、CapCut に書き出して、そこから続けられます。

## 💬 コミュニティ

- 🎬 **これで作品を作ったら？** [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions) でぜひ共有してください。見てみたいです。
- ▶️ ほかの作品は [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh) で
- 🧵 制作の裏側は [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh) で

コントリビューションを歓迎します。リポジトリの構成とスキルの追加方法は [CONTRIBUTING.md](CONTRIBUTING.md) を見てください。

## 📄 ライセンス

[MIT](LICENSE) © 2026 Nick Huang。サードパーティのツールはそれぞれのライセンスに従います：ffmpeg、Whisper、ACE-Step 1.5（MIT）、HyperFrames（Apache-2.0）ほか。

<div align="center">

このスキルが編集の夜を 1 つ節約できたなら、⭐ をいただけると、ほかのクリエイターが見つけやすくなります。

</div>
