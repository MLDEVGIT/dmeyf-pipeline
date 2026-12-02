"""Limpieza de datos rotos (features.sql_limpieza, PLAN_PRUEBAS.md § 29): cierre de trimestre y cambio de definición,
sobre datos armados a mano."""
import unittest

import duckdb

from pipeline_competencia02.features import crear_prev, sql_limpieza, sql_mes, sql_tratada

LIMPIEZA = {"cierre_trimestre": ["v"], "cambio_definicion": {"d": 201906}}


def conexion(filas):
    """filas: (cliente, mes, v, d, x)."""
    con = duckdb.connect()
    con.execute("CREATE TABLE crudo (numero_de_cliente BIGINT, foto_mes INTEGER, v DOUBLE, d DOUBLE, x DOUBLE)")
    con.executemany("INSERT INTO crudo VALUES (?, ?, ?, ?, ?)", filas)
    return con


def valores(con, sql, col):
    return {(c, m): v for c, m, v in con.execute(f"SELECT numero_de_cliente, foto_mes, {col} FROM ({sql})").fetchall()}


# cliente 1 en todos los meses 201901–201907; cliente 2 aparece en 201906 (sin el mes anterior);
# cliente 3 falta en 201902 y está en 201903 (su observación anterior es de 201901, no del mes calendario anterior)
FILAS = ([(1, m, 10.0 * (m % 100), 1.0 * (m % 100), 5.0) for m in range(201901, 201908)]
         + [(2, 201906, 60.0, 6.0, 5.0), (2, 201907, 70.0, 7.0, 5.0)]
         + [(3, 201901, 1.0, 1.0, 5.0), (3, 201903, 3.0, 3.0, 5.0)])


class TestSqlLimpieza(unittest.TestCase):
    def setUp(self):
        self.con = conexion(FILAS)

    def test_cierre_toma_el_mes_calendario_anterior(self):
        v = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "v")
        self.assertEqual(v[(1, 201903)], 20.0)    # el de 201902
        self.assertEqual(v[(1, 201906)], 50.0)    # el de 201905

    def test_no_toca_los_meses_que_no_son_cierre(self):
        v = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "v")
        for m in (201901, 201902, 201904, 201905, 201907):
            self.assertEqual(v[(1, m)], 10.0 * (m % 100))

    def test_sin_el_mes_anterior_queda_null(self):
        v = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "v")
        self.assertIsNone(v[(2, 201906)])         # cliente nuevo en el cierre
        self.assertIsNone(v[(3, 201903)])         # su anterior es de 201901, no de 201902

    def test_cambio_de_definicion(self):
        d = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "d")
        for m in range(201901, 201906):
            self.assertIsNone(d[(1, m)])
        self.assertEqual(d[(1, 201906)], 6.0)
        self.assertEqual(d[(1, 201907)], 7.0)

    def test_columnas_no_declaradas_sin_cambios(self):
        x = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "x")
        self.assertTrue(all(v == 5.0 for v in x.values()))

    def test_sin_limpieza_es_la_misma_fuente(self):
        for lim in (None, {}, {"cierre_trimestre": [], "cambio_definicion": {}}):
            self.assertEqual(sql_limpieza("crudo", lim), "SELECT * FROM crudo")

    def test_cierre_con_el_mes_anterior_roto_usa_el_valor_tratado(self):
        # v está rota (en cero) en 201902 para todos: «último valor» la reemplaza por el de 201901, y el cierre de
        # 201903 toma ese valor tratado, no el cero que llegó
        filas = [(1, 201901, 10.0, 1.0, 5.0), (1, 201902, 0.0, 2.0, 5.0), (1, 201903, 99.0, 3.0, 5.0)]
        con = conexion(filas)
        con.execute(f"CREATE VIEW t AS {sql_tratada('crudo', {201902: ['v']}, 'ultimo_valor')}")
        v = valores(con, sql_limpieza("t", LIMPIEZA), "v")
        self.assertEqual(v[(1, 201902)], 10.0)
        self.assertEqual(v[(1, 201903)], 10.0)

    def test_lag_del_mes_siguiente_usa_el_valor_tratado(self):
        con = self.con
        con.execute(f"CREATE TABLE src AS {sql_limpieza('crudo', LIMPIEZA)}")
        crear_prev(con, "src")
        f = con.execute(f"SELECT v, v_lag1, v_delta1 FROM ({sql_mes('src', ['v', 'd', 'x'], 201904)}) "
                        "WHERE numero_de_cliente = 1").fetchone()
        self.assertEqual(f, (40.0, 20.0, 20.0))   # lag1 = 201903 tratado (= 201902), delta con ese valor

    def test_historia_cruda_sin_cambios(self):
        antes = self.con.execute("SELECT * FROM crudo ORDER BY 1, 2").fetchall()
        self.con.execute(f"CREATE TABLE s AS {sql_limpieza('crudo', LIMPIEZA)}")
        self.assertEqual(self.con.execute("SELECT * FROM crudo ORDER BY 1, 2").fetchall(), antes)


if __name__ == "__main__":
    unittest.main()
