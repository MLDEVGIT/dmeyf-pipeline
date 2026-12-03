"""Regla de mejora de P01 y L01 (evaluacion/regla_mejora.py) con casos armados a mano."""
import unittest

from evaluacion.regla_mejora import regla_mejora

TAU = 0.0086


def ev(ganancia, semillas, transferencia):
    return {"por_mes": {m: {"ganancia": g, "por_semilla": s} for m, g, s in zip(("201908", "201909"), ganancia, semillas)},
            "transferencia_peor_caso": transferencia}


REF = ev([199.0, 245.0], [[10.0] * 20, [20.0] * 20], 0.0200)


def a_favor(k, base):
    """20 semillas: las primeras k ganan 1 a la referencia, el resto pierde 1."""
    return [base + 1] * k + [base - 1] * (20 - k)


class TestReglaMejora(unittest.TestCase):
    def test_cumple_las_tres(self):
        r = regla_mejora(ev([200.0, 246.0], [a_favor(15, 10), a_favor(16, 20)], 0.0280), REF, TAU)
        self.assertTrue(r["mejora"])
        self.assertEqual(r["2_semillas_a_favor_en_cada_mes"]["por_mes"]["201909"]["positivas"], 16)
        self.assertAlmostEqual(r["3_transferencia"]["tope"], 0.0286)

    def test_falla_el_ensamble_en_un_mes(self):
        r = regla_mejora(ev([200.0, 245.0], [a_favor(20, 10), a_favor(20, 20)], 0.0), REF, TAU)  # 201909 empata
        self.assertFalse(r["1_ensamble_mayor_en_cada_mes"]["cumple"])
        self.assertTrue(r["2_semillas_a_favor_en_cada_mes"]["cumple"])
        self.assertFalse(r["mejora"])

    def test_falla_las_semillas_en_un_mes(self):
        r = regla_mejora(ev([200.0, 246.0], [a_favor(20, 10), a_favor(14, 20)], 0.0), REF, TAU)
        self.assertFalse(r["2_semillas_a_favor_en_cada_mes"]["cumple"])
        self.assertFalse(r["mejora"])

    def test_falla_la_transferencia(self):
        r = regla_mejora(ev([200.0, 246.0], [a_favor(20, 10), a_favor(20, 20)], 0.0287), REF, TAU)
        self.assertFalse(r["3_transferencia"]["cumple"])
        self.assertFalse(r["mejora"])

    def test_empate_en_una_semilla_no_cuenta(self):
        s = [11.0] * 14 + [10.0] + [9.0] * 5      # 14 a favor, 1 empate
        r = regla_mejora(ev([200.0, 246.0], [s, a_favor(20, 20)], 0.0), REF, TAU)
        self.assertEqual(r["2_semillas_a_favor_en_cada_mes"]["por_mes"]["201908"]["positivas"], 14)
        self.assertFalse(r["mejora"])

    def test_semillas_o_meses_distintos(self):
        with self.assertRaises(ValueError):
            regla_mejora(ev([200.0, 246.0], [[1.0] * 19, [1.0] * 20], 0.0), REF, TAU)
        with self.assertRaises(ValueError):
            regla_mejora({"por_mes": {"201908": REF["por_mes"]["201908"]}, "transferencia_peor_caso": 0.0}, REF, TAU)


if __name__ == "__main__":
    unittest.main()
