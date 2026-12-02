"""Publicación todo o nada: diagnóstico, historia del mes y, al final, la salida oficial; después, el estado del mes
(completado) y el reporte acumulado."""
from __future__ import annotations

import json
import logging
import os
import shutil
import time
from pathlib import Path

from .. import incidentes as I
from ..comun import memoria, sha256
from ..estado_mes import marcar, rutas_mes


def falla_dura(punto: str):
    """Sólo para pruebas: simula que el proceso muere (sin limpiar ni cerrar el estado)."""
    if os.environ.get("PIPELINE_C02_FALLA") == punto:
        logging.shutdown()
        os._exit(3)


def falla_inyectada(punto: str):
    """Sólo para pruebas: PIPELINE_C02_FALLA=<punto> provoca una falla controlada en ese punto."""
    if os.environ.get("PIPELINE_C02_FALLA") == punto:
        raise RuntimeError(f"falla inyectada para prueba: {punto}")


def avisar_si_pasa_el_techo(pol: I.Politica, hasta_publicar_s: float):
    """Aviso tiempo_cerca_del_limite si la corrida llegó a publicar después del techo propio (6.11).

    El techo sale de la política (umbrales.margen_tiempo_s), sin valor de repuesto: si falta, la corrida falla acá
    en vez de avisar con otro número. DMEYF_MARGEN_TIEMPO_S lo pisa, solo para probar el aviso."""
    margen = float(os.environ.get("DMEYF_MARGEN_TIEMPO_S") or pol.umbrales["margen_tiempo_s"])
    if hasta_publicar_s > margen:   # aviso en el registro y en el tablero
        pol.registrar("tiempo_cerca_del_limite", detalle={"hasta_publicar_s": hasta_publicar_s,
                                                          "margen_s": margen, "limite_s": 900})


def publicar(movimientos: list[tuple[Path, Path]]):
    """Renombra todo o nada: si un paso falla, deshace los anteriores."""
    for _, dst in movimientos:
        if dst.exists():
            raise FileExistsError(f"{dst} ya existe; no se sobrescribe")
    hechos = []
    try:
        for src, dst in movimientos:
            os.rename(src, dst)
            hechos.append((src, dst))
            falla_inyectada("durante_publicacion")
    except Exception:
        for src, dst in reversed(hechos):
            os.rename(dst, src)
        raise



def correr(ctx) -> dict:
    d = ctx.datos
    env, mes, rep, pol, tiempos = d["env"], ctx.mes, d["rep"], d["pol"], d["tiempos"]
    diag, trabajo, reg, est = d["diag"], d["trabajo"], d["reg"], d["est"]
    actual_pq = ctx.resultados["validacion"]["actual_pq"]
    oficial_tmp = ctx.resultados["escritura"]["salida"]
    rutas = rutas_mes(env, mes)
    rep["integridad"] = {"salida": sha256(oficial_tmp), "historia": sha256(actual_pq),
                         "decisiones": sha256(diag / f"decisiones_{mes}.csv")}
    registro = d.get("registro")
    if registro is not None:   # paso 1: sha256 a la base con estado publicando, solo si la corrida sigue vigente
        registro.publicando(mes, rep["integridad"]["salida"], rep["integridad"]["historia"],
                            rep["integridad"]["decisiones"])
    rep["lecturas"] = env.lecturas
    rep["estado"] = "completado"
    rep["estado_operativo"], rep["estado_calidad"] = "completado", pol.estado_calidad()
    rep["incidentes"], rep["alertas"], rep["aviso"] = pol.incidentes, pol.textos(), I.AVISO
    tiempos["total_hasta_publicacion_s"] = round(time.perf_counter() - d["t0"], 1)
    avisar_si_pasa_el_techo(pol, tiempos["total_hasta_publicacion_s"])
    rep["tiempos"], rep["memoria"] = tiempos, memoria(d["proc"])
    rep["fin"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    (diag / "reporte.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    t = time.perf_counter()
    publicar([(diag, rutas["diagnostico"]), (actual_pq, rutas["historia"]), (oficial_tmp, rutas["salida"])])
    shutil.rmtree(trabajo, ignore_errors=True)
    falla_dura("tras_publicacion")
    if registro is not None:   # paso 2: los archivos ya están en su lugar
        registro.publicado()
    marcar(reg, mes, est, "publicado")   # completado recién cuando terminan las etapas posteriores (mensual.py)
    tiempos["publicacion_s"] = round(time.perf_counter() - t, 1)
    return {"salida": rutas["salida"]}
