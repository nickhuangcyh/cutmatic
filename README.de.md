<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · **Deutsch** · [Français](README.fr.md) · [Русский](README.ru.md)

# Du führst Regie. Dein Agent schneidet.

Mach aus einem Ordner voller Rohmaterial einen fertigen Vlog.<br>
Dein Coding-Agent wählt die Shots aus, schneidet die Story, legt Musik darunter und mischt den Ton.<br>
Du gibst jeden Schritt frei, ganz einfach im Gespräch.

<img src="assets/demo/making-of.gif" alt="Making-of eines echten Vlogs: 187 Rohclips, eine Anfrage an den Agenten, eine Notiz zum Rohschnitt, dann der fertige Film mit 3D-Routenkarten und Ortskarten" width="100%">

**187 Clips → ein 12-minütiger 4K-Film. Ohne ein einziges Mal ein Schnittprogramm zu öffnen.**

<a href="https://youtu.be/_uz3DvLbr9I"><img src="assets/demo/watch-the-film.jpg" alt="Den Film ansehen: Taipei Grand Trail, Abschnitt 3" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/_uz3DvLbr9I">Sieh dir den Film an, der so entstanden ist</a> (12:08, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-alle-21-video-skills)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

## 🚀 Schnellstart

Du brauchst [uv](https://docs.astral.sh/uv/) und [ffmpeg](https://ffmpeg.org/) (unter macOS: `brew install uv ffmpeg-full`). Dann installierst du die Skills auf einem der beiden Wege:

**Mit `npx skills`** (Claude Code, Cursor, Codex und andere Agenten):

```bash
npx skills add nickhuangcyh/cutmatic
```

**Oder als Claude-Code-Plugin:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@nickhuangcyh-skills
```

<details>
<summary>Weitere <code>npx skills</code>-Optionen</summary>

```bash
npx skills add nickhuangcyh/cutmatic --list              # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director  # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g   # install globally for Claude Code
```

Die interaktive Auswahl gruppiert die Skills nach Kategorie: Media, Finance und Social.

</details>

Öffne deinen Agenten in einem Ordner mit Footage und sag, was für ein Film es werden soll:

> *„Schneide diesen Ordner zu einem Vlog. Es ist eine Tageswanderung; halte ihn bei 10 bis 15 Minuten und fang mit einem kurzen Teaser an. Die GPX-Datei liegt im Ordner.“*

Der Agent liest jeden Clip, transkribiert, was du gesagt hast, und sieht sich jeden Shot an. Dann kommt er mit einer Story-Outline zurück. Geschnitten wird erst, wenn du OK sagst.

## 🥾 Warum ich das gebaut habe

Ich gehe wandern und filme die ganze Strecke mit einer Pocket-Kamera. Eine Wanderung zu filmen dauert einen Tag. Sie zu schneiden hat so viele Abende gekostet, dass sich mein Material immer weiter angestaut hat.

Ich wollte keine App, die *für* mich ein Video macht, und zwar auf ihre Art. Ich wollte einen Cutter, bei dem ich Regie führe: jemanden, der sich alles ansieht, den ersten Schnitt macht und Notizen so annimmt, wie es ein Mensch tun würde. Also habe ich mir einen aus Agent Skills gebaut. Der Film oben ist das Ergebnis. Alle Notizen habe ich ganz normal auf Chinesisch gegeben, und ein Schnittprogramm habe ich nie geöffnet.

## 🎬 So funktioniert's

Die Arbeit macht der Agent. Die Entscheidungen triffst du, an vier Gates.

1. **Der Agent sieht sich alles an.** Er liest jeden Clip (Länge, Rotation, GPS, Rec.709 / HLG / D-Log M), findet die Schnitte, bewertet Schärfe und Wackeln, transkribiert jedes Wort mit Zeitstempel und beschreibt jeden Shot.
2. **Gate 1 · Outline.** Du bekommst die Story: Szenen, Teaser, Musikplan und ob der Schnitt deinem Sprechen oder den Bildern folgt. Ändere sie, bevor irgendetwas geschnitten wird.
   > *„Nimm die Toiletten, den Getränkeautomaten und die Abzweigung am Ökoteich wieder rein.“*
3. **Gate 2 · Rohschnitt.** Ein schneller Schnitt mit eingebrannten Szenen- und Shot-Nummern, damit du auf alles zeigen kannst. Gib Notizen und wiederhole das, bis du zufrieden bist. Dieser Film hat 7 Runden gebraucht.
   > *„c002: Hinter den badenden Büffeln hustet ein Passant. Nimm den Teil ohne das Husten.“*<br>
   > *„c096 ist zu leise, und ‚hier stelle ich mich vor dem Regen unter‘ wird abgeschnitten. Lass es ganz drin.“*
4. **Gate 3 · Untertitel.** Eine Zeile pro Untertitel in `review.md`. Korrigiere jedes Wort, etwa einen Ortsnamen, den Whisper nicht kennen konnte. Deine Korrekturen hängen am gesprochenen Wort und überstehen deshalb einen neuen Schnitt.
5. **Gate 4 · Final.** Eine 1080p-Vorschau mit Musik, Mischung, Ortskarten und Untertiteln.
   > *„Die Hintergrundmusik ist ein bisschen laut.“*
6. **Fertig.** Der Agent rendert das 4K-Final und prüft es (Lautheit, Peaks, schwarze oder eingefrorene Frames, Lesegeschwindigkeit der Untertitel). Er kann den Schnitt in dein Schnittprogramm exportieren und, wenn du willst, YouTube-Titel, Beschreibung, Kapitel, Thumbnail und übersetzte Untertitel schreiben.

Die Notizen oben sind echt, übersetzt aus der Session, in der der Film entstanden ist.

## ✨ Was du bekommst

- **Eine Story, kein Highlight-Zusammenschnitt.** Die Schnitte sitzen zwischen den Wörtern. Füllwörter, Stotterer und Wiederholungen fliegen raus (der letzte Take bleibt). B-Roll liegt über dem Gesprochenen, und ein Teaser eröffnet den Film.
- **Untertitel für jedes Publikum.** Einzeilige SRT-Untertitel aus den ursprünglichen Wortzeiten, übersetzt mit Zeilenlänge und Lesegeschwindigkeit passend für jede Sprache.
- **Musik, die passt.** Tracks aus deiner eigenen Bibliothek, abgestimmt nach Tempo, Abschnitten und echten Enden. Oder Instrumentals, die mit ACE-Step 1.5 auf deinem Mac entstehen, ganz ohne Quellenangabe.
- **Ton, der überzeugt.** Leichte Stimmenbereinigung, Musik 18 dB unter der Sprache abgesenkt und −14 LUFS für YouTube, bei jedem Render gemessen.
- **Karten und Ortskarten aus deinem GPX.** 3D-Geländeanimationen der Route für jede Etappe und Ortskarten mit echter Höhe und Distanz.
- **Dein Film, dein Schnittprogramm.** Exportiere ein bildgenaues Projekt mit separaten Stems nach DaVinci Resolve, Final Cut Pro, Premiere Pro oder CapCut. Den Feinschliff kannst du dort machen, wenn du magst.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Kontaktbogen mit Shots, die der Agent beschrieben hat" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Rohschnitt-Frame mit eingebrannter Szene, Shot und Timecode" width="100%"> |
| Der Agent sieht sich jeden Shot an | Rohschnitt: Zeig per Nummer auf jeden Shot |
| <img src="assets/demo/route-map.jpg" alt="3D-Geländeanimation der Route aus einem GPX-Track" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Ortskarte mit Gipfelname und Höhe" width="100%"> |
| 3D-Routenkarte aus deinem GPX | Ortskarte mit der echten Höhe |

## 🔒 Erst lokal und kostenlos

Transkription (Whisper auf Apple Silicon), Musikgenerierung (ACE-Step 1.5, MIT), ffmpeg, OpenCV und librosa laufen alle auf deinem Rechner. Kein Abo, keine Credits, kein Wasserzeichen. Deine Videodateien werden lokal verarbeitet. Das Modell deines Agenten sieht Transkripte und kleine Kontaktbögen, nie die Videodateien. Cloud-Dienste (Transkription über Groq oder OpenAI, die YouTube-API) sind optional.

## 📚 Alle 21 Video-Skills

Jeder Skill funktioniert für sich und teilt einfache JSON-Dateien in einem `.edit/`-Ordner. Du kannst also einen, einige oder alle nutzen.

<details>
<summary><b>Kompletten Katalog anzeigen</b></summary>

| Phase | Skill | Was er macht |
| --- | --- | --- |
| Verstehen | [`video-ingest`](skills/media/video-ingest) | Liest Länge, Bildrate, Rotation, Zeit, GPS und Kamera jedes Clips; erkennt Rec.709 / HLG / D-Log M; erzeugt 720p-Proxys |
| | [`video-scenes`](skills/media/video-scenes) | Findet Schnitte, teilt lange Takes, schreibt Keyframes und beschriftete Kontaktbögen |
| | [`video-quality`](skills/media/video-quality) | Bewertet Schärfe, Wackeln, Belichtung und Gesichter; markiert unbrauchbare Shots und den besten Teil langer Shots |
| | [`video-transcribe`](skills/media/video-transcribe) | Wortgenaue Transkripte mit lokalem Whisper (mlx / faster-whisper) oder Groq; Glossar-Hinweise; markiert Füllwörter, Stotterer und Wiederholungen |
| | [`video-describe`](skills/media/video-describe) | Der Agent sieht sich jeden Kandidaten-Shot an und notiert Motiv, Ort, Handlung, Stimmung, Einstellungsart und einen Highlight-Score; parallele Subagenten für stundenlanges Material |
| | [`music-library`](skills/media/music-library) | Analysiert deinen eigenen Musikordner: BPM, Takte, Abschnitte, Lautheit, Eignung unter Sprache, echte Enden und nahtlose Loops; ordnet jedem Musikblock passende Tracks zu und schreibt die Credits |
| Erstellen | [`vlog-director`](skills/media/vlog-director) | Der Cutter: Outline, bildgenaue Timeline (Schnitte zwischen Wörtern, keine Füllwörter, B-Roll über Sprache, Teaser), Notizen bis zur Bildfixierung, die vier Gates |
| | [`video-captions`](skills/media/video-captions) | Einzeilige Untertitel aus dem fixierten Schnitt, Zeilenumbrüche an Wortgrenzen, deine Korrekturen bleiben über neue Schnitte erhalten; SRT |
| | [`music-generate`](skills/media/music-generate) | Erzeugt lokal Instrumentalmusik mit ACE-Step 1.5 (MIT), wenn die Bibliothek nichts Passendes hat; keine Quellenangabe nötig |
| | [`audio-master`](skills/media/audio-master) | Leichte Stimmenbereinigung, Musik um 18 dB unter der Sprache abgesenkt, Atmo leise gehalten, YouTube-Lautheit von −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Animierte Ortskarten (Name plus Höhe oder Distanz aus dem GPX), mit Transparenz über HyperFrames gerendert |
| | [`video-route-map`](skills/media/video-route-map) | 3D-Geländeanimationen der Route aus einem GPX, eine pro Etappe plus eine Übersicht, mit Live-Zähler für Distanz und Höhe |
| Ausliefern | [`video-render`](skills/media/video-render) | Rohschnitt, 1080p-Vorschau oder Final in voller Auflösung; rendert nur die geänderten Segmente neu |
| | [`video-qc`](skills/media/video-qc) | Technische Abnahme: Lautheit, True Peak, Clipping, schwarze oder eingefrorene Frames, Dauer, Länge und Lesegeschwindigkeit der Untertitel; ändert nichts |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`, Final Cut Pro `.fcpxml`, Premiere Pro `.xml`, mit Stems, J/L-Cuts, Markern und SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimentell:* schreibt einen neuen CapCut-Desktop-Entwurf und fasst deine eigenen Entwürfe nie an |
| Veröffentlichen | [`youtube-metadata`](skills/media/youtube-metadata) | Titelvorschläge, Beschreibung mit Kapiteln und Credits, Tags, Kategorie und Einstellungen aus dem fertigen Film; prüft YouTubes Grenzen, wartet auf dein OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 Thumbnails aus den stärksten echten Bildern des Films, großer Text, der den Titel ergänzt, Lesbarkeit auf Handy- und Seitenleistengröße geprüft |
| | [`video-localize`](skills/media/video-localize) | Schlägt Sprachen passend zu Film und Publikum vor, dann übersetzte Untertitel, Titel, Beschreibungen und Thumbnail-Text |
| | [`youtube-publish`](skills/media/youtube-publish) | Schreibt die freigegebenen Metadaten, Sprachen, Thumbnail, Untertitel und Playlist auf dein YouTube-Video; zeigt vorher jeden API-Aufruf und sein Kontingent |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Ordnet jeden Einbruch der Zuschauerbindung Szene, Clip und Worten zu; behält Lehren fürs nächste Video |

</details>

## 🧰 Außerdem in diesem Repo

| Skill | Was er macht |
| --- | --- |
| [`buyback-analyzer`](https://github.com/nickhuangcyh/skills/tree/main/skills/finance/buyback-analyzer) | Durchsucht SEC EDGAR nach neuen US-Aktienrückkäufen, schätzt deren Umfang, prüft, ob das Unternehmen wirklich kaufen wird und ob es günstig aussieht, und bewertet das kurzfristige Ereignis und den langfristigen Wert. *Nur zur Recherche, keine Anlageberatung.* |
| [`threads-post-coach`](https://github.com/nickhuangcyh/skills/tree/main/skills/social/threads-post-coach) | Prüft, überarbeitet und entwirft Threads-Posts und -Antworten nach Metas eigener Erklärung, wie Threads Beiträge empfiehlt. Erfindet nie deine Erlebnisse. |

Installiert werden sie genauso: `npx skills add nickhuangcyh/skills --skill buyback-analyzer` oder als Claude-Code-Plugin `finance-skills` / `social-skills`.

## 🛠️ Voraussetzungen

| Benötigt für | Was du installieren musst |
| --- | --- |
| Jeden Skill mit Skripten | [uv](https://docs.astral.sh/uv/) (die Skripte folgen PEP 723 und bringen ihre Abhängigkeiten selbst mit) |
| Video-Skills | [ffmpeg](https://ffmpeg.org/). Unter macOS nimm `brew install ffmpeg-full` für eingebrannte Untertitel, Timecode und HDR-Filter |
| Ortskarten | Node.js ≥ 22.19 (HyperFrames läuft über `npx`) |
| Routenkarten | Eine GPU mit Offscreen-OpenGL 3.3 (jeder Apple-Silicon-Mac) |
| Musikgenerierung | Apple Silicon oder eine NVIDIA-GPU, rund 13 GB Speicherplatz für ACE-Step 1.5 |

Jeder Skill hat ein `scripts/check_setup.py`, das dir genau sagt, was fehlt. Die Video-Skills sind auf Apple Silicon mit 16 GB RAM abgestimmt.

## ❓ FAQ

**Mit welchen Agenten funktioniert das?** Gebaut und getestet ist es mit Claude Code, das auch den Film oben gemacht hat. Die Skills folgen dem offenen [Agent Skills](https://github.com/vercel-labs/skills)-Format, also können auch Cursor, Codex und andere Agenten, die es unterstützen, sie laden.

**Ist das nur für Wanderfilme?** Nein. Jedes Material, in dem du in die Kamera sprichst oder einen Ort zeigst, funktioniert: Reisen, Vlogs, Rundgänge. GPX-Karten und Ortskarten sind optionale Extras.

**Wird mein Material hochgeladen?** Nein. Die schwere Arbeit läuft lokal. Das Modell deines Agenten sieht Transkripte und kleine Kontaktbögen, nicht deine Videodateien.

**Brauche ich einen Mac?** Auf Apple Silicon sind die Video-Skills abgestimmt. Die meisten Skripte laufen überall, wo uv und ffmpeg laufen (die CI läuft auf Linux). Routenkarten brauchen OpenGL 3.3, die Musikgenerierung braucht Apple Silicon oder eine NVIDIA-GPU.

**Kann ich den Schnitt selbst fertig machen?** Ja. Exportiere jederzeit nach DaVinci Resolve, Final Cut Pro, Premiere Pro oder CapCut und mach dort weiter.

## 💬 Community

- 🎬 **Einen Film damit gemacht?** Teil ihn in den [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). Ich würde ihn sehr gern sehen.
- ▶️ Mehr Filme auf [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Blicke hinter die Kulissen auf [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Beiträge sind willkommen. In [CONTRIBUTING.md](CONTRIBUTING.md) findest du den Aufbau des Repos und wie du einen Skill hinzufügst.

## 📄 Lizenz

[MIT](LICENSE) © 2026 Nick Huang. Tools von Drittanbietern behalten ihre eigenen Lizenzen: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) und weitere.

<div align="center">

Wenn dir diese Skills einen Abend Schnittarbeit sparen, hilft ein ⭐ anderen Creators dabei, sie zu finden.

</div>
