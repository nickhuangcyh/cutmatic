<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **Español** · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# cutmatic

### Tú diriges. Tu agente edita.

Convierte una carpeta de material en bruto en un vlog terminado.<br>
Di qué quieres cambiar y mira cómo cambia la línea de tiempo.

<img src="assets/demo/studio-demo.gif" alt="Una edición real grabada en pantalla: con una frase, el agente empieza con 534 clips de un viaje a Japón; escucha cada palabra, mira cada plano, propone un guion y el primer montaje crece día a día en la línea de tiempo; al pedir que la nieve dure más, el clip se alarga; al pedir la música más baja, baja; al final llegan los subtítulos, la música y las tarjetas de lugar" width="100%"><br>
<sub>Una edición real grabada en pantalla (Studio y chat en chino), con 534 clips de un viaje a Japón. Las esperas están aceleradas.</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**534 clips → un vídeo de 23 minutos en 4K de cinco días en Japón.**<br>
Uno más corto, <a href="https://youtu.be/_uz3DvLbr9I">12 minutos a partir de 187 clips</a>, llevó más o menos una hora:<br>
30 minutos de trabajo del agente y 30 minutos dándole notas yo. A mano: de 6 a 18 horas.

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film-es.jpg" alt="Mira el vídeo: el otoño se vuelve nieve en Hokuriku, Japón" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">Mira el vídeo que montó</a> (23:11, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-los-25-skills-de-vídeo)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-empieza-aquí)

</div>

## 🎛️ El Studio: arrástralo tú o simplemente dilo

<img src="assets/demo/studio.jpg" alt="El Studio: arriba la imagen y los subtítulos; abajo, la línea de tiempo con escenas, tarjetas de lugar, subtítulos, B-roll, voz y música" width="100%">

Di *"abre el Studio"* y el montaje se abre en Chrome, listo para reproducirse. Funciona solo en tu ordenador y nada se renderiza hasta que exportas.

- **A mano.** Alarga un clip, divídelo, bórralo, muévelo o cambia el plano, escribe encima de un subtítulo, edita una tarjeta de lugar, baja la música. Lo ves y lo oyes al momento.
- **Hablando.** Elige un clip y dile al agente *"alárgalo hasta que termine la frase"*. Cambia la misma línea de tiempo delante de ti, y el deshacer es común.
- **Exporta una sola vez.** Música, mezcla, render y control de calidad van de una vez, y solo se rehace lo que cambió. En un vídeo de 12 minutos, volver a exportar en 1080p tras cambiar un clip tardó menos de 3 minutos. Mientras tanto puedes seguir editando.

## ⏱️ Antes y después

