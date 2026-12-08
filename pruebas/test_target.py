"""Definición única del target (evaluacion/target.py), sin datos reales.

python -m unittest discover -s pruebas -t . -v
"""
import json
import itertools
import unittest

import duckdb
import numpy as np

from evaluacion import particiones as P
from evaluacion import target as T
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02 import retrospectiva as R


class TestRegla(unittest.TestCase):
    def test_un_solo_lugar(self):
        self.assertIs(R.etiquetar, T.etiquetar)
        self.assertEqual(R.VERSION, T.VERSION)
        self.assertEqual({k: R.REGLA[k] for k in T.REGLA}, T.REGLA)

    def test_casos(self):
        en1 = np.array([True, True, False, False])
        en2 = np.array([True, False, True, False])
        np.testing.assert_array_equal(T.etiquetar(en1, en2), ["CONTINUA", "BAJA+2", "CONTINUA", "BAJA+1"])

    def test_sql_igual_numpy_en_todos_los_patrones(self):
        """Un cliente por patrón de presencia en t+1, t+2, t+3 (t+3 no debe influir), etiquetado en t=201903."""
        filas, patrones = [], {}
        for i, (p1, p2, p3) in enumerate(itertools.product([0, 1], repeat=3), start=1):
            patrones[i] = (p1, p2)
            filas.append((i, 201903))
            for mes, presente in ((201904, p1), (201905, p2), (201906, p3)):
                if presente:
                    filas.append((i, mes))
        filas.append((99, 201904))  # otro cliente para que existan todos los meses en la fuente
        filas += [(99, 201905), (99, 201906)]
        con = duckdb.connect()
        con.execute("CREATE TABLE pres(numero_de_cliente BIGINT, foto_mes INTEGER)")
        con.executemany("INSERT INTO pres VALUES (?, ?)", filas)
        r = con.execute(T.sql_etiquetas("pres", [201903])).fetchall()
        con.close()
        sql = {c: k for c, _, k in r}
        esperado = {c: T.etiquetar(np.array([bool(p1)]), np.array([bool(p2)]))[0] for c, (p1, p2) in patrones.items()}
        self.assertEqual(sql, esperado)
        # el cliente que vuelve (ausente t+1, presente t+2) es CONTINUA con cualquier t+3
        self.assertEqual({sql[c] for c, p in patrones.items() if p == (0, 1)}, {"CONTINUA"})

    def test_periodo(self):
        self.assertEqual(T.periodo(201912) + 1, T.periodo(202001))


class TestBaja3(unittest.TestCase):
    """BAJA+3 (peso-de-baja3): presencias armadas a mano, las dos implementaciones y los meses permitidos."""

    def presencia(self):
        # cliente -> presente en (t+1, t+2, t+3), con t = 201903
        casos = {1: (1, 1, 0),   # se va al tercer mes -> BAJA+3
                 2: (0, 1, 0),   # falta en t+1, vuelve en t+2, falta en t+3 -> no (CONTINUA, no BAJA+3)
                 3: (0, 0, 0),   # BAJA+1 -> no
                 4: (1, 0, 0),   # BAJA+2 -> no
                 5: (1, 1, 1),   # sigue -> no
                 6: (0, 1, 1), 7: (1, 0, 1), 8: (0, 0, 1)}
        filas = []
        for c, ps in casos.items():
            filas.append((c, 201903))
            filas += [(c, m) for m, p_ in zip((201904, 201905, 201906), ps) if p_]
        filas += [(99, 201904), (99, 201905), (99, 201906)]
        return casos, filas

    def test_casos_a_mano(self):
        casos, _ = self.presencia()
        en = np.array([casos[c] for c in sorted(casos)], bool)
        b3 = T.etiquetar_b3(en[:, 0], en[:, 1], en[:, 2])
        self.assertEqual({c for c, x in zip(sorted(casos), b3) if x}, {1})
        # toda BAJA+3 es CONTINUA en la regla versión 2
        self.assertTrue(np.all(T.etiquetar(en[:, 0], en[:, 1])[b3] == "CONTINUA"))

    def test_sql_igual_numpy(self):
        casos, filas = self.presencia()
        con = duckdb.connect()
        con.execute("CREATE TABLE pres(numero_de_cliente BIGINT, foto_mes INTEGER)")
        con.executemany("INSERT INTO pres VALUES (?, ?)", filas)
        r = con.execute(T.sql_etiquetas_b3("pres", [201903])).fetchall()
        con.close()
        sql = {c: bool(b) for c, _, b in r}
        en = {c: np.array([bool(x) for x in p_]) for c, p_ in casos.items()}
        numpy = {c: bool(T.etiquetar_b3(e[:1], e[1:2], e[2:])[0]) for c, e in en.items()}
        self.assertEqual(sql, numpy)
        self.assertEqual({c for c, b in sql.items() if b}, {1})

    def test_meses(self):
        self.assertEqual(P.MESES_BAJA3, (201903, 201904, 201905))
        self.assertEqual(P.comprobar_meses_baja3(P.MESES_BAJA3), P.MESES_BAJA3)
        with self.assertRaisesRegex(ValueError, "201909"):
            P.comprobar_meses_baja3([201906])
        with self.assertRaisesRegex(ValueError, "201908"):   # no es de train
            P.comprobar_meses_baja3([201908])
        self.assertEqual(P.mes_mas(201911, 3), 202002)

    def test_la_regla_vigente_no_cambia(self):
        self.assertEqual(T.VERSION, 2)
        self.assertEqual(set(T.REGLA) - {"verificacion"}, {"CONTINUA", "BAJA+2", "BAJA+1", "horizonte"})


