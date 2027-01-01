<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어** · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# cutmatic

### 연출은 당신이, 편집은 에이전트가.

촬영 원본 폴더를 완성된 브이로그로.<br>
바꾸고 싶은 곳을 말하면 타임라인이 바로 바뀝니다.

<img src="assets/demo/studio-demo.gif" alt="실제 편집을 화면 녹화한 영상: 한 문장으로 시작하면 에이전트가 일본 여행 클립 534개를 모두 듣고 보고, 구성안을 먼저 보여 준 뒤, 첫 컷이 타임라인에서 하루씩 자라난다. 눈 풍경을 더 길게 해 달라고 하면 클립이 길어지고, 음악을 조금 줄여 달라고 하면 음악이 작아지며, 마지막으로 자막, 음악, 장소 카드가 들어간다" width="100%"><br>
<sub>실제 편집을 화면 녹화한 영상입니다(화면과 대화는 중국어). 소재는 일본 여행 클립 534개이고, 기다리는 시간은 빨리 감았습니다.</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**클립 534개 → 일본 5일 여행을 담은 23분짜리 4K 영상.**<br>
더 짧은 영상(<a href="https://youtu.be/_uz3DvLbr9I">클립 187개로 만든 12분</a>)은 약 한 시간이 걸렸습니다.<br>
에이전트가 작업한 30분, 제가 수정 의견을 준 30분. 직접 편집하면 6~18시간이 걸렸습니다.

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film-ko.jpg" alt="영상 보기: 일본 호쿠리쿠, 단풍 여행이 눈 여행으로" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">이렇게 만든 영상 보기</a> (23:11, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-영상-스킬-25개-전체)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-여기서-시작하세요)

</div>

## 🎛️ Studio: 직접 끌거나, 말로 하거나

<img src="assets/demo/studio.jpg" alt="Studio: 위에는 화면과 자막, 아래에는 장면, 장소 카드, 자막, B-roll, 목소리, 음악이 있는 타임라인" width="100%">

*"Studio 열어 줘"* 라고 하면 편집본이 Chrome에서 열리고 바로 재생됩니다. 내 컴퓨터에서만 돌아가며, 내보내기 전에는 렌더링하지 않습니다.

- **직접.** 클립을 늘리고, 자르고, 지우고, 옮기고, 샷을 바꾸세요. 자막과 장소 카드를 바로 고치고 음악을 줄일 수 있습니다. 결과는 바로 보이고 들립니다.
- **말로.** 클립을 고르고 에이전트에게 *"말이 끝날 때까지 늘려 줘"* 라고 하세요. 보는 앞에서 같은 타임라인을 고치고, 실행 취소도 함께 씁니다.
- **내보내기는 마지막에 한 번.** 음악, 믹싱, 렌더링, 품질 검사가 한 번에 돌아가고 바뀐 부분만 다시 만듭니다. 12분짜리 영상에서 클립 하나를 바꾼 뒤 1080p로 다시 내보내는 데 3분이 안 걸렸습니다. 그동안에도 계속 편집할 수 있습니다.

## ⏱️ 전과 후

