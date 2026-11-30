"""Perfil de columnas del mes: faltantes y categorías (toda nula, observados en cero, constante) según la política."""
from __future__ import annotations

import logging

import time
from pathlib import Path

from .. import incidentes as I
from .. import tratamiento as T
from ..features import KEYS, q
from .validacion import agregar

log = logging.getLogger("pipeline_competencia02.mensual")


def perfil_mes(con, tabla: str, cols: list[str], hist_ultimo: str, n: int, pol: I.Politica) -> tuple[dict, dict]:
    """Faltantes por columna y monitoreo de calidad del mes. Registra advertencias; no cambia datos.

    Criterio por columna (categorías disjuntas, ver incidentes.clasificar_columna):
      columna_100_nula     todas las filas NULL
      observados_en_cero   >= 1 no nulo y todos los no nulos = 0
      constante_no_nula    >= 1 no nulo y todos los no nulos iguales y != 0
    Ninguna se interpreta como error: puede ser un producto sin uso, una
    variable sin movimiento o un problema de carga. Sólo se informa.
    """
    stats = agregar(con, tabla, [e for c in cols for e in (f"count({q(c)})", f"count(*) FILTER (WHERE {q(c)} = 0)",
                                                           f"count(DISTINCT {q(c)})", f"min({q(c)})")])
    nn = {c: int(stats[4 * i]) for i, c in enumerate(cols)}
    nulos = {c: n - nn[c] for c in cols}
    categorias = {}
    for i, c in enumerate(cols):
        cat = I.clasificar_columna(n, nn[c], int(stats[4 * i + 1]), int(stats[4 * i + 2]))
        if cat:
            categorias.setdefault(cat, {})[c] = None if cat == "nula_100" else float(stats[4 * i + 3])
    for cat, columnas in categorias.items():
        pol.registrar(I.REGLA_POR_CATEGORIA[cat], sorted(columnas),
                      {"valores": columnas} if cat == "constante_no_nula" else None)

    n_prev = con.execute(f"SELECT count(*) FROM read_parquet('{hist_ultimo}')").fetchone()[0]
    nulos_prev = dict(zip(cols, map(int, agregar(con, f"read_parquet('{hist_ultimo}')",
                                                  [f"count(*) - count({q(c)})" for c in cols]))))
    umbral = pol.umbrales["cambio_tasa_nulos"]
    cambio = {c: round(nulos[c] / n - nulos_prev[c] / n_prev, 4) for c in cols
              if abs(nulos[c] / n - nulos_prev[c] / n_prev) > umbral}
    if cambio:
        pol.registrar("cambio_tasa_nulos", sorted(cambio), {"umbral": umbral, "cambio": cambio})
    pol.calidad_evaluada = True
    ceros = {c: int(stats[4 * i + 1]) for i, c in enumerate(cols)}
    faltantes = {"celdas": sum(nulos.values()), "columnas_con_faltantes": sum(1 for v in nulos.values() if v),
                 "por_columna": {c: v for c, v in nulos.items() if v},
                 "ceros": {"celdas": sum(ceros.values()), "celdas_observadas": sum(nn.values()),
                           "por_columna": {c: v for c, v in ceros.items() if v}}}
    return faltantes, {k: sorted(v) for k, v in categorias.items()}


def detectar_cero_anomalo(con, hist: list[str], mes: int, categorias: dict, pol: I.Politica) -> dict:
    """Regla cero_anomalo de E06 (tratamiento.detectar) sobre las columnas con todos los observados en 0.

    Solo usa el mes recibido y la historia de la ejecución (t-1 a t-3). Registra un incidente de tipo calidad_datos
    con acción advertir: no cambia features, score ni selección (el tratamiento lo decide la etapa calidad con el
    del catálogo). Sin candidatas no lee la historia.
    """
    u = pol.umbrales.get("cero_anomalo", {})
    params = {**T.PARAMS, **{k: u[k] for k in ("esperados_min", "meses_referencia") if k in u}}
    candidatas = list(categorias.get("observados_en_cero", []))
    out = {"regla": "cero_anomalo", "parametros": params, "candidatas": len(candidatas), "detectadas": [],
           "no_detectadas": [], "tratamiento": "ninguno en esta regla: solo alerta (E06); el tratamiento del mes lo "
                                               "aplica la etapa calidad con el del catálogo"}
    if not candidatas:
        return out
    por_mes = {int(Path(h).stem.split("=")[1]): h for h in hist}
    perfil_hist = {m: T.perfil(con, f"read_parquet('{por_mes[m]}')", candidatas)
                   for m in (T.mes_menos(mes, k) for k in range(1, params["meses_referencia"] + 1)) if m in por_mes}
    det = T.detectar(T.perfil(con, "actual", candidatas), perfil_hist, mes, params)
    out.update(det)
    if det["detectadas"]:
        pol.registrar("cero_anomalo", [d["columna"] for d in det["detectadas"]],
                      {d["columna"]: {"esperados_no_cero": d["esperados_no_cero"], "mes_referencia": d["mes_referencia"]}
                       for d in det["detectadas"]})
    return out


def correr(ctx) -> dict:
    d = ctx.datos
    v = ctx.resultados["validacion"]
    cols = [c for c in v["esquema"] if c not in KEYS]
    d["rep"]["faltantes"], d["rep"]["categorias_columnas"] = perfil_mes(d["con"], "actual", cols, v["hist"][-1],
                                                                        v["filas"], d["pol"])
    d["pol"].cortar_si_rechazo()
    t = time.perf_counter()
    d["rep"]["deteccion_cero_anomalo"] = detectar_cero_anomalo(d["con"], v["hist"], ctx.mes,
                                                               d["rep"]["categorias_columnas"], d["pol"])
    d["tiempos"]["deteccion_cero_anomalo_s"] = round(time.perf_counter() - t, 2)
    log.info("[validación] %s", d["rep"]["validacion"])
    return {"columnas": cols}
