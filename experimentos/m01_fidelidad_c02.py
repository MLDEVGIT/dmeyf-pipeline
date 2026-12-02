"""M01, tarea 5.4 — control de fidelidad con una comparación de efecto claro (PLAN_PRUEBAS.md § 26).

El control de la tarea 5.1 repitió E02 (BAJA+1 a 0,5 contra 1), que es ruido aun con el train completo, así que su
«no fiel» no decide. Acá se repite la comparación de C02 (§ 24): variables rotas tratadas con «último valor» contra sin
tratar, que en los meses limpios sumó +15,4 M con 5 de 5 semillas. Los cuatro brazos tienen las mismas 20 + 20
semillas, hiperparámetros y rondas; solo cambian el tratamiento y el muestreo:

  régimen    tratado (último valor)    sin tratar
  completo   cf01                      ce02
  muestreo   cf01_m25                  ce02_m25    (todas las bajas, 25 % de CONTINUA con peso 4)

Ninguno se entrena acá (ce02_m25 sale de la fábrica). Cada brazo se predice con sus variables (tratadas o no) y se
evalúa como en la tarea 5.1: evaluacion/comparacion.evaluar_brazo (corte minimax del ensamble con la grilla de E01) en
201908 y 201909. Es fiel si, para cada estrategia y mes, la diferencia del ensamble (tratado − sin tratar) tiene el
mismo signo en los dos regímenes.

Uso: python -m experimentos.m01_fidelidad_c02 [--hilos 8] [--actualizar]
     (--actualizar copia los sha256 de ce02_m25 del manifiesto de la fábrica a su catálogo versionado)
Salida: resultados/m01_fidelidad_c02.json.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from evaluacion import comparacion as C
from experimentos import cf01_cortes as CF
from experimentos import m01_muestreo as M
from experimentos.e01_binario_vs_multiclase import FRACCIONES
from experimentos.m01_fidelidad import resumen
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

REGIMENES = {"completo": ("cf01", "ce02"), "muestreo": ("cf01_m25", "ce02_m25")}
SALIDA = RAIZ / "resultados" / "m01_fidelidad_c02.json"


def tratamiento(cat: dict) -> str:
    return cat.get("tratamiento") or "ninguno"


def actualizar_sha(nombre: str, modelos: Path) -> None:
    """Los sha256 del manifiesto que dejó la fábrica en `modelos`, en el catálogo versionado (solo los vacíos)."""
    hecho = json.loads((modelos / f"estrategias_{nombre}.json").read_text(encoding="utf-8"))
    sha = {m["archivo"]: m["sha256"] for e in hecho["estrategias"] for m in e["modelos"]}
    cat = K.cargar(K.archivo(nombre))
    for e in cat["estrategias"]:
        for m in e["modelos"]:
            if m["sha256"] is None:
                m["sha256"] = sha[m["archivo"]]
    K.archivo(nombre).write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def comparar(ev_t: dict, ev_s: dict) -> dict:
    """Tratado − sin tratar, en el corte de cada brazo: diferencia del ensamble, signo y pareadas por semilla."""
    dif = {m: ev_t["corte"][m]["ganancia"] - ev_s["corte"][m]["ganancia"] for m in ev_t["ensamble"]}
    return {"tratado": resumen(ev_t), "sin_tratar": resumen(ev_s), "diferencia_ensamble": dif,
            "signo": {m: int(np.sign(v)) for m, v in dif.items()},
            "pareadas": C.pareadas(ev_t, ev_s, list(ev_t["ensamble"]))}


def fiel(regimenes: dict) -> dict:
    """Por estrategia: mismo signo en cada mes en los dos regímenes; `todas` si vale para las dos."""
    out = {b: regimenes["completo"][b]["signo"] == regimenes["muestreo"][b]["signo"] for b in regimenes["completo"]}
    out["todas"] = all(out.values())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--actualizar", action="store_true", help="sha256 de ce02_m25 en su catálogo versionado")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    if a.actualizar:
        actualizar_sha("ce02_m25", a.modelos)
    cats = {n: K.cargar(K.archivo(n)) for par in REGIMENES.values() for n in par}
    for n in cats:
        malos = K.verificar(a.modelos, n)
        if malos:
            raise SystemExit(f"{n}: modelos que faltan o no coinciden con el manifiesto: {malos[:5]}")
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    d = {t: CF.datos(pred, t)[0] for t in {tratamiento(c) for c in cats.values()}}
    ref = next(iter(d.values()))
    for t, dt in d.items():   # mismas filas, clientes y clases con y sin tratamiento
        for m in CF.MESES:
            assert np.array_equal(dt[m][1], ref[m][1]) and np.array_equal(dt[m][2], ref[m][2]), (t, m)
    meta = {m: (ref[m][1], ref[m][2]) for m in CF.MESES}
    ev = {}
    for n, cat in cats.items():
        P_ = M.predecir(cat, a.modelos, d[tratamiento(cat)], a.hilos)
        ev[n] = {b: C.evaluar_brazo({m: list(P_[b][m]) for m in CF.MESES}, meta, FRACCIONES) for b in P_}
        print(f"{n} ({tratamiento(cat)}): " + "; ".join(
            f"{b} " + ", ".join(f"{m} {e['corte'][m]['ganancia'] / 1e6:.2f} M" for m in e["ensamble"])
            for b, e in ev[n].items()), flush=True)
    res = {"experimento": "m01_fidelidad_c02", "protocolo": "muestreo-de-continua, tarea 5.4; PLAN_PRUEBAS.md § 24, § 26",
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
           "regimenes_brazos": {r: {"tratado": t, "sin_tratar": s} for r, (t, s) in REGIMENES.items()},
           "fraccion": cats["cf01_m25"]["estrategias"][0]["muestreo_continua"]["fraccion"],
           "regimenes": {r: {b: comparar(ev[t][b], ev[s][b]) for b in ev[t]} for r, (t, s) in REGIMENES.items()}}
    res["fiel"] = fiel(res["regimenes"])
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for r, v in res["regimenes"].items():
        for b, x in v.items():
            print(f"{r} {b}: tratado − sin tratar " + ", ".join(
                f"{m} {y / 1e6:+.2f} M ({x['pareadas'][m]['positivas']} de {len(x['pareadas'][m]['diferencias'])})"
                for m, y in x["diferencia_ensamble"].items()))
    print(f"fiel: {res['fiel']}; resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
