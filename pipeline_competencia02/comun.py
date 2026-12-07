"""Lo que comparten las etapas de la corrida mensual y el control de la corrida: la carpeta de ejecución (Entorno),
los meses, los sha256, la memoria y los códigos de salida."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

# Códigos de salida (contrato con quien opera, docs/OPERACION.md): 0 completado o recuperado, 2 fallido,
# 4 rechazado, 5 base del registro inalcanzable, 6 corrida reemplazada (dejó de ser la vigente y no publicó).
EXIT_FALLA, EXIT_DUPLICADO, EXIT_BASE_INALCANZABLE, EXIT_REEMPLAZADA = 2, 4, 5, 6
# Hilos de DuckDB y de LightGBM en la corrida mensual: por defecto, todos los de la máquina (8 en la VM); se pisan
# con DMEYF_HILOS. Los scores no dependen de los hilos: con 4 y con 8 la salida tiene el mismo sha256 (docs/tiempos.md).
HILOS = int(os.environ.get("DMEYF_HILOS") or os.cpu_count() or 4)
ROL_OFICIAL = "recomendacion_provisional"
ROL_ALTERNATIVA = "alternativa"


def por_clave(estrategias: list[dict]) -> dict[str, dict]:
    """Clave de cada estrategia en el reporte (n-estrategias, decisión 3), con la recomendada primero.

    La recomendada es ROL_OFICIAL; la primera alternativa en el orden recibido, ROL_ALTERNATIVA; las demás, su id. Con
    dos estrategias las claves son los roles, como antes: los datos del reporte no cambian, los reportes guardados
    abren igual y las series siguen cuando cambia el catálogo (los ids cambian con él, los roles no). Sirve para
    cualquier lista con `rol` (y `id` desde la tercera): el catálogo, reporte.json o la retrospectiva del mes.

    Un mes en que el reajuste recomendado no estuvo (todos-los-meses), la recomendada del mes es su sustituta, que
    llega con `sustituye_a`: ocupa la clave de la recomendada y su lugar de primera alternativa queda vacío ese mes, así
    las demás conservan su clave (la serie de la recomendada sigue y marca el mes; la de la alternativa tiene un hueco)."""
    out, hay_alternativa = {}, False
    for e in sorted(estrategias, key=lambda e: e["rol"] != ROL_OFICIAL):   # sort estable: respeta el orden
        if e["rol"] == ROL_OFICIAL:
            out[ROL_OFICIAL] = e
            hay_alternativa = bool(e.get("sustituye_a"))   # la sustituta es la primera alternativa del catálogo
        elif not hay_alternativa:
            out[ROL_ALTERNATIVA], hay_alternativa = e, True
        else:
            out[e["id"]] = e
    return out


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

