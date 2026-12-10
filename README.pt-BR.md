<div align="center">

<img src="assets/banner.svg" alt="Nick's Agent Skills: diga o que você quer; o agente edita o vlog, mixa o som e faz a pesquisa" width="100%">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · **Português** · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

[![CI](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-catálogo-de-skills)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](pyproject.toml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

> **Transforme uma pasta de material bruto em um vlog pronto com uma única frase.**
> Um conjunto de [Agent Skills](https://github.com/vercel-labs/skills) de código aberto para o seu agente de programação escolher as cenas, montar a história, escrever as legendas, compor e mixar a trilha, renderizar o vídeo e entregar o projeto ao seu editor. Tem também skills de pesquisa de investimentos.

```text
Você:   Edite esta pasta como um vlog. É uma trilha de dois dias; comece com um teaser curto.
Agente: roteiro → corte bruto → legendas → versão final, e para a cada etapa para você dar o OK
```

## ✨ Por que este repositório

- **🎬 Um pipeline de edição completo, não um brinquedo.** 21 skills de mídia cobrem o trabalho da importação até a entrega: detecção de cenas, nota de qualidade, transcrição, descrição visual, roteiro da história, timeline com precisão de quadro, legendas, música, mixagem, motion graphics, mapas de rota em 3D, QC técnico e exportação. E publicação opcional: metadados do YouTube, miniaturas, outros idiomas, envio e análises.
- **🧑‍⚖️ Você continua sendo o diretor.** O agente para em quatro pontos de revisão. Você muda o corte conversando ("tira o segundo plano do cume, mantém a parte em que eu rio"). Os números dos planos e o timecode ficam gravados no corte bruto, então você pode apontar qualquer trecho.
- **🔒 Local e gratuito em primeiro lugar.** Whisper no Apple Silicon (mlx), geração de música com ACE-Step 1.5 (MIT), ffmpeg, OpenCV e librosa rodam no seu Mac. As APIs na nuvem são opcionais.
- **📏 Medido, não no chute.** O `video-qc` confere cada render: loudness de −14 LUFS, true peak, clipping, quadros pretos ou congelados inesperados, duração, e tamanho e velocidade de leitura das legendas. Ele indica o plano e o skill que deve corrigir cada problema.
- **🎞️ Entrega para editores de verdade.** Exporte para o DaVinci Resolve (`.otio`), Final Cut Pro (`.fcpxml`), Premiere Pro (`.xml` do FCP7) ou como rascunho do CapCut para desktop. Tudo continua com precisão de quadro, com stems separados para você poder remixar.
- **🧩 Skills pequenos, contratos claros.** Os skills nunca chamam uns aos outros. Eles compartilham arquivos JSON em um workspace `.edit/` com [schemas](shared/schemas) publicados, então você pode usar um isoladamente ou trocar por um seu.

## 🚀 Primeiros passos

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

O seletor interativo agrupa os skills por categoria (Finance Skills, Media Skills, Social Skills). No Claude Code, você também pode instalar uma categoria inteira como plugin:

```
/plugin install media-skills --marketplace nickhuangcyh/skills
/plugin install finance-skills --marketplace nickhuangcyh/skills
/plugin install social-skills --marketplace nickhuangcyh/skills
```

Depois, abra seu agente em uma pasta de material e diga o que você quer:

- *"Edite esta pasta como um vlog. É uma trilha de dois dias; deixe com uns 12 minutos."*
- *"Transcreva meus clipes e ache os trechos em que eu falo da trilha."*
- *"Adicione uma animação 3D da rota antes de cada trecho a partir deste GPX."*
- *"Exporte a edição para o DaVinci Resolve."*
- *"Dê uma olhada nos anúncios de recompra de ações dos EUA de hoje e me diga quais valem a pena acompanhar."*

## 🎬 Como um vlog é feito

```mermaid
flowchart LR
    A[📁 Material bruto] --> B[ingest · scenes<br/>quality · transcribe<br/>describe]
    B --> G1{{Portão 1<br/>Roteiro}}
    G1 --> C[Timeline +<br/>corte bruto]
    C --> G2{{Portão 2<br/>Imagem travada}}
    G2 --> D[Legendas]
    D --> G3{{Portão 3<br/>Revisão das legendas}}
    G3 --> E[Música · mixagem<br/>cartões · mapas de rota]
    E --> G4{{Portão 4<br/>Versão final}}
    G4 --> F[🎞️ Final em 4K<br/>Resolve · FCP<br/>Premiere · CapCut]
    QC[[video-qc]] -.confere cada render.-> C
    QC -.-> E
    QC -.-> F
```

| Portão | O que você revisa | O que você pode fazer |
| --- | --- | --- |
| **1 · Roteiro** | A história: cenas, ordem, teaser, plano de música e a estratégia de corte (guiada pela fala ou pela imagem) | Reordenar, remover ou adicionar cenas antes de qualquer corte |
| **2 · Corte bruto** | Um corte rápido em proxy com o som original, mais os números de cena e o timecode gravados | Dar notas conversando, repetir até ficar bom e então travar a imagem |
| **3 · Legendas** | `captions/review.md`, uma linha por legenda | Corrigir qualquer palavra. As correções são guardadas pela palavra de origem, então sobrevivem a um novo corte |
| **4 · Versão final** | Uma prévia em 1080p com música, mixagem, cartões de lugar e legendas | Aprovar, depois renderizar a versão final em resolução total e exportar |

A transcrição roda uma vez só, nos clipes originais, *antes* de editar. As legendas são mapeadas a partir desses tempos de palavra depois que a imagem está travada, então nada é transcrito duas vezes e nada sai de sincronia.

## 📚 Catálogo de skills

### 🎬 Mídia: edição de vídeo automatizada · [`skills/media`](skills/media)

| Etapa | Skill | O que faz |
| --- | --- | --- |
| Entender | [`video-ingest`](skills/media/video-ingest) | Lê duração, taxa de quadros, rotação, horário, GPS e câmera de cada clipe; detecta Rec.709 / HLG / D-Log M; gera proxies de 720p |
| | [`video-scenes`](skills/media/video-scenes) | Encontra os cortes, divide takes longos e gera keyframes e folhas de contato com legendas |
| | [`video-quality`](skills/media/video-quality) | Dá nota para nitidez, tremor, exposição e rostos; marca planos inutilizáveis e a melhor parte dos longos |
| | [`video-transcribe`](skills/media/video-transcribe) | Transcrições com tempo por palavra usando Whisper local (mlx / faster-whisper) ou Groq; aceita dicas de glossário; marca vícios de linguagem, gagueira e takes repetidos |
| | [`video-describe`](skills/media/video-describe) | O agente olha cada plano candidato e registra assunto, lugar, ação, clima, tipo de plano e uma nota de destaque; subagentes em paralelo para horas de material |
| | [`music-library`](skills/media/music-library) | Analisa a sua própria pasta de músicas: BPM, compassos, seções, loudness, encaixe sob a fala, finais de verdade e loops sem emenda; encaixa faixas em cada bloco de música e escreve os créditos |
| Criar | [`vlog-director`](skills/media/vlog-director) | O editor: roteiro, timeline com precisão de quadro (cortes entre palavras, sem vícios de linguagem, B-roll sobre a fala, teaser), notas até travar a imagem e os quatro portões |
| | [`video-captions`](skills/media/video-captions) | Legendas de uma linha a partir do corte travado, quebras de linha nos limites das palavras e suas correções mantidas entre novos cortes; SRT |
| | [`music-generate`](skills/media/music-generate) | Gera música instrumental localmente com ACE-Step 1.5 (MIT) quando a biblioteca não tem nada que sirva; sem necessidade de crédito |
| | [`audio-master`](skills/media/audio-master) | Limpeza leve da voz, música abaixada 18 dB sob a fala, som ambiente baixo e loudness do YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Cartões de lugar animados (nome mais altitude ou distância a partir do GPX), renderizados com transparência via HyperFrames |
| | [`video-route-map`](skills/media/video-route-map) | Animações de rota em terreno 3D a partir de um GPX, uma por trecho mais uma visão geral, com contador ao vivo de distância e altitude |
| Entregar | [`video-render`](skills/media/video-render) | Corte bruto, prévia em 1080p ou versão final em resolução total; renderiza de novo só os segmentos que mudaram |
| | [`video-qc`](skills/media/video-qc) | Aceite técnico: loudness, true peak, clipping, quadros pretos ou congelados, duração, tamanho e velocidade de leitura das legendas; não altera nada |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` para DaVinci Resolve, `.fcpxml` para Final Cut Pro, `.xml` para Premiere Pro, com stems, J/L cuts, marcadores e SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimental:* grava um novo rascunho do CapCut para desktop e nunca mexe nos seus próprios rascunhos |
| Publicar | [`youtube-metadata`](skills/media/youtube-metadata) | Títulos candidatos, descrição com capítulos e créditos, tags, categoria e configurações a partir do vídeo pronto; primeiro pergunta quem deve encontrá-lo, confere os limites do YouTube e espera seu OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 miniaturas que chamam o clique a partir dos melhores quadros reais: texto grande que complementa o título, legibilidade conferida no celular e na barra lateral; recorte ou retoque com IA opcional |
| | [`video-localize`](skills/media/video-localize) | Sugere idiomas pelo vídeo e pelo seu público, depois traduz legendas (tamanho de linha e velocidade de leitura por idioma), títulos, descrições e texto da miniatura |
| | [`youtube-publish`](skills/media/youtube-publish) | Grava no seu vídeo do YouTube, pela Data API, os metadados aprovados, outros idiomas, a miniatura, as faixas de legenda e a playlist; antes mostra cada chamada e sua cota, e só envia o que mudou |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Lê o YouTube Analytics (retenção, origens, termos de busca, países, CTR) e liga cada queda de retenção à cena, ao clipe e às falas; escreve um relatório e guarda lições para o próximo vídeo |

### 📈 Finanças: pesquisa de investimentos · [`skills/finance`](skills/finance)

| Skill | O que faz |
| --- | --- |
| [`buyback-analyzer`](skills/finance/buyback-analyzer) | Varre o SEC EDGAR atrás de novas recompras de ações nos EUA (autorizações, ASRs, ofertas públicas de compra), dimensiona cada uma, verifica se a empresa vai mesmo comprar e se parece barata, e dá nota tanto ao evento de curto prazo quanto ao valor de longo prazo, com condições de entrada e saída |

> ⚠️ Os skills de finanças servem apenas para pesquisa e aprendizado. Nada do que eles produzem é recomendação de investimento.

### 💬 Social: escrita para redes sociais · [`skills/social`](skills/social)

| Skill | O que faz |
| --- | --- |
| [`threads-post-coach`](skills/social/threads-post-coach) | Revisa, reescreve e rascunha posts e respostas no Threads com base no que a própria Meta explica sobre como o Threads recomenda posts: sua própria perspectiva, o específico antes do genérico, respostas que fazem a conversa avançar e uma tag de tópico adequada; nunca inventa suas experiências |

### 💻 Desenvolvimento · [`skills/development`](skills/development)

Em breve: skills de code review, refatoração, testes e fluxo de trabalho com Git.

## 🛠️ Requisitos

| Necessário para | O que instalar |
| --- | --- |
| Todo skill com scripts | [uv](https://docs.astral.sh/uv/) (os scripts seguem a PEP 723 e trazem suas próprias dependências) |
| Skills de mídia | [ffmpeg](https://ffmpeg.org/). No macOS, use `brew install ffmpeg-full` para gravar legendas no vídeo, timecode e filtros HDR |
| Cartões de lugar | Node.js ≥ 22.19 (o HyperFrames roda via `npx`) |
| Mapas de rota | Uma GPU com OpenGL 3.3 offscreen (qualquer Mac com Apple Silicon serve) |
| Geração de música | Apple Silicon ou uma GPU NVIDIA, cerca de 13 GB de disco para o ACE-Step 1.5 |

Cada skill tem um `scripts/check_setup.py` que diz exatamente o que está faltando. Um Apple Silicon com 16 GB de RAM é a base para a qual os skills de mídia foram ajustados.

## 🗂️ Estrutura do repositório

```text
skills/
├── .claude-plugin/         marketplace.json: um plugin por categoria (os grupos do npx skills)
├── skills/                 ← o npx skills procura aqui: skills/<category>/<skill>/SKILL.md
│   ├── media/              21 skills de edição de vídeo
│   ├── finance/            pesquisa de investimentos
│   ├── social/             escrita para redes sociais
│   └── development/        em breve
├── shared/
│   ├── py/editkit/         Python compartilhado (caminhos, cálculos de timeline, ffmpeg, locks…)
│   └── schemas/            schemas JSON de cada arquivo do workspace .edit/
├── tools/                  sync_shared.py · validate_skills.py
└── tests/                  suíte de pytest com fixtures de vídeo sintético
```

Cada pasta de skill é independente: `SKILL.md`, `scripts/`, `references/`, `assets/`, mais uma cópia de `shared/` feita pelo `tools/sync_shared.py`. O CI confere se as cópias batem.

## 🤝 Adicionando um skill

1. Crie `skills/<category>/<skill-name>/` com letras minúsculas, dígitos e hífens. Os nomes precisam ser únicos entre as categorias.
2. Adicione um `SKILL.md` com frontmatter YAML. O `name` deve ser igual ao nome da pasta. A `description` deve dizer o que o skill faz e quando usá-lo, porque é assim que o agente decide se vai carregá-lo.

   ```markdown
   ---
   name: code-review
   description: O que este skill faz e em quais situações o agente deve usá-lo.
   ---

   # Code Review

   Instruções para o agente…
   ```

3. Adicione-o ao `README.md` da categoria.
4. Adicione o caminho dele no plugin `<category>-skills` em `.claude-plugin/marketplace.json` (uma categoria nova ganha um plugin novo). Esse plugin é o grupo dele no `npx skills add`. Um skill esquecido cai em "Other" e faz `tests/test_repo.py` falhar.
5. Confira localmente:

   ```bash
   python3 tools/sync_shared.py --check
   python3 tools/validate_skills.py
   uv run --group dev pytest -q
   npx skills add ./ --list
   ```

## 📄 Licença

[MIT](LICENSE) © 2026 Nick Huang. As ferramentas de terceiros mantêm as próprias licenças: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) e outras.

<div align="center">

Se estes skills pouparem uma noite de edição para você, uma ⭐ ajuda outras pessoas a encontrá-los.

</div>
