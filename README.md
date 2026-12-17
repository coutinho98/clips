# Fala Tu — cortes automáticos de lives

![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-WebSocket-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_19-Vite_+_Tailwind_v4-61DAFB?logo=react&logoColor=black)
![Ollama](https://img.shields.io/badge/IA_local-Ollama_·_Qwen_3.5-000000)
![Tests](https://img.shields.io/badge/tests-80_passing-2ea44f)

Transforma lives e podcasts longos em **cortes verticais (9:16) prontos para Shorts, Reels e TikTok**. Cole o link: o sistema baixa, transcreve, lê a live inteira com IA local, escolhe os melhores momentos com início e fim no lugar certo, enquadra quem está falando e queima legendas animadas. Tudo roda na sua máquina, sem custo de API.

> Medido numa live de 151 min (RTX 3060 12 GB): **~13 min do link aos 10 cortes renderizados**, sem contar o download.

---

## Sumário

- [Destaques](#destaques)
- [Como funciona](#como-funciona)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Uso](#uso)
- [Detecção de cortes](#detecção-de-cortes)
- [Postagem automática](#postagem-automática)
- [Configuração](#configuração)
- [Desenvolvimento](#desenvolvimento)
- [Solução de problemas](#solução-de-problemas)
- [Estrutura do projeto](#estrutura-do-projeto)

## Destaques

- **Lê a live inteira.** Janelas de ~60 s a cada 30 s cobrem 100% da transcrição; nenhum trecho fica de fora por falta de palavra-chave.
- **A IA escolhe início e fim.** O modelo recebe as frases numeradas e aponta onde o assunto começa e onde está o desfecho. Cortes de 15 a 90 s, sem cortar frase ao meio nem perder a punchline.
- **IA 100% local.** Ollama + Qwen 3.5 9B na GPU. A detecção depende só do Ollama: sem ele, o processamento não começa.
- **Transcrição rápida em português.** Parakeet TDT 0.6B ajustado para PT, com timestamp por palavra (~2 min para 2,5 h de áudio).
- **Enquadramento inteligente.** YOLOv8 + diarização por áudio seguem quem está falando no crop vertical.
- **Legendas animadas.** Karaokê, neon, pop, slide, box, sombra, máquina de escrever e arco-íris, com fontes próprias.
- **Editor web.** Inspetor, timeline com filmstrip/legendas/áudio, re-render, presets, tema claro e escuro, paleta de comandos.
- **Retoma de onde parou.** Download, áudio e transcrição ficam em cache por job.
- **Postagem agendada.** Fila + cron para YouTube Shorts e TikTok.

## Como funciona

```mermaid
flowchart LR
    A[Link da live] --> B[Download<br/>yt-dlp]
    B --> C[Áudio<br/>ffmpeg]
    C --> D[Transcrição<br/>Parakeet PT]
    D --> E[Leitura da live<br/>janelas de 60 s]
    E --> F[Pré-avaliação<br/>nota por trecho]
    F --> G[Avaliação com contexto<br/>IA escolhe início e fim]
    G --> H[Refino<br/>frases + respiro de reação]
    H --> I[Enquadramento<br/>YOLO + diarização]
    I --> J[Render<br/>legenda + NVENC]
    J --> K[Editor web / fila de postagem]
```

| Etapa | Tecnologia | Tempo típico* |
|---|---|---|
| Transcrição | Parakeet TDT 0.6B PT (NeMo) | ~2 min |
| Leitura e pré-avaliação | Ollama · Qwen 3.5 9B | ~2 min |
| Escolha dos cortes | Ollama · Qwen 3.5 9B | ~1 min |
| Render por corte | YOLOv8, libass, NVDEC + NVENC | ~50 s |

\* live de 151 min, RTX 3060 12 GB, i5-9600KF, 8 GB RAM.

## Requisitos

| | Mínimo | Recomendado |
|---|---|---|
| GPU | NVIDIA com 8 GB VRAM | 12 GB VRAM (Qwen 3.5 9B cabe inteiro) |
| RAM | 8 GB (fechando navegador durante o processamento) | 16 GB |
| Disco | 20 GB livres | 50 GB+ (cada live baixada tem 1–3 GB) |
| Software | Python 3.12, Node 20+, ffmpeg com NVENC/NVDEC | Node 22 |

Sem GPU NVIDIA o pipeline funciona, mas a transcrição, a IA e o render ficam várias vezes mais lentos.

## Instalação

```bash
# 1. Dependências Python
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. ffmpeg (Ubuntu/Debian)
sudo apt install ffmpeg

# 3. Front-end
cd web && npm install && cd ..

# 4. Configuração
cp .env.example .env
```

### IA local (Ollama)

O projeto traz um Ollama próprio em `ollama/`, com os modelos guardados dentro do projeto.

```bash
# Baixar o modelo (uma vez, ~6,6 GB)
OLLAMA_MODELS="$PWD/ollama/models" ./ollama/bin/ollama pull qwen3.5:9b

# Subir o servidor como serviço do usuário (isolado do terminal)
systemd-run --user --unit=ollama-falatu \
  -E OLLAMA_MODELS="$PWD/ollama/models" -E OLLAMA_CONTEXT_LENGTH=8192 \
  -E OLLAMA_NUM_PARALLEL=1 -E OLLAMA_MAX_LOADED_MODELS=1 \
  "$PWD/ollama/bin/ollama" serve

# Conferir
curl -s localhost:11434/api/tags
```

Rodar o Ollama como serviço separado é intencional: com pouca RAM, se o sistema precisar matar um processo, ele mata só o Ollama, e não o terminal inteiro. Para parar: `systemctl --user stop ollama-falatu`.

A detecção de cortes usa só o Ollama. Se ele estiver fora do ar, o processamento avisa antes de baixar ou transcrever. Se ele cair no meio (ex.: falta de RAM), cada chamada espera e tenta de novo até 4 vezes; se não voltar, a detecção para com erro em vez de entregar cortes pela metade. Suba o serviço com `-p Restart=on-failure` para ele voltar sozinho.

## Uso

### Interface web (recomendado)

```bash
# Terminal 1: API em http://127.0.0.1:8000
python -m api.main

# Terminal 2: front em http://localhost:3000
cd web && npm run dev
```

Na aba **Importar**, cole o link, escolha o foco (viral, drama, storytelling, emocional ou dica) e acompanhe cada etapa ao vivo. Os cortes aparecem na aba **Cortes**, onde dá para abrir o editor, ajustar legenda e enquadramento e re-renderizar.

### Linha de comando

```bash
# Cortes de uma live
python live_clipper.py --url "https://www.youtube.com/watch?v=VIDEO_ID" -n 10 --legendas

# Vídeo local, legenda karaokê
python live_clipper.py --video live.mp4 --legendas --estilo-legendas karaoke

# Várias lives (uma URL por linha)
python live_clipper.py --batch urls.txt -n 8
```

<details>
<summary>Todas as opções do <code>live_clipper.py</code></summary>

| Flag | Padrão | Descrição |
|---|---|---|
| `--url` | — | URL da live (YouTube, Twitch etc.) |
| `--video` | — | Vídeo local |
| `--batch` | — | Arquivo `.txt` com uma URL por linha |
| `-n`, `--max-cortes` | `12` | Número máximo de cortes |
| `--tag` | — | Foco: `engraçado`, `drama`, `reflexão`, `dica`, `polêmica`, `storytelling`, `emocional` ou `viral` |
| `--transcricao` | `local` | `local` (Whisper) ou `api` (OpenAI) |
| `--modelo-whisper` | `base` | `tiny`, `base`, `small`, `medium`, `large` |
| `--legendas` | desligado | Queimar legendas |
| `--estilo-legendas` | `neon` | `neon`, `karaoke`, `box`, `sombra` |
| `--sem-crop` | desligado | Manter 16:9 |
| `--zoom-dinamico` | desligado | Zoom suave acompanhando o falante |
| `--fade` | `0.0` | Fade de entrada/saída (s) |
| `--bg-music` / `--bg-music-volume` | — / `0.15` | Música de fundo |
| `--preview` | desligado | Só miniaturas, sem render |
| `--upload` | desligado | Enviar para o Instagram |
| `--no-cache` | desligado | Ignorar o cache de etapas |

A interface web usa Parakeet; a CLI usa Whisper por padrão.
</details>

## Detecção de cortes

O detector (`modules/highlights_detector.py`) usa só o Ollama, em quatro passos:

1. **Cobertura total.** A transcrição vira janelas de ~60 s a cada 30 s, alinhadas às frases. Janelas com pico de voz (risada, grito) ganham a marca `[VOZ ALTA]`, que o Ollama lê.
2. **Triagem em lote.** O Ollama dá uma nota de 1 a 10 para cada janela, 10 por chamada. Sem tag, a nota é de potencial viral; com tag, é "o quanto este trecho tem um momento [tag]", e trechos abaixo de 4 nem seguem adiante. Janela sem nota não entra.
3. **Escolha do clipe.** As melhores janelas vão para o Ollama com 45 s antes e 30 s depois, em linhas numeradas `[n | +Ts]`. Ele devolve nota, título, gancho e `inicio_id`/`fim_id`. Com tag, recebe também as regras de corte e a duração ideal daquela tag (`PERFIS_FOCO`).
4. **Juiz às cegas.** O clipe escolhido vai, sozinho, para outra chamada que **não sabe qual tag procuramos** e dá uma nota de 0 a 10 para cada tipo. Com tag, o clipe só entra se a tag tiver nota 5 ou mais e nenhuma outra passar dela por mais de 3 pontos. As tags do corte saem dessas notas (até 2), e `viral` só entra com score 8 ou mais. A ordem final é a média entre o score viral e a nota da tag.

Depois disso, o refinador (`modules/cut_refiner.py`) respeita os limites escolhidos pela IA e só acrescenta até 1,2 s de respiro para a reação, sem invadir a próxima fala. Se nenhum lote da IA responder, a detecção aborta com erro; não há fallback por heurística.

### Avaliar mudanças na detecção

`scripts/avaliar_deteccao.py` compara a detecção atual com o que você já aprovou: cortes que ainda existem em `output/` contam como **mantidos**; os que você apagou, como **apagados**. Usa a transcrição em cache, então cada rodada leva minutos.

```bash
python scripts/avaliar_deteccao.py --listar                         # lives com referência
python scripts/avaliar_deteccao.py --live VIDEO_ID --max-cortes 10  # detecção completa
python scripts/avaliar_deteccao.py --live VIDEO_ID --so-leitura     # só a etapa de leitura
```

Os relatórios ficam em `temp/avaliacoes/`.

## Postagem automática

Vídeos colocados em `fila/` são postados por um job do cron: **um por plataforma em cada horário**. Cada plataforma é controlada de forma independente, e o vídeo só sai da fila quando todas terminam.

```
fila/
├── meu_corte.mp4
├── meu_corte.json      # opcional: {"titulo": "...", "descricao": "...", "tags": [...]}
├── postados/           # concluídos
└── falhados/           # excederam POSTAR_MAX_RETRY
```

**1. Conectar as contas (uma vez)**

- **YouTube Shorts:** no Google Cloud, ative a *YouTube Data API v3*, crie um OAuth client do tipo *Desktop app*, salve o JSON em `secrets/client_secret.json` e rode `python postar.py --auth-youtube`.
- **TikTok:** crie um app com a *Content Posting API* em developers.tiktok.com, preencha `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` e `TIKTOK_REDIRECT_URI` no `.env` e rode `python postar.py --auth-tiktok`.

Os tokens ficam em `secrets/` (fora do git) e são renovados automaticamente.

> **Limites das plataformas:** projetos de API do YouTube não verificados e apps do TikTok não auditados só publicam vídeos **privados**. Para publicar como público, peça a verificação ou auditoria em cada plataforma.

**2. Testar e agendar**

```bash
python postar.py --dry-run   # simula, não posta nem move arquivos
python postar.py --um        # posta o próximo vídeo de cada plataforma
./instalar_cron.sh           # instala os horários (idempotente)
tail -f logs/cron.log
```

Horários padrão: YouTube às 15h–18h nos dias úteis e às 9h–11h no fim de semana; TikTok com três horários por dia, variando por dia da semana (veja `instalar_cron.sh`). O computador precisa estar ligado nesses horários.

## Configuração

Todas as opções ficam no `.env` (modelo em `.env.example`). As principais:

| Variável | Padrão | Para que serve |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | Servidor do Ollama |
| `OLLAMA_MODEL` | `qwen3.5:9b` | Modelo da detecção |
| `OLLAMA_NUM_CTX` | `8192` | Janela de contexto (evita prompt cortado) |
| `DETECCAO_JANELA_SEG` / `DETECCAO_PASSO_SEG` | `60` / `30` | Tamanho e passo das janelas de leitura |
| `DETECCAO_DURACAO_MAX` | `90` | Duração máxima de um corte escolhido pela IA |
| `LIVE_CLIPPER_DURACAO_MIN` / `_MAX` | `25` / `45` | Limites do refinador para cortes sem limites da IA |
| `RESOLUCAO` | `1080x1920` | Resolução de saída |
| `API_HOST` / `API_PORT` | `127.0.0.1` / `8000` | Endereço da API |
| `POSTAR_PLATAFORMAS` | `youtube,tiktok` | Plataformas da fila |
| `DESATIVAR_DECODE_GPU` | — | `1` força a decodificação do vídeo na CPU |

## Desenvolvimento

```bash
pytest                  # 66 testes: detecção, refino de cortes, parsing da IA
cd web && npm run lint  # lint do front
cd web && npm run build # build de produção (servido pela API)
```

Manutenção:

```bash
python limpar_temp.py                    # simula a limpeza de temp/
python limpar_temp.py --dias 3 --apagar  # apaga lives antigas (mantém cache e metadados)
pip install -U "yt-dlp[default]"         # quando o YouTube começar a dar erro 403
```

> **Segurança:** a API não tem autenticação e por padrão escuta só em `127.0.0.1`. Expor com `API_HOST=0.0.0.0` dá a qualquer pessoa da rede acesso para processar e baixar vídeos. `.env` e `secrets/` ficam fora do git.

## Solução de problemas

| Sintoma | Causa provável | Solução |
|---|---|---|
| `HTTP Error 403` no download | yt-dlp desatualizado | `pip install -U "yt-dlp[default]"` (o download usa o Node como runtime JS) |
| Terminal fecha sozinho durante a IA | Falta de RAM (OOM killer) | Rode o Ollama via `systemd-run` (acima) e feche o navegador |
| Lotes da IA estourando o tempo (300 s) | Modelo dividido entre GPU e CPU | Confira com `curl localhost:11434/api/ps`; o modelo precisa estar 100% na VRAM |
| IA devolve resposta vazia | Modelo com "raciocínio" ligado | Já tratado (`think: false`); use Ollama ≥ 0.40 |
| `requires a newer version of Ollama` | Binário antigo em `ollama/` | Atualize `ollama/bin` e `ollama/lib` com a versão oficial |

## Estrutura do projeto

```
├── api/                        # FastAPI + WebSocket: processamento, cortes, re-render, config
├── web/                        # React 19 + Vite + Tailwind v4 (editor, timeline, cortes)
├── modules/
│   ├── live_downloader.py      # Download (yt-dlp + runtime JS)
│   ├── transcriber.py          # Orquestra a transcrição (Parakeet / Whisper / OpenAI)
│   ├── parakeet_transcriber.py # Parakeet TDT PT na GPU
│   ├── audio_analyzer.py       # Picos de energia do áudio
│   ├── highlights_detector.py  # Leitura da live e escolha dos cortes com IA
│   ├── cut_refiner.py          # Ajuste dos limites às frases
│   ├── smart_framer.py         # Enquadramento 9:16 (YOLOv8 + falante)
│   ├── speaker_diarizer.py     # Quem fala quando (MFCC)
│   ├── subtitle_generator.py   # Legendas ASS + render final e prévia
│   ├── gpu_decode.py           # Decodificação NVDEC com fallback para CPU
│   ├── clip_extractor.py       # Extração dos cortes
│   ├── cache.py                # Cache e retomada por etapa
│   └── *_uploader.py           # YouTube, TikTok, Instagram
├── scripts/                    # Avaliação da detecção e demos
├── tests/                      # pytest
├── live_clipper.py             # CLI dos cortes
├── postar.py                   # Job de postagem (fila → plataformas)
├── instalar_cron.sh            # Horários de postagem
├── limpar_temp.py              # Limpeza de temp/
├── main.py, batch.py           # Gerador de vídeos faceless (roteiro + TTS + imagens)
├── ollama/                     # Ollama local (binário + modelos)
├── output/                     # Cortes renderizados
├── fila/                       # Fila de postagem
└── temp/                       # Lives baixadas, cache de transcrição, metadados dos cortes
```

<details>
<summary>Gerador de vídeos faceless (módulo legado)</summary>

Além dos cortes, o projeto mantém um gerador de vídeos "dark" do zero: roteiro com OpenAI, narração com edge-tts, imagens do Pexels e montagem com MoviePy.

```bash
python main.py          # 1 vídeo
python batch.py -n 5    # vários
```

Precisa de `OPENAI_API_KEY` e, opcionalmente, `PEXELS_API_KEY`.
</details>
