"""Tablas de lectura (agregados.py) contra el Postgres local, con los datos sintéticos de sinteticos_agregados.py.

- La reconstrucción deja las mismas tablas que la actualización mes a mes (tarea 8.3 de esqueleto-del-pipeline).
- La actualización de un mes hace las mismas idas y vueltas con la base con 2 que con 12 meses de historia, y no más
  de 100 (agregados-por-lote). Se cuentan las llamadas a `pg8000.core._flush`: pg8000 vacía el socket una vez por cada
  mensaje que espera respuesta, así que cada llamada es una ida y vuelta con la base.

Con DMEYF_VOLCADO_AGREGADOS=<carpeta>, la prueba de la reconstrucción deja ahí el volcado de los tres meses (un CSV por
tabla), para compararlo con el de otra versión del código.
"""
import contextlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pg8000.core

from pipeline_competencia02 import agregados as A
from pipeline_competencia02 import registro as R
from pruebas import sinteticos_agregados as S
from pruebas.test_registro import base_local, hay_base_local


@contextlib.contextmanager
def contar_idas_y_vueltas():
    """Cuenta las llamadas a pg8000.core._flush dentro del bloque: {'idas_y_vueltas': n}."""
    cuenta = {"idas_y_vueltas": 0}
    original = pg8000.core._flush

    def flush(sock):
        cuenta["idas_y_vueltas"] += 1
        return original(sock)
    with mock.patch.object(pg8000.core, "_flush", flush):
        yield cuenta


class EsquemaSintetico:
    """Un esquema migrado del Postgres local y una conexión que lo usa; se borra al cerrar."""

    def __init__(self, nombre: str):
        self.nombre = nombre
        self.admin = base_local()
        cur = self.admin.cursor()
        cur.execute(f"DROP SCHEMA IF EXISTS {nombre} CASCADE")
        self.admin.commit()
        cur.close()
        R.migrar(self.admin, nombre)
        self.con = base_local()
        R.usar_esquema(self.con, nombre)
        self.con.commit()

    def cerrar(self):
        self.con.close()
        self.admin.rollback()
        cur = self.admin.cursor()
        cur.execute(f"DROP SCHEMA IF EXISTS {self.nombre} CASCADE")
        self.admin.commit()
        self.admin.close()


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestReconstruccion(unittest.TestCase):
    def test_reconstruir_igual_a_mes_a_mes(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = S.armar(Path(d) / "carpeta")
            e = EsquemaSintetico(f"pruebas_agr{os.getpid()}")
            try:
                corridas = S.registrar_corridas(e.con, raiz)
                resumenes = [A.actualizar(e.con, raiz, mes, corridas[mes]) for mes in S.MESES]
                incremental = S.volcar(e.admin, e.nombre)
                self.assertEqual([r["madurado"] for r in resumenes], [None, None, 202001])
                self.assertEqual(len(incremental["h_curva_ganancia"]) - 1, 2 * 80)
                self.assertEqual(len(incremental["h_importancia"]) - 1, 2 * A.TOP_IMPORTANCIA)
                self.assertEqual(len(incremental["h_calidad"]) - 1, (2 + 3) * len(S.VARIABLES))
                self.assertEqual(len(incremental["h_etapa_corrida"]) - 1, 3 * (len(S.ETAPAS) - 2))
                if os.environ.get("DMEYF_VOLCADO_AGREGADOS"):
                    S.guardar(incremental, Path(os.environ["DMEYF_VOLCADO_AGREGADOS"]))
                A.reconstruir(e.con, raiz)
                self.assertEqual(S.volcar(e.admin, e.nombre), incremental)
            finally:
                e.cerrar()


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestIdasYVueltas(unittest.TestCase):
    def cuenta_del_tercer_mes(self, meses_historia: int) -> int:
        """Idas y vueltas de `actualizar` de 202003 (con corrida, y madurando 202001) después de 202001 y 202002."""
        with tempfile.TemporaryDirectory() as d:
            raiz = S.armar(Path(d) / "carpeta", meses_historia=meses_historia)
            e = EsquemaSintetico(f"pruebas_iyv{os.getpid()}")
            try:
                corridas = S.registrar_corridas(e.con, raiz)
                for mes in S.MESES[:2]:
                    A.actualizar(e.con, raiz, mes, corridas[mes])
                with contar_idas_y_vueltas() as cuenta:
                    r = A.actualizar(e.con, raiz, S.MESES[2], corridas[S.MESES[2]])
                self.assertEqual(r["madurado"], S.MESES[0])
            finally:
                e.cerrar()
        return cuenta["idas_y_vueltas"]

    @unittest.expectedFailure   # hasta que agregados escriba por lote (agregados-por-lote, grupo 2)
    def test_no_crece_con_la_historia(self):
        con_2, con_12 = self.cuenta_del_tercer_mes(2), self.cuenta_del_tercer_mes(12)
        print(f"\nidas y vueltas de actualizar(202003): {con_2} con 2 meses de historia, {con_12} con 12")
        self.assertEqual(con_2, con_12)
        self.assertLessEqual(con_2, 100)


if __name__ == "__main__":
    unittest.main()
