import json
import os
import re
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
OLLAMA_BIN = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ollama", "bin", "ollama")

_ollama_cache = {"result": None}


class OllamaIndisponivel(RuntimeError):
    """A detecção de cortes depende só do Ollama; sem ele não há cortes."""


PROMPT_PRE_SCREEN = """Você é um pré-avaliador de conteúdo viral. Abaixo estão {n} trechos numerados de um podcast/live brasileiro.

Para cada trecho, dê um score rápido (1-10) de potencial viral baseado apenas no texto.

Responda APENAS com JSON válido:
{{"resultados": [{{"id": 1, "score": 7}}, {{"id": 2, "score": 3}}, ...]}}

SCORE: 9-10 nuclear, 7-8 muito forte, 5-6 decente, 3-4 fraco, 1-2 chato."""


PROMPT_PRE_SCREEN_FOCO = """Você é um pré-avaliador que procura momentos {TAG} para clipes curtos. Abaixo estão {{n}} trechos numerados de um podcast/live brasileiro.

O que conta como {TAG}: {descricao}

Para cada trecho, dê uma nota (1-10) de o quanto ele CONTÉM um momento {TAG} que funcionaria sozinho como clipe.
A nota mede só isso: um trecho muito interessante, mas que não é {tag}, recebe 1-2.

Responda APENAS com JSON válido:
{{{{"resultados": [{{{{"id": 1, "score": 7}}}}, {{{{"id": 2, "score": 1}}}}, ...]}}}}

NOTA: 9-10 exemplo perfeito de {tag}; 6-8 claramente {tag}; 3-5 tem um pouco; 1-2 não é {tag}."""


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

# Tags de conteúdo que a interface conhece (web/src/tags.js).
TAGS_CONTEUDO = ["engraçado", "drama", "reflexão", "dica", "polêmica", "storytelling", "emocional", "viral"]
HASHTAGS_PLATAFORMA = ["reels", "fyp", "shorts"]
SCORE_MIN_VIRAL = 8
ADERENCIA_MIN_FOCO = 5
MARGEM_RIVAL_FOCO = 3  # outra tag pode passar a do foco por até 3 pontos
NOTA_MIN_TRIAGEM_FOCO = 4

# Instruções que o Ollama recebe para cada tag:
#  limites: onde o corte começa e termina
#  duracao: duração ideal (s); o máximo do corte é o fim dessa faixa + 15s
PERFIS_FOCO = {
    "engraçado": {
        "limites": "Comece na PREPARAÇÃO da piada (a situação, a pergunta, o contexto), nunca já na risada. "
                   "Termine DEPOIS da reação: a risada, a zoeira de volta. Linhas com [VOZ ALTA] costumam ser a risada ou o auge.",
        "duracao": (15, 45),
    },
    "drama": {
        "limites": "Comece no que DISPAROU o conflito (a fala ou a pergunta que gerou a tensão). "
                   "Termine depois do clímax e da resposta, nunca no meio da troca. [VOZ ALTA] indica o pico da discussão.",
        "duracao": (25, 75),
    },
    "reflexão": {
        "limites": "Comece na pergunta ou situação que leva ao pensamento. Termine na frase de conclusão, a mais citável.",
        "duracao": (20, 60),
    },
    "dica": {
        "limites": "Comece apresentando o PROBLEMA ou a pergunta. Termine depois que a dica foi dada por completo "
                   "(inclua o porquê, se vier logo em seguida). Dica pela metade não serve.",
        "duracao": (20, 75),
    },
    "polêmica": {
        "limites": "Comece quando a opinião é anunciada ou na pergunta que a provoca. "
                   "Termine depois do argumento principal ou da reação de quem discorda.",
        "duracao": (20, 70),
    },
    "storytelling": {
        "limites": "Comece no INÍCIO da história (\"uma vez\", \"teve um dia\"), não no meio. "
                   "Termine no desfecho e na reação. História sem final não serve.",
        "duracao": (30, 90),
    },
    "emocional": {
        "limites": "Comece um pouco ANTES da emoção aparecer, para o espectador entender o contexto. "
                   "Termine depois do momento mais forte, deixando um respiro.",
        "duracao": (25, 80),
    },
    "viral": {
        "limites": "Comece o mais perto possível do gancho mais forte, sem perder o contexto mínimo. Termine logo depois do auge.",
        "duracao": (15, 60),
    },
}


