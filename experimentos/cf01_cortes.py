"""CF01 — cortes del catálogo congelado (tarea 7.7): el procedimiento de PLAN_PRUEBAS.md § 13–14 (el mismo que eligió
los cortes de ce02, experimentos/ce02_analisis.py) aplicado a los modelos de cf01, que se entrenaron con el
tratamiento de variables rotas «último valor».

Para cada objetivo, con las 20 semillas en 201908 y 201909 (desarrollo; octubre bloqueado) y las variables tratadas
igual que en la corrida (entrenamiento/fabrica.vista_features):
  1. curvas de ganancia del ensamble y de cada semilla; corte minimax del peor arrepentimiento;
  2. τ = ruido entre semillas en ese corte; MVE = la menor fracción cuyo peor arrepentimiento queda a τ del mínimo;
  3. se recomienda el MVE si, ante una caída simulada de BAJA+2 (ρ = 0,33), el minimax se arrepiente más que τ en
     algún mes; si no, el minimax.
Escribe resultados/cf01_cortes.json y, con --actualizar, los cortes y los sha256 de la fábrica en
catalogo/estrategias_cf01.json.

Uso: python -m experimentos.cf01_cortes [--hilos 8] [--actualizar]
"""
from __future__ import annotations

import argparse
import json
import time

import duckdb
import lightgbm as lgb
import numpy as np
from sklearn.metrics import roc_auc_score

from entrenamiento.fabrica import vista_features
from evaluacion import ganancia as G
from evaluacion import particiones as P
from experimentos import ce01_estabilidad_corte as CE
from experimentos.ce02_analisis import curva_rho, ens_curvas, peor_de
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS

MESES = tuple(P.DESARROLLO)
CLASES = {"CONTINUA": 0, "BAJA+1": 1, "BAJA+2": 2}
SALIDA = RAIZ / "resultados" / "cf01_cortes.json"


def datos(pred: list[str], tratamiento: str, limpieza: dict | None = None, relleno: dict | None = None,
          meses=MESES, bloques=(), escala=None, inyectar: dict | None = None) -> dict:
    """{mes: (X, clase, clientes)} con las variables tratadas como en la corrida (y la limpieza y el relleno del
    catálogo). `meses`: por defecto los de desarrollo de cf01; la historia se lee hasta el último de ellos (los
    pliegues piden un mes por vez, PLAN_PRUEBAS § 35). `bloques`: los bloques de variables del catálogo; `pred`
    tiene que ser su lista (catalogo.predictores). `escala`: la de los montos del catálogo (features.escalar).
    `inyectar`: variables en cero por mes (S01, fabrica.vista_features)."""
    MESES = tuple(meses)
    con = duckdb.connect()
    rotas = vista_features(con, list(MESES), tratamiento, limpieza=limpieza, relleno=relleno, bloques=bloques,
                           escala=escala, inyectar=inyectar)
    tgt = P.leer_target(con, P.rutas_target(RUTAS, MESES), MESES).fetchall()
    clase_de = {(c, m): CLASES[k] for c, m, k in tgt}
    sel = ", ".join(f'CAST("{c}" AS DOUBLE)' for c in pred)
    out = {}
    for m in MESES:
        cli = np.asarray(con.execute(f"SELECT numero_de_cliente FROM f WHERE foto_mes = {m} ORDER BY numero_de_cliente")
                         .fetchnumpy()["numero_de_cliente"])
        cols = con.execute(f"SELECT {sel} FROM f WHERE foto_mes = {m} ORDER BY numero_de_cliente").fetchnumpy()
        X = np.column_stack([np.asarray(cols[k], dtype="float64") for k in cols])
        out[m] = (X, np.array([clase_de[(c, m)] for c in cli], dtype="int8"), cli)
    con.close()
    return out, rotas


