"""Meses reservados (diseño, decisión 15): de 202007 en adelante no se generan archivos de ensayo ni se elige o ajusta
nada. La única puerta es una medición eventual, declarada y contada:
  - motivo obligatorio;
  - árbol de git limpio (la medición queda atada a un commit);
  - entorno propio `medicion_<n>`, con n de 1 al tope (3): nunca produccion ni ensayo;
  - una fila en `medicion_eventual` de ese entorno; un n ya usado no se repite, así el total no pasa del tope.
Los archivos que entregue la cátedra en input/ no pasan por acá: la corrida mensual los procesa normalmente.
"""
from __future__ import annotations

import getpass
import os
import re

from .registro_corrida import estado_git

PRIMER_RESERVADO = 202007
TOPE_MEDICIONES = 3


class MesReservado(PermissionError):
    pass


def comprobar(meses, medicion: int | None = None, motivo: str | None = None, con=None,
              git=estado_git) -> dict | None:
    """Nada si ningún mes es reservado. Si alguno lo es, exige una medición eventual válida y la registra en
    `medicion_<n>.medicion_eventual` (con `con`); devuelve sus datos. Si no, MesReservado."""
    reservados = sorted(m for m in meses if m >= PRIMER_RESERVADO)
    if not reservados:
        return None
    if medicion is None:
        raise MesReservado(f"{reservados} son meses reservados (desde {PRIMER_RESERVADO}): solo con una medición "
                           f"eventual (--medicion N --motivo …)")
    if not (motivo or "").strip():
        raise MesReservado("una medición eventual exige un motivo")
    if not 1 <= medicion <= TOPE_MEDICIONES:
        raise MesReservado(f"medición {medicion}: el tope configurado es {TOPE_MEDICIONES}")
    commit, cambios = git()
    if commit is None or cambios:
        raise MesReservado("una medición eventual exige el árbol de git limpio (sin cambios sin commitear)")
    esquema = f"medicion_{medicion}"
    if con is None:
        raise MesReservado("una medición eventual se registra en la base: falta la conexión")
    cur = con.cursor()
    cur.execute("SELECT 1 FROM information_schema.tables WHERE table_schema = %s AND table_name = 'medicion_eventual'",
                (esquema,))
    if not cur.fetchone():
        cur.close()
        raise MesReservado(f"el entorno {esquema} no existe: crearlo con registro migrar --entorno {esquema}")
    cur.execute(f"SELECT count(*) FROM {esquema}.medicion_eventual")
    if cur.fetchone()[0]:
        cur.close()
        raise MesReservado(f"la medición {medicion} ya se usó: el total no puede pasar de {TOPE_MEDICIONES}")
    quien = os.environ.get("DMEYF_QUIEN") or getpass.getuser()
    for m in reservados:
        cur.execute(f"INSERT INTO {esquema}.medicion_eventual (mes, motivo, quien) VALUES (%s, %s, %s)",
                    (m, f"{motivo} (commit {commit[:12]})", quien))
    con.commit()
    cur.close()
    return {"esquema": esquema, "meses": reservados, "motivo": motivo, "commit": commit}


def es_entorno_de_medicion(nombre: str | None) -> bool:
    return bool(nombre and re.fullmatch(r"medicion_[1-9]\d*", nombre))
