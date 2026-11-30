"""Perfil de columnas del mes: faltantes y categorías (toda nula, observados en cero, constante) según la política."""
from __future__ import annotations

import logging

from .. import incidentes as I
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
    # ceros por columna (para el % en 0 y la deriva del reporte de seguimiento, reporte_html.py)
    ceros = {c: int(stats[4 * i + 1]) for i, c in enumerate(cols)}
    faltantes = {"celdas": sum(nulos.values()), "columnas_con_faltantes": sum(1 for v in nulos.values() if v),
                 "por_columna": {c: v for c, v in nulos.items() if v},
                 "ceros": {"celdas": sum(ceros.values()), "celdas_observadas": sum(nn.values()),
                           "por_columna": {c: v for c, v in ceros.items() if v}}}
    return faltantes, {k: sorted(v) for k, v in categorias.items()}



def correr(ctx) -> dict:
    d = ctx.datos
    v = ctx.resultados["validacion"]
    cols = [c for c in v["esquema"] if c not in KEYS]
    d["rep"]["faltantes"], d["rep"]["categorias_columnas"] = perfil_mes(d["con"], "actual", cols, v["hist"][-1],
                                                                        v["filas"], d["pol"])
    d["pol"].cortar_si_rechazo()
    log.info("[validación] %s", d["rep"]["validacion"])
    return {"columnas": cols}
