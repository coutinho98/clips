"""Mede a detecção de cortes contra o que você já aprovou.

Referência (por live):
  - mantidos: cortes gerados antes cujo .mp4 ainda existe em output/
  - apagados: cortes gerados antes que você apagou

Para cada corte que o detector escolhe agora, conta se ele cai num momento
mantido, num momento apagado, ou num momento novo (nunca sugerido antes;
precisa de olho humano). Também mede a etapa de leitura: dos momentos que
você manteve, quantos ficam entre os trechos escolhidos para avaliação.

Uso:
  venv/bin/python scripts/avaliar_deteccao.py --listar
  venv/bin/python scripts/avaliar_deteccao.py --live ePpe8Fsf8rM --max-cortes 10
  venv/bin/python scripts/avaliar_deteccao.py --live ePpe8Fsf8rM --so-leitura

Usa só o Ollama (precisa estar no ar com o modelo instalado).
"""
import argparse
import glob
import json
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from config import PASTA_OUTPUT, PASTA_TEMP  # noqa: E402

PASTA_TEMP = Path(PASTA_TEMP)
PASTA_OUTPUT = Path(PASTA_OUTPUT)


def _sobrepoe(a, b, fracao=0.5):
    """Sobreposição de pelo menos `fracao` do intervalo mais curto."""
    inter = min(a[1], b[1]) - max(a[0], b[0])
    menor = min(a[1] - a[0], b[1] - b[0])
    return menor > 0 and inter >= fracao * menor