def _usar_ollama():
    """True se o Ollama responde e tem o modelo. Só o "sim" fica em cache."""
    if _ollama_cache["result"]:
        return True
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        if r.status_code != 200:
            _ollama_cache["result"] = False
        else:
            modelos = [m.get("name", "").lower() for m in r.json().get("models", [])]
            _ollama_cache["result"] = any(OLLAMA_MODEL.lower() in m for m in modelos)
    except Exception:
        _ollama_cache["result"] = False
    return _ollama_cache["result"]


OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))


OLLAMA_TENTATIVAS = int(os.getenv("OLLAMA_TENTATIVAS", "4"))
OLLAMA_ESPERA_SEG = float(os.getenv("OLLAMA_ESPERA_SEG", "10"))


def _chamar_ollama(system_prompt, user_content, num_predict=400):
    """Chama o Ollama; se a conexão cair (ex.: reiniciou por falta de RAM), espera e tenta de novo."""
    import time
    for tentativa in range(1, OLLAMA_TENTATIVAS + 1):
        try:
            return _chamar_ollama_uma_vez(system_prompt, user_content, num_predict)
        except (requests.ConnectionError, requests.Timeout) as e:
            if tentativa == OLLAMA_TENTATIVAS:
                raise OllamaIndisponivel(f"Ollama parou de responder em {OLLAMA_URL}: {e}") from e
            print(f"    Ollama sem resposta (tentativa {tentativa}/{OLLAMA_TENTATIVAS}); aguardando {OLLAMA_ESPERA_SEG:g}s...")
            time.sleep(OLLAMA_ESPERA_SEG * tentativa)


def _chamar_ollama_uma_vez(system_prompt, user_content, num_predict=400):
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


def _overlap_intervalo(ini1, fim1, ini2, fim2, min_overlap=10):
    overlap = min(fim1, fim2) - max(ini1, ini2)
    return overlap > min_overlap


