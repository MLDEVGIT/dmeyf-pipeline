"""Inferencia: carga y verifica los modelos del catálogo y predice con todas las semillas de cada estrategia
(dos o más). Los modelos de una estrategia de reajuste no están en el catálogo: son los que la etapa `reajuste` dejó
para el mes en modelos_reajuste/<mes>/; si ese mes no está disponible, la estrategia no se puntúa. Si ese reajuste es
la recomendada (todos-los-meses), su sustituta pasa a ser la recomendada del mes, con `sustituye_a` (con_sustituta):
la salida es la suya y la corrida sigue igual que con un catálogo de solo estáticas. Una estrategia que
declara `variables` (el respaldo, modelo-de-respaldo) predice con esas columnas de la matriz del mes
(catalogo.predictores_de), en su orden; sus modelos se verifican contra esa lista."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np

from .. import catalogo as K
from .. import reajuste as R
from ..comun import HILOS, ROL_OFICIAL, Entorno, sha256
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


def cargar_modelos(env: Entorno, carpeta: Path, e: dict, pred: list[str]) -> list:
    """Los modelos de la estrategia `e`, cada uno verificado: sha256, nombres de variables, árboles y objetivo."""
    boosters = []
    for m in e["modelos"]:
        p = carpeta / m["archivo"]
        if sha256(p) != m["sha256"]:
            raise RuntimeError(f"{m['archivo']}: sha256 distinto del catálogo")
        b = lgb.Booster(model_file=env.leer(p))
        obj = objetivo_del_modelo(str(p))
        if b.feature_name() != pred or b.num_trees() != K.arboles_esperados(e, m) or obj != e["objetivo"]:
            raise ValueError(f"{m['archivo']}: nombres, árboles u objetivo distintos del catálogo")
        boosters.append(b)
    return boosters


def cargar_estrategias(env: Entorno, reajuste: dict | None = None) -> tuple[dict, list[dict]]:
    """El catálogo y sus estrategias con los modelos cargados y verificados, la recomendada primero. `reajuste`: lo
    que devolvió la etapa `reajuste`; una estrategia de reajuste entra solo si está disponible, con sus modelos del
    mes (misma verificación: sha256, nombres, árboles y objetivo); si esos modelos no verifican, `reajuste` pasa a
    no disponible con el motivo y la estrategia no entra."""
    cat = json.loads(Path(env.leer(env.raiz / "modelos" / "estrategias.json")).read_text(encoding="utf-8"))
    if sha256(env.raiz / "modelos" / "estrategias.json") != env.cfg["catalogo"]["sha256"]:
        raise RuntimeError("el catálogo de la ejecución cambió desde que se preparó")
    pred = [c for c, _ in json.loads(Path(env.leer(env.raiz / "modelos" / "predictores.json"))
                                     .read_text(encoding="utf-8"))["predictores"]]
    K.validar(cat)   # al menos dos estrategias, una sola recomendada (catalogo.validar)
    out = []
    for e in cat["estrategias"]:
        carpeta = env.raiz / "modelos"
        if K.es_reajuste(e):
            if not (reajuste or {}).get("disponible") or reajuste["estrategia"] != e["id"]:
                continue   # no disponible este mes: sin puntajes ni envíos (etapas/estrategias.py lo deja escrito)
            carpeta = env.raiz / R.CARPETA
            e = {**e, "modelos": reajuste["modelos"],
                 "reajuste": {k: reajuste[k] for k in ("ventana", "semillas", "filas", "positivos", "segundos",
                                                       "rodante") if k in reajuste}}
        pred_e = K.predictores_de(e, pred)   # sin `variables`, la lista entera
        try:
            boosters = cargar_modelos(env, carpeta, e, pred_e)
        except Exception as x:  # noqa: BLE001
            if not K.es_reajuste(e):
                raise   # un modelo del catálogo que no verifica corta la corrida, como siempre
            # los modelos que la corrida acaba de entrenar no verifican: esa alternativa queda no disponible y la
            # corrida sigue (el reajuste nunca le cuesta la salida)
            log.error("[reajuste] los modelos del mes no pasaron la verificación: %r", x)
            reajuste.update(disponible=False,
                            motivo=f"los modelos del mes no pasaron la verificación ({type(x).__name__})")
            continue
        out.append({**e, "boosters": boosters,
                    "columnas": None if pred_e == pred else [pred.index(c) for c in pred_e],
                    "estrategia": FraccionClientes(e["corte"]["fraccion"], nombre=e["id"],
                                                   nota=f"{e['candidato']}; corte de {e['corte']['fuente']}")})
    return cat, con_sustituta(cat, out)


def con_sustituta(cat: dict, estrategias: list[dict]) -> list[dict]:
    """Las estrategias del mes con la recomendación primero y, después, el orden del catálogo. Si la recomendada del
    catálogo es un reajuste que no está entre ellas (no disponible, o sacado por puntajes inválidos), la recomendada del
    mes es su sustituta: rol recomendada y `sustituye_a` = el id del reajuste (todos-los-meses, design decisión 7)."""
    rec = next(e for e in cat["estrategias"] if e["rol"] == ROL_OFICIAL)
    if K.es_reajuste(rec) and rec["id"] not in {e["id"] for e in estrategias}:
        estrategias = [{**e, "rol": ROL_OFICIAL, "sustituye_a": rec["id"]} if e["id"] == rec["sustituta"] else e
                       for e in estrategias]
    return sorted(estrategias, key=lambda e: e["rol"] != ROL_OFICIAL)   # sort estable: respeta el orden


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
    fallidas = set()   # estrategias de reajuste cuyos modelos del mes fallaron al puntuar: se dejan de puntuar
    t0 = time.perf_counter()
    while True:
        df = rel.fetch_df_chunk(VECTORES_POR_BLOQUE)
        if df.empty:
            break
        X = df[pred].to_numpy(dtype=np.float64, na_value=np.nan)
        clientes.append(df["numero_de_cliente"].to_numpy(np.int64))
        for e in estrategias:
            if e["id"] in fallidas:
                continue
            t = time.perf_counter()
            X_e = X if e.get("columnas") is None else X[:, e["columnas"]]   # el respaldo: solo sus columnas
            try:
                for i, b in enumerate(e["boosters"]):
                    p = b.predict(X_e, num_threads=HILOS)
                    por_semilla[e["id"]][i].append(p if e["columna_score"] is None else p[:, e["columna_score"]])
            except Exception as x:  # noqa: BLE001
                if not K.es_reajuste(e):
                    raise   # un modelo del catálogo que no puntúa corta la corrida, como siempre
                log.error("[reajuste] los modelos del mes fallaron al puntuar: %r", x)
                fallidas.add(e["id"])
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
    semillas = {k: [np.concatenate(v) for v in listas] for k, listas in por_semilla.items() if k not in fallidas}
    ensamble = {k: np.mean(v, axis=0) for k, v in semillas.items()}
    return np.concatenate(clientes), semillas, ensamble



def correr(ctx) -> dict:
    d = ctx.datos
    env, rep, tiempos = d["env"], d["rep"], d["tiempos"]
    f, n = ctx.resultados["features"], ctx.resultados["validacion"]["filas"]
    t = time.perf_counter()
    rj = ctx.resultados.get("reajuste") or {}
    cat, estrategias = cargar_estrategias(env, rj)

    def validas(arr) -> bool:
        return bool(len(arr) == n and np.isfinite(arr).all() and ((arr >= 0) & (arr <= 1)).all())

    def reajuste_fallido() -> None:
        """Los modelos que la corrida entrenó para el mes no sirvieron (no verifican o no puntúan): la alternativa
        queda no disponible, con el aviso, y el resultado guardado se marca para que un reintento no los use."""
        rep["reajuste"].update(disponible=False, motivo=rj["motivo"])
        d["pol"].registrar("reajuste_no_disponible", detalle=f"{rj['estrategia']}: {rj['motivo']}")
        R.marcar_fallido(env.raiz, ctx.mes, rj["motivo"])

    if rj.get("motivo") and rep.get("reajuste", {}).get("disponible"):   # dejó de estar disponible al cargar
        reajuste_fallido()
    tiempos["carga_modelos_s"] = round(time.perf_counter() - t, 1)
    rep["catalogo"] = {"sha256": env.cfg["catalogo"]["sha256"], "version": cat["version"], "estado": cat["estado"],
                       "nombre": cat.get("nombre") or Path(str(env.cfg["catalogo"].get("nombre", ""))).stem}
    clientes, semillas, ensamble = inferir(d["con"], env, f["archivo"], f["predictores"], estrategias, tiempos)
    if len(clientes) != n or len(np.unique(clientes)) != n:
        raise RuntimeError("clientes faltantes o repetidos en las predicciones")
    # los puntajes del reajuste se validan aparte: si no puntuó o dio valores inválidos, se saca esa estrategia (sus
    # puntajes no llegan a ningún archivo) y la corrida sigue con las demás
    for e in [e for e in estrategias if K.es_reajuste(e)]:
        i = e["id"]
        if i in ensamble and all(validas(a) for a in semillas[i] + [ensamble[i]]):
            continue
        rj.update(disponible=False, motivo="los modelos del mes fallaron al puntuar" if i not in ensamble else
                  "los modelos del mes dieron puntajes no finitos, fuera de [0,1] o incompletos")
        estrategias.remove(e)
        estrategias[:] = con_sustituta(cat, estrategias)   # si era la recomendada, la salida es la de la sustituta
        semillas.pop(i, None)
        ensamble.pop(i, None)
        tiempos.pop(f"inferencia_{i}_s", None)
        reajuste_fallido()
    for k, v in list(semillas.items()) + list(ensamble.items()):
        for arr in (v if isinstance(v, list) else [v]):
            if not validas(arr):
                raise RuntimeError(f"{k}: probabilidades no finitas, fuera de [0,1] o incompletas")
    if rep["features"]["clientes_sin_historia"]:
        d["pol"].registrar("clientes_sin_historia", detalle=rep["features"]["clientes_sin_historia"])
    presentes = {e["id"] for e in estrategias}   # las del catálogo que no se puntuaron: reajuste no disponible
    faltan = [e for e in cat["estrategias"] if e["id"] not in presentes]
    return {"estrategias": estrategias, "clientes": clientes, "semillas": semillas, "ensamble": ensamble, "filas": n,
            "no_disponibles": faltan}
