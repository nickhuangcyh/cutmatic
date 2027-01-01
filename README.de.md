<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · **Deutsch** · [Français](README.fr.md) · [Русский](README.ru.md)

# cutmatic

### Du führst Regie. Dein Agent schneidet.

Mach aus einem Ordner voller Rohmaterial einen fertigen Vlog.<br>
Sag, was du ändern willst, und sieh zu, wie sich die Timeline ändert.

<img src="assets/demo/studio-demo.gif" alt="Ein echter Schnitt als Bildschirmaufnahme: Ein Satz genügt, und der Agent legt mit 534 Clips einer Japanreise los. Er hört jedes Wort, sieht sich jeden Shot an, zeigt eine Gliederung, und der erste Schnitt wächst Tag für Tag in der Timeline. Auf die Bitte, den Schnee länger zu zeigen, wird der Clip länger, auf die Bitte um leisere Musik wird sie leiser, zuletzt kommen Untertitel, Musik und Ortskarten dazu" width="100%"><br>
<sub>Ein echter Schnitt als Bildschirmaufnahme (Studio und Chat auf Chinesisch) mit 534 Clips einer Japanreise. Wartezeiten laufen im Zeitraffer.</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**534 Clips → ein 23-minütiger 4K-Film über fünf Tage in Japan.**<br>
Ein kürzerer, <a href="https://youtu.be/_uz3DvLbr9I">12 Minuten aus 187 Clips</a>, hat etwa eine Stunde gedauert:<br>
30 Minuten arbeitet der Agent, 30 Minuten gebe ich Notizen. Von Hand: 6 bis 18 Stunden.

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film.jpg" alt="Den Film ansehen: In Hokuriku, Japan, wird aus Herbstlaub Schnee" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">Sieh dir den Film an, der so entstanden ist</a> (23:11, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-alle-25-video-skills)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-hier-starten)

</div>

## 🎛️ Das Studio: selbst ziehen oder einfach sagen

<img src="assets/demo/studio.jpg" alt="Das Studio: oben Bild und Untertitel, unten die Timeline mit Szenen, Ortskarten, Untertiteln, B-Roll, Stimme und Musik" width="100%">

Sag *„Öffne das Studio“*, und der Schnitt öffnet sich in Chrome und lässt sich sofort abspielen. Es läuft nur auf deinem Rechner, und gerendert wird erst beim Export.

- **Von Hand.** Clip verlängern, teilen, löschen, verschieben oder den Shot austauschen, Untertitel direkt überschreiben, Ortskarten bearbeiten, Musik leiser stellen. Du siehst und hörst es sofort.
- **Im Gespräch.** Wähl einen Clip und sag dem Agenten *„Lass den laufen, bis ich ausgeredet habe“*. Er ändert dieselbe Timeline vor deinen Augen, und Rückgängig gilt für euch beide.
- **Einmal exportieren.** Musik, Mischung, Rendern und Qualitätsprüfung laufen in einem Durchgang, und nur Geändertes entsteht neu. Bei einem 12-Minuten-Film dauerte der neue 1080p-Export nach einer Clip-Änderung unter 3 Minuten. Währenddessen kannst du weiterschneiden.

## ⏱️ Vorher und nachher