class TestCatalogos(unittest.TestCase):
    def test_registro(self):
        self.assertEqual(set(K.CATALOGOS), {"e01", "tc01", "ce02", "ce02_b20m10", "cf01", "cf01_m50", "cf01_m25", "cf01_m10", "ce02_m25", "cf01_p03", "cf01_p05", "cf01_lt", "cf01_ltd", "cf01_ld", "cf01_i1", "cf01_i2", "cf01_b3025", "cf01_b305", "cf01_vt", "cf01_vr", "cf01_ve", "cf01_rj",
                                             "cf01_m25_s2", "cf01_m25_p05", "cf01_m25_b305", "cf01_m25_p05_b305",   # R02 (§ 39)
                                             "cf01_m25_sh", "cf01_m25_shr",   # S01 (§ 43)
                                             "cf01_m25_hr", "cf01_m25_hb",   # H01 (§ 41)
                                             "cf01_m25_s2mc", "cf01_m25_z",   # EP01 (§ 45)
                                             "cf01_m25_t10", "cf01_m25_t10_rj",   # todos-los-meses (§ 47)
                                             "cf01_m25_c10"})   # MB01 (§ 49)
        self.assertIn(K.ACTIVO, K.CATALOGOS)
        self.assertEqual(K.archivo("e01"), K.CATALOGO)
        self.assertEqual({K.CATALOGOS[k]["target_version"] for k in K.CATALOGOS}, {1, 2})

    def test_brazos_de_m01_son_cf01_con_muestreo(self):
        cf01 = K.cargar(K.archivo("cf01"))
        for nombre, f in (("cf01_m50", 0.5), ("cf01_m25", 0.25), ("cf01_m10", 0.1)):
            cat = K.cargar(K.archivo(nombre))
            self.assertEqual(cat["tratamiento"], cf01["tratamiento"])
            self.assertEqual(cat["target"], cf01["target"])
            for e, e0 in zip(cat["estrategias"], cf01["estrategias"]):
                self.assertEqual(e["muestreo_continua"]["fraccion"], f)
                self.assertEqual(e["muestreo_continua"]["peso"], 1 / f)
                for k in ("objetivo", "params", "rondas", "columna_score", "num_class"):
                    self.assertEqual(e[k], e0[k])
                self.assertEqual([m["semilla"] for m in e["modelos"]], [m["semilla"] for m in e0["modelos"]])
                carpetas = {m["archivo"].split("/")[0] for m in e["modelos"]}
                self.assertEqual(carpetas, {e["id"]})
                self.assertNotIn(e["id"], {x["id"] for x in cf01["estrategias"]})   # otra carpeta que cf01
            self.assertNotIn("muestreo_continua", json.dumps(cf01))


if __name__ == "__main__":
    unittest.main()
