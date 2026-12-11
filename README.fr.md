<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · **Français** · [Русский](README.ru.md)

# Vous réalisez. Votre agent monte.

Transformez un dossier de rushes en vlog terminé.<br>
Votre agent de code choisit les plans, construit l'histoire, pose la musique et fait le mixage.<br>
Vous validez chaque étape, simplement en parlant.

<img src="assets/demo/making-of.gif" alt="Les coulisses d'un vrai vlog : 187 rushes, une demande à l'agent, une remarque sur le premier montage, puis le film terminé avec des cartes d'itinéraire en 3D et des cartons de lieu" width="100%">

**187 clips → un film 4K de 12 minutes. Sans ouvrir le moindre logiciel de montage.**

<a href="https://youtu.be/_uz3DvLbr9I"><img src="assets/demo/watch-the-film.jpg" alt="Voir le film : Taipei Grand Trail, section 3" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/_uz3DvLbr9I">Voir le film qu'il a monté</a> (12:08, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-les-21-skills-vidéo)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

## 🚀 Démarrage rapide

Il vous faut [uv](https://docs.astral.sh/uv/) et [ffmpeg](https://ffmpeg.org/) (sur macOS : `brew install uv ffmpeg-full`). Installez ensuite les skills, au choix :

**Avec `npx skills`** (Claude Code, Cursor, Codex et d'autres agents) :

```bash
npx skills add nickhuangcyh/cutmatic
```

**Ou comme plugin Claude Code :**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@nickhuangcyh-skills
```

<details>
<summary>Plus d'options pour <code>npx skills</code></summary>

```bash
npx skills add nickhuangcyh/cutmatic --list              # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director  # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g   # install globally for Claude Code
```

Le sélecteur interactif regroupe les skills par catégorie : Media, Finance et Social.

</details>

Ouvrez votre agent dans un dossier de rushes et dites-lui de quoi parle le film :

> *« Monte ce dossier en vlog. C'est une randonnée d'une journée ; vise 10 à 15 minutes et ouvre avec un court teaser. Le GPX est dans le dossier. »*

L'agent lit chaque clip, transcrit ce que vous avez dit et regarde chaque plan. Puis il revient avec une trame de l'histoire. Rien n'est coupé avant votre feu vert.

## 🥾 Pourquoi j'ai créé ce projet

Je fais de la randonnée, et je filme tout le sentier avec une caméra de poche. Filmer une rando prend une journée. La monter me prenait tellement de soirées que mes rushes ne cessaient de s'accumuler.

Je ne voulais pas d'une appli qui fasse la vidéo *à ma place*, à sa façon. Je voulais un monteur que je puisse diriger : quelqu'un qui regarde tout, fait un premier montage et prend des remarques comme le ferait une personne. Alors je l'ai construit avec des Agent Skills. Le film ci-dessus en est le résultat. J'ai donné toutes mes remarques en chinois, tout simplement, et je n'ai jamais ouvert de logiciel de montage.

## 🎬 Comment ça marche

L'agent fait le travail. Vous tranchez à quatre étapes de validation.

1. **L'agent regarde tout.** Il lit chaque clip (durée, rotation, GPS, Rec.709 / HLG / D-Log M), repère les coupes, note la netteté et les tremblements, transcrit chaque mot avec son horodatage et décrit chaque plan.
2. **Étape 1 · Trame.** Vous recevez l'histoire : scènes, teaser, choix musicaux, et si le montage suit votre parole ou les images. Modifiez-la avant que quoi que ce soit ne soit coupé.
   > *« Remets les toilettes, le distributeur automatique et l'embranchement de la mare écologique. »*
3. **Étape 2 · Premier montage.** Un montage rapide avec les numéros de scène et de plan incrustés, pour pouvoir désigner n'importe quel passage. Donnez vos remarques et recommencez jusqu'à être satisfait. Ce film a demandé 7 allers-retours.
   > *« c002 : un passant tousse derrière la mare aux buffles. Prends la partie sans la toux. »*<br>
   > *« c096 est trop faible, et “ici, à l'abri de la pluie” est coupé. Garde-le en entier. »*
4. **Étape 3 · Sous-titres.** Une ligne par sous-titre dans `review.md`. Corrigez n'importe quel mot, comme un nom de lieu que Whisper ne pouvait pas connaître. Vos corrections sont liées au mot prononcé : elles survivent donc à un nouveau montage.
5. **Étape 4 · Version finale.** Un aperçu 1080p avec musique, mixage, cartons de lieu et sous-titres.
   > *« La musique de fond est un peu forte. »*
6. **Terminé.** L'agent fait le rendu de la version finale en 4K et la vérifie (loudness, crêtes, images noires ou figées, vitesse de lecture des sous-titres). Il peut exporter le montage vers votre logiciel et, si vous le souhaitez, rédiger le titre, la description, les chapitres, la miniature et les sous-titres traduits pour YouTube.

Ces remarques sont réelles, traduites de la session qui a produit le film.

## ✨ Ce que vous obtenez

- **Une histoire, pas un simple best-of.** Les coupes tombent entre les mots. Les tics de langage, bégaiements et reprises disparaissent (la dernière prise reste). Le B-roll couvre les passages parlés, et un teaser ouvre le film.
- **Des sous-titres pour chaque public.** Des sous-titres SRT d'une ligne construits à partir des horodatages d'origine des mots, puis traduits avec une longueur de ligne et une vitesse de lecture adaptées à chaque langue.
- **Une musique qui colle.** Des morceaux de votre propre bibliothèque, choisis selon le tempo, les sections et les vraies fins. Ou des instrumentaux générés sur votre Mac avec ACE-Step 1.5, sans crédit à mentionner.
- **Un son qui tient la route.** Nettoyage léger de la voix, musique baissée de 18 dB sous la parole et −14 LUFS pour YouTube, mesurés à chaque rendu.
- **Cartes et cartons de lieu tirés de votre GPX.** Des animations d'itinéraire sur relief 3D pour chaque étape, et des cartons de lieu avec l'altitude et la distance réelles.
- **Votre film, votre logiciel.** Exportez un projet précis à l'image près, avec des stems séparés, vers DaVinci Resolve, Final Cut Pro, Premiere Pro ou CapCut. Finissez-le là-bas si vous le souhaitez.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Planche contact des plans décrits par l'agent" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Image du premier montage avec la scène, le plan et le timecode incrustés" width="100%"> |
| L'agent regarde chaque plan | Premier montage : désignez n'importe quel plan par son numéro |
| <img src="assets/demo/route-map.jpg" alt="Animation d'itinéraire sur relief 3D créée à partir d'une trace GPX" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Carton de lieu affichant le nom du sommet et l'altitude" width="100%"> |
| Carte d'itinéraire 3D à partir de votre GPX | Carton de lieu avec l'altitude réelle |

## 🔒 Local et gratuit d'abord

La transcription (Whisper sur Apple Silicon), la génération de musique (ACE-Step 1.5, MIT), ffmpeg, OpenCV et librosa tournent tous sur votre ordinateur. Pas d'abonnement, pas de crédits, pas de filigrane. Vos fichiers vidéo sont traités en local. Le modèle de votre agent voit des transcriptions et de petites planches contact, jamais les fichiers vidéo. Les services cloud (transcription Groq ou OpenAI, l'API YouTube) sont facultatifs.

## 📚 Les 21 skills vidéo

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
| Créer | [`vlog-director`](skills/media/vlog-director) | Le monteur : trame, timeline précise à l'image (coupes entre les mots, sans tics de langage, B-roll sur la parole, teaser), remarques jusqu'au verrouillage de l'image, les quatre étapes de validation |
| | [`video-captions`](skills/media/video-captions) | Sous-titres d'une ligne à partir du montage verrouillé, retours à la ligne aux frontières des mots, vos corrections conservées d'un montage à l'autre ; SRT |
| | [`music-generate`](skills/media/music-generate) | Génère de la musique instrumentale en local avec ACE-Step 1.5 (MIT) quand la bibliothèque n'a rien d'adapté ; aucun crédit à mentionner |
| | [`audio-master`](skills/media/audio-master) | Nettoyage léger de la voix, musique baissée de 18 dB sous la parole, ambiance gardée discrète, loudness YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Cartons de lieu animés (nom plus altitude ou distance issues du GPX), rendus avec transparence via HyperFrames |
| | [`video-route-map`](skills/media/video-route-map) | Animations d'itinéraire sur relief 3D à partir d'un GPX, une par étape plus une vue d'ensemble, avec compteur de distance et d'altitude en direct |
| Livrer | [`video-render`](skills/media/video-render) | Premier montage, aperçu 1080p ou version finale en pleine résolution ; ne refait le rendu que des segments modifiés |
| | [`video-qc`](skills/media/video-qc) | Recette technique : loudness, true peak, écrêtage, images noires ou figées, durée, longueur et vitesse de lecture des sous-titres ; ne modifie rien |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` pour DaVinci Resolve, `.fcpxml` pour Final Cut Pro, `.xml` pour Premiere Pro, avec stems, J/L cuts, marqueurs et SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Expérimental :* écrit un nouveau brouillon CapCut pour ordinateur et ne touche jamais à vos propres brouillons |
| Publier | [`youtube-metadata`](skills/media/youtube-metadata) | Titres candidats, description avec chapitres et crédits, tags, catégorie et réglages à partir du film fini ; vérifie les limites de YouTube, attend votre accord |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1 à 3 miniatures tirées des meilleures images réelles du film, gros texte qui complète le titre, lisibilité vérifiée en taille mobile et barre latérale |
| | [`video-localize`](skills/media/video-localize) | Propose des langues selon le film et votre audience, puis traduit sous-titres, titres, descriptions et texte des miniatures |
| | [`youtube-publish`](skills/media/youtube-publish) | Écrit sur votre vidéo YouTube les métadonnées validées, les langues, la miniature, les sous-titres et la playlist ; montre d'abord chaque appel d'API et son quota |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Rattache chaque chute de rétention d'audience à la scène, au plan et aux paroles ; garde les leçons pour la prochaine vidéo |

</details>

## 🧰 Aussi dans ce dépôt

| Skill | Ce qu'il fait |
| --- | --- |
| [`buyback-analyzer`](https://github.com/nickhuangcyh/skills/tree/main/skills/finance/buyback-analyzer) | Parcourt SEC EDGAR à la recherche de nouveaux rachats d'actions américains, en estime l'ampleur, vérifie si l'entreprise va vraiment racheter et si elle paraît bon marché, et note l'événement à court terme comme la valeur à long terme. *Uniquement pour la recherche, pas un conseil en investissement.* |
| [`threads-post-coach`](https://github.com/nickhuangcyh/skills/tree/main/skills/social/threads-post-coach) | Analyse, réécrit et rédige des posts et des réponses Threads à partir de ce que Meta explique elle-même sur la façon dont Threads recommande les posts. N'invente jamais vos expériences. |

Ils s'installent de la même façon : `npx skills add nickhuangcyh/skills --skill buyback-analyzer`, ou via le plugin Claude Code `finance-skills` / `social-skills`.

## 🛠️ Prérequis

| Nécessaire pour | À installer |
| --- | --- |
| Tout skill avec des scripts | [uv](https://docs.astral.sh/uv/) (les scripts suivent PEP 723 et embarquent leurs propres dépendances) |
| Skills vidéo | [ffmpeg](https://ffmpeg.org/). Sur macOS, utilisez `brew install ffmpeg-full` pour l'incrustation des sous-titres, le timecode et les filtres HDR |
| Cartons de lieu | Node.js ≥ 22.19 (HyperFrames s'exécute via `npx`) |
| Cartes d'itinéraire | Un GPU compatible OpenGL 3.3 hors écran (n'importe quel Mac Apple Silicon) |
| Génération de musique | Apple Silicon ou un GPU NVIDIA, et environ 13 Go d'espace disque pour ACE-Step 1.5 |

Chaque skill a un `scripts/check_setup.py` qui vous dit exactement ce qui manque. Les skills vidéo sont réglés pour Apple Silicon avec 16 Go de RAM.

## ❓ FAQ

**Avec quels agents ça marche ?** Le projet est développé et testé avec Claude Code, qui a monté le film ci-dessus. Les skills suivent le format ouvert [Agent Skills](https://github.com/vercel-labs/skills) : Cursor, Codex et les autres agents qui le prennent en charge peuvent donc aussi les charger.

**Est-ce réservé aux films de randonnée ?** Non. Tous les rushes où vous parlez à la caméra ou montrez un lieu conviennent : voyage, vlogs, visites commentées. Les cartes GPX et les cartons de lieu sont des options.

**Mes rushes sont-ils mis en ligne ?** Non. Le gros du travail tourne en local. Le modèle de votre agent voit des transcriptions et de petites planches contact, pas vos fichiers vidéo.

**Faut-il un Mac ?** Les skills vidéo sont réglés pour Apple Silicon. La plupart des scripts tournent partout où tournent uv et ffmpeg (la CI tourne sous Linux). Les cartes d'itinéraire demandent OpenGL 3.3, et la génération de musique un Apple Silicon ou un GPU NVIDIA.

**Puis-je terminer le montage moi-même ?** Oui. Exportez vers DaVinci Resolve, Final Cut Pro, Premiere Pro ou CapCut à tout moment et continuez là-bas.

## 💬 Communauté

- 🎬 **Vous avez fait un film avec ?** Partagez-le dans [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). J'adorerais le voir.
- ▶️ D'autres films sur [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Les coulisses sur [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Les contributions sont les bienvenues. Consultez [CONTRIBUTING.md](CONTRIBUTING.md) pour la structure du dépôt et la marche à suivre pour ajouter un skill.

## 📄 Licence

[MIT](LICENSE) © 2026 Nick Huang. Les outils tiers gardent leurs propres licences : ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) et d'autres.

<div align="center">

Si ces skills vous font gagner une soirée de montage, une ⭐ aide d'autres créateurs à les trouver.

</div>
