"""M01 — control de fidelidad del muestreo (design, decisión 6; PLAN_PRUEBAS.md § 26): ¿un experimento entrenado con
el f adoptado llega a la misma conclusión que con el entrenamiento completo?

Se repite E02 (multiclase, BAJA+1 con peso 0,5 contra 1, 5 semillas 20261124–20261128) con el régimen actual
(variables tratadas con «último valor», target versión 2, hiperparámetros de cf01) dos veces:
  - completo:  todas las filas. Peso 1 = los 5 primeros multiclase de cf01 (no se reentrenan);
  - muestreo:  todas las bajas y la fracción f de CONTINUA de cada semilla, con peso 1/f (muestra_continua). Peso 1 =
               los 5 primeros multiclase del brazo adoptado (no se reentrenan).
Los brazos de peso 0,5 se entrenan acá: peso final = peso de la clase × 1/f si es CONTINUA (design, decisión 3),
sobre `Dataset.subset` del Dataset completo (en el régimen completo, el subconjunto son todas las filas).

Medida, igual que E02: evaluacion/comparacion.evaluar_brazo (corte minimax del ensamble con la grilla de E01) en
201908 y 201909. Es fiel si la diferencia del ensamble (peso 0,5 − peso 1) en su corte tiene el mismo signo en cada
mes en los dos regímenes. Si no, el muestreo sirve para el catálogo pero no para comparar brazos.

Uso: python -m experimentos.m01_fidelidad [--catalogo <brazo>] [--hilos 8]   (default: el brazo adoptado)
Salida: los modelos en RUTAS.modelos/m01_fidelidad/ y resultados/m01_fidelidad.json.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np

from entrenamiento import fabrica as F
from evaluacion import comparacion as C
from experimentos import cf01_cortes as CF
from experimentos.e01_binario_vs_multiclase import FRACCIONES
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

PESO_BAJA1 = 0.5
N_SEMILLAS = 5
SALIDA = RAIZ / "resultados" / "m01_fidelidad.json"


def filas_y_pesos(clase: np.ndarray, fraccion: float, semilla: int, peso_baja1: float) -> tuple[np.ndarray, np.ndarray]:
    """Filas del régimen (todas si fraccion = 1) y peso = peso de la clase × 1/f en CONTINUA."""
    if fraccion < 1:
        filas, pesos = F.muestra_continua(clase, fraccion, semilla)
    else:
        filas, pesos = np.arange(len(clase)), np.ones(len(clase))
    return filas, np.where(clase[filas] == F.CLASES["BAJA+1"], pesos * peso_baja1, pesos)


def entrenar(e: dict, X, clase, pred, fraccion: float, carpeta: Path, hilos: int) -> tuple[list[dict], list[Path]]:
    """Los N_SEMILLAS multiclase con BAJA+1 a PESO_BAJA1 en el régimen `fraccion`; reanuda por archivo."""
    completo = lgb.Dataset(X, label=clase, feature_name=pred, free_raw_data=False,
                           params={"max_bin": e["params"]["max_bin"], "data_random_seed": e["params"]["data_random_seed"],
                                   "verbosity": -1}).construct()
    out, rutas = [], []
    for m in e["modelos"][:N_SEMILLAS]:
        ruta = carpeta / f"semilla_{m['semilla']}.txt"
        rutas.append(ruta)
        info = {"semilla": m["semilla"], "archivo": mostrar(ruta)}
        if not ruta.exists():
            ruta.parent.mkdir(parents=True, exist_ok=True)
            t = time.perf_counter()
            filas, pesos = filas_y_pesos(clase, fraccion, m["semilla"], PESO_BAJA1)
            ds = completo.subset(filas).construct()
            ds.set_weight(pesos)               # después de construct (ver entrenamiento/fabrica.py)
            b = lgb.train(F.parametros(e["params"], m["semilla"], "multiclass", 3, hilos), ds,
                          num_boost_round=e["rondas"])
            tmp = ruta.with_name(ruta.name + f".tmp-{os.getpid()}")
            b.save_model(str(tmp))
            os.replace(tmp, ruta)
            info.update({"entrenar_s": round(time.perf_counter() - t, 1), "filas": int(len(filas)),
                         "suma_pesos": float(pesos.sum())})
        info["sha256"] = F.sha256(ruta)
        out.append(info)
        print(f"  {info['archivo']}: {info.get('entrenar_s', 'reanudado')}", flush=True)
    return out, rutas


def preds(rutas: list[Path], d: dict, hilos: int) -> dict:
    return {m: [lgb.Booster(model_file=str(r)).predict(d[m][0], num_threads=hilos)[:, 2] for r in rutas]
            for m in CF.MESES}


def resumen(ev: dict) -> dict:
    return {"fraccion": ev["corte"]["fraccion"], "transferencia_peor_caso": ev["transferencia_peor_caso"],
            **{m: {k: ev["corte"][m][k] for k in ("envios", "ganancia", "por_semilla")} for m in ev["ensamble"]}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--catalogo", default=None,
                    help="brazo cuyo multiclase es el peso 1 del régimen muestreo (default: el que adopta "
                         "resultados/m01_muestreo.json)")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    if a.catalogo is None:
        a.catalogo = json.loads((RAIZ / "resultados" / "m01_muestreo.json").read_text(encoding="utf-8"))["decision"]["adopta"]
        if a.catalogo is None:
            raise SystemExit("M01 no adoptó ningún f: no hay control de fidelidad que hacer")
    cat = {"completo": K.cargar(K.archivo("cf01")), "muestreo": K.cargar(K.archivo(a.catalogo))}
    multi = {r: next(e for e in c["estrategias"] if e["objetivo"] == "multiclass") for r, c in cat.items()}
    f = multi["muestreo"]["muestreo_continua"]["fraccion"]
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    trat = cat["completo"]["tratamiento"]
    X, clase = F.cargar_entrenamiento(pred, tratamiento=trat)
    res = {"experimento": "m01_fidelidad", "protocolo": "PLAN_PRUEBAS.md § 25–26 (design, decisión 6)",
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "tratamiento": trat,
           "peso_baja1": PESO_BAJA1, "fraccion": f, "catalogo_muestreo": a.catalogo, "regimenes": {}}
    d, _ = CF.datos(pred, trat)
    meta = {m: (d[m][1], d[m][2]) for m in CF.MESES}
    carpeta = {"completo": "completo_baja1_p05", "muestreo": f"{a.catalogo}_baja1_p05"}   # una por f
    for reg, fr in (("completo", 1.0), ("muestreo", f)):
        print(f"{reg} (f = {fr:g}): peso de BAJA+1 = {PESO_BAJA1}", flush=True)
        nuevos, rutas05 = entrenar(multi[reg], X, clase, pred, fr, a.modelos / "m01_fidelidad" / carpeta[reg], a.hilos)
        p1 = [a.modelos / m["archivo"] for m in multi[reg]["modelos"][:N_SEMILLAS]]
        sha = {m["archivo"]: m["sha256"] for m in multi[reg]["modelos"][:N_SEMILLAS]}
        malos = [str(r) for r in p1 if F.sha256(r) != sha[str(r.relative_to(a.modelos))]]
        if malos:
            raise SystemExit(f"modelos de peso 1 distintos del manifiesto: {malos}")
        ev1 = C.evaluar_brazo(preds(p1, d, a.hilos), meta, FRACCIONES)
        ev05 = C.evaluar_brazo(preds(rutas05, d, a.hilos), meta, FRACCIONES)
        dif = {m: ev05["corte"][m]["ganancia"] - ev1["corte"][m]["ganancia"] for m in ev1["ensamble"]}
        res["regimenes"][reg] = {"fraccion": fr, "peso_1": resumen(ev1), "peso_05": resumen(ev05),
                                 "modelos_peso_05": nuevos, "diferencia_ensamble": dif,
                                 "signo": {m: int(np.sign(v)) for m, v in dif.items()},
                                 "pareadas": C.pareadas(ev05, ev1, list(ev1["ensamble"]))}
        print(f"  diferencia del ensamble 0,5 − 1: " + ", ".join(f"{m} {v / 1e6:+.2f} M" for m, v in dif.items()))
    s = {r: v["signo"] for r, v in res["regimenes"].items()}
    res["fiel"] = s["completo"] == s["muestreo"]
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"fiel: {res['fiel']} ({s}); resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
