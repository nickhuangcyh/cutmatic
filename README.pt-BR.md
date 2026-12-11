<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · **Português** · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# Você dirige. Seu agente edita.

Transforme uma pasta de material bruto em um vlog pronto.<br>
Seu agente de programação escolhe as cenas, monta a história, coloca a trilha e faz a mixagem.<br>
Você aprova cada etapa só conversando.

<img src="assets/demo/making-of.gif" alt="Os bastidores de um vlog de verdade: 187 clipes brutos, um pedido ao agente, uma nota sobre o corte bruto e depois o vídeo pronto, com mapas de rota em 3D e cartões de lugar" width="100%">

**187 clipes → um vídeo de 12 minutos em 4K. Sem abrir nenhum programa de edição.**

<a href="https://youtu.be/_uz3DvLbr9I"><img src="assets/demo/watch-the-film.jpg" alt="Assista ao vídeo: Taipei Grand Trail, seção 3" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/_uz3DvLbr9I">Assista ao vídeo que ele editou</a> (12:08, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-23-8b5cf6)](#-todos-os-21-skills-de-vídeo)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Cursor%20%C2%B7%20Codex-111827)](https://github.com/vercel-labs/skills)

</div>

## 🚀 Primeiros passos

Você precisa do [uv](https://docs.astral.sh/uv/) e do [ffmpeg](https://ffmpeg.org/) (no macOS: `brew install uv ffmpeg-full`). Depois, instale os skills de um destes dois jeitos:

**Com `npx skills`** (Claude Code, Cursor, Codex e outros agentes):

```bash
npx skills add nickhuangcyh/cutmatic
```

**Ou como plugin do Claude Code:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@nickhuangcyh-skills
```

<details>
<summary>Mais opções do <code>npx skills</code></summary>

```bash
npx skills add nickhuangcyh/cutmatic --list              # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director  # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g   # install globally for Claude Code
```

O seletor interativo agrupa os skills por categoria: Media, Finance e Social.

</details>

Abra seu agente em uma pasta de material e diga do que se trata o vídeo:

> *"Edite esta pasta como um vlog. É uma trilha de um dia; deixe entre 10 e 15 minutos e comece com um teaser curto. O GPX está na pasta."*

O agente lê cada clipe, transcreve o que você falou e olha cada cena. Depois volta com um roteiro da história. Nada é cortado até você dar o OK.

## 🥾 Por que eu criei isto

Eu faço trilhas e filmo o percurso inteiro com uma câmera de bolso. Filmar uma trilha leva um dia. Editar levava tantas noites que o material só se acumulava.

Eu não queria um app que fizesse o vídeo *por* mim, do jeito dele. Queria um editor que eu pudesse dirigir: alguém que assiste a tudo, faz o primeiro corte e recebe notas como uma pessoa receberia. Então eu montei um com Agent Skills. O vídeo acima é o resultado. Dei todas as notas em chinês, falando normalmente, e nunca abri um programa de edição.

## 🎬 Como funciona

O agente faz o trabalho. Você decide em quatro portões.

1. **O agente assiste a tudo.** Ele lê cada clipe (duração, rotação, GPS, Rec.709 / HLG / D-Log M), encontra os cortes, dá nota para nitidez e tremor, transcreve cada palavra com tempo marcado e descreve cada cena.
2. **Portão 1 · Roteiro.** Você recebe a história: cenas, teaser, plano de música e se o corte segue a sua fala ou as imagens. Mude o que quiser antes de qualquer corte.
   > *"Coloque de volta os banheiros, a máquina de venda automática e a bifurcação do lago ecológico."*
3. **Portão 2 · Corte bruto.** Um corte rápido com os números de cena e de plano gravados na imagem, para você apontar qualquer coisa. Dê notas e repita até ficar bom. Este vídeo levou 7 rodadas.
   > *"c002: uma pessoa passando tosse atrás da poça dos búfalos. Use o trecho sem a tosse."*<br>
   > *"O c096 está baixo demais, e o 'aqui, abrigados da chuva' fica cortado. Deixe inteiro."*
4. **Portão 3 · Legendas.** Uma linha por legenda em `review.md`. Corrija qualquer palavra, como um nome de lugar que o Whisper não tinha como saber. Suas correções ficam ligadas à palavra falada, então sobrevivem a um novo corte.
5. **Portão 4 · Versão final.** Uma prévia em 1080p com música, mixagem, cartões de lugar e legendas.
   > *"A música de fundo está um pouco alta."*
6. **Pronto.** O agente renderiza a versão final em 4K e confere (loudness, picos, quadros pretos ou congelados, velocidade de leitura das legendas). Ele pode exportar a edição para o seu programa de edição e, se você quiser, escrever o título, a descrição, os capítulos, a miniatura e as legendas traduzidas para o YouTube.

As notas acima são reais, traduzidas da sessão em que o vídeo foi feito.

## ✨ O que você ganha

- **Uma história, não uma compilação de melhores momentos.** Os cortes caem entre as palavras. Vícios de linguagem, gagueiras e takes repetidos saem (o último take fica). O B-roll cobre a fala, e um teaser abre o vídeo.
- **Legendas para todo público.** Legendas SRT de uma linha criadas a partir dos tempos originais das palavras e depois traduzidas com tamanho de linha e velocidade de leitura ajustados para cada idioma.
- **Música que combina.** Faixas da sua própria biblioteca, escolhidas por andamento, seções e finais de verdade. Ou instrumentais gerados no seu Mac com ACE-Step 1.5, sem precisar dar crédito.
- **Som que se sustenta.** Limpeza leve da voz, música abaixada 18 dB sob a fala e −14 LUFS para o YouTube, medido em cada render.
- **Mapas e cartões de lugar a partir do seu GPX.** Animações de rota em terreno 3D para cada trecho e cartões de lugar com a altitude e a distância reais.
- **Seu vídeo, seu programa.** Exporte um projeto com precisão de quadro, com stems separados, para DaVinci Resolve, Final Cut Pro, Premiere Pro ou CapCut. Termine por lá, se preferir.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Folha de contato com cenas descritas pelo agente" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Quadro do corte bruto com cena, plano e timecode gravados" width="100%"> |
| O agente olha cada cena | Corte bruto: aponte qualquer plano pelo número |
| <img src="assets/demo/route-map.jpg" alt="Animação de rota em terreno 3D feita a partir de uma trilha GPX" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Cartão de lugar com o nome do cume e a altitude" width="100%"> |
| Mapa de rota em 3D a partir do seu GPX | Cartão de lugar com a altitude real |

## 🔒 Local e gratuito em primeiro lugar

A transcrição (Whisper no Apple Silicon), a geração de música (ACE-Step 1.5, MIT), o ffmpeg, o OpenCV e o librosa rodam no seu computador. Sem assinatura, sem créditos e sem marca d'água. Seus arquivos de vídeo são processados localmente. O modelo do seu agente vê transcrições e pequenas folhas de contato, nunca os arquivos de vídeo. Os serviços na nuvem (transcrição pelo Groq ou pela OpenAI, a API do YouTube) são opcionais.

## 📚 Todos os 21 skills de vídeo

Cada skill funciona sozinho e compartilha arquivos JSON simples em uma pasta `.edit/`, então você pode usar um, alguns ou todos.

<details>
<summary><b>Ver o catálogo completo</b></summary>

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
| | [`music-generate`](skills/media/music-generate) | Gera música instrumental localmente com ACE-Step 1.5 (MIT) quando a biblioteca não tem nada que sirva; sem precisar dar crédito |
| | [`audio-master`](skills/media/audio-master) | Limpeza leve da voz, música abaixada 18 dB sob a fala, som ambiente baixo e loudness do YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Cartões de lugar animados (nome mais altitude ou distância a partir do GPX), renderizados com transparência via HyperFrames |
| | [`video-route-map`](skills/media/video-route-map) | Animações de rota em terreno 3D a partir de um GPX, uma por trecho mais uma visão geral, com contador ao vivo de distância e altitude |
| Entregar | [`video-render`](skills/media/video-render) | Corte bruto, prévia em 1080p ou versão final em resolução total; renderiza de novo só os segmentos que mudaram |
| | [`video-qc`](skills/media/video-qc) | Aceite técnico: loudness, true peak, clipping, quadros pretos ou congelados, duração, tamanho e velocidade de leitura das legendas; não altera nada |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` para DaVinci Resolve, `.fcpxml` para Final Cut Pro, `.xml` para Premiere Pro, com stems, J/L cuts, marcadores e SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimental:* grava um novo rascunho do CapCut para desktop e nunca mexe nos seus próprios rascunhos |
| Publicar | [`youtube-metadata`](skills/media/youtube-metadata) | Títulos candidatos, descrição com capítulos e créditos, tags, categoria e configurações a partir do vídeo pronto; confere os limites do YouTube e espera seu OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 miniaturas a partir dos melhores quadros reais do vídeo, com texto grande que complementa o título e legibilidade conferida no tamanho de celular e de barra lateral |
| | [`video-localize`](skills/media/video-localize) | Sugere idiomas pelo vídeo e pelo seu público, depois traduz legendas, títulos, descrições e texto da miniatura |
| | [`youtube-publish`](skills/media/youtube-publish) | Grava no seu vídeo do YouTube os metadados aprovados, os idiomas, a miniatura, as legendas e a playlist; antes mostra cada chamada à API e sua cota |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Liga cada queda na retenção de público à cena, ao clipe e às falas; guarda lições para o próximo vídeo |

</details>

## 🧰 Também neste repositório

| Skill | O que faz |
| --- | --- |
| [`buyback-analyzer`](https://github.com/nickhuangcyh/skills/tree/main/skills/finance/buyback-analyzer) | Varre o SEC EDGAR atrás de novas recompras de ações nos EUA, dimensiona cada uma, verifica se a empresa vai mesmo comprar e se parece barata, e dá nota ao evento de curto prazo e ao valor de longo prazo. *Apenas para pesquisa, não é recomendação de investimento.* |
| [`threads-post-coach`](https://github.com/nickhuangcyh/skills/tree/main/skills/social/threads-post-coach) | Revisa, reescreve e rascunha posts e respostas no Threads com base no que a própria Meta explica sobre como o Threads recomenda posts. Nunca inventa suas experiências. |

A instalação é igual: `npx skills add nickhuangcyh/skills --skill buyback-analyzer`, ou pelo plugin `finance-skills` / `social-skills` do Claude Code.

## 🛠️ Requisitos

| Necessário para | O que instalar |
| --- | --- |
| Todo skill com scripts | [uv](https://docs.astral.sh/uv/) (os scripts seguem a PEP 723 e trazem suas próprias dependências) |
| Skills de vídeo | [ffmpeg](https://ffmpeg.org/). No macOS, use `brew install ffmpeg-full` para gravar legendas no vídeo, timecode e filtros HDR |
| Cartões de lugar | Node.js ≥ 22.19 (o HyperFrames roda via `npx`) |
| Mapas de rota | Uma GPU com OpenGL 3.3 offscreen (qualquer Mac com Apple Silicon) |
| Geração de música | Apple Silicon ou uma GPU NVIDIA, e cerca de 13 GB de disco para o ACE-Step 1.5 |

Cada skill tem um `scripts/check_setup.py` que diz exatamente o que está faltando. Os skills de vídeo foram ajustados para Apple Silicon com 16 GB de RAM.

## ❓ Perguntas frequentes

**Com quais agentes funciona?** Foi feito e testado com o Claude Code, que editou o vídeo acima. Os skills seguem o formato aberto [Agent Skills](https://github.com/vercel-labs/skills), então o Cursor, o Codex e outros agentes compatíveis também conseguem carregá-los.

**É só para vídeos de trilha?** Não. Serve para qualquer material em que você fala para a câmera ou mostra um lugar: viagens, vlogs, tours. Os mapas GPX e os cartões de lugar são extras opcionais.

**Meu material é enviado para algum lugar?** Não. O trabalho pesado roda localmente. O modelo do seu agente vê transcrições e pequenas folhas de contato, não os seus arquivos de vídeo.

**Preciso de um Mac?** Os skills de vídeo foram ajustados para Apple Silicon. A maioria dos scripts roda em qualquer lugar onde uv e ffmpeg rodem (o CI roda em Linux). Os mapas de rota precisam de OpenGL 3.3, e a geração de música precisa de Apple Silicon ou de uma GPU NVIDIA.

**Posso terminar a edição sozinho?** Pode. Exporte para DaVinci Resolve, Final Cut Pro, Premiere Pro ou CapCut a qualquer momento e continue por lá.

## 💬 Comunidade

- 🎬 **Fez um vídeo com isto?** Compartilhe em [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). Eu adoraria ver.
- ▶️ Mais vídeos no [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Bastidores no [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Contribuições são bem-vindas. Veja o [CONTRIBUTING.md](CONTRIBUTING.md) para conhecer a estrutura do repositório e saber como adicionar um skill.

## 📄 Licença

[MIT](LICENSE) © 2026 Nick Huang. As ferramentas de terceiros mantêm as próprias licenças: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) e outras.

<div align="center">

Se estes skills pouparem uma noite de edição para você, uma ⭐ ajuda outros criadores a encontrá-los.

</div>
