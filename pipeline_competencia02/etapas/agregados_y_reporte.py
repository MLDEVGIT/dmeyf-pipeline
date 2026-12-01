"""Agregados y reporte, después de publicar (diseño, decisión 6).

1. Con registro en la base: recalcula en una transacción las filas de lectura del mes M y las del mes M−2, cuya clase
   madura con M (agregados.py). Son las que lee el tablero en vivo (tablero/servidor.py, Cloud Run).
2. Siempre (con o sin base): la importancia de las variables del catálogo del mes, una vez por catálogo
   (diagnosticos/importancia_<huella>.json, agregados.importancia_del_catalogo), para que el reporte guardado la
   muestre sin base. Si falla, queda el error y se sigue.
3. Siempre (con o sin base): el reporte guardado, registro/reporte_seguimiento.html (reporte_html.py), con el mes que
   se acaba de publicar. Es el único reporte guardado: la etapa `respaldo` sube esa misma página al bucket público.
   Antes se actualiza la retrospectiva de los meses completados, para que M−2 aparezca con su ganancia.
   Si el HTML falla, la etapa no falla (la salida ya está publicada): queda el error en el resultado y en el log.
"""
from __future__ import annotations

from .. import agregados
from .. import retrospectiva as R
from ..estado_mes import generar_html, meses_completados
from ..registro import conectar, usar_esquema
from ..registro_corrida import meses_completados as meses_completados_base
from .publicacion import falla_inyectada


def correr(ctx) -> dict:
    d = ctx.datos
    falla_inyectada("en_agregados")   # solo para pruebas: una etapa posterior a la publicación que falla
    env = d["env"]
    registro = d.get("registro")
    r: dict = {"sin_registro": True} if registro is None else {}
    completados = None
    if registro is not None:
        con = conectar()
        try:
            usar_esquema(con, env.cfg["registro"]["esquema"])
            r = agregados.actualizar(con, env.raiz, ctx.mes, d.get("corrida_que_publico", registro.id))
            completados = sorted(meses_completados_base(con))   # con registro, la base decide (tarea 5.8)
        finally:
            con.close()
    try:
        agregados.importancia_del_catalogo(env.raiz, *agregados.catalogo_del_mes(env.raiz, ctx.mes))
    except Exception as e:  # noqa: BLE001 — sin importancia el reporte se genera igual (el bloque lo dice)
        r["importancia_error"] = repr(e)
    try:
        R.actualizar(env.raiz, completados if completados is not None else meses_completados(env))
    except Exception as e:  # noqa: BLE001 — la retrospectiva se reintenta al regenerar el reporte acumulado
        r["retrospectiva_error"] = repr(e)
    html = generar_html(env, incluir=ctx.mes)
    r["reporte"] = html.get("archivo")
    if html.get("error"):
        r["reporte_error"] = html["error"]
    return r
