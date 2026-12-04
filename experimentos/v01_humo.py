"""V01 — prueba de humo (PLAN_PRUEBAS.md § 38): que la fábrica y el evaluador funcionan de punta a punta con un
catálogo con bloques de variables, antes de lanzar los brazos.

Fabrica UNA semilla del binario del catálogo en el pliegue de 201906 (train 201903–201904) con el comando de siempre
(`entrenamiento.fabrica --primeros 1`), arma el manifiesto de esa semilla como lo arma la fábrica y la puntúa con
`r01_pliegues.puntajes` (candado de la ventana, sha256, lista de variables, nombres del modelo, variables del mes y
predicción). Todo en la carpeta que se le pasa, que es descartable: no toca la carpeta de pliegues ni el bucket.
NO calcula ni imprime ganancia: ningún número de un brazo se mira antes de la corrida del protocolo.

Uso: python -m experimentos.v01_humo --catalogo cf01_vt --carpeta <dir vacío> [--hilos 8]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from entrenamiento import fabrica as F
from evaluacion import pliegues as PL
from experimentos import r01_pliegues as R
from pipeline_competencia02 import catalogo as K

PLIEGUE = 201906   # el más corto


def manifiesto_de_una(nombre: str, meses, hechos: list[dict]) -> dict:
    """El manifiesto que escribiría la fábrica, con solo los modelos de `hechos` (--primeros no lo escribe)."""
    cat = F.adaptar_a_meses(F.solo_objetivo(K.cargar(K.archivo(nombre)), "binary"), meses)
    archivos = {h["archivo"] for h in hechos}
    for e in cat["estrategias"]:
        e["modelos"] = [m for m in e["modelos"] if m["archivo"] in archivos]
    return F.manifiesto(cat, hechos, nombre, meses=meses)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--catalogo", required=True)
    ap.add_argument("--carpeta", type=Path, required=True)
    ap.add_argument("--hilos", type=int, default=8)
    a = ap.parse_args(argv)
    meses = PL.train_de(PLIEGUE)
    F.main(["--catalogo", a.catalogo, "--objetivo", "binary", "--primeros", "1", "--modelos", str(a.carpeta),
            "--hilos", str(a.hilos), "--meses", *map(str, meses)])
    informe = json.loads((a.carpeta / f"fabrica_{a.catalogo}_primeros1.json").read_text(encoding="utf-8"))
    man = manifiesto_de_una(a.catalogo, meses, informe["resultado"])
    (a.carpeta / f"estrategias_{a.catalogo}.json").write_text(json.dumps(man), encoding="utf-8")
    t = time.perf_counter()
    P_, es_baja2, clientes, _ = R.puntajes(a.catalogo, a.carpeta, PLIEGUE, {}, a.hilos)
    ok = bool(P_.shape == (1, len(clientes)) and np.isfinite(P_).all() and P_.min() >= 0 and P_.max() <= 1)
    print(json.dumps({"humo": a.catalogo, "pliegue": PLIEGUE, "train": list(meses), "bloques": list(K.bloques(man)),
                      "variables": man["fabrica"]["variables"]["n"], "carga_train_s": informe.get("carga_s"),
                      "entrenar_s_por_semilla": informe["resultado"][0].get("entrenar_s"),
                      "variables_del_mes_y_puntaje_s": round(time.perf_counter() - t, 1),
                      "clientes": int(len(clientes)), "puntajes_entre_0_y_1": ok}, ensure_ascii=False), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
