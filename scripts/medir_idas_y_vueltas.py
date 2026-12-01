"""Cuenta las idas y vueltas con la base de `agregados.actualizar` sobre una carpeta de ejecución real, en un esquema
nuevo del Postgres local, y estima cuánto tardaría lejos de la base (agregados-por-lote, design.md, decisión 6).

Una ida y vuelta es una llamada a `pg8000.core._flush`: pg8000 vacía el socket cada vez que manda un mensaje que espera
respuesta. Una sentencia sin parámetros es 1; una con parámetros son 3 (PARSE, DESCRIBE y BIND/EXECUTE, cada una con
su SYNC). Desde lejos, el tiempo de la etapa es ≈ idas y vueltas × latencia (≈ 170 ms desde la Mac hasta Cloud SQL).

Lo que NO cuenta:
  - el bloque de la corrida (DELETE de h_calidad del mes y los 4 INSERT … SELECT desde control_calidad y etapa: 15
    idas y vueltas que no crecen con nada), porque corre con corrida_id = None;
  - la curva de ganancia y el UPDATE de lo que madura, si ningún mes de la carpeta tiene publicados M−2 y M−1 (en
    vivo_agus, 201911 y 201912 no están): los cubre la prueba sintética (pruebas/test_agregados_lote.py).

Escribe solo en el esquema medicion_<pid> de DMEYF_PG_URL, que se crea vacío y se borra al terminar; se niega a correr
sin DMEYF_PG_URL (no toca Cloud SQL). Con --volcado deja las tablas en CSV ordenado, para compararlas con `diff -r`
contra las que dejó otra versión del código.

Uso:
  DMEYF_PG_URL=postgresql://dmeyf:dmeyf@localhost:5433/dmeyf \\
    python scripts/medir_idas_y_vueltas.py --carpeta <RUTAS.entornos>/vivo_agus --meses 202001 202002 [--volcado DIR]
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from unittest import mock
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import pg8000.core  # noqa: E402
import pg8000.dbapi  # noqa: E402

from pipeline_competencia02 import agregados, registro  # noqa: E402
from pruebas.sinteticos_agregados import guardar, volcar  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--carpeta", type=Path, required=True, help="carpeta de ejecución (entorno) con meses publicados")
    ap.add_argument("--meses", type=int, nargs="+", required=True)
    ap.add_argument("--latencia-ms", type=float, default=170.0)
    ap.add_argument("--volcado", type=Path, help="carpeta donde dejar las tablas en CSV")
    a = ap.parse_args(argv)
    if not os.environ.get("DMEYF_PG_URL"):
        sys.exit("se niega: sin DMEYF_PG_URL (la medición va contra el Postgres local, nunca contra Cloud SQL)")
    esquema = f"medicion_{os.getpid()}"
    cuenta = {"idas_y_vueltas": 0, "sentencias": 0, "con_parametros": 0}
    flush, execute = pg8000.core._flush, pg8000.dbapi.Cursor.execute

    def contar_flush(sock):
        cuenta["idas_y_vueltas"] += 1
        return flush(sock)

    def contar_execute(self, operation, args=(), stream=None):
        cuenta["sentencias"] += 1
        cuenta["con_parametros"] += bool(args)
        return execute(self, operation, args, stream)

    print("# no cuenta el bloque de la corrida (corrida_id = None: 15 idas y vueltas fijas) ni, si ningún mes madura, "
          "la curva de ganancia ni el UPDATE de lo maduro")
    print(f"# esquema {esquema} en {urlparse(os.environ['DMEYF_PG_URL']).hostname}, latencia supuesta "
          f"{a.latencia_ms:g} ms")
    con = registro.conectar()
    try:
        registro.migrar(con, esquema)
        registro.usar_esquema(con, esquema)
        con.commit()
        for mes in a.meses:
            cuenta.update(idas_y_vueltas=0, sentencias=0, con_parametros=0)
            t = time.perf_counter()
            with mock.patch.object(pg8000.core, "_flush", contar_flush), \
                    mock.patch.object(pg8000.dbapi.Cursor, "execute", contar_execute):
                r = agregados.actualizar(con, a.carpeta, mes, None)
            local = time.perf_counter() - t
            n = cuenta["idas_y_vueltas"]
            print(f"{mes}: {cuenta['sentencias']} sentencias ({cuenta['con_parametros']} con parámetros), {n} idas y vueltas, local {local:.2f} s, "
                  f"estimado a {a.latencia_ms:g} ms {n * a.latencia_ms / 1000:.0f} s | madurado {r['madurado']}"
                  + (f" | importancia {r['importancia']}" if "importancia" in r else ""))
        if a.volcado:
            guardar(volcar(con, esquema), a.volcado)
            print(f"# volcado en {a.volcado}")
    finally:
        con.rollback()
        cur = con.cursor()
        cur.execute(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
        con.commit()
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
