"""Respaldo de los datos del mes, apenas se publican: la salida, la historia y el diagnóstico al bucket, para que un
mes publicado no viva solo en una VM descartable (respaldo.py). Sin `respaldo` en entorno.json, no hace nada."""
from __future__ import annotations

from .. import respaldo


def correr(ctx) -> dict:
    cfg = ctx.datos["env"].cfg
    if not cfg.get("respaldo"):
        return {"sin_respaldo": True}
    return respaldo.respaldar_mes(ctx.datos["env"].raiz, cfg, ctx.mes)
