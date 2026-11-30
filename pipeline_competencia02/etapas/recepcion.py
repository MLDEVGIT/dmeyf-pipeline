"""Recepción: input/<mes>.csv (copiado desde --copiar-desde si hace falta), con su tamaño, sha256 y fechas."""
from __future__ import annotations

import os
import shutil
import time

from ..comun import sha256


def correr(ctx) -> dict:
    d = ctx.datos
    rep, entrada, origen = d["rep"], d["entrada"], d.get("copiar_desde")
    if origen:
        if entrada.exists() and sha256(entrada) != sha256(origen):
            raise FileExistsError(f"{entrada.name} ya existe con otro contenido")
        if not entrada.exists():
            tmp = entrada.with_name(entrada.name + f".tmp-{os.getpid()}")
            shutil.copyfile(origen, tmp)
            os.replace(tmp, entrada)
        rep["entrada"]["copiado_desde"] = str(origen)
    if not entrada.exists():
        raise FileNotFoundError(f"no existe {rep['entrada']['archivo']}")
    st = entrada.stat()
    rep["entrada"].update({"bytes": st.st_size, "sha256": sha256(entrada),
                           "creado_o_copiado": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_ctime)),
                           "modificado": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime))})
    return {"bytes": st.st_size}