같은 [12분짜리 등산 영상](https://youtu.be/_uz3DvLbr9I), 클립 187개, M1 Pro MacBook Pro에서 편집했습니다.

| 단계 | 직접 편집 | cutmatic 사용 |
| --- | --- | --- |
| 촬영본 보기 | 모든 클립을 훑어보며 메모 | 에이전트가 모든 샷을 읽고, 전사하고, 묘사 |
| 러프 컷 | 타임라인에서 몇 시간 | 에이전트가 스토리와 컷을 제안하고, 당신은 말로 수정 의견을 줌 |
| 음악과 사운드 | 곡을 찾고, 레벨을 일일이 조절 | 내 라이브러리에서 곡을 맞추거나 생성, 말소리 아래로 음악 덕킹, −14 LUFS |
| 자막과 장소 카드 | 한 줄씩 입력하고 타이밍 맞추기 | 단어 타이밍으로 생성. 장소 카드와 3D 경로 지도는 GPX로 |
| 색 보정과 내보내기 | 로그 영상 변환, 렌더링, 확인 | HLG와 D-Log M 톤 매핑, 4K 렌더링, 자동 QC |
| YouTube | 제목, 챕터, 번역 작성 후 업로드 | 초안을 만들어 OK를 받은 뒤 한 번에 영상에 반영 |
| **합계** | **2~4일에 걸쳐 6~18시간** | **약 1시간, 그중 절반은 에이전트 혼자 작업** |

## 🚀 여기서 시작하세요

**코딩 에이전트를 써 본 적이 없나요?** 코딩은 몰라도 됩니다. 명령어 두 줄을 한 번 입력하고, 그다음은 말로 하면 됩니다.

**1. 에이전트를 준비하세요.** 아래 중 무엇이든 됩니다. 모두 각 회사의 월 $20 요금제로 cutmatic과 함께 영상 한 편을 끝까지 만들어 냈습니다.

| 에이전트 | 요금제 |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. cutmatic을 설치하세요.** 터미널을 열고 붙여 넣으세요.

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

첫 줄은 영상 도구를 설치합니다([Homebrew](https://brew.sh) 필요). 둘째 줄은 에이전트에 스킬을 추가합니다.

**3. 촬영 원본 폴더에서 에이전트를 열고, 어떤 영상인지 말해 주세요.**

```bash
cd ~/Movies/my-hike
claude        # or: codex, gemini
```

> *"이 폴더를 브이로그로 편집해 줘. 당일치기 등산이고, 10~15분 길이로 맞추고 시작은 짧은 티저로 해 줘. GPX는 폴더 안에 있어."*

에이전트는 모든 클립을 읽고, 당신이 한 말을 전사하고, 모든 샷을 살펴봅니다. 그런 다음 스토리 아웃라인을 가지고 돌아옵니다. 당신이 OK하기 전까지는 아무것도 자르지 않습니다.

<details>
<summary>다른 설치 방법</summary>

**Claude Code 플러그인으로 설치:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**`npx skills` 옵션 더 보기:**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 이걸 만든 이유

저는 등산을 하고, 포켓 카메라로 등산로 전체를 찍습니다. 촬영은 하루면 끝나지만, 편집에는 2~4일 동안 저녁 시간을 써야 해서 찍어 둔 영상이 계속 쌓여만 갔습니다.

영상을 알아서 *대신* 만들어 주는, 그것도 자기 방식대로 만드는 앱은 원하지 않았습니다. 제가 연출할 수 있는 편집자가 필요했습니다. 모든 걸 다 보고, 첫 컷을 만들고, 사람처럼 수정 의견을 받아 주는 편집자요. 그래서 Agent Skills로 직접 만들었습니다. [이 12분짜리 등산 영상](https://youtu.be/_uz3DvLbr9I)이 그 결과 중 하나입니다. 수정 의견은 전부 평소 말투의 중국어로 줬고, 편집 프로그램은 한 번도 열지 않았습니다.

## 🎬 작동 방식

어시스턴트 편집자와 일하는 것과 같습니다. 일은 에이전트가 합니다. 결정은 네 번의 게이트에서 당신이 내립니다.

1. **에이전트가 모든 걸 봅니다.** 각 클립(길이, 회전, GPS, Rec.709 / HLG / D-Log M)을 읽고, 컷 지점을 찾고, 선명도와 흔들림을 점수화하고, 모든 단어를 타임스탬프와 함께 전사하고, 모든 샷을 묘사합니다.
2. **게이트 1 · 아웃라인.** 스토리를 받아 봅니다. 장면, 티저, 음악 계획, 그리고 컷이 당신의 말을 따라갈지 화면을 따라갈지. 컷 편집이 시작되기 전에 얼마든지 바꿀 수 있습니다.
   > *"화장실, 자판기, 생태 연못 갈림길은 다시 넣어 줘."*
3. **게이트 2 · 러프 컷.** 모든 장면과 샷에 번호가 붙은 첫 컷이라 어디든 짚어서 말할 수 있습니다. Studio에서 바로 재생하거나 빠르게 렌더링한 영상으로 보세요. 수정 의견을 주고, 마음에 들 때까지 반복하세요. 등산 영상은 7번 오갔습니다.
   > *"c002: 물소가 목욕하는 장면 뒤로 지나가던 사람 기침 소리가 들어가. 기침 없는 부분을 써 줘."*<br>
   > *"c096은 소리가 너무 작고, '여기서 비 피하는 중'이 잘려. 통째로 살려 줘."*
4. **게이트 3 · 자막.** Studio에서 자막을 클릭해 고치거나, 자막 하나당 한 줄인 `review.md`를 고치세요. Whisper가 알 리 없는 지명 같은 단어를 무엇이든 고칠 수 있습니다. 수정 내용은 실제로 말한 단어에 묶여 있어서 다시 컷 편집해도 유지됩니다.
5. **게이트 4 · 최종본.** 음악, 믹싱, 장소 카드, 자막이 들어간 전체 영상을 Studio나 1080p 미리보기로 봅니다.
   > *"배경 음악이 조금 커."*
6. **완료.** 에이전트가 4K 최종본을 렌더링하고 검사합니다(음량, 피크, 검은 화면이나 멈춘 화면, 자막 읽기 속도). 편집 내용을 당신이 쓰는 편집 프로그램으로 내보낼 수 있고, 당신이 말하면 YouTube에 게시합니다.

위의 수정 의견은 실제로 준 것이며, 등산 영상을 만든 세션에서 번역해 옮겼습니다.

## ✨ 얻을 수 있는 것

- **말로 주는 수정 의견, 필요한 만큼 몇 번이든.** 원클릭 생성이 아닙니다. 무엇이 문제인지 당신의 말로 이야기하면, 다음 컷에서 고쳐집니다. 컷은 단어와 단어 사이에서 이루어집니다. 군말, 말더듬, 다시 말하기는 빠지고(마지막 테이크가 남습니다), 말하는 장면 위로 B-roll이 덮이고, 티저로 영상이 시작됩니다.
- **내 영상, 내 편집 프로그램.** 언제든 프레임 단위로 정확한 프로젝트를 스템과 함께 DaVinci Resolve, Final Cut Pro, Premiere Pro, CapCut으로 내보냅니다. 원하면 마무리는 거기서 해도 됩니다.
- **내 컴퓨터에서, 추가 구독 없이.** 크레딧도, 워터마크도, 업로드도 없습니다. 무거운 작업은 로컬에서 돌아갑니다.
- **촬영본부터 다음 영상까지, 파이프라인 전체.**
  - *모든 시청자를 위한 자막:* 원래 단어 타이밍으로 한 줄 SRT 자막을 만들고, 언어마다 줄 길이와 읽기 속도를 맞춰 번역합니다.
  - *어울리는 음악:* 내 음악 라이브러리에서 템포, 구간, 진짜 끝맺음을 기준으로 곡을 맞춥니다. 또는 내 Mac에서 ACE-Step 1.5로 연주곡을 생성합니다. 출처 표기도 필요 없습니다.
  - *믿을 수 있는 사운드:* 가벼운 목소리 정리, 말소리 아래에서 음악을 18 dB 낮추는 덕킹, YouTube용 −14 LUFS. 렌더링할 때마다 측정합니다.
  - *GPX로 만드는 지도와 장소 카드:* 구간마다 3D 지형 경로 애니메이션을, 그리고 실제 고도와 거리를 보여 주는 장소 카드를 만듭니다.
  - *한 번에 게시:* 당신이 고른 모든 언어의 제목, 설명, 챕터, 썸네일, 자막을 승인 후 YouTube Data API로 YouTube 영상에 씁니다.
  - *다음 영상을 위한 학습:* YouTube Analytics의 시청 지속률, 시청 시간, 시청자 데이터를 시청자가 떠난 정확한 장면, 클립, 대사에 연결하고, 다음 영상을 위한 제안을 줍니다.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="에이전트가 묘사한 샷들의 컨택트 시트" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="장면, 샷, 타임코드가 입혀진 러프 컷 프레임" width="100%"> |
| 에이전트가 모든 샷을 살펴봅니다 | 러프 컷: 번호로 어떤 샷이든 짚어서 말하기 |
| <img src="assets/demo/route-map.jpg" alt="GPX 트랙으로 만든 3D 지형 경로 애니메이션" width="100%"> | <img src="assets/demo/place-card.jpg" alt="산 위 전망 지점의 이름과 고도를 보여 주는 장소 카드" width="100%"> |
| GPX로 만든 3D 경로 지도<br><sub>Line © OpenStreetMap contributors</sub> | 실제 고도가 표시된 장소 카드 |

**영상 하나, 언어마다 썸네일 하나.** `video-localize`가 썸네일 문구를 번역하고 `video-thumbnail`이 그려 넣어서, 시청자는 자기 언어로 된 제목을 봅니다.

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>다른 6개 언어</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 무엇이 다른가

| | 원클릭 자동 편집 앱 | 전사 기반 편집기 | cutmatic |
| --- | --- | --- | --- |
| 컷을 누가 정하나 | 앱이 템플릿으로 | 당신이 텍스트에서 한 줄씩 | 에이전트가 제안하고, 당신이 네 번의 게이트에서 승인 |
| 어떻게 고치나 | 다시 생성하거나 직접 수정 | 텍스트를 고친 뒤 타임라인에서 미세 조정 | 말로: *"c096이 잘려. 통째로 살려 줘."* 또는 Studio에서 직접 끌기 |
| 촬영본은 어디로 가나 | 클라우드에 업로드되는 경우가 많음 | 앱에 따라 다름 | 내 컴퓨터에 그대로 |
| 비용 | 구독 또는 크레딧 | 구독 | 이미 쓰고 있을지도 모를 AI 요금제. 도구는 무료 |
| 다른 곳에서 마무리 | 앱에 갇히는 경우가 많음 | 앱에 따라 다름 | Resolve, Final Cut, Premiere, CapCut, 스템 포함 |

## 🔒 로컬과 무료가 우선

전사(Apple Silicon의 Whisper), 음악 생성(ACE-Step 1.5, MIT), ffmpeg, OpenCV, librosa 모두 내 컴퓨터에서 돌아갑니다. 구독도, 크레딧도, 워터마크도 없습니다. 영상 파일은 로컬에서 처리됩니다. 에이전트의 모델이 보는 건 전사본과 작은 컨택트 시트뿐이며, 영상 파일은 절대 보지 않습니다. 클라우드 서비스(Groq나 OpenAI 전사, YouTube API)는 선택 사항입니다.

## 📚 영상 스킬 25개 전체

각 스킬은 단독으로 동작하고 `.edit/` 폴더의 평범한 JSON 파일을 공유합니다. 그래서 하나만 써도, 몇 개만 골라 써도, 전부 써도 됩니다.

<details>
<summary><b>전체 목록 보기</b></summary>

| 단계 | 스킬 | 하는 일 |
| --- | --- | --- |
| 파악 | [`video-ingest`](skills/media/video-ingest) | 모든 클립의 길이, 프레임 레이트, 회전, 시간, GPS, 카메라 정보를 읽고, Rec.709 / HLG / D-Log M을 감지하고, 720p proxy를 만듭니다 |
| | [`video-scenes`](skills/media/video-scenes) | 컷 지점을 찾고, 긴 테이크를 나누고, 키프레임과 라벨이 붙은 컨택트 시트를 만듭니다 |
| | [`video-quality`](skills/media/video-quality) | 선명도, 흔들림, 노출, 얼굴을 점수화하고, 쓸 수 없는 샷과 긴 샷 중 가장 좋은 구간을 표시합니다 |
| | [`video-transcribe`](skills/media/video-transcribe) | 로컬 Whisper(mlx / faster-whisper) 또는 Groq로 단어 단위 타이밍이 있는 전사를 만듭니다. 용어집 힌트를 지원하고, 군말, 말더듬, 다시 말하기를 표시합니다 |
| | [`video-describe`](skills/media/video-describe) | 에이전트가 후보 샷을 모두 보고 피사체, 장소, 동작, 분위기, 샷 유형, 하이라이트 점수를 기록합니다. 몇 시간 분량의 영상은 병렬 서브에이전트로 처리합니다 |
| | [`music-library`](skills/media/music-library) | 내 음악 폴더를 분석합니다. BPM, 마디, 구간, 음량, 말소리 아래에서의 어울림, 진짜 끝맺음, 끊김 없는 루프까지. 각 음악 구간에 맞는 곡을 고르고 크레디트도 작성합니다 |
| 제작 | [`vlog-director`](skills/media/vlog-director) | 편집자 역할: 아웃라인, 프레임 단위로 정확한 타임라인(단어 사이에서 컷, 군말 제거, 말 위에 얹는 B-roll, 티저), 화면 확정까지의 수정 요청 처리, 네 번의 게이트; 빠진 말도 목록으로 보여 줍니다 |
| | [`video-captions`](skills/media/video-captions) | 확정된 컷에서 한 줄 자막을 만듭니다. 줄바꿈은 단어 경계에서 하고, 내가 고친 내용은 다시 컷 편집해도 유지됩니다. SRT 출력 |
| | [`music-generate`](skills/media/music-generate) | 라이브러리에 맞는 곡이 없을 때 ACE-Step 1.5(MIT)로 연주곡을 로컬에서 생성합니다. 출처 표기 불필요 |
| | [`audio-master`](skills/media/audio-master) | 가벼운 목소리 정리, 말소리 아래에서 음악을 18 dB 낮추는 덕킹, 환경음은 작게 유지, YouTube 음량 −14 LUFS로 맞춥니다 |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | 애니메이션 장소 카드(이름과 GPX에서 가져온 고도 또는 거리)를 HyperFrames로 투명 배경 상태로 렌더링합니다; 카드가 얼굴을 가리면 알려 줍니다 |
| | [`video-route-map`](skills/media/video-route-map) | GPX로 3D 지형 경로 애니메이션을 만듭니다. 구간마다 하나, 그리고 전체 개요 하나. 거리와 고도 카운터가 실시간으로 올라갑니다; 노이즈가 많은 GPX는 먼저 매끄럽게 다듬을 수 있습니다 |
| | [`video-redact`](skills/media/video-redact) | 선택한 클립의 얼굴(번호판·명찰은 직접 그린 박스)을 모자이크 처리. 얼굴을 추적하고 먼저 확인용 시트를 보여 주며, 이후 단계는 모자이크된 사본을 사용 |
| | [`video-studio`](skills/media/video-studio) | 렌더링 없이 편집본을 브라우저에서 바로 재생하고 그 자리에서 고칩니다: 클립 드래그, 자막 수정, 음악 줄이기, 다른 컷으로 교체. 에이전트도 같은 타임라인을 편집하며 실행 취소를 함께 씁니다. 내보내기는 마음에 들 때 한 번만. 내 컴퓨터에서만 실행됩니다(Chrome) |
| 납품 | [`video-render`](skills/media/video-render) | 러프 컷, 1080p 미리보기, 원본 해상도 최종본. 바뀐 구간만 다시 렌더링합니다 |
| | [`video-qc`](skills/media/video-qc) | 기술 검수: 음량, 트루 피크, 클리핑, 검은 화면이나 멈춘 화면, 길이, 자막 길이와 읽는 속도. 아무것도 바꾸지 않습니다. 영상의 원하는 구간을 콘택트 시트로도 만듭니다 |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`, Final Cut Pro `.fcpxml`, Premiere Pro `.xml`. 스템, J/L cut, 마커, SRT 포함 |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *실험적:* 새 CapCut 데스크톱 초안을 만들며, 내 기존 초안은 절대 건드리지 않습니다 |
| 게시 | [`youtube-metadata`](skills/media/youtube-metadata) | 완성된 영상에서 제목 후보, 챕터와 크레디트가 담긴 설명, 태그, 카테고리, 설정을 만듭니다. YouTube 제한을 확인하고, 당신의 OK를 기다립니다 |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 영상에서 가장 강렬한 실제 장면으로 썸네일 1–3장을 만듭니다. 제목을 보완하는 큰 글자, 휴대폰과 사이드바 크기에서 가독성 확인; 얼굴이 가장 또렷한 장면을 모아 보여 주고 직접 고르게 합니다 |
| | [`video-localize`](skills/media/video-localize) | 영상과 시청자에 맞춰 언어를 제안하고, 자막, 제목, 설명, 썸네일 문구를 번역합니다 |
| | [`video-shorts`](skills/media/video-shorts) | 완성된 영상에서 세로형 Shorts / 릴스 2–3개를 연출: 각각 하나의 훅, 4:3·16:9 박스 화면, 제목과 자막 삽입, 본편으로 이끄는 마무리 문구, 커버 이미지와 인스타그램 버전 |
| | [`youtube-publish`](skills/media/youtube-publish) | 승인된 메타데이터, 언어, 썸네일, 자막, 재생목록을 YouTube 영상에 씁니다. 먼저 모든 API 호출과 할당량을 보여 줍니다. Shorts 정보 업데이트와 예약 공개도 |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 시청 지속률이 떨어진 지점마다 장면, 클립, 대사에 연결하고, 다음 영상을 위한 교훈을 남깁니다 |
| | [`vlog-retro`](skills/media/vlog-retro) | 편집 세션(사용자의 수정 요청, 오류, 손으로 처리한 단계)을 돌아보고 교훈을 남김: 다음 편을 위한 채널·시리즈 설정과 스킬 개선 |

</details>

## 🛠️ 요구 사항

| 필요한 경우 | 설치할 것 |
| --- | --- |
| 편집자와 대화하기 | 에이전트 하나: Claude Code, Codex 또는 Gemini CLI, 월 $20 이상의 요금제 |
| 스크립트가 있는 모든 스킬 | [uv](https://docs.astral.sh/uv/) (스크립트는 PEP 723 형식이라 의존성을 스스로 가져옵니다) |
| 영상 스킬 | [ffmpeg](https://ffmpeg.org/). macOS에서는 자막 입히기, 타임코드, HDR 필터를 위해 `brew install ffmpeg-full`을 사용하세요 |
| 장소 카드 | Node.js ≥ 22.19 (HyperFrames는 `npx`로 실행됩니다) |
| Studio | [Google Chrome](https://www.google.com/chrome/) |
| 경로 지도 | 오프스크린 OpenGL 3.3을 지원하는 GPU (Apple Silicon Mac이면 모두 가능) |
| 음악 생성 | Apple Silicon 또는 NVIDIA GPU, ACE-Step 1.5용 디스크 공간 약 13 GB |

각 스킬에는 `scripts/check_setup.py`가 있어서 무엇이 빠졌는지 정확히 알려 줍니다. 영상 스킬은 RAM 16 GB의 Apple Silicon에 맞춰 튜닝되어 있습니다.

## ❓ 자주 묻는 질문

**코딩을 할 줄 알아야 하나요?** 아니요. 설치할 때 명령어 두 줄을 한 번 붙여 넣으면 됩니다. 그다음에는 평소 말투로, 당신의 언어로 에이전트와 이야기하면 됩니다.

**비용은 얼마인가요?** 사용하는 에이전트의 월 $20 요금제(Claude Pro, ChatGPT Plus 또는 Google AI Pro)뿐이며, 이미 쓰고 있을 수도 있습니다. 나머지는 모두 무료이고 내 컴퓨터에서 돌아갑니다.

**시간은 얼마나 걸리나요?** [12분짜리 등산 영상](https://youtu.be/_uz3DvLbr9I)은 M1 Pro MacBook Pro에서 약 한 시간이 걸렸습니다. 에이전트가 작업한 30분, 제가 검토하고 수정 의견을 준 30분입니다. 직접 편집했을 때는 2~4일에 걸쳐 6~18시간이 걸렸습니다.

**어떤 에이전트에서 쓸 수 있나요?** Claude Code, Codex, Gemini CLI가 각각 이걸로 영상 한 편을 끝까지 만들어 냈습니다. 스킬은 공개 [Agent Skills](https://github.com/vercel-labs/skills) 형식을 따르므로, 이 형식을 지원하는 다른 에이전트에서도 동작할 수 있습니다.

**등산 영상 전용인가요?** 아닙니다. 카메라를 보고 말하거나 장소를 보여 주는 영상이라면 무엇이든 됩니다. 여행, 브이로그, 둘러보기 영상 등. GPX 지도와 장소 카드는 선택 사항입니다.

**내 영상이 업로드되나요?** 아니요. 무거운 작업은 로컬에서 돌아갑니다. 에이전트의 모델이 보는 건 전사본과 작은 컨택트 시트이지, 영상 파일이 아닙니다.

**Mac이 꼭 필요한가요?** 영상 스킬은 Apple Silicon에 맞춰 튜닝되어 있습니다. 대부분의 스크립트는 uv와 ffmpeg가 돌아가는 곳이면 어디서든 실행됩니다(CI는 Linux에서 돌아갑니다). 경로 지도에는 OpenGL 3.3이, 음악 생성에는 Apple Silicon이나 NVIDIA GPU가 필요합니다.

**편집 마무리는 제가 직접 할 수 있나요?** 네. Studio에서 직접 끌고, 자르고, 자막을 고치거나, 언제든 DaVinci Resolve, Final Cut Pro, Premiere Pro, CapCut으로 내보내서 거기서 이어서 작업하면 됩니다.

## 💬 커뮤니티

- 🎬 **이걸로 영상을 만들었나요?** [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions)에 공유해 주세요. 꼭 보고 싶습니다.
- ▶️ 더 많은 영상은 [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)에서
- 🧵 제작 뒷이야기는 [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)에서

기여는 언제나 환영합니다. 저장소 구조와 스킬 추가 방법은 [CONTRIBUTING.md](CONTRIBUTING.md)를 참고하세요.

<sub>자사주 매입 분석기나 Threads 게시물 코치 같은 제 다른 스킬을 찾으시나요? [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills)에 있습니다.</sub>

## 📄 라이선스

[MIT](LICENSE) © 2026 Nick Huang. 서드파티 도구는 각자의 라이선스를 따릅니다: ffmpeg, Whisper, ACE-Step 1.5(MIT), HyperFrames(Apache-2.0) 등.

<div align="center">

cutmatic이 편집에 쓸 저녁 하나를 아껴 주었다면, ⭐를 눌러 주세요. 다른 크리에이터들이 찾는 데 도움이 됩니다.

</div>