El mismo [vídeo de senderismo de 12 minutos](https://youtu.be/_uz3DvLbr9I), montado a partir de 187 clips en un MacBook Pro M1 Pro.

| Paso | A mano | Con cutmatic |
| --- | --- | --- |
| Ver el material | Revisar cada clip y tomar notas | El agente lee, transcribe y describe cada plano |
| Primer montaje | Horas en la línea de tiempo | El agente propone una historia y un montaje. Tú das notas hablando |
| Música y sonido | Buscar pistas y ajustar niveles | Pistas de tu biblioteca o generadas, música atenuada bajo la voz, −14 LUFS |
| Subtítulos y tarjetas de lugar | Escribir y sincronizar cada línea | Creados a partir de los tiempos de palabra. Tarjetas de lugar y mapas de ruta en 3D a partir de tu GPX |
| Color y exportación | Convertir el material log, renderizar, revisar | Tone mapping de HLG y D-Log M, render en 4K, control de calidad automático |
| YouTube | Escribir títulos, capítulos y traducciones, subir | Redactado para tu OK y luego escrito en tu vídeo de una sola vez |
| **Total** | **6–18 horas en 2–4 días** | **Más o menos 1 hora, la mitad con el agente trabajando solo** |

## 🚀 Empieza aquí

**¿Nunca has usado un agente de programación?** No necesitas programar. Escribes dos comandos una vez y después hablas.

**1. Consigue un agente.** Cualquiera de estos sirve. Todos han montado un vídeo completo con cutmatic, cada uno con el plan de 20 $/mes de su empresa:

| Agente | Plan |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. Instala cutmatic.** Abre Terminal y pega:

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

La primera línea instala las herramientas de vídeo (necesitas [Homebrew](https://brew.sh)). La segunda añade los skills a tu agente.

**3. Abre el agente en tu carpeta de material y cuéntale de qué va el vídeo.**

```bash
cd ~/Movies/my-hike
claude        # or: codex, gemini
```

> *"Edita esta carpeta como un vlog. Es una excursión de un día; que dure entre 10 y 15 minutos y empiece con un teaser corto. El GPX está en la carpeta."*

El agente lee cada clip, transcribe lo que dijiste y mira cada plano. Luego vuelve con un esquema de la historia. No se corta nada hasta que des el OK.

<details>
<summary>Otras formas de instalarlo</summary>

**Como plugin de Claude Code:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**Más opciones de `npx skills`:**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 Por qué lo hice

Hago senderismo y grabo toda la ruta con una cámara de bolsillo. Grabar una ruta lleva un día. Editarla me llevaba las tardes de 2 a 4 días, así que el material se me iba acumulando.

No quería una app que hiciera el vídeo *por* mí, a su manera. Quería un editor al que pudiera dirigir: alguien que lo vea todo, haga el primer montaje y reciba notas como lo haría una persona. Así que lo construí con Agent Skills. [Este vídeo de senderismo de 12 minutos](https://youtu.be/_uz3DvLbr9I) es uno de los resultados. Di todas las notas en chino, hablando con normalidad, y nunca abrí un programa de edición.

## 🎬 Cómo funciona

Funciona como un asistente de montaje. El agente hace el trabajo. Tú decides en cuatro puntos de control.

1. **El agente lo ve todo.** Lee cada clip (duración, rotación, GPS, Rec.709 / HLG / D-Log M), encuentra los cortes, puntúa la nitidez y el temblor, transcribe cada palabra con sus tiempos y describe cada plano.
2. **Control 1 · Esquema.** Recibes la historia: escenas, teaser, plan de música y si el montaje sigue lo que dices o las imágenes. Cámbiala antes de que se corte nada.
   > *"Vuelve a meter los baños, la máquina expendedora y el cruce del estanque ecológico."*
3. **Control 2 · Primer montaje.** Una primera versión con cada escena y cada plano numerados, para que puedas señalar cualquier cosa. Reprodúcela al momento en el Studio o mira un render rápido. Da notas y repite hasta que te guste. El vídeo de senderismo llevó 7 rondas.
   > *"c002: alguien que pasa tose detrás de la charca de los búfalos. Usa la parte sin la tos."*<br>
   > *"c096 se oye muy bajo, y 'aquí, refugiándonos de la lluvia' queda cortado. Déjalo entero."*
4. **Control 3 · Subtítulos.** Haz clic en un subtítulo en el Studio o edita `review.md`, una línea por subtítulo. Corrige cualquier palabra, como un nombre de lugar que Whisper no podía conocer. Tus correcciones quedan ligadas a la palabra hablada, así que sobreviven a un nuevo montaje.
5. **Control 4 · Versión final.** El vídeo completo con música, mezcla, tarjetas de lugar y subtítulos, en el Studio o como vista previa en 1080p.
   > *"La música de fondo está un poco alta."*
6. **Listo.** El agente renderiza la versión final en 4K y la revisa (sonoridad, picos, fotogramas negros o congelados, velocidad de lectura de los subtítulos). Puede exportar el montaje a tu programa de edición y publicarlo en YouTube cuando tú lo digas.

Las notas de arriba son reales, traducidas de la sesión en la que se hizo el vídeo de senderismo.

## ✨ Lo que obtienes

- **Notas hablando, tantas rondas como necesites.** No es generación con un clic. Dices qué falla con tus propias palabras y el siguiente montaje lo corrige. Los cortes caen entre palabras. Las muletillas, los tartamudeos y las tomas repetidas desaparecen (se queda la última toma). El B-roll cubre las partes habladas y un teaser abre el vídeo.
- **Tu vídeo, tu editor.** Exporta en cualquier momento un proyecto con precisión de fotograma, con stems separados, a DaVinci Resolve, Final Cut Pro, Premiere Pro o CapCut. Termínalo allí si quieres.
- **En tu ordenador, sin suscripciones extra.** Sin créditos, sin marca de agua, sin subir nada. El trabajo pesado se hace en local.
- **Todo el proceso, del material al siguiente vídeo.**
  - *Subtítulos para cada público:* subtítulos SRT de una línea creados a partir de los tiempos de palabra originales y traducidos con la longitud de línea y la velocidad de lectura ajustadas a cada idioma.
  - *Música que encaja:* pistas de tu propia biblioteca, elegidas por tempo, secciones y finales reales. O instrumentales generados en tu Mac con ACE-Step 1.5, sin necesidad de atribución.
  - *Un sonido que se sostiene:* limpieza ligera de la voz, música atenuada 18 dB bajo la voz y −14 LUFS para YouTube, medido en cada render.
  - *Mapas y tarjetas de lugar a partir de tu GPX:* animaciones de ruta sobre terreno 3D para cada etapa y tarjetas de lugar con la altitud y la distancia reales.
  - *Publica de una sola vez:* títulos, descripciones, capítulos, miniaturas y subtítulos en todos los idiomas que elijas, escritos en tu vídeo de YouTube mediante la YouTube Data API después de que los apruebes.
  - *Aprende para el próximo:* retención, tiempo de visualización y audiencia de YouTube Analytics, llevados a la escena, el clip y las palabras exactas en las que los espectadores se fueron, con sugerencias para tu próximo vídeo.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Hoja de contacto de planos descritos por el agente" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Fotograma del primer montaje con la escena, el plano y el timecode grabados" width="100%"> |
| El agente mira cada plano | Primer montaje: señala cualquier plano por su número |
| <img src="assets/demo/route-map.jpg" alt="Animación de ruta sobre terreno 3D creada a partir de un track GPX" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Tarjeta de lugar con el nombre y la altitud de un mirador de montaña" width="100%"> |
| Mapa de ruta en 3D a partir de tu GPX<br><sub>Line © OpenStreetMap contributors</sub> | Tarjeta de lugar con la altitud real |

**Un vídeo, una miniatura en cada idioma.** `video-localize` traduce el texto de la miniatura y `video-thumbnail` lo dibuja, así cada espectador ve el título en su idioma.

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>6 idiomas más</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 En qué se diferencia

| | Apps de edición automática con un clic | Editores basados en transcripción | cutmatic |
| --- | --- | --- | --- |
| Quién decide el montaje | La app, a partir de una plantilla | Tú, línea a línea en el texto | El agente propone y tú apruebas en cuatro puntos de control |
| Cómo lo cambias | Regenerar o corregirlo a mano | Editar el texto y luego ajustar la línea de tiempo | Lo dices: *"c096 queda cortado. Déjalo entero."* O lo arrastras tú en el Studio |
| Adónde va tu material | A menudo se sube a la nube | Depende de la app | Se queda en tu ordenador |
| Cuánto cuesta | Suscripción o créditos | Suscripción | El plan de IA que quizá ya tienes. Las herramientas son gratis |
| Terminar en otro sitio | A menudo te quedas atrapado en la app | Depende de la app | Resolve, Final Cut, Premiere o CapCut, con stems |

## 🔒 Primero, local y gratis

La transcripción (Whisper en Apple Silicon), la generación de música (ACE-Step 1.5, MIT), ffmpeg, OpenCV y librosa se ejecutan en tu ordenador. Sin suscripción, sin créditos y sin marca de agua. Tus archivos de vídeo se procesan en local. El modelo de tu agente ve transcripciones y pequeñas hojas de contacto, nunca los archivos de vídeo. Los servicios en la nube (transcripción con Groq u OpenAI, la API de YouTube) son opcionales.

## 📚 Los 25 skills de vídeo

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
| Crear | [`vlog-director`](skills/media/vlog-director) | El editor: esquema, línea de tiempo con precisión de fotograma (cortes entre palabras, sin muletillas, B-roll sobre la voz, teaser), notas hasta bloquear la imagen y los cuatro controles; enumera lo hablado que quedó fuera |
| | [`video-captions`](skills/media/video-captions) | Subtítulos de una línea a partir del montaje bloqueado, saltos de línea entre palabras y tus correcciones conservadas entre montajes; SRT |
| | [`music-generate`](skills/media/music-generate) | Genera música instrumental en local con ACE-Step 1.5 (MIT) cuando la biblioteca no tiene nada que encaje; sin necesidad de atribución |
| | [`audio-master`](skills/media/audio-master) | Limpieza ligera de la voz, música atenuada 18 dB bajo la voz, ambiente en segundo plano y sonoridad de YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Tarjetas de lugar animadas (nombre más altitud o distancia a partir del GPX), renderizadas con transparencia mediante HyperFrames; avisa si una tarjeta taparía una cara |
| | [`video-route-map`](skills/media/video-route-map) | Animaciones de ruta sobre terreno 3D a partir de un GPX, una por etapa más una general, con contador en vivo de distancia y altitud; puede suavizar antes un GPX con ruido |
| | [`video-redact`](skills/media/video-redact) | Pixela caras (y los recuadros que dibujes para matrículas o identificadores) en los clips elegidos; sigue las caras, muestra primero una hoja de revisión y el resto del flujo usa la copia pixelada |
| | [`video-studio`](skills/media/video-studio) | Reproduce el montaje en el navegador al instante, sin renderizar, y te deja cambiarlo ahí: arrastra clips, corrige subtítulos, baja la música, cambia planos. Tu agente edita la misma línea de tiempo, con un deshacer común; se exporta una sola vez, cuando está bien. Funciona solo en tu ordenador (Chrome) |
| Entregar | [`video-render`](skills/media/video-render) | Primer montaje, vista previa en 1080p o versión final a resolución completa; solo vuelve a renderizar los segmentos que cambiaron |
| | [`video-qc`](skills/media/video-qc) | Aceptación técnica: sonoridad, true peak, clipping, fotogramas negros o congelados, duración, longitud y velocidad de lectura de los subtítulos; no modifica nada; también crea hojas de contacto de cualquier parte del vídeo |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` para DaVinci Resolve, `.fcpxml` para Final Cut Pro, `.xml` para Premiere Pro, con stems, J/L cuts, marcadores y SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimental:* escribe un borrador nuevo de CapCut para escritorio y nunca toca tus propios borradores |
| Publicar | [`youtube-metadata`](skills/media/youtube-metadata) | Títulos candidatos, descripción con capítulos y créditos, etiquetas, categoría y ajustes a partir del vídeo terminado; comprueba los límites de YouTube y espera tu OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 miniaturas a partir de los mejores fotogramas reales del vídeo, texto grande que complementa el título y legibilidad comprobada en tamaño de móvil y de barra lateral; te muestra tus fotogramas más nítidos para que elijas la cara |
| | [`video-localize`](skills/media/video-localize) | Sugiere idiomas según el vídeo y tu audiencia, y luego traduce subtítulos, títulos, descripciones y texto de miniatura |
| | [`video-shorts`](skills/media/video-shorts) | Dirige 2–3 Shorts / Reels verticales a partir de la película terminada: un gancho cada uno, imagen enmarcada en 4:3 o 16:9, título y subtítulos incrustados, un cierre que lleva al vídeo completo, portadas y una versión para Instagram |
| | [`youtube-publish`](skills/media/youtube-publish) | Escribe en tu vídeo de YouTube los metadatos aprobados, los idiomas, la miniatura, los subtítulos y la lista de reproducción; antes muestra cada llamada a la API y su cuota; también actualiza y programa tus Shorts |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Lleva cada caída en la retención de audiencia a la escena, el clip y las palabras; guarda lecciones para el próximo vídeo |
| | [`vlog-retro`](skills/media/vlog-retro) | Repasa la sesión de edición (tus correcciones, errores, pasos hechos a mano) y guarda lo aprendido: ajustes del canal y la serie para el próximo episodio, mejoras de las skills |

</details>

## 🛠️ Requisitos

| Necesario para | Qué instalar |
| --- | --- |
| Hablar con el editor | Un agente: Claude Code, Codex o Gemini CLI, con su plan de 20 $/mes o superior |
| Todo skill con scripts | [uv](https://docs.astral.sh/uv/) (los scripts siguen PEP 723 y traen sus propias dependencias) |
| Skills de vídeo | [ffmpeg](https://ffmpeg.org/). En macOS usa `brew install ffmpeg-full` para grabar subtítulos, timecode y filtros HDR |
| Tarjetas de lugar | Node.js ≥ 22.19 (HyperFrames se ejecuta con `npx`) |
| El Studio | [Google Chrome](https://www.google.com/chrome/) |
| Mapas de ruta | Una GPU con OpenGL 3.3 offscreen (cualquier Mac con Apple Silicon) |
| Generación de música | Apple Silicon o una GPU NVIDIA, y unos 13 GB de disco para ACE-Step 1.5 |

Cada skill tiene un `scripts/check_setup.py` que te dice exactamente qué falta. Los skills de vídeo están ajustados para Apple Silicon con 16 GB de RAM.

## ❓ Preguntas frecuentes

**¿Necesito saber programar?** No. Pegas dos comandos una vez para instalarlo. Después hablas con el agente con normalidad, en tu propio idioma.

**¿Cuánto cuesta?** El plan de 20 $/mes del agente que uses (Claude Pro, ChatGPT Plus o Google AI Pro), que quizá ya tienes. Todo lo demás es gratis y se ejecuta en tu ordenador.

**¿Cuánto tarda?** El [vídeo de senderismo de 12 minutos](https://youtu.be/_uz3DvLbr9I) llevó más o menos una hora en un MacBook Pro M1 Pro: 30 minutos de trabajo del agente y 30 minutos míos revisando y dando notas. A mano me llevó de 6 a 18 horas repartidas en 2 a 4 días.

**¿Con qué agentes funciona?** Claude Code, Codex y Gemini CLI han montado cada uno un vídeo completo con él. Los skills siguen el formato abierto [Agent Skills](https://github.com/vercel-labs/skills), así que otros agentes compatibles también podrían funcionar.

**¿Es solo para vídeos de senderismo?** No. Sirve cualquier material en el que hables a cámara o muestres un lugar: viajes, vlogs, recorridos. Los mapas GPX y las tarjetas de lugar son extras opcionales.

**¿Se sube mi material a algún sitio?** No. El trabajo pesado se hace en local. El modelo de tu agente ve transcripciones y pequeñas hojas de contacto, no tus archivos de vídeo.

**¿Necesito un Mac?** Los skills de vídeo están ajustados para Apple Silicon. La mayoría de los scripts funcionan en cualquier sitio donde funcionen uv y ffmpeg (el CI corre en Linux). Los mapas de ruta necesitan OpenGL 3.3, y la generación de música, Apple Silicon o una GPU NVIDIA.

**¿Puedo terminar la edición yo mismo?** Sí. Arrastra, recorta y corrige subtítulos en el Studio, o exporta a DaVinci Resolve, Final Cut Pro, Premiere Pro o CapCut en cualquier momento y sigue allí.

## 💬 Comunidad

- 🎬 **¿Hiciste un vídeo con esto?** Compártelo en [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). Me encantaría verlo.
- ▶️ Más vídeos en [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Detrás de cámaras en [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Las contribuciones son bienvenidas. Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para ver la estructura del repositorio y cómo añadir un skill.

<sub>¿Buscas mis otros skills, como el analizador de recompras de acciones y el coach de publicaciones de Threads? Están en [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills).</sub>

## 📄 Licencia

[MIT](LICENSE) © 2026 Nick Huang. Las herramientas de terceros conservan sus propias licencias: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) y otras.

<div align="center">

Si cutmatic te ahorra una tarde de edición, una ⭐ ayuda a que otros creadores lo encuentren.

</div>
