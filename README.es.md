<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills: di lo que quieres y el agente edita el vlog, mezcla el sonido e investiga por ti" width="100%">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **Español** · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-catálogo-de-skills)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **Convierte una carpeta de material en bruto en un vlog terminado con una sola frase.**
> Un conjunto de [Agent Skills](https://github.com/vercel-labs/skills) de código abierto para que tu agente de programación elija los planos, monte la historia, escriba los subtítulos, componga y mezcle la música, renderice el vídeo y pase el proyecto a tu editor. Además, incluye skills de investigación financiera.

```text
Tú:     Edita esta carpeta como un vlog. Es una ruta de dos días; empieza con un teaser corto.
Agente: esquema → primer montaje → subtítulos → versión final, y se detiene en cada paso para que le des el visto bueno
```

## ✨ Por qué este repositorio

- **🎬 Un pipeline de edición completo, no un juguete.** 21 skills de vídeo cubren el trabajo desde la ingesta hasta la entrega: detección de planos, puntuación de calidad, transcripción, descripción visual, esquema de la historia, línea de tiempo con precisión de fotograma, subtítulos, música, mezcla, motion graphics, mapas de ruta en 3D, QC técnico y exportación. Además, publicación opcional: metadatos de YouTube, miniaturas, otros idiomas, subida y analíticas.
- **🧑‍⚖️ Tú sigues siendo el director.** El agente se detiene en cuatro puntos de revisión. Cambias el montaje hablando ("quita el segundo plano de la cima, deja la parte en la que me río"). Los números de plano y el timecode van grabados en el primer montaje, así que puedes señalar cualquier cosa.
- **🔒 Primero, local y gratis.** Whisper en Apple Silicon (mlx), generación de música con ACE-Step 1.5 (MIT), ffmpeg, OpenCV y librosa funcionan en tu Mac. Las APIs en la nube son opcionales.
- **📏 Medido, no a ojo.** `video-qc` revisa cada render: sonoridad de −14 LUFS, true peak, clipping, fotogramas negros o congelados inesperados, duración, y longitud y velocidad de lectura de los subtítulos. Señala el plano y el skill que debería corregir cada problema.
- **🎞️ Traspaso a editores profesionales.** Exporta a DaVinci Resolve (`.otio`), Final Cut Pro (`.fcpxml`), Premiere Pro (`.xml` de FCP7) o como borrador de CapCut para escritorio. Todo se mantiene con precisión de fotograma, con stems separados para que puedas volver a mezclar.
- **🧩 Skills pequeños, contratos claros.** Los skills nunca se llaman entre sí. Comparten archivos JSON en un espacio de trabajo `.edit/` con [schemas](shared/schemas) publicados, así que puedes usar uno por separado o sustituirlo por el tuyo.

## 🚀 Primeros pasos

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

El selector interactivo agrupa los skills por categoría (Finance Skills, Media Skills, Social Skills). En Claude Code también puedes instalar una categoría entera como plugin:

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

Después abre tu agente en una carpeta de material y di lo que quieres:

- *"Edita esta carpeta como un vlog. Es una ruta de dos días; que dure unos 12 minutos."*
- *"Transcribe mis clips y busca las partes en las que hablo del sendero."*
- *"Añade una animación 3D de la ruta antes de cada etapa a partir de este GPX."*
- *"Exporta el montaje a DaVinci Resolve."*
- *"Revisa los anuncios de recompra de acciones de hoy en EE. UU. y dime cuáles vale la pena seguir."*

## 🎬 Cómo se hace un vlog

```mermaid
flowchart LR
    A[📁 Material en bruto] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{Control 1<br/>Esquema}}
    G1 --> C[Línea de tiempo +<br/>primer montaje]
    C --> G2{{Control 2<br/>Imagen bloqueada}}
    G2 --> D[Subtítulos]
    D --> G3{{Control 3<br/>Revisión de subtítulos}}
    G3 --> E[Música · mezcla<br/>tarjetas · mapas de ruta]
    E --> G4{{Control 4<br/>Versión final}}
    G4 --> F[🎞️ Final en 4K<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.revisa cada render.-> C
    QC -.-> E
    QC -.-> F
```

| Control | Qué revisas | Qué puedes hacer |
| --- | --- | --- |
| **1 · Esquema** | La historia: escenas, orden, teaser, plan de música y la estrategia de corte (guiada por la voz o por la imagen) | Reordenar, quitar o añadir escenas antes de cortar nada |
| **2 · Primer montaje** | Un montaje rápido en proxy con el sonido original, más los números de escena y el timecode grabados | Dar notas hablando, repetir hasta que te guste y después bloquear la imagen |
| **3 · Subtítulos** | `captions/review.md`, una línea por subtítulo | Corregir cualquier palabra. Las correcciones se guardan por palabra de origen, así que sobreviven a un nuevo montaje |
| **4 · Versión final** | Una vista previa en 1080p con música, mezcla, tarjetas de lugar y subtítulos | Aprobar y luego renderizar la versión final a resolución completa y exportar |

La transcripción se ejecuta una sola vez, sobre los clips originales, *antes* de editar. Los subtítulos se calculan a partir de esos tiempos de palabra una vez bloqueada la imagen, así que nada se transcribe dos veces y nada se desincroniza.

## 📚 Catálogo de skills

### 🎬 Vídeo: edición automatizada · [`skills/media`](skills/media)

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
| | [`music-generate`](skills/media/music-generate) | Genera música instrumental en local con ACE-Step 1.5 (MIT) cuando la biblioteca no tiene nada que encaje; sin necesidad de créditos |
| | [`audio-master`](skills/media/audio-master) | Limpieza ligera de la voz, música atenuada 18 dB bajo la voz, ambiente en segundo plano y sonoridad de YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Tarjetas de lugar animadas (nombre más altitud o distancia a partir del GPX), renderizadas con transparencia mediante HyperFrames |
| | [`video-route-map`](skills/media/video-route-map) | Animaciones de ruta sobre terreno 3D a partir de un GPX, una por etapa más una general, con contador en vivo de distancia y altitud |
| Entregar | [`video-render`](skills/media/video-render) | Primer montaje, vista previa en 1080p o versión final a resolución completa; solo vuelve a renderizar los segmentos que cambiaron |
| | [`video-qc`](skills/media/video-qc) | Aceptación técnica: sonoridad, true peak, clipping, fotogramas negros o congelados, duración, longitud y velocidad de lectura de los subtítulos; no modifica nada |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` para DaVinci Resolve, `.fcpxml` para Final Cut Pro, `.xml` para Premiere Pro, con stems, J/L cuts, marcadores y SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimental:* escribe un borrador nuevo de CapCut para escritorio y nunca toca tus propios borradores |
| Publicar | [`youtube-metadata`](skills/media/youtube-metadata) | Títulos candidatos, descripción con capítulos y créditos, etiquetas, categoría y ajustes a partir del vídeo terminado; primero pregunta quién debería encontrarlo, comprueba los límites de YouTube y espera tu OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 miniaturas que invitan al clic a partir de los mejores fotogramas reales: texto grande que complementa el título, legibilidad comprobada en móvil y barra lateral; recorte o retoque con IA opcional |
| | [`video-localize`](skills/media/video-localize) | Sugiere idiomas según el vídeo y tu audiencia, y luego subtítulos traducidos (longitud de línea y velocidad de lectura por idioma), títulos, descripciones y texto de miniatura |
| | [`youtube-publish`](skills/media/youtube-publish) | Escribe en tu vídeo de YouTube, vía la Data API, los metadatos aprobados, otros idiomas, la miniatura, las pistas de subtítulos y la lista; antes muestra cada llamada y su cuota, y solo envía cambios |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Lee YouTube Analytics (retención, fuentes, términos de búsqueda, países, CTR) y lleva cada caída de retención a la escena, el clip y las palabras; escribe un informe y guarda lecciones para el próximo vídeo |

### 📈 Finanzas: investigación de inversión · [`skills/finance`](skills/finance)

| Skill | Qué hace |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | Rastrea SEC EDGAR en busca de nuevas recompras de acciones en EE. UU. (autorizaciones, ASR, ofertas públicas de adquisición), calcula su tamaño, comprueba si la empresa realmente comprará y si parece barata, y puntúa tanto el evento a corto plazo como el valor a largo plazo, con condiciones de entrada y salida |

> ⚠️ Los skills de finanzas son solo para investigación y aprendizaje. Nada de lo que producen es asesoramiento de inversión.

### 💬 Social: escribir para redes sociales · [`skills/social`](skills/social)

| Skill | Qué hace |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | Revisa, reescribe y redacta publicaciones y respuestas de Threads a partir de lo que Meta explica sobre cómo Threads recomienda publicaciones: tu propia perspectiva, lo específico antes que lo genérico, respuestas que hacen avanzar la conversación y una etiqueta de tema adecuada; nunca inventa tus experiencias |

### 💻 Desarrollo · [`skills/development`](skills/development)

Próximamente: skills de revisión de código, refactorización, pruebas y flujo de trabajo con Git.

## 🛠️ Requisitos

| Necesario para | Qué instalar |
| --- | --- |
| Todo skill con scripts | [uv](https://docs.astral.sh/uv/) (los scripts siguen PEP 723 y traen sus propias dependencias) |
| Skills de vídeo | [ffmpeg](https://ffmpeg.org/). En macOS usa `brew install ffmpeg-full` para grabar subtítulos, timecode y filtros HDR |
| Tarjetas de lugar | Node.js ≥ 22.19 (HyperFrames se ejecuta con `npx`) |
| Mapas de ruta | Una GPU con OpenGL 3.3 offscreen (cualquier Mac con Apple Silicon sirve) |
| Generación de música | Apple Silicon o una GPU NVIDIA, unos 13 GB de disco para ACE-Step 1.5 |

Cada skill tiene un `scripts/check_setup.py` que te dice exactamente qué falta. Un Apple Silicon con 16 GB de RAM es la base con la que están ajustados los skills de vídeo.

## 🗂️ Estructura del repositorio

```text
skills/
├── .claude-plugin/         marketplace.json: un plugin por categoría (los grupos de npx skills)
├── skills/                 ← npx skills busca aquí: skills/<category>/<skill>/SKILL.md
│   ├── media/              21 skills de edición de vídeo
│   ├── finance/            investigación de inversión
│   ├── social/             escritura para redes sociales
│   └── development/        próximamente
├── shared/
│   ├── py/editkit/         Python compartido (rutas, cálculo de timeline, ffmpeg, locks…)
│   └── schemas/            schemas JSON de cada archivo del espacio de trabajo .edit/
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  suite de pytest con fixtures de vídeo sintético
```

Cada carpeta de skill es autónoma: `SKILL.md`, `scripts/`, `references/`, `assets/`, más una copia de `shared/` generada por `tools/sync_shared.py`. El CI comprueba que las copias coincidan.

## 🤝 Añadir un skill

1. Crea `skills/<category>/<skill-name>/` con letras minúsculas, dígitos y guiones. Los nombres deben ser únicos entre categorías.
2. Añade un `SKILL.md` con frontmatter YAML. `name` debe coincidir con el nombre de la carpeta. `description` debe decir qué hace el skill y cuándo usarlo, porque así es como el agente decide si lo carga.

   ```markdown
   ---
   name: code-review
   description: Qué hace este skill y en qué situaciones debe usarlo el agente.
   ---

   # Code Review

   Instrucciones para el agente…
   ```

3. Añádelo al `README.md` de la categoría.
4. Añade su ruta bajo el plugin `<category>-skills` en `.claude-plugin/marketplace.json` (una categoría nueva lleva un plugin nuevo). Ese plugin es su grupo en `npx skills add`. Un skill olvidado aparece en "Other" y hace fallar `tests/test_repo.py`.
5. Compruébalo en local:

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 Licencia

[MIT](LICENSE) © 2026 Nick Huang. Las herramientas de terceros conservan sus propias licencias: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) y otras.

<div align="center">

Si estos skills te ahorran una tarde de edición, una ⭐ ayuda a que otras personas los encuentren.

</div>
