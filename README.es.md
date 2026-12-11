<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **Español** · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# Tú diriges. Tu agente edita.

Convierte una carpeta de material en bruto en un vlog terminado.<br>
Tu agente de programación elige los planos, monta la historia, le pone música y hace la mezcla.<br>
Tú apruebas cada paso, simplemente hablando.

<img src="assets/demo/making-of.gif" alt="Así se hizo un vlog real: 187 clips en bruto, una petición al agente, una nota sobre el primer montaje y luego el vídeo terminado con mapas de ruta en 3D y tarjetas de lugar" width="100%">

**187 clips → un vídeo de 12 minutos en 4K. Sin abrir ningún programa de edición.**

<a href="https://youtu.be/_uz3DvLbr9I"><img src="assets/demo/watch-the-film.jpg" alt="Mira el vídeo: Taipei Grand Trail, sección 3" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/_uz3DvLbr9I">Mira el vídeo que montó</a> (12:08, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-los-21-skills-de-vídeo)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

## 🚀 Primeros pasos

Necesitas [uv](https://docs.astral.sh/uv/) y [ffmpeg](https://ffmpeg.org/) (en macOS: `brew install uv ffmpeg-full`). Después instala los skills de una de estas dos formas:

**Con `npx skills`** (Claude Code, Cursor, Codex y otros agentes):

```bash
npx skills add nickhuangcyh/cutmatic
```

**O como plugin de Claude Code:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@nickhuangcyh-skills
```

<details>
<summary>Más opciones de <code>npx skills</code></summary>

```bash
npx skills add nickhuangcyh/cutmatic --list              # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director  # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g   # install globally for Claude Code
```

El selector interactivo agrupa los skills por categoría: Media, Finance y Social.

</details>

Abre tu agente en una carpeta de material y cuéntale de qué va el vídeo:

> *"Edita esta carpeta como un vlog. Es una excursión de un día; que dure entre 10 y 15 minutos y empiece con un teaser corto. El GPX está en la carpeta."*

El agente lee cada clip, transcribe lo que dijiste y mira cada plano. Luego vuelve con un esquema de la historia. No se corta nada hasta que des el OK.

## 🥾 Por qué lo hice

Hago senderismo y grabo toda la ruta con una cámara de bolsillo. Grabar una ruta lleva un día. Editarla me llevaba tantas tardes que el material se me iba acumulando.

No quería una app que hiciera el vídeo *por* mí, a su manera. Quería un editor al que pudiera dirigir: alguien que lo vea todo, haga el primer montaje y reciba notas como lo haría una persona. Así que lo construí con Agent Skills. El vídeo de arriba es el resultado. Di todas las notas en chino, hablando con normalidad, y nunca abrí un programa de edición.

## 🎬 Cómo funciona

El agente hace el trabajo. Tú decides en cuatro puntos de control.

1. **El agente lo ve todo.** Lee cada clip (duración, rotación, GPS, Rec.709 / HLG / D-Log M), encuentra los cortes, puntúa la nitidez y el temblor, transcribe cada palabra con sus tiempos y describe cada plano.
2. **Control 1 · Esquema.** Recibes la historia: escenas, teaser, plan de música y si el montaje sigue lo que dices o las imágenes. Cámbiala antes de que se corte nada.
   > *"Vuelve a meter los baños, la máquina expendedora y el cruce del estanque ecológico."*
3. **Control 2 · Primer montaje.** Un montaje rápido con los números de escena y de plano grabados en la imagen, para que puedas señalar cualquier cosa. Da notas y repite hasta que te guste. Este vídeo llevó 7 rondas.
   > *"c002: alguien que pasa tose detrás de la charca de los búfalos. Usa la parte sin la tos."*<br>
   > *"c096 se oye muy bajo, y 'aquí, refugiándonos de la lluvia' queda cortado. Déjalo entero."*
4. **Control 3 · Subtítulos.** Una línea por subtítulo en `review.md`. Corrige cualquier palabra, como un nombre de lugar que Whisper no podía conocer. Tus correcciones quedan ligadas a la palabra hablada, así que sobreviven a un nuevo montaje.
5. **Control 4 · Versión final.** Una vista previa en 1080p con música, mezcla, tarjetas de lugar y subtítulos.
   > *"La música de fondo está un poco alta."*
6. **Listo.** El agente renderiza la versión final en 4K y la revisa (sonoridad, picos, fotogramas negros o congelados, velocidad de lectura de los subtítulos). Puede exportar el montaje a tu programa de edición y, si quieres, escribir el título, la descripción, los capítulos, la miniatura y los subtítulos traducidos para YouTube.

Las notas de arriba son reales, traducidas de la sesión en la que se hizo el vídeo.

## ✨ Lo que obtienes

- **Una historia, no un resumen de momentos.** Los cortes caen entre palabras. Las muletillas, los tartamudeos y las tomas repetidas desaparecen (se queda la última toma). El B-roll cubre las partes habladas y un teaser abre el vídeo.
- **Subtítulos para cada público.** Subtítulos SRT de una línea creados a partir de los tiempos de palabra originales y luego traducidos con la longitud de línea y la velocidad de lectura ajustadas a cada idioma.
- **Música que encaja.** Pistas de tu propia biblioteca, elegidas por tempo, secciones y finales reales. O instrumentales generados en tu Mac con ACE-Step 1.5, sin necesidad de atribución.
- **Un sonido que se sostiene.** Limpieza ligera de la voz, música atenuada 18 dB bajo la voz y −14 LUFS para YouTube, medido en cada render.
- **Mapas y tarjetas de lugar a partir de tu GPX.** Animaciones de ruta sobre terreno 3D para cada etapa y tarjetas de lugar con la altitud y la distancia reales.
- **Tu vídeo, tu editor.** Exporta un proyecto con precisión de fotograma, con stems separados, a DaVinci Resolve, Final Cut Pro, Premiere Pro o CapCut. Termínalo allí si quieres.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Hoja de contacto de planos descritos por el agente" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Fotograma del primer montaje con la escena, el plano y el timecode grabados" width="100%"> |
| El agente mira cada plano | Primer montaje: señala cualquier plano por su número |
| <img src="assets/demo/route-map.jpg" alt="Animación de ruta sobre terreno 3D creada a partir de un track GPX" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Tarjeta de lugar con el nombre de la cima y la altitud" width="100%"> |
| Mapa de ruta en 3D a partir de tu GPX | Tarjeta de lugar con la altitud real |

## 🔒 Primero, local y gratis

La transcripción (Whisper en Apple Silicon), la generación de música (ACE-Step 1.5, MIT), ffmpeg, OpenCV y librosa se ejecutan en tu equipo. Sin suscripción, sin créditos y sin marca de agua. Tus archivos de vídeo se procesan en local. El modelo de tu agente ve transcripciones y pequeñas hojas de contacto, nunca los archivos de vídeo. Los servicios en la nube (transcripción con Groq u OpenAI, la API de YouTube) son opcionales.

## 📚 Los 21 skills de vídeo

Cada skill funciona por sí solo y comparte archivos JSON sencillos en una carpeta `.edit/`, así que puedes usar uno, varios o todos.

<details>
<summary><b>Ver el catálogo completo</b></summary>

| Etapa | Skill | Qué hace |
| --- | --- | --- |
| Entender | [`video-ingest`](skills/media/video-ingest) | Lee la duración, la tasa de fotogramas, la rotación, la hora, el GPS y la cámara de cada clip; detecta Rec.709 / HLG / D-Log M; genera proxies de 720p |
| | [`video-scenes`](skills/media/video-scenes) | Encuentra los cortes, divide las tomas largas y genera fotogramas clave y hojas de contacto con etiquetas |
| | [`video-quality`](skills/media/video-quality) | Puntúa nitidez, temblor, exposición y rostros; marca los planos inutilizables y la mejor parte de los largos |
| | [`video-transcribe`](skills/media/video-transcribe) | Transcripciones con tiempos por palabra usando Whisper local (mlx / faster-whisper) o Groq; admite glosario de términos; marca muletillas, tartamudeos y tomas repetidas |
| | [`video-describe`](skills/media/video-describe) | El agente mira cada plano candidato y registra sujeto, lugar, acción, ambiente, tipo de plano y una puntuación de interés; subagentes en paralelo para horas de material |
| | [`music-library`](skills/media/music-library) | Analiza tu propia carpeta de música: BPM, compases, secciones, sonoridad, encaje bajo la voz, finales reales y bucles sin cortes; asigna pistas a cada bloque de música y escribe los créditos |
| Crear | [`vlog-director`](skills/media/vlog-director) | El editor: esquema, línea de tiempo con precisión de fotograma (cortes entre palabras, sin muletillas, B-roll sobre la voz, teaser), notas hasta bloquear la imagen y los cuatro controles |
| | [`video-captions`](skills/media/video-captions) | Subtítulos de una línea a partir del montaje bloqueado, saltos de línea entre palabras y tus correcciones conservadas entre montajes; SRT |
| | [`music-generate`](skills/media/music-generate) | Genera música instrumental en local con ACE-Step 1.5 (MIT) cuando la biblioteca no tiene nada que encaje; sin necesidad de atribución |
| | [`audio-master`](skills/media/audio-master) | Limpieza ligera de la voz, música atenuada 18 dB bajo la voz, ambiente en segundo plano y sonoridad de YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Tarjetas de lugar animadas (nombre más altitud o distancia a partir del GPX), renderizadas con transparencia mediante HyperFrames |
| | [`video-route-map`](skills/media/video-route-map) | Animaciones de ruta sobre terreno 3D a partir de un GPX, una por etapa más una general, con contador en vivo de distancia y altitud |
| Entregar | [`video-render`](skills/media/video-render) | Primer montaje, vista previa en 1080p o versión final a resolución completa; solo vuelve a renderizar los segmentos que cambiaron |
| | [`video-qc`](skills/media/video-qc) | Aceptación técnica: sonoridad, true peak, clipping, fotogramas negros o congelados, duración, longitud y velocidad de lectura de los subtítulos; no modifica nada |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` para DaVinci Resolve, `.fcpxml` para Final Cut Pro, `.xml` para Premiere Pro, con stems, J/L cuts, marcadores y SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimental:* escribe un borrador nuevo de CapCut para escritorio y nunca toca tus propios borradores |
| Publicar | [`youtube-metadata`](skills/media/youtube-metadata) | Títulos candidatos, descripción con capítulos y créditos, etiquetas, categoría y ajustes a partir del vídeo terminado; comprueba los límites de YouTube y espera tu OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 miniaturas a partir de los mejores fotogramas reales del vídeo, texto grande que complementa el título y legibilidad comprobada en tamaño de móvil y de barra lateral |
| | [`video-localize`](skills/media/video-localize) | Sugiere idiomas según el vídeo y tu audiencia, y luego traduce subtítulos, títulos, descripciones y texto de miniatura |
| | [`youtube-publish`](skills/media/youtube-publish) | Escribe en tu vídeo de YouTube los metadatos aprobados, los idiomas, la miniatura, los subtítulos y la lista de reproducción; antes muestra cada llamada a la API y su cuota |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Lleva cada caída en la retención de audiencia a la escena, el clip y las palabras; guarda lecciones para el próximo vídeo |

</details>

## 🧰 También en este repositorio

| Skill | Qué hace |
| --- | --- |
| [`buyback-analyzer`](https://github.com/nickhuangcyh/skills/tree/main/skills/finance/buyback-analyzer) | Rastrea SEC EDGAR en busca de nuevas recompras de acciones en EE. UU., calcula su tamaño, comprueba si la empresa realmente comprará y si parece barata, y puntúa el evento a corto plazo y el valor a largo plazo. *Solo para investigación, no es asesoramiento de inversión.* |
| [`threads-post-coach`](https://github.com/nickhuangcyh/skills/tree/main/skills/social/threads-post-coach) | Revisa, reescribe y redacta publicaciones y respuestas de Threads a partir de lo que la propia Meta explica sobre cómo Threads recomienda publicaciones. Nunca inventa tus experiencias. |

Se instalan igual: `npx skills add nickhuangcyh/skills --skill buyback-analyzer`, o como el plugin `finance-skills` / `social-skills` de Claude Code.

## 🛠️ Requisitos

| Necesario para | Qué instalar |
| --- | --- |
| Todo skill con scripts | [uv](https://docs.astral.sh/uv/) (los scripts siguen PEP 723 y traen sus propias dependencias) |
| Skills de vídeo | [ffmpeg](https://ffmpeg.org/). En macOS usa `brew install ffmpeg-full` para grabar subtítulos, timecode y filtros HDR |
| Tarjetas de lugar | Node.js ≥ 22.19 (HyperFrames se ejecuta con `npx`) |
| Mapas de ruta | Una GPU con OpenGL 3.3 offscreen (cualquier Mac con Apple Silicon) |
| Generación de música | Apple Silicon o una GPU NVIDIA, y unos 13 GB de disco para ACE-Step 1.5 |

Cada skill tiene un `scripts/check_setup.py` que te dice exactamente qué falta. Los skills de vídeo están ajustados para Apple Silicon con 16 GB de RAM.

## ❓ Preguntas frecuentes

**¿Con qué agentes funciona?** Está hecho y probado con Claude Code, que montó el vídeo de arriba. Los skills siguen el formato abierto [Agent Skills](https://github.com/vercel-labs/skills), así que Cursor, Codex y otros agentes compatibles también pueden cargarlos.

**¿Es solo para vídeos de senderismo?** No. Sirve cualquier material en el que hables a cámara o muestres un lugar: viajes, vlogs, recorridos. Los mapas GPX y las tarjetas de lugar son extras opcionales.

**¿Se sube mi material a algún sitio?** No. El trabajo pesado se hace en local. El modelo de tu agente ve transcripciones y pequeñas hojas de contacto, no tus archivos de vídeo.

**¿Necesito un Mac?** Los skills de vídeo están ajustados para Apple Silicon. La mayoría de los scripts funcionan en cualquier sitio donde funcionen uv y ffmpeg (el CI corre en Linux). Los mapas de ruta necesitan OpenGL 3.3, y la generación de música, Apple Silicon o una GPU NVIDIA.

**¿Puedo terminar la edición yo mismo?** Sí. Exporta a DaVinci Resolve, Final Cut Pro, Premiere Pro o CapCut en cualquier momento y sigue allí.

## 💬 Comunidad

- 🎬 **¿Hiciste un vídeo con esto?** Compártelo en [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). Me encantaría verlo.
- ▶️ Más vídeos en [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Detrás de cámaras en [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Las contribuciones son bienvenidas. Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para ver la estructura del repositorio y cómo añadir un skill.

## 📄 Licencia

[MIT](LICENSE) © 2026 Nick Huang. Las herramientas de terceros conservan sus propias licencias: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) y otras.

<div align="center">

Si estos skills te ahorran una tarde de edición, una ⭐ ayuda a que otros creadores los encuentren.

</div>
