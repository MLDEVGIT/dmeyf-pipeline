"""H01 — búsqueda acotada de hiperparámetros del binario (PLAN_PRUEBAS.md § 41, punto 5), con Optuna.

Espacio (ESPACIO): learning_rate, num_leaves, min_data_in_leaf y feature_fraction; el resto, como la referencia
(cf01_m25). Las rondas no las propone Optuna: R = min(3.000, 60 / learning_rate), redondeado a 100.

Una prueba: en cada pliegue de búsqueda (201906 y 201907), 3 semillas entrenadas con la MUESTRA del train (el 10 % de
las filas, uniforme, sorteado una vez con la semilla 20261204: la misma en todas las pruebas; peso 1) y puntuadas con
el mes de validación completo. min_data_in_leaf está en filas del entrenamiento de un modelo del brazo (M25: todas
las bajas y el 25 % de las CONTINUA); en la muestra vale max(5, round(m · n_muestra / n_receta)). Curva cada 100
rondas (h01_rondas.curva); valor = max_k V(k), V = M_201906 + M_201907.

Estudio: SQLite, TPESampler(seed=20261204), maximizar. Nuevo: encola la prueba de la referencia y la de Abregú, en ese
orden. Relanzado: sigue sin repetir las terminadas (load_if_exists); una prueba que quedó a mitad (RUNNING) se marca
fallida y sus parámetros se vuelven a encolar; el muestreador sigue con la semilla 20261204 + las pruebas
que ya hay (con la misma semilla volvería a sortear lo mismo que al empezar). Tope: 60 pruebas terminadas o 4 horas (la suma de los segundos de las
terminadas, también entre relanzamientos), lo que ocurra primero; al cumplirse no empieza otra. Después de cada
prueba se puede copiar el archivo del estudio (--copiar-a, al bucket).

Elección (elegir): la prueba terminada de mayor valor (empate: la de número menor). Si es la de la referencia, no hay
brazo H2. Sus rondas con el train completo las elige `h01_rondas elegida`.

Salida: resultados/h01_busqueda_estudio.json con todas las pruebas, el motivo del final, la muestra y el sha256 del
estudio. Solo este módulo importa Optuna (requirements.txt: «solo para la búsqueda»); pipeline_competencia02 no.

Uso: python -m experimentos.h01_busqueda --estudio <dir>/h01_estudio.db [--copiar-a gs://…/h01/] [--hilos 8]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import optuna
from optuna.trial import TrialState

from entrenamiento import fabrica as F
from evaluacion import pliegues as PL
from experimentos import h01_rondas as HR
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, gcloud, mostrar

# (mínimo, máximo, escala log, entero) — § 41, punto 5
ESPACIO = {"learning_rate": (0.02, 0.10, True, False), "num_leaves": (16, 255, True, True),
           "min_data_in_leaf": (50, 2000, True, True), "feature_fraction": (0.2, 0.8, False, False)}
ABREGU = {"learning_rate": 0.042, "num_leaves": 36, "min_data_in_leaf": 1855, "feature_fraction": 0.40}
MAX_PRUEBAS = 60
MAX_SEGUNDOS = 4 * 3600
MAX_RONDAS = 3000
FRACCION = 0.10                 # muestra del train para buscar
SEMILLA = 20261204              # muestra y TPESampler
SEMILLAS_PRUEBA = HR.SEMILLAS_CURVA[:3]
MIN_HOJA = 5                    # min_data_in_leaf mínimo en la muestra
PASO = 100                      # la curva de una prueba se lee cada 100 rondas
SALIDA = RAIZ / "resultados" / "h01_busqueda_estudio.json"


def rondas_de(learning_rate: float) -> int:
    """R = min(3.000, 60 / learning_rate), redondeado a 100: 0,05 -> 1.200; 0,02 -> 3.000; 0,10 -> 600."""
    return min(MAX_RONDAS, int(round(60 / learning_rate / PASO)) * PASO)


def muestra(n: int, fraccion: float = FRACCION, semilla: int = SEMILLA) -> np.ndarray:
    """round(fraccion · n) índices de 0..n−1, uniformes y sin reposición, en orden creciente. Solo depende de n, la
    fracción y la semilla: todas las pruebas (y un relanzamiento) usan las mismas filas."""
    return np.sort(np.random.default_rng(semilla).choice(n, size=round(fraccion * n), replace=False))


def filas_de_la_receta(clase: np.ndarray, estrategia: dict) -> int:
    """Filas con que entrena un modelo del brazo: todas las bajas y round(f · n_CONTINUA) (f = 1 sin muestreo)."""
    f = (estrategia.get("muestreo_continua") or {}).get("fraccion", 1)
    return int((clase > 0).sum()) + round(f * int((clase == 0).sum()))


def pliegue(X: np.ndarray, clase: np.ndarray, estrategia: dict, pred: list[str], validacion: tuple) -> dict:
    """Lo que una prueba necesita de un pliegue: el Dataset de la muestra (binado una vez; feature_pre_filter False
    para poder cambiar min_data_in_leaf), la escala de min_data_in_leaf y el mes de validación completo."""
    filas = muestra(len(clase))
    p = estrategia["params"]
    ds = lgb.Dataset(X[filas], label=(clase[filas] > 0).astype("int8"), feature_name=pred, free_raw_data=False,
                     params={"max_bin": p.get("max_bin"), "data_random_seed": p.get("data_random_seed"),
                             "feature_pre_filter": False, "verbosity": -1}).construct()
    return {"ds": ds, "escala": len(filas) / filas_de_la_receta(clase, estrategia), "validacion": validacion,
            "muestra": {"filas": int(len(filas)), "de": int(len(clase)), "sha256_filas": F.huella_filas(filas)}}


def proponer(trial: optuna.Trial) -> dict:
    out = {}
    for nombre, (lo, hi, log, entero) in ESPACIO.items():
        out[nombre] = (trial.suggest_int(nombre, lo, hi, log=log) if entero
                       else trial.suggest_float(nombre, lo, hi, log=log))
    return out


def objetivo(trial: optuna.Trial, pliegues: dict, base: dict, hilos: int) -> float:
    """El valor de una prueba: max_k de M_201906(k) + M_201907(k) del ensamble de 3 semillas (k cada 100 rondas)."""
    p = proponer(trial)
    rondas = rondas_de(p["learning_rate"])
    grilla = range(PASO, rondas + 1, PASO)
    t, curvas = time.perf_counter(), {}
    for d, x in pliegues.items():
        params = {**base, **p, "feature_pre_filter": False,
                  "min_data_in_leaf": max(MIN_HOJA, round(p["min_data_in_leaf"] * x["escala"]))}
        modelos = [lgb.train(F.parametros(params, s, "binary", None, hilos), x["ds"], num_boost_round=rondas)
                   for s in SEMILLAS_PRUEBA]
        curvas[d] = HR.curva(modelos, *x["validacion"], grilla, hilos)
    k, suma = HR.elegir_k(curvas)
    trial.set_user_attr("rondas", rondas)
    trial.set_user_attr("k", k)
    trial.set_user_attr("por_pliegue", {str(d): c[k] for d, c in curvas.items()})
    trial.set_user_attr("muestra", {str(d): x["muestra"]["sha256_filas"] for d, x in pliegues.items()})
    trial.set_user_attr("segundos", round(time.perf_counter() - t, 1))
    print(f"prueba {trial.number}: {p}, R {rondas}, k {k}, valor {suma[k] / 1e6:.2f} M, "
          f"{trial.user_attrs['segundos']:.0f} s", flush=True)
    return suma[k]


def iniciales(base: dict) -> list[tuple[dict, str]]:
    """Las dos pruebas encoladas en un estudio nuevo: la de la referencia y la de Abregú, en ese orden."""
    return [({k: base[k] for k in ESPACIO}, HR.REFERENCIA), (dict(ABREGU), "Abregú")]


def abrir(archivo: Path, base: dict) -> optuna.Study:
    """El estudio del archivo: nuevo, con las pruebas iniciales encoladas; o el de antes, con las pruebas que quedaron a
    mitad marcadas fallidas y vueltas a encolar con sus parámetros."""
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    estudio = optuna.create_study(study_name="h01", storage=f"sqlite:///{archivo}", direction="maximize",
                                  sampler=optuna.samplers.TPESampler(seed=SEMILLA), load_if_exists=True)
    if estudio.trials:   # relanzado: otra semilla del muestreador, o repetiría lo que sorteó al empezar
        estudio.sampler = optuna.samplers.TPESampler(seed=SEMILLA + len(estudio.trials))
    else:
        for params, nombre in iniciales(base):
            estudio.enqueue_trial(params, user_attrs={"inicial": nombre})
    for t in estudio.get_trials(deepcopy=False, states=(TrialState.RUNNING,)):
        estudio.tell(t.number, state=TrialState.FAIL)
        estudio.enqueue_trial(t.params, user_attrs={k: v for k, v in t.user_attrs.items() if k == "inicial"})
    return estudio


def terminadas(estudio: optuna.Study) -> list:
    return estudio.get_trials(deepcopy=False, states=(TrialState.COMPLETE,))


def buscar(archivo: Path, pliegues: dict, base: dict, hilos: int, max_pruebas: int = MAX_PRUEBAS,
           max_segundos: float = MAX_SEGUNDOS, al_terminar=None) -> optuna.Study:
    """Corre las pruebas que faltan hasta el tope de pruebas o de tiempo. `al_terminar(archivo)` después de cada una."""
    estudio = abrir(archivo, base)
    hechas = terminadas(estudio)
    faltan = max_pruebas - len(hechas)
    resto = max_segundos - sum(t.user_attrs["segundos"] for t in hechas)
    if faltan > 0 and resto > 0:
        llamar = [lambda est, t: al_terminar(archivo)] if al_terminar else []
        estudio.optimize(lambda t: objetivo(t, pliegues, base, hilos), n_trials=faltan, timeout=resto,
                         callbacks=llamar, catch=())
    return estudio


def elegir(pruebas: list[dict]) -> dict | None:
    """La prueba terminada de mayor valor (empate: la de número menor); None si es la de la referencia (no hay H2)."""
    hechas = [p for p in pruebas if p["estado"] == "COMPLETE"]
    if not hechas:
        raise ValueError("el estudio no tiene pruebas terminadas")
    mejor = max(hechas, key=lambda p: (p["valor"], -p["numero"]))
    if mejor.get("inicial") == HR.REFERENCIA:
        return None
    return {"numero": mejor["numero"], "params": mejor["params"], "rondas": mejor["rondas"], "valor": mejor["valor"],
            "k_en_la_muestra": mejor["k"]}


def resumen(estudio: optuna.Study, archivo: Path, max_pruebas: int, max_segundos: float, muestras: dict) -> dict:
    pruebas = [{"numero": t.number, "estado": t.state.name, "params": t.params, "valor": t.value,
                "inicial": t.user_attrs.get("inicial"), **{k: t.user_attrs.get(k) for k in
                                                          ("rondas", "k", "por_pliegue", "segundos", "muestra")}}
               for t in estudio.get_trials(deepcopy=False)]
    hechas = [p for p in pruebas if p["estado"] == "COMPLETE"]
    segundos = sum(p["segundos"] for p in hechas)
    return {"experimento": "h01_busqueda", "protocolo": "PLAN_PRUEBAS.md § 41", "referencia": HR.REFERENCIA,
            "optuna": optuna.__version__, "sampler": f"TPESampler(seed={SEMILLA})",
            "espacio": {k: list(v) for k, v in ESPACIO.items()}, "fraccion_muestra": FRACCION,
            "semillas": list(SEMILLAS_PRUEBA), "pliegues": list(PL.BUSQUEDA), "muestra": muestras,
            "topes": {"pruebas": max_pruebas, "segundos": max_segundos},
            "terminadas": len(hechas), "segundos_de_estudio": round(segundos, 1),
            # buscar termina solo por uno de los dos topes (un error se propaga y no escribe resumen)
            "motivo_del_final": "tope de pruebas" if len(hechas) >= max_pruebas else "tope de tiempo",
            "estudio": {"archivo": archivo.name, "sha256": K.sha256(archivo)},
            "pruebas": pruebas, "elegida": elegir(pruebas) if hechas else None}


def copiar_a(destino: str):
    """La función que copia el archivo del estudio al bucket después de cada prueba."""
    return lambda archivo: subprocess.run([gcloud(), "storage", "cp", str(archivo), destino], check=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--estudio", type=Path, required=True, help="archivo SQLite del estudio (se crea o se retoma)")
    ap.add_argument("--copiar-a", help="gs://…/h01/: copia del estudio después de cada prueba")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--max-pruebas", type=int, default=MAX_PRUEBAS)
    ap.add_argument("--max-horas", type=float, default=MAX_SEGUNDOS / 3600)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    HR.comprobar_semillas((*SEMILLAS_PRUEBA, SEMILLA))
    cat, e = HR.binario_de(HR.REFERENCIA)
    pliegues = {}
    for d in HR.MESES_BUSQUEDA:   # candado en cada lectura (h01_rondas.entrenamiento y validacion)
        X, clase = HR.entrenamiento(cat, d)
        pliegues[d] = pliegue(X, clase, e, HR.predictores(cat), HR.validacion(cat, d))
        del X
        print(f"{d}: muestra de {pliegues[d]['muestra']['filas']} filas de {pliegues[d]['muestra']['de']}, "
              f"escala de min_data_in_leaf {pliegues[d]['escala']:.3f}", flush=True)
    max_s = a.max_horas * 3600
    estudio = buscar(a.estudio, pliegues, e["params"], a.hilos, a.max_pruebas, max_s,
                     copiar_a(a.copiar_a) if a.copiar_a else None)
    muestras = {str(d): {**x["muestra"], "escala_min_data_in_leaf": x["escala"]} for d, x in pliegues.items()}
    res = resumen(estudio, a.estudio, a.max_pruebas, max_s, muestras)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{res['terminadas']} pruebas ({res['motivo_del_final']}); elegida: {res['elegida']}; en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
