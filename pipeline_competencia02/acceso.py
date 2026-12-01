"""Roles y permisos de la base del registro (diseño, decisión 12). Lo corre la administradora de la base.

Tres roles sin login, a los que se suman los usuarios:
  - operador: escribe el registro de los entornos compartidos (produccion, ensayo, medicion_<n>). Lo tiene la cuenta
    de servicio de las VMs: produccion se escribe solo desde una VM.
  - lector:   lee los entornos compartidos. Lo tiene cada integrante.
  - tablero:  lee solo las tablas que muestra el tablero (se le dan cuando existan las tablas de lectura).
Además, cada integrante tiene su esquema pruebas_<usuario>, donde escribe con su propio usuario.

Un entorno compartido es un esquema cuyo dueño es `operador`. Quien escribe en él lo hace con ese rol
(`registro.usar_esquema` hace SET ROLE al dueño), así las tablas quedan de `operador` y los privilegios por defecto
le dan SELECT a `lector` sobre todas, incluso las de migraciones futuras.

  python -m pipeline_competencia02.acceso roles
  python -m pipeline_competencia02.acceso entorno produccion
  python -m pipeline_competencia02.acceso integrante <email> --usuario <nombre>     # lector + pruebas_<nombre>
  python -m pipeline_competencia02.acceso vm <usuario de base de la cuenta de servicio>
  python -m pipeline_competencia02.acceso tablero <usuario de base del tablero> --esquemas produccion ensayo

Todo es idempotente: correrlo dos veces no cambia nada.
"""
from __future__ import annotations

import argparse
import sys

from .registro import conectar, validar_esquema

ROLES = ("operador", "lector", "tablero")
# lo único que lee el tablero: el registro (lo filtra con una lista cerrada de campos) y las tablas de lectura
TABLAS_TABLERO = ("corrida", "etapa", "evento", "publicacion", "medicion_eventual", "dim_mes", "dim_estrategia", "dim_variable", "dim_etapa",
                  "h_estrategia_mes", "h_curva_ganancia", "h_calidad", "h_etapa_corrida", "h_coincidencia",
                  "h_incidente", "h_importancia")


def _q(nombre: str) -> str:
    """Identificador entre comillas (los usuarios de Cloud SQL son mails)."""
    return '"' + nombre.replace('"', '""') + '"'


def _existe_rol(cur, rol: str) -> bool:
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (rol,))
    return cur.fetchone() is not None


def preparar_roles(con) -> None:
    cur = con.cursor()
    for rol in ROLES:
        if not _existe_rol(cur, rol):
            cur.execute(f"CREATE ROLE {rol} NOLOGIN")
    # En Postgres 16+, quien crea un rol no puede asumirlo: la administradora necesita ser miembro de operador para
    # crear esquemas a su nombre.
    cur.execute("GRANT operador TO CURRENT_USER WITH SET TRUE")
    con.commit()
    cur.close()


def preparar_entorno(con, esquema: str) -> None:
    """Esquema compartido: dueño operador, lectura para lector (también de las tablas que se creen después)."""
    e = validar_esquema(esquema)
    if e.startswith("pruebas_"):
        raise ValueError("los esquemas pruebas_<usuario> son de cada integrante: usar `integrante`")
    cur = con.cursor()
    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {e} AUTHORIZATION operador")
    cur.execute(f"ALTER SCHEMA {e} OWNER TO operador")
    cur.execute(f"GRANT USAGE ON SCHEMA {e} TO lector")
    cur.execute(f"ALTER DEFAULT PRIVILEGES FOR ROLE operador IN SCHEMA {e} GRANT SELECT ON TABLES TO lector")
    cur.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {e} TO lector")
    con.commit()
    cur.close()


def dar_acceso_integrante(con, usuario_db: str, nombre: str) -> str:
    """lector sobre los entornos compartidos y un esquema pruebas_<nombre> propio. Devuelve el esquema."""
    esquema = validar_esquema(f"pruebas_{nombre}")
    cur = con.cursor()
    cur.execute(f"GRANT lector TO {_q(usuario_db)}")
    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")
    cur.execute(f"GRANT USAGE, CREATE ON SCHEMA {esquema} TO {_q(usuario_db)}")
    con.commit()
    cur.close()
    return esquema


def dar_acceso_tablero(con, usuario_db: str, esquemas: list[str]) -> None:
    """El rol `tablero` lee solo TABLAS_TABLERO de los esquemas que muestra (y nada de control_calidad por cliente,
    envios ni medicion_eventual); la cuenta del tablero (Cloud Run) es miembro de ese rol."""
    cur = con.cursor()
    for e in esquemas:
        e = validar_esquema(e)
        cur.execute(f"GRANT USAGE ON SCHEMA {e} TO tablero")
        # solo las tablas que el esquema ya tiene: un esquema en una migración anterior (produccion con la versión
        # de la clase) no tiene las nuevas, y el tablero las muestra vacías; al migrarlo, se vuelve a correr esto
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = %s", (e,))
        hay = {r[0] for r in cur.fetchall()}
        tablas = [t for t in TABLAS_TABLERO if t in hay]
        if tablas:
            cur.execute(f"GRANT SELECT ON {', '.join(f'{e}.{t}' for t in tablas)} TO tablero")
    cur.execute(f"GRANT tablero TO {_q(usuario_db)}")
    con.commit()
    cur.close()


def dar_acceso_vm(con, usuario_db: str) -> None:
    cur = con.cursor()
    cur.execute(f"GRANT operador TO {_q(usuario_db)}")
    con.commit()
    cur.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Roles y permisos de la base del registro.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("roles")
    p = sub.add_parser("entorno")
    p.add_argument("esquemas", nargs="+")
    p = sub.add_parser("integrante")
    p.add_argument("usuario_db", help="usuario de base (en Cloud SQL, el mail de la cuenta de Google)")
    p.add_argument("--usuario", required=True, help="nombre corto para el esquema pruebas_<usuario>")
    p = sub.add_parser("vm")
    p.add_argument("usuario_db")
    p = sub.add_parser("tablero")
    p.add_argument("usuario_db")
    p.add_argument("--esquemas", nargs="+", required=True)
    a = ap.parse_args(argv)
    con = conectar()
    try:
        preparar_roles(con)
        if a.cmd == "entorno":
            for e in a.esquemas:
                preparar_entorno(con, e)
                print(f"{e}: dueño operador, lectura para lector")
        elif a.cmd == "integrante":
            print(f"{a.usuario_db}: lector y {dar_acceso_integrante(con, a.usuario_db, a.usuario)}")
        elif a.cmd == "tablero":
            dar_acceso_tablero(con, a.usuario_db, a.esquemas)
            print(f"{a.usuario_db}: tablero sobre {a.esquemas}")
        elif a.cmd == "vm":
            dar_acceso_vm(con, a.usuario_db)
            print(f"{a.usuario_db}: operador")
        else:
            print("roles: " + ", ".join(ROLES))
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
