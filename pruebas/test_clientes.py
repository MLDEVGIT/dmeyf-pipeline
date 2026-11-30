"""6.5: clientes. Nuevo sin historia, que saltea un mes, que falta en M+1 y vuelve en M+2, que desaparece; mes sin
bajas y con muy pocas. Todos los clientes del archivo reciben sus variables, y la clase es la esperada."""
import unittest

import duckdb
import numpy as np

from evaluacion.ganancia import COSTO_ENVIO, PREMIO_BRUTO, curva
from evaluacion.target import etiquetar
from pipeline_competencia02 import retrospectiva as R
from pipeline_competencia02.features import crear_prev, sql_mes

# cliente 1: siempre; 2: nuevo en 202003; 3: saltea 202002
FILAS = [(1, 202001, 10.0), (1, 202002, 20.0), (1, 202003, 30.0),
         (2, 202003, 5.0),
         (3, 202001, 7.0), (3, 202003, 9.0)]


class TestClientes(unittest.TestCase):
    def setUp(self):
        self.con = duckdb.connect()
        self.con.execute("CREATE TABLE src (numero_de_cliente BIGINT, foto_mes INTEGER, x DOUBLE)")
        self.con.executemany("INSERT INTO src VALUES (?, ?, ?)", FILAS)
        crear_prev(self.con, "src")
        self.f = {r[0]: r[1:] for r in self.con.execute(
            f"SELECT numero_de_cliente, x, x_lag1, x_lag2 FROM ({sql_mes('src', ['x'], 202003)})").fetchall()}

    def test_todos_los_clientes_del_mes_tienen_variables(self):
        self.assertEqual(sorted(self.f), [1, 2, 3])

    def test_cliente_nuevo_sin_historia(self):
        self.assertEqual(self.f[2], (5.0, None, None))

    def test_cliente_que_saltea_un_mes(self):
        # lag por fila: la observación previa es 202001 (no hay 202002); así se entrenaron los modelos
        self.assertEqual(self.f[3], (9.0, 7.0, None))
        m1 = self.con.execute("SELECT m1 FROM prev WHERE numero_de_cliente = 3 AND foto_mes = 202003").fetchone()[0]
        self.assertEqual(m1, 202001)

    def test_clase_por_presencia(self):
        en1 = np.array([True, True, False, False])   # presente en M+1
        en2 = np.array([True, False, True, False])   # presente en M+2
        self.assertEqual(list(etiquetar(en1, en2)), ["CONTINUA", "BAJA+2", "CONTINUA", "BAJA+1"])
        # el tercero falta en M+1 y vuelve en M+2: CONTINUA

    def test_mes_sin_bajas(self):
        score = np.array([0.9, 0.5, 0.1])
        sin_bajas = np.zeros(3, dtype=bool)
        self.assertIsNone(R.auc(score, sin_bajas))
        g = curva(score, sin_bajas, np.array([1, 2, 3]))
        self.assertEqual(list(g), [-COSTO_ENVIO, -2 * COSTO_ENVIO, -3 * COSTO_ENVIO])

    def test_mes_con_muy_pocas_bajas(self):
        score = np.array([0.9, 0.5, 0.1, 0.05])
        una = np.array([False, True, False, False])
        self.assertEqual(R.auc(score, una), 2 / 3)
        g = curva(score, una, np.array([1, 2, 3, 4]))
        self.assertEqual(int(np.argmax(g)) + 1, 2)
        self.assertEqual(g[1], PREMIO_BRUTO - 2 * COSTO_ENVIO)


if __name__ == "__main__":
    unittest.main()
