<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · **Français** · [Русский](README.ru.md)

# cutmatic

### Vous réalisez. Votre agent monte.

Transformez un dossier de rushes en vlog terminé.<br>
Dites ce que vous voulez changer, et regardez la timeline changer.

<img src="assets/demo/studio-demo.gif" alt="Un vrai montage filmé à l'écran : une phrase suffit pour lancer l'agent sur 534 clips d'un voyage au Japon ; il écoute chaque mot, regarde chaque plan, propose un plan du film, et le premier montage grandit jour par jour sur la timeline ; quand on demande de garder la neige plus longtemps, le clip s'allonge ; quand on demande une musique moins forte, elle baisse ; enfin arrivent sous-titres, musique et cartons de lieu" width="100%"><br>
<sub>Un vrai montage filmé à l'écran (Studio et chat en chinois), avec 534 clips d'un voyage au Japon. Les attentes sont accélérées.</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**534 clips → un film 4K de 23 minutes sur cinq jours au Japon.**<br>
Un film plus court, <a href="https://youtu.be/_uz3DvLbr9I">12 minutes à partir de 187 clips</a>, a pris environ une heure :<br>
30 minutes de travail pour l'agent, 30 minutes de remarques pour moi. À la main : de 6 à 18 heures.

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film.jpg" alt="Voir le film : l'automne tourne à la neige dans le Hokuriku, au Japon" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">Voir le film qu'il a monté</a> (23:11, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-les-25-skills-vidéo)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-commencez-ici)

</div>

## 🎛️ Le Studio : à la souris, ou à la voix

<img src="assets/demo/studio.jpg" alt="Le Studio : en haut, l'image et les sous-titres ; en bas, la timeline avec scènes, cartons de lieu, sous-titres, B-roll, voix et musique" width="100%">

Dites *« ouvre le Studio »* et le montage s'ouvre dans Chrome, prêt à être lu. Il tourne uniquement sur votre ordinateur, et rien n'est rendu avant l'export.

- **À la main.** Allongez un clip, coupez-le, supprimez-le, déplacez-le ou changez de plan, corrigez un sous-titre sur place, modifiez un carton de lieu, baissez la musique. Vous le voyez et l'entendez aussitôt.
- **En parlant.** Choisissez un clip et dites à l'agent *« laisse-le jusqu'à la fin de ma phrase »*. Il modifie la même timeline sous vos yeux, et l'annulation est commune.
- **Un seul export.** Musique, mixage, rendu et contrôle qualité s'enchaînent, et seul ce qui a changé est refait. Sur un film de 12 minutes, un nouvel export 1080p après la modification d'un clip a pris moins de 3 minutes. Vous pouvez continuer à monter pendant ce temps.

## ⏱️ Avant et après