def detectar_highlights(transcricao, picos_audio=None, max_cortes=5, focus_tag=None, excluir_intervalos=None):
    segmentos = transcricao.get("segmentos", [])
    if not segmentos:
        print("  [ERRO] Nenhum segmento na transcrição")
        return []

    if not _usar_ollama():
        raise OllamaIndisponivel(
            f"Ollama não está respondendo em {OLLAMA_URL} ou o modelo {OLLAMA_MODEL} não está instalado.")
    print(f"  Usando Ollama local ({OLLAMA_MODEL})...")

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

    centros = _centros_picos(picos_audio)
    for c in janelas:
        if _tem_pico(centros, c["inicio_seg"], c["fim_seg"]):
            c["texto"] = f"{MARCA_AUDIO} {c['texto']}"

    extra = PROMPT_PRE_SCREEN_COBERTURA_EXTRA
    if centros:
        extra += f"\n{MARCA_AUDIO} no começo do trecho: alguém falou muito alto ou riu forte ali."
    prompt_base = None
    if focus_tag in FOCUS_DESCRICOES:
        # Com foco, a triagem mede a tag, não o "potencial viral" genérico.
        prompt_base = PROMPT_PRE_SCREEN_FOCO.format(
            TAG=focus_tag.upper(), tag=focus_tag, descricao=FOCUS_DESCRICOES[focus_tag])
    dur_live = (segmentos[-1]["fim"] - segmentos[0]["inicio"]) / 60
    print(f"  Lendo a live inteira: {len(janelas)} trechos de ~{JANELA_SEG}s ({dur_live:.0f} min)...")
    scores, lotes_ok = _pontuar_em_lotes(
        janelas, tamanho_lote=COBERTURA_LOTE,
        max_chars=COBERTURA_CHARS, prompt_extra=extra, prompt_base=prompt_base,
    )
    total_lotes = -(-len(janelas) // COBERTURA_LOTE)
    print(f"  Pré-avaliação: {len(scores)}/{len(janelas)} trechos pontuados ({lotes_ok}/{total_lotes} lotes)")
    if lotes_ok == 0:
        raise OllamaIndisponivel("O Ollama não respondeu a nenhum lote da pré-avaliação.")

    top_n = max(max_cortes * 3, 10)
    if prompt_base:
        scores = {i: sc for i, sc in scores.items() if sc >= NOTA_MIN_TRIAGEM_FOCO}
        print(f"  {len(scores)} trechos com algo de '{focus_tag}' (nota >= {NOTA_MIN_TRIAGEM_FOCO:g})")
        if not scores:
            print(f"  Nenhum trecho com cara de '{focus_tag}' nesta live.")
            _descarregar_ollama()
            return []
    candidatos = _selecionar_janelas(janelas, scores, top_n)
    print(f"  Avaliando {len(candidatos)} melhores trechos com contexto (IA escolhe início e fim)...")
    # Na GPU local as chamadas rodam uma de cada vez; paralelo só gasta memória.
    avaliados = _avaliar_com_limites(candidatos, segmentos, focus_tag=focus_tag, max_workers=1, centros=centros)
    _descarregar_ollama()

    avaliados.sort(key=_chave_ranking, reverse=True)
    avaliados = _remover_sobreposicao_temporal(avaliados, distancia_minima=20, chave=_chave_ranking)
    avaliados.sort(key=_chave_ranking, reverse=True)
    avaliados = _validar_e_corrigir(avaliados, segmentos)
    avaliados = _remover_temas_duplicados(avaliados)
    avaliados = avaliados[:max_cortes]

    print(f"\n  {len(avaliados)} cortes aprovados:")
    for c in avaliados:
        dur = c["fim_seg"] - c["inicio_seg"]
        foco = f" {focus_tag} {c['aderencia_foco']:g}/10" if c.get("aderencia_foco") is not None else ""
        tags = ",".join(t for t in c.get("tags", []) if t in TAGS_CONTEUDO)
        print(f"    {c.get('score_viral', '?')}/10{foco} [{tags}] {c.get('titulo', '?')} ({dur:.0f}s)")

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
- Linhas com [VOZ ALTA]: alguém falou muito alto ou riu forte ali. Costuma ser o auge (risada, grito, reação).
- Se não houver clipe bom: {{"bom": false, "score_viral": 0}}"""

PROMPT_FOCO_AVALIAR = """

>>> FOCO DE CATEGORIA: {tag} <<<
O que conta como {tag}: {descricao}

Onde cortar para {tag}: {limites}
Duração ideal para {tag}: {dur_min}-{dur_ideal}s.

Escolha o clipe MAIS {tag} do trecho. Depois, outra etapa confere às cegas se ele é mesmo {tag}; não force um clipe que não é.
Use {{"bom": false}} só se o trecho não tiver nenhum clipe aproveitável."""


PROMPT_PRE_SCREEN_COBERTURA_EXTRA = """

Cada trecho tem cerca de um minuto. Dê nota alta só se o trecho CONTÉM um momento que funcionaria sozinho como clipe (piada com desfecho, história, revelação, discussão, frase forte). Conversa morna, leitura de chat e logística da live recebem 1-3."""


MARCA_AUDIO = "[VOZ ALTA]"


def _centros_picos(picos_audio):
    """[(segundo, energia)] do instante mais alto de cada pico.

    Aceita os dois formatos do audio_analyzer: picos crus (inicio/fim do trecho
    alto, energia_relacionada) e momentos (janela larga em volta, payoff_seg, score).
    """
    centros = []
    for p in picos_audio or []:
        if not isinstance(p, dict):
            continue
        try:
            t = p.get("payoff_seg")
            if t is None:
                t = (float(p["inicio_seg"]) + float(p["fim_seg"])) / 2.0
            energia = p.get("energia_relacionada", p.get("score", 0)) or 0
            centros.append((float(t), float(energia)))
        except (KeyError, TypeError, ValueError):
            continue
    return centros


def _tem_pico(centros, inicio, fim, folga=0.0):
    return any(inicio - folga <= t <= fim + folga for t, _ in centros or [])


TAGS_COM_NOTA = [t for t in TAGS_CONTEUDO if t != "viral"]  # "viral" vem do score_viral
_NOTAS_EXEMPLO = "{" + ", ".join(f'"{t}": 0' for t in TAGS_COM_NOTA) + "}"

PROMPT_CLASSIFICAR = """Você classifica clipes curtos de podcast/live brasileiro. Abaixo está a transcrição de UM clipe.
Linhas com [VOZ ALTA]: alguém falou muito alto ou riu forte ali.

Dê uma nota 0-10 para CADA tipo, comparando um com o outro: o que este clipe é de verdade?
- engraçado: faz rir (piada, zoeira, situação ridícula, reação cômica)
- drama: conflito ou tensão entre pessoas (discussão, confronto, alguém exposto)
- reflexão: pensamento profundo, lição de vida, insight
- dica: conselho prático, como fazer algo
- polêmica: opinião forte ou controversa que gera debate
- storytelling: uma história com começo, meio e fim
- emocional: emoção genuína (vulnerabilidade, saudade, choro, gratidão)

Um clipe costuma ser forte em 1 ou 2 tipos e fraco no resto. Tema sério ou chocante, sozinho, não faz um clipe ser drama ou polêmica.

Responda APENAS com JSON válido:
{{"notas_tags": {notas_exemplo}}}"""


def _classificar_clipe(segmentos, inicio, fim, centros=None):
    """Notas por tipo de um clipe já recortado, numa chamada que não conhece o foco. {} se falhar."""
    texto, _ = _linhas_numeradas(segmentos, inicio, fim, centros)
    if not texto:
        return {}
    prompt = PROMPT_CLASSIFICAR.format(notas_exemplo=_NOTAS_EXEMPLO)
    try:
        return _notas_tags(_extrair_json_objeto(_chamar_ia(prompt, texto, max_tokens=120) or "") or {})
    except OllamaIndisponivel:
        raise
    except Exception:
        return {}
NOTA_MIN_TAG = 6


def _notas_tags(resultado):
    """{tag: nota} das notas por tipo que o Ollama deu (nomes conferidos, sem acento ou com)."""
    notas = resultado.get("notas_tags")
    if not isinstance(notas, dict):
        return {}
    validas = {_sem_acento(t): t for t in TAGS_COM_NOTA}
    out = {}
    for k, v in notas.items():
        tag = validas.get(_sem_acento(str(k)))
        try:
            if tag:
                out[tag] = float(v)
        except (TypeError, ValueError):
            continue
    return out


def _tags_pelas_notas(notas, maximo=2):
    fortes = sorted((t for t, n in notas.items() if n >= NOTA_MIN_TAG), key=lambda t: notas[t], reverse=True)
    return fortes[:maximo]


def _aderencia_ao_foco(focus_tag, notas, score):
    """(aderência, motivo_da_recusa). A tag do foco precisa ser forte E estar entre as mais fortes do clipe."""
    if focus_tag == "viral":
        return score, None if score >= ADERENCIA_MIN_FOCO else f"fora do foco (viral {score:g}/10)"
    if focus_tag not in notas:
        return None, f"sem nota de {focus_tag}"
    aderencia = notas[focus_tag]
    if aderencia < ADERENCIA_MIN_FOCO:
        return aderencia, f"fora do foco ({focus_tag} {aderencia:g}/10)"
    rival, nota_rival = max(((t, n) for t, n in notas.items() if t != focus_tag), key=lambda x: x[1], default=(None, 0))
    if nota_rival > aderencia + MARGEM_RIVAL_FOCO:
        return aderencia, f"é mais {rival} ({nota_rival:g}) do que {focus_tag} ({aderencia:g})"
    return aderencia, None


def _chave_ranking(c):
    """Com foco, aderência à tag pesa tanto quanto o potencial viral."""
    score = c.get("score_viral") or 0
    aderencia = c.get("aderencia_foco")
    base = score if aderencia is None else (score + aderencia) / 2
    return (base, c.get("score_pre") or 0)


def _montar_tags(focus_tag, tags_ia, score):
    """Tags de conteúdo reais + hashtags de plataforma (usadas pelos uploaders)."""
    validas = {_sem_acento(t): t for t in TAGS_CONTEUDO}
    conteudo = [focus_tag] if focus_tag in TAGS_CONTEUDO else []
    if isinstance(tags_ia, str):
        tags_ia = [tags_ia]
    for t in tags_ia if isinstance(tags_ia, list) else []:
        tag = validas.get(_sem_acento(str(t)))
        if tag and tag not in conteudo and len(conteudo) < 3:
            conteudo.append(tag)
    if score >= SCORE_MIN_VIRAL:
        if "viral" not in conteudo:
            conteudo.append("viral")
    elif focus_tag != "viral" and "viral" in conteudo:
        conteudo.remove("viral")
    return conteudo + HASHTAGS_PLATAFORMA


def _sem_acento(s):
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", s.lower().strip()) if unicodedata.category(ch) != "Mn")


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
    """Melhores janelas pela nota do Ollama, sem duas quase iguais. Sem nota, não entra."""
    ordem = sorted((i for i in range(len(janelas)) if i in scores), key=lambda i: scores[i], reverse=True)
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


def _linhas_numeradas(segmentos, inicio, fim, centros=None):
    """Segmentos em [inicio, fim] numerados a partir de 1. Retorna (texto, lista_de_segmentos).

    Com centros (picos de áudio), a linha onde a voz explodiu ganha [VOZ ALTA].
    """
    segs = [s for s in segmentos if s["fim"] >= inicio and s["inicio"] <= fim and s.get("texto", "").strip()]
    if not segs:
        return "", []
    t0 = segs[0]["inicio"]
    linhas = []
    for i, s in enumerate(segs):
        marca = f"{MARCA_AUDIO} " if _tem_pico(centros, s["inicio"], s["fim"], folga=0.5) else ""
        linhas.append(f"[{i + 1} | +{int(s['inicio'] - t0)}s] {marca}{s['texto'].strip()}")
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


def _avaliar_com_limites(candidatos, segmentos, focus_tag=None, max_workers=1, centros=None):
    perfil = PERFIS_FOCO.get(focus_tag or "")
    dur_max = min(DUR_MAX_IA, perfil["duracao"][1] + 15) if perfil else DUR_MAX_IA
    prompt = PROMPT_AVALIAR_LIMITES.format(dur_max=dur_max)
    if perfil and focus_tag in FOCUS_DESCRICOES:
        prompt += PROMPT_FOCO_AVALIAR.format(
            tag=focus_tag.upper(), descricao=FOCUS_DESCRICOES[focus_tag], limites=perfil["limites"],
            dur_min=perfil["duracao"][0], dur_ideal=perfil["duracao"][1],
        )
    elif focus_tag and focus_tag in FOCUS_DESCRICOES:
        prompt += (
            f"\n\n>>> FOCO DE CATEGORIA: {focus_tag.upper()} <<<\n{FOCUS_DESCRICOES[focus_tag]}\n"
            "Se o trecho não corresponde a este foco, responda {\"bom\": false}."
        )
    total = len(candidatos)

    def _um(i, cand):
        label = f"[{i + 1}/{total}] {int(cand['inicio_seg'] // 60):02d}:{int(cand['inicio_seg'] % 60):02d}"
        try:
            texto, segs = _linhas_numeradas(
                segmentos, cand["inicio_seg"] - CONTEXTO_ANTES, cand["fim_seg"] + CONTEXTO_DEPOIS, centros)
            if not segs:
                return label, None, " sem texto"
            resultado = _extrair_json_objeto(_chamar_ia(prompt, texto, max_tokens=500) or "") or {}
            try:
                score = float(resultado.get("score_viral") or 0)
            except (TypeError, ValueError):
                score = 0.0
            resultado["score_viral"] = score
            minimo = 4 if focus_tag else 5
            if not (resultado.get("bom") and score >= minimo):
                return label, None, f" descartado ({score:g}/10)"
            limites = _limites_por_ids(resultado, segs, dur_max=dur_max)
            if limites:
                resultado["inicio_seg"], resultado["fim_seg"] = limites
                resultado["limites_ia"] = True
            else:
                resultado["inicio_seg"], resultado["fim_seg"] = cand["inicio_seg"], cand["fim_seg"]
            texto_clipe = _texto_no_intervalo(segmentos, resultado["inicio_seg"], resultado["fim_seg"])
            resultado["texto"] = texto_clipe

            # Juiz às cegas: não sabe qual tag procuramos, então não puxa a nota para o foco.
            notas = _classificar_clipe(segmentos, resultado["inicio_seg"], resultado["fim_seg"], centros)
            resultado["notas_tags"] = notas
            if perfil:
                aderencia, motivo = _aderencia_ao_foco(focus_tag, notas, score)
                if motivo:
                    return label, None, f" {motivo} (score {score:g})"
                resultado["aderencia_foco"] = aderencia
            resultado["tipo"] = resultado.get("categoria") or "ia"
            resultado["score_pre"] = cand.get("score_pre")
            tag_list = _montar_tags(focus_tag, _tags_pelas_notas(notas) if notas else resultado.get("tags"), score)
            resultado["tags"] = tag_list
            resultado["descricao"] = " ".join(f"#{t}" for t in tag_list)
            if not resultado.get("hook_text") or not _verificar_hook_na_transcricao(resultado["hook_text"], texto_clipe):
                resultado["hook_text"] = _hook_do_texto(texto_clipe)
            if not resultado.get("titulo"):
                resultado["titulo"] = texto_clipe[:40].strip() + "..."
            dur = resultado["fim_seg"] - resultado["inicio_seg"]
            foco_txt = f", {focus_tag} {resultado['aderencia_foco']:g}/10" if resultado.get("aderencia_foco") is not None else ""
            return label, resultado, f" OK ({score:g}/10{foco_txt}, {dur:.0f}s{'' if limites else ', limites da janela'})"
        except OllamaIndisponivel:
            raise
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


def _pontuar_em_lotes(candidatos, tamanho_lote=PRE_SCREEN_LOTE,
                     max_chars=PRE_SCREEN_CHARS, prompt_extra="", prompt_base=None):
    """Score rápido (1-10) de cada candidato, em lotes. Retorna ({indice: score}, lotes_ok)."""
    scores = {}
    lotes_ok = 0
    for ini in range(0, len(candidatos), tamanho_lote):
        lote = candidatos[ini:ini + tamanho_lote]
        linhas = [
            f"[{j + 1}] {c['texto'][:max_chars].replace(chr(10), ' ')}"
            for j, c in enumerate(lote)
        ]
        prompt = (prompt_base or PROMPT_PRE_SCREEN).format(n=len(lote)) + prompt_extra
        try:
            conteudo = _chamar_ia(prompt, "\n\n".join(linhas), max_tokens=40 + 20 * len(lote))
        except OllamaIndisponivel:
            raise
        except Exception as e:
            print(f"  Pre-screen: lote {ini // tamanho_lote + 1} falhou ({e})")
            continue
        lote_scores = _parsear_scores_pre_screen(conteudo, len(lote))
        if lote_scores:
            lotes_ok += 1
        for j, sc in lote_scores.items():
            scores[ini + j] = sc
    return scores, lotes_ok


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


def _chamar_ia(system_prompt, user_content, max_tokens=None):
    return _chamar_ollama(system_prompt, user_content, num_predict=max_tokens or 400)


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


REELS_MAX_DURACAO = 90


def _remover_sobreposicao_temporal(cortes, distancia_minima=30, chave=None):
    if not cortes:
        return cortes

    cortes.sort(key=chave or (lambda x: x.get("score_viral") or 0), reverse=True)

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
