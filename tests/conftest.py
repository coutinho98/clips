import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def seg(inicio, fim, texto):
    return {"inicio": float(inicio), "fim": float(fim), "texto": texto}
