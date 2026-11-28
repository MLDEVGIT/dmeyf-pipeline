"""Lo que comparten las etapas de la corrida mensual y el control de la corrida: la carpeta de ejecución (Entorno),
los meses, los sha256, la memoria y los códigos de salida."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

EXIT_FALLA, EXIT_DUPLICADO = 2, 4
# Hilos de DuckDB y de LightGBM en la corrida mensual. Por defecto 4 (con los que se midió y se guardó la línea de
# base); en la VM, DMEYF_HILOS=8. Los scores no dependen de los hilos (docs/tiempos.md).
HILOS = int(os.environ.get("DMEYF_HILOS", "4"))
ROL_OFICIAL = "recomendacion_provisional"
ROL_ALTERNATIVA = "alternativa"


class Entorno:
    def __init__(self, raiz: Path):
        self.raiz = raiz.resolve()
        if not (self.raiz / "entorno.json").exists():
            raise FileNotFoundError(f"{self.raiz} no es un entorno (falta entorno.json)")
        self.cfg = json.loads((self.raiz / "entorno.json").read_text(encoding="utf-8"))
        self.lecturas: list[str] = []

    def leer(self, p: Path) -> str:
        """Ruta posix para leer, sólo si está dentro del entorno. Queda registrada."""
        p = Path(p).resolve()
        if not p.is_relative_to(self.raiz):
            raise PermissionError(f"lectura fuera del entorno: {p}")
        rel = p.relative_to(self.raiz).as_posix()
        if rel not in self.lecturas:
            self.lecturas.append(rel)
        return p.as_posix()


def anterior(mes: int) -> int:
    a, m = divmod(mes, 100)
    return a * 100 + m - 1 if m > 1 else (a - 1) * 100 + 12


def siguiente(m: int) -> int:
    a, mm = divmod(m, 100)
    return a * 100 + mm + 1 if mm < 12 else (a + 1) * 100 + 1


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def memoria(proc) -> dict:
    mi = proc.memory_info()
    return {"rss_mb": round(mi.rss / 2**20, 1),
            "pico_working_set_mb": round(getattr(mi, "peak_wset", 0) / 2**20, 1),
            "pico_commit_privado_mb": round(getattr(mi, "peak_pagefile", 0) / 2**20, 1)}


def escribir_atomico(path: Path, data: dict):
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    os.replace(tmp, path)

