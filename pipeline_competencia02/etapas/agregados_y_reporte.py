"""Agregados y reporte, después de publicar (diseño, decisión 6): recalcula en una transacción las filas de lectura del
mes M y las del mes M−2, cuya clase madura con M (agregados.py). Sin registro en la base, no hace nada."""
from __future__ import annotations

from .. import agregados
from ..registro import conectar, usar_esquema
from .publicacion import falla_inyectada


def correr(ctx) -> dict:
    d = ctx.datos
    falla_inyectada("en_agregados")   # solo para pruebas: una etapa posterior a la publicación que falla
    registro = d.get("registro")
    if registro is None:
        return {"sin_registro": True}
    esquema = d["env"].cfg["registro"]["esquema"]
    con = conectar()
    try:
        usar_esquema(con, esquema)
        r = agregados.actualizar(con, d["env"].raiz, ctx.mes, d.get("corrida_que_publico", registro.id))
    finally:
        con.close()
    # la copia guardada del reporte, con los datos incrustados (respaldo la copia al bucket público)
    from ..tablero import Base, copia_guardada
    base = Base()
    try:
        r["reporte"] = str(copia_guardada(base, esquema, d["env"].raiz / "reporte" / "index.html"))
    finally:
        base.con.close()
    return r
