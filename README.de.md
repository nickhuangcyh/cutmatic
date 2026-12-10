<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills: Sag, was du willst; der Agent schneidet den Vlog, mischt den Ton und übernimmt die Recherche" width="100%">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · **Deutsch** · [Français](README.fr.md) · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-skill-katalog)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **Mach aus einem Ordner voller Rohmaterial mit einem einzigen Satz einen fertigen Vlog.**
> Eine Sammlung quelloffener [Agent Skills](https://github.com/vercel-labs/skills), mit denen dein Coding-Agent die Shots auswählt, die Story schneidet, die Untertitel schreibt, Musik auswählt und mischt, das Video rendert und das Projekt an deinen Editor übergibt. Dazu kommen Skills für Investment-Recherche.

```text
Du:    Schneide diesen Ordner zu einem Vlog. Es ist eine zweitägige Wanderung; fang mit einem kurzen Teaser an.
Agent: Outline → Rohschnitt → Untertitel → Final, und er hält bei jedem Schritt für dein OK an
```

## ✨ Warum dieses Repo

- **🎬 Eine komplette Schnitt-Pipeline, kein Spielzeug.** 21 Medien-Skills decken die Arbeit vom Import bis zur Auslieferung ab: Shot-Erkennung, Qualitätsbewertung, Transkription, visuelle Beschreibung, Story-Outline, bildgenaue Timeline, Untertitel, Musik, Mischung, Motion Graphics, 3D-Routenkarten, technisches QC und Export. Dazu optionales Veröffentlichen: YouTube-Metadaten, Thumbnails, weitere Sprachen, Upload und Analytics.
- **🧑‍⚖️ Du bleibst der Regisseur.** Der Agent hält an vier Review-Gates an. Du änderst den Schnitt, indem du sprichst („Wirf den zweiten Gipfel-Shot raus, behalte die Stelle, an der ich lache“). Shot-Nummern und Timecode sind in den Rohschnitt eingebrannt, du kannst also auf alles zeigen.
- **🔒 Erst lokal und kostenlos.** Whisper auf Apple Silicon (mlx), Musikgenerierung mit ACE-Step 1.5 (MIT), ffmpeg, OpenCV und librosa laufen alle auf deinem Mac. Cloud-APIs sind optional.
- **📏 Gemessen, nicht geschätzt.** `video-qc` prüft jeden Render: Lautheit von −14 LUFS, True Peak, Clipping, unerwartete schwarze oder eingefrorene Frames, Dauer sowie Länge und Lesegeschwindigkeit der Untertitel. Es nennt den Shot und den Skill, der jedes Problem beheben sollte.
- **🎞️ Übergabe an echte Schnittprogramme.** Export nach DaVinci Resolve (`.otio`), Final Cut Pro (`.fcpxml`), Premiere Pro (FCP7-`.xml`) oder als CapCut-Desktop-Entwurf. Alles bleibt bildgenau, mit separaten Stems zum Neumischen.
- **🧩 Kleine Skills, klare Verträge.** Skills rufen sich nie gegenseitig auf. Sie teilen JSON-Dateien in einem `.edit/`-Workspace mit veröffentlichten [Schemas](shared/schemas), sodass du einen Skill allein nutzen oder durch deinen eigenen ersetzen kannst.

## 🚀 Schnellstart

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

Die interaktive Auswahl gruppiert die Skills nach Kategorie (Finance Skills, Media Skills, Social Skills). Mit Claude Code kannst du auch eine ganze Kategorie als Plugin installieren:

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

Öffne dann deinen Agenten in einem Footage-Ordner und sag, was du willst:

- *„Schneide diesen Ordner zu einem Vlog. Es ist eine zweitägige Wanderung; er soll etwa 12 Minuten lang sein.“*
- *„Transkribiere meine Clips und finde die Stellen, an denen ich über den Wanderweg rede.“*
- *„Füge vor jeder Etappe eine 3D-Routenanimation aus diesem GPX ein.“*
- *„Exportiere den Schnitt nach DaVinci Resolve.“*
- *„Scanne die heutigen US-Aktienrückkauf-Ankündigungen und sag mir, welche sich zu verfolgen lohnen.“*

## 🎬 So entsteht ein Vlog

```mermaid
flowchart LR
    A[📁 Rohmaterial] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{Gate 1<br/>Outline}}
    G1 --> C[Timeline +<br/>Rohschnitt]
    C --> G2{{Gate 2<br/>Bildschnitt fix}}
    G2 --> D[Untertitel]
    D --> G3{{Gate 3<br/>Untertitel-Review}}
    G3 --> E[Musik · Mischung<br/>Ortskarten · Routenkarten]
    E --> G4{{Gate 4<br/>Final}}
    G4 --> F[🎞️ 4K-Final<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.prüft jeden Render.-> C
    QC -.-> E
    QC -.-> F
```

| Gate | Du prüfst | Das kannst du tun |
| --- | --- | --- |
| **1 · Outline** | Die Story: Szenen, Reihenfolge, Teaser, Musikplan und die Schnittstrategie (sprechgeführt oder bildgeführt) | Szenen umsortieren, streichen oder ergänzen, bevor irgendetwas geschnitten wird |
| **2 · Rohschnitt** | Ein schneller Proxy-Schnitt mit Originalton, dazu eingebrannte Szenennummern und Timecode | Per Sprache Notizen geben, wiederholen, bis es passt, dann das Bild fixieren |
| **3 · Untertitel** | `captions/review.md`, eine Zeile pro Untertitel | Jedes Wort korrigieren. Korrekturen werden pro Quellwort gespeichert und überstehen einen neuen Schnitt |
| **4 · Final** | Eine 1080p-Vorschau mit Musik, Mischung, Ortskarten und Untertiteln | Freigeben, dann das Final in voller Auflösung rendern und exportieren |

Die Transkription läuft einmal, auf den Rohclips, *vor* dem Schnitt. Die Untertitel werden nach der Bildfixierung aus diesen Wortzeiten abgeleitet, also wird nichts doppelt transkribiert und nichts läuft auseinander.

## 📚 Skill-Katalog

### 🎬 Medien: automatisierter Videoschnitt · [`skills/media`](skills/media)

| Phase | Skill | Was er macht |
| --- | --- | --- |
| Verstehen | [`video-ingest`](skills/media/video-ingest) | Liest Länge, Bildrate, Rotation, Zeit, GPS und Kamera jedes Clips; erkennt Rec.709 / HLG / D-Log M; erzeugt 720p-Proxys |
| | [`video-scenes`](skills/media/video-scenes) | Findet Schnitte, teilt lange Takes, schreibt Keyframes und beschriftete Kontaktbögen |
| | [`video-quality`](skills/media/video-quality) | Bewertet Schärfe, Wackeln, Belichtung und Gesichter; markiert unbrauchbare Shots und den besten Teil langer Shots |
| | [`video-transcribe`](skills/media/video-transcribe) | Wortgenaue Transkripte mit lokalem Whisper (mlx / faster-whisper) oder Groq; Glossar-Hinweise; markiert Füllwörter, Stotterer und Wiederholungen |
| | [`video-describe`](skills/media/video-describe) | Der Agent sieht sich jeden Kandidaten-Shot an und notiert Motiv, Ort, Handlung, Stimmung, Einstellungsart und einen Highlight-Score; parallele Subagenten für stundenlanges Material |
| | [`music-library`](skills/media/music-library) | Analysiert deinen eigenen Musikordner: BPM, Takte, Abschnitte, Lautheit, Eignung unter Sprache, echte Enden und nahtlose Loops; ordnet jedem Musikblock passende Tracks zu und schreibt die Credits |
| Erstellen | [`vlog-director`](skills/media/vlog-director) | Der Editor: Outline, bildgenaue Timeline (Schnitte zwischen Wörtern, keine Füllwörter, B-Roll über Sprache, Teaser), Notizen bis zur Bildfixierung, die vier Gates |
| | [`video-captions`](skills/media/video-captions) | Einzeilige Untertitel aus dem fixierten Schnitt, Zeilenumbrüche an Wortgrenzen, deine Korrekturen bleiben über neue Schnitte erhalten; SRT |
| | [`music-generate`](skills/media/music-generate) | Erzeugt lokal Instrumentalmusik mit ACE-Step 1.5 (MIT), wenn die Bibliothek nichts Passendes hat; keine Credits nötig |
| | [`audio-master`](skills/media/audio-master) | Leichte Stimmenbereinigung, Musik um 18 dB unter der Sprache abgesenkt, Atmo leise gehalten, YouTube-Lautheit von −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Animierte Ortskarten (Name plus Höhe oder Distanz aus dem GPX), mit Transparenz über HyperFrames gerendert |
| | [`video-route-map`](skills/media/video-route-map) | 3D-Geländeanimationen der Route aus einem GPX, eine pro Etappe plus eine Übersicht, mit Live-Zähler für Distanz und Höhe |
| Ausliefern | [`video-render`](skills/media/video-render) | Rohschnitt, 1080p-Vorschau oder Final in voller Auflösung; rendert nur die geänderten Segmente neu |
| | [`video-qc`](skills/media/video-qc) | Technische Abnahme: Lautheit, True Peak, Clipping, schwarze oder eingefrorene Frames, Dauer, Länge und Lesegeschwindigkeit der Untertitel; ändert nichts |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`, Final Cut Pro `.fcpxml`, Premiere Pro `.xml`, mit Stems, J/L-Cuts, Markern und SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimentell:* schreibt einen neuen CapCut-Desktop-Entwurf und fasst deine eigenen Entwürfe nie an |
| Veröffentlichen | [`youtube-metadata`](skills/media/youtube-metadata) | Titelvorschläge, Beschreibung mit Kapiteln und Credits, Tags, Kategorie und Einstellungen aus dem fertigen Film; fragt zuerst, wer ihn finden soll, prüft YouTubes Grenzen, wartet auf dein OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 klickstarke Thumbnails aus den stärksten echten Bildern des Films: großer Text, der den Titel ergänzt, Lesbarkeit auf Handy- und Seitenleistengröße geprüft; optional Freisteller oder KI-Retusche |
| | [`video-localize`](skills/media/video-localize) | Schlägt Sprachen aus Film und Publikum vor, dann übersetzte Untertitel (Zeilenlänge und Lesetempo je Sprache), Titel, Beschreibungen und Thumbnail-Text |
| | [`youtube-publish`](skills/media/youtube-publish) | Schreibt die freigegebenen Metadaten, weitere Sprachen, Thumbnail, Untertitelspuren und Playlist per Data API auf dein YouTube-Video; zeigt vorher jeden Aufruf und sein Kontingent, sendet nur Änderungen |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Liest YouTube Analytics (Zuschauerbindung, Quellen, Suchbegriffe, Länder, CTR) und ordnet jeden Einbruch der Zuschauerbindung Szene, Clip und Worten zu; schreibt einen Bericht und behält Lehren fürs nächste Video |

### 📈 Finanzen: Investment-Recherche · [`skills/finance`](skills/finance)

| Skill | Was er macht |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | Durchsucht SEC EDGAR nach neuen US-Aktienrückkäufen (Ermächtigungen, ASRs, Tender Offers), schätzt deren Umfang, prüft, ob das Unternehmen wirklich kaufen wird und ob es günstig aussieht, und bewertet sowohl das kurzfristige Ereignis als auch den langfristigen Wert, mit Ein- und Ausstiegsbedingungen |

> ⚠️ Die Finanz-Skills dienen nur der Recherche und dem Lernen. Nichts, was sie liefern, ist Anlageberatung.

### 💬 Social: Schreiben für soziale Netzwerke · [`skills/social`](skills/social)

| Skill | Was er macht |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | Prüft, überarbeitet und entwirft Threads-Posts und -Antworten nach Metas eigener Erklärung, wie Threads Beiträge empfiehlt: eigene Perspektive, konkret statt allgemein, Antworten, die das Gespräch weiterbringen, ein passendes Themen-Tag; erfindet nie deine Erlebnisse |

### 💻 Entwicklung · [`skills/development`](skills/development)

Demnächst: Skills für Code-Review, Refactoring, Testing und Git-Workflow.

## 🛠️ Voraussetzungen

| Benötigt für | Was du installieren musst |
| --- | --- |
| Jeden Skill mit Skripten | [uv](https://docs.astral.sh/uv/) (die Skripte folgen PEP 723 und bringen ihre Abhängigkeiten selbst mit) |
| Medien-Skills | [ffmpeg](https://ffmpeg.org/). Unter macOS nimm `brew install ffmpeg-full` für eingebrannte Untertitel, Timecode und HDR-Filter |
| Ortskarten | Node.js ≥ 22.19 (HyperFrames läuft über `npx`) |
| Routenkarten | Eine GPU mit Offscreen-OpenGL 3.3 (jeder Apple-Silicon-Mac) |
| Musikgenerierung | Apple Silicon oder eine NVIDIA-GPU, rund 13 GB Speicherplatz für ACE-Step 1.5 |

Jeder Skill hat ein `scripts/check_setup.py`, das dir genau sagt, was fehlt. Ein Apple-Silicon-Mac mit 16 GB RAM ist die Basis, auf die die Medien-Skills abgestimmt sind.

## 🗂️ Repository-Aufbau

```text
skills/
├── .claude-plugin/         marketplace.json: ein Plugin pro Kategorie (die Gruppen in npx skills)
├── skills/                 ← npx skills durchsucht hier: skills/<category>/<skill>/SKILL.md
│   ├── media/              21 Videoschnitt-Skills
│   ├── finance/            Investment-Recherche
│   ├── social/             Schreiben für soziale Netzwerke
│   └── development/        demnächst
├── shared/
│   ├── py/editkit/         gemeinsamer Python-Code (Pfade, Timeline-Mathematik, ffmpeg, Locks…)
│   └── schemas/            JSON-Schemas für jede Datei im .edit/-Workspace
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  pytest-Suite mit synthetischen Footage-Fixtures
```

Jeder Skill-Ordner steht für sich: `SKILL.md`, `scripts/`, `references/`, `assets/`, dazu eine Kopie von `shared/`, die `tools/sync_shared.py` erzeugt. Die CI prüft, ob die Kopien übereinstimmen.

## 🤝 Einen Skill hinzufügen

1. Lege `skills/<category>/<skill-name>/` an, mit Kleinbuchstaben, Ziffern und Bindestrichen. Namen müssen kategorieübergreifend eindeutig sein.
2. Füge eine `SKILL.md` mit YAML-Frontmatter hinzu. `name` muss dem Ordnernamen entsprechen. `description` sollte sagen, was der Skill tut und wann man ihn benutzt, denn so entscheidet der Agent, ob er ihn lädt.

   ```markdown
   ---
   name: code-review
   description: Was dieser Skill macht und in welchen Situationen der Agent ihn verwenden soll.
   ---

   # Code Review

   Anweisungen für den Agenten…
   ```

3. Trage ihn in die `README.md` der Kategorie ein.
4. Trage seinen Pfad unter dem Plugin `<category>-skills` in `.claude-plugin/marketplace.json` ein (eine neue Kategorie bekommt ein neues Plugin). Dieses Plugin ist seine Gruppe in `npx skills add`. Ein vergessener Skill landet unter „Other“, und `tests/test_repo.py` schlägt fehl.
5. Prüfe ihn lokal:

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 Lizenz

[MIT](LICENSE) © 2026 Nick Huang. Tools von Drittanbietern behalten ihre eigenen Lizenzen: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) und weitere.

<div align="center">

Wenn dir diese Skills einen Abend Schnittarbeit sparen, hilft ein ⭐ anderen dabei, sie zu finden.

</div>
