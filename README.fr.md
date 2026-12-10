<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills : dites ce que vous voulez ; l'agent monte le vlog, mixe le son et fait la recherche" width="100%">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · **Français** · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-catalogue-des-skills)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **Transformez un dossier de rushes en vlog terminé en une seule phrase.**
> Un ensemble d'[Agent Skills](https://github.com/vercel-labs/skills) open source qui permettent à votre agent de code de choisir les plans, monter l'histoire, écrire les sous-titres, composer et mixer la musique, rendre la vidéo et transmettre le projet à votre monteur. Avec en plus des skills de recherche en investissement.

```text
Vous :  Monte ce dossier en vlog. C'est une randonnée de deux jours ; ouvre avec un court teaser.
Agent : plan → premier montage → sous-titres → version finale, avec une pause à chaque étape pour avoir votre feu vert
```

## ✨ Pourquoi ce dépôt

- **🎬 Une vraie chaîne de montage, pas un jouet.** 21 skills vidéo couvrent le travail de l'ingestion à la livraison : détection des plans, notation de la qualité, transcription, description visuelle, plan de l'histoire, timeline précise à l'image près, sous-titres, musique, mixage, motion graphics, cartes d'itinéraire en 3D, contrôle qualité technique et export. Plus la publication optionnelle : métadonnées YouTube, miniatures, autres langues, mise en ligne et statistiques.
- **🧑‍⚖️ Vous restez le réalisateur.** L'agent s'arrête à quatre points de validation. Vous modifiez le montage en parlant (« supprime le deuxième plan du sommet, garde le moment où je ris »). Les numéros de plan et le timecode sont incrustés dans le premier montage, vous pouvez donc pointer n'importe quel passage.
- **🔒 Local et gratuit d'abord.** Whisper sur Apple Silicon (mlx), la génération de musique avec ACE-Step 1.5 (MIT), ffmpeg, OpenCV et librosa tournent tous sur votre Mac. Les API cloud sont facultatives.
- **📏 Mesuré, pas deviné.** `video-qc` vérifie chaque rendu : loudness de −14 LUFS, true peak, écrêtage, images noires ou figées inattendues, durée, longueur et vitesse de lecture des sous-titres. Il indique le plan et le skill qui doit corriger chaque problème.
- **🎞️ Passage de relais vers de vrais logiciels de montage.** Export vers DaVinci Resolve (`.otio`), Final Cut Pro (`.fcpxml`), Premiere Pro (`.xml` FCP7) ou sous forme de brouillon CapCut pour ordinateur. Tout reste précis à l'image près, avec des stems séparés pour pouvoir remixer.
- **🧩 Des petits skills, des contrats clairs.** Les skills ne s'appellent jamais entre eux. Ils partagent des fichiers JSON dans un espace de travail `.edit/` avec des [schémas](shared/schemas) publiés ; vous pouvez donc en utiliser un seul ou le remplacer par le vôtre.

## 🚀 Démarrage rapide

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

Le sélecteur interactif regroupe les skills par catégorie (Finance Skills, Media Skills, Social Skills). Avec Claude Code, vous pouvez aussi installer toute une catégorie comme plugin :

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

Ouvrez ensuite votre agent dans un dossier de rushes et dites ce que vous voulez :

- *« Monte ce dossier en vlog. C'est une randonnée de deux jours ; vise environ 12 minutes. »*
- *« Transcris mes clips et trouve les passages où je parle du sentier. »*
- *« Ajoute une animation 3D de l'itinéraire avant chaque étape à partir de ce GPX. »*
- *« Exporte le montage vers DaVinci Resolve. »*
- *« Passe en revue les annonces de rachat d'actions américaines du jour et dis-moi lesquelles valent le coup d'être suivies. »*

## 🎬 Comment se fabrique un vlog

```mermaid
flowchart LR
    A[📁 Rushes] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{Étape 1<br/>Plan}}
    G1 --> C[Timeline +<br/>premier montage]
    C --> G2{{Étape 2<br/>Image verrouillée}}
    G2 --> D[Sous-titres]
    D --> G3{{Étape 3<br/>Relecture des sous-titres}}
    G3 --> E[Musique · mixage<br/>cartons · cartes de parcours]
    E --> G4{{Étape 4<br/>Version finale}}
    G4 --> F[🎞️ Final 4K<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.vérifie chaque rendu.-> C
    QC -.-> E
    QC -.-> F
```

| Étape | Ce que vous relisez | Ce que vous pouvez faire |
| --- | --- | --- |
| **1 · Plan** | L'histoire : scènes, ordre, teaser, plan musical et stratégie de montage (guidé par la parole ou par l'image) | Réordonner, retirer ou ajouter des scènes avant tout montage |
| **2 · Premier montage** | Un montage rapide en proxy avec le son d'origine, plus les numéros de scène et le timecode incrustés | Donner vos remarques à l'oral, recommencer jusqu'à être satisfait, puis verrouiller l'image |
| **3 · Sous-titres** | `captions/review.md`, une ligne par sous-titre | Corriger n'importe quel mot. Les corrections sont conservées par mot source, elles survivent donc à un nouveau montage |
| **4 · Version finale** | Un aperçu 1080p avec musique, mixage, cartons de lieu et sous-titres | Valider, puis rendre la version finale en pleine résolution et l'exporter |

