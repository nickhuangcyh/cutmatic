<div align="center">

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · **Português** · [Deutsch](README.de.md) · [Français](README.fr.md) · [Русский](README.ru.md)

# cutmatic

### Você dirige. Seu agente edita.

Transforme uma pasta de material bruto em um vlog pronto.<br>
Diga o que quer mudar e veja a linha do tempo mudar.

<img src="assets/demo/studio-demo.gif" alt="Uma edição real gravada na tela: com uma frase, o agente começa com 534 clipes de uma viagem ao Japão; ouve cada palavra, olha cada cena, propõe um roteiro e o primeiro corte cresce dia a dia na linha do tempo; ao pedir que a neve dure mais, o clipe fica mais longo; ao pedir a música mais baixa, ela abaixa; no fim entram legendas, música e cartões de lugar" width="100%"><br>
<sub>Uma edição real gravada na tela (Studio e chat em chinês), com 534 clipes de uma viagem ao Japão. As esperas foram aceleradas.</sub>

```bash
npx skills add nickhuangcyh/cutmatic
```

**534 clipes → um vídeo de 23 minutos em 4K de cinco dias no Japão.**<br>
Um mais curto, <a href="https://youtu.be/_uz3DvLbr9I">12 minutos a partir de 187 clipes</a>, levou cerca de uma hora:<br>
30 minutos do agente trabalhando, 30 minutos meus dando notas. Na mão: de 6 a 18 horas.

<a href="https://youtu.be/nRNd64X8zws"><img src="assets/demo/watch-the-film.jpg" alt="Assista ao vídeo: o outono vira neve em Hokuriku, Japão" width="480"></a><br>
<sub>▶ <a href="https://youtu.be/nRNd64X8zws">Assista ao vídeo que ele editou</a> (23:11, 4K)</sub>

