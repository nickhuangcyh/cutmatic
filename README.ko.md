<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills: 원하는 걸 말하면 에이전트가 브이로그를 편집하고, 소리를 믹싱하고, 리서치까지 해 줍니다" width="100%">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어** · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-스킬-목록)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **한 문장으로, 촬영 원본 폴더를 완성된 브이로그로.**
> 오픈소스 [Agent Skills](https://github.com/vercel-labs/skills) 모음입니다. 코딩 에이전트가 샷을 고르고, 스토리를 편집하고, 자막을 쓰고, 음악을 고르고 믹싱하고, 영상을 렌더링한 뒤 프로젝트를 편집자에게 넘겨 줍니다. 투자 리서치용 스킬도 들어 있습니다.

```text
You:   이 폴더를 브이로그로 편집해 줘. 2일짜리 등산이고, 시작은 짧은 티저로 해 줘.
Agent: 아웃라인 → 러프 컷 → 자막 → 최종본, 각 단계마다 멈추고 당신의 OK를 기다립니다
```

## ✨ 이 저장소의 특징

- **🎬 장난감이 아닌, 제대로 된 편집 파이프라인.** 미디어 스킬 21개가 가져오기부터 납품까지 전 과정을 맡습니다. 샷 감지, 품질 점수, 전사, 영상 묘사, 스토리 아웃라인, 프레임 단위로 정확한 타임라인, 자막, 음악, 믹싱, 모션 그래픽, 3D 경로 지도, 기술 QC, 내보내기까지 갖췄습니다. 여기에 선택 사항인 게시 단계로 YouTube 메타데이터, 썸네일, 다국어, 업로드, 분석까지 있습니다.
- **🧑‍⚖️ 감독은 계속 당신입니다.** 에이전트는 네 번의 검토 게이트에서 멈춥니다. 편집은 말로 고치면 됩니다("두 번째 정상 샷은 빼고, 내가 웃는 부분은 남겨 줘"). 샷 번호와 타임코드가 러프 컷에 입혀져 있어서 어디든 짚어서 말할 수 있습니다.
- **🔒 로컬과 무료가 우선.** Apple Silicon의 Whisper(mlx), ACE-Step 1.5(MIT) 음악 생성, ffmpeg, OpenCV, librosa 모두 내 Mac에서 돌아갑니다. 클라우드 API는 선택 사항입니다.
- **📏 감이 아니라 측정.** `video-qc`가 렌더링할 때마다 검사합니다. −14 LUFS 음량, 트루 피크, 클리핑, 예상치 못한 검은 화면이나 멈춘 화면, 길이, 자막 길이와 읽는 속도까지 확인합니다. 문제가 있는 샷과 그걸 고쳐야 할 스킬도 짚어 줍니다.
- **🎞️ 전문 편집 프로그램으로 바로 인계.** DaVinci Resolve(`.otio`), Final Cut Pro(`.fcpxml`), Premiere Pro(FCP7 `.xml`)로, 또는 CapCut 데스크톱 초안으로 내보낼 수 있습니다. 모든 것이 프레임 단위로 정확하게 유지되고, 다시 믹싱할 수 있도록 스템도 따로 나옵니다.
- **🧩 작은 스킬, 분명한 계약.** 스킬끼리는 서로 호출하지 않습니다. `.edit/` 작업 공간의 JSON 파일을 공유하며, [스키마](shared/schemas)도 공개되어 있습니다. 하나만 따로 쓸 수도 있고, 직접 만든 것으로 바꿔 끼울 수도 있습니다.

## 🚀 빠른 시작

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

대화형 선택 화면은 스킬을 카테고리별로 묶어 보여 줍니다(Finance Skills, Media Skills, Social Skills). Claude Code에서는 카테고리 전체를 플러그인으로 설치할 수도 있습니다.

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

그다음 촬영 원본 폴더에서 에이전트를 열고 원하는 걸 말하세요.

- *"이 폴더를 브이로그로 편집해 줘. 2일짜리 등산이고, 12분 정도로 맞춰 줘."*
- *"내 클립들을 전사하고, 등산로 얘기하는 부분을 찾아 줘."*
- *"이 GPX로 각 구간 앞에 넣을 3D 경로 애니메이션을 추가해 줘."*
- *"이 편집을 DaVinci Resolve로 내보내 줘."*
- *"오늘 나온 미국 자사주 매입 공시를 훑어보고, 눈여겨볼 만한 걸 알려 줘."*

## 🎬 브이로그가 만들어지는 과정

```mermaid
flowchart LR
    A[📁 촬영 원본] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{게이트 1<br/>아웃라인}}
    G1 --> C[타임라인 +<br/>러프 컷]
    C --> G2{{게이트 2<br/>화면 확정}}
    G2 --> D[자막]
    D --> G3{{게이트 3<br/>자막 검토}}
    G3 --> E[음악 · 믹싱<br/>장소 카드 · 경로 지도]
    E --> G4{{게이트 4<br/>최종본}}
    G4 --> F[🎞️ 4K 최종본<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.렌더링마다 검사.-> C
    QC -.-> E
    QC -.-> F
```

| 게이트 | 검토할 것 | 할 수 있는 일 |
| --- | --- | --- |
| **1 · 아웃라인** | 스토리: 장면, 순서, 티저, 음악 계획, 편집 전략(말 중심인지 화면 중심인지) | 컷 편집을 시작하기 전에 장면 순서를 바꾸거나 빼거나 추가 |
| **2 · 러프 컷** | 원본 소리가 들어간 빠른 proxy 컷, 장면 번호와 타임코드가 입혀져 있음 | 말로 수정 의견을 주고, 마음에 들 때까지 반복한 뒤 화면 확정 |
| **3 · 자막** | `captions/review.md`, 자막 하나당 한 줄 | 어떤 단어든 수정 가능. 수정 내용은 원본 단어 기준으로 저장되어 다시 컷 편집해도 유지됨 |
| **4 · 최종본** | 음악, 믹싱, 장소 카드, 자막이 들어간 1080p 미리보기 | 승인한 뒤 원본 해상도 최종본을 렌더링하고 내보내기 |

전사는 편집 *전에* 원본 클립에 대해 딱 한 번만 실행됩니다. 자막은 화면을 확정한 뒤 그 단어 타이밍을 바탕으로 만들어집니다. 그래서 두 번 전사할 일도, 싱크가 어긋날 일도 없습니다.

## 📚 스킬 목록

### 🎬 미디어: 영상 편집 자동화 · [`skills/media`](skills/media)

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
| | [`music-generate`](skills/media/music-generate) | 라이브러리에 맞는 곡이 없을 때 ACE-Step 1.5(MIT)로 연주곡을 로컬에서 생성합니다. 크레디트 불필요 |
| | [`audio-master`](skills/media/audio-master) | 가벼운 목소리 정리, 말소리 아래에서 음악을 18 dB 낮추는 덕킹, 환경음은 작게 유지, YouTube 음량 −14 LUFS로 맞춥니다 |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | 애니메이션 장소 카드(이름과 GPX에서 가져온 고도 또는 거리)를 HyperFrames로 투명 배경 상태로 렌더링합니다 |
| | [`video-route-map`](skills/media/video-route-map) | GPX로 3D 지형 경로 애니메이션을 만듭니다. 구간마다 하나, 그리고 전체 개요 하나. 거리와 고도 카운터가 실시간으로 올라갑니다 |
| 납품 | [`video-render`](skills/media/video-render) | 러프 컷, 1080p 미리보기, 원본 해상도 최종본. 바뀐 구간만 다시 렌더링합니다 |
| | [`video-qc`](skills/media/video-qc) | 기술 검수: 음량, 트루 피크, 클리핑, 검은 화면이나 멈춘 화면, 길이, 자막 길이와 읽는 속도. 아무것도 바꾸지 않습니다 |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`, Final Cut Pro `.fcpxml`, Premiere Pro `.xml`. 스템, J/L cut, 마커, SRT 포함 |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *실험적:* 새 CapCut 데스크톱 초안을 만들며, 내 기존 초안은 절대 건드리지 않습니다 |
| 게시 | [`youtube-metadata`](skills/media/youtube-metadata) | 완성된 영상에서 제목 후보, 챕터와 크레디트가 담긴 설명, 태그, 카테고리, 설정을 만듭니다. 먼저 누가 찾아야 하는지 묻고, YouTube 제한을 확인하고, 확인을 기다립니다 |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 영상의 가장 좋은 실제 장면으로 클릭을 부르는 썸네일 1~3장: 제목을 보완하는 큰 글자, 휴대폰·사이드바 크기에서 가독성 확인. 누끼나 AI 보정은 선택 |
| | [`video-localize`](skills/media/video-localize) | 영상과 시청자에 맞춰 언어를 제안하고, 자막(언어별 줄 길이와 읽기 속도 확인), 제목, 설명, 썸네일 문구를 번역합니다 |
| | [`youtube-publish`](skills/media/youtube-publish) | 승인된 메타데이터, 다른 언어, 썸네일, 자막 트랙, 재생목록을 Data API로 YouTube 영상에 씁니다. 먼저 모든 호출과 할당량을 보여 주고, 바뀐 부분만 보냅니다 |
| | [`youtube-analytics`](skills/media/youtube-analytics) | YouTube 분석(시청 지속률, 트래픽 소스, 검색어, 국가, CTR)을 읽고 지속률이 떨어진 지점을 장면·클립·대사에 연결합니다. 보고서를 쓰고 다음 영상을 위한 교훈을 남깁니다 |

### 📈 금융: 투자 리서치 · [`skills/finance`](skills/finance)

| 스킬 | 하는 일 |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | SEC EDGAR에서 새로 나온 미국 자사주 매입(승인, ASR, 공개매수)을 훑어보고 규모를 가늠합니다. 회사가 정말 살 것인지, 저평가로 보이는지 확인하고, 단기 이벤트와 장기 가치를 각각 점수화하며, 진입과 청산 조건도 제시합니다 |

> ⚠️ 금융 스킬은 리서치와 학습 용도로만 사용하세요. 이 스킬이 내놓는 어떤 결과도 투자 조언이 아닙니다.

### 💬 소셜: SNS 글쓰기 · [`skills/social`](skills/social)

| 스킬 | 하는 일 |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | Meta가 직접 설명한 Threads 추천 방식을 바탕으로 게시물을 진단하고 다시 쓰며, 아이디어에서 초안을 이끌어 내고, 대화를 앞으로 나아가게 하는 답글을 씁니다. 자기 관점, 넓게보다 구체적으로, 알맞은 주제 태그 하나. 경험을 지어내지 않습니다 |

### 💻 개발 · [`skills/development`](skills/development)

곧 공개: 코드 리뷰, 리팩터링, 테스트, Git 워크플로 스킬.

## 🛠️ 요구 사항

| 필요한 경우 | 설치할 것 |
| --- | --- |
| 스크립트가 있는 모든 스킬 | [uv](https://docs.astral.sh/uv/) (스크립트는 PEP 723 형식이라 의존성을 스스로 가져옵니다) |
| 미디어 스킬 | [ffmpeg](https://ffmpeg.org/). macOS에서는 자막 입히기, 타임코드, HDR 필터를 위해 `brew install ffmpeg-full`을 사용하세요 |
| 장소 카드 | Node.js ≥ 22.19 (HyperFrames는 `npx`로 실행됩니다) |
| 경로 지도 | 오프스크린 OpenGL 3.3을 지원하는 GPU (Apple Silicon Mac이면 모두 가능) |
| 음악 생성 | Apple Silicon 또는 NVIDIA GPU, ACE-Step 1.5용 디스크 공간 약 13 GB |

각 스킬에는 `scripts/check_setup.py`가 있어서 무엇이 빠졌는지 정확히 알려 줍니다. 미디어 스킬은 RAM 16 GB의 Apple Silicon을 기준으로 튜닝되어 있습니다.

## 🗂️ 저장소 구조

```text
skills/
├── .claude-plugin/         marketplace.json: 카테고리마다 플러그인 하나 (npx skills의 그룹)
├── skills/                 ← npx skills가 여기를 스캔: skills/<category>/<skill>/SKILL.md
│   ├── media/              영상 편집 스킬 21개
│   ├── finance/            투자 리서치
│   ├── social/             SNS 글쓰기
│   └── development/        곧 공개
├── shared/
│   ├── py/editkit/         공용 Python 코드 (경로, 타임라인 계산, ffmpeg, 락…)
│   └── schemas/            .edit/ 작업 공간의 모든 파일에 대한 JSON 스키마
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  합성 영상 픽스처를 쓰는 pytest 스위트
```

각 스킬 폴더는 단독으로 동작합니다. `SKILL.md`, `scripts/`, `references/`, `assets/`, 그리고 `tools/sync_shared.py`가 만든 `shared/` 사본이 들어 있습니다. CI가 사본이 일치하는지 확인합니다.

## 🤝 스킬 추가하기

1. `skills/<category>/<skill-name>/`을 만드세요. 이름은 소문자, 숫자, 하이픈만 쓸 수 있고, 카테고리 전체에서 고유해야 합니다.
2. YAML 프런트매터가 있는 `SKILL.md`를 추가하세요. `name`은 폴더 이름과 같아야 합니다. `description`에는 스킬이 무엇을 하는지, 언제 쓰는지를 적어야 합니다. 에이전트가 이걸 보고 스킬을 불러올지 결정하기 때문입니다.

   ```markdown
   ---
   name: code-review
   description: 이 스킬이 무엇을 하는지, 그리고 에이전트가 어떤 상황에서 사용해야 하는지.
   ---

   # Code Review

   에이전트에게 주는 지침…
   ```

3. 카테고리의 `README.md`에 추가하세요.
4. `.claude-plugin/marketplace.json`의 `<category>-skills` 플러그인 아래에 경로를 추가하세요(새 카테고리라면 플러그인을 새로 만드세요). 이 플러그인이 `npx skills add`에서의 그룹이 됩니다. 빠뜨린 스킬은 "Other"로 들어가고 `tests/test_repo.py`가 실패합니다.
5. 로컬에서 확인하세요.

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 라이선스

[MIT](LICENSE) © 2026 Nick Huang. 서드파티 도구는 각자의 라이선스를 따릅니다: ffmpeg, Whisper, ACE-Step 1.5(MIT), HyperFrames(Apache-2.0) 등.

<div align="center">

이 스킬이 편집에 쓸 저녁 시간을 아껴 주었다면, ⭐를 눌러 주세요. 다른 사람들이 찾는 데 도움이 됩니다.

</div>
