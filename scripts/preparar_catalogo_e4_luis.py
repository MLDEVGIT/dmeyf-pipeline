#!/usr/bin/env python3
"""Calcula poda 95% en 201903-201910, fabrica cf02_e4_luis y deriva cf02_e4_luis_rj."""
from __future__ import annotations
import json, os, time
from pathlib import Path
import lightgbm as lgb
import numpy as np
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RUTAS
from entrenamiento import fabrica as F

MESES = K.MESES_T10
HILOS = os.cpu_count() or 8


def main():
    t0 = time.perf_counter()
    cat_tmp = {"variables": {"bloques": ["fe_pdf"]}}
    predictores = [c for c, _ in K.predictores(cat_tmp)["predictores"]]
    print(f"[1/4] Cargando entrenamiento 201903-201910 con fe_pdf ({len(predictores)} vars) ...", flush=True)
    X, clase = F.cargar_entrenamiento(predictores, meses=MESES, tratamiento="ultimo_valor", bloques=("fe_pdf",))

    print("[2/4] Calculando poda 95% por gain en 201903-201910 (3 semillas) ...", flush=True)
    etiqueta = (clase > 0).astype("int8")
    p_base = {"objective": "binary", "learning_rate": 0.05, "num_leaves": 63, "min_data_in_leaf": 200,
              "feature_fraction": 0.5, "max_bin": 255, "data_random_seed": 1, "deterministic": True,
              "force_col_wise": True, "verbosity": -1}
    base_ds = F.dataset_binado(X, etiqueta, predictores, p_base)
    gains = np.zeros(len(predictores), dtype=np.float64)
    for s in (20261124, 20261125, 20261126):
        filas, pesos = F.filas_y_pesos(
            {"muestreo": {"fraccion": 0.25, "peso": 4.0}, "pesos_clase": {"CONTINUA": 1, "BAJA+1": 0.4, "BAJA+2": 1}, "semilla": s},
            clase,
        )
        ds = base_ds.subset(filas).construct()
        ds.set_weight(pesos)
        m = lgb.train({**p_base, "seed": s, "num_threads": HILOS}, ds, num_boost_round=250)
        gains += m.feature_importance(importance_type="gain")
    orden = np.argsort(-gains)
    acum = np.cumsum(gains[orden]) / (gains.sum() + 1e-12)
    idx = np.sort(orden[:max(220, int(np.searchsorted(acum, 0.95) + 1))])
    incluidas = [predictores[i] for i in idx]
    poda_path = K.RAIZ / "catalogo" / "poda95_e4_luis.json"
    poda_path.write_text(json.dumps({"meses": list(MESES), "umbral": 0.95, "n": len(incluidas), "incluidas": incluidas}, indent=2) + "\n", encoding="utf-8")
    print(f"      Poda 95% guardada: {len(incluidas)}/{len(predictores)} variables -> {poda_path.name}", flush=True)

    print("[3/4] Derivando y fabricando modelos estaticos cf02_e4_luis (8 bin + 5 multi) ...", flush=True)
    cat = K.derivar("cf02_e4_luis")
    renglones = F.plan(cat)
    hechos = F.entrenar(renglones, X, clase, predictores, RUTAS.modelos, HILOS,
                        al_terminar=lambda info: print(f"  {info['archivo']}: {info.get('entrenar_s', 0)}s ({info['origen']})", flush=True))
    shas = {h["archivo"]: h["sha256"] for h in hechos}
    for e in cat["estrategias"]:
        for m in e["modelos"]:
            m["sha256"] = shas[m["archivo"]]
    K.validar(cat)
    K.archivo("cf02_e4_luis").write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    print("[4/4] Derivando catalogo de reajuste cf02_e4_luis_rj ...", flush=True)
    K.derivar_reajuste_recomendado("cf02_e4_luis_rj", semillas=8, plazo_s=780)
    print(f"[OK] Catalogo cf02_e4_luis_rj listo en {time.perf_counter() - t0:.1f}s!", flush=True)


if __name__ == "__main__":
    main()
