"""A01 — reajuste mensual contra estático (PLAN_PRUEBAS.md § 37), con datos sintéticos: el candado de un par, el
sorteo, el ruido sin medias, las diferencias con su ± 2·ee, los veredictos y el experimento completo con modelos
chicos (sin el dataset)."""
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from entrenamiento import fabrica as F
from evaluacion import pliegues as PL
from experimentos import a01_reajuste as A
from pruebas.test_fabrica import PARAMS, datos

N = 3000


def mes(d: int):
    rng = np.random.default_rng(d)
    return rng.random(N) < 0.02, np.arange(N)


def puntajes(calidad: dict, semillas=PL.POOL, base=0):
    """pool[(t, d)] con puntajes = calidad[(t, d)]·señal + ruido del cliente (el mismo para todos los modelos del
    mes) + ruido chico por semilla. Más calidad, más ganancia; el tamaño del ensamble cambia poco."""
    pool, meta = {}, {d: mes(d) for d in A.MESES}
    comun = {d: np.random.default_rng(d + 1).normal(size=N) for d in A.MESES}
    for i, (t, d) in enumerate(A.celdas()):
        rng = np.random.default_rng(base + 1000 * i)
        pool[(t, d)] = (calidad.get((t, d), 1.0) * meta[d][0] + comun[d]
                        + rng.normal(scale=0.4, size=(semillas, N)))
    return pool, meta


class TestCandadoDeUnPar(unittest.TestCase):
    def test_los_seis_pares_y_la_diagonal_pasan(self):
        self.assertEqual(len(A.celdas()), 9)
        for t, d in A.celdas():
            train = PL.train_de(PL.mes_mas(t, 2))
            self.assertEqual(PL.comprobar_par(train, d), train)
            self.assertLessEqual(PL.mes_mas(train[-1], 2), d)   # t + 2 ≤ d
        self.assertEqual(sorted(A.PARES.values()), sorted(c for c in A.celdas() if c[0] != A.reajuste_de(c[1])))
        self.assertEqual([A.reajuste_de(d) for d in A.MESES], [201905, 201906, 201907])
        self.assertEqual(A.PARES["f"], (201906, 201909))   # el cf01 publicado contra el reajuste de cinco meses

    def test_rechazos_antes_de_leer_la_clase(self):
        casos = (
            (PL.train_de(201909), 201908, "t + 2"),              # entrenado hasta 201907 = d − 1
            (PL.train_de(201908), 201907, "t + 2"),              # hasta 201906 = d − 1
            (PL.train_de(201906), 201906, "no es un mes de A01"),
            (PL.train_de(201906), 201910, "no es un mes de A01"),
            (PL.train_de(201906), 201911, "no es un mes de A01"),
            (None, 201909, "no dice con qué meses"),
            ((201904, 201905), 201909, "t + 2"),                 # no empieza en 201903
            ((201903,), 201909, "t + 2"),                        # no es el train de un pliegue
            ((201903, 201904, 201906), 201909, "t + 2"),
        )
        for train, d, texto in casos:
            with self.subTest(train=train, d=d), self.assertRaises(PermissionError) as e:
                PL.comprobar_par(train, d)
            self.assertIn(texto, str(e.exception))

    def test_la_regla_de_r01_no_cambia(self):
        with self.assertRaises(PermissionError):
            PL.comprobar_ventana(PL.train_de(201906), 201909)   # R01 sigue pidiendo el train exacto del pliegue