[![CI](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuangcyh/cutmatic/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-25-8b5cf6)](#-todos-os-25-skills-de-vídeo)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Gemini%20CLI-111827)](#-comece-aqui)

</div>

## 🎛️ O Studio: arraste você mesmo ou é só dizer

<img src="assets/demo/studio.jpg" alt="O Studio: em cima, a imagem e as legendas; embaixo, a linha do tempo com cenas, cartões de lugar, legendas, B-roll, voz e música" width="100%">

Diga *"abra o Studio"* e a montagem abre no Chrome, pronta para tocar. Ele roda só no seu computador, e nada é renderizado até você exportar.

- **Na mão.** Alongue um clipe, divida, apague, mova ou troque o plano, digite por cima de uma legenda, edite um cartão de lugar, abaixe a música. Você vê e ouve na hora.
- **Conversando.** Escolha um clipe e diga ao agente *"deixe este até eu terminar a frase"*. Ele muda a mesma linha do tempo na sua frente, e o desfazer é um só.
- **Exporte uma vez.** Música, mixagem, renderização e controle de qualidade rodam de uma vez, e só o que mudou é refeito. Em um vídeo de 12 minutos, exportar de novo em 1080p depois de mudar um clipe levou menos de 3 minutos. Enquanto isso, você pode continuar editando.

## ⏱️ Antes e depois

O mesmo [vídeo de trilha de 12 minutos](https://youtu.be/_uz3DvLbr9I), editado a partir de 187 clipes em um MacBook Pro M1 Pro.

| Etapa | Na mão | Com o cutmatic |
| --- | --- | --- |
| Assistir ao material | Passar por cada clipe e tomar notas | O agente lê, transcreve e descreve cada cena |
| Corte bruto | Horas na timeline | O agente propõe uma história e um corte. Você dá notas conversando |
| Música e som | Caçar faixas, ajustar os níveis | Faixas encaixadas da sua biblioteca ou geradas, música abaixada sob a fala, −14 LUFS |
| Legendas e cartões de lugar | Digitar e sincronizar cada linha | Criadas a partir dos tempos das palavras. Cartões de lugar e mapas de rota em 3D a partir do seu GPX |
| Cor e exportação | Converter material em log, renderizar, conferir | HLG e D-Log M com tone mapping, render em 4K, QC automático |
| YouTube | Escrever títulos, capítulos, traduções, fazer upload | Rascunhado para o seu OK e depois gravado no seu vídeo em um passo só |
| **Total** | **6–18 horas ao longo de 2–4 dias** | **Cerca de 1 hora, metade dela com o agente trabalhando sozinho** |

## 🚀 Comece aqui

**Nunca usou um agente de programação?** Você não precisa programar. Você digita dois comandos uma vez e depois é só conversar.

**1. Arrume um agente.** Qualquer um destes serve. Todos já fizeram um vídeo completo com o cutmatic, cada um no plano de US$ 20/mês da sua empresa:

| Agente | Plano |
| --- | --- |
| [Claude Code](https://github.com/anthropics/claude-code) | Claude Pro |
| [Codex](https://github.com/openai/codex) | ChatGPT Plus |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Google AI Pro |

**2. Instale o cutmatic.** Abra o Terminal e cole:

```bash
brew install uv ffmpeg-full
npx skills add nickhuangcyh/cutmatic
```

A primeira linha instala as ferramentas de vídeo (é preciso ter o [Homebrew](https://brew.sh)). A segunda adiciona os skills ao seu agente.

**3. Abra o agente na pasta do seu material e diga do que se trata o vídeo.**

```bash
cd ~/Movies/my-hike
claude        # or: codex, gemini
```

> *"Edite esta pasta como um vlog. É uma trilha de um dia; deixe entre 10 e 15 minutos e comece com um teaser curto. O GPX está na pasta."*

O agente lê cada clipe, transcreve o que você falou e olha cada cena. Depois volta com um roteiro da história. Nada é cortado até você dar o OK.

<details>
<summary>Outras formas de instalar</summary>

**Como plugin do Claude Code:**

```text
/plugin marketplace add nickhuangcyh/cutmatic
/plugin install media-skills@cutmatic
```

**Mais opções do `npx skills`:**

```bash
npx skills add nickhuangcyh/cutmatic --list                  # see every skill, install nothing
npx skills add nickhuangcyh/cutmatic --skill vlog-director   # install one skill
npx skills add nickhuangcyh/cutmatic -a claude-code -g       # install globally for one agent
```

</details>

## 🥾 Por que eu criei isto

Eu faço trilhas e filmo o percurso inteiro com uma câmera de bolso. Filmar uma trilha leva um dia. Editar me levava de 2 a 4 dias de noites livres, então o material só se acumulava.

Eu não queria um app que fizesse o vídeo *por* mim, do jeito dele. Queria um editor que eu pudesse dirigir: alguém que assiste a tudo, faz o primeiro corte e recebe notas como uma pessoa receberia. Então eu montei um com Agent Skills. [Este vídeo de trilha de 12 minutos](https://youtu.be/_uz3DvLbr9I) é um dos resultados. Dei todas as notas em chinês, falando normalmente, e nunca abri um programa de edição.

## 🎬 Como funciona

Funciona como um assistente de edição. O agente faz o trabalho. Você decide em quatro portões.

1. **O agente assiste a tudo.** Ele lê cada clipe (duração, rotação, GPS, Rec.709 / HLG / D-Log M), encontra os cortes, dá nota para nitidez e tremor, transcreve cada palavra com tempo marcado e descreve cada cena.
2. **Portão 1 · Roteiro.** Você recebe a história: cenas, teaser, plano de música e se o corte segue a sua fala ou as imagens. Mude o que quiser antes de qualquer corte.
   > *"Coloque de volta os banheiros, a máquina de venda automática e a bifurcação do lago ecológico."*
3. **Portão 2 · Corte bruto.** Uma primeira versão com todas as cenas e planos numerados, para você apontar qualquer coisa. Toque na hora no Studio ou assista a uma renderização rápida. Dê notas e repita até ficar bom. O vídeo de trilha levou 7 rodadas.
   > *"c002: uma pessoa passando tosse atrás da poça dos búfalos. Use o trecho sem a tosse."*<br>
   > *"O c096 está baixo demais, e o 'aqui, abrigados da chuva' fica cortado. Deixe inteiro."*
4. **Portão 3 · Legendas.** Clique em uma legenda no Studio ou edite o `review.md`, uma linha por legenda. Corrija qualquer palavra, como um nome de lugar que o Whisper não tinha como saber. Suas correções ficam ligadas à palavra falada, então sobrevivem a um novo corte.
5. **Portão 4 · Versão final.** O vídeo inteiro com música, mixagem, cartões de lugar e legendas, no Studio ou como prévia em 1080p.
   > *"A música de fundo está um pouco alta."*
6. **Pronto.** O agente renderiza a versão final em 4K e confere (loudness, picos, quadros pretos ou congelados, velocidade de leitura das legendas). Ele pode exportar a edição para o seu programa de edição e publicar no YouTube quando você mandar.

As notas acima são reais, traduzidas da sessão em que o vídeo de trilha foi feito.

## ✨ O que você ganha

- **Notas conversando, quantas rodadas forem precisas.** Não é geração com um clique. Você diz o que está errado com as suas palavras, e o próximo corte corrige. Os cortes caem entre as palavras. Vícios de linguagem, gagueiras e takes repetidos saem (o último take fica). O B-roll cobre a fala, e um teaser abre o vídeo.
- **Seu vídeo, seu programa.** Exporte a qualquer momento um projeto com precisão de quadro, com stems separados, para DaVinci Resolve, Final Cut Pro, Premiere Pro ou CapCut. Termine por lá, se preferir.
- **No seu computador, sem assinatura extra.** Sem créditos, sem marca d'água, sem upload. O trabalho pesado roda localmente.
- **O fluxo inteiro, do material bruto ao próximo vídeo.**
  - *Legendas para todo público:* legendas SRT de uma linha criadas a partir dos tempos originais das palavras, traduzidas com tamanho de linha e velocidade de leitura ajustados para cada idioma.
  - *Música que combina:* faixas da sua própria biblioteca, escolhidas por andamento, seções e finais de verdade. Ou instrumentais gerados no seu Mac com ACE-Step 1.5, sem precisar dar crédito.
  - *Som que se sustenta:* limpeza leve da voz, música abaixada 18 dB sob a fala, −14 LUFS para o YouTube, medido em cada render.
  - *Mapas e cartões de lugar a partir do seu GPX:* animações de rota em terreno 3D para cada trecho e cartões de lugar com a altitude e a distância reais.
  - *Publicação em um passo:* títulos, descrições, capítulos, miniaturas e legendas em todos os idiomas que você escolher, gravados no seu vídeo do YouTube pela YouTube Data API depois que você aprovar.
  - *Aprenda para o próximo:* retenção, tempo de exibição e público do YouTube Analytics, ligados à cena, ao clipe e às falas exatas em que os espectadores saíram, com sugestões para o seu próximo vídeo.

| | |
| :---: | :---: |
| <img src="assets/demo/describe-sheet.jpg" alt="Folha de contato com cenas descritas pelo agente" width="100%"> | <img src="assets/demo/roughcut.jpg" alt="Quadro do corte bruto com cena, plano e timecode gravados" width="100%"> |
| O agente olha cada cena | Corte bruto: aponte qualquer plano pelo número |
| <img src="assets/demo/route-map.jpg" alt="Animação de rota em terreno 3D feita a partir de uma trilha GPX" width="100%"> | <img src="assets/demo/place-card.jpg" alt="Cartão de lugar com o nome e a altitude de um mirante na montanha" width="100%"> |
| Mapa de rota em 3D a partir do seu GPX<br><sub>Line © OpenStreetMap contributors</sub> | Cartão de lugar com a altitude real |

**Um vídeo, uma miniatura em cada idioma.** `video-localize` traduz o texto da miniatura e `video-thumbnail` o desenha, então cada espectador vê o título no próprio idioma.

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/zh-TW.jpg" alt="繁體中文" width="100%"> | <img src="assets/demo/localized-thumbnails/en.jpg" alt="English" width="100%"> | <img src="assets/demo/localized-thumbnails/ja.jpg" alt="日本語" width="100%"> |
| 繁體中文 | English | 日本語 |

<details>
<summary>Mais 6 idiomas</summary>

| | | |
| :---: | :---: | :---: |
| <img src="assets/demo/localized-thumbnails/ko.jpg" alt="한국어" width="100%"> | <img src="assets/demo/localized-thumbnails/zh-CN.jpg" alt="简体中文" width="100%"> | <img src="assets/demo/localized-thumbnails/es.jpg" alt="Español" width="100%"> |
| 한국어 | 简体中文 | Español |
| <img src="assets/demo/localized-thumbnails/id.jpg" alt="Bahasa Indonesia" width="100%"> | <img src="assets/demo/localized-thumbnails/th.jpg" alt="ไทย" width="100%"> | <img src="assets/demo/localized-thumbnails/vi.jpg" alt="Tiếng Việt" width="100%"> |
| Bahasa Indonesia | ไทย | Tiếng Việt |

</details>

## 🆚 O que ele tem de diferente

| | Apps de edição automática com um clique | Editores baseados em transcrição | cutmatic |
| --- | --- | --- | --- |
| Quem decide o corte | O app, a partir de um modelo | Você, linha por linha no texto | O agente propõe, você aprova em quatro portões |
| Como você muda | Gera de novo, ou corrige na mão | Edita o texto e depois ajusta a timeline | É só dizer: *"O c096 fica cortado. Deixe inteiro."* Ou arraste você mesmo no Studio |
| Para onde vai o seu material | Muitas vezes para a nuvem | Depende do app | Fica no seu computador |
| Quanto custa | Assinatura ou créditos | Assinatura | O plano de IA que você talvez já tenha. As ferramentas são gratuitas |
| Terminar em outro lugar | Muitas vezes preso no app | Depende do app | Resolve, Final Cut, Premiere ou CapCut, com stems |

## 🔒 Local e gratuito em primeiro lugar

A transcrição (Whisper no Apple Silicon), a geração de música (ACE-Step 1.5, MIT), o ffmpeg, o OpenCV e o librosa rodam no seu computador. Sem assinatura, sem créditos e sem marca d'água. Seus arquivos de vídeo são processados localmente. O modelo do seu agente vê transcrições e pequenas folhas de contato, nunca os arquivos de vídeo. Os serviços na nuvem (transcrição pelo Groq ou pela OpenAI, a API do YouTube) são opcionais.

## 📚 Todos os 25 skills de vídeo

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
| Criar | [`vlog-director`](skills/media/vlog-director) | O editor: roteiro, timeline com precisão de quadro (cortes entre palavras, sem vícios de linguagem, B-roll sobre a fala, teaser), notas até travar a imagem e os quatro portões; lista as falas que ficaram de fora |
| | [`video-captions`](skills/media/video-captions) | Legendas de uma linha a partir do corte travado, quebras de linha nos limites das palavras e suas correções mantidas entre novos cortes; SRT |
| | [`music-generate`](skills/media/music-generate) | Gera música instrumental localmente com ACE-Step 1.5 (MIT) quando a biblioteca não tem nada que sirva; sem precisar dar crédito |
| | [`audio-master`](skills/media/audio-master) | Limpeza leve da voz, música abaixada 18 dB sob a fala, som ambiente baixo e loudness do YouTube de −14 LUFS |
| | [`video-motion-graphics`](skills/media/video-motion-graphics) | Cartões de lugar animados (nome mais altitude ou distância a partir do GPX), renderizados com transparência via HyperFrames; avisa quando um cartão cobriria um rosto |
| | [`video-route-map`](skills/media/video-route-map) | Animações de rota em terreno 3D a partir de um GPX, uma por trecho mais uma visão geral, com contador ao vivo de distância e altitude; pode suavizar antes um GPX com ruído |
| | [`video-redact`](skills/media/video-redact) | Pixeliza rostos (e caixas que você desenhar para placas ou crachás) nos clipes escolhidos; acompanha os rostos, mostra antes uma folha de revisão e o resto do fluxo usa a cópia pixelizada |
| | [`video-studio`](skills/media/video-studio) | Reproduz a montagem no navegador na hora, sem renderizar, e deixa você mudá-la ali: arraste clipes, corrija legendas, abaixe a música, troque planos. Seu agente edita a mesma linha do tempo, com um desfazer em comum; você exporta uma vez só, quando estiver bom. Roda só no seu computador (Chrome) |
| Entregar | [`video-render`](skills/media/video-render) | Corte bruto, prévia em 1080p ou versão final em resolução total; renderiza de novo só os segmentos que mudaram |
| | [`video-qc`](skills/media/video-qc) | Aceite técnico: loudness, true peak, clipping, quadros pretos ou congelados, duração, tamanho e velocidade de leitura das legendas; não altera nada; também cria folhas de contato de qualquer trecho do vídeo |
| | [`video-export-otio`](skills/media/video-export-otio) | `.otio` para DaVinci Resolve, `.fcpxml` para Final Cut Pro, `.xml` para Premiere Pro, com stems, J/L cuts, marcadores e SRT |
| | [`video-export-capcut`](skills/media/video-export-capcut) | *Experimental:* grava um novo rascunho do CapCut para desktop e nunca mexe nos seus próprios rascunhos |
| Publicar | [`youtube-metadata`](skills/media/youtube-metadata) | Títulos candidatos, descrição com capítulos e créditos, tags, categoria e configurações a partir do vídeo pronto; confere os limites do YouTube e espera seu OK |
| | [`video-thumbnail`](skills/media/video-thumbnail) | 1–3 miniaturas a partir dos melhores quadros reais do vídeo, com texto grande que complementa o título e legibilidade conferida no tamanho de celular e de barra lateral; mostra seus quadros mais nítidos para você escolher o rosto |
| | [`video-localize`](skills/media/video-localize) | Sugere idiomas pelo vídeo e pelo seu público, depois traduz legendas, títulos, descrições e texto da miniatura |
| | [`video-shorts`](skills/media/video-shorts) | Dirige 2–3 Shorts / Reels verticais a partir do filme pronto: um gancho cada, imagem enquadrada em 4:3 ou 16:9, título e legendas gravados, uma frase final que leva ao vídeo completo, capas e uma versão para o Instagram |
| | [`youtube-publish`](skills/media/youtube-publish) | Grava no seu vídeo do YouTube os metadados aprovados, os idiomas, a miniatura, as legendas e a playlist; antes mostra cada chamada à API e sua cota; também atualiza e agenda seus Shorts |
| | [`youtube-analytics`](skills/media/youtube-analytics) | Liga cada queda na retenção de público à cena, ao clipe e às falas; guarda lições para o próximo vídeo |
| | [`vlog-retro`](skills/media/vlog-retro) | Revisa a sessão de edição (suas correções, erros, passos feitos à mão) e guarda as lições: configurações do canal e da série para o próximo episódio, melhorias nas skills |

</details>

## 🛠️ Requisitos

| Necessário para | O que instalar |
| --- | --- |
| Conversar com o editor | Um agente: Claude Code, Codex ou Gemini CLI, no plano de US$ 20/mês ou superior |
| Todo skill com scripts | [uv](https://docs.astral.sh/uv/) (os scripts seguem a PEP 723 e trazem suas próprias dependências) |
| Skills de vídeo | [ffmpeg](https://ffmpeg.org/). No macOS, use `brew install ffmpeg-full` para gravar legendas no vídeo, timecode e filtros HDR |
| Cartões de lugar | Node.js ≥ 22.19 (o HyperFrames roda via `npx`) |
| O Studio | [Google Chrome](https://www.google.com/chrome/) |
| Mapas de rota | Uma GPU com OpenGL 3.3 offscreen (qualquer Mac com Apple Silicon) |
| Geração de música | Apple Silicon ou uma GPU NVIDIA, e cerca de 13 GB de disco para o ACE-Step 1.5 |

Cada skill tem um `scripts/check_setup.py` que diz exatamente o que está faltando. Os skills de vídeo foram ajustados para Apple Silicon com 16 GB de RAM.

## ❓ Perguntas frequentes

**Preciso saber programar?** Não. Você cola dois comandos uma vez para instalar. Depois disso, é só conversar com o agente normalmente, no seu próprio idioma.

**Quanto custa?** O plano de US$ 20/mês do agente que você usa (Claude Pro, ChatGPT Plus ou Google AI Pro), que você talvez já tenha. Todo o resto é gratuito e roda no seu computador.

**Quanto tempo leva?** O [vídeo de trilha de 12 minutos](https://youtu.be/_uz3DvLbr9I) levou cerca de uma hora em um MacBook Pro M1 Pro: 30 minutos do agente trabalhando e 30 minutos meus revisando e dando notas. Na mão, levava de 6 a 18 horas, ao longo de 2 a 4 dias.

**Com quais agentes funciona?** O Claude Code, o Codex e o Gemini CLI já fizeram, cada um, um vídeo completo com ele. Os skills seguem o formato aberto [Agent Skills](https://github.com/vercel-labs/skills), então outros agentes compatíveis também podem funcionar.

**É só para vídeos de trilha?** Não. Serve para qualquer material em que você fala para a câmera ou mostra um lugar: viagens, vlogs, tours. Os mapas GPX e os cartões de lugar são extras opcionais.

**Meu material é enviado para algum lugar?** Não. O trabalho pesado roda localmente. O modelo do seu agente vê transcrições e pequenas folhas de contato, não os seus arquivos de vídeo.

**Preciso de um Mac?** Os skills de vídeo foram ajustados para Apple Silicon. A maioria dos scripts roda em qualquer lugar onde uv e ffmpeg rodem (o CI roda em Linux). Os mapas de rota precisam de OpenGL 3.3, e a geração de música precisa de Apple Silicon ou de uma GPU NVIDIA.

**Posso terminar a edição sozinho?** Pode. Arraste, apare e corrija legendas no Studio, ou exporte para DaVinci Resolve, Final Cut Pro, Premiere Pro ou CapCut a qualquer momento e continue por lá.

## 💬 Comunidade

- 🎬 **Fez um vídeo com isto?** Compartilhe em [Discussions](https://github.com/nickhuangcyh/cutmatic/discussions). Eu adoraria ver.
- ▶️ Mais vídeos no [YouTube @nickhuangcyh](https://www.youtube.com/@nickhuangcyh)
- 🧵 Bastidores no [Threads @nickhuangcyh](https://www.threads.com/@nickhuangcyh)

Contribuições são bem-vindas. Veja o [CONTRIBUTING.md](CONTRIBUTING.md) para conhecer a estrutura do repositório e saber como adicionar um skill.

<sub>Procurando meus outros skills, como o analisador de recompras de ações e o coach de posts para o Threads? Eles estão em [nickhuangcyh/skills](https://github.com/nickhuangcyh/skills).</sub>

## 📄 Licença

[MIT](LICENSE) © 2026 Nick Huang. As ferramentas de terceiros mantêm as próprias licenças: ffmpeg, Whisper, ACE-Step 1.5 (MIT), HyperFrames (Apache-2.0) e outras.

<div align="center">

Se o cutmatic poupar uma noite de edição para você, uma ⭐ ajuda outros criadores a encontrá-lo.

</div>