def referencia_por_live():
    """{nome_do_video: {"mantidos": [(ini, fim, titulo)], "apagados": [...]}}"""
    existentes = set()
    for mp4 in PASTA_OUTPUT.rglob("*.mp4"):
        existentes.add(mp4.stem)
        existentes.add(mp4.stem.replace("corte_", "", 1))

    # Várias metas descrevem o mesmo momento (re-render, nome com/sem "corte_"):
    # cada intervalo conta uma vez, e é "mantido" se qualquer cópia ainda existe.
    momentos = {}
    for meta_path in PASTA_TEMP.glob("*_meta.json"):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            ini, fim = float(meta["inicio"]), float(meta["fim"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        video = os.path.basename(meta.get("video_origem", ""))
        chave = (video, round(ini, 1), round(fim, 1))
        stem = meta_path.name[: -len("_meta.json")]
        atual = momentos.get(chave)
        mantido = stem in existentes or (atual is not None and atual[0])
        momentos[chave] = (mantido, meta.get("titulo", "") or (atual[1] if atual else ""))

    ref = {}
    for (video, ini, fim), (mantido, titulo) in momentos.items():
        grupo = "mantidos" if mantido else "apagados"
        ref.setdefault(video, {"mantidos": [], "apagados": []})[grupo].append((ini, fim, titulo))
    return ref


def cache_da_live(video):
    """Transcrição + picos de áudio do cache do job cujo download é `video`."""
    melhor = None
    for path in glob.glob(str(PASTA_TEMP / "cache" / "*.json")):
        try:
            dados = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if os.path.basename((dados.get("download") or {}).get("caminho", "")) != video:
            continue
        chave = next((k for k in ("transcricao_parakeet", "transcricao_small", "transcricao")
                      if isinstance(dados.get(k), dict) and dados[k].get("segmentos")), None)
        if chave:
            picos = dados.get("picos_audio") or []
            if isinstance(picos, dict):
                picos = picos.get("picos", [])
            candidato = (dados[chave], picos)
            if chave == "transcricao_parakeet":
                return candidato
            melhor = melhor or candidato
    return melhor


def rotular(intervalo, ref):
    for grupo in ("mantidos", "apagados"):
        for ini, fim, titulo in ref[grupo]:
            if _sobrepoe(intervalo, (ini, fim)):
                return grupo, titulo
    return "novo", ""


def avaliar_leitura(transcricao, picos, ref, max_cortes):
    """Só a etapa de leitura da live: os momentos mantidos chegam à avaliação?"""
    from modules import highlights_detector as hd

    segs = transcricao["segmentos"]
    if not hd._usar_ollama():
        sys.exit(f"Ollama fora do ar ou sem o modelo {hd.OLLAMA_MODEL}.")
    janelas = hd._janelas_cobertura(segs)
    centros = hd._centros_picos(picos)
    for c in janelas:
        if hd._tem_pico(centros, c["inicio_seg"], c["fim_seg"]):
            c["texto"] = f"{hd.MARCA_AUDIO} {c['texto']}"
    scores, _ = hd._pontuar_em_lotes(
        janelas, tamanho_lote=hd.COBERTURA_LOTE,
        max_chars=hd.COBERTURA_CHARS, prompt_extra=hd.PROMPT_PRE_SCREEN_COBERTURA_EXTRA,
    )
    escolhidas = hd._selecionar_janelas(janelas, scores, max(max_cortes * 3, 10))

    def alcancados(grupo):
        return sum(
            1 for ini, fim, _ in ref[grupo]
            if any(min(fim, j["fim_seg"]) - max(ini, j["inicio_seg"]) > 10 for j in escolhidas)
        )

    hd._descarregar_ollama()
    return {
        "janelas": len(janelas),
        "janelas_pontuadas": len(scores),
        "escolhidas": len(escolhidas),
        "mantidos_alcancados": alcancados("mantidos"),
        "mantidos_total": len(ref["mantidos"]),
        "apagados_alcancados": alcancados("apagados"),
        "apagados_total": len(ref["apagados"]),
    }


def avaliar_completo(transcricao, picos, ref, max_cortes, tag=None):
    from modules import highlights_detector as hd
    from modules.cut_refiner import refinar_cortes
    from config import LIVE_CLIPPER_DURACAO_MAX, LIVE_CLIPPER_DURACAO_MIN

    cortes = hd.detectar_highlights(transcricao, picos_audio=picos, max_cortes=max_cortes, focus_tag=tag)
    cortes = refinar_cortes(cortes, transcricao, duracao_min=LIVE_CLIPPER_DURACAO_MIN - 5,
                            duracao_max=LIVE_CLIPPER_DURACAO_MAX)
    linhas = []
    for c in cortes:
        grupo, titulo_ref = rotular((c["inicio_seg"], c["fim_seg"]), ref)
        linhas.append({
            "inicio": round(c["inicio_seg"], 1), "fim": round(c["fim_seg"], 1),
            "duracao": round(c["fim_seg"] - c["inicio_seg"], 1),
            "score": c.get("score_viral"), "titulo": c.get("titulo"),
            "aderencia_foco": c.get("aderencia_foco"), "tags": [t for t in c.get("tags", []) if t in hd.TAGS_CONTEUDO],
            "limites_ia": bool(c.get("limites_ia")),
            "referencia": grupo, "titulo_referencia": titulo_ref,
        })
    contagem = {g: sum(1 for x in linhas if x["referencia"] == g) for g in ("mantidos", "apagados", "novo")}
    return {"cortes": linhas, "contagem": contagem}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--listar", action="store_true", help="mostra as lives com referência e cache")
    ap.add_argument("--live", help="id do vídeo (ex.: ePpe8Fsf8rM) ou nome live_<id>.mp4")
    ap.add_argument("--max-cortes", type=int, default=10)
    ap.add_argument("--so-leitura", action="store_true", help="mede só a etapa de leitura (mais barato)")
    ap.add_argument("--tag", help="foco da detecção (engraçado, drama, reflexão, dica, polêmica, storytelling, emocional, viral)")
    args = ap.parse_args()

    ref = referencia_por_live()
    if args.listar or not args.live:
        print(f"{'live':<26} {'mantidos':>8} {'apagados':>8}  cache")
        for video, r in sorted(ref.items(), key=lambda kv: -len(kv[1]["mantidos"])):
            tem = "sim" if cache_da_live(video) else "não"
            print(f"{video:<26} {len(r['mantidos']):>8} {len(r['apagados']):>8}  {tem}")
        return

    video = args.live if args.live.endswith(".mp4") else f"live_{args.live}.mp4"
    if video not in ref:
        sys.exit(f"Sem cortes de referência para {video}. Use --listar.")
    dados = cache_da_live(video)
    if not dados:
        sys.exit(f"Sem transcrição em cache para {video}.")
    transcricao, picos = dados
    r = ref[video]

    inicio = time.time()
    if args.so_leitura:
        resultado = avaliar_leitura(transcricao, picos, r, args.max_cortes)
        print(f"\nLeitura: {resultado['janelas_pontuadas']}/{resultado['janelas']} trechos pontuados, "
              f"{resultado['escolhidas']} escolhidos para avaliação")
        print(f"  mantidos alcançados: {resultado['mantidos_alcancados']}/{resultado['mantidos_total']}")
        print(f"  apagados alcançados: {resultado['apagados_alcancados']}/{resultado['apagados_total']}")
    else:
        resultado = avaliar_completo(transcricao, picos, r, args.max_cortes, tag=args.tag)
        print(f"\n{'ref':<9} {'score':>5} {'dur':>5}  título")
        for x in resultado["cortes"]:
            tags = ",".join(x["tags"])
            print(f"{x['referencia']:<9} {x['score'] or '':>5} {x['duracao']:>5.0f}  {x['titulo']}  [{tags}]")
        k = resultado["contagem"]
        print(f"\nDos {len(resultado['cortes'])} cortes: {k['mantidos']} em momentos que você manteve, "
              f"{k['apagados']} em momentos que você apagou, {k['novo']} novos (revisar).")
    resultado["segundos"] = round(time.time() - inicio, 1)

    pasta = PASTA_TEMP / "avaliacoes"
    pasta.mkdir(exist_ok=True)
    nome = f"{Path(video).stem}_{'leitura' if args.so_leitura else 'completo'}{'_' + args.tag if args.tag else ''}_{time.strftime('%Y%m%d_%H%M%S')}.json"
    (pasta / nome).write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Relatório: {pasta / nome}  ({resultado['segundos']}s)")


if __name__ == "__main__":
    main()
