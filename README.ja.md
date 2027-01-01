<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語** · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# cutmatic

### 監督はあなた。編集はエージェント。

撮りっぱなしの素材フォルダを、完成した vlog に。<br>
直したいところを言葉で伝えると、その場でタイムラインが変わります。

<img src="assets/demo/studio-demo.gif" alt="実際の編集を画面録画したもの：ひと言で始まり、エージェントが日本旅行の 534 クリップをすべて聞いて見て、構成案を出し、ラフカットがタイムライン上で1日ずつ伸びていく。「この雪景色をもう少し長く」でクリップが伸び、「音楽を少し小さく」で音楽が下がり、最後に字幕、音楽、場所カードが入る" width="100%"><br>
<sub>実際の編集を画面録画したものです（画面とチャットは中国語）。素材は日本旅行の 534 クリップ。待ち時間は早送りしています。</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**534 クリップ → 日本 5 日間の旅を 23 分の 4K 作品に。**<br>
短めの作品（<a href="https://youtu.be/_uz3DvLbr9I">187 クリップから 12 分</a>）は約 1 時間でした。<br>
エージェントの作業が 30 分、私の修正指示が 30 分。手作業では 6〜18 時間かかっていました。

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film-ja.jpg" alt="作品を見る：北陸、紅葉の旅がまさかの雪に" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">できあがった作品を見る</a>（23:11、4K）</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-動画スキル全-25-種)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-ここから始める)

</div>

## 🎛️ Studio：自分でドラッグ、または話すだけ

<img src="assets/demo/studio.jpg" alt="Studio：上に映像と字幕、下にシーン、場所カード、字幕、B-roll、声、音楽が並ぶタイムライン" width="100%">

*「Studio を開いて」* と言えば、編集が Chrome で開き、すぐに再生できます。動くのはあなたのコンピューターの中だけで、書き出すまでレンダリングはしません。

- **自分の手で。** クリップを伸ばす、分割する、削除する、移動する、ショットを差し替える。字幕や場所カードを直接書き換え、BGM を下げる。結果はすぐに見て聞けます。
- **話して。** クリップを選んで、エージェントに *「話し終わるまで伸ばして」* と伝えます。目の前で同じタイムラインが変わり、取り消しも共通です。
- **書き出しは最後に一度。** 音楽、ミックス、レンダリング、品質チェックをまとめて実行し、変わった部分だけを作り直します。12 分の作品でクリップを 1 つ変えたあとの 1080p の再書き出しは、3 分かかりませんでした。その間も編集を続けられます。

## ⏱️ ビフォー・アフター

