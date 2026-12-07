"""Comprueba lo escrito a mano sobre R01 (la regla de mejora con pliegues) contra el código y, cuando existan, contra
los resultados. Arma cada cifra con el formato del texto (el de scripts/verificar_p01) y la busca. Sale con 1 si falta
alguna.

  1. Siempre: las constantes del protocolo (docs/PLAN_PRUEBAS.md § 35) son las de evaluacion/pliegues.py: los cuatro
     pliegues, la banda, las semillas, los sorteos, K y los porcentajes que se derivan de ellas.
  2. Si existe resultados/r01_pliegues.json: σ por pliegue, σ de la suma, la referencia y la potencia están en el
     § 36, y la suma, el intervalo, las diferencias y la suma pareada contra cf01 de cada brazo (y de cf01 mismo, la
     fila 0), en el § 36 y en su fila de la Sección 2 de docs/MEJORAS.md; un brazo no elegible lo dice en su fila.

Uso: python scripts/verificar_r01.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluacion import pliegues as PL  # noqa: E402
from verificar_p01 import env, mill, num, seccion  # noqa: E402

BRAZOS = ("cf01_m25", "cf01_p05", "cf01_p03", "cf01_lt", "cf01_ld", "cf01_i1", "cf01_i2", "cf01_b3025", "cf01_b305")
RESULTADO = RAIZ / "resultados" / "r01_pliegues.json"


def porciento(p: float, dec: int = 1) -> str:
    return num(100 * p, dec) + " %"


def del_protocolo() -> list[str]:
    """Lo que el § 35 tiene que decir, armado desde las constantes del código."""
    out = [f"| {d} | {PL.train_de(d)[0]}–{PL.train_de(d)[-1]} |" for d in PL.CUATRO_PLIEGUES]
    out += [f"⌈{num(f, 3)}·n⌉" for f in PL.BANDA] + [porciento(f) for f in PL.BANDA]
    out += [f"**{PL.POOL} semillas**", f"**{PL.TAM} semillas**", f"**{env(PL.SORTEOS)} sorteos**",
            f"semilla {PL.SEMILLA_SORTEO}", "–".join(map(str, PL.SEMILLAS_BRAZO)), "–".join(map(str, PL.SEMILLAS_POOL)), f"K = {PL.K:g}", f"S > {PL.K:g}·σ_S", f"−{PL.K:g}·σ_d"]
    factor = math.sqrt((1 + PL.TAM / PL.POOL) / 2)          # desvío de (brazo − referencia) sobre σ_nulo
    sin_efecto = PL.potencia(0.0, 1.0)                       # P(pasar la condición 1) sin efecto
    out += [num(factor, 2) + "·σ_nulo", num(PL.K / factor, 2) + " desvíos", porciento(sin_efecto),
            porciento(len(BRAZOS) * sin_efecto)]
    return out + [f"`{b}`" for b in BRAZOS]


def de_los_resultados(r: dict) -> tuple[list[str], dict[str, list[str]]]:
    """Las cifras del § 36 y, por catálogo (el vigente es la fila 0), las de su fila de MEJORAS."""
    n = r["nulo"]
    sec = [mill(n["sigma_suma"])] + [mill(v) for v in n["sigma"].values()] + [mill(v) for v in n["referencia"].values()]
    sec += [porciento(p, 0) for p in r["potencia"].values()]
    filas = {}
    for b, x in [(r["vigente_como_brazo"]["catalogo"], r["vigente_como_brazo"]), *r["brazos"].items()]:
        fila = [mill(v, signo=True) for v in x["diferencia"].values()]
        fila += [mill(x["suma"], signo=True), mill(x["intervalo"][0], signo=True), mill(x["intervalo"][1], signo=True)]
        if "contra_vigente_mismas_semillas" in x:
            fila.append(mill(x["contra_vigente_mismas_semillas"]["suma"], signo=True))
        if not x["elegible"]:
            fila.append("no elegible")
        filas[b] = fila
        sec += fila
    return sec, filas


def main() -> int:
    plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
    protocolo = seccion(plan, "## 35. R01")
    esperadas = del_protocolo()
    faltan = [f"§ 35: {x}" for x in esperadas if x not in protocolo]
    if not RESULTADO.exists():
        print("todavía no hay resultados/r01_pliegues.json: solo se comprueba el protocolo")
    else:
        r = json.loads(RESULTADO.read_text(encoding="utf-8"))
        if r["banda"] != list(PL.BANDA) or r["k"] != PL.K or r["nulo"]["semillas"] != PL.POOL:
            faltan.append("el JSON se calculó con otras constantes que las del código")
        sec, filas = de_los_resultados(r)
        resultados = seccion(plan, "## 36. Resultados de R01") if "## 36. Resultados de R01" in plan else ""
        mejoras = seccion((RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8"), "## Sección 2")
        faltan += [f"§ 36: {x}" for x in sec if x not in resultados]
        for b, cifras in filas.items():
            fila = next((l for l in mejoras.splitlines() if l.startswith("|") and f"→ `{b}`" in l), "")
            faltan += [f"MEJORAS, fila de {b}: {x}" for x in cifras if x not in fila]
        esperadas = esperadas + sec + [x for f in filas.values() for x in f]
    for f in faltan:
        print("falta", f)
    print(f"{len(esperadas)} cifras, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