def cortar(P_: dict, meta: dict) -> dict:
    """El procedimiento del § 13–14 sobre las predicciones de un ensamble: P_[mes] = matriz semillas × clientes,
    meta[mes] = (clase, clientes). Devuelve las curvas, el minimax, τ, el MVE, la prueba con ρ = 0,33 y el corte
    recomendado, con envíos, ganancia, ganancia máxima suavizada y AUC de BAJA+2 por mes en ese corte."""
    ind = list(range(len(next(iter(P_.values())))))
    c = ens_curvas(P_, meta, ind, True)
    p = peor_de(c)
    f_mm = CE.elegir(p, 0.0)
    tau = CE.tau_ruido(c, f_mm)
    f_mve = CE.elegir(p, tau)
    gsr = {m: G.suavizar(curva_rho(c[m]["g"], 0.33)) for m in MESES}
    arr = lambda f: {str(m): float(1 - gsr[m][G.envios(f, c[m]["n"]) - 1] / np.nanmax(gsr[m])) for m in MESES}  # noqa: E731
    a_mm, a_mve = arr(f_mm), arr(f_mve)
    usar_mve = any(a_mm[m] - a_mve[m] > tau for m in a_mm)
    rec = f_mve if usar_mve else f_mm
    por_mes = {}
    for m in MESES:
        k = G.envios(rec, c[m]["n"])
        ens = P_[m].mean(axis=0)
        por_mes[str(m)] = {"envios": k, "ganancia": float(c[m]["g"][k - 1]),
                           "max_suavizada": float(np.nanmax(c[m]["gs"])),
                           "auc_baja2": round(float(roc_auc_score(meta[m][0] == 2, ens)), 5)}
    return {"curvas": c, "semillas": len(ind), "corte_minimax": f_mm, "tau": tau, "corte_mve": f_mve,
            "arrepentimiento_rho_0_33": {"minimax": a_mm, "mve": a_mve}, "procedimiento": "MVE" if usar_mve else "minimax",
            "corte_recomendado": rec, "por_mes": por_mes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--actualizar", action="store_true", help="escribe cortes y sha256 en catalogo/estrategias_cf01.json")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    cat = K.cargar(K.archivo("cf01"))
    fabricado = json.loads((RUTAS.modelos / "estrategias_cf01.json").read_text(encoding="utf-8"))
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    d, rotas = datos(pred, cat["tratamiento"], cat.get("limpieza"), cat.get("relleno"))
    meta = {m: (d[m][1], d[m][2]) for m in MESES}
    res = {"experimento": "cf01_cortes", "protocolo": "PLAN_PRUEBAS.md § 13–14 (procedimiento de ce02)",
           "tratamiento": cat["tratamiento"], "mascara": {str(k): v for k, v in rotas.items()}, "estrategias": {}}
    for e in fabricado["estrategias"]:
        brazo = "binario" if e["objetivo"] == "binary" else "multiclase_p1"
        P_ = {}
        for m in MESES:
            ps = []
            for mod in e["modelos"]:
                p = lgb.Booster(model_file=str(RUTAS.modelos / mod["archivo"])).predict(d[m][0], num_threads=a.hilos)
                ps.append(p if e["columna_score"] is None else p[:, e["columna_score"]])
            P_[m] = np.vstack(ps)
        r = cortar(P_, meta)
        res["estrategias"][brazo] = {"id": e["id"], **{k: v for k, v in r.items() if k != "curvas"}}
        print(f"{brazo}: minimax {r['corte_minimax']:.5f}, τ {r['tau']:.4f}, MVE {r['corte_mve']:.5f} -> "
              f"{r['corte_recomendado']:.5f} ({r['procedimiento']})", flush=True)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    SALIDA.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if a.actualizar:
        sha = {m["archivo"]: m["sha256"] for e in fabricado["estrategias"] for m in e["modelos"]}
        for e in cat["estrategias"]:
            brazo = "binario" if e["objetivo"] == "binary" else "multiclase_p1"
            r = res["estrategias"][brazo]
            for m in e["modelos"]:
                m["sha256"] = sha[m["archivo"]]
            e["corte"] = {"tipo": "fraccion_clientes", "fraccion": r["corte_recomendado"],
                          "redondeo": "techo(fraccion · n) (evaluacion.ganancia.envios)",
                          "procedimiento": f"{r['procedimiento']} del ensamble de 20 (PLAN_PRUEBAS.md § 13–14) con los "
                                           f"modelos de cf01 y las variables tratadas",
                          "minimax": r["corte_minimax"], "mve": r["corte_mve"], "tau": r["tau"],
                          "fuente": f"resultados/cf01_cortes.json → estrategias.{brazo}.corte_recomendado",
                          "elegido_con": "201908 y 201909 (desarrollo; octubre bloqueado; nada de 2020)"}
        K.archivo("cf01").write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("catalogo/estrategias_cf01.json actualizado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
