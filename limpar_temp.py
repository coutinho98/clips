"""Limpa arquivos pesados antigos de temp/ (lives baixadas, áudios, previews).

Por padrão só SIMULA e mostra o que seria apagado. Use --apagar para valer.

    python limpar_temp.py                 # simula, arquivos com mais de 7 dias
    python limpar_temp.py --dias 3        # simula, mais de 3 dias
    python limpar_temp.py --dias 3 --apagar

Mantém os *_meta.json (usados pelo editor) e o cache de transcrição.
Atenção: re-renderizar um corte precisa do vídeo da live original; depois de
apagar a live, só os cortes já gerados em output/ continuam disponíveis.
"""
import argparse
import os
import time

from config import PASTA_TEMP

EXTENSOES = {".mp4", ".webm", ".mkv", ".wav", ".mp3", ".m4a", ".ass"}


def _fmt(n):
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unidade}"
        n /= 1024
    return f"{n:.1f} TB"


def encontrar_antigos(pasta, dias, agora=None):
    agora = agora or time.time()
    limite = agora - dias * 86400
    alvos = []
    for raiz, _dirs, arquivos in os.walk(pasta):
        if os.path.basename(raiz) == "cache":
            continue
        for nome in arquivos:
            caminho = os.path.join(raiz, nome)
            ext = os.path.splitext(nome)[1].lower()
            if ext not in EXTENSOES and os.path.basename(raiz) != "thumbs":
                continue
            try:
                st = os.stat(caminho)
            except OSError:
                continue
            if st.st_mtime < limite:
                alvos.append((caminho, st.st_size))
    return alvos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dias", type=float, default=7, help="idade mínima em dias (padrão 7)")
    ap.add_argument("--apagar", action="store_true", help="apaga de verdade (sem isso só simula)")
    args = ap.parse_args()

    alvos = encontrar_antigos(PASTA_TEMP, args.dias)
    total = sum(t for _, t in alvos)
    for caminho, tamanho in sorted(alvos, key=lambda x: -x[1]):
        print(f"  {_fmt(tamanho):>10}  {os.path.relpath(caminho, PASTA_TEMP)}")
    print(f"\n{len(alvos)} arquivos, {_fmt(total)} com mais de {args.dias:g} dias.")

    if not args.apagar:
        print("Simulação: nada foi apagado. Rode com --apagar para remover.")
        return

    removidos = 0
    for caminho, _ in alvos:
        try:
            os.remove(caminho)
            removidos += 1
        except OSError as e:
            print(f"  [ERRO] {caminho}: {e}")
    print(f"{removidos} arquivos removidos.")


if __name__ == "__main__":
    main()
