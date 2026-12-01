"""Calidad de datos del mes (diseño, decisión 8): cada variable contra su propia historia.

Mide la proporción de ceros y de faltantes de cada variable en la historia y el mes, marca las rotas (calidad.py, con
los umbrales de la política), calcula el PSI contra 201903–201906 y lista los cambios de régimen. Devuelve la máscara
mes -> variables rotas que la etapa `features` usa para tratar los valores antes de lags y deltas, y deja una fila por
variable en `control_calidad` si la corrida tiene registro en la base. No corta la corrida: avisa (variable rota,
cambio de régimen) y marca el mes degradado cuando las rotas superan el límite.
"""
from __future__ import annotations

import logging

from .. import calidad

log = logging.getLogger("pipeline_competencia02.mensual")


def correr(ctx) -> dict:
    d = ctx.datos
    con, mes, rep, pol = d["con"], ctx.mes, d["rep"], d["pol"]
    v = ctx.resultados["validacion"]
    cols = ctx.resultados["perfil"]["columnas"]
    fuente = f"read_parquet({v['hist'] + [d['env'].leer(v['actual_pq'])]})"
    u = calidad.umbrales()
    # el tratamiento es el del catálogo (con el que se entrenaron sus modelos), anotado en entorno.json
    u["tratamiento"] = (getattr(d["env"], "cfg", {}).get("catalogo", {}).get("tratamiento") or "ninguno")
    props = calidad.proporciones_por_mes(con, fuente, cols)
    rotas = {m: vs for m, vs in calidad.detectar_historia(props, u).items() if vs}
    decision = calidad.detectar(props[mes], [props[m] for m in props if m < mes], u)
    rotas_mes = calidad.rotas(decision)
    regimen = calidad.cambio_de_regimen(rotas, mes)
    psi = calidad.psi(con, fuente, cols, mes)
    degradado = len(rotas_mes) > u["limite_degradado"]
    if rotas_mes:
        pol.registrar("variable_rota", rotas_mes, {"tratamiento": u["tratamiento"]})
    if regimen:
        pol.registrar("cambio_de_regimen", regimen)
    if degradado:
        pol.registrar("mes_degradado", rotas_mes, {"limite": u["limite_degradado"]})
    rep["calidad"] = {"politica_version": u["version_politica"], "tratamiento": u["tratamiento"],
                      "rotas": rotas_mes, "cambio_de_regimen": regimen, "degradado": degradado,
                      "meses_con_rotas_en_la_historia": {str(m): vs for m, vs in rotas.items() if m < mes},
                      # PSI contra 201903–201906 de cada variable (el mismo valor que va a control_calidad)
                      "psi": {v: x for v, x in psi.items() if x is not None},
                      "psi_referencia": list(calidad.MESES_REFERENCIA_PSI)}
    # proporciones de la historia (agregados por mes, sin clientes) para el mapa variable × mes del tablero
    rep["calidad_historia"] = {str(m): {v: [p["ceros"], p["nulos"]] for v, p in pm.items()}
                               for m, pm in props.items() if m < mes}
    log.info("[calidad] %d rotas %s, régimen %s, degradado %s, tratamiento %s", len(rotas_mes), rotas_mes, regimen,
             degradado, u["tratamiento"])
    registro = d.get("registro")
    if registro is not None:
        filas = []
        for var, dec in decision.items():
            estado = ("cambio_de_regimen" if var in regimen else
                      f"rota_{u['tratamiento']}" if dec["rota"] else "sana")
            filas.append((registro.id, mes, var, dec["ceros"], dec["nulos"], psi.get(var), estado))
        registro.control_calidad(filas)
    return {"rotas": rotas, "tratamiento": u["tratamiento"], "filas": len(cols)}
