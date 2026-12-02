"""L01, criterio de existencia de los patrones (PLAN_PRUEBAS.md § 29, punto 1) sobre series armadas a mano."""
import unittest

import duckdb

from experimentos import l01_series as L

MESES = [str(m) for m in L.MESES]


def serie(medias, no_ceros=None):
    no_ceros = no_ceros or [0.5] * 12
    return {m: {"media": v, "ceros": 0.0, "faltantes": 0.0, "no_ceros_obs": nz}
            for m, v, nz in zip(MESES, medias, no_ceros)}


#             01   02   03   04   05   06   07   08   09   10   11   12
PLANA = [100, 101, 100, 102, 101, 100, 101, 102, 101, 100, 101, 102]


def con_saltos(cierres):
    v = list(PLANA)
    for m in cierres:
        v[m - 1] = v[m - 2] * 1.5   # salta 50 % y vuelve al mes siguiente
    return v


class CriterioCierre(unittest.TestCase):
    def test_salto_en_tres_de_cuatro_entra(self):
        r = L.criterio_cierre(serie(con_saltos([3, 6, 9])))
        self.assertEqual(r["cierres_con_salto"], 3)
        self.assertTrue(r["entra"])

    def test_salto_en_dos_no_entra(self):
        r = L.criterio_cierre(serie(con_saltos([3, 6])))
        self.assertEqual(r["cierres_con_salto"], 2)
        self.assertFalse(r["entra"])

    def test_diciembre_sin_vuelta_cuenta(self):
        r = L.criterio_cierre(serie(con_saltos([3, 6, 12])))
        self.assertIsNone(r["cierres"]["201912"]["vuelta"])
        self.assertTrue(r["cierres"]["201912"]["salto"])
        self.assertTrue(r["entra"])

    def test_escalon_sin_vuelta_no_es_salto(self):
        v = list(PLANA)
        for i in range(2, 12):   # sube en marzo y se queda
            v[i] *= 1.5
        self.assertFalse(L.criterio_cierre(serie(v))["cierres"]["201903"]["salto"])

    def test_salto_chico_frente_al_ruido_no_entra(self):
        ruidosa = [100, 110, 100, 110, 100, 110, 100, 110, 100, 110, 100, 110]
        self.assertFalse(L.criterio_cierre(serie(ruidosa))["entra"])


class CriterioDefinicion(unittest.TestCase):
    def test_cambio_de_nivel_en_junio_entra(self):
        v = [10] * 5 + [30] * 7
        r = L.criterio_definicion(serie(v))
        self.assertTrue(r["media"]["cumple"])
        self.assertTrue(r["entra"])

    def test_cambio_en_no_ceros_entra(self):
        r = L.criterio_definicion(serie(PLANA, [0.1] * 5 + [0.4] * 7))
        self.assertFalse(r["media"]["cumple"])
        self.assertTrue(r["entra"])

    def test_serie_estable_no_entra(self):
        self.assertFalse(L.criterio_definicion(serie(PLANA))["entra"])

    def test_cero_antes_entra(self):
        self.assertTrue(L.criterio_definicion(serie([0] * 5 + [30] * 7))["entra"])


class Series(unittest.TestCase):
    def test_medidas_por_mes_sin_2020(self):
        con = duckdb.connect()
        con.execute("CREATE TABLE t AS SELECT * FROM (VALUES (201901, 0.0), (201901, 2.0), (201901, NULL), "
                    "(201902, 4.0), (202001, 99.0)) v(foto_mes, x)")
        s = L.series(con, "t", ["x"])["x"]
        self.assertEqual(set(s), {"201901", "201902"})
        self.assertAlmostEqual(s["201901"]["media"], 1.0)
        self.assertAlmostEqual(s["201901"]["ceros"], 1 / 3)
        self.assertAlmostEqual(s["201901"]["faltantes"], 1 / 3)
        self.assertAlmostEqual(s["201901"]["no_ceros_obs"], 0.5)


if __name__ == "__main__":
    unittest.main()
