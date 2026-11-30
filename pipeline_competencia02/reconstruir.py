"""Reconstruye las tablas de lectura de un entorno desde cero (diseño, decisión 6): las vacía y las rehace mes a mes,
con la misma función que usa la etapa agregados_y_reporte. No es parte de la corrida mensual: es para cuando cambia
la definición de una métrica o hay que reparar algo.

Uso: python -m pipeline_competencia02.reconstruir --ejecucion <carpeta>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import agregados
from .registro import conectar, usar_esquema


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ejecucion", type=Path, required=True)
    a = ap.parse_args(argv)
    raiz = a.ejecucion.resolve()
    cfg = json.loads((raiz / "entorno.json").read_text(encoding="utf-8"))
    if not cfg.get("registro"):
        print("la carpeta no tiene registro en la base (entorno.json sin registro.esquema)", file=sys.stderr)
        return 2
    con = conectar()
    try:
        usar_esquema(con, cfg["registro"]["esquema"])
        for r in agregados.reconstruir(con, raiz):
            print(f"{r['mes']}: actualizado" + (f"; maduró {r['madurado']}" if r["madurado"] else ""))
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