Le même [film de randonnée de 12 minutes](https://youtu.be/_uz3DvLbr9I), monté à partir de 187 clips sur un MacBook Pro M1 Pro.

| Étape | À la main | Avec cutmatic |
| --- | --- | --- |
| Visionner les rushes | Parcourir chaque clip et prendre des notes | L'agent lit, transcrit et décrit chaque plan |
| Premier montage | Des heures sur la timeline | L'agent propose une histoire et un montage. Vous donnez vos remarques en parlant |
| Musique et son | Chercher des morceaux, ajuster les niveaux | Morceaux tirés de votre bibliothèque ou générés, musique baissée sous la parole, −14 LUFS |
| Sous-titres et cartons de lieu | Taper et caler chaque ligne | Construits à partir des horodatages des mots. Cartons de lieu et cartes d'itinéraire 3D tirés de votre GPX |
| Couleur et export | Convertir les rushes log, faire le rendu, vérifier | Tone mapping HLG et D-Log M, rendu 4K, contrôle qualité automatique |
| YouTube | Rédiger titres, chapitres, traductions, mettre en ligne | Rédigés pour votre accord, puis écrits sur votre vidéo en une seule étape |
| **Total** | **6 à 18 heures sur 2 à 4 jours** | **Environ 1 heure, dont la moitié où l'agent travaille seul** |

## 🚀 Commencez ici

**Jamais utilisé d'agent de code ?** Pas besoin de savoir coder. Vous tapez deux commandes une seule fois, puis vous parlez.

**1. Choisissez un agent.** N'importe lequel de ceux-ci fonctionne. Chacun a monté un film complet avec cutmatic, avec l'abonnement à 20 $/mois de son éditeur :

| Agent | Abonnement |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. Installez cutmatic.** Ouvrez le Terminal et collez :

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

La première ligne installe les outils vidéo ([Homebrew](https://brew.sh) requis). La seconde ajoute les skills à votre agent.

**3. Ouvrez l'agent dans votre dossier de rushes et dites-lui de quoi parle le film.**

```bash
cd ~/Movies/my-hike
claude        # or: codex, gemini
```

> *« Monte ce dossier en vlog. C'est une randonnée d'une journée ; vise 10 à 15 minutes et ouvre avec un court teaser. Le GPX est dans le dossier. »*

L'agent lit chaque clip, transcrit ce que vous avez dit et regarde chaque plan. Puis il revient avec une trame de l'histoire. Rien n'est coupé avant votre feu vert.

<details>
<summary>Autres façons d'installer</summary>

**Comme plugin Claude Code :**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**Plus d'options pour `npx skills` :**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 Pourquoi j'ai créé ce projet

Je fais de la randonnée, et je filme tout le sentier avec une caméra de poche. Filmer une rando prend une journée. La monter me prenait 2 à 4 jours de soirées, si bien que mes rushes ne cessaient de s'accumuler.

Je ne voulais pas d'une appli qui fasse la vidéo *à ma place*, à sa façon. Je voulais un monteur que je puisse diriger : quelqu'un qui regarde tout, fait un premier montage et prend des remarques comme le ferait une personne. Alors je l'ai construit avec des Agent Skills. [Ce film de randonnée de 12 minutes](https://youtu.be/_uz3DvLbr9I) en est un des résultats. J'ai donné toutes mes remarques en chinois, tout simplement, et je n'ai jamais ouvert de logiciel de montage.

## 🎬 Comment ça marche

Ça fonctionne comme un assistant monteur. L'agent fait le travail. Vous tranchez à quatre étapes de validation.

1. **L'agent regarde tout.** Il lit chaque clip (durée, rotation, GPS, Rec.709 / HLG / D-Log M), repère les coupes, note la netteté et les tremblements, transcrit chaque mot avec son horodatage et décrit chaque plan.
2. **Étape 1 · Trame.** Vous recevez l'histoire : scènes, teaser, choix musicaux, et si le montage suit votre parole ou les images. Modifiez-la avant que quoi que ce soit ne soit coupé.
   > *« Remets les toilettes, le distributeur automatique et l'embranchement de la mare écologique. »*
3. **Étape 2 · Premier montage.** Une première version où chaque scène et chaque plan porte un numéro, pour pouvoir désigner n'importe quel passage. Lisez-la aussitôt dans le Studio, ou regardez un rendu rapide. Donnez vos remarques et recommencez jusqu'à être satisfait. Le film de randonnée a demandé 7 allers-retours.
   > *« c002 : un passant tousse derrière la mare aux buffles. Prends la partie sans la toux. »*<br>
   > *« c096 est trop faible, et “ici, à l'abri de la pluie” est coupé. Garde-le en entier. »*
4. **Étape 3 · Sous-titres.** Cliquez sur un sous-titre dans le Studio, ou modifiez `review.md`, une ligne par sous-titre. Corrigez n'importe quel mot, comme un nom de lieu que Whisper ne pouvait pas connaître. Vos corrections sont liées au mot prononcé : elles survivent donc à un nouveau montage.
5. **Étape 4 · Version finale.** Le film entier avec musique, mixage, cartons de lieu et sous-titres, dans le Studio ou en aperçu 1080p.
   > *« La musique de fond est un peu forte. »*
6. **Terminé.** L'agent fait le rendu de la version finale en 4K et la vérifie (loudness, crêtes, images noires ou figées, vitesse de lecture des sous-titres). Il peut exporter le montage vers votre logiciel, et publier sur YouTube quand vous le décidez.

Ces remarques sont réelles, traduites de la session qui a produit le film de randonnée.

## ✨ Ce que vous obtenez

- **Des remarques en parlant, autant d'allers-retours que nécessaire.** Ce n'est pas de la génération en un clic. Vous dites ce qui ne va pas avec vos propres mots, et le montage suivant le corrige. Les coupes tombent entre les mots. Les tics de langage, bégaiements et reprises disparaissent (la dernière prise reste). Le B-roll couvre les passages parlés, et un teaser ouvre le film.
- **Votre film, votre logiciel.** Exportez à tout moment un projet précis à l'image près, avec des stems séparés, vers DaVinci Resolve, Final Cut Pro, Premiere Pro ou CapCut. Finissez-le là-bas si vous le souhaitez.
- **Sur votre ordinateur, sans abonnement supplémentaire.** Pas de crédits, pas de filigrane, pas de mise en ligne. Le gros du travail tourne en local.
- **Toute la chaîne, des rushes à la vidéo suivante.**
  - *Des sous-titres pour chaque public :* des sous-titres SRT d'une ligne construits à partir des horodatages d'origine des mots, puis traduits avec une longueur de ligne et une vitesse de lecture adaptées à chaque langue.
  - *Une musique qui colle :* des morceaux de votre propre bibliothèque, choisis selon le tempo, les sections et les vraies fins. Ou des instrumentaux générés sur votre Mac avec ACE-Step 1.5, sans crédit à mentionner.
  - *Un son qui tient la route :* nettoyage léger de la voix, musique baissée de 18 dB sous la parole, −14 LUFS pour YouTube, mesurés à chaque rendu.
  - *Cartes et cartons de lieu tirés de votre GPX :* des animations d'itinéraire sur relief 3D pour chaque étape, et des cartons de lieu avec l'altitude et la distance réelles.
  - *Publication en une étape :* titres, descriptions, chapitres, miniatures et sous-titres dans toutes les langues de votre choix, écrits sur votre vidéo YouTube via la YouTube Data API une fois que vous les avez validés.
  - *Apprendre pour la prochaine fois :* la rétention, la durée de visionnage et l'audience de YouTube Analytics, rattachées à la scène, au clip et aux mots exacts où les spectateurs sont partis, avec des suggestions pour votre prochaine vidéo.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Planche contact des plans décrits par l'agent" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Image du premier montage avec la scène, le plan et le timecode incrustés" width="100%"> |
| L'agent regarde chaque plan | Premier montage : désignez n'importe quel plan par son numéro |
| <img src="assets/demo/route-map.jpg" alt="Animation d'itinéraire sur relief 3D créée à partir d'une trace GPX" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Carton de lieu affichant le nom et l'altitude d'un point de vue en montagne" width="100%"> |
| Carte d'itinéraire 3D à partir de votre GPX<br><sub>Line © OpenStreetMap contributors</sub> | Carton de lieu avec l'altitude réelle |

**Une vidéo, une miniature dans chaque langue.** `video-localize` traduit le texte de la miniature et `video-thumbnail` le dessine : chaque spectateur voit le titre dans sa langue.

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>6 autres langues</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 Ce qui change

| | Applis de montage automatique en un clic | Éditeurs basés sur la transcription | cutmatic |
| --- | --- | --- | --- |
| Qui décide du montage | L'appli, à partir d'un modèle | Vous, ligne par ligne dans le texte | L'agent propose, vous validez à quatre étapes |
| Comment le modifier | Régénérer, ou corriger à la main | Modifier le texte, puis peaufiner la timeline | Le dire : *« c096 est coupé. Garde-le en entier. »* Ou le faire glisser vous-même dans le Studio |
| Où vont vos rushes | Souvent mis en ligne dans le cloud | Selon l'appli | Ils restent sur votre ordinateur |
| Combien ça coûte | Abonnement ou crédits | Abonnement | L'abonnement IA que vous avez peut-être déjà. Les outils sont gratuits |
| Finir ailleurs | Souvent bloqué dans l'appli | Selon l'appli | Resolve, Final Cut, Premiere ou CapCut, avec stems |

## 🔒 Local et gratuit d'abord

La transcription (Whisper sur Apple Silicon), la génération de musique (ACE-Step 1.5, MIT), ffmpeg, OpenCV et librosa tournent tous sur votre ordinateur. Pas d'abonnement, pas de crédits, pas de filigrane. Vos fichiers vidéo sont traités en local. Le modèle de votre agent voit des transcriptions et de petites planches contact, jamais les fichiers vidéo. Les services cloud (transcription Groq ou OpenAI, l'API YouTube) sont facultatifs.

## 📚 Les 25 skills vidéo

Chaque skill fonctionne seul et partage de simples fichiers JSON dans un dossier `.edit/` : vous pouvez en utiliser un, plusieurs ou tous.

<details>
<summary><b>Afficher le catalogue complet</b></summary>

| Étape | Skill | Ce qu'il fait |
| --- | --- | --- |
| Comprendre | [`video-ingest`](skills/media/video-ingest) | Lit la durée, la cadence, la rotation, l'heure, le GPS et la caméra de chaque clip ; détecte Rec.709 / HLG / D-Log M ; crée des proxys 720p |
| | [`video-scenes`](skills/media/video-scenes) | Repère les coupes, découpe les longues prises, produit des images clés et des planches contact annotées |
| | [`video-quality`](skills/media/video-quality) | Note la netteté, les tremblements, l'exposition et les visages ; signale les plans inutilisables et le meilleur passage des plans longs |
| | [`video-transcribe`](skills/media/video-transcribe) | Transcriptions horodatées au mot avec Whisper en local (mlx / faster-whisper) ou Groq ; indices de glossaire ; signale les tics de langage, bégaiements et reprises |
| | [`video-describe`](skills/media/video-describe) | L'agent regarde chaque plan candidat et note le sujet, le lieu, l'action, l'ambiance, le type de plan et un score d'intérêt ; sous-agents en parallèle pour des heures de rushes |
| | [`music-library`](skills/media/music-library) | Analyse votre propre dossier de musique : BPM, mesures, sections, loudness, compatibilité sous la voix, vraies fins et boucles parfaites ; associe des morceaux à chaque bloc musical et rédige les crédits |
| Créer | [`vlog-director`](skills/media/vlog-director) | Le monteur : trame, timeline précise à l'image (coupes entre les mots, sans tics de langage, B-roll sur la parole, teaser), remarques jusqu'au verrouillage de l'image, les quatre étapes de validation ; liste les paroles laissées de côté |
| | [`video-captions`](skills/media/video-captions) | Sous-titres d'une ligne à partir du montage verrouillé, retours à la ligne aux frontières des mots, vos corrections conservées d'un montage à l'autre ; SRT |
| | [`music-generate`](skills/media/music-generate) | Génère de la musique instrumentale en local avec ACE-Step 1.5 (MIT) quand la bibliothèque n'a rien d'adapté ; aucun crédit à mentionner |
| | [`audio-master`](skills/media/audio-master) | Nettoyage léger de la voix, musique baissée de 18 dB sous la parole, ambiance gardée discrète, loudness YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Cartons de lieu animés (nom plus altitude ou distance issues du GPX), rendus avec transparence via HyperFrames ; prévient si un carton cacherait un visage |
| | [`video-route-map`](skills/media/video-route-map) | Animations d'itinéraire sur relief 3D à partir d'un GPX, une par étape plus une vue d'ensemble, avec compteur de distance et d'altitude en direct ; peut d'abord lisser un GPX bruité |
| | [`video-redact`](skills/media/video-redact) | Pixellise les visages (et les cadres que vous tracez pour des plaques ou des badges) dans les plans choisis ; suit les visages, montre d'abord une planche de contrôle, et le reste de la chaîne utilise la copie floutée |
| | [`video-studio`](skills/media/video-studio) | Lit le montage dans le navigateur, tout de suite et sans rendu, et vous laisse le modifier sur place : déplacer les clips, corriger les sous-titres, baisser la musique, changer de plan. Votre agent travaille sur la même timeline, avec une annulation commune ; l’export se fait une seule fois, quand tout est bon. Fonctionne uniquement sur votre ordinateur (Chrome) |
| Livrer | [`video-render`](skills/media/video-render) | Premier montage, aperçu 1080p ou version finale en pleine résolution ; ne refait le rendu que des segments modifiés |
| | [`video-qc`](skills/media/video-qc) | Recette technique : loudness, true peak, écrêtage, images noires ou figées, durée, longueur et vitesse de lecture des sous-titres ; ne modifie rien ; crée aussi des planches-contacts de n'importe quel passage du film |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` pour DaVinci Resolve, `.fcpxml` pour Final Cut Pro, `.xml` pour Premiere Pro, avec stems, J/L cuts, marqueurs et SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Expérimental :* écrit un nouveau brouillon CapCut pour ordinateur et ne touche jamais à vos propres brouillons |
| Publier | [`youtube-metadata`](skills/media/youtube-metadata) | Titres candidats, description avec chapitres et crédits, tags, catégorie et réglages à partir du film fini ; vérifie les limites de YouTube, attend votre accord |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1 à 3 miniatures tirées des meilleures images réelles du film, gros texte qui complète le titre, lisibilité vérifiée en taille mobile et barre latérale ; montre vos images les plus nettes pour que vous choisissiez le visage |
| | [`video-localize`](skills/media/video-localize) | Propose des langues selon le film et votre audience, puis traduit sous-titres, titres, descriptions et texte des miniatures |
| | [`video-shorts`](skills/media/video-shorts) | Réalise 2–3 Shorts / Reels verticaux à partir du film fini : une accroche chacun, image cadrée en 4:3 ou 16:9, titre et sous-titres incrustés, une phrase finale qui renvoie à la vidéo complète, couvertures et une version Instagram |
| | [`youtube-publish`](skills/media/youtube-publish) | Écrit sur votre vidéo YouTube les métadonnées validées, les langues, la miniature, les sous-titres et la playlist ; montre d'abord chaque appel d'API et son quota ; met aussi à jour et programme vos Shorts |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Rattache chaque chute de rétention d'audience à la scène, au plan et aux paroles ; garde les leçons pour la prochaine vidéo |
| | [`vlog-retro`](skills/media/vlog-retro) | Relit la session de montage (tes corrections, erreurs, étapes faites à la main) et garde les leçons : réglages de chaîne et de série pour l'épisode suivant, corrections des skills |

</details>

## 🛠️ Prérequis

| Nécessaire pour | À installer |
| --- | --- |
| Parler au monteur | Un agent : Claude Code, Codex ou Gemini CLI, avec son abonnement à 20 $/mois ou supérieur |
| Tout skill avec des scripts | [uv](https://docs.astral.sh/uv/) (les scripts suivent PEP 723 et embarquent leurs propres dépendances) |
| Skills vidéo | [ffmpeg](https://ffmpeg.org/). Sur macOS, utilisez `brew install ffmpeg-full` pour l'incrustation des sous-titres, le timecode et les filtres HDR |
| Cartons de lieu | Node.js ≥ 22.19 (HyperFrames s'exécute via `npx`) |
| Le Studio | [Google Chrome](https://www.google.com/chrome/) |
| Cartes d'itinéraire | Un GPU compatible OpenGL 3.3 hors écran (n'importe quel Mac Apple Silicon) |
| Génération de musique | Apple Silicon ou un GPU NVIDIA, et environ 13 Go d'espace disque pour ACE-Step 1.5 |

Chaque skill a un `scripts/check_setup.py` qui vous dit exactement ce qui manque. Les skills vidéo sont réglés pour Apple Silicon avec 16 Go de RAM.

## ❓ FAQ

**Faut-il savoir coder ?** Non. Vous collez deux commandes une seule fois pour l'installer. Ensuite, vous parlez à l'agent avec des mots simples, dans votre propre langue.

**Combien ça coûte ?** L'abonnement à 20 $/mois de l'agent que vous utilisez (Claude Pro, ChatGPT Plus ou Google AI Pro), que vous avez peut-être déjà. Tout le reste est gratuit et tourne sur votre ordinateur.

**Combien de temps ça prend ?** Le [film de randonnée de 12 minutes](https://youtu.be/_uz3DvLbr9I) a pris environ une heure sur un MacBook Pro M1 Pro : 30 minutes de travail pour l'agent et 30 minutes pour moi à visionner et donner mes remarques. À la main, il me fallait de 6 à 18 heures réparties sur 2 à 4 jours.

**Avec quels agents ça marche ?** Claude Code, Codex et Gemini CLI ont chacun monté un film complet avec. Les skills suivent le format ouvert [Agent Skills](https://github.com/vercel-labs/skills) : d'autres agents qui le prennent en charge peuvent donc aussi fonctionner.

**Est-ce réservé aux films de randonnée ?** Non. Tous les rushes où vous parlez à la caméra ou montrez un lieu conviennent : voyage, vlogs, visites commentées. Les cartes GPX et les cartons de lieu sont des options.

**Mes rushes sont-ils mis en ligne ?** Non. Le gros du travail tourne en local. Le modèle de votre agent voit des transcriptions et de petites planches contact, pas vos fichiers vidéo.

**Faut-il un Mac ?** Les skills vidéo sont réglés pour Apple Silicon. La plupart des scripts tournent partout où tournent uv et ffmpeg (la CI tourne sous Linux). Les cartes d'itinéraire demandent OpenGL 3.3, et la génération de musique un Apple Silicon ou un GPU NVIDIA.

**Puis-je terminer le montage moi-même ?** Oui. Déplacez, raccourcissez et corrigez les sous-titres dans le Studio, ou exportez vers DaVinci Resolve, Final Cut Pro, Premiere Pro ou CapCut à tout moment et continuez là-bas.

## 💬 Communauté

- 🎬 **Vous avez fait un film avec ?** Partagez-le dans [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). J'adorerais le voir.
- ▶️ D'autres films sur [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Les coulisses sur [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Les contributions sont les bienvenues. Consultez [CONTRIBUTING.md](CONTRIBUTING.md) pour la structure du dépôt et la marche à suivre pour ajouter un skill.

<sub>Vous cherchez mes autres skills, comme l'analyseur de rachats d'actions et le coach de posts Threads ? Ils sont dans [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills).</sub>

## 📄 Licence

[MIT](LICENSE) © 2026 Nick Huang. Les outils tiers gardent leurs propres licences : ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) et d'autres.

<div align="center">

Si cutmatic vous fait gagner une soirée de montage, une ⭐ aide d'autres créateurs à le trouver.

</div>
