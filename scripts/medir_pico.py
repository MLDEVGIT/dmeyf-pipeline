"""Corre un comando y dice cuánto tardó y el pico de memoria residente del proceso que más usó entre él y sus
descendientes (resource.RUSAGE_CHILDREN: Linux y macOS). Para anotar en docs/tiempos.md lo que pide el grupo 8 de
reajuste-mensual (preparar_ejecucion con cf01_rj, control_de_tiempo). Devuelve el código de salida del comando.

Uso: python scripts/medir_pico.py [--salida medida.json] [--nombre texto] -- <comando> [argumentos…]
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path


def medir(comando: list[str]) -> dict:
    import resource
    t = time.perf_counter()
    codigo = subprocess.run(comando).returncode
    pico = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return {"comando": comando, "codigo": codigo, "segundos": round(time.perf_counter() - t, 1),
            "pico_memoria_mb": round(pico / 2**20) if platform.system() == "Darwin" else round(pico / 2**10),
            "que_mide": "el proceso que más memoria residente usó entre el comando y sus descendientes"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path)
    ap.add_argument("--nombre")
    ap.add_argument("comando", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    comando = a.comando[1:] if a.comando[:1] == ["--"] else a.comando
    if not comando:
        ap.error("falta el comando después de --")
    r = {"nombre": a.nombre, **medir(comando)}
    texto = json.dumps(r, ensure_ascii=False)
    print(texto, flush=True)
    if a.salida:
        a.salida.write_text(texto + "\n", encoding="utf-8")
    return r["codigo"]


if __name__ == "__main__":
    sys.exit(main())
