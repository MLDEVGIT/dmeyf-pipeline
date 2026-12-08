"""TR01 (a) — tiempo del reentrenamiento con la ventana más larga de la clase y cantidad de semillas N
(PLAN_PRUEBAS.md § 47, cambio todos-los-meses). Solo mide el reloj: los modelos no se puntúan y se borran.

La ventana más larga que va a procesar la clase es la de 202009: 201903–202007, 17 meses. Para no tocar 202007 en
adelante (reservados), se arma una ventana sintética del mismo tamaño:
    201903–202004 (14 meses, la más larga que permite el ensayo; leídos con reajuste.cargar, el código del proceso hijo)
    + las filas de 202002, 202003 y 202004 repetidas como si fueran tres meses más, cada una con un EXTRA (3 %) de filas
      más (copias de filas del mismo mes, sorteadas con SEMILLA_EXTRA): lo que creció la cartera entre 202001 y 202006,
      ≈ 7 % en seis meses, extrapolado.
Con esa ventana y la receta del reajuste de la carpeta (reajuste.datos_de_la_semilla y un_modelo, los del proceso
hijo), hasta MAX_SEMILLAS semillas:
    f₁₇ = (lectura de los 14 meses) · n₁₇ / n₁₄ + armar el Dataset binado de los 17
    t₁₇ = la media del tiempo por semilla
    pico de memoria de este proceso (como el del hijo: la matriz de la ventana y el Dataset).
Con T_antes y T_después medidos en una carpeta que corrió un mes (--antes, --despues) y el plazo vigente
plazo = min(PLAZO_TOPE, 900 − T_después − reajuste.RESERVA_S):
    N = min(30, ⌊(0,90·(plazo − T_antes) − f₁₇) / t₁₇⌋)          (§ 47, corregido el 7-dic antes de medir)
Si N < MIN_SEMILLAS (5), el reentrenamiento no entra como recomendación: `entra` es falso y el activo es el estático.
N lo fija el tiempo, nunca una ganancia; se escribe en el § 48 y en docs/tiempos.md y se deriva cf01_m25_t10_rj con N
ANTES del ensayo (catalogo.tiempo_de_tr01 lee resultados/tr01_tiempo.json).

Entrada: --ejecucion, una carpeta preparada con --hasta 202006 y el catálogo con reajuste (guarda las variables de
201903–202006 al prepararse); el mes «actual» de cargar es el archivo de 202006 de su historia (madura la clase de 202004).
Como N todavía no se sabe, esa carpeta usa el catálogo derivado en la VM con `--semillas 10` (scripts/tr01_vm.sh; ese
archivo no se commitea): la receta es la misma con cualquier N, y las semillas medidas son sus primeras.

--fraccion F (MB01, PLAN_PRUEBAS.md § 49, punto 6): la misma medición con el muestreo de CONTINUA de la receta pisado
a f = F y peso 1/F (receta_medida), solo para el reloj: la carpeta y su catálogo no cambian. Con F = 0,10 da f₁₇′, t₁₇′
y N′ (el N del resumen). El resumen dice además la receta medida y las filas de cada semilla, y su `protocolo` es el
de MB01. Con o sin la opción, el resumen trae los tres estadísticos del tiempo por semilla (`t17_s`: media, que es
t₁₇, mediana y máximo), que el § 49, punto 6, informa para las dos recetas; sin la opción, lo demás es lo de siempre.

Uso: python -m experimentos.tr01_tiempo --ejecucion <carpeta> --antes 31 --despues 90 [--semillas 10] [--hilos 8]
     python -m experimentos.tr01_tiempo --ejecucion <carpeta> --medido-en <carpeta que corrió 202001 con plazo 0>
     python -m experimentos.tr01_tiempo --ejecucion <carpeta> --medido-en <carpeta> --fraccion 0.10 --salida <json>
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import time
from pathlib import Path

import duckdb
import numpy as np

from entrenamiento import fabrica as F
from pipeline_competencia02 import reajuste as R
from pipeline_competencia02.comun import HILOS, Entorno
from pipeline_competencia02.config import RAIZ, mostrar

MES = 202006                          # el último mes del ensayo: su ventana es 201903–202004 (14 meses)
REPETIDOS = (202002, 202003, 202004)  # los tres meses que se repiten como si fueran 202005–202007
EXTRA = 0.03                          # filas de más en cada mes repetido
SEMILLA_EXTRA = 20261207              # el sorteo de las filas de más (solo reloj)
MESES_CLASE = 17                      # la ventana de 202009: 201903–202007
MAX_SEMILLAS = 10
MAXIMO, MIN_SEMILLAS, FRACCION = 30, 5, 0.90   # N = min(MAXIMO, ⌊(FRACCION·(plazo − T_antes) − f) / t⌋), mínimo 5
PLAZO_TOPE = 780   # 900 − RESERVA_S: sin tope propio; manda 900 − T_después − RESERVA_S (§ 47, 7-dic)
SALIDA = RAIZ / "resultados" / "tr01_tiempo.json"


def plazo_vigente(despues: float) -> float:
    """El plazo que aplicaría reajuste.plazo_efectivo en un mes que tarda `despues` s después del reajuste."""
    return max(0.0, min(PLAZO_TOPE, R.LIMITE_S - despues - R.RESERVA_S))


def semillas_que_entran(plazo: float, antes: float, fijo: float, por_semilla: float) -> int:
    """N = min(30, ⌊(0,90·(plazo − T_antes) − f₁₇) / t₁₇⌋), sin bajar de 0. El mínimo (5) lo decide quien lo usa."""
    return max(0, min(MAXIMO, math.floor((FRACCION * (plazo - antes) - fijo) / por_semilla)))


def antes_y_despues(raiz: Path, mes: int) -> tuple[float, float]:
    """T_antes y T_después de un mes que la carpeta corrió con el reajuste sin intentar (DMEYF_REAJUSTE_PLAZO_S=0):
    T_antes = las etapas hasta el reajuste (reajuste.ETAPAS_ANTES, del reporte del mes) y T_después = el total desde
    la entrada menos eso, como reajuste.despues_medido."""
    t = json.loads((Path(raiz) / "diagnosticos" / str(mes) / "reporte.json").read_text(encoding="utf-8"))["tiempos"]
    est = json.loads((Path(raiz) / "registro" / "meses" / f"{mes}.json").read_text(encoding="utf-8"))
    antes = sum(float(t.get(k) or 0) for k in R.ETAPAS_ANTES)
    return round(antes, 1), round(float(est["total_desde_entrada_s"]) - antes, 1)


def receta_medida(receta: dict, fraccion: float | None) -> dict:
    """La receta con que se mide el reloj: la de la carpeta o, con `fraccion`, la misma con el muestreo de CONTINUA
    pisado a f = fraccion y peso 1/fraccion (MB01). Nada más cambia: params, rondas, semillas y ventana."""
    if fraccion is None:
        return receta
    return {**receta, "muestreo_continua": {**(receta.get("muestreo_continua") or {}),
                                            "fraccion": fraccion, "peso": 1 / fraccion}}


def ventana_sintetica(X: np.ndarray, etiqueta: np.ndarray, por_mes: dict, repetidos=REPETIDOS, extra: float = EXTRA,
                      semilla: int = SEMILLA_EXTRA) -> tuple[np.ndarray, np.ndarray, dict]:
    """X y etiqueta de la ventana real (filas por mes, en orden) más las de `repetidos` copiadas al final como tres
    meses más, cada una con round(extra · n) filas de más del mismo mes (sorteadas sin reposición). Solo para el reloj."""
    inicio, rangos = 0, {}
    for m, c in por_mes.items():   # cargar ordena por mes y cliente: cada mes es un bloque contiguo
        rangos[int(m)] = (inicio, inicio + c["filas"])
        inicio += c["filas"]
    rng = np.random.default_rng(semilla)
    bloques = [np.arange(len(etiqueta))]
    for m in repetidos:
        a, b = rangos[m]
        bloques.append(np.arange(a, b))
        bloques.append(np.sort(rng.choice(np.arange(a, b), size=round(extra * (b - a)), replace=False)))
    filas = np.concatenate(bloques)
    return X[filas], etiqueta[filas], {"meses_reales": len(por_mes), "repetidos": list(repetidos), "extra": extra,
                                       "filas_reales": int(len(etiqueta)), "filas": int(len(filas))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ejecucion", type=Path, required=True, help="carpeta preparada hasta 202006 con el catálogo")
    ap.add_argument("--antes", type=float, help="T_antes medido: etapas hasta el reajuste (s)")
    ap.add_argument("--despues", type=float, help="T_después medido: de la inferencia al final (s)")
    ap.add_argument("--medido-en", type=Path, metavar="CARPETA",
                    help="en vez de --antes y --despues: una carpeta que corrió 202001 con el reajuste en plazo 0")
    ap.add_argument("--semillas", type=int, default=MAX_SEMILLAS, help=f"cuántas semillas medir (hasta {MAX_SEMILLAS})")
    ap.add_argument("--hilos", type=int, default=HILOS)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--fraccion", type=float, metavar="F",
                    help="pisa el muestreo de CONTINUA de la receta (f = F, peso 1/F) solo para el reloj (MB01)")
    a = ap.parse_args(argv)
    if a.fraccion is not None and not 0 < a.fraccion <= 1:
        ap.error("--fraccion entre 0 (excluido) y 1")
    if a.medido_en:
        a.antes, a.despues = antes_y_despues(a.medido_en, 202001)
    if a.antes is None or a.despues is None:
        ap.error("hacen falta --antes y --despues, o --medido-en")
    if not 1 <= a.semillas <= MAX_SEMILLAS:
        ap.error(f"--semillas entre 1 y {MAX_SEMILLAS}")
    env = Entorno(a.ejecucion.resolve())
    cat = json.loads((env.raiz / "modelos" / "estrategias.json").read_text(encoding="utf-8"))
    e = R.estrategia(cat)
    if e is None:
        raise SystemExit("el catálogo de la carpeta no tiene una estrategia de reajuste")
    receta, meses = receta_medida(e["receta"], a.fraccion), R.ventana(MES, e["receta"])
    if len(receta["semillas"]) < a.semillas:   # la carpeta de medir se prepara con el catálogo derivado con 10
        raise SystemExit(f"la receta de la carpeta tiene {len(receta['semillas'])} semillas; se piden {a.semillas}")
    pred = [c for c, _ in json.loads((env.raiz / "modelos" / "predictores.json").read_text(encoding="utf-8"))
            ["predictores"]]
    t0 = time.perf_counter()
    con = duckdb.connect()
    try:
        con.execute(f"SET threads = {a.hilos}")
        X14, y14, por_mes = R.cargar(con, env, MES, meses, receta, env.raiz / "historia" / f"foto_mes={MES}.parquet",
                                     pred)
    finally:
        con.close()
    lectura_14 = time.perf_counter() - t0
    X, y, sintetica = ventana_sintetica(X14, y14, por_mes)
    del X14
    if sintetica["meses_reales"] + len(REPETIDOS) != MESES_CLASE:
        raise SystemExit(f"la ventana sintética tiene {sintetica['meses_reales'] + len(REPETIDOS)} meses, no "
                         f"{MESES_CLASE}: {meses}")
    t = time.perf_counter()
    datos = F.dataset_binado(X, y, pred, receta["params"])
    dataset_s = time.perf_counter() - t
    fijo = lectura_14 * sintetica["filas"] / sintetica["filas_reales"] + dataset_s
    trabajo = env.raiz / "tmp" / f"tr01_tiempo_{int(time.time())}"
    trabajo.mkdir(parents=True)
    try:
        modelos = []
        for s in receta["semillas"][:a.semillas]:
            modelos.append(R.un_modelo(datos, y, receta, s, e["objetivo"], a.hilos, trabajo, "tr01"))
            print(f"  semilla {s}: {modelos[-1]['entrenar_s']} s", flush=True)
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)   # solo para el reloj
    por_semilla = float(np.mean([m["entrenar_s"] for m in modelos]))
    plazo = plazo_vigente(a.despues)
    n = semillas_que_entran(plazo, a.antes, fijo, por_semilla)
    tiempos = [m["entrenar_s"] for m in modelos]
    protocolo = "PLAN_PRUEBAS.md § 47, TR01 (a)"
    if a.fraccion is not None:
        protocolo += f"; con --fraccion {a.fraccion:g}: PLAN_PRUEBAS.md § 49, MB01 paso 1 (solo reloj)"
    res = {"experimento": "tr01_tiempo", "protocolo": protocolo,
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "carpeta": mostrar(env.raiz),
           "estrategia": e["id"], "ventana": {"leida": meses, **sintetica, "meses": MESES_CLASE,
                                              "como_la_de": "202009 (201903–202007)"},
           "lectura_14_s": round(lectura_14, 1), "dataset_s": round(dataset_s, 1), "fijo_s": round(fijo, 1),
           "por_semilla": tiempos, "s_por_semilla": round(por_semilla, 1),
           "t17_s": {"media": round(por_semilla, 1), "mediana": round(float(np.median(tiempos)), 1),
                     "maximo": max(tiempos)},   # § 49, punto 6: los tres, para M25 y para f = 0,10
           "pico_memoria_mb": R.pico_memoria_mb(), "hilos": a.hilos, "antes_s": a.antes, "despues_s": a.despues,
           "plazo_s": plazo, "N": n, "minimo": MIN_SEMILLAS, "entra": n >= MIN_SEMILLAS,
           "mes_estimado_s": round(a.antes + fijo + n * por_semilla + a.despues, 1),
           "formula": f"N = min({MAXIMO}, ⌊({FRACCION:.2f}·(plazo − T_antes) − f₁₇) / t₁₇⌋)".replace(".", ",")}
    if a.fraccion is not None:   # MB01: qué receta se midió (§ 49, punto 6)
        res["receta_medida"] = {"muestreo_continua": receta["muestreo_continua"],
                                "de_la_carpeta": (e["receta"].get("muestreo_continua") or {}).get("fraccion"),
                                "filas_por_semilla": [m.get("muestra", {}).get("filas") for m in modelos],
                                "protocolo": "PLAN_PRUEBAS.md § 49, MB01 paso 1 (solo reloj)"}
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(("" if a.fraccion is None else f"receta con f = {a.fraccion:g} (solo reloj): ")
          + f"f₁₇ {fijo:.1f} s, t₁₇ {por_semilla:.1f} s, plazo {plazo:g} s: N = {n} "
          f"({'entra' if res['entra'] else 'NO entra: el activo es el estático'}); resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
