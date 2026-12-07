"""Comprueba que las cifras de cierres-de-la-v7 escritas a mano son las de resultados/cierres_v7.json: la tabla de
docs/tiempos.md § «El tiempo del tablero» (fila entera por mes) y la confirmación de la serie de Jaccard en el § 48 de
docs/PLAN_PRUEBAS.md (las seis cifras de la v7, las del § 48 contra las que se comparó y el archivo citado). Arma cada
cifra con el formato del texto y la busca en la sección (sin los cortes de línea). Sale con 1 si algo no coincide.

Uso: python scripts/verificar_cierres_v7.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
from verificar_p01 import seccion  # noqa: E402

ARCHIVO = "resultados/cierres_v7.json"
TIEMPOS = "## El tiempo del tablero"
PLAN = "## 48. Resultados de todos-los-meses"


def leer() -> dict:
    return json.loads((RAIZ / ARCHIVO).read_text(encoding="utf-8"))


def coma(x: float, dec: int, signo: bool = False) -> str:
    return (f"{x:+.{dec}f}" if signo else f"{x:.{dec}f}").replace(".", ",")


def de_tiempos(r: dict) -> list[str]:
    """La fila de cada mes: «| mes | v6 | v7 | diferencia | pared | sobra |»."""
    out = [ARCHIVO]
    for mes, m in r["meses"].items():
        d = m["agregados_y_reporte_s"]
        pared = (coma(m["pared_v7_s"], 1) if m["pared_v7_s"] is not None
                 else f"≈ 450 ({coma(m['corrida_registro_v7_s'], 1)} según el registro)")
        out.append(f"| {mes} | {coma(d['v6'], 3)} | {coma(d['v7'], 3)} | {coma(m['diferencia_s'], 3, signo=True)} | "
                   f"{pared} | {coma(m['sobra_s'], 1)} |")
    return out


def del_plan(r: dict) -> list[str]:
    j = [coma(m["jaccard_v7"], 6) for m in r["meses"].values()]
    out = [ARCHIVO, ", ".join(j[:-1]) + f" y {j[-1]}"]
    out += [m["jaccard_plan_48"] for m in r["meses"].values()]   # las cifras del § 48 con las que se comparó
    out.append("los seis coinciden" if r["todos_coinciden"] else "hallazgo")
    return out


def main() -> int:
    r = leer()
    tiempos = " ".join(seccion((RAIZ / "docs" / "tiempos.md").read_text(encoding="utf-8"), TIEMPOS).split())
    plan = " ".join(seccion((RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8"), PLAN).split())
    esperados = [("tiempos.md", x, tiempos) for x in de_tiempos(r)] + [("§ 48", x, plan) for x in del_plan(r)]
    faltan = [f"{donde}: {x}" for donde, x, texto in esperados if " ".join(x.split()) not in texto]
    for x in faltan:
        print(f"NO COINCIDE: {x}")
    print(f"{len(esperados) - len(faltan)} cifras bien, {len(faltan)} mal")
    return 1 if faltan else 0


if __name__ == "__main__":
    raise SystemExit(main())
