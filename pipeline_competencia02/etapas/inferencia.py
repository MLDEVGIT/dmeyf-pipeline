"""Inferencia: carga y verifica los modelos del catálogo y predice con todas las semillas de las dos estrategias."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np

from ..comun import HILOS, ROL_ALTERNATIVA, ROL_OFICIAL, Entorno, sha256
from ..estrategias import FraccionClientes
from ..features import q

VECTORES_POR_BLOQUE = 8   # 8 x 2048 filas por bloque de inferencia
log = logging.getLogger("pipeline_competencia02.mensual")


def objetivo_del_modelo(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        for _ in range(40):
            linea = f.readline()
            if linea.startswith("objective="):
                return linea.split("=", 1)[1].split()[0]
    raise ValueError(f"{path}: sin línea objective")


def cargar_estrategias(env: Entorno) -> tuple[dict, list[dict]]:
    cat = json.loads(Path(env.leer(env.raiz / "modelos" / "estrategias.json")).read_text(encoding="utf-8"))
    if sha256(env.raiz / "modelos" / "estrategias.json") != env.cfg["catalogo"]["sha256"]:
        raise RuntimeError("el catálogo de la ejecución cambió desde que se preparó")
    pred = [c for c, _ in json.loads(Path(env.leer(env.raiz / "modelos" / "predictores.json"))
                                     .read_text(encoding="utf-8"))["predictores"]]
    roles = sorted(e["rol"] for e in cat["estrategias"])
    if roles != sorted([ROL_OFICIAL, ROL_ALTERNATIVA]):
        raise ValueError(f"el catálogo debe tener una recomendación y una alternativa; tiene {roles}")
    out = []
    for e in cat["estrategias"]:
        boosters = []
        for m in e["modelos"]:
            p = env.raiz / "modelos" / m["archivo"]
            if sha256(p) != m["sha256"]:
                raise RuntimeError(f"{m['archivo']}: sha256 distinto del catálogo")
            b = lgb.Booster(model_file=env.leer(p))
            obj = objetivo_del_modelo(str(p))
            if b.feature_name() != pred or b.num_trees() != m["arboles"] or obj != e["objetivo"]:
                raise ValueError(f"{m['archivo']}: nombres, árboles u objetivo distintos del catálogo")
            boosters.append(b)
        out.append({**e, "boosters": boosters,
                    "estrategia": FraccionClientes(e["corte"]["fraccion"], nombre=e["id"],
                                                   nota=f"{e['candidato']}; corte de {e['corte']['fuente']}")})
    out.sort(key=lambda e: e["rol"] != ROL_OFICIAL)  # la recomendación primero
    return cat, out


def inferir(con, env: Entorno, feat: Path, pred: list[str], estrategias: list[dict], tiempos: dict) -> tuple:
    """Lee las features por bloques  y predice con todas las semillas de cada estrategia.

    El ensamble se calcula como en E01: np.mean de las semillas, en el orden del catálogo.
    """
    tipos = {c: t for c, t, *_ in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{env.leer(feat)}')").fetchall()}
    expr = ", ".join(f"CAST({q(c)} AS DOUBLE) AS {q(c)}" if tipos[c] == "BIGINT" else q(c) for c in pred)
    con.execute("SET threads = 1")
    rel = con.execute(f"SELECT numero_de_cliente, {expr} FROM read_parquet('{env.leer(feat)}')")
    clientes, por_semilla = [], {e["id"]: [[] for _ in e["boosters"]] for e in estrategias}
    t_pred = {e["id"]: 0.0 for e in estrategias}
    t0 = time.perf_counter()
    while True:
        df = rel.fetch_df_chunk(VECTORES_POR_BLOQUE)
        if df.empty:
            break
        X = df[pred].to_numpy(dtype=np.float64, na_value=np.nan)
        clientes.append(df["numero_de_cliente"].to_numpy(np.int64))
        for e in estrategias:
            t = time.perf_counter()
            for i, b in enumerate(e["boosters"]):
                p = b.predict(X, num_threads=HILOS)
                por_semilla[e["id"]][i].append(p if e["columna_score"] is None else p[:, e["columna_score"]])
            t_pred[e["id"]] += time.perf_counter() - t
        del df, X
        # avance por bloque: el registro lo recibe por una cola y lo escribe otro hilo (no se espera a la base acá)
        log.info("inferencia: bloque %d, %d clientes", len(clientes), sum(len(c) for c in clientes))
    del rel
    con.execute(f"SET threads = {HILOS}")
    total = time.perf_counter() - t0
    for e in estrategias:
        tiempos[f"inferencia_{e['id']}_s"] = round(t_pred[e["id"]], 1)
    tiempos["lectura_y_conversion_s"] = round(total - sum(t_pred.values()), 1)
    semillas = {k: [np.concatenate(v) for v in listas] for k, listas in por_semilla.items()}
    ensamble = {k: np.mean(v, axis=0) for k, v in semillas.items()}
    return np.concatenate(clientes), semillas, ensamble



def correr(ctx) -> dict:
    d = ctx.datos
    env, rep, tiempos = d["env"], d["rep"], d["tiempos"]
    f, n = ctx.resultados["features"], ctx.resultados["validacion"]["filas"]
    t = time.perf_counter()
    cat, estrategias = cargar_estrategias(env)
    tiempos["carga_modelos_s"] = round(time.perf_counter() - t, 1)
    rep["catalogo"] = {"sha256": env.cfg["catalogo"]["sha256"], "version": cat["version"], "estado": cat["estado"],
                       "nombre": cat.get("nombre") or Path(str(env.cfg["catalogo"].get("nombre", ""))).stem}
    clientes, semillas, ensamble = inferir(d["con"], env, f["archivo"], f["predictores"], estrategias, tiempos)
    if len(clientes) != n or len(np.unique(clientes)) != n:
        raise RuntimeError("clientes faltantes o repetidos en las predicciones")
    for k, v in list(semillas.items()) + list(ensamble.items()):
        for arr in (v if isinstance(v, list) else [v]):
            if not (len(arr) == n and np.isfinite(arr).all() and ((arr >= 0) & (arr <= 1)).all()):
                raise RuntimeError(f"{k}: probabilidades no finitas, fuera de [0,1] o incompletas")
    if rep["features"]["clientes_sin_historia"]:
        d["pol"].registrar("clientes_sin_historia", detalle=rep["features"]["clientes_sin_historia"])
    return {"estrategias": estrategias, "clientes": clientes, "semillas": semillas, "ensamble": ensamble, "filas": n}
