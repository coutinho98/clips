# Product

<!-- impeccable:product-schema 1 -->

> Inferido do código e da conversa em 2026-12-15; o dono pediu para seguir sem entrevista. Itens marcados *(inferido)* ainda não foram confirmados.

## Platform

web

## Users

O próprio dono do projeto, operando um canal de cortes ("dark"/faceless): cola o link de uma live ou podcast brasileiro, deixa a IA achar os melhores momentos e revisa/ajusta os cortes verticais antes de postar no YouTube Shorts e TikTok. Uso em sessões longas, no computador de casa *(inferido)*.

## Product Purpose

"Fala Tu" transforma lives longas em cortes verticais (9:16) prontos para postar: baixa, transcreve (Parakeet/Whisper), detecta momentos com IA local (Ollama) + heurísticas, corta, enquadra o falante (YOLO) e queima legendas animadas. Sucesso = cortes bons com o mínimo de retrabalho manual.

## Positioning

Pipeline local e gratuito (IA rodando na máquina), afinado para fala informal em PT-BR, com editor de legenda ao vivo sobre o corte real.

## Operating Context

- Interface web local (`api/` FastAPI + WebSocket, `web/` React/Vite), acessada em localhost.
- Fluxo: Importar (URL, upload ou vídeo no servidor; categoria opcional) → acompanhar pipeline (download, transcrição, detecção, cortes, render) → Cortes (agrupados por live, tags, busca, ordenação, download) → Editor (estilo/fonte/tamanho/posição/cores da legenda, crop, re-render).
- Postagem automática acontece fora da UI (cron + `postar.py`).

## Capabilities and Constraints

- Cortes de 25–45 s, verticais; metadados por corte em `temp/*_meta.json`.
- 8 estilos de legenda (karaoke, neon, pop, slide, typewriter, rainbow, box, sombra) e 13 fontes de legenda; essas fontes são conteúdo do vídeo, não da interface.
- Tags de corte: engraçado, drama, reflexão, dica, polêmica, storytelling, emocional, viral.
- API sem autenticação, só localhost.

## Brand Commitments

- Nome: **Fala Tu**. Frase: "clips que falam por si".
- Referência visual pedida pelo dono: linguagem de app de edição nativo de Mac, como mtioon.com (sem copiar marca, nome, logo ou textos).

## Evidence on Hand

Cortes reais em `output/` com miniaturas geradas pela API. Não há métricas de views, depoimentos ou números de uso; não inventar.

## Product Principles

1. O corte é o protagonista: mostrar o vídeo vertical real em toda superfície possível.
2. Ferramenta de trabalho: rapidez e clareza vencem enfeite; atalhos de teclado continuam valendo.
3. Estado sempre visível: o usuário sabe o que o pipeline está fazendo sem procurar.
