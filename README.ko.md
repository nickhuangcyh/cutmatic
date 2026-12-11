<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어** · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# 연출은 당신이, 편집은 에이전트가.

촬영 원본 폴더를 완성된 브이로그로.<br>
코딩 에이전트가 샷을 고르고, 스토리를 편집하고, 음악을 입히고 믹싱합니다.<br>
당신은 말로 한 단계씩 승인하기만 하면 됩니다.

<img src="assets/demo/making-of.gif" alt="실제 브이로그 제작 과정: 원본 클립 187개, 에이전트에게 한 요청, 러프 컷에 남긴 수정 의견, 그리고 3D 경로 지도와 장소 카드가 들어간 완성 영상" width="100%">

**클립 187개 → 12분짜리 4K 영상. 편집 프로그램은 한 번도 열지 않았습니다.**

<a href="https://youtu.be/_uz3DvLbr9I"><img src="assets/demo/watch-the-film.jpg" alt="영상 보기: 타이베이 그랜드 트레일 3구간" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/_uz3DvLbr9I">이렇게 만든 영상 보기</a> (12:08, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-영상-스킬-21개-전체)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

## 🚀 빠른 시작

[uv](https://docs.astral.sh/uv/)와 [ffmpeg](https://ffmpeg.org/)가 필요합니다(macOS에서는 `brew install uv ffmpeg-full`). 그다음 두 방법 중 하나로 스킬을 설치하세요.

**`npx skills`로 설치** (Claude Code, Cursor, Codex 등 여러 에이전트):

```bash
npx skills add nickhuangcyh/cutmatic
```

**또는 Claude Code 플러그인으로 설치:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@nickhuangcyh-skills
```

<details>
<summary><code>npx skills</code> 옵션 더 보기</summary>

```bash
npx skills add nickhuangcyh/cutmatic --list              # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director  # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g   # install globally for Claude Code
```

대화형 선택 화면은 스킬을 Media, Finance, Social 카테고리별로 묶어 보여 줍니다.

</details>

촬영 원본 폴더에서 에이전트를 열고, 어떤 영상인지 말해 주세요.

> *"이 폴더를 브이로그로 편집해 줘. 당일치기 등산이고, 10~15분 길이로 맞추고 시작은 짧은 티저로 해 줘. GPX는 폴더 안에 있어."*

에이전트는 모든 클립을 읽고, 당신이 한 말을 전사하고, 모든 샷을 살펴봅니다. 그런 다음 스토리 아웃라인을 가지고 돌아옵니다. 당신이 OK하기 전까지는 아무것도 자르지 않습니다.

## 🥾 이걸 만든 이유

저는 등산을 하고, 포켓 카메라로 등산로 전체를 찍습니다. 촬영은 하루면 끝나지만, 편집에는 저녁 시간이 너무 많이 들어서 찍어 둔 영상이 계속 쌓여만 갔습니다.

영상을 알아서 *대신* 만들어 주는, 그것도 자기 방식대로 만드는 앱은 원하지 않았습니다. 제가 연출할 수 있는 편집자가 필요했습니다. 모든 걸 다 보고, 첫 컷을 만들고, 사람처럼 수정 의견을 받아 주는 편집자요. 그래서 Agent Skills로 직접 만들었습니다. 위의 영상이 그 결과입니다. 수정 의견은 전부 평소 말투의 중국어로 줬고, 편집 프로그램은 한 번도 열지 않았습니다.

## 🎬 작동 방식

일은 에이전트가 합니다. 결정은 네 번의 게이트에서 당신이 내립니다.

1. **에이전트가 모든 걸 봅니다.** 각 클립(길이, 회전, GPS, Rec.709 / HLG / D-Log M)을 읽고, 컷 지점을 찾고, 선명도와 흔들림을 점수화하고, 모든 단어를 타임스탬프와 함께 전사하고, 모든 샷을 묘사합니다.
2. **게이트 1 · 아웃라인.** 스토리를 받아 봅니다. 장면, 티저, 음악 계획, 그리고 컷이 당신의 말을 따라갈지 화면을 따라갈지. 컷 편집이 시작되기 전에 얼마든지 바꿀 수 있습니다.
   > *"화장실, 자판기, 생태 연못 갈림길은 다시 넣어 줘."*
3. **게이트 2 · 러프 컷.** 장면 번호와 샷 번호가 입혀진 빠른 컷이라 어디든 짚어서 말할 수 있습니다. 수정 의견을 주고, 마음에 들 때까지 반복하세요. 이 영상은 7번 오갔습니다.
   > *"c002: 물소가 목욕하는 장면 뒤로 지나가던 사람 기침 소리가 들어가. 기침 없는 부분을 써 줘."*<br>
   > *"c096은 소리가 너무 작고, '여기서 비 피하는 중'이 잘려. 통째로 살려 줘."*
4. **게이트 3 · 자막.** `review.md`에 자막 하나당 한 줄씩. Whisper가 알 리 없는 지명 같은 단어를 무엇이든 고치세요. 수정 내용은 실제로 말한 단어에 묶여 있어서 다시 컷 편집해도 유지됩니다.
5. **게이트 4 · 최종본.** 음악, 믹싱, 장소 카드, 자막이 들어간 1080p 미리보기.
   > *"배경 음악이 조금 커."*
6. **완료.** 에이전트가 4K 최종본을 렌더링하고 검사합니다(음량, 피크, 검은 화면이나 멈춘 화면, 자막 읽기 속도). 편집 내용을 당신이 쓰는 편집 프로그램으로 내보낼 수 있고, 원하면 YouTube 제목, 설명, 챕터, 썸네일, 번역 자막까지 만들어 줍니다.

위의 수정 의견은 실제로 준 것이며, 이 영상을 만든 세션에서 번역해 옮겼습니다.

## ✨ 얻을 수 있는 것

- **하이라이트 모음이 아닌, 이야기.** 컷은 단어와 단어 사이에서 이루어집니다. 군말, 말더듬, 다시 말하기는 빠지고(마지막 테이크가 남습니다), 말하는 장면 위로 B-roll이 덮이고, 티저로 영상이 시작됩니다.
- **모든 시청자를 위한 자막.** 원래 단어 타이밍으로 한 줄 SRT 자막을 만들고, 언어마다 줄 길이와 읽기 속도를 맞춰 번역합니다.
- **어울리는 음악.** 내 음악 라이브러리에서 템포, 구간, 진짜 끝맺음을 기준으로 곡을 맞춥니다. 또는 내 Mac에서 ACE-Step 1.5로 연주곡을 생성합니다. 출처 표기도 필요 없습니다.
- **믿을 수 있는 사운드.** 가벼운 목소리 정리, 말소리 아래에서 음악을 18 dB 낮추는 덕킹, YouTube용 −14 LUFS. 렌더링할 때마다 측정합니다.
- **GPX로 만드는 지도와 장소 카드.** 구간마다 3D 지형 경로 애니메이션을, 그리고 실제 고도와 거리를 보여 주는 장소 카드를 만듭니다.
- **내 영상, 내 편집 프로그램.** 프레임 단위로 정확한 프로젝트를 스템과 함께 DaVinci Resolve, Final Cut Pro, Premiere Pro, CapCut으로 내보냅니다. 마무리는 거기서 해도 됩니다.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="에이전트가 묘사한 샷들의 컨택트 시트" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="장면, 샷, 타임코드가 입혀진 러프 컷 프레임" width="100%"> |
| 에이전트가 모든 샷을 살펴봅니다 | 러프 컷: 번호로 어떤 샷이든 짚어서 말하기 |
| <img src="assets/demo/route-map.jpg" alt="GPX 트랙으로 만든 3D 지형 경로 애니메이션" width="100%"> | <img src="assets/demo/place-card.jpg" alt="정상 이름과 고도를 보여 주는 장소 카드" width="100%"> |
| GPX로 만든 3D 경로 지도 | 실제 고도가 표시된 장소 카드 |

## 🔒 로컬과 무료가 우선

전사(Apple Silicon의 Whisper), 음악 생성(ACE-Step 1.5, MIT), ffmpeg, OpenCV, librosa 모두 내 컴퓨터에서 돌아갑니다. 구독도, 유료 크레딧도, 워터마크도 없습니다. 영상 파일은 로컬에서 처리됩니다. 에이전트의 모델이 보는 건 전사본과 작은 컨택트 시트뿐이며, 영상 파일은 절대 보지 않습니다. 클라우드 서비스(Groq나 OpenAI 전사, YouTube API)는 선택 사항입니다.

## 📚 영상 스킬 21개 전체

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
| 제작 | [`vlog-director`](skills/media/vlog-director) | 편집자 역할: 아웃라인, 프레임 단위로 정확한 타임라인(단어 사이에서 컷, 군말 제거, 말 위에 얹는 B-roll, 티저), 화면 확정까지의 수정 요청 처리, 네 번의 게이트 |
| | [`video-captions`](skills/media/video-captions) | 확정된 컷에서 한 줄 자막을 만듭니다. 줄바꿈은 단어 경계에서 하고, 내가 고친 내용은 다시 컷 편집해도 유지됩니다. SRT 출력 |
| | [`music-generate`](skills/media/music-generate) | 라이브러리에 맞는 곡이 없을 때 ACE-Step 1.5(MIT)로 연주곡을 로컬에서 생성합니다. 출처 표기 불필요 |
| | [`audio-master`](skills/media/audio-master) | 가벼운 목소리 정리, 말소리 아래에서 음악을 18 dB 낮추는 덕킹, 환경음은 작게 유지, YouTube 음량 −14 LUFS로 맞춥니다 |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | 애니메이션 장소 카드(이름과 GPX에서 가져온 고도 또는 거리)를 HyperFrames로 투명 배경 상태로 렌더링합니다 |
| | [`video-route-map`](skills/media/video-route-map) | GPX로 3D 지형 경로 애니메이션을 만듭니다. 구간마다 하나, 그리고 전체 개요 하나. 거리와 고도 카운터가 실시간으로 올라갑니다 |
| 납품 | [`video-render`](skills/media/video-render) | 러프 컷, 1080p 미리보기, 원본 해상도 최종본. 바뀐 구간만 다시 렌더링합니다 |
| | [`video-qc`](skills/media/video-qc) | 기술 검수: 음량, 트루 피크, 클리핑, 검은 화면이나 멈춘 화면, 길이, 자막 길이와 읽는 속도. 아무것도 바꾸지 않습니다 |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`, Final Cut Pro `.fcpxml`, Premiere Pro `.xml`. 스템, J/L cut, 마커, SRT 포함 |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *실험적:* 새 CapCut 데스크톱 초안을 만들며, 내 기존 초안은 절대 건드리지 않습니다 |
| 게시 | [`youtube-metadata`](skills/media/youtube-metadata) | 완성된 영상에서 제목 후보, 챕터와 크레디트가 담긴 설명, 태그, 카테고리, 설정을 만듭니다. YouTube 제한을 확인하고, 당신의 OK를 기다립니다 |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 영상에서 가장 강렬한 실제 장면으로 썸네일 1–3장을 만듭니다. 제목을 보완하는 큰 글자, 휴대폰과 사이드바 크기에서 가독성 확인 |
| | [`video-localize`](skills/media/video-localize) | 영상과 시청자에 맞춰 언어를 제안하고, 자막, 제목, 설명, 썸네일 문구를 번역합니다 |
| | [`youtube-publish`](skills/media/youtube-publish) | 승인된 메타데이터, 언어, 썸네일, 자막, 재생목록을 YouTube 영상에 씁니다. 먼저 모든 API 호출과 할당량을 보여 줍니다 |
| | [`youtube-analytics`](skills/media/youtube-analytics) | 시청 지속률이 떨어진 지점마다 장면, 클립, 대사에 연결하고, 다음 영상을 위한 교훈을 남깁니다 |

</details>

## 🧰 이 저장소의 다른 스킬

| 스킬 | 하는 일 |
| --- | --- |
| [`buyback-analyzer`](https://github.com/nickhuangcyh/skills/tree/main/skills/finance/buyback-analyzer) | SEC EDGAR에서 새로 나온 미국 자사주 매입을 훑어보고 규모를 가늠합니다. 회사가 정말 살 것인지, 저평가로 보이는지 확인하고, 단기 이벤트와 장기 가치를 점수화합니다. *리서치 용도로만 쓰세요. 투자 조언이 아닙니다.* |
| [`threads-post-coach`](https://github.com/nickhuangcyh/skills/tree/main/skills/social/threads-post-coach) | Meta가 직접 설명한 Threads 추천 방식을 바탕으로 Threads 게시물과 답글을 진단하고, 다시 쓰고, 초안을 씁니다. 당신의 경험을 지어내지 않습니다. |

설치 방법은 같습니다: `npx skills add nickhuangcyh/skills --skill buyback-analyzer`, 또는 Claude Code 플러그인 `finance-skills` / `social-skills`로 설치하세요.

## 🛠️ 요구 사항

| 필요한 경우 | 설치할 것 |
| --- | --- |
| 스크립트가 있는 모든 스킬 | [uv](https://docs.astral.sh/uv/) (스크립트는 PEP 723 형식이라 의존성을 스스로 가져옵니다) |
| 영상 스킬 | [ffmpeg](https://ffmpeg.org/). macOS에서는 자막 입히기, 타임코드, HDR 필터를 위해 `brew install ffmpeg-full`을 사용하세요 |
| 장소 카드 | Node.js ≥ 22.19 (HyperFrames는 `npx`로 실행됩니다) |
| 경로 지도 | 오프스크린 OpenGL 3.3을 지원하는 GPU (Apple Silicon Mac이면 모두 가능) |
| 음악 생성 | Apple Silicon 또는 NVIDIA GPU, ACE-Step 1.5용 디스크 공간 약 13 GB |

각 스킬에는 `scripts/check_setup.py`가 있어서 무엇이 빠졌는지 정확히 알려 줍니다. 영상 스킬은 RAM 16 GB의 Apple Silicon에 맞춰 튜닝되어 있습니다.

## ❓ 자주 묻는 질문

**어떤 에이전트에서 쓸 수 있나요?** Claude Code로 만들고 테스트했으며, 위의 영상도 Claude Code가 만들었습니다. 스킬은 공개 [Agent Skills](https://github.com/vercel-labs/skills) 형식을 따르므로, 이 형식을 지원하는 Cursor, Codex 등 다른 에이전트에서도 불러올 수 있습니다.

**등산 영상 전용인가요?** 아닙니다. 카메라를 보고 말하거나 장소를 보여 주는 영상이라면 무엇이든 됩니다. 여행, 브이로그, 둘러보기 영상 등. GPX 지도와 장소 카드는 선택 사항입니다.

**내 영상이 업로드되나요?** 아니요. 무거운 작업은 로컬에서 돌아갑니다. 에이전트의 모델이 보는 건 전사본과 작은 컨택트 시트이지, 영상 파일이 아닙니다.

**Mac이 꼭 필요한가요?** 영상 스킬은 Apple Silicon에 맞춰 튜닝되어 있습니다. 대부분의 스크립트는 uv와 ffmpeg가 돌아가는 곳이면 어디서든 실행됩니다(CI는 Linux에서 돌아갑니다). 경로 지도에는 OpenGL 3.3이, 음악 생성에는 Apple Silicon이나 NVIDIA GPU가 필요합니다.

**편집 마무리는 제가 직접 할 수 있나요?** 네. 언제든 DaVinci Resolve, Final Cut Pro, Premiere Pro, CapCut으로 내보내서 거기서 이어서 작업하면 됩니다.

## 💬 커뮤니티

- 🎬 **이걸로 영상을 만들었나요?** [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions)에 공유해 주세요. 꼭 보고 싶습니다.
- ▶️ 더 많은 영상은 [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)에서
- 🧵 제작 뒷이야기는 [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)에서

기여는 언제나 환영합니다. 저장소 구조와 스킬 추가 방법은 [CONTRIBUTING.md](CONTRIBUTING.md)를 참고하세요.

## 📄 라이선스

[MIT](LICENSE) © 2026 Nick Huang. 서드파티 도구는 각자의 라이선스를 따릅니다: ffmpeg, Whisper, ACE-Step 1.5(MIT), HyperFrames(Apache-2.0) 등.

<div align="center">

이 스킬이 편집에 쓸 저녁 시간을 아껴 주었다면, ⭐를 눌러 주세요. 다른 크리에이터들이 찾는 데 도움이 됩니다.

</div>
