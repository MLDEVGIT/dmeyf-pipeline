"""Respaldo final de la corrida: exporta el esquema del registro (COPY de cada tabla a CSV) y sincroniza la carpeta
de ejecución, con el log, el reporte y la exportación, con el bucket (respaldo.py). Sin `respaldo`, no hace nada."""
from __future__ import annotations

from .. import respaldo


def correr(ctx) -> dict:
    cfg = ctx.datos["env"].cfg
    if not cfg.get("respaldo") or not cfg.get("registro"):
        return {"sin_respaldo": True}
    return respaldo.respaldar_todo(ctx.datos["env"].raiz, cfg)
