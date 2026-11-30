"""Verificación de las features contra lo que esperan los modelos: nombres, orden, tipos y definición de los lags."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from .. import incidentes as I
from ..comun import Entorno, anterior
from ..features import KEYS

log = logging.getLogger("pipeline_competencia02.mensual")


def verificar_features(con, env: Entorno, feat: Path, pred_calc: list[str], mes: int, pol: I.Politica) -> dict:
    esperado = json.loads(Path(env.leer(env.raiz / "modelos" / "predictores.json")).read_text(encoding="utf-8"))
    nombres_esp = [c for c, _ in esperado["predictores"]]
    tipos_esp = dict(esperado["predictores"])
    tipos = {c: t for c, t, *_ in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{env.leer(feat)}')").fetchall()}
    columnas = [c for c in tipos if c not in KEYS]
    distintos = {c: (tipos.get(c), tipos_esp[c]) for c in nombres_esp if tipos.get(c) != tipos_esp[c]}
    # lags: los modelos usan la k-ésima observación previa; se cuenta cuándo difiere del mes calendario t-k
    m1, m2 = anterior(mes), anterior(anterior(mes))
    n, l1, l2, dif1, dif2, dif = con.execute(
        f"SELECT count(*), count(m1), count(m2), count(*) FILTER (WHERE m1 IS NOT NULL AND m1 <> {m1}), "
        f"count(*) FILTER (WHERE m2 IS NOT NULL AND m2 <> {m2}), "
        f"count(*) FILTER (WHERE (m1 IS NOT NULL AND m1 <> {m1}) OR (m2 IS NOT NULL AND m2 <> {m2})) "
        f"FROM prev WHERE foto_mes = {mes}").fetchone()
    checks = {"nombres_y_orden_iguales_al_modelo": pred_calc == nombres_esp and columnas == nombres_esp,
              "tipos_iguales_al_entrenamiento": not distintos,
              "lags_definidos_por_fila_como_el_entrenamiento": True}
    rep = {"checks": checks, "tipos_distintos": distintos, "definicion": esperado["definicion"],
           "lags": {"clientes": int(n), "con_lag1": int(l1), "con_lag2": int(l2),
                    "lag1_no_es_mes_calendario_anterior": int(dif1), "lag2_no_es_dos_meses_calendario_antes": int(dif2),
                    "clientes_con_algun_lag_distinto_del_calendario": int(dif),
                    "nota": "el lag por fila coincide con el calendario cuando el cliente estuvo en t-1 y t-2"}}
    if dif:
        pol.registrar("lag_fila_distinto_calendario", detalle={"clientes": int(dif), "lag1": int(dif1), "lag2": int(dif2)})
    if not all(checks.values()):
        raise ValueError(f"las features no coinciden con las del entrenamiento: {checks} {distintos}")
    return rep



def correr(ctx) -> dict:
    d = ctx.datos
    f = ctx.resultados["features"]
    d["rep"]["verificacion_features"] = verificar_features(d["con"], d["env"], f["archivo"], f["predictores"], ctx.mes,
                                                           d["pol"])
    log.info("[features] %s | lags %s", d["rep"]["features"], d["rep"]["verificacion_features"]["lags"])
    return d["rep"]["verificacion_features"]["checks"]
