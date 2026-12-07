"""H01 — curvas de rondas (PLAN_PRUEBAS.md § 41, puntos 3 a 5). Solo el binario y solo los pliegues de búsqueda.

Curva de un ensamble: M_d (la métrica de banda del § 35) con los primeros k árboles de cada modelo, para cada k de una
grilla. No se entrena un modelo por k: los puntajes crudos se suman entre puntos consecutivos de la grilla
(`predict(start_iteration=…, num_iteration=…, raw_score=True)`) y en cada punto se pasan a probabilidad (sigmoide) y
se promedian entre modelos. Con `gbdt` y sin parada temprana, los primeros k árboles son el modelo de k rondas.

Elección: k* = el k que maximiza V(k) = M_201906(k) + M_201907(k); si empatan, el menor.

Tres modos, uno por etapa (cada uno en su VM y con su archivo de resultados):
  existentes  etapa 1: los 60 modelos del pool de la referencia (300 rondas, ya fabricados), k = 50…300. Diagnóstico.
  largas      etapa 2: la receta de la referencia con 3.000 rondas, 5 semillas nuevas, train completo; k* y H1.
  elegida     final de la etapa 3: la receta con los 4 hiperparámetros de la prueba elegida del estudio
              (resultados/h01_busqueda_estudio.json), R rondas; sus rondas con el train completo (H2).
Los modelos de las etapas 2 y 3 se entrenan como los de la fábrica (dataset_binado, filas_y_pesos, parametros): con
la receta de cf01_m25, todas las bajas y el 25 % de las CONTINUA (una muestra por semilla) con peso 4.

Candado (pliegues.comprobar_busqueda): solo 201906 y 201907, antes de leer ningún dato; las semillas de la curva no son
de ningún brazo ni del pool (comprobar_semillas).

Uso: python -m experimentos.h01_rondas existentes --modelos <dir>/pliegues [--hilos 8]
     python -m experimentos.h01_rondas largas [--hilos 8]
     python -m experimentos.h01_rondas elegida [--hilos 8] [--estudio resultados/h01_busqueda_estudio.json]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np

from entrenamiento import fabrica as F
from evaluacion import pliegues as PL
from experimentos import cf01_cortes as CF
from experimentos import r01_pliegues as R
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

REFERENCIA = "cf01_m25"                      # § 41, punto 0
MESES_BUSQUEDA = PL.BUSQUEDA                 # (201906, 201907)
SEMILLAS_CURVA = tuple(range(20261204, 20261209))   # 5 semillas de las curvas (§ 41, punto 2)
GRILLA_EXISTENTES = (50, 100, 150, 200, 250, 300)
GRILLA_LARGA = (300, 400, 500, 750, 1000, 1500, 2000, 3000)
RESULTADOS = RAIZ / "resultados"
SALIDA = {"existentes": RESULTADOS / "h01_rondas_existentes.json", "largas": RESULTADOS / "h01_rondas_largas.json",
          "elegida": RESULTADOS / "h01_rondas_elegida.json"}
ESTUDIO = RESULTADOS / "h01_busqueda_estudio.json"   # lo escribe experimentos/h01_busqueda


def comprobar_semillas(semillas) -> None:
    """Ninguna semilla de H01 es de los brazos de R01 o R02 ni del pool de la referencia."""
    usadas = set(R.de(PL.SEMILLAS_BRAZO)) | set(R.de(PL.SEMILLAS_POOL)) | set(R.de(PL.SEMILLAS_NUEVAS))
    if set(semillas) & usadas:
        raise ValueError(f"semillas de H01 que ya usan los brazos o el pool: {sorted(set(semillas) & usadas)}")


def curva(modelos, X, es_baja2, clientes, grilla, hilos: int = 8) -> dict[int, float]:
    """{k: M} del ensamble de `modelos` (promedio de probabilidades) con sus primeros k árboles, k de `grilla`. Un
    modelo con menos de k árboles (LightGBM paró antes porque ninguna hoja se podía partir) predice con todos los
    suyos, que es lo que daría entrenarlo k rondas."""
    grilla = [int(k) for k in grilla]
    if grilla != sorted(set(grilla)) or grilla[0] < 1:
        raise ValueError(f"la grilla tiene que ser creciente y sin repetidos: {grilla}")
    suma = {k: np.zeros(len(X)) for k in grilla}
    for b in modelos:
        crudo, desde = np.zeros(len(X)), 0
        for k in grilla:   # los árboles desde..hasta-1, sumados a los anteriores
            hasta = min(k, b.num_trees())
            if hasta > desde:
                crudo = crudo + b.predict(X, start_iteration=desde, num_iteration=hasta - desde, raw_score=True,
                                          num_threads=hilos)
                desde = hasta
            suma[k] += 1 / (1 + np.exp(-crudo))
    return {k: PL.ganancia_banda(suma[k] / len(modelos), es_baja2, clientes) for k in grilla}


def elegir_k(curvas: dict) -> tuple[int, dict]:
    """curvas[d] = {k: M_d(k)}. Devuelve k* (máximo de la suma de los pliegues; empate, el menor) y la suma por k."""
    grillas = {tuple(c) for c in curvas.values()}
    if len(grillas) != 1:
        raise ValueError(f"los pliegues tienen grillas distintas: {grillas}")
    suma = {k: sum(c[k] for c in curvas.values()) for k in grillas.pop()}
    mejor = max(suma.values())
    return min(k for k, v in suma.items() if v == mejor), suma


def renglon(estrategia: dict, semilla: int) -> dict:
    """Lo que la fábrica necesita de un modelo para elegir sus filas y pesos (fabrica.filas_y_pesos)."""
    if estrategia.get("baja3"):
        raise ValueError(f"{estrategia['id']}: H01 no entrena con BAJA+3 (la referencia no la usa)")
    return {"semilla": semilla, "muestreo": estrategia.get("muestreo_continua"),
            "pesos_clase": estrategia.get("pesos_clase"), "baja3": None}


def entrenar(ds: lgb.Dataset, clase: np.ndarray, estrategia: dict, params: dict, semilla: int, rondas: int,
             hilos: int) -> lgb.Booster:
    """Un modelo con la receta de la estrategia (muestreo y pesos, como la fábrica), los `params` dados y `rondas`.
    `ds`: el Dataset binado del train completo (fabrica.dataset_binado), compartido por todas las semillas."""
    fp = F.filas_y_pesos(renglon(estrategia, semilla), clase)
    if fp is not None:   # como fabrica.entrenar: subset del Dataset completo (hereda sus bins) y el peso después
        filas, pesos = fp
        ds = ds.subset(filas).construct()
        ds.set_weight(pesos)
    return lgb.train(F.parametros(params, semilla, "binary", None, hilos), ds, num_boost_round=rondas)


def binario_de(nombre: str) -> tuple[dict, dict]:
    """(catálogo, estrategia binaria) del catálogo versionado."""
    cat = K.cargar(K.archivo(nombre))
    return cat, R.binario(cat)


def predictores(cat: dict) -> list[str]:
    return [c for c, _ in K.predictores(cat)["predictores"]]


def validacion(cat: dict, d: int) -> tuple:
    """(X, es_baja2, clientes) del mes d, con las variables del catálogo y la historia hasta d. Candado antes."""
    PL.comprobar_busqueda(d)
    cat = F.adaptar_a_meses(cat, PL.train_de(d))   # lo que el catálogo aprende del train, con la ventana del pliegue
    datos, _ = CF.datos(predictores(cat), cat.get("tratamiento", "ninguno"), cat.get("limpieza"), cat.get("relleno"),
                        meses=(d,), bloques=K.bloques(cat))
    X, clase, cli = datos[d]
    return X, clase == 2, cli


def entrenamiento(cat: dict, d: int) -> tuple[np.ndarray, np.ndarray]:
    """(X, clase) del train del pliegue d (201903…d−2), como la fábrica. Candado antes."""
    PL.comprobar_busqueda(d)
    meses = PL.train_de(d)
    cat = F.adaptar_a_meses(cat, meses)
    return F.cargar_entrenamiento(predictores(cat), meses, cat.get("tratamiento", "ninguno"), cat.get("limpieza"),
                                  cat.get("relleno"), K.bloques(cat))


def curva_entrenada(cat: dict, e: dict, params: dict, rondas: int, grilla, hilos: int) -> tuple[dict, dict]:
    """Etapas 2 y 3: en cada pliegue de búsqueda, las 5 semillas de la curva con `params` y `rondas`; su curva."""
    curvas, pliegues = {}, {}
    for d in MESES_BUSQUEDA:
        X, clase = entrenamiento(cat, d)
        ds = F.dataset_binado(X, (clase > 0).astype("int8"), predictores(cat), params)
        t = time.perf_counter()
        modelos = [entrenar(ds, clase, e, params, s, rondas, hilos) for s in SEMILLAS_CURVA]
        entrenar_s = time.perf_counter() - t
        del X, ds
        Xv, b2, cli = validacion(cat, d)
        curvas[d] = curva(modelos, Xv, b2, cli, grilla, hilos)
        pliegues[str(d)] = {"train": list(PL.train_de(d)), "filas_train": int(len(clase)), "clientes": int(len(cli)),
                            "baja2": int(b2.sum()), "entrenar_s": round(entrenar_s, 1)}
        print(f"{d}: {len(modelos)} modelos de {rondas} rondas en {entrenar_s:.0f} s", flush=True)
    return curvas, pliegues


def pool_de(carpeta: Path, d: int, pred: list[str]) -> list[lgb.Booster]:
    """Los 60 modelos del pool de la referencia en el pliegue d, comprobados como en r01_pliegues: ventana del
    manifiesto, sha256 de cada archivo, semillas del protocolo y variables del modelo."""
    PL.comprobar_busqueda(d)
    man = json.loads((carpeta / f"estrategias_{REFERENCIA}.json").read_text(encoding="utf-8"))
    PL.comprobar_ventana((man.get("fabrica") or {}).get("meses"), d)
    modelos = R.verificar_modelos(REFERENCIA, carpeta, man, d)
    if [m["semilla"] for m in modelos] != R.de(PL.SEMILLAS_BRAZO) + R.de(PL.SEMILLAS_POOL):
        raise SystemExit(f"{REFERENCIA} en {d}: las semillas no son las 20 del catálogo y las 60 del pool")
    out = []
    for m in modelos[PL.TAM:]:
        b = lgb.Booster(model_file=str(carpeta / m["archivo"]))
        if b.feature_name() != pred:
            raise SystemExit(f"{REFERENCIA} en {d}: {m['archivo']} no tiene las variables de su catálogo")
        out.append(b)
    return out


def resumen(etapa: str, curvas: dict, k: int, suma: dict, **extra) -> dict:
    return {"experimento": "h01_rondas", "protocolo": "PLAN_PRUEBAS.md § 41", "etapa": etapa,
            "referencia": REFERENCIA, "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
            "banda": list(PL.BANDA), **extra,
            "curva": {str(d): {str(k_): v for k_, v in c.items()} for d, c in curvas.items()},
            "suma": {str(k_): v for k_, v in suma.items()}, "k_elegido": k}


def existentes(modelos: Path, hilos: int) -> dict:
    """Etapa 1: la curva de 50 a 300 árboles del pool de la referencia, sin entrenar."""
    cat, _ = binario_de(REFERENCIA)
    curvas, pliegues = {}, {}
    for d in MESES_BUSQUEDA:
        PL.comprobar_busqueda(d)
        pool = pool_de(modelos / str(d) / REFERENCIA, d, predictores(cat))
        X, b2, cli = validacion(cat, d)
        curvas[d] = curva(pool, X, b2, cli, GRILLA_EXISTENTES, hilos)
        pliegues[str(d)] = {"train": list(PL.train_de(d)), "clientes": int(len(cli)), "baja2": int(b2.sum()),
                            "modelos": len(pool)}
    k, suma = elegir_k(curvas)
    return resumen("1: curva sin reentrenar (diagnóstico)", curvas, k, suma, grilla=list(GRILLA_EXISTENTES),
                   semillas=R.de(PL.SEMILLAS_POOL), pliegues=pliegues,
                   sigue_subiendo=bool(suma[GRILLA_EXISTENTES[-1]] > suma[GRILLA_EXISTENTES[-2]]))


def largas(hilos: int) -> dict:
    """Etapa 2: la receta de la referencia con 3.000 rondas; k* y si hay brazo H1 (k* distinto de sus rondas)."""
    cat, e = binario_de(REFERENCIA)
    curvas, pliegues = curva_entrenada(cat, e, e["params"], GRILLA_LARGA[-1], GRILLA_LARGA, hilos)
    k, suma = elegir_k(curvas)
    return resumen("2: curva larga (brazo H1)", curvas, k, suma, grilla=list(GRILLA_LARGA),
                   semillas=list(SEMILLAS_CURVA), params=e["params"], rondas=GRILLA_LARGA[-1], pliegues=pliegues,
                   rondas_de_la_referencia=e["rondas"], hay_brazo=k != e["rondas"])


def grilla_hasta(rondas: int) -> list[int]:
    """La grilla de la etapa 2 recortada a [300, rondas], más `rondas`."""
    return sorted({k for k in GRILLA_LARGA if k <= rondas} | {rondas})


def elegida(hilos: int, estudio: Path = ESTUDIO) -> dict:
    """Final de la etapa 3: las rondas de la prueba elegida con el train completo. Sin elegida, no hay brazo H2."""
    eleccion = json.loads(estudio.read_text(encoding="utf-8"))["elegida"]
    if eleccion is None:
        return {"experimento": "h01_rondas", "protocolo": "PLAN_PRUEBAS.md § 41", "etapa": "3: rondas de la elegida",
                "hay_brazo": False, "motivo": f"la mejor prueba es la de {REFERENCIA}: no hay brazo H2"}
    cat, e = binario_de(REFERENCIA)
    params, rondas = {**e["params"], **eleccion["params"]}, int(eleccion["rondas"])
    curvas, pliegues = curva_entrenada(cat, e, params, rondas, grilla_hasta(rondas), hilos)
    k, suma = elegir_k(curvas)
    return resumen("3: rondas de la elegida (brazo H2)", curvas, k, suma, grilla=grilla_hasta(rondas),
                   semillas=list(SEMILLAS_CURVA), prueba=eleccion["numero"], params=params, rondas=rondas,
                   pliegues=pliegues, estudio={"archivo": mostrar(estudio), "sha256": K.sha256(estudio)},
                   hay_brazo=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("modo", choices=sorted(SALIDA))
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues",
                    help="existentes: carpeta con <mes>/<catálogo>/ por pliegue")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, help="por defecto resultados/h01_rondas_<modo>.json")
    ap.add_argument("--estudio", type=Path, default=ESTUDIO, help="elegida: el resumen del estudio (h01_busqueda)")
    a = ap.parse_args(argv)
    comprobar_semillas(SEMILLAS_CURVA)
    t0 = time.perf_counter()
    res = (existentes(a.modelos, a.hilos) if a.modo == "existentes" else largas(a.hilos) if a.modo == "largas"
           else elegida(a.hilos, a.estudio))
    res["segundos"] = round(time.perf_counter() - t0, 1)
    salida = a.salida or SALIDA[a.modo]
    salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{a.modo}: k elegido {res.get('k_elegido')}; brazo {res.get('hay_brazo', '—')}; en {mostrar(salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