同じ [12 分の登山動画](https://youtu.be/_uz3DvLbr9I)を、187 クリップから M1 Pro の MacBook Pro で編集しました。

| ステップ | 手作業 | cutmatic を使うと |
| --- | --- | --- |
| 素材を見る | すべてのクリップをスクラブしてメモを取る | エージェントがすべてのショットを読み込み、文字起こしし、説明する |
| ラフカット | タイムライン上で何時間も | エージェントがストーリーとカットを提案。あなたは話して修正を伝える |
| 音楽と音 | 曲を探し、音量を調整し続ける | ライブラリから曲を合わせるか生成。話し声の下では音楽をダッキング、−14 LUFS |
| 字幕と場所カード | 1 行ずつ入力してタイミングを合わせる | 単語タイミングから作成。場所カードと 3D ルートマップは GPX から |
| カラーと書き出し | log 素材を変換し、レンダリングし、チェック | HLG と D-Log M をトーンマッピング、4K レンダリング、自動 QC |
| YouTube | タイトル、チャプター、翻訳を書いてアップロード | 下書きを用意して OK を待ち、ワンステップで動画に書き込む |
| **合計** | **2〜4 日かけて 6〜18 時間** | **約 1 時間。その半分はエージェントが一人で作業** |

## 🚀 ここから始める

**コーディングエージェントを使ったことがない？** コードを書く必要はありません。コマンドを 2 つ一度だけ入力したら、あとは話しかけるだけです。

**1. エージェントを用意する。** どれか 1 つで構いません。どれも cutmatic で作品を 1 本まるごと作った実績があり、それぞれ各社の月額 20 ドルのプランで動きました：

| エージェント | プラン |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. cutmatic をインストールする。** ターミナルを開いて貼り付けます：

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

1 行目で動画ツールをインストールします（[Homebrew](https://brew.sh) が必要です）。2 行目でスキルをエージェントに追加します。

**3. 素材フォルダでエージェントを開き、どんな作品にしたいかを伝える。**

```bash
cd ~/Movies/my-hike
claude        # or: codex, gemini
```

> *「このフォルダを vlog に編集して。日帰りハイキングだから 10〜15 分にまとめて、最初に短いティザーを入れて。GPX はフォルダに入ってる。」*

エージェントはすべてのクリップを読み込み、あなたが話した内容を文字起こしし、すべてのショットに目を通します。そのうえで、ストーリーの構成案を持って戻ってきます。あなたが OK を出すまで、何もカットされません。

<details>
<summary>その他のインストール方法</summary>

**Claude Code プラグインとして：**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**`npx skills` のその他のオプション：**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 これを作った理由

私は山歩きが好きで、トレイルを最初から最後までポケットカメラで撮っています。撮影は 1 日で終わります。でも編集には 2〜4 日分の夜がかかり、素材はたまる一方でした。

欲しかったのは、アプリが自分のやり方で動画を*作ってくれる*ことではありません。指示を出せる編集者でした。素材を全部見て、最初のカットを作り、人と同じように修正指示を受けてくれる存在です。そこで Agent Skills で作りました。[この 12 分の登山動画](https://youtu.be/_uz3DvLbr9I)がその成果の一つです。修正指示はすべてふだんの中国語で出し、編集ソフトは一度も開いていません。

## 🎬 しくみ

アシスタントエディターと同じように動きます。作業はエージェントが進め、判断するのは 4 つのゲートでのあなたです。

1. **エージェントが素材をすべて見る。** 各クリップ（長さ、回転、GPS、Rec.709 / HLG / D-Log M）を読み取り、カット点を見つけ、シャープさと手ブレをスコア化し、すべての言葉をタイムスタンプ付きで文字起こしし、すべてのショットを説明します。
2. **ゲート 1 · 構成案。** シーン、ティザー、音楽プラン、そしてカットをあなたの話に合わせるか映像に合わせるか。ストーリーの全体像が届きます。カットが始まる前に変更できます。
   > *「トイレ、自販機、生態池の分かれ道も戻して。」*
3. **ゲート 2 · ラフカット。** すべてのシーンとショットに番号が付いた最初のカットなので、どこでも番号で指させます。Studio ですぐに再生するか、簡易レンダリングの動画で確認します。修正を伝え、納得いくまで繰り返します。登山動画では 7 回やり取りしました。
   > *「c002：水牛の水浴びの後ろで通行人が咳をしている。咳が入っていない部分を使って。」*<br>
   > *「c096 は音が小さすぎるし、『ここで雨宿り』が途中で切れている。最後まで入れて。」*
4. **ゲート 3 · 字幕。** Studio で字幕をクリックして直すか、字幕 1 つにつき 1 行の `review.md` を編集します。Whisper が知りようのない地名など、どの言葉でも直せます。修正は話された言葉にひもづくので、カットし直しても消えません。
5. **ゲート 4 · 完成版。** 音楽、ミックス、場所カード、字幕が入った全編を、Studio か 1080p プレビューで確認します。
   > *「BGM がちょっと大きい。」*
6. **完了。** エージェントが 4K の完成版をレンダリングし、チェックします（ラウドネス、ピーク、黒画面やフリーズ、字幕の読む速さ）。編集をお使いの編集ソフトに書き出せるほか、あなたの指示があれば YouTube に公開します。

上の修正指示は本物で、登山動画を作ったセッションでのやり取りを翻訳したものです。

## ✨ できること

- **話して修正、何度でも。** ワンクリック生成ではありません。どこがよくないかを自分の言葉で伝えれば、次のカットで直ります。カットは言葉と言葉の間に入ります。フィラー、言い淀み、言い直しは取り除きます（最後のテイクを残します）。トークには B-roll を重ね、冒頭にはティザーを置きます。
- **あなたの作品を、あなたの編集ソフトで。** いつでも、フレーム精度でステムを分けたプロジェクトを DaVinci Resolve、Final Cut Pro、Premiere Pro、CapCut に書き出せます。仕上げはそちらで行っても構いません。
- **あなたのコンピューターで動き、追加のサブスクリプションは不要。** クレジットも、透かしも、アップロードもありません。重い処理はローカルで動きます。
- **素材から次の動画まで、パイプライン全体を。**
  - *どの視聴者にも字幕を：* 元の単語タイミングから 1 行の SRT 字幕を作り、言語ごとに行の長さと読む速さを合わせて翻訳します。
  - *映像に合う音楽：* 手持ちのライブラリから、テンポ、セクション、本当の終わり方を見て曲を合わせます。または ACE-Step 1.5 で Mac 上にインスト曲を生成。クレジット表記は不要です。
  - *しっかり聞ける音：* 声は軽くクリーンアップ、話し声の下では音楽を 18 dB ダッキング、YouTube 向けに −14 LUFS。レンダリングのたびに計測します。
  - *GPX から地図と場所カードを：* 区間ごとの 3D 地形ルートアニメーションと、実際の標高と距離を示す場所カード。
  - *ワンステップで公開：* 選んだすべての言語のタイトル、説明、チャプター、サムネイル、字幕を、あなたの承認後に YouTube Data API で動画に書き込みます。
  - *次の 1 本のために学ぶ：* YouTube Analytics の視聴維持率、総再生時間、視聴者層を、視聴者が離れたシーン、クリップ、言葉に正確に対応づけ、次の動画への提案を返します。

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="エージェントが説明したショットのコンタクトシート" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="シーン、ショット、タイムコードを焼き込んだラフカットの画面" width="100%"> |
| エージェントがすべてのショットを見る | ラフカット：番号でどのショットでも指せる |
| <img src="assets/demo/route-map.jpg" alt="GPX トラックから作った 3D 地形ルートアニメーション" width="100%"> | <img src="assets/demo/place-card.jpg" alt="山の展望スポットの名前と標高を表示した場所カード" width="100%"> |
| GPX から作る 3D ルートマップ<br><sub>Line © OpenStreetMap contributors</sub> | 実際の標高入りの場所カード |

**1本の動画に、言語ごとのサムネイル。** `video-localize` がサムネイルの文字を翻訳し、`video-thumbnail` が描き込むので、視聴者は自分の言語でタイトルを読めます。

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>ほかの 6 言語</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 ほかとの違い

| | ワンクリック自動編集アプリ | 文字起こしベースの編集ソフト | cutmatic |
| --- | --- | --- | --- |
| カットを決めるのは | アプリ（テンプレートから） | あなた（テキスト上で 1 行ずつ） | エージェントが提案し、あなたが 4 つのゲートで承認 |
| 変更のしかた | 再生成するか、手で直す | テキストを編集し、タイムラインで微調整 | 話すだけ：*「c096 が途中で切れている。最後まで入れて。」* または Studio で自分でドラッグ |
| 素材の行き先 | クラウドにアップロードされることが多い | アプリ次第 | あなたのコンピューターから出ない |
| 費用 | サブスクリプションかクレジット | サブスクリプション | すでに持っているかもしれない AI プラン。ツールは無料 |
| ほかのソフトで仕上げる | アプリから出られないことが多い | アプリ次第 | Resolve、Final Cut、Premiere、CapCut に、ステムつきで |

## 🔒 ローカルと無料が基本

文字起こし（Apple Silicon 上の Whisper）、音楽生成（ACE-Step 1.5、MIT）、ffmpeg、OpenCV、librosa は、すべてお使いのコンピューター上で動きます。サブスクリプションも、従量課金のクレジットも、透かしもありません。動画ファイルはローカルで処理されます。エージェントのモデルが見るのは文字起こしと小さなコンタクトシートだけで、動画ファイルそのものは見ません。クラウドサービス（Groq や OpenAI の文字起こし、YouTube API）は任意です。

## 📚 動画スキル全 25 種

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
| 制作 | [`vlog-director`](skills/media/vlog-director) | 編集担当：構成案、フレーム精度のタイムライン（単語と単語の間でカット、フィラー除去、トークに重ねる B-roll、ティザー）、映像ロックまでの修正対応、4 つのゲート。使わなかった発言も一覧にします |
| | [`video-captions`](skills/media/video-captions) | ロックしたカットから 1 行字幕を作ります。改行は単語の境界で行い、あなたの修正は再カットしても保持されます。出力は SRT |
| | [`music-generate`](skills/media/music-generate) | ライブラリに合う曲がないときに、ACE-Step 1.5（MIT）でインスト曲をローカル生成します。クレジット不要 |
| | [`audio-master`](skills/media/audio-master) | 軽めの声のクリーンアップ、話し声の下で音楽を 18 dB ダッキング、環境音は小さめに残し、YouTube のラウドネス −14 LUFS に仕上げます |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | アニメーションする場所カード（名前と、GPX から取得した標高または距離）を、HyperFrames で透過付きにレンダリングします。カードが顔に重なりそうなときは警告します |
| | [`video-route-map`](skills/media/video-route-map) | GPX から 3D 地形のルートアニメーションを作ります。区間ごとに 1 本と全体図を 1 本、距離と標高のカウンターがリアルタイムで動きます。ノイズの多い GPX は先になめらかにできます |
| | [`video-redact`](skills/media/video-redact) | 選んだクリップの顔（ナンバープレートや名札は手で囲んだ枠）にモザイク。顔を追跡し、まず確認用シートを見せ、以降の工程はモザイク済みのコピーを使う |
| | [`video-studio`](skills/media/video-studio) | 書き出しなしで編集をブラウザですぐ再生し、その場で直せる：クリップをドラッグ、字幕を打ち直す、BGM を下げる、カットを差し替える。エージェントも同じタイムラインを編集し、取り消しは共通。書き出しは納得してから一度だけ。動作は手元のパソコンだけ（Chrome） |
| 納品 | [`video-render`](skills/media/video-render) | ラフカット、1080p プレビュー、フル解像度の完成版。変更したセグメントだけを再レンダリングします |
| | [`video-qc`](skills/media/video-qc) | 技術的な検収：ラウドネス、トゥルーピーク、クリッピング、黒画面やフリーズ、尺、字幕の長さと読む速さ。何も変更しません。作品の好きな範囲のコンタクトシートも作れます |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve の `.otio`、Final Cut Pro の `.fcpxml`、Premiere Pro の `.xml`。ステム、J/L cut、マーカー、SRT つき |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *実験的：* 新しい CapCut デスクトップのドラフトを書き出します。あなた自身のドラフトには一切触れません |
| 公開 | [`youtube-metadata`](skills/media/youtube-metadata) | 完成した動画からタイトル案、チャプターとクレジット入りの説明、タグ、カテゴリ、各種設定を作ります。YouTube の制限を確認し、OK を待ちます |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 動画の中で特に力のある実際のフレームから、サムネイルを 1〜3 枚。タイトルを補う大きな文字を入れ、スマホとサイドバーのサイズで読めるかを確認します。顔がはっきり写ったフレームを並べ、使う顔を選べます |
| | [`video-localize`](skills/media/video-localize) | 動画の内容と視聴者から言語を提案し、字幕、タイトル、説明、サムネイルの文字を翻訳します |
| | [`video-shorts`](skills/media/video-shorts) | 完成した本編から縦型の Shorts / リールを 2〜3 本演出：1 本に 1 つのフック、4:3・16:9 の枠に収めた映像、焼き込みのタイトルと字幕、本編へ誘導する締めの一言、カバー画像と Instagram 版 |
| | [`youtube-publish`](skills/media/youtube-publish) | 承認済みのメタデータ、他言語版、サムネイル、字幕、再生リストを YouTube の動画に書き込みます。先にすべての API 呼び出しとそのクォータを見せます。Shorts の情報更新と予約投稿も |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 視聴維持率が落ちた箇所を、シーン・クリップ・セリフに対応づけます。次の動画への教訓を残します |
| | [`vlog-retro`](skills/media/vlog-retro) | 編集セッション（あなたの修正、エラー、手作業になった工程）を振り返り、学びを残す：次回のためのチャンネル・シリーズ設定と、スキルの修正 |

</details>

## 🛠️ 必要なもの

| 用途 | インストールするもの |
| --- | --- |
| 編集者と話す | エージェント 1 つ：Claude Code、Codex、Gemini CLI のいずれか。月額 20 ドル以上のプランで |
| スクリプトを持つすべてのスキル | [uv](https://docs.astral.sh/uv/)（スクリプトは PEP 723 形式で、依存関係は自前で解決します） |
| 動画スキル | [ffmpeg](https://ffmpeg.org/)。macOS では、字幕の焼き込み、タイムコード、HDR フィルタのために `brew install ffmpeg-full` を使ってください |
| 場所カード | Node.js ≥ 22.19（HyperFrames は `npx` 経由で動きます） |
| Studio | [Google Chrome](https://www.google.com/chrome/) |
| ルートマップ | オフスクリーン OpenGL 3.3 に対応した GPU（Apple Silicon の Mac ならどれでも可） |
| 音楽生成 | Apple Silicon または NVIDIA GPU。ACE-Step 1.5 用にディスク容量が約 13 GB |

各スキルには `scripts/check_setup.py` があり、足りないものを正確に教えてくれます。動画スキルは、RAM 16 GB の Apple Silicon を基準にチューニングしています。

## ❓ よくある質問

**コードが書ける必要はありますか？** いいえ。インストール時にコマンドを 2 つ一度貼り付けるだけです。そのあとはふだんの言葉で、あなた自身の言語でエージェントに話しかけます。

**費用はどれくらい？** 使うエージェントの月額 20 ドルのプラン（Claude Pro、ChatGPT Plus、Google AI Pro）で、すでに契約しているかもしれません。それ以外はすべて無料で、お使いのコンピューター上で動きます。

**どれくらい時間がかかりますか？** [12 分の登山動画](https://youtu.be/_uz3DvLbr9I)は M1 Pro の MacBook Pro で約 1 時間でした。エージェントの作業が 30 分、私が確認して修正を伝えるのが 30 分です。手作業では 2〜4 日かけて 6〜18 時間かかっていました。

**どのエージェントで使えますか？** Claude Code、Codex、Gemini CLI のそれぞれで、作品を 1 本まるごと作った実績があります。スキルはオープンな [Agent Skills](https://github.com/vercel-labs/skills) 形式に従っているので、この形式に対応したほかのエージェントでも動くかもしれません。

**登山の動画専用ですか？** いいえ。カメラに向かって話す映像や、場所を見せる映像なら何でも使えます：旅行、vlog、現地の紹介など。GPX の地図と場所カードはオプションです。

**素材はアップロードされますか？** いいえ。重い処理はローカルで動きます。エージェントのモデルが見るのは文字起こしと小さなコンタクトシートで、動画ファイルは見ません。

**Mac は必要ですか？** 動画スキルは Apple Silicon 向けにチューニングしています。ほとんどのスクリプトは uv と ffmpeg が動く環境ならどこでも動きます（CI は Linux で実行）。ルートマップには OpenGL 3.3、音楽生成には Apple Silicon か NVIDIA GPU が必要です。

**編集の仕上げは自分でできますか？** はい。Studio でドラッグ、トリミング、字幕の修正ができます。いつでも DaVinci Resolve、Final Cut Pro、Premiere Pro、CapCut に書き出して、そこから続けることもできます。

## 💬 コミュニティ

- 🎬 **これで作品を作ったら？** [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions) でぜひ共有してください。見てみたいです。
- ▶️ ほかの作品は [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh) で
- 🧵 制作の裏側は [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh) で

コントリビューションを歓迎します。リポジトリの構成とスキルの追加方法は [CONTRIBUTING.md](CONTRIBUTING.md) を見てください。

<sub>自社株買いアナライザーや Threads 投稿コーチなど、ほかのスキルをお探しですか？ [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills) にあります。</sub>

## 📄 ライセンス

[MIT](LICENSE) © 2026 Nick Huang。サードパーティのツールはそれぞれのライセンスに従います：ffmpeg、Whisper、ACE-Step 1.5（MIT）、HyperFrames（Apache-2.0）ほか。

<div align="center">

cutmatic が編集の夜を 1 つ節約できたなら、⭐ をいただけると、ほかのクリエイターが見つけやすくなります。

</div>
