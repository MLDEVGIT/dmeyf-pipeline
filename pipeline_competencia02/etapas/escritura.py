"""Escritura en el área de trabajo: predicciones por semilla, decisiones de cada estrategia y la salida oficial.
Cierra la conexión de DuckDB: lo que sigue (publicación) solo mueve archivos."""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd


def escribir_csv(path: Path, clientes: np.ndarray, prob: np.ndarray, columnas: dict[str, np.ndarray]):
    """CSV con coma, ordenado por numero_de_cliente: numero_de_cliente, probabilidad y columnas de decisión."""
    orden = np.argsort(clientes, kind="stable")
    df = pd.DataFrame({"numero_de_cliente": clientes[orden], "probabilidad": prob[orden],
                       **{k: v[orden].astype(np.int8) for k, v in columnas.items()}})
    df.to_csv(path, sep=",", index=False, lineterminator="\n")



def correr(ctx) -> dict:
    d = ctx.datos
    con, diag, trabajo, mes = d["con"], d["diag"], d["trabajo"], ctx.mes
    inf, decisiones = ctx.resultados["inferencia"], ctx.resultados["estrategias"]["decisiones"]
    estrategias, clientes, semillas, ensamble, n = (inf["estrategias"], inf["clientes"], inf["semillas"],
                                                    inf["ensamble"], inf["filas"])
    rec = estrategias[0]   # la recomendada (inferencia la ordena primero)
    orden = np.argsort(clientes, kind="stable")
    tabla = {"numero_de_cliente": clientes[orden], "foto_mes": np.full(n, mes, np.int64)}
    for e in estrategias:
        for m, arr in zip(e["modelos"], semillas[e["id"]]):
            # con el ensamble rodante (RE01) la misma semilla viene de varios meses: el mes va en el nombre
            tabla[f"{e['id']}__{m['mes']}_semilla_{m['semilla']}" if "mes" in m
                  else f"{e['id']}__semilla_{m['semilla']}"] = arr[orden]
        tabla[f"{e['id']}__ensamble"] = ensamble[e["id"]][orden]
    pdf = pd.DataFrame(tabla)
    con.register("pdf", pdf)
    con.execute(f"COPY (SELECT * FROM pdf) TO '{(diag / f'predicciones_{mes}.parquet').as_posix()}' "
                f"(FORMAT parquet, COMPRESSION zstd)")
    con.unregister("pdf")
    del pdf, tabla
    dec = pd.DataFrame({"numero_de_cliente": clientes[orden],
                        **{c: v for e in estrategias for c, v in
                           ((f"probabilidad_{e['id']}", ensamble[e["id"]][orden]),
                            (f"enviar_{e['id']}", decisiones[e["id"]][orden].astype(np.int8)))}})
    dec.to_csv(diag / f"decisiones_{mes}.csv", index=False, lineterminator="\n")
    oficial_tmp = trabajo / f"churn_{mes}.csv"
    escribir_csv(oficial_tmp, clientes, ensamble[rec["id"]], {"enviar": decisiones[rec["id"]]})
    con.close()
    d["con"] = None
    shutil.rmtree(trabajo / "duckdb", ignore_errors=True)
    return {"salida": oficial_tmp, "filas": n}
