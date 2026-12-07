"""W01 — largo de la ventana de train, descriptiva (PLAN_PRUEBAS.md § 47, cambio todos-los-meses). No entra en
ninguna regla y no elige nada: la ventana del catálogo estático (201903–201910) es la de la decisión del 7-dic.

Pregunta: en 201910, que nadie usó para elegir el largo de la ventana, ¿rinde más el train largo que uno corto y
reciente? Se compara la receta de cf01_m25 con las 20 semillas de la fila 0b (cf01_m25_s2, 20261224–20261243) entrenada
con tres ventanas que terminan en 201908 (d − 2):

    201907–201908 (2 meses)   201905–201908 (4 meses)   201903–201908 (6 meses: la fila 0b de TM01)

Para cada una: M_201910, su diferencia con R_201910 (la referencia de seis meses del pool, de la etapa 1 de TM01) y las
diferencias entre ventanas, con σ_201910 como escala (comparten semillas: es una escala, no una prueba). Si la ventana
corta rinde más que la larga por más de 2·σ_201910, `riesgo` lo dice: se escribe como riesgo del catálogo y de la
recomendación, y la ventana no cambia. Además, sin fabricar nada, la diagonal de los cinco pliegues (R_d con 2 a 6
meses de train), sabiendo que cada pliegue valida otro mes.

Candado propio (comprobar_ventana): el mes es 201910, la ventana son meses consecutivos que terminan en 201908 y empiezan
en 201903 o después; si no, termina antes de leer la clase.

Entrada: --modelos con <inicio>-<fin>/cf01_m25_s2/ (las dos ventanas cortas, de la fábrica con --meses) y la carpeta del
pliegue de 201910 de TM01 (--pliegue, con cf01_m25_s2/). Salida: resultados/w01_ventanas.json.

Uso: python -m experimentos.w01_ventanas --modelos <dir>/ventanas --pliegue <dir>/pliegues/201910 [--hilos 8]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from evaluacion import pliegues as PL
from evaluacion.particiones import mes_mas
from experimentos import r01_pliegues as R
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

MES = 201910
CATALOGO = "cf01_m25_s2"   # la receta de cf01_m25 con las 20 semillas de la fila 0b
VENTANAS = ((201907, 201908), (201905, 201908), (201903, 201908))   # 2, 4 y 6 meses; la de 6 es la del pliegue
ETAPA_1 = RAIZ / "resultados" / "tm01_etapa1.json"
SALIDA = RAIZ / "resultados" / "w01_ventanas.json"


def meses_de(inicio: int, fin: int) -> tuple[int, ...]:
    out, m = [], inicio
    while m <= fin:
        out.append(m)
        m = mes_mas(m, 1)
    return tuple(out)


def comprobar_ventana(train, d: int) -> tuple[int, ...]:
    """Candado de W01: d es 201910 y el train son meses consecutivos de 201903 (o después) a d − 2. Si no,
    PermissionError. Corre antes de leer la clase."""
    if d != MES:
        raise PermissionError(f"W01 solo mide en {MES}; pide {d}")
    if not train:
        raise PermissionError(f"{d}: el manifiesto no dice con qué meses se entrenó")
    train = tuple(int(m) for m in train)
    if train[-1] != mes_mas(d, -2) or train[0] < PL.PRIMER_MES_TRAIN or train != meses_de(train[0], train[-1]):
        raise PermissionError(f"{d}: train {train}; tiene que ser consecutivo, de {PL.PRIMER_MES_TRAIN} o después "
                              f"hasta {mes_mas(d, -2)} (t + 2 ≤ {d})")
    return train


def lectura(metrica: dict, r_201910: float, sigma: float, k: float = PL.K) -> dict:
    """metrica[(inicio, fin)] = M_201910 de cada ventana. Diferencias con R_201910 y entre ventanas (en σ_201910), y
    `riesgo`: alguna ventana más corta rinde más que la más larga por más de k·σ_201910."""
    larga = max(metrica, key=lambda v: len(meses_de(*v)))
    nombre = lambda v: f"{v[0]}-{v[1]}"  # noqa: E731
    por_ventana = {nombre(v): {"meses": len(meses_de(*v)), "M_201910": m, "contra_R_201910": m - r_201910,
                               "contra_la_larga": m - metrica[larga], "en_sigmas": (m - metrica[larga]) / sigma}
                   for v, m in sorted(metrica.items(), key=lambda x: len(meses_de(*x[0])))}
    cortas = [nombre(v) for v in metrica if v != larga and metrica[v] - metrica[larga] > k * sigma]
    return {"ventanas": por_ventana, "larga": nombre(larga), "sigma_201910": sigma, "R_201910": r_201910,
            "riesgo": bool(cortas), "cortas_que_rinden_mas": cortas,
            "nota": ("descriptiva: comparten semillas, así que σ_201910 es una escala y no una prueba; no cambia la "
                     "ventana del catálogo (decisión del 7-dic)")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "ventanas",
                    help="carpeta con <inicio>-<fin>/cf01_m25_s2/ de las ventanas cortas")
    ap.add_argument("--pliegue", type=Path, default=RUTAS.modelos / "pliegues" / str(MES),
                    help="carpeta del pliegue de 201910 de TM01, con cf01_m25_s2/ (la ventana de seis meses)")
    ap.add_argument("--etapa-1", type=Path, default=ETAPA_1, help="resultados/tm01_etapa1.json (σ_201910, R_d)")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    if not a.etapa_1.exists():
        raise SystemExit(f"falta {mostrar(a.etapa_1)}: W01 usa σ_201910 y R_d de la etapa 1 de TM01")
    e1 = json.loads(a.etapa_1.read_text(encoding="utf-8"))
    t0, cache, metrica, clientes = time.perf_counter(), {}, {}, None
    for v in VENTANAS:
        carpeta = a.pliegue / CATALOGO if v == VENTANAS[-1] else a.modelos / f"{v[0]}-{v[1]}" / CATALOGO
        P_, b2, cli, man = R.puntajes(CATALOGO, carpeta, MES, cache, a.hilos, ventana=comprobar_ventana)
        if tuple(man["fabrica"]["meses"]) != meses_de(*v):
            raise SystemExit(f"{carpeta}: entrenado con {man['fabrica']['meses']}; se esperaba {meses_de(*v)}")
        if R.semillas(man) != R.de(PL.SEMILLAS_NUEVAS):
            raise SystemExit(f"{carpeta}: no usa las semillas de la fila 0b")
        if clientes is not None and not np.array_equal(cli, clientes):
            raise SystemExit(f"{carpeta}: otros clientes")
        clientes = cli
        metrica[v] = PL.ganancia_banda(P_.mean(axis=0), b2, cli)
        print(f"{v[0]}–{v[1]}: M_201910 {metrica[v] / 1e6:.2f} M", flush=True)
    res = {"experimento": "w01_ventanas", "protocolo": "PLAN_PRUEBAS.md § 47 (W01, descriptiva)", "mes": MES,
           "catalogo": CATALOGO, "semillas": list(PL.SEMILLAS_NUEVAS),
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "banda": list(PL.BANDA),
           **lectura(metrica, e1["R_201910"], e1["sigma_201910"]),
           "diagonal": {d: {"meses_de_train": len(PL.train_de(int(d))), "R_d": r}
                        for d, r in e1["nulo"]["referencia"].items()},
           "segundos": round(time.perf_counter() - t0, 1)}
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"riesgo: {res['riesgo']}; resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