Derselbe [12-minütige Wanderfilm](https://youtu.be/_uz3DvLbr9I), geschnitten aus 187 Clips auf einem M1 Pro MacBook Pro.

| Schritt | Von Hand | Mit cutmatic |
| --- | --- | --- |
| Material sichten | Jeden Clip durchscrubben und Notizen machen | Der Agent liest, transkribiert und beschreibt jeden Shot |
| Rohschnitt | Stundenlang an der Timeline | Der Agent schlägt eine Story und einen Schnitt vor. Du gibst Notizen im Gespräch |
| Musik und Ton | Tracks suchen, Pegel fahren | Tracks aus deiner Bibliothek eingepasst oder generiert, Musik unter der Sprache abgesenkt, −14 LUFS |
| Untertitel und Ortskarten | Jede Zeile tippen und timen | Aus den Wortzeiten erstellt. Ortskarten und 3D-Routenkarten aus deinem GPX |
| Farbe und Export | Log-Material umwandeln, rendern, prüfen | HLG und D-Log M per Tone-Mapping, 4K-Render, automatische QC |
| YouTube | Titel, Kapitel, Übersetzungen schreiben, hochladen | Als Entwurf zu deiner Freigabe, dann in einem Schritt auf dein Video geschrieben |
| **Gesamt** | **6–18 Stunden über 2–4 Tage** | **Etwa 1 Stunde, die Hälfte davon arbeitet der Agent allein** |

## 🚀 Hier starten

**Noch nie einen Coding-Agenten benutzt?** Du musst nicht programmieren können. Du tippst einmal zwei Befehle, danach redest du einfach.

**1. Besorg dir einen Agenten.** Jeder dieser drei funktioniert. Mit jedem wurde schon ein kompletter Film mit cutmatic gemacht, jeweils mit dem 20-$-Monatsplan des Anbieters:

| Agent | Plan |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. Installiere cutmatic.** Öffne das Terminal und füge ein:

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

Die erste Zeile installiert die Video-Tools ([Homebrew](https://brew.sh) wird benötigt). Die zweite fügt deinem Agenten die Skills hinzu.

**3. Öffne den Agenten in deinem Footage-Ordner und sag, was für ein Film es werden soll.**

```bash
cd ~/Movies/my-hike
claude        # or: codex, gemini
```

> *„Schneide diesen Ordner zu einem Vlog. Es ist eine Tageswanderung; halte ihn bei 10 bis 15 Minuten und fang mit einem kurzen Teaser an. Die GPX-Datei liegt im Ordner.“*

Der Agent liest jeden Clip, transkribiert, was du gesagt hast, und sieht sich jeden Shot an. Dann kommt er mit einer Story-Outline zurück. Geschnitten wird erst, wenn du OK sagst.

<details>
<summary>Weitere Installationswege</summary>

**Als Claude-Code-Plugin:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**Weitere `npx skills`-Optionen:**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 Warum ich das gebaut habe

Ich gehe wandern und filme die ganze Strecke mit einer Pocket-Kamera. Eine Wanderung zu filmen dauert einen Tag. Sie zu schneiden hat mich 2 bis 4 Tage voller Abende gekostet, deshalb hat sich mein Material immer weiter angestaut.

Ich wollte keine App, die *für* mich ein Video macht, und zwar auf ihre Art. Ich wollte einen Cutter, bei dem ich Regie führe: jemanden, der sich alles ansieht, den ersten Schnitt macht und Notizen so annimmt, wie es ein Mensch tun würde. Also habe ich mir einen aus Agent Skills gebaut. [Dieser 12-minütige Wanderfilm](https://youtu.be/_uz3DvLbr9I) ist eines der Ergebnisse. Alle Notizen habe ich ganz normal auf Chinesisch gegeben, und ein Schnittprogramm habe ich nie geöffnet.

## 🎬 So funktioniert's

Es funktioniert wie ein Schnittassistent. Die Arbeit macht der Agent. Die Entscheidungen triffst du, an vier Gates.

1. **Der Agent sieht sich alles an.** Er liest jeden Clip (Länge, Rotation, GPS, Rec.709 / HLG / D-Log M), findet die Schnitte, bewertet Schärfe und Wackeln, transkribiert jedes Wort mit Zeitstempel und beschreibt jeden Shot.
2. **Gate 1 · Outline.** Du bekommst die Story: Szenen, Teaser, Musikplan und ob der Schnitt deinem Sprechen oder den Bildern folgt. Ändere sie, bevor irgendetwas geschnitten wird.
   > *„Nimm die Toiletten, den Getränkeautomaten und die Abzweigung am Ökoteich wieder rein.“*
3. **Gate 2 · Rohschnitt.** Eine erste Fassung, in der jede Szene und jeder Shot eine Nummer hat, damit du auf alles zeigen kannst. Spiel sie sofort im Studio ab oder sieh dir ein schnelles Rendering an. Gib Notizen und wiederhole das, bis du zufrieden bist. Der Wanderfilm hat 7 Runden gebraucht.
   > *„c002: Hinter den badenden Büffeln hustet ein Passant. Nimm den Teil ohne das Husten.“*<br>
   > *„c096 ist zu leise, und ‚hier stelle ich mich vor dem Regen unter‘ wird abgeschnitten. Lass es ganz drin.“*
4. **Gate 3 · Untertitel.** Klick im Studio auf einen Untertitel oder bearbeite `review.md`, eine Zeile pro Untertitel. Korrigiere jedes Wort, etwa einen Ortsnamen, den Whisper nicht kennen konnte. Deine Korrekturen hängen am gesprochenen Wort und überstehen deshalb einen neuen Schnitt.
5. **Gate 4 · Final.** Der ganze Film mit Musik, Mischung, Ortskarten und Untertiteln, im Studio oder als 1080p-Vorschau.
   > *„Die Hintergrundmusik ist ein bisschen laut.“*
6. **Fertig.** Der Agent rendert das 4K-Final und prüft es (Lautheit, Peaks, schwarze oder eingefrorene Frames, Lesegeschwindigkeit der Untertitel). Er kann den Schnitt in dein Schnittprogramm exportieren und ihn auf YouTube veröffentlichen, wenn du es sagst.

Die Notizen oben sind echt, übersetzt aus der Session, in der der Wanderfilm entstanden ist.

## ✨ Was du bekommst

- **Notizen im Gespräch, so viele Runden wie nötig.** Das ist keine Ein-Klick-Generierung. Du sagst mit deinen eigenen Worten, was nicht passt, und der nächste Schnitt behebt es. Die Schnitte sitzen zwischen den Wörtern. Füllwörter, Stotterer und Wiederholungen fliegen raus (der letzte Take bleibt). B-Roll liegt über dem Gesprochenen, und ein Teaser eröffnet den Film.
- **Dein Film, dein Schnittprogramm.** Exportiere jederzeit ein bildgenaues Projekt mit separaten Stems nach DaVinci Resolve, Final Cut Pro, Premiere Pro oder CapCut. Den Feinschliff kannst du dort machen, wenn du magst.
- **Auf deinem Rechner, ohne zusätzliches Abo.** Keine Credits, kein Wasserzeichen, kein Upload. Die schwere Arbeit läuft lokal.
- **Die ganze Pipeline, vom Rohmaterial bis zum nächsten Video.**
  - *Untertitel für jedes Publikum:* einzeilige SRT-Untertitel aus den ursprünglichen Wortzeiten, übersetzt mit Zeilenlänge und Lesegeschwindigkeit passend für jede Sprache.
  - *Musik, die passt:* Tracks aus deiner eigenen Bibliothek, abgestimmt nach Tempo, Abschnitten und echten Enden. Oder Instrumentals, die mit ACE-Step 1.5 auf deinem Mac entstehen, ganz ohne Quellenangabe.
  - *Ton, der überzeugt:* leichte Stimmenbereinigung, Musik 18 dB unter der Sprache abgesenkt und −14 LUFS für YouTube, bei jedem Render gemessen.
  - *Karten und Ortskarten aus deinem GPX:* 3D-Geländeanimationen der Route für jede Etappe und Ortskarten mit echter Höhe und Distanz.
  - *Veröffentlichen in einem Schritt:* Titel, Beschreibungen, Kapitel, Thumbnails und Untertitel in jeder Sprache, die du wählst, nach deiner Freigabe über die YouTube Data API auf dein YouTube-Video geschrieben.
  - *Lernen fürs nächste Mal:* Zuschauerbindung, Wiedergabezeit und Publikum aus YouTube Analytics, zurückgeführt auf genau die Szene, den Clip und die Worte, bei denen Zuschauer abgesprungen sind, mit Vorschlägen für dein nächstes Video.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Kontaktbogen mit Shots, die der Agent beschrieben hat" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Rohschnitt-Frame mit eingebrannter Szene, Shot und Timecode" width="100%"> |
| Der Agent sieht sich jeden Shot an | Rohschnitt: Zeig per Nummer auf jeden Shot |
| <img src="assets/demo/route-map.jpg" alt="3D-Geländeanimation der Route aus einem GPX-Track" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Ortskarte mit Name und Höhe eines Aussichtspunkts in den Bergen" width="100%"> |
| 3D-Routenkarte aus deinem GPX<br><sub>Line © OpenStreetMap contributors</sub> | Ortskarte mit der echten Höhe |

**Ein Video, ein Thumbnail in jeder Sprache.** `video-localize` übersetzt den Thumbnail-Text und `video-thumbnail` zeichnet ihn ein, so sehen Zuschauer den Titel in ihrer eigenen Sprache.

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>6 weitere Sprachen</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 Was anders ist

| | Ein-Klick-Auto-Edit-Apps | Transkriptbasierte Editoren | cutmatic |
| --- | --- | --- | --- |
| Wer über den Schnitt entscheidet | Die App, nach einer Vorlage | Du, Zeile für Zeile im Text | Der Agent schlägt vor, du gibst an vier Gates frei |
| Wie du etwas änderst | Neu generieren oder von Hand korrigieren | Den Text bearbeiten, dann die Timeline feinjustieren | Sag es: *„c096 wird abgeschnitten. Lass es ganz drin.“* Oder zieh es selbst im Studio |
| Wohin dein Material geht | Oft in die Cloud hochgeladen | Hängt von der App ab | Bleibt auf deinem Rechner |
| Was es kostet | Abo oder Credits | Abo | Der KI-Plan, den du vielleicht schon hast. Die Tools sind kostenlos |
| Fertigstellen woanders | Oft in der App gefangen | Hängt von der App ab | Resolve, Final Cut, Premiere oder CapCut, mit Stems |

## 🔒 Erst lokal und kostenlos

Transkription (Whisper auf Apple Silicon), Musikgenerierung (ACE-Step 1.5, MIT), ffmpeg, OpenCV und librosa laufen alle auf deinem Rechner. Kein Abo, keine Credits, kein Wasserzeichen. Deine Videodateien werden lokal verarbeitet. Das Modell deines Agenten sieht Transkripte und kleine Kontaktbögen, nie die Videodateien. Cloud-Dienste (Transkription über Groq oder OpenAI, die YouTube-API) sind optional.

## 📚 Alle 25 Video-Skills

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
| Erstellen | [`vlog-director`](skills/media/vlog-director) | Der Cutter: Outline, bildgenaue Timeline (Schnitte zwischen Wörtern, keine Füllwörter, B-Roll über Sprache, Teaser), Notizen bis zur Bildfixierung, die vier Gates; listet auf, was vom Gesprochenen fehlt |
| | [`video-captions`](skills/media/video-captions) | Einzeilige Untertitel aus dem fixierten Schnitt, Zeilenumbrüche an Wortgrenzen, deine Korrekturen bleiben über neue Schnitte erhalten; SRT |
| | [`music-generate`](skills/media/music-generate) | Erzeugt lokal Instrumentalmusik mit ACE-Step 1.5 (MIT), wenn die Bibliothek nichts Passendes hat; keine Quellenangabe nötig |
| | [`audio-master`](skills/media/audio-master) | Leichte Stimmenbereinigung, Musik um 18 dB unter der Sprache abgesenkt, Atmo leise gehalten, YouTube-Lautheit von −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Animierte Ortskarten (Name plus Höhe oder Distanz aus dem GPX), mit Transparenz über HyperFrames gerendert; warnt, wenn eine Karte ein Gesicht verdecken würde |
| | [`video-route-map`](skills/media/video-route-map) | 3D-Geländeanimationen der Route aus einem GPX, eine pro Etappe plus eine Übersicht, mit Live-Zähler für Distanz und Höhe; kann ein verrauschtes GPX vorher glätten |
| | [`video-redact`](skills/media/video-redact) | Verpixelt Gesichter (und von dir gezogene Rahmen für Kennzeichen oder Namensschilder) in ausgewählten Clips; verfolgt Gesichter, zeigt zuerst einen Prüfbogen, die restliche Pipeline nutzt die verpixelte Kopie |
| | [`video-studio`](skills/media/video-studio) | Spielt den Schnitt sofort im Browser ab, ohne Rendern, und lässt dich ihn dort ändern: Clips ziehen, Untertitel tippen, Musik leiser stellen, andere Aufnahmen einsetzen. Dein Agent bearbeitet dieselbe Timeline, mit gemeinsamem Rückgängig; exportiert wird erst, wenn alles passt. Läuft nur auf deinem Computer (Chrome) |
| Ausliefern | [`video-render`](skills/media/video-render) | Rohschnitt, 1080p-Vorschau oder Final in voller Auflösung; rendert nur die geänderten Segmente neu |
| | [`video-qc`](skills/media/video-qc) | Technische Abnahme: Lautheit, True Peak, Clipping, schwarze oder eingefrorene Frames, Dauer, Länge und Lesegeschwindigkeit der Untertitel; ändert nichts; erstellt auch Kontaktbögen von jedem Teil des Films |
| | [`video-export-otio`](skills/media/video-export-otio) | DaVinci Resolve `.otio`, Final Cut Pro `.fcpxml`, Premiere Pro `.xml`, mit Stems, J/L-Cuts, Markern und SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimentell:* schreibt einen neuen CapCut-Desktop-Entwurf und fasst deine eigenen Entwürfe nie an |
| Veröffentlichen | [`youtube-metadata`](skills/media/youtube-metadata) | Titelvorschläge, Beschreibung mit Kapiteln und Credits, Tags, Kategorie und Einstellungen aus dem fertigen Film; prüft YouTubes Grenzen, wartet auf dein OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 Thumbnails aus den stärksten echten Bildern des Films, großer Text, der den Titel ergänzt, Lesbarkeit auf Handy- und Seitenleistengröße geprüft; zeigt deine schärfsten Bilder, damit du das Gesicht auswählst |
| | [`video-localize`](skills/media/video-localize) | Schlägt Sprachen passend zu Film und Publikum vor, dann übersetzte Untertitel, Titel, Beschreibungen und Thumbnail-Text |
| | [`video-shorts`](skills/media/video-shorts) | Inszeniert 2–3 vertikale Shorts / Reels aus dem fertigen Film: je ein Aufhänger, Bild im 4:3- oder 16:9-Rahmen, eingebrannter Titel und Untertitel, ein Schlusssatz, der zum ganzen Video führt, Cover und eine Instagram-Version |
| | [`youtube-publish`](skills/media/youtube-publish) | Schreibt die freigegebenen Metadaten, Sprachen, Thumbnail, Untertitel und Playlist auf dein YouTube-Video; zeigt vorher jeden API-Aufruf und sein Kontingent; aktualisiert und plant auch deine Shorts |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Ordnet jeden Einbruch der Zuschauerbindung Szene, Clip und Worten zu; behält Lehren fürs nächste Video |
| | [`vlog-retro`](skills/media/vlog-retro) | Liest die Schnittsitzung (deine Korrekturen, Fehler, Handarbeit) und behält das Gelernte: Kanal- und Serieneinstellungen für die nächste Folge, Korrekturen an den Skills |

</details>

## 🛠️ Voraussetzungen

| Benötigt für | Was du installieren musst |
| --- | --- |
| Gespräche mit dem Cutter | Ein Agent: Claude Code, Codex oder Gemini CLI, mit seinem 20-$-Monatsplan oder höher |
| Jeden Skill mit Skripten | [uv](https://docs.astral.sh/uv/) (die Skripte folgen PEP 723 und bringen ihre Abhängigkeiten selbst mit) |
| Video-Skills | [ffmpeg](https://ffmpeg.org/). Unter macOS nimm `brew install ffmpeg-full` für eingebrannte Untertitel, Timecode und HDR-Filter |
| Ortskarten | Node.js ≥ 22.19 (HyperFrames läuft über `npx`) |
| Das Studio | [Google Chrome](https://www.google.com/chrome/) |
| Routenkarten | Eine GPU mit Offscreen-OpenGL 3.3 (jeder Apple-Silicon-Mac) |
| Musikgenerierung | Apple Silicon oder eine NVIDIA-GPU, und rund 13 GB Speicherplatz für ACE-Step 1.5 |

Jeder Skill hat ein `scripts/check_setup.py`, das dir genau sagt, was fehlt. Die Video-Skills sind auf Apple Silicon mit 16 GB RAM abgestimmt.

## ❓ FAQ

**Muss ich programmieren können?** Nein. Zum Installieren fügst du einmal zwei Befehle ein. Danach redest du ganz normal mit dem Agenten, in deiner eigenen Sprache.

**Was kostet das?** Den 20-$-Monatsplan des Agenten, den du nutzt (Claude Pro, ChatGPT Plus oder Google AI Pro), den du vielleicht schon hast. Alles andere ist kostenlos und läuft auf deinem Rechner.

**Wie lange dauert das?** Der [12-minütige Wanderfilm](https://youtu.be/_uz3DvLbr9I) hat auf einem M1 Pro MacBook Pro etwa eine Stunde gedauert: 30 Minuten hat der Agent gearbeitet, 30 Minuten habe ich gesichtet und Notizen gegeben. Von Hand hat es mich 6 bis 18 Stunden über 2 bis 4 Tage gekostet.

**Mit welchen Agenten funktioniert das?** Mit Claude Code, Codex und Gemini CLI wurde jeweils schon ein kompletter Film gemacht. Die Skills folgen dem offenen [Agent Skills](https://github.com/vercel-labs/skills)-Format, also funktionieren vielleicht auch andere Agenten, die es unterstützen.

**Ist das nur für Wanderfilme?** Nein. Jedes Material, in dem du in die Kamera sprichst oder einen Ort zeigst, funktioniert: Reisen, Vlogs, Rundgänge. GPX-Karten und Ortskarten sind optionale Extras.

**Wird mein Material hochgeladen?** Nein. Die schwere Arbeit läuft lokal. Das Modell deines Agenten sieht Transkripte und kleine Kontaktbögen, nicht deine Videodateien.

**Brauche ich einen Mac?** Auf Apple Silicon sind die Video-Skills abgestimmt. Die meisten Skripte laufen überall, wo uv und ffmpeg laufen (die CI läuft auf Linux). Routenkarten brauchen OpenGL 3.3, die Musikgenerierung braucht Apple Silicon oder eine NVIDIA-GPU.

**Kann ich den Schnitt selbst fertig machen?** Ja. Zieh, trimm und korrigiere Untertitel im Studio, oder exportiere jederzeit nach DaVinci Resolve, Final Cut Pro, Premiere Pro oder CapCut und mach dort weiter.

## 💬 Community

- 🎬 **Einen Film damit gemacht?** Teil ihn in den [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). Ich würde ihn sehr gern sehen.
- ▶️ Mehr Filme auf [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Blicke hinter die Kulissen auf [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Beiträge sind willkommen. In [CONTRIBUTING.md](CONTRIBUTING.md) findest du den Aufbau des Repos und wie du einen Skill hinzufügst.

<sub>Du suchst meine anderen Skills, etwa den Aktienrückkauf-Analyzer und den Threads-Post-Coach? Die findest du in [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills).</sub>

## 📄 Lizenz

[MIT](LICENSE) © 2026 Nick Huang. Tools von Drittanbietern behalten ihre eigenen Lizenzen: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) und weitere.

<div align="center">

Wenn dir cutmatic einen Abend Schnittarbeit spart, hilft ein ⭐ anderen Creators dabei, es zu finden.

</div>
