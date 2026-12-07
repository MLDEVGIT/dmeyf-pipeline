"""Comprueba lo escrito a mano sobre EP01 contra el código y, cuando existan, contra los resultados. Arma cada cifra con
el formato del texto (el de scripts/verificar_p01) y la busca. Sale con 1 si falta alguna.

  1. Siempre: el § 45 de docs/PLAN_PRUEBAS.md dice las constantes del código (semillas, sorteos, K, peso), el umbral
     y los vetos que salen del ruido de R02 (resultados/r02_pliegues_etapa1.json), la potencia, el error de la
     familia, cuántos montos tiene la escala y los nombres de los catálogos, los brazos y los descriptivos.
  2. Si existe resultados/ep01_podio.json: el § 46 trae σ_S, y por brazo las diferencias por pliegue, S, el
     intervalo, S40 y la pareada contra la fila 0b, y la S de cada descriptivo; y la fila de cada brazo de la
     Sección 4 de docs/MEJORAS.md, sus diferencias, S y S40.

Uso: python scripts/verificar_ep01.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluacion import pliegues as PL  # noqa: E402
from experimentos import ep01_podio as EP  # noqa: E402
from pipeline_competencia02 import features as FE  # noqa: E402
from verificar_p01 import env, mill, num, seccion  # noqa: E402

ETAPA_1 = RAIZ / "resultados" / "r02_pliegues_etapa1.json"
PREDICTORES = RAIZ / "catalogo" / "predictores.json"


def efecto_con_potencia(p: float, sigma_suma: float) -> float:
    """El efecto por mes que pasa la regla con probabilidad p (bisección sobre pliegues.potencia)."""
    a, b = 0.0, 10 * sigma_suma
    for _ in range(100):
        m = (a + b) / 2
        a, b = (m, b) if PL.potencia(m, sigma_suma) < p else (a, m)
    return (a + b) / 2


def del_protocolo() -> list[str]:
    """Lo que el § 45 tiene que decir, armado desde el código y el ruido de R02."""
    n = json.loads(ETAPA_1.read_text(encoding="utf-8"))["nulo"]
    s = n["sigma_suma"]
    originales = [c for c, _ in json.loads(PREDICTORES.read_text(encoding="utf-8"))["predictores"][:152]]
    familia = PL.potencia(0.0, 1.0)   # P(cumplir la condición 1 sin efecto), por brazo
    out = ["–".join(map(str, PL.SEMILLAS_NUEVAS)), "–".join(map(str, PL.SEMILLAS_POOL)), f"{env(PL.SORTEOS)} sorteos",
           f"semilla {PL.SEMILLA_SORTEO}", f"K = {PL.K:g}", f"S > {mill(PL.K * s)}",
           *[f"−{num(PL.K * v / 1e6, 2)}" for v in n["sigma"].values()],
           f"80 % para +{num(efecto_con_potencia(0.8, s) / 1e6, 2)} M por mes",
           f"{round(100 * PL.potencia(5e6, s))} % para +5 M",
           f"{num(100 * familia, 1)} % cada uno", f"a lo sumo {num(200 * familia, 1)} %",
           f"{len(FE.montos(originales))} de las 152", f"**{EP.TAM_40}** semillas del pool"]
    if EP.PESO != 0.5:
        out.append(f"peso {EP.PESO} (el § 45 dice ½)")
    nombres = [EP.REFERENCIA, EP.FILA_0B, *(c for c, _ in EP.SEGUNDO.values()), *EP.SEGUNDO, *EP.DESCRIPTIVO,
               "rango_de_semillas"]
    return out + [f"`{x}`" for x in nombres]


def de_los_resultados(r: dict) -> tuple[list[str], dict[str, list[str]]]:
    """Las cifras del § 46 y, por brazo, las de su fila de la Sección 4 de MEJORAS."""
    sec, filas = [mill(r["nulo"]["sigma_suma"])], {}
    for b, x in r["brazos"].items():
        fila = [mill(v, signo=True) for v in x["diferencia"].values()]
        fila += [mill(x["suma"], signo=True), mill(x["contra_40_semillas"]["suma"], signo=True)]
        filas[b] = fila
        sec += fila + [mill(x["intervalo"][0], signo=True), mill(x["intervalo"][1], signo=True),
                       mill(x["contra_vigente_mismas_semillas"]["suma"], signo=True)]
    sec += [mill(x["suma"], signo=True) for x in r["descriptivos"].values()]
    return sec, filas


def main() -> int:
    plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
    protocolo = seccion(plan, "## 45. EP01")
    esperadas = del_protocolo()
    faltan = [f"§ 45: {x}" for x in esperadas if x not in protocolo]
    if not EP.SALIDA.exists():
        print("todavía no hay resultados/ep01_podio.json: solo se comprueba el protocolo")
    else:
        r = json.loads(EP.SALIDA.read_text(encoding="utf-8"))
        if r["banda"] != list(PL.BANDA) or r["k"] != PL.K or r["peso"] != EP.PESO:
            faltan.append("el JSON se calculó con otras constantes que las del código")
        sec, filas = de_los_resultados(r)
        resultados = seccion(plan, "## 46. Resultados de EP01")
        mejoras = seccion((RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8"), "## Sección 4")
        faltan += [f"§ 46: {x}" for x in sec if x not in resultados]
        for b, cifras in filas.items():
            fila = next((l for l in mejoras.splitlines() if l.startswith("|") and f"`{b}`" in l), "")
            faltan += [f"MEJORAS, fila de {b}: {x}" for x in cifras if x not in fila]
        esperadas = esperadas + sec
    for f in faltan:
        print("falta", f)
    print(f"{len(esperadas)} cifras, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
