import json
import os
import re
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import OPENAI_API_KEY

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
OLLAMA_BIN = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ollama", "bin", "ollama")

_ollama_cache = {"result": None, "checked": False}

CATEGORIAS_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "momentos.json")


def _carregar_categorias():
    default = {
        "engraçado": {"palavras": ["kkk", "haha", "rindo", "engraçado", "hilar", "piada", "zuado", "morri"], "peso": 3},
        "sério": {"palavras": ["sério", "importante", "grave", "preocupante", "urgente", "atenção"], "peso": 3},
        "emocionante": {"palavras": ["chorar", "emocionante", "saudade", "emoção", "comovido", "tocou"], "peso": 3},
        "confronto": {"palavras": ["briga", "confronto", "discussão", "discutindo", "irado", "absurdo", "mentira", "mentiroso", "covarde", "ladrão"], "peso": 4},
        "revelação": {"palavras": ["descobri", "revelar", "segredo", "ninguém sabe", "escondido", "verdade", "surpresa"], "peso": 4},
        "dinheiro": {"palavras": ["dinheiro", "milhão", "milhões", "salário", "preço", "caro", "barato", "lucro", "prejuízo", "grana", "rico", "pobre"], "peso": 2},
        "polêmica": {"palavras": ["polêmica", "controverso", "cancelado", "escândalo", "opinião", "discordo", "errado", "certo"], "peso": 3},
        "escândalo": {"palavras": ["escândalo", "exposto", "provou", "flagrante", "denúncia", "comprometedor", "vazou", "vazamento", "evidência", "prova", "gravou", "flagrado"], "peso": 5},
        "política": {"palavras": ["governo", "presidente", "político", "eleição", "voto", "corrupção", "congresso", "ministro", "senador", "deputado"], "peso": 2},
        "forte": {"palavras": ["insano", "absurdo", "loucura", "nunca vi", "impressionante", "inacreditável", "bizarro", "chocante"], "peso": 3},
        "motivacional": {"palavras": ["conseguir", "vitória", "superar", "lutando", "força", "nunca desista", "sonho", "focado", "disciplina"], "peso": 2},
    }
    if os.path.exists(CATEGORIAS_PATH):
        try:
            with open(CATEGORIAS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


CATEGORIAS = _carregar_categorias()


PROMPT_PRE_SCREEN = """Você é um pré-avaliador de conteúdo viral. Abaixo estão {n} trechos numerados de um podcast/live brasileiro.

Para cada trecho, dê um score rápido (1-10) de potencial viral baseado apenas no texto.

Responda APENAS com JSON válido:
{{"resultados": [{{"id": 1, "score": 7}}, {{"id": 2, "score": 3}}, ...]}}

SCORE: 9-10 nuclear, 7-8 muito forte, 5-6 decente, 3-4 fraco, 1-2 chato."""


FOCUS_DESCRICOES = {
    "engraçado": (
        "APENAS momentos ENGRAÇADOS. Procure piadas, humor, risadas, reações cômicas, "
        "sarcasmo, situações ridículas, zoeira, momentos de pegadinha. "
        "O espectador deve rir. Rejeite qualquer coisa que não seja genuinamente engraçada."
    ),
    "drama": (
        "APENAS momentos DRAMÁTICOS. Procure confrontos, discussões acaloradas, tensão "
        "entre os participantes, momentos desconfortáveis, alguém sendo exposto ou "
        "desmascarado. Alta intensidade emocional com conflito."
    ),
    "reflexão": (
        "APENAS momentos REFLEXIVOS. Procure pensamentos profundos, insights filosóficos, "
        "lições de vida, observações significativas, sabedoria, ideias que fazem pensar. "
        "O espectador deve pensar 'que profundo'."
    ),
    "dica": (
        "APENAS DICAS e CONSELHOS ÚTEIS. Procure conhecimento prático, life hacks, "
        "recomendações, informações de como fazer, conselhos de especialista. "
        "O espectador deve aprender algo valioso."
    ),
    "polêmica": (
        "APENAS momentos POLÊMICOS. Procure opiniões fortes, takes ousados, discordâncias, "
        "declarações provocativas, opiniões impopulares. Conteúdo que vai gerar debate "
        "nos comentários."
    ),
    "storytelling": (
        "APENAS momentos de STORYTELLING. Procure anedotas pessoais envolventes, narrativas "
        "cativantes, conteúdo orientado por história com começo/meio/fim. "
        "O espectador deve querer ouvir a história completa."
    ),
    "emocional": (
        "APENAS momentos EMOCIONAIS. Procure vulnerabilidade, choro, emoção genuína, "
        "momentos tocantes, nostalgia, gratidão, tristeza. "
        "O espectador deve sentir algo profundamente."
    ),
    "viral": (
        "Máximo potencial VIRAL. Momentos chocantes, citáveis, compartilháveis que farão "
        "as pessoas pararem de rolar e mandarem pros amigos. Apenas reações nucleares."
    ),
}

FOCUS_CATEGORIAS_HEURISTICA = {
    "engraçado": ["engraçado"],
    "drama": ["confronto", "escândalo"],
    "reflexão": ["sério", "motivacional"],
    "dica": [],
    "polêmica": ["polêmica"],
    "storytelling": ["revelação"],
    "emocional": ["emocionante"],
    "viral": [],
}

FOCUS_IA_KEYWORDS = {
    "engraçado": ["humor", "engraç", "comedia", "piada", "engrac", "funny", "riso", "engraçad"],
    "drama": ["confront", "escand", "drama", "conflit", "briga", "discuss", "tens", "expo"],
    "reflexão": ["reflex", "serio", "filosof", "motivac", "licao", "sabed", "profund", "pensar"],
    "dica": ["dica", "conselh", "informac", "tutorial", "educac", "util", "pratic"],
    "polêmica": ["polem", "controver", "debate", "opiniao", "discord"],
    "storytelling": ["historia", "narrativ", "relato", "story", "anecdota", "cont"],
    "emocional": ["emocion", "emoc", "choro", "vulnerab", "sentiment", "tocant", "saudade", "nostalg"],
    "viral": [],
}


def _usar_ollama():
    global _ollama_cache
    if _ollama_cache["checked"]:
        return _ollama_cache["result"]
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        if r.status_code != 200:
            _ollama_cache["result"] = False
        else:
            modelos = [m.get("name", "").lower() for m in r.json().get("models", [])]
            _ollama_cache["result"] = any(OLLAMA_MODEL.lower() in m for m in modelos)
    except Exception:
        _ollama_cache["result"] = False
    _ollama_cache["checked"] = True
    return _ollama_cache["result"]


OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))