class TestSorteoYRuido(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool, cls.meta = puntajes({})
        cls.M = A.sortear(cls.pool, cls.meta, sorteos=60)

    def test_reproducible_y_con_los_tamanos_del_protocolo(self):
        otra = A.sortear(self.pool, self.meta, sorteos=60)
        self.assertTrue(all(np.array_equal(self.M[k], otra[k]) for k in self.M))
        distinta = A.sortear(self.pool, self.meta, sorteos=60, semilla=1)
        self.assertFalse(np.array_equal(self.M[(201904, 201907, 20)], distinta[(201904, 201907, 20)]))
        self.assertEqual(len(self.M), 9 + 3 * len(A.TAMS))   # 20 en las nueve celdas; la grilla en la diagonal
        self.assertNotIn((201904, 201907, 7), self.M)
        self.assertEqual(self.M[(201905, 201907, 7)].shape, (60, 2))
        self.assertEqual((A.SORTEOS, A.SEMILLA_SORTEO, A.S0, A.TAMS), (1000, 20261204, 7, (3, 5, 7, 10, 15, 20)))

    def test_ensambles_disjuntos_en_las_posiciones_del_protocolo(self):
        orden = np.random.default_rng(A.SEMILLA_SORTEO).permutation(PL.POOL)
        P_, meta = self.pool[(201905, 201907)], self.meta[201907]
        m = lambda pos: PL.ganancia_banda(P_[pos].mean(axis=0), *meta)  # noqa: E731
        self.assertEqual(tuple(self.M[(201905, 201907, 20)][0]), (m(orden[:20]), m(orden[20:40])))
        self.assertEqual(tuple(self.M[(201905, 201907, 7)][0]), (m(orden[40:47]), m(orden[20:27])))
        self.assertEqual(tuple(self.M[(201905, 201907, "r20")][0]), (m(orden[40:60]), m(orden[20:40])))

    def test_pool_incompleto(self):
        pool, meta = puntajes({}, semillas=40)
        with self.assertRaises(ValueError):
            A.sortear(pool, meta, sorteos=2)

    def test_ee_a_mano(self):
        r = A.ruido(self.M, 7)
        d20 = A.dif(self.M, 201906, 201909, 20)
        d7 = A.dif(self.M, 201907, 201909, 7)
        esperado = math.sqrt(d20.var(ddof=1) / 2 * 20 / 60 + d7.var(ddof=1) / 2 * 7 / 60)
        self.assertAlmostEqual(r["ee_D"]["f"], esperado)
        # la suma: con las sumas hechas sorteo por sorteo
        est = sum(A.dif(self.M, *A.PARES[p], 20) for p in A.PRINCIPAL)
        rea = sum(A.dif(self.M, A.reajuste_de(A.PARES[p][1]), A.PARES[p][1], 7) for p in A.PRINCIPAL)
        self.assertAlmostEqual(r["ee_S"], math.sqrt(est.var(ddof=1) / 2 * 20 / 60 + rea.var(ddof=1) / 2 * 7 / 60))
        e = r["efecto_detectable_por_mes"]
        self.assertAlmostEqual(e["delta_50"], 2 / 3 * r["ee_S"])
        self.assertAlmostEqual(e["delta_80"], 2.8416 / 3 * r["ee_S"])
        self.assertAlmostEqual(e["delta_90"], 3.2816 / 3 * r["ee_S"])
        self.assertAlmostEqual(r["efecto_detectable_par_f_80"], 2.8416 * r["ee_D"]["f"])
        self.assertEqual(r["con_potencia"], e["delta_80"] <= A.EFECTO_PLAUSIBLE)

    def test_solo_ruido_no_trae_medias_ni_diferencias(self):
        r = A.resultado(self.pool, {}, self.meta, solo_ruido=True, sorteos=20)
        self.assertEqual(sorted(r), ["lectura_del_ruido", "ruido", "s0"])
        texto = json.dumps(r)
        for prohibido in ('"E"', '"R_s"', '"D"', '"V"', '"C"', '"S"', '"V_S"', "estimacion", "medicion", "replica",
                          "veredictos"):
            self.assertNotIn(prohibido, texto)
        self.assertEqual(sorted(r["ruido"]), sorted(str(s) for s in A.TAMS))
        self.assertEqual(set(r["ruido"]["7"]["ee_D"]), set(A.PARES))


class TestMedicion(unittest.TestCase):
    def medir(self, calidad: dict, base=0, s=7, sorteos=150):
        pool, meta = puntajes(calidad, base=base)
        M = A.sortear(pool, meta, sorteos=sorteos)
        r = A.ruido(M, s)
        return A.medir(M, s, r), r

    def test_sin_efecto_S_queda_dentro_del_ruido(self):
        m, r = self.medir({})
        # sin efecto de la ventana: V_S (a igual tamaño) dentro del ruido; S además carga el costo de 7 contra 20
        self.assertLess(abs(m["V_S"]["estimacion"]), 3 * r["ee_V_S"])
        self.assertTrue(m["veredictos"]["entra_como_alternativa"]["valor"])   # no está demostrado dañino
        self.assertFalse(m["veredictos"]["evidencia_para_recomendada"]["valor"])
        for p in A.PARES:   # D = V + C y cada intervalo es estimación ± 2·ee
            d, v, c = m["D"][p], m["V"][p], m["C"][str(A.PARES[p][1])]
            self.assertAlmostEqual(d["estimacion"], v["estimacion"] + c["estimacion"], places=6)
            self.assertAlmostEqual(d["intervalo"][1] - d["intervalo"][0], 4 * d["ee"])
        self.assertAlmostEqual(m["S"]["estimacion"], sum(m["D"][p]["estimacion"] for p in A.PRINCIPAL))
        self.assertEqual(m["pares_por_atraso"], {"1": ["a", "c", "f"], "2": ["b", "e"], "3": ["d"]})

    def test_un_efecto_conocido_se_recupera_dentro_del_error(self):
        # el reajuste (la diagonal) con más señal; el efecto «verdadero» sale de otro pool independiente, más preciso
        calidad = {(A.reajuste_de(d), d): 2.5 for d in A.MESES}
        m1, r1 = self.medir(calidad, base=0)
        m2, r2 = self.medir(calidad, base=7)
        self.assertGreater(m1["S"]["estimacion"], 2 * r1["ee_S"])
        self.assertLess(abs(m1["S"]["estimacion"] - m2["S"]["estimacion"]), 3 * math.hypot(r1["ee_S"], r2["ee_S"]))
        self.assertTrue(all(m1["V"][p]["estimacion"] > 0 for p in A.PARES))
        self.assertTrue(m1["veredictos"]["entra_como_alternativa"]["valor"])
        v = m1["veredictos"]["evidencia_para_recomendada"]
        self.assertEqual(v["valor"], r1["con_potencia"])   # todo lo demás se cumple
        self.assertTrue(v["S_mayor_que_k_ee"] and v["D_f_positivo"] and not v["pares_que_pierden_mas_que_k_ee"])

    def test_sin_potencia_no_declara_evidencia(self):
        calidad = {(A.reajuste_de(d), d): 2.5 for d in A.MESES}
        with mock.patch.object(A, "EFECTO_PLAUSIBLE", 0.0):   # δ₈₀ siempre mayor que el efecto plausible
            m, r = self.medir(calidad)
        self.assertFalse(r["con_potencia"])
        v = m["veredictos"]["evidencia_para_recomendada"]
        self.assertEqual((v["valor"], v["S_mayor_que_k_ee"]), (False, True))
        with mock.patch.object(A, "EFECTO_PLAUSIBLE", 1e15):
            m, r = self.medir(calidad)
        self.assertTrue(m["veredictos"]["evidencia_para_recomendada"]["valor"])

    def test_reajustar_que_empeora_no_entra_ni_como_alternativa(self):
        m, _ = self.medir({(A.reajuste_de(d), d): 0.3 for d in A.MESES})
        v = m["veredictos"]
        self.assertFalse(v["entra_como_alternativa"]["V_S_mayor_que_menos_k_ee"])
        self.assertFalse(v["entra_como_alternativa"]["valor"])
        self.assertFalse(v["evidencia_para_recomendada"]["valor"])
        self.assertTrue(v["evidencia_para_recomendada"]["pares_que_pierden_mas_que_k_ee"])

    def test_menos_de_cinco_semillas_no_entra(self):
        m, _ = self.medir({(A.reajuste_de(d), d): 2.5 for d in A.MESES}, s=3)
        self.assertFalse(m["veredictos"]["entra_como_alternativa"]["valor"])

    def test_replica_con_las_semillas_del_catalogo(self):
        pool, meta = puntajes({}, semillas=PL.TAM)
        r = A.replica(pool, meta, 7)
        t, d = A.PARES["f"]
        esperado = (PL.ganancia_banda(pool[(201907, d)][:7].mean(axis=0), *meta[d])
                    - PL.ganancia_banda(pool[(t, d)].mean(axis=0), *meta[d]))
        self.assertAlmostEqual(r["D"]["f"], esperado)
        self.assertAlmostEqual(r["S"], sum(r["D"][p] for p in A.PRINCIPAL))


class TestA01Completo(unittest.TestCase):
    """El experimento entero con modelos LightGBM chicos: cuatro carpetas de pliegue con 80 modelos cada una."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.X, cls.clase, pred = datos()
        for d in PL.CUATRO_PLIEGUES:
            cat = {"tratamiento": "ultimo_valor", "target_version": 2, "estrategias": [
                {"id": "bin", "objetivo": "binary", "num_class": None, "columna_score": None,
                 "params": {**PARAMS, "feature_fraction": 0.5}, "rondas": 3 + d % 10,
                 "modelos": [{"semilla": s, "archivo": f"bin/semilla_{s}.txt", "sha256": None}
                             for s in range(PL.TAM + PL.POOL)]}]}
            carpeta = cls.dir / "pliegues" / str(d) / "cf01"
            with mock.patch("builtins.print"):
                hechos = F.entrenar(F.plan(cat), cls.X, cls.clase, pred, carpeta, 1)
            man = F.manifiesto(cat, hechos, "cf01", meses=PL.train_de(d))
            (carpeta / "estrategias_cf01.json").write_text(json.dumps(man), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.leido = []

    def datos_falsos(self, pred, tratamiento, limpieza=None, relleno=None, meses=None):
        (d,) = meses
        self.leido.append(d)
        return {d: (self.X, self.clase, np.arange(len(self.clase)))}, {}

    def correr(self, *extra, modelos=None):
        salida = self.dir / "a01.json"
        with mock.patch.object(A.CF, "datos", self.datos_falsos), mock.patch("builtins.print"):
            A.main(["--modelos", str(modelos or self.dir / "pliegues"), "--puntajes", str(self.dir / "puntajes"),
                    "--hilos", "1", "--sin-controles", "--sorteos", "15", "--salida", str(salida), *extra])
        return json.loads(salida.read_text(encoding="utf-8"))

    def test_ruido_y_despues_medicion(self):
        r = self.correr("--solo-ruido")
        self.assertEqual(self.leido, [201907, 201908, 201909])   # nunca 201906 ni 201910
        self.assertTrue(r["solo_ruido"])
        self.assertNotIn("medicion", r)
        self.assertNotIn("estimacion", json.dumps(r))
        self.assertEqual(len(r["celdas"]), 9)
        self.assertEqual(r["celdas"]["201904->201909"], {"train": [201903, 201904], "carpeta": "201906/cf01",
                                                         "semillas": list(range(80))})
        self.assertEqual(r["pares"]["f"], {"estatico": 201906, "reajuste": 201907, "mes": 201909})
        self.assertEqual(len(list((self.dir / "puntajes").glob("*.npz"))), 9)
        # la medición reusa los puntajes guardados (no vuelve a cargar ningún modelo) y repite el mismo ruido
        with mock.patch.object(A.lgb, "Booster", side_effect=AssertionError("no tiene que volver a puntuar")):
            m = self.correr()
        self.assertEqual(m["ruido"], r["ruido"])
        s0 = m["medicion"]["7"]
        self.assertEqual(set(s0["D"]), set("abcdef"))
        self.assertIn("valor", s0["veredictos"]["entra_como_alternativa"])
        self.assertEqual(set(m["replica_con_las_semillas_del_catalogo"]["D"]), set("abcdef"))
        self.assertIn("ok", m["control_diagonal"])

    def test_los_sorteos_del_protocolo_no_se_cambian_sin_ser_una_prueba(self):
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            A.main(["--modelos", str(self.dir / "pliegues"), "--sorteos", "15"])

    def test_carpeta_con_otro_train_falla_antes_de_leer_la_clase(self):
        import shutil
        otra = self.dir / "mal"
        shutil.copytree(self.dir / "pliegues", otra)
        p = otra / "201907" / "cf01" / "estrategias_cf01.json"
        man = json.loads(p.read_text(encoding="utf-8"))
        man["fabrica"]["meses"] = list(PL.train_de(201909))   # dice 201903–201907: demasiado cerca de 201907
        p.write_text(json.dumps(man), encoding="utf-8")
        with self.assertRaises(PermissionError):
            self.correr("--solo-ruido", modelos=otra)
        self.assertEqual(self.leido, [])
        # y un modelo que no es el de su manifiesto
        shutil.copytree(self.dir / "pliegues" / "201907", otra / "201907", dirs_exist_ok=True)
        (otra / "201908" / "cf01" / "bin" / "semilla_3.txt").write_text("otro", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "sha256"):
            self.correr("--solo-ruido", modelos=otra)
        self.assertEqual(self.leido, [])


class TestProtocoloEscritoIgualAlCodigo(unittest.TestCase):
    def test_verificar_a01(self):
        import subprocess
        import sys
        raiz = Path(__file__).resolve().parents[1]
        r = subprocess.run([sys.executable, str(raiz / "scripts" / "verificar_a01.py")], cwd=raiz,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("0 faltan", r.stdout)

    def test_el_script_de_la_vm(self):
        texto = (Path(__file__).resolve().parents[1] / "scripts" / "a01_vm.sh").read_text(encoding="utf-8")
        for t in ("set -Eeuo pipefail", "FALLO en la línea", 'paso "fin"', "--solo-ruido", "NO CORRER antes",
                  '"$BUCKET/pliegues/$d/cf01/"', '"$BUCKET/a01/a01_reajuste_ruido.json"',
                  '"$BUCKET/a01/a01_reajuste.json"', "tc04_target_201907"):
            self.assertIn(t, texto)
        self.assertNotIn("entrenamiento.fabrica", texto)   # A01 no entrena nada
        self.assertNotIn("201910", texto)


if __name__ == "__main__":
    unittest.main()