La transcription ne tourne qu'une seule fois, sur les rushes, *avant* le montage. Les sous-titres sont calés à partir de ces horodatages de mots une fois l'image verrouillée : rien n'est transcrit deux fois et rien ne se décale.

## 📚 Catalogue des skills

### 🎬 Vidéo : montage automatisé · [`skills/media`](skills/media)

| Étape | Skill | Ce qu'il fait |
| --- | --- | --- |
| Comprendre | [`video-ingest`](skills/media/video-ingest) | Lit la durée, la cadence, la rotation, l'heure, le GPS et la caméra de chaque clip ; détecte Rec.709 / HLG / D-Log M ; crée des proxys 720p |
| | [`video-scenes`](skills/media/video-scenes) | Repère les coupes, découpe les longues prises, produit des images clés et des planches contact annotées |
| | [`video-quality`](skills/media/video-quality) | Note la netteté, les tremblements, l'exposition et les visages ; signale les plans inutilisables et le meilleur passage des plans longs |
| | [`video-transcribe`](skills/media/video-transcribe) | Transcriptions horodatées au mot avec Whisper en local (mlx / faster-whisper) ou Groq ; indices de glossaire ; signale les tics de langage, bégaiements et reprises |
| | [`video-describe`](skills/media/video-describe) | L'agent regarde chaque plan candidat et note le sujet, le lieu, l'action, l'ambiance, le type de plan et un score d'intérêt ; sous-agents en parallèle pour des heures de rushes |
| | [`music-library`](skills/media/music-library) | Analyse votre propre dossier de musique : BPM, mesures, sections, loudness, compatibilité sous la voix, vraies fins et boucles parfaites ; associe des morceaux à chaque bloc musical et rédige les crédits |
| Créer | [`vlog-director`](skills/media/vlog-director) | Le monteur : plan, timeline précise à l'image (coupes entre les mots, sans tics de langage, B-roll sur la parole, teaser), remarques jusqu'au verrouillage de l'image, les quatre étapes de validation |
| | [`video-captions`](skills/media/video-captions) | Sous-titres d'une ligne à partir du montage verrouillé, retours à la ligne aux frontières des mots, vos corrections conservées d'un montage à l'autre ; SRT |
| | [`music-generate`](skills/media/music-generate) | Génère de la musique instrumentale en local avec ACE-Step 1.5 (MIT) quand la bibliothèque n'a rien d'adapté ; aucun crédit nécessaire |
| | [`audio-master`](skills/media/audio-master) | Nettoyage léger de la voix, musique baissée de 18 dB sous la parole, ambiance gardée discrète, loudness YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Cartons de lieu animés (nom plus altitude ou distance issues du GPX), rendus avec transparence via HyperFrames |
| | [`video-route-map`](skills/media/video-route-map) | Animations d'itinéraire sur relief 3D à partir d'un GPX, une par étape plus une vue d'ensemble, avec compteur de distance et d'altitude en direct |
| Livrer | [`video-render`](skills/media/video-render) | Premier montage, aperçu 1080p ou version finale en pleine résolution ; ne refait le rendu que des segments modifiés |
| | [`video-qc`](skills/media/video-qc) | Recette technique : loudness, true peak, écrêtage, images noires ou figées, durée, longueur et vitesse de lecture des sous-titres ; ne modifie rien |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` pour DaVinci Resolve, `.fcpxml` pour Final Cut Pro, `.xml` pour Premiere Pro, avec stems, J/L cuts, marqueurs et SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Expérimental :* écrit un nouveau brouillon CapCut pour ordinateur et ne touche jamais à vos propres brouillons |
| Publier | [`youtube-metadata`](skills/media/youtube-metadata) | Titres candidats, description avec chapitres et crédits, tags, catégorie et réglages à partir du film fini ; demande d'abord qui doit le trouver, vérifie les limites de YouTube, attend votre accord |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1 à 3 miniatures qui donnent envie de cliquer, tirées des meilleures images réelles : gros texte qui complète le titre, lisibilité vérifiée en taille mobile et barre latérale ; détourage ou retouche IA en option |
| | [`video-localize`](skills/media/video-localize) | Propose des langues selon le film et votre audience, puis traduit sous-titres (longueur de ligne et vitesse de lecture par langue), titres, descriptions et texte des miniatures |
| | [`youtube-publish`](skills/media/youtube-publish) | Écrit sur votre vidéo YouTube, via la Data API, les métadonnées validées, les autres langues, la miniature, les pistes de sous-titres et la playlist ; montre d'abord chaque appel et son quota, n'envoie que les changements |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Lit YouTube Analytics (rétention, sources, recherches, pays, CTR) et rattache chaque chute de rétention à la scène, au plan et aux paroles ; écrit un rapport et garde les leçons pour la prochaine vidéo |

### 📈 Finance : recherche en investissement · [`skills/finance`](skills/finance)

| Skill | Ce qu'il fait |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | Parcourt SEC EDGAR à la recherche de nouveaux rachats d'actions américains (autorisations, ASR, offres publiques de rachat), en estime l'ampleur, vérifie si l'entreprise va vraiment racheter et si elle paraît bon marché, et note à la fois l'événement à court terme et la valeur à long terme, avec des conditions d'entrée et de sortie |

> ⚠️ Les skills de finance sont destinés uniquement à la recherche et à l'apprentissage. Rien de ce qu'ils produisent ne constitue un conseil en investissement.

### 💬 Social : écrire pour les réseaux sociaux · [`skills/social`](skills/social)

| Skill | Ce qu'il fait |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | Analyse, réécrit et rédige des posts et des réponses Threads à partir de ce que Meta explique sur la façon dont Threads recommande les posts : votre propre point de vue, le précis plutôt que le général, des réponses qui font avancer la conversation, un seul tag de sujet pertinent ; n'invente jamais vos expériences |

### 💻 Développement · [`skills/development`](skills/development)

Bientôt : des skills de revue de code, de refactoring, de tests et de workflow Git.

## 🛠️ Prérequis

| Nécessaire pour | À installer |
| --- | --- |
| Tout skill avec des scripts | [uv](https://docs.astral.sh/uv/) (les scripts suivent PEP 723 et embarquent leurs propres dépendances) |
| Skills vidéo | [ffmpeg](https://ffmpeg.org/). Sur macOS, utilisez `brew install ffmpeg-full` pour l'incrustation des sous-titres, le timecode et les filtres HDR |
| Cartons de lieu | Node.js ≥ 22.19 (HyperFrames s'exécute via `npx`) |
| Cartes d'itinéraire | Un GPU compatible OpenGL 3.3 hors écran (n'importe quel Mac Apple Silicon) |
| Génération de musique | Apple Silicon ou un GPU NVIDIA, environ 13 Go d'espace disque pour ACE-Step 1.5 |

Chaque skill a un `scripts/check_setup.py` qui vous dit exactement ce qui manque. Un Apple Silicon avec 16 Go de RAM est la base sur laquelle les skills vidéo sont réglés.

## 🗂️ Structure du dépôt

```text
skills/
├── .claude-plugin/         marketplace.json : un plugin par catégorie (les groupes de npx skills)
├── skills/                 ← npx skills scanne ici : skills/<category>/<skill>/SKILL.md
│   ├── media/              21 skills de montage vidéo
│   ├── finance/            recherche en investissement
│   ├── social/             écriture pour les réseaux sociaux
│   └── development/        bientôt
├── shared/
│   ├── py/editkit/         Python partagé (chemins, calculs de timeline, ffmpeg, verrous…)
│   └── schemas/            schémas JSON de chaque fichier de l'espace de travail .edit/
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  suite pytest avec des rushes synthétiques comme fixtures
```

Chaque dossier de skill est autonome : `SKILL.md`, `scripts/`, `references/`, `assets/`, plus une copie de `shared/` produite par `tools/sync_shared.py`. La CI vérifie que les copies sont identiques.

## 🤝 Ajouter un skill

1. Créez `skills/<category>/<skill-name>/` avec des lettres minuscules, des chiffres et des tirets. Les noms doivent être uniques d'une catégorie à l'autre.
2. Ajoutez un `SKILL.md` avec un frontmatter YAML. `name` doit correspondre au nom du dossier. `description` doit dire ce que fait le skill et quand l'utiliser, car c'est ainsi que l'agent décide de le charger.

   ```markdown
   ---
   name: code-review
   description: Ce que fait ce skill, et les situations dans lesquelles l'agent doit l'utiliser.
   ---

   # Code Review

   Instructions pour l'agent…
   ```

3. Ajoutez-le au `README.md` de la catégorie.
4. Ajoutez son chemin sous le plugin `<category>-skills` dans `.claude-plugin/marketplace.json` (une nouvelle catégorie reçoit un nouveau plugin). Ce plugin est son groupe dans `npx skills add`. Un skill oublié atterrit dans « Other » et fait échouer `tests/test_repo.py`.
5. Vérifiez-le en local :

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 Licence

[MIT](LICENSE) © 2026 Nick Huang. Les outils tiers gardent leurs propres licences : ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) et d'autres.

<div align="center">

Si ces skills vous font gagner une soirée de montage, une ⭐ aide d'autres personnes à les trouver.

</div>