def _chamar_ollama(system_prompt, user_content, num_predict=400):
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "stream": False,
        # Modelos com raciocínio (Qwen3.x) gastariam o num_predict "pensando" e
        # devolveriam a resposta vazia; aqui só queremos o JSON.
        "think": False,
        "options": {
            "temperature": 0.2,
            "num_predict": num_predict,
            "num_ctx": OLLAMA_NUM_CTX,
        }
    }
    resp = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=300)
    if resp.status_code == 400 and "think" in resp.text.lower():
        payload.pop("think")  # modelo sem suporte a raciocínio
        resp = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=300)
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def _chamar_openai(system_prompt, user_content, max_tokens=800):
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)
    resposta = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        temperature=0.2,
        max_tokens=max_tokens,
    )
    return resposta.choices[0].message.content.strip()


def _overlap_intervalo(ini1, fim1, ini2, fim2, min_overlap=10):
    overlap = min(fim1, fim2) - max(ini1, ini2)
    return overlap > min_overlap


def detectar_highlights(transcricao, picos_audio=None, max_cortes=5, focus_tag=None, excluir_intervalos=None):
    segmentos = transcricao.get("segmentos", [])
    if not segmentos:
        print("  [ERRO] Nenhum segmento na transcrição")
        return []

    ollama_disponivel = _usar_ollama()
    if ollama_disponivel:
        print(f"  Usando Ollama local ({OLLAMA_MODEL})...")
    elif OPENAI_API_KEY:
        print(f"  Usando OpenAI GPT-4o-mini...")
    else:
        print(f"  [ERRO] Nem Ollama nem OpenAI disponíveis")
        return []

    if focus_tag:
        print(f"  🎯 Foco: {focus_tag}")

    janelas = _janelas_cobertura(segmentos)
    if not janelas:
        print("  [ERRO] Nenhum trecho com fala suficiente")
        return []

    if excluir_intervalos:
        antes = len(janelas)
        janelas = [
            c for c in janelas
            if not any(_overlap_intervalo(c["inicio_seg"], c["fim_seg"], ei, ef) for ei, ef in excluir_intervalos)
        ]
        print(f"  Excluindo {antes - len(janelas)} trechos sobrepostos com cortes existentes")

    cats_foco = FOCUS_CATEGORIAS_HEURISTICA.get(focus_tag or "", [])
    for c in janelas:
        cat, peso = _peso_heuristico(c["texto"], c["inicio_seg"], c["fim_seg"], picos_audio)
        c["categoria"] = cat or "momento"
        c["peso"] = peso + (10 if cat in cats_foco else 0)

    extra = PROMPT_PRE_SCREEN_COBERTURA_EXTRA
    if focus_tag and focus_tag in FOCUS_DESCRICOES:
        extra += f"\n\nFOCO: {FOCUS_DESCRICOES[focus_tag]} Trechos fora do foco recebem no máximo 3."
    dur_live = (segmentos[-1]["fim"] - segmentos[0]["inicio"]) / 60
    print(f"  Lendo a live inteira: {len(janelas)} trechos de ~{JANELA_SEG}s ({dur_live:.0f} min)...")
    scores, lotes_ok = _pontuar_em_lotes(
        janelas, ollama_disponivel, tamanho_lote=COBERTURA_LOTE,
        max_chars=COBERTURA_CHARS, prompt_extra=extra,
    )
    total_lotes = -(-len(janelas) // COBERTURA_LOTE)
    print(f"  Pré-avaliação: {len(scores)}/{len(janelas)} trechos pontuados ({lotes_ok}/{total_lotes} lotes)")
    if lotes_ok == 0:
        print("  [ERRO] A IA não respondeu a nenhum lote; abortando a detecção por IA.")
        return []

    top_n = max(max_cortes * 3, 10)
    candidatos = _selecionar_janelas(janelas, scores, top_n)
    print(f"  Avaliando {len(candidatos)} melhores trechos com contexto (IA escolhe início e fim)...")
    # Na GPU local as chamadas rodam uma de cada vez; paralelo só gasta memória.
    avaliados = _avaliar_com_limites(candidatos, ollama_disponivel, segmentos, focus_tag=focus_tag,
                                     max_workers=1 if ollama_disponivel else 4)
    if ollama_disponivel:
        _descarregar_ollama()

    avaliados.sort(key=lambda x: (x.get("score_viral") or 0, x.get("score_pre") or 0), reverse=True)

    if focus_tag and focus_tag in FOCUS_IA_KEYWORDS:
        keywords = FOCUS_IA_KEYWORDS[focus_tag]
        if keywords:
            antes = len(avaliados)
            avaliados = [
                c for c in avaliados
                if any(kw in (c.get("tipo", "") + c.get("motivo", "") + c.get("tema", "")).lower() for kw in keywords)
                or c.get("score_viral", 0) >= 8
            ]
            print(f"  Filtro pós-IA ({focus_tag}): {antes} -> {len(avaliados)} cortes")

    avaliados = _remover_sobreposicao_temporal(avaliados, distancia_minima=20)
    avaliados.sort(key=lambda x: (x.get("score_viral") or 0, x.get("score_pre") or 0), reverse=True)
    avaliados = _validar_e_corrigir(avaliados, segmentos)
    avaliados = _remover_temas_duplicados(avaliados)
    avaliados = avaliados[:max_cortes]

    print(f"\n  {len(avaliados)} cortes aprovados:")
    for c in avaliados:
        dur = c["fim_seg"] - c["inicio_seg"]
        print(f"    [{c.get('tipo', '?')}] {c.get('score_viral', '?')}/10 - {c.get('titulo', '?')} ({dur:.0f}s)")

    return avaliados


# ── Cobertura total + limites escolhidos pela IA ─────────────────────────────
JANELA_SEG = int(os.getenv("DETECCAO_JANELA_SEG", "60"))
PASSO_SEG = int(os.getenv("DETECCAO_PASSO_SEG", "30"))
COBERTURA_LOTE = 10
COBERTURA_CHARS = 1100
DUR_MIN_IA = 15
DUR_MAX_IA = int(os.getenv("DETECCAO_DURACAO_MAX", "90"))
CONTEXTO_ANTES = 45
CONTEXTO_DEPOIS = 30

PROMPT_AVALIAR_LIMITES = """Você é um estrategista de conteúdo viral especializado em podcasts e lives brasileiras. Seu trabalho é encontrar o melhor CLIPE curto (Reels/Shorts/TikTok) dentro do trecho abaixo, se houver um.

A transcrição vem em linhas numeradas no formato "[número | +segundos] texto". Os segundos contam a partir da primeira linha.

Escolha onde o clipe COMEÇA e onde TERMINA:
- inicio_id: a linha onde o assunto começa. O espectador precisa entender do que se trata desde o primeiro segundo. Não comece no meio de uma frase ou de uma resposta.
- fim_id: a linha do DESFECHO (punchline, revelação, conclusão da história, reação). NUNCA termine antes do desfecho. Não continue depois que o assunto mudou.
- Duração ideal: piada/reação 20-40s; história, polêmica ou explicação 35-75s. Máximo {dur_max}s.

Responda APENAS com JSON válido:
{{"bom": true, "categoria": "tipo", "score_viral": 8, "titulo": "título curto em português", "hook_text": "CITAÇÃO REAL do clipe", "motivo": "razão breve", "tema": "tema em até 3 palavras", "inicio_id": 12, "fim_id": 31}}

GUIA DE SCORE (seja honesto; a maioria dos trechos de podcast é 3-5):
- 9-10: chocante, revelação enorme, confronto explosivo, choro, confissão, plot twist.
- 7-8: opinião polêmica ousada, reação muito engraçada, história surpreendente, frase muito citável.
- 5-6: interessante, humor leve, história mediana.
- 1-4: conversa comum ou enrolação.

O QUE TORNA VIRAL: intensidade emocional, o inesperado, controvérsia, história com começo-meio-fim, frase citável, tensão entre os participantes.

REGRAS:
- hook_text: a frase mais impactante, copiada da transcrição. Não invente.
- titulo: curto, cria curiosidade.
- Se não houver clipe bom: {{"bom": false, "score_viral": 0}}"""

PROMPT_PRE_SCREEN_COBERTURA_EXTRA = """

Cada trecho tem cerca de um minuto. Dê nota alta só se o trecho CONTÉM um momento que funcionaria sozinho como clipe (piada com desfecho, história, revelação, discussão, frase forte). Conversa morna, leitura de chat e logística da live recebem 1-3."""


def _peso_heuristico(texto, inicio, fim, picos_audio):
    cat, peso = _classificar_por_palavras(texto)
    peso += _pontuar_padrao_conversa(texto) * 3
    centro = (inicio + fim) / 2.0
    energia = 0
    for pico in (picos_audio or []):
        if pico["inicio_seg"] <= centro <= pico["fim_seg"]:
            energia = max(energia, pico.get("energia_relacionada", 0))
    return cat, peso + energia * 1.5


def _janelas_cobertura(segmentos, janela=JANELA_SEG, passo=PASSO_SEG):
    """Janelas de ~janela s, a cada ~passo s, alinhadas às frases, cobrindo a live toda."""
    if not segmentos:
        return []
    janelas = []
    n = len(segmentos)
    j = 0
    alvo = segmentos[0]["inicio"]
    fim_total = segmentos[-1]["fim"]
    while alvo < fim_total and j < n:
        while j < n and segmentos[j]["inicio"] < alvo:
            j += 1
        if j >= n:
            break
        ini = segmentos[j]["inicio"]
        k = j
        textos = []
        while k < n and (segmentos[k]["fim"] - ini <= janela or k == j):
            textos.append(segmentos[k]["texto"].strip())
            k += 1
        fim = segmentos[k - 1]["fim"]
        texto = " ".join(t for t in textos if t)
        if len(texto.split()) >= 8:
            janelas.append({"inicio_seg": ini, "fim_seg": fim, "texto": texto})
        alvo = ini + passo
    return janelas


def _selecionar_janelas(janelas, scores, top_n, sobreposicao_max=20):
    """Melhores janelas por score da IA (desempate: peso), sem duas quase iguais."""
    ordem = sorted(
        range(len(janelas)),
        key=lambda i: (i in scores, scores.get(i, 0), janelas[i].get("peso", 0)),
        reverse=True,
    )
    escolhidas = []
    for i in ordem:
        c = janelas[i]
        if any(min(c["fim_seg"], e["fim_seg"]) - max(c["inicio_seg"], e["inicio_seg"]) > sobreposicao_max
               for e in escolhidas):
            continue
        c["score_pre"] = scores.get(i)
        escolhidas.append(c)
        if len(escolhidas) >= top_n:
            break
    return escolhidas


def _linhas_numeradas(segmentos, inicio, fim):
    """Segmentos em [inicio, fim] numerados a partir de 1. Retorna (texto, lista_de_segmentos)."""
    segs = [s for s in segmentos if s["fim"] >= inicio and s["inicio"] <= fim and s.get("texto", "").strip()]
    if not segs:
        return "", []
    t0 = segs[0]["inicio"]
    linhas = [f"[{i + 1} | +{int(s['inicio'] - t0)}s] {s['texto'].strip()}" for i, s in enumerate(segs)]
    return "\n".join(linhas), segs


def _limites_por_ids(resultado, segs, dur_min=DUR_MIN_IA, dur_max=DUR_MAX_IA):
    """Converte inicio_id/fim_id em segundos, respeitando as frases. None se inválido."""
    try:
        a = int(resultado.get("inicio_id")) - 1
        b = int(resultado.get("fim_id")) - 1
    except (TypeError, ValueError):
        return None
    if not segs or a < 0 or b >= len(segs) or b < a:
        return None
    inicio = segs[a]["inicio"]
    # Estica até a duração mínima frase a frase; encolhe até a máxima sem cortar frase.
    while segs[b]["fim"] - inicio < dur_min and b + 1 < len(segs):
        b += 1
    while segs[b]["fim"] - inicio > dur_max and b > a:
        b -= 1
    fim = segs[b]["fim"]
    if fim - inicio > dur_max:
        fim = inicio + dur_max
    if fim - inicio < dur_min * 0.6:
        return None
    return inicio, fim


def _avaliar_com_limites(candidatos, ollama_disponivel, segmentos, focus_tag=None, max_workers=4):
    prompt = PROMPT_AVALIAR_LIMITES.format(dur_max=DUR_MAX_IA)
    if focus_tag and focus_tag in FOCUS_DESCRICOES:
        prompt += (
            f"\n\n>>> FOCO DE CATEGORIA: {focus_tag.upper()} <<<\n{FOCUS_DESCRICOES[focus_tag]}\n"
            "Se o trecho não corresponde a este foco, responda {\"bom\": false}."
        )
    total = len(candidatos)

    def _um(i, cand):
        label = f"[{i + 1}/{total}] {int(cand['inicio_seg'] // 60):02d}:{int(cand['inicio_seg'] % 60):02d}"
        try:
            texto, segs = _linhas_numeradas(
                segmentos, cand["inicio_seg"] - CONTEXTO_ANTES, cand["fim_seg"] + CONTEXTO_DEPOIS)
            if not segs:
                return label, None, " sem texto"
            resultado = _extrair_json_objeto(_chamar_ia(prompt, texto, ollama_disponivel, max_tokens=500) or "") or {}
            try:
                score = float(resultado.get("score_viral") or 0)
            except (TypeError, ValueError):
                score = 0.0
            resultado["score_viral"] = score
            minimo = 4 if focus_tag else 5
            if not (resultado.get("bom") and score >= minimo):
                return label, None, f" descartado ({score:g}/10)"

            limites = _limites_por_ids(resultado, segs)
            if limites:
                resultado["inicio_seg"], resultado["fim_seg"] = limites
                resultado["limites_ia"] = True
            else:
                resultado["inicio_seg"], resultado["fim_seg"] = cand["inicio_seg"], cand["fim_seg"]
            texto_clipe = _texto_no_intervalo(segmentos, resultado["inicio_seg"], resultado["fim_seg"])
            resultado["texto"] = texto_clipe
            resultado["tipo"] = resultado.get("categoria") or cand.get("categoria", "ia")
            resultado["score_pre"] = cand.get("score_pre")
            tag_list = ["reels", "viral", "fyp", "shorts", "trending"]
            if focus_tag:
                tag_list.insert(0, focus_tag)
            resultado["tags"] = tag_list
            resultado["descricao"] = " ".join(f"#{t}" for t in tag_list)
            if not resultado.get("hook_text") or not _verificar_hook_na_transcricao(resultado["hook_text"], texto_clipe):
                resultado["hook_text"] = _hook_do_texto(texto_clipe)
            if not resultado.get("titulo"):
                resultado["titulo"] = texto_clipe[:40].strip() + "..."
            dur = resultado["fim_seg"] - resultado["inicio_seg"]
            return label, resultado, f" OK ({score:g}/10, {dur:.0f}s{'' if limites else ', limites da janela'})"
        except Exception as e:
            return label, None, f" ERRO: {e}"

    avaliados = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(_um, i, c) for i, c in enumerate(candidatos)]
        for future in as_completed(futures):
            label, resultado, status = future.result()
            print(f"    {label}...{status}")
            if resultado is not None:
                avaliados.append(resultado)
    return avaliados


