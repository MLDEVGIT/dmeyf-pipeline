"""RE01 — ensamble rodante (PLAN_PRUEBAS.md § 47, cambio todos-los-meses). Solo 2019, sin fabricar nada.

Pregunta: en la corrida, ¿conviene que la recomendación promedie los N modelos de este mes con los N de cada uno de los
dos meses anteriores (3·N, ventanas que terminan en M−2, M−3 y M−4) en vez de usar solo los N de este mes? El modelo
de la corrida del mes M es el del pliegue d = M (train 201903…d−2) y el de la corrida anterior, el del pliegue d−1:
se usan los pools de 60 semillas de cf01_m25 de los pliegues (R02, § 40; el de 201910, TM01), puntuados en el mes d.

Para d en MESES (201908, 201909 y 201910, los que tienen dos pliegues anteriores) y SORTEOS sorteos con SEMILLA (una
permutación de las 60 posiciones del pool por sorteo, la misma para los tres d, como pliegues.ruido_nulo):
    fresca(N)    las N primeras posiciones de la permutación, del pool del pliegue d
    rodante(3N)  las MISMAS N semillas en los pools de d, d−1 y d−2 (como la corrida, que usa las mismas N semillas
                 de la receta todos los meses), promedio de probabilidades
    nula(N)      las N siguientes del pliegue d (disjuntas de fresca): el ruido de N contra N
    fresca(3N)   las 3N primeras del pliegue d (descriptivo: lo que cuesta el atraso a igual cantidad de modelos)
Métrica: la de la banda (pliegues.ganancia_banda). Por sorteo, Δ_d = M_d(rodante) − M_d(fresca) y la nula
M_d(fresca) − M_d(nula). σ_d y σ_S3: desvíos de la nula y de su suma sobre los tres d; R_d: media de M_d(fresca).
**Regla** (§ 47): rodante entra si S3 = Σ_d media(Δ_d) > K·σ_S3 y ningún media(Δ_d) < −K·σ_d (K = 2). Descriptivos:
rodante(3N) contra fresca(3N) y contra el binario estático de 20 semillas del pliegue d (las del catálogo de cf01_m25).

N = 6 (la guía de TR01); con --n, otra cantidad, descriptiva (si TR01 da otro N, se informa también con ese).

Entrada, en --modelos: <pliegue>/cf01_m25/ de 201906 a 201910, cada una con los 80 modelos (20 del catálogo y 60 del
pool) y el manifiesto de la fábrica. Controles: el candado de la ventana de cada carpeta (comprobar_ventana: un modelo
del pliegue x se puntúa en d solo si x es d, d−1 o d−2 y su train es el de ese pliegue), el sha256 de cada modelo,
las semillas del protocolo en su orden y los mismos clientes y clase al puntuar el mes d con las tres carpetas.
Salida: resultados/re01_rodante.json.

Uso: python -m experimentos.re01_rodante --modelos <dir>/pliegues [--n 6] [--hilos 8]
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

REFERENCIA = "cf01_m25"
MESES = (201908, 201909, 201910)
ATRASOS = (0, 1, 2)          # el pliegue del mes y los dos anteriores
N = 6
SORTEOS = 1000
SEMILLA = 20261207
SALIDA = RAIZ / "resultados" / "re01_rodante.json"


def comprobar_ventana(train, d: int) -> tuple[int, ...]:
    """Candado de RE01: d es un mes de MESES y el train es el de un pliegue x = d, d−1 o d−2 (201903…x−2). Si no,
    PermissionError, antes de leer la clase."""
    if d not in MESES:
        raise PermissionError(f"RE01 mide en {MESES}; pide {d}")
    if train is None:
        raise PermissionError(f"{d}: el manifiesto no dice con qué meses se entrenó")
    train = tuple(int(m) for m in train)
    validos = [PL.train_de(mes_mas(d, -k)) for k in ATRASOS]
    if train not in validos:
        raise PermissionError(f"{d}: train {train}; tiene que ser el de un pliegue de {d}, {mes_mas(d, -1)} o "
                              f"{mes_mas(d, -2)}")
    return train


def medir(pool: dict, meta: dict, estatico: dict, n: int = N, sorteos: int = SORTEOS, semilla: int = SEMILLA,
          k: float = PL.K) -> dict:
    """pool[(d, x)] = matriz 60 × clientes del pool del pliegue x puntuado en el mes d; meta[d] = (es_baja2, clientes);
    estatico[d] = M_d del binario de 20 semillas del pliegue d. Devuelve la lectura por mes, S3, σ_S3 y la regla."""
    tam = len(next(iter(pool.values())))
    if 3 * n > tam:   # fresca(3N), el descriptivo, es lo que más pide
        raise ValueError(f"con N = {n} hacen falta {3 * n} semillas del pool y hay {tam}")
    rng = np.random.default_rng(semilla)
    m = lambda P_, d: PL.ganancia_banda(P_.mean(axis=0), *meta[d])  # noqa: E731
    reg = {d: {"fresca": [], "nula": [], "rodante": [], "fresca_3n": []} for d in meta}
    for _ in range(sorteos):
        orden = rng.permutation(tam)
        a, nula = orden[:n], orden[n:2 * n]   # fresca y la nula: disjuntas; rodante usa `a` en los tres pliegues
        for d in meta:
            propio = pool[(d, d)]
            rod = np.vstack([propio[a], pool[(d, mes_mas(d, -1))][a], pool[(d, mes_mas(d, -2))][a]])
            reg[d]["fresca"].append(m(propio[a], d))
            reg[d]["nula"].append(m(propio[nula], d))
            reg[d]["rodante"].append(m(rod, d))
            reg[d]["fresca_3n"].append(m(propio[orden[:3 * n]], d))
    r = {d: {k_: np.array(v) for k_, v in x.items()} for d, x in reg.items()}
    nulo = {d: r[d]["fresca"] - r[d]["nula"] for d in r}
    delta = {d: float((r[d]["rodante"] - r[d]["fresca"]).mean()) for d in r}
    sigma = {d: float(nulo[d].std(ddof=1)) for d in r}
    s3, sigma_s3 = sum(delta.values()), float(sum(nulo.values()).std(ddof=1))
    vetan = [d for d in r if delta[d] < -k * sigma[d]]
    por_mes = {str(d): {"R_d": float(r[d]["fresca"].mean()), "delta": delta[d], "sigma": sigma[d],
                        "desvio_de_delta": float((r[d]["rodante"] - r[d]["fresca"]).std(ddof=1)),
                        "rodante": float(r[d]["rodante"].mean()),
                        "contra_fresca_3n": float((r[d]["rodante"] - r[d]["fresca_3n"]).mean()),
                        "contra_estatico_20": float(r[d]["rodante"].mean() - estatico[d]),
                        "estatico_20": estatico[d]} for d in r}
    return {"n": n, "sorteos": sorteos, "semilla": semilla, "k": k, "por_mes": por_mes, "S3": s3,
            "sigma_S3": sigma_s3, "intervalo": [s3 - k * sigma_s3, s3 + k * sigma_s3],
            "1_S3_mayor_que_k_sigma": bool(s3 > k * sigma_s3), "pliegues_que_vetan": vetan,
            "entra": bool(s3 > k * sigma_s3 and not vetan),
            "descriptivos_no_entran_en_la_regla": ["contra_fresca_3n", "contra_estatico_20"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues", help="carpeta con <pliegue>/cf01_m25/")
    ap.add_argument("--n", type=int, default=N, help=f"modelos por corrida (la regla, con {N}; otro, descriptivo)")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, help="por defecto resultados/re01_rodante.json (con otro N, _n<N>.json)")
    a = ap.parse_args(argv)
    a.salida = a.salida or (SALIDA if a.n == N else SALIDA.with_name(f"re01_rodante_n{a.n}.json"))
    t0 = time.perf_counter()
    pool, meta, estatico = {}, {}, {}
    protocolo = R.de(PL.SEMILLAS_BRAZO) + R.de(PL.SEMILLAS_POOL)
    for d in MESES:
        cache: dict = {}   # las variables del mes d, una vez para las tres carpetas
        for k in ATRASOS:
            x = mes_mas(d, -k)
            P_, b2, cli, man = R.puntajes(REFERENCIA, a.modelos / str(x) / REFERENCIA, d, cache, a.hilos,
                                          ventana=comprobar_ventana)
            if tuple(man["fabrica"]["meses"]) != PL.train_de(x):
                raise SystemExit(f"{x}/{REFERENCIA}: entrenado con {man['fabrica']['meses']}, no con el pliegue {x}")
            if R.semillas(man) != protocolo:
                raise SystemExit(f"{x}/{REFERENCIA}: las semillas no son las del protocolo, en su orden")
            if d in meta and not (np.array_equal(cli, meta[d][1]) and np.array_equal(b2, meta[d][0])):
                raise SystemExit(f"{x}/{REFERENCIA} en {d}: otros clientes u otra clase")
            meta[d] = (b2, cli)
            pool[(d, x)] = P_[PL.TAM:]
            if k == 0:
                estatico[d] = PL.ganancia_banda(P_[:PL.TAM].mean(axis=0), b2, cli)
        print(f"{d}: pools de {d}, {mes_mas(d, -1)} y {mes_mas(d, -2)}", flush=True)
    res = {"experimento": "re01_rodante", "protocolo": "PLAN_PRUEBAS.md § 47, RE01", "referencia": REFERENCIA,
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "banda": list(PL.BANDA),
           "descriptivo": a.n != N, **medir(pool, meta, estatico, a.n)}
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"S3 {res['S3'] / 1e6:+.2f} M, σ_S3 {res['sigma_S3'] / 1e6:.2f} M: "
          f"{'ENTRA' if res['entra'] else 'no entra'}{' (descriptivo)' if res['descriptivo'] else ''}; "
          f"resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
