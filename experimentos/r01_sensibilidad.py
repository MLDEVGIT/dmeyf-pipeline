"""R01, lectura descriptiva posterior (no cambia la regla del § 35): ¿cuánto depende el resultado de la banda?

Para cada brazo y cada pliegue, la diferencia contra cf01 con las mismas 20 semillas (la lectura pareada del § 35) con
otras bandas, con una banda de ±0,25 pp alrededor del corte publicado de cada catálogo, y en el corte publicado solo
(un punto de la curva, como medía la regla anterior). Para cada banda fija, el σ de la suma con el pool de 60 de cf01
(200 sorteos de dos ensambles disjuntos de 20). Se escribió después de ver el resultado de la etapa 2: es un control
de robustez, no una regla nueva.

Uso: python -m experimentos.r01_sensibilidad --modelos <dir>/pliegues --brazos cf01_m25 …
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from evaluacion import ganancia as G
from evaluacion import pliegues as PL
from experimentos import r01_pliegues as R1
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS

BANDAS = {"protocolo_2,0_3,5": (0.020, 0.035), "baja_2,0_2,75": (0.020, 0.0275), "alta_2,75_3,5": (0.0275, 0.035),
          "corrida_1,5_3,0": (0.015, 0.030), "angosta_2,25_3,25": (0.0225, 0.0325), "ancha_1,5_4,0": (0.015, 0.040)}
SEMI = 0.0025     # media banda alrededor del corte propio
SORTEOS = 200
SALIDA = RAIZ / "resultados" / "r01_sensibilidad.json"


def media(g, f0, f1):
    return float(g[G.envios(f0, len(g)) - 1:G.envios(f1, len(g))].mean())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues")
    ap.add_argument("--brazos", nargs="+", required=True)
    ap.add_argument("--hilos", type=int, default=8)
    a = ap.parse_args(argv)
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    todos = ["cf01", *a.brazos]
    corte = {n: R1.binario(K.cargar(K.archivo(n)))["corte"]["fraccion"] for n in todos}
    curva, nulo = {n: {} for n in todos}, {b: [] for b in BANDAS}
    rng = np.random.default_rng(PL.SEMILLA_SORTEO)
    ordenes = [rng.permutation(PL.POOL) for _ in range(SORTEOS)]
    for d in PL.VALIDACION:
        cache: dict = {}
        for n in todos:
            P_, b2, cli, _ = R1.puntajes(n, a.modelos / str(d) / n, d, pred, cache, a.hilos)
            curva[n][d] = G.curva(P_[:PL.TAM].mean(axis=0), b2, cli)
            if n == "cf01":
                pool = P_[PL.TAM:]
                assert len(pool) == PL.POOL
                dif = {b: [] for b in BANDAS}
                for o in ordenes:
                    ga = G.curva(pool[o[:PL.TAM]].mean(axis=0), b2, cli)
                    gb = G.curva(pool[o[PL.TAM:2 * PL.TAM]].mean(axis=0), b2, cli)
                    for b, (f0, f1) in BANDAS.items():
                        dif[b].append(media(ga, f0, f1) - media(gb, f0, f1))
                for b in BANDAS:
                    nulo[b].append(np.array(dif[b]))
            print(f"{d}: {n}", flush=True)
    out = {"experimento": "r01_sensibilidad", "que_es": "descriptivo, posterior al resultado; no cambia la regla",
           "cortes_publicados": corte, "sorteos": SORTEOS, "bandas": {}, "corte_propio": {}, "curvas": {}}
    for b, (f0, f1) in BANDAS.items():
        ss = float(sum(nulo[b]).std(ddof=1))
        out["bandas"][b] = {"banda": [f0, f1], "sigma_suma": ss, "sigma": [float(x.std(ddof=1)) for x in nulo[b]],
                            "brazos": {}}
        for n in a.brazos:
            dd = [media(curva[n][d], f0, f1) - media(curva["cf01"][d], f0, f1) for d in PL.VALIDACION]
            out["bandas"][b]["brazos"][n] = {"diferencia": dd, "suma": sum(dd), "suma_sobre_sigma": sum(dd) / ss}
    for n in a.brazos:
        banda = [media(curva[n][d], corte[n] - SEMI, corte[n] + SEMI)
                 - media(curva["cf01"][d], corte["cf01"] - SEMI, corte["cf01"] + SEMI) for d in PL.VALIDACION]
        punto = [float(curva[n][d][G.envios(corte[n], len(curva[n][d])) - 1]
                       - curva["cf01"][d][G.envios(corte["cf01"], len(curva["cf01"][d])) - 1]) for d in PL.VALIDACION]
        out["corte_propio"][n] = {"corte": corte[n], "banda_mas_menos_0,25pp": banda, "suma_banda": sum(banda),
                                  "punto": punto, "suma_punto": sum(punto)}
    fr = [0.015, 0.0175, 0.02, 0.0225, 0.025, 0.0275, 0.03, 0.0325, 0.035, 0.04]
    for n in todos:
        out["curvas"][n] = {str(d): {"en_fraccion": {str(f): float(curva[n][d][G.envios(f, len(curva[n][d])) - 1]) for f in fr},
                                     "maximo": float(curva[n][d].max()),
                                     "fraccion_del_maximo": float((int(curva[n][d].argmax()) + 1) / len(curva[n][d]))}
                            for d in PL.VALIDACION}
    SALIDA.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("fin")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