def _descarregar_ollama():
    """Libera a VRAM para as etapas seguintes (transcrição/YOLO usam a mesma GPU)."""
    try:
        requests.post(f"{OLLAMA_URL}/api/generate", json={"model": OLLAMA_MODEL, "keep_alive": 0}, timeout=10)
    except Exception:
        pass


PRE_SCREEN_LOTE = 12
PRE_SCREEN_CHARS = 300


def _parsear_scores_pre_screen(conteudo, n):
    """Extrai {indice_local: score} da resposta do pré-filtro (ids 1..n)."""
    dados = _extrair_json_objeto(conteudo or "")
    if not dados:
        return {}
    resultados = dados.get("resultados", [])
    if not isinstance(resultados, list):
        return {}
    scores = {}
    for r in resultados:
        if not isinstance(r, dict):
            continue
        try:
            idx = int(r.get("id", 0)) - 1
            score = float(r.get("score", 0))
        except (TypeError, ValueError):
            continue
        if 0 <= idx < n:
            scores[idx] = score
    return scores


def _pontuar_em_lotes(candidatos, ollama_disponivel, tamanho_lote=PRE_SCREEN_LOTE,
                     max_chars=PRE_SCREEN_CHARS, prompt_extra=""):
    """Score rápido (1-10) de cada candidato, em lotes. Retorna ({indice: score}, lotes_ok)."""
    scores = {}
    lotes_ok = 0
    for ini in range(0, len(candidatos), tamanho_lote):
        lote = candidatos[ini:ini + tamanho_lote]
        linhas = [
            f"[{j + 1}] {c['texto'][:max_chars].replace(chr(10), ' ')}"
            for j, c in enumerate(lote)
        ]
        prompt = PROMPT_PRE_SCREEN.format(n=len(lote)) + prompt_extra
        try:
            conteudo = _chamar_ia(prompt, "\n\n".join(linhas), ollama_disponivel,
                                  max_tokens=40 + 20 * len(lote))
        except Exception as e:
            print(f"  Pre-screen: lote {ini // tamanho_lote + 1} falhou ({e})")
            continue
        lote_scores = _parsear_scores_pre_screen(conteudo, len(lote))
        if lote_scores:
            lotes_ok += 1
        for j, sc in lote_scores.items():
            scores[ini + j] = sc
    return scores, lotes_ok


