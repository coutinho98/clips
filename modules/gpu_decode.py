"""Decodificação do vídeo de origem na GPU NVIDIA (NVDEC), com volta para a CPU.

As lives do YouTube vêm em AV1 1080p60, pesado para decodificar na CPU. Os
decodificadores *_cuvid do ffmpeg usam a placa e entregam quadros normais,
então os filtros (crop, scale, legendas) continuam iguais.
"""
import functools
import os
import subprocess

_CUVID = {"av1": "av1_cuvid", "h264": "h264_cuvid", "hevc": "hevc_cuvid", "vp9": "vp9_cuvid"}


@functools.lru_cache(maxsize=1)
def _decoders_disponiveis():
    if os.getenv("DESATIVAR_DECODE_GPU") == "1":
        return frozenset()
    try:
        saida = subprocess.run(["ffmpeg", "-hide_banner", "-decoders"],
                               capture_output=True, text=True, timeout=15).stdout
    except Exception:
        return frozenset()
    return frozenset(nome for nome in _CUVID.values() if f" {nome} " in saida)


@functools.lru_cache(maxsize=32)
def _codec_de(caminho_video, _mtime):
    try:
        return subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_name", "-of", "csv=p=0", caminho_video],
            capture_output=True, text=True, timeout=15,
        ).stdout.strip().lower()
    except Exception:
        return ""


def args_decode_gpu(caminho_video):
    """Argumentos para pôr antes do -i (ex.: ["-c:v", "av1_cuvid"]), ou [] se não der."""
    try:
        mtime = os.path.getmtime(caminho_video)
    except OSError:
        return []
    decoder = _CUVID.get(_codec_de(caminho_video, mtime))
    if decoder and decoder in _decoders_disponiveis():
        return ["-c:v", decoder]
    return []


def com_decode_gpu(cmd, caminho_video):
    """Insere os argumentos de decodificação na GPU antes do -i do vídeo de origem."""
    extra = args_decode_gpu(caminho_video)
    if not extra:
        return list(cmd)
    for i in range(len(cmd) - 1):
        if cmd[i] == "-i" and cmd[i + 1] == caminho_video:
            return cmd[:i] + extra + cmd[i:]
    return list(cmd)


def rodar_ffmpeg(cmd, caminho_video, **kwargs):
    """Roda o ffmpeg decodificando na GPU; se falhar, repete na CPU."""
    cmd_gpu = com_decode_gpu(cmd, caminho_video)
    if cmd_gpu != cmd:
        proc = subprocess.run(cmd_gpu, **kwargs)
        if proc.returncode == 0:
            return proc
        print("  [GPU] Decodificação na placa falhou; repetindo na CPU.")
    return subprocess.run(cmd, **kwargs)
