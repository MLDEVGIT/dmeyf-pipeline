"""L01, paso de evidencia (PLAN_PRUEBAS.md § 29, punto 1): ¿existen en 2019 los dos patrones de dato roto?

Para cada mes de 201901–201912 y cada columna nombrada en la propuesta, sobre la historia cruda (sin tratar) y sin leer
la clase: la media de los valores no nulos, la proporción de ceros y la de faltantes (sobre todas las filas del mes),
y la proporción de no ceros entre los observados. Después aplica el criterio escrito en el § 29 antes de mirar:

  salto de cierre   r_M = media(M)/media(M−1) − 1, vuelta v_M = media(M+1)/media(M) − 1 (201912 sin vuelta).
                    Salto en M si |r_M| ≥ 5 %, |r_M| ≥ 3 × mediana de |r| en los meses que no son cierre, y v_M de
                    signo contrario cuando existe. Entra con salto en al menos 3 de los 4 cierres.
  definición        mediana mensual 201901–201905 contra 201906–201912, de la media y de la proporción de no ceros:
                    entra si en alguna de las dos una es al menos el doble de la otra.

Salida: resultados/l01_series.json (series, criterio por columna y las listas). Nada de 2020.

Uso: python -m experimentos.l01_series [--historia RUTA]
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

import duckdb

from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

MESES = tuple(201900 + m for m in range(1, 13))
CIERRES = (201903, 201906, 201909, 201912)
NO_CIERRES = (201902, 201904, 201905, 201907, 201908, 201910, 201911)   # con mes anterior y sin ser cierre
COLUMNAS_CIERRE = ("Visa_mpagado", "Visa_delinquency", "Master_mpagado", "Master_delinquency")
COLUMNAS_DEFINICION = ("cpagodeservicios", "mpagodeservicios", "cpagomiscuentas", "mpagomiscuentas")
MES_CAMBIO = 201906
SALTO_MIN = 0.05
SALTO_VECES = 3.0
CIERRES_MIN = 3
FACTOR_DEFINICION = 2.0
SALIDA = RAIZ / "resultados" / "l01_series.json"


def q(c: str) -> str:
    return '"' + c.replace('"', '""') + '"'


def series(con, rel: str, columnas) -> dict:
    """{columna: {mes: {media, ceros, faltantes, no_ceros_obs}}} de 201901–201912 (texto como clave del mes)."""
    exprs = []
    for c in columnas:
        exprs += [f"avg({q(c)})", f"avg(CASE WHEN {q(c)} = 0 THEN 1.0 ELSE 0.0 END)",
                  f"avg(CASE WHEN {q(c)} IS NULL THEN 1.0 ELSE 0.0 END)",
                  f"count(*) FILTER (WHERE {q(c)} <> 0) / nullif(count({q(c)}), 0)"]
    filas = con.execute(f"SELECT foto_mes, {', '.join(exprs)} FROM {rel} "
                        f"WHERE foto_mes BETWEEN {MESES[0]} AND {MESES[-1]} GROUP BY foto_mes ORDER BY foto_mes"
                        ).fetchall()
    out = {c: {} for c in columnas}
    for f in filas:
        for i, c in enumerate(columnas):
            media, ceros, falt, nz = f[1 + 4 * i: 5 + 4 * i]
            out[c][str(f[0])] = {"media": media, "ceros": ceros, "faltantes": falt, "no_ceros_obs": nz}
    return out


def _cambio(a, b):
    """b/a − 1, o None si no se puede calcular."""
    if a is None or b is None or a == 0:
        return None
    return b / a - 1


def _anterior(mes: int) -> int:
    return mes - 1 if mes % 100 > 1 else mes - 89


def criterio_cierre(serie: dict) -> dict:
    """El criterio de salto de cierre del § 29 sobre la serie de una columna ({mes: {media, ...}})."""
    media = {int(m): v["media"] for m, v in serie.items()}
    r = {m: _cambio(media.get(_anterior(m)), media.get(m)) for m in CIERRES + NO_CIERRES}
    ref = [abs(r[m]) for m in NO_CIERRES if r[m] is not None]
    mediana = statistics.median(ref) if ref else None
    cierres = {}
    for m in CIERRES:
        rm = r[m]
        siguiente = m + 1 if m % 100 < 12 else None
        vm = _cambio(media.get(m), media.get(siguiente)) if siguiente in media else None
        salto = (rm is not None and mediana is not None and abs(rm) >= SALTO_MIN and abs(rm) >= SALTO_VECES * mediana
                 and (vm is None or (vm != 0 and (vm > 0) != (rm > 0))))
        cierres[str(m)] = {"r": rm, "vuelta": vm, "salto": bool(salto)}
    n = sum(c["salto"] for c in cierres.values())
    return {"mediana_abs_r_no_cierre": mediana, "cierres": cierres, "cierres_con_salto": n, "entra": n >= CIERRES_MIN}


def criterio_definicion(serie: dict, mes_cambio: int = MES_CAMBIO) -> dict:
    """El criterio de cambio de definición del § 29: medianas antes y desde el mes de cambio, de la media y de la
    proporción de no ceros entre los observados."""
    out = {}
    for medida in ("media", "no_ceros_obs"):
        antes = [v[medida] for m, v in serie.items() if int(m) < mes_cambio and v[medida] is not None]
        despues = [v[medida] for m, v in serie.items() if int(m) >= mes_cambio and v[medida] is not None]
        a = statistics.median(antes) if antes else None
        d = statistics.median(despues) if despues else None
        if a is None or d is None or min(abs(a), abs(d)) == 0:
            cociente = None if a is None or d is None or a == d else float("inf")
        else:
            cociente = max(abs(a), abs(d)) / min(abs(a), abs(d))
        out[medida] = {"mediana_antes": a, "mediana_desde": d, "cociente": cociente,
                       "cumple": cociente is not None and cociente >= FACTOR_DEFINICION}
    return {**out, "entra": any(v["cumple"] for v in out.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="L01: series de 2019 y criterio de existencia de los patrones (§ 29).")
    ap.add_argument("--historia", type=Path, default=RUTAS.historico_2019)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    con = duckdb.connect()
    con.execute(f"CREATE VIEW crudo AS SELECT * FROM read_parquet('{a.historia.as_posix()}') "
                f"WHERE foto_mes BETWEEN {MESES[0]} AND {MESES[-1]}")   # nada de 2020
    cols = COLUMNAS_CIERRE + COLUMNAS_DEFINICION
    s = series(con, "crudo", cols)
    cierre = {c: criterio_cierre(s[c]) for c in COLUMNAS_CIERRE}
    definicion = {c: criterio_definicion(s[c]) for c in COLUMNAS_DEFINICION}
    res = {"experimento": "L01 series (PLAN_PRUEBAS.md § 29, punto 1)", "historia": mostrar(a.historia),
           "meses": list(MESES),
           "parametros": {"salto_min": SALTO_MIN, "salto_veces_mediana": SALTO_VECES, "cierres_min": CIERRES_MIN,
                          "factor_definicion": FACTOR_DEFINICION, "mes_cambio": MES_CAMBIO},
           "series": s, "criterio_cierre": cierre, "criterio_definicion": definicion,
           "lista_cierre": [c for c in COLUMNAS_CIERRE if cierre[c]["entra"]],
           "cambio_definicion": {c: MES_CAMBIO for c in COLUMNAS_DEFINICION if definicion[c]["entra"]}}
    a.salida.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("cierre:", res["lista_cierre"], "| definición:", res["cambio_definicion"], "->", mostrar(a.salida))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