def _pre_screen_batch(candidatos, ollama_disponivel, top_n, tamanho_lote=PRE_SCREEN_LOTE):
    """Reduz a lista de candidatos para top_n com avaliação rápida em lotes.

    Candidatos que a IA não pontuou ficam atrás dos pontuados; empates são
    resolvidos pelo peso heurístico, nunca pela posição na live.
    """
    if len(candidatos) <= top_n:
        return candidatos

    scores, lotes_ok = _pontuar_em_lotes(candidatos, ollama_disponivel, tamanho_lote)

    def _chave(i):
        return (i in scores, scores.get(i, 0), candidatos[i].get("peso", 0))

    ordenados = sorted(range(len(candidatos)), key=_chave, reverse=True)
    top_ids = set(ordenados[:top_n])
    top = [c for i, c in enumerate(candidatos) if i in top_ids]
    total_lotes = -(-len(candidatos) // tamanho_lote)
    print(f"  Pre-screen: {len(candidatos)} -> {len(top)} candidatos "
          f"({lotes_ok}/{total_lotes} lotes pontuados, {len(scores)} scores)")
    return top


def _verificar_hook_na_transcricao(hook_text, texto_segmento):
    if not hook_text or not texto_segmento:
        return False
    hook_clean = re.sub(r'[^\w\s]', '', hook_text.lower().strip())
    texto_clean = re.sub(r'[^\w\s]', '', texto_segmento.lower())
    hook_words = [w for w in hook_clean.split() if len(w) > 2]
    if not hook_words:
        return False
    matches = sum(1 for w in hook_words if w in texto_clean)
    return matches / len(hook_words) >= 0.6


_PADROES_VIRAIS = [
    (re.compile(r'\b(eu (nunca|sempre|juro|vi|descobri|percebi|notei))\b', re.I), 4),
    (re.compile(r'\b(nunca (falei|contei|disse|imaginei))\b', re.I), 5),
    (re.compile(r'\b(você (sabia|conhece|tem ideia|imagina))\b', re.I), 3),
    (re.compile(r'\b(graças a deus|meu deus|caramba|velho|mano|caraca|putz|nossa)\b', re.I), 2),
    (re.compile(r'[!?]{2,}'), 3),
    (re.compile(r'\b(mas (na verdade|o problema|o pior|a verdade|calma))\b', re.I), 4),
    (re.compile(r'\b(isso (é|e) (absurdo|insano|louco|incrível|bizarro|ridículo|errado|perigoso))\b', re.I), 5),
    (re.compile(r'\b(não (acredito|esperava|sabia|concordo|acho|suporto|tolero|deixo))\b', re.I), 4),
    (re.compile(r'\b(o que (você|vocês|a galera) (acha|pensa|faria|diria))\b', re.I), 3),
    (re.compile(r'\b(presta atenção|escuta (isso|aqui)|olha (só|isso|aqui))\b', re.I), 4),
    (re.compile(r'\b(eu (acho|penso|acredito) que (isso|ele|ela|isso (não )?é))\b', re.I), 3),
    (re.compile(r'\b(se eu (fosse|tivesse|pudesse|contasse|dissesse))\b', re.I), 3),
    (re.compile(r'\b(vingança|traição|segredo|vergonha|medo|ódio|ciúme|inveja)\b', re.I), 4),
]


def _pontuar_padrao_conversa(texto):
    score = 0
    for padrao, peso in _PADROES_VIRAIS:
        if padrao.search(texto):
            score += peso
    return score


# Sufixos ordenados do mais longo ao mais curto; nada com menos de 3 letras,
# para não juntar palavras sem relação (ex.: "dado" ~ "dador" ~ "da").
_SUFIXOS_PT = sorted({
    "amente", "imento", "amento", "ações", "ições", "idades", "idade",
    "adores", "adoras", "ador", "adora", "antes", "ante", "ando", "endo", "indo",
    "aram", "eram", "iram", "arem", "erem", "irem", "aria", "eria", "iria",
    "asse", "esse", "isse", "aste", "este", "iste", "amos", "emos", "imos",
    "armos", "ermos", "irmos", "avam", "iam", "ados", "adas", "idos", "idas",
    "ação", "ição", "ções", "eza", "oso", "osa", "ado", "ada", "ido", "ida",
}, key=len, reverse=True)
_STEM_MIN_RAIZ = 4


def _stem_pt(palavra):
    p = palavra.lower().strip()
    for suf in _SUFIXOS_PT:
        if p.endswith(suf) and len(p) - len(suf) >= _STEM_MIN_RAIZ:
            return p[: -len(suf)]
    return p


def _classificar_por_palavras(texto):
    texto_lower = texto.lower()
    texto_lower_norm = re.sub(r'[^\w\s]', ' ', texto_lower)
    palavras_texto = set(texto_lower_norm.split())
    stems_texto = {_stem_pt(w) for w in palavras_texto}
    melhor_cat = None
    melhor_peso = 0
    for cat, config in CATEGORIAS.items():
        hits = 0
        for p in config["palavras"]:
            p_clean = re.sub(r'[^\w\s]', ' ', p.lower()).strip()
            if not p_clean:
                continue
            if ' ' in p_clean:
                if p_clean in texto_lower:
                    hits += 1
            else:
                stem_kw = _stem_pt(p_clean)
                if p_clean in palavras_texto or stem_kw in stems_texto:
                    hits += 1
        peso = hits * config["peso"]
        if peso > melhor_peso:
            melhor_peso = peso
            melhor_cat = cat
    return melhor_cat, melhor_peso


def _chamar_ia(system_prompt, user_content, usar_ollama, max_tokens=None):
    if usar_ollama:
        return _chamar_ollama(system_prompt, user_content, num_predict=max_tokens or 400)
    return _chamar_openai(system_prompt, user_content, max_tokens=max_tokens or 800)


def _extrair_json_objeto(conteudo):
    """Retorna o primeiro objeto JSON válido encontrado no texto, ou None."""
    conteudo = conteudo.replace("```json", "").replace("```", "").strip()
    brace_count = 0
    json_start = -1
    for i, c in enumerate(conteudo):
        if c == '{':
            if brace_count == 0:
                json_start = i
            brace_count += 1
        elif c == '}' and brace_count > 0:
            brace_count -= 1
            if brace_count == 0 and json_start >= 0:
                try:
                    dados = json.loads(conteudo[json_start:i + 1])
                except json.JSONDecodeError:
                    continue
                if isinstance(dados, dict):
                    return dados
    return None


def _parsear_resposta_bruta(conteudo):
    conteudo = conteudo.replace("```json", "").replace("```", "").strip()

    brace_count = 0
    json_start = -1
    for i, c in enumerate(conteudo):
        if c == '{':
            if brace_count == 0:
                json_start = i
            brace_count += 1
        elif c == '}':
            brace_count -= 1
            if brace_count == 0 and json_start >= 0:
                candidate = conteudo[json_start:i + 1]
                try:
                    dados = json.loads(candidate)
                    if isinstance(dados, dict):
                        return dados.get("cortes", [dados] if dados.get("titulo") or dados.get("bom") is not None else [])
                except json.JSONDecodeError:
                    continue

    return []


HOOKS_GENERICOS = {
    "ASSISTA ATE O FIM", "VOCE PRECISA VER", "ISSO E INSANO",
    "PRESTA ATENCAO", "OLHA SO ISSO", "BORA VER ISSO",
    "FRASE DO VIDEO", "ASSISTA", "WATCH THIS", "MUST SEE",
    "ASSISTA ATE O FINAL", "NAO ACREDITE", "ISSO E BIZARRO",
    "OLHA ISSO", "PRESTA ATENCAO NESSA",
}


def _validar_e_corrigir(cortes, segmentos):
    validados = []
    for c in cortes:
        inicio = c.get("inicio_seg", 0)
        fim = c.get("fim_seg", 0)
        duracao = fim - inicio

        if not c.get("limites_ia"):
            if duracao < 15:
                fim = inicio + 60
            if duracao > 120:
                fim = inicio + 60

        c["inicio_seg"] = inicio
        c["fim_seg"] = fim

        texto_seg = _texto_no_intervalo(segmentos, inicio, fim)
        if len(texto_seg.split()) < 8:
            inicio, fim, texto_seg = _buscar_mais_proximo(inicio, segmentos)
            if not texto_seg:
                continue
            c["inicio_seg"] = inicio
            c["fim_seg"] = fim

        if "hook_text" not in c or not c["hook_text"]:
            c["hook_text"] = _hook_do_texto(texto_seg)
        else:
            hook_normalizado = re.sub(r'[:.!?…\s]+', '', c["hook_text"].upper().strip())
            if any(hook_normalizado == re.sub(r'[:.!?…\s]+', '', g) for g in HOOKS_GENERICOS):
                c["hook_text"] = _hook_do_texto(texto_seg)

        if "tipo" not in c:
            c["tipo"] = "ia"

        if not c.get("score_viral"):
            c["score_viral"] = 5.0

        if not c.get("titulo"):
            c["titulo"] = texto_seg[:40].strip() + "..."

        validados.append(c)

    return validados


def _remover_temas_duplicados(cortes, similaridade_min=0.4):
    if not cortes:
        return cortes

    selecionados = []
    temas_base = []

    for c in cortes:
        tema_c = c.get("tema", "").lower().strip()
        texto_c = c.get("texto", "") or _hook_do_texto(c.get("hook_text", ""))
        palavras_c = set(re.sub(r'[^\w\s]', '', texto_c.lower()).split())
        palavras_c = {p for p in palavras_c if len(p) > 3}

        duplicado = False
        for tema_base, texto_base in temas_base:
            if tema_c and tema_base and tema_c == tema_base:
                duplicado = True
                break

            palavras_base = set(re.sub(r'[^\w\s]', '', texto_base.lower()).split())
            palavras_base = {p for p in palavras_base if len(p) > 3}
            intersecao = palavras_c & palavras_base
            uniao = palavras_c | palavras_base
            if uniao and len(intersecao) / len(uniao) > similaridade_min:
                duplicado = True
                break

        if not duplicado:
            selecionados.append(c)
            temas_base.append((tema_c, texto_c))

    removidos = len(cortes) - len(selecionados)
    if removidos > 0:
        print(f"  {removidos} cortes removidos por contexto duplicado")

    return selecionados


def _hook_do_texto(texto):
    sentencas = [s.strip() for s in re.split(r'[.!?]', texto) if len(s.strip()) > 5]
    if sentencas:
        return sentencas[0].upper()[:40]
    return "ASSISTA"


def _normalizar_timestamp(val):
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        val = val.strip()
        if ":" in val:
            partes = val.split(":")
            try:
                if len(partes) == 2:
                    return float(partes[0]) * 60 + float(partes[1])
                elif len(partes) == 3:
                    return float(partes[0]) * 3600 + float(partes[1]) * 60 + float(partes[2])
            except ValueError:
                pass
        try:
            return float(val)
        except (ValueError, TypeError):
            pass
    return 0.0


def _buscar_mais_proximo(inicio_alvo, segmentos, janela=60):
    melhor_seg = None
    melhor_dist = float("inf")
    for seg in segmentos:
        meio = (seg["inicio"] + seg["fim"]) / 2
        dist = abs(meio - inicio_alvo)
        if dist < melhor_dist:
            melhor_dist = dist
            melhor_seg = seg
    if melhor_seg is None:
        return inicio_alvo, inicio_alvo + 60, ""
    novo_inicio = melhor_seg["inicio"]
    novo_fim = novo_inicio + janela
    texto = _texto_no_intervalo(segmentos, novo_inicio, novo_fim)
    return novo_inicio, novo_fim, texto


def _texto_no_intervalo(segmentos, inicio, fim):
    trechos = []
    for seg in segmentos:
        if seg["fim"] >= inicio and seg["inicio"] <= fim:
            trechos.append(seg["texto"].strip())
    return " ".join(trechos)


def detectar_highlights_por_audio(picos_audio, transcricao, max_cortes=5,
                                    duracao_min=15, duracao_max=90):
    if not picos_audio:
        return []

    segmentos = transcricao.get("segmentos", [])
    cortes = []

    for idx, pico in enumerate(picos_audio[:max_cortes * 2]):
        centro = (pico["inicio_seg"] + pico["fim_seg"]) / 2.0
        inicio = max(0, centro - duracao_max / 2.0)
        fim = centro + duracao_max / 2.0

        if fim - inicio > duracao_max:
            fim = inicio + duracao_max

        texto_segmento = _texto_no_intervalo(segmentos, inicio, fim)
        if not texto_segmento:
            continue

        cortes.append({
            "inicio_seg": inicio,
            "fim_seg": fim,
            "score_viral": min(pico.get("energia_relacionada", 1) * 2, 10),
            "texto": texto_segmento,
            "tipo": "audio_peak",
            "titulo": texto_segmento[:40].strip() + "...",
            "hook_text": _hook_do_texto(texto_segmento),
            "tags": ["reels", "viral", "fyp", "shorts", "trending"],
            "descricao": f"#reels #viral #fyp #shorts #trending",
        })

    cortes = _remover_sobreposicao_temporal(cortes, distancia_minima=duracao_min)
    cortes = cortes[:max_cortes]

    print(f"  {len(cortes)} cortes gerados por análise de áudio")
    return cortes


REELS_MAX_DURACAO = 90


def _remover_sobreposicao_temporal(cortes, distancia_minima=30):
    if not cortes:
        return cortes

    cortes.sort(key=lambda x: x.get("score_viral") or 0, reverse=True)

    resultado = []
    for c in cortes:
        sobreposto = False
        for s in resultado:
            overlap = min(c["fim_seg"], s["fim_seg"]) - max(c["inicio_seg"], s["inicio_seg"])
            if overlap > distancia_minima * 0.5:
                sobreposto = True
                break
        if not sobreposto:
            resultado.append(c)
    return resultado
