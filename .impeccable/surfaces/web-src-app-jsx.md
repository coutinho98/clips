---
version: 1
slug: "web-src-app-jsx"
primary_target: "web/src/App.jsx"
related_targets: ["web/src/components"]
---

# Surface: app shell (Importar, Cortes, Editor)

Scope: the whole local web app (`web/src`). Mode: **Operate**. Build path: code-led (Operate surface).
Audience/job: one creator turning long PT-BR lives into 9:16 shorts; imports, watches the pipeline, triages cuts, fine-tunes captions, re-renders. Long evening sessions.
Constraints: keep every API call, WebSocket flow, shortcut (1/2/3, B, Ctrl+K, Ctrl+/, Esc), preset, tag and undo/redo behavior. Subtitle fonts stay as video content.

## Direction contract

THESIS: A native pro-app editing window for vertical clips, where the 9:16 cut itself is always the largest object on screen. Refuses the category default of a dark SaaS dashboard with a tiny-mono sidebar, purple accent and stacked bordered panels.

OWN-WORLD: Apple-system graphite grays (#1c1c1e window, #242427 surface, #2e2e31/#3a3a3e raised), ink by opacity (100/64/50%), 0.5px hairlines in white 8–14%, frosted toolbar and floating transport (blur 20px, saturate 1.8, top-edge highlight), pill controls, 14–18px panel radii, soft offset shadows. One warm coral accent (#ff6a4d family) only for primary action, selection, playhead and caption blocks. Inter for UI; Archivo wide/black for wordmark and screen titles only. Light theme mirrors it on #f2f2f5/#fff.

STORY: The visitor pastes a live link, sees the five-stage pipeline advance in plain words, lands in a wall of real vertical cuts grouped by live, opens one, and edits captions against the playing clip with a timeline that shows every caption as a block.

FIRST VIEWPORT: Glass toolbar (52px): Archivo wordmark left, pill segmented Importar/Cortes/Editor center, search pill (Ctrl K), pipeline status chip, theme toggle right. Importar: oversized Archivo headline "Cole o link da live." left-aligned at ~40% width, one big pill URL field with a round coral submit as the primary action, source segmented control and category chips beneath; right/below, a strip of the latest real 9:16 cut thumbnails.

FORM: Pinned whole by the owner (macOS pro-app editor language after mtioon.com, own coral, dark default + light toggle). seed: none (pinned) — "quero algo parecido com esse https://mtioon.com/" + "pode fazer tudo já".

SIGNATURE: Editor timeline with ruler, video filmstrip, caption track drawn as coral blocks carrying their words, waveform, and one coral playhead across all tracks; click a block to jump. Motion: 180–220ms exponential ease-out state changes only; no splash.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
