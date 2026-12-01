"""Tablas de lectura (agregados.py) contra el Postgres local, con los datos sintéticos de sinteticos_agregados.py.

- registro.insertar_lote: el SQL que arma, NULL en la primera fila, lista vacía, clave repetida, tandas y conflictos.
- La reconstrucción deja las mismas tablas que la actualización mes a mes (tarea 8.3 de esqueleto-del-pipeline).
- La actualización de un mes hace las mismas idas y vueltas con la base con 2 que con 12 meses de historia, y no más
  de 100 (agregados-por-lote). Se cuentan las llamadas a `pg8000.core._flush`: pg8000 vacía el socket una vez por cada
  mensaje que espera respuesta, así que cada llamada es una ida y vuelta con la base.
- Escribir por lote deja las mismas tablas que escribir una fila por sentencia (`tanda=1`, la escritura de antes), con
  un mes que madura.

Con DMEYF_VOLCADO_AGREGADOS=<carpeta>, la prueba de la reconstrucción deja ahí el volcado de los tres meses (un CSV por
tabla), para compararlo con el de otra versión del código. Con DMEYF_VOLCADO_REFERENCIA=<carpeta> (un volcado así,
hecho con el código de antes del lote), la prueba del lote compara además su volcado con ese, archivo por archivo.
"""
import contextlib
import functools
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


