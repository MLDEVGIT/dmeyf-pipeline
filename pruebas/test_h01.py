"""H01 — rondas y búsqueda de hiperparámetros (PLAN_PRUEBAS.md § 41)."""
import json
import math
import unittest

from evaluacion import pliegues as PL
from pipeline_competencia02.config import RAIZ

ETAPA_1_R02 = RAIZ / "resultados" / "r02_pliegues_etapa1.json"   # la referencia de H01 es cf01_m25 (§ 41, punto 0)


class TestEfectoDetectable(unittest.TestCase):
    """Los números del § 41, punto 9, recalculados desde el ruido de la etapa 1 de R02."""

    def setUp(self):
        self.sigma = json.loads(ETAPA_1_R02.read_text(encoding="utf-8"))["nulo"]["sigma_suma"]

    def efecto_con(self, p: float, sigma: float, pliegues: int) -> float:
        """El δ por mes con potencia p (bisección: la potencia crece con δ)."""
        a, b = 0.0, 10 * sigma
        for _ in range(100):
            m = (a + b) / 2
            a, b = (m, b) if PL.potencia(m, sigma, pliegues=pliegues) < p else (a, m)
        return a

    def test_condicion_1_con_el_sigma_de_r02(self):
        self.assertEqual(round(self.sigma / 1e6, 2), 4.93)
        for p, cociente, millones in ((0.5, 0.50, 2.46), (0.8, 0.67, 3.31), (0.9, 0.76, 3.75)):
            d = self.efecto_con(p, self.sigma, 4)
            self.assertEqual(round(d / self.sigma, 2), cociente, p)
            self.assertEqual(round(d / 1e6, 2), millones, p)
        self.assertEqual(round(100 * PL.potencia(5e6, self.sigma)), 99)
        self.assertGreater(PL.potencia(10e6, self.sigma), 0.9999)

    def test_condicion_3_en_unidades_de_sigma_fuera(self):
        for p, cociente in ((0.5, 1.00), (0.8, 1.34), (0.9, 1.52)):
            self.assertEqual(round(self.efecto_con(p, 1.0, 2), 2), cociente, p)

    def test_guia_de_sigma_fuera_con_pliegues_independientes(self):
        s = json.loads(ETAPA_1_R02.read_text(encoding="utf-8"))["nulo"]["sigma"]
        guia = math.hypot(s["201908"], s["201909"])
        self.assertEqual(round(guia / 1e6, 2), 3.75)
        self.assertEqual(round(self.efecto_con(0.8, guia, 2) / 1e6, 1), 5.0)
        self.assertEqual(round(100 * PL.potencia(5e6, guia, pliegues=2)), 79)


if __name__ == "__main__":
    unittest.main()