class TestSqlLote(unittest.TestCase):
    def test_sql_de_dos_filas(self):
        self.assertEqual(R.sql_lote("t", ["a", "b", "c"], 2, ("a",)),
                         "INSERT INTO t (a, b, c) VALUES (%s, %s, %s), (%s, %s, %s) "
                         "ON CONFLICT (a) DO UPDATE SET b = EXCLUDED.b, c = EXCLUDED.c")
        self.assertEqual(R.sql_lote("t", ["a", "b"], 2, ("a",), pisar=False),
                         "INSERT INTO t (a, b) VALUES (%s, %s), (%s, %s) ON CONFLICT (a) DO NOTHING")
        self.assertEqual(R.sql_lote("t", ["a", "b"], 1, ("a", "b")),
                         "INSERT INTO t (a, b) VALUES (%s, %s) ON CONFLICT (a, b) DO NOTHING")
        self.assertEqual(R.sql_lote("t", ["a"], 2), "INSERT INTO t (a) VALUES (%s), (%s)")


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestInsertarLote(unittest.TestCase):
    def setUp(self):
        self.e = EsquemaSintetico(f"pruebas_lote{os.getpid()}")
        self.cur = self.e.con.cursor()
        self.cur.execute("CREATE TABLE t (a integer PRIMARY KEY, b double precision, c text)")
        self.e.con.commit()

    def tearDown(self):
        self.cur.close()
        self.e.cerrar()

    def filas(self):
        self.cur.execute("SELECT a, b, c FROM t ORDER BY a")
        return [tuple(f) for f in self.cur.fetchall()]

    def test_none_en_la_primera_fila_es_null(self):
        self.assertEqual(R.insertar_lote(self.cur, "t", ["a", "b", "c"], [(1, None, "x"), (2, 1.5, None)], ("a",)), 1)
        self.assertEqual(self.filas(), [(1, None, "x"), (2, 1.5, None)])

    def test_lista_vacia_no_manda_nada(self):
        with contar_idas_y_vueltas() as cuenta:
            self.assertEqual(R.insertar_lote(self.cur, "t", ["a", "b", "c"], [], ("a",)), 0)
        self.assertEqual(cuenta["idas_y_vueltas"], 0)

    def test_clave_repetida_en_tandas_distintas(self):
        filas = [(1, 0.1, "x"), (2, 0.2, "y"), (3, 0.3, "z"), (1, 0.4, "w")]
        with contar_idas_y_vueltas() as cuenta, self.assertRaisesRegex(ValueError, r"t: clave repetida.*'a': 1"):
            R.insertar_lote(self.cur, "t", ["a", "b", "c"], filas, ("a",), tanda=2)
        self.assertEqual(cuenta["idas_y_vueltas"], 0)
        self.assertEqual(self.filas(), [])

    def test_tanda_de_dos_con_cinco_filas(self):
        filas = [(i, i / 10, str(i)) for i in range(5)]
        self.assertEqual(R.insertar_lote(self.cur, "t", ["a", "b", "c"], filas, ("a",), tanda=2), 3)
        self.assertEqual(self.filas(), filas)

    def test_do_nothing_conserva_y_do_update_pisa(self):
        R.insertar_lote(self.cur, "t", ["a", "b", "c"], [(1, 0.1, "viejo"), (2, 0.2, "viejo")], ("a",))
        R.insertar_lote(self.cur, "t", ["a", "b", "c"], [(1, 9.0, "nuevo"), (3, 0.3, "nuevo")], ("a",), pisar=False)
        self.assertEqual(self.filas(), [(1, 0.1, "viejo"), (2, 0.2, "viejo"), (3, 0.3, "nuevo")])
        R.insertar_lote(self.cur, "t", ["a", "b", "c"], [(1, 9.0, "nuevo"), (2, None, "nuevo")], ("a",))
        self.assertEqual(self.filas(), [(1, 9.0, "nuevo"), (2, None, "nuevo"), (3, 0.3, "nuevo")])

    def test_sin_claves_es_insert_simple(self):
        R.insertar_lote(self.cur, "t", ["a", "b", "c"], [(1, 0.1, "x")])
        with self.assertRaises(Exception):   # sin ON CONFLICT, la clave primaria rechaza la repetida
            R.insertar_lote(self.cur, "t", ["a", "b", "c"], [(1, 0.2, "y")])
        self.e.con.rollback()

    def test_tanda_maxima_en_una_sentencia(self):
        n = R.MAX_PARAMETROS // 3
        filas = [(i, float(i), None) for i in range(n)]
        with contar_idas_y_vueltas() as cuenta:
            self.assertEqual(R.insertar_lote(self.cur, "t", ["a", "b", "c"], filas, ("a",)), 1)
        self.assertLessEqual(cuenta["idas_y_vueltas"], 4)   # BEGIN implícito + PARSE, DESCRIBE, BIND/EXECUTE
        self.assertEqual(R.insertar_lote(self.cur, "t", ["a", "b", "c"], filas + [(n, 0.0, None)], ("a",)), 2)
        self.cur.execute("SELECT count(*) FROM t")
        self.assertEqual(self.cur.fetchone()[0], n + 1)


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

    def test_no_crece_con_la_historia(self):
        con_2, con_12 = self.cuenta_del_tercer_mes(2), self.cuenta_del_tercer_mes(12)
        print(f"\nidas y vueltas de actualizar(202003): {con_2} con 2 meses de historia, {con_12} con 12")
        self.assertEqual(con_2, con_12)
        self.assertLessEqual(con_2, 100)


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestMismasTablas(unittest.TestCase):
    def volcado(self, raiz: Path, nombre: str, tanda: int | None) -> dict:
        e = EsquemaSintetico(nombre)
        try:
            corridas = S.registrar_corridas(e.con, raiz)
            with mock.patch.object(A, "insertar_lote", functools.partial(R.insertar_lote, tanda=tanda)):
                resumenes = [A.actualizar(e.con, raiz, mes, corridas[mes]) for mes in S.MESES]
            self.assertEqual(resumenes[-1]["madurado"], S.MESES[0])
            return S.volcar(e.admin, e.nombre)
        finally:
            e.cerrar()

    def test_por_lote_igual_que_fila_por_fila(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = S.armar(Path(d) / "carpeta")
            lote = self.volcado(raiz, f"pruebas_lote{os.getpid()}", None)
            fila_por_fila = self.volcado(raiz, f"pruebas_fila{os.getpid()}", 1)
            self.assertEqual(lote, fila_por_fila)
            referencia = os.environ.get("DMEYF_VOLCADO_REFERENCIA")
            if referencia:
                S.guardar(lote, Path(d) / "volcado")
                for t in lote:
                    self.assertEqual((Path(d) / "volcado" / f"{t}.csv").read_bytes(),
                                     (Path(referencia) / f"{t}.csv").read_bytes(), t)


if __name__ == "__main__":
    unittest.main()
