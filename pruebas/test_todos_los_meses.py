"""Cambio todos-los-meses (PLAN_PRUEBAS.md § 47), sin VM y sin el dataset: la clase de 201910 en su archivo, el quinto
pliegue, TM01 y W01 con puntajes y modelos sintéticos, TR01 (fórmula de N, ventana sintética, ensayo), los catálogos
cf01_m25_t10 y cf01_m25_t10_rj, el reajuste sin tope y con el muestreo de la receta, y la corrida con el reajuste como
recomendación (salida del reajuste o de la sustituta, reporte y tablero).

python -m unittest pruebas.test_todos_los_meses -v
"""
import copy
import dataclasses
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import duckdb
import numpy as np

from entrenamiento import fabrica as F
from evaluacion import particiones as P
from evaluacion import pliegues as PL
from experimentos import re01_rodante as RE
from experimentos import tm01_pliegues as TM
from experimentos import tr01_ensayo as TE
from experimentos import tr01_tiempo as TR
from experimentos import w01_ventanas as W
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02 import incidentes as I
from pipeline_competencia02 import reajuste as R
from pipeline_competencia02 import reporte_html as H
from pipeline_competencia02.comun import ROL_ALTERNATIVA, ROL_OFICIAL, Entorno, por_clave, sha256
from pipeline_competencia02.ejecutor import Contexto
from pipeline_competencia02.etapas import reajuste as ER
from pipeline_competencia02.etapas.validacion import validar_entrada
from pruebas import sinteticos_reajuste as S
from pruebas.test_fabrica import PARAMS as PARAMS_FABRICA
from pruebas.test_fabrica import datos as datos_fabrica

RAIZ = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
MESES_T10 = list(range(201903, 201911))


# ---------------------------------------------------------------- 2.1 y 2.2: la clase de 201910 y el quinto pliegue
class TestClaseDeOctubre(unittest.TestCase):
    def archivos(self, d, v2="201908", oct_filas="(1, 201910)", jul=True):
        con = duckdb.connect()
        con.execute(f"COPY (SELECT 1 AS numero_de_cliente, m AS foto_mes, 'CONTINUA' AS clase_ternaria "
                    f"FROM (SELECT unnest([{v2}]) AS m)) TO '{d}/v2.parquet' (FORMAT parquet)")
        con.execute(f"COPY (SELECT c AS numero_de_cliente, m AS foto_mes, 'BAJA+1' AS clase_ternaria "
                    f"FROM (VALUES {oct_filas}) t(c, m)) TO '{d}/oct.parquet' (FORMAT parquet)")
        if jul:
            con.execute(f"COPY (SELECT 1 AS numero_de_cliente, 201907 AS foto_mes, 'BAJA+2' AS clase_ternaria) "
                        f"TO '{d}/jul.parquet' (FORMAT parquet)")
        return con

    def test_de_su_archivo(self):
        with tempfile.TemporaryDirectory() as d:
            con = self.archivos(d)
            filas = P.leer_target(con, [f"{d}/v2.parquet", f"{d}/oct.parquet"], [201908, 201910]).fetchall()
            self.assertEqual(sorted(filas), [(1, 201908, "CONTINUA"), (1, 201910, "BAJA+1")])
            filas = P.leer_target(con, [f"{d}/v2.parquet", f"{d}/jul.parquet", f"{d}/oct.parquet"],
                                  [201907, 201910]).fetchall()
            self.assertEqual(sorted(f[1] for f in filas), [201907, 201910])

    def test_sin_su_archivo_es_error(self):
        with tempfile.TemporaryDirectory() as d:
            con = self.archivos(d)
            for rutas in (f"{d}/v2.parquet", [f"{d}/v2.parquet"]):   # devolvería cero filas
                with self.assertRaisesRegex(ValueError, "rutas_target"):
                    P.leer_target(con, rutas, [201908, 201910])
            with self.assertRaisesRegex(ValueError, "no está en"):    # un archivo más, pero el de julio
                P.leer_target(con, [f"{d}/v2.parquet", f"{d}/jul.parquet"], [201908, 201910])
            with self.assertRaisesRegex(ValueError, "rutas_target"):  # julio y octubre con un solo archivo aparte
                P.leer_target(con, [f"{d}/v2.parquet", f"{d}/oct.parquet"], [201907, 201910])

    def test_en_dos_archivos_o_repetida(self):
        with tempfile.TemporaryDirectory() as d:
            con = self.archivos(d, v2="201908, 201910")
            with self.assertRaisesRegex(ValueError, "más de un archivo"):
                P.leer_target(con, [f"{d}/v2.parquet", f"{d}/oct.parquet"], [201908, 201910])
        with tempfile.TemporaryDirectory() as d:
            con = self.archivos(d, oct_filas="(1, 201910), (1, 201910)")
            with self.assertRaisesRegex(ValueError, "repetidas"):
                P.leer_target(con, [f"{d}/v2.parquet", f"{d}/oct.parquet"], [201908, 201910])

    def test_el_target_version_2_no_cambia(self):
        from experimentos import tc01_target_2019 as TC1
        self.assertFalse(set(TC1.MESES) & set(P.MESES_APARTE))   # 201907 y 201910 nunca van en su archivo
        self.assertEqual(P.MESES_APARTE, {201907: "target_2019_jul", 201910: "target_2019_oct"})
        self.assertEqual(P.NO_LEIDO_ANTES_DEL_7DIC, (201910,))   # lo que dicen los resúmenes viejos


class TestTC05(unittest.TestCase):
    def correr(self, d: Path, meses):
        from experimentos import tc05_target_201910 as TC
        from pipeline_competencia02.config import RUTAS
        # 1: sigue; 2: falta en 201912 (BAJA+2); 3: falta en 201911 y 201912 (BAJA+1); 4: vuelve en 201912 (CONTINUA)
        filas = [(1, 201910), (1, 201911), (1, 201912), (2, 201910), (2, 201911), (3, 201910), (4, 201910),
                 (4, 201912), (5, 201911)]
        valores = ", ".join(f"({c}, {m})" for c, m in filas if m in meses)
        duckdb.connect().execute(f"COPY (SELECT * FROM (VALUES {valores}) t(numero_de_cliente, foto_mes)) "
                                 f"TO '{(d / 'h.parquet').as_posix()}' (FORMAT parquet)")
        rutas = dataclasses.replace(RUTAS, historico_2019=d / "h.parquet", target_2019_oct=d / "oct.parquet")
        with mock.patch.object(TC, "RUTAS", rutas), mock.patch("builtins.print"):
            TC.main()
        return rutas

    def test_clases_a_mano_y_no_se_sobrescribe(self):
        with tempfile.TemporaryDirectory() as d:
            rutas = self.correr(Path(d), (201910, 201911, 201912))
            filas = duckdb.connect().execute(
                f"SELECT * FROM read_parquet('{rutas.target_2019_oct.as_posix()}') ORDER BY 1").fetchall()
            self.assertEqual(filas, [(1, 201910, "CONTINUA"), (2, 201910, "BAJA+2"), (3, 201910, "BAJA+1"),
                                     (4, 201910, "CONTINUA")])
            rep = json.loads(rutas.target_2019_oct.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual((rep["mes"], rep["protocolo"]), (201910, "PLAN_PRUEBAS.md § 47"))
            with self.assertRaisesRegex(SystemExit, "no se sobrescribe"):
                self.correr(Path(d), (201910, 201911, 201912))

    def test_sin_201912_no_hay_clase(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(SystemExit, "201912"):
                self.correr(Path(d), (201910, 201911))
            self.assertFalse((Path(d) / "oct.parquet").exists())


class TestFabricaConOctubre(unittest.TestCase):
    """La fábrica lee la clase de 201907 y la de 201910 de sus archivos: julio todo BAJA+2, octubre todo BAJA+1."""
    PRED = ["v", "v_lag1", "v_delta2"]

    def test_train_201903_201910(self):
        from pipeline_competencia02.config import RUTAS
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            con = duckdb.connect()
            con.execute(f"COPY (SELECT r AS numero_de_cliente, m AS foto_mes, (r * (m % 100))::DOUBLE AS v "
                        f"FROM range(30) t(r), (SELECT unnest(range(201901, 201911)) AS m)) "
                        f"TO '{(d / 'h.parquet').as_posix()}' (FORMAT parquet)")
            for nombre, meses, clase in (("v2", "201903, 201904, 201905, 201906, 201908, 201909", "CONTINUA"),
                                         ("jul", "201907", "BAJA+2"), ("oct", "201910", "BAJA+1")):
                con.execute(f"COPY (SELECT r AS numero_de_cliente, m AS foto_mes, '{clase}' AS clase_ternaria "
                            f"FROM range(30) t(r), (SELECT unnest([{meses}]) AS m)) "
                            f"TO '{(d / (nombre + '.parquet')).as_posix()}' (FORMAT parquet)")
            rutas = dataclasses.replace(RUTAS, historico_2019=d / "h.parquet", target_2019_v2=d / "v2.parquet",
                                        target_2019_jul=d / "jul.parquet", target_2019_oct=d / "oct.parquet")
            with mock.patch.object(F, "RUTAS", rutas):
                X, clase = F.cargar_entrenamiento(self.PRED, K.MESES_T10, "ultimo_valor")
        self.assertEqual(X.shape, (240, 3))
        self.assertEqual(list(clase[120:150]), [2] * 30)   # 201907
        self.assertEqual(list(clase[210:]), [1] * 30)      # 201910
        self.assertEqual(int((clase == 0).sum()), 180)


class TestQuintoPliegue(unittest.TestCase):
    def test_ruido_y_condicion_3_sobre_tres_pliegues(self):
        from pruebas.test_pliegues import referencia_sintetica
        P_, meta = referencia_sintetica(pliegues=PL.VALIDACION)
        r = PL.ruido_nulo(P_, meta, sorteos=40, confirmacion=PL.FUERA_TM01)
        r4 = PL.ruido_nulo({d: P_[d] for d in PL.CUATRO_PLIEGUES}, meta, sorteos=40)
        self.assertEqual(set(r["sigma"]), set(PL.VALIDACION))
        for d in PL.CUATRO_PLIEGUES:   # el quinto pliegue no cambia los sorteos de los otros
            self.assertEqual((r["sigma"][d], r["referencia"][d]), (r4["sigma"][d], r4["referencia"][d]))
        self.assertNotEqual(r["sigma_confirmacion"], r4["sigma_confirmacion"])   # tres pliegues contra dos
        nulo = {"referencia": {d: 100.0 for d in PL.VALIDACION}, "sigma": {d: 2.0 for d in PL.VALIDACION},
                "sigma_suma": 4.0, "sigma_confirmacion": 3.0}
        brazo = {201906: 110.0, 201907: 110.0, 201908: 101.0, 201909: 102.0, 201910: 102.0}
        x = PL.regla(brazo, nulo, de_busqueda=True, confirmacion=PL.FUERA_TM01)
        self.assertEqual((x["suma"], x["suma_confirmacion"]), (25.0, 5.0))
        self.assertTrue(x["1_suma_mayor_que_k_sigma"])
        self.assertFalse(x["3_confirmacion_mayor_que_k_sigma"])   # 5 < 2·3
        self.assertFalse(x["mejora"])
        with self.assertRaises(ValueError):   # sin el pliegue de 201910, la condición 3 de TM01 no se calcula
            PL.regla({d: brazo[d] for d in PL.CUATRO_PLIEGUES},
                     {**nulo, "referencia": {d: 100.0 for d in PL.CUATRO_PLIEGUES},
                      "sigma": {d: 2.0 for d in PL.CUATRO_PLIEGUES}}, de_busqueda=True, confirmacion=PL.FUERA_TM01)

    def test_potencia_con_cinco(self):
        self.assertAlmostEqual(PL.potencia(1.6, 4.0, pliegues=5), 0.5)   # 5·δ = 2·σ
        self.assertAlmostEqual(PL.potencia(0.0, 4.0, pliegues=5), PL.potencia(0.0, 4.0))   # sin efecto, igual


# ---------------------------------------------------------------- 2.3: TM01
def nulo_5(s10=3e6, s5=6e6, s3=5e6):
    return {"semillas": 60, "sigma_suma": s5, "sigma_confirmacion": s3,
            "sigma": {**{d: 2.5e6 for d in PL.CUATRO_PLIEGUES}, 201910: s10},
            "referencia": {d: 200e6 for d in PL.VALIDACION}}


class TestTM01Reglas(unittest.TestCase):
    def test_umbral_condicional_y_familia(self):
        antes = TM.lectura_de_cuatro()
        u = TM.umbrales(nulo_5(), antes)
        self.assertEqual(set(u), set(TM.BRAZOS))
        for b, r in u.items():
            self.assertAlmostEqual(r["U"], 2 * 6e6 - antes[b]["suma"])   # U = 2·σ_S5 − S4
            self.assertAlmostEqual(r["p_pasar_sin_efecto"], 1 - TM.phi(r["umbral_que_manda"] / (TM.C_BRAZO * 3e6)))
        hb = u["cf01_m25_hb"]   # de H01: también la condición 3, U3 = 2·σ_fuera3 − (Δ_201908 + Δ_201909)
        self.assertAlmostEqual(hb["U3"], 2 * 5e6 - (antes["cf01_m25_hb"]["diferencia"]["201908"]
                                                     + antes["cf01_m25_hb"]["diferencia"]["201909"]))
        self.assertEqual(hb["umbral_que_manda"], max(hb["U"], hb["U3"]))
        self.assertNotIn("U3", u["cf01_m25_b305"])
        # con la guía del § 47 (σ_S5 ≈ 6 M, σ_201910 ≈ 3 M): ≈ 1 % b305 y ≈ 2,5 % rango_bz
        self.assertAlmostEqual(u["cf01_m25_b305"]["p_pasar_sin_efecto"], 0.01, delta=0.005)
        self.assertAlmostEqual(u["rango_bz"]["p_pasar_sin_efecto"], 0.025, delta=0.01)
        f = TM.familia(nulo_5(), u)
        self.assertAlmostEqual(f["condicional_familia"], sum(r["p_pasar_sin_efecto"] for r in u.values()))
        self.assertLess(f["condicional_familia"], 0.035)
        self.assertAlmostEqual(f["incondicional_por_brazo"], 0.0072, places=4)
        self.assertAlmostEqual(TM.C_BRAZO, 0.8165, places=4)

    def test_efecto_conocido_y_nulo(self):
        antes = TM.lectura_de_cuatro()
        n = nulo_5()
        con_efecto = {d: n["referencia"][d] + 4e6 for d in PL.VALIDACION}   # +4 M en cada pliegue: S5 = 20 M > 12 M
        r = TM.lectura("cf01_m25_b305", con_efecto, n, None, antes)
        self.assertAlmostEqual(r["suma"], 20e6)
        self.assertTrue(r["mejora"])
        self.assertEqual(r["delta_201910"], 4e6)
        self.assertEqual(r["lectura_de_cuatro_pliegues"], antes["cf01_m25_b305"])
        sin = {d: n["referencia"][d] + (1e6 if d % 2 else -1e6) for d in PL.VALIDACION}   # nulo: dentro de ±2·σ_S5
        r = TM.lectura("cf01_m25_b305", sin, n, None, antes)
        self.assertLessEqual(abs(r["suma"]), 2 * n["sigma_suma"])
        self.assertFalse(r["mejora"])
        r = TM.lectura("cf01_m25_hr", con_efecto, n, None, antes)   # condición 3 sobre 201908–201910
        self.assertEqual(r["pliegues_de_la_condicion_3"], [201908, 201909, 201910])
        self.assertAlmostEqual(r["suma_confirmacion"], 12e6)
        self.assertTrue(r["3_confirmacion_mayor_que_k_sigma"])   # 12 M > 2·5 M

    def test_cuatro_pliegues_iguales(self):
        antes = TM.lectura_de_cuatro()
        metrica = {k: {d: antes[k]["metrica"][str(d)] for d in PL.CUATRO_PLIEGUES} for k in ("cf01_m25_hr", "fila_0")}
        for k in metrica:
            metrica[k][201910] = 1.0   # el pliegue nuevo no se compara
        self.assertTrue(TM.cuatro_pliegues_iguales(metrica, antes)["ok"])
        metrica["cf01_m25_hr"][201908] += 1.0
        with self.assertRaisesRegex(SystemExit, "cf01_m25_hr 201908"):
            TM.cuatro_pliegues_iguales(metrica, antes)

    def test_nulo_viejo_igual_a_r02(self):
        e1 = json.loads(TM.ETAPA_1_R02.read_text(encoding="utf-8"))["nulo"]
        nulo = {k: {**{int(d): v for d, v in e1[k].items()}, 201910: 1.0} for k in ("sigma", "referencia")}
        self.assertTrue(TM.nulo_viejo_igual(nulo)["ok"])
        nulo["sigma"][201907] *= 1.001
        self.assertFalse(TM.nulo_viejo_igual(nulo)["ok"])

    def test_brazos_declarados_y_sin_el_quinto_pliegue(self):
        with tempfile.TemporaryDirectory() as d:
            for x, texto in (("rango_bm", "no se vuelve a juzgar"), ("cf01_m25_p05", "no es un brazo declarado"),
                             ("cf01_m25_hr", "faltan los modelos de cf01_m25_hr en el pliegue de 201906")):
                with self.assertRaisesRegex(SystemExit, texto):
                    TM.controlar_brazos([x], Path(d))
            for dd in PL.CUATRO_PLIEGUES:   # los cuatro viejos están; el de 201910, no
                (Path(d) / str(dd) / "cf01_m25_hr").mkdir(parents=True)
                (Path(d) / str(dd) / "cf01_m25_hr" / "estrategias_cf01_m25_hr.json").write_text("{}")
            with self.assertRaisesRegex(SystemExit, "pliegue de 201910"):
                TM.controlar_brazos(["cf01_m25_hr"], Path(d))

    def test_declarados_como_en_el_protocolo(self):
        self.assertEqual(list(TM.BRAZOS), ["cf01_m25_hr", "cf01_m25_hb", "cf01_m25_b305", "rango_bz"])
        self.assertEqual(set(TM.DE_BUSQUEDA), {"cf01_m25_hr", "cf01_m25_hb"})
        self.assertEqual(TM.BRAZOS["rango_bz"]["catalogos"], ("cf01_m25_s2", "cf01_m25_z"))


class TestTM01Completo(unittest.TestCase):
    """TM01 entero con modelos LightGBM chicos en los cinco pliegues y un mes sintético por pliegue: la referencia
    cf01_m25 con sus 80 semillas del protocolo, y la fila 0b y los catálogos de los brazos con las 20 nuevas."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        X, clase, pred = datos_fabrica()
        cls.X, cls.clase = X, clase
        lista = {"predictores": [[c, "DOUBLE"] for c in pred], "sha256_nombres": K.sha_lista(pred)}
        cls.falso = mock.patch.object(K, "predictores", lambda cat=None: lista)
        cls.falso.start()
        nuevas = list(range(PL.SEMILLAS_NUEVAS[0], PL.SEMILLAS_NUEVAS[1] + 1))
        ref = list(range(PL.SEMILLAS_BRAZO[0], PL.SEMILLAS_POOL[1] + 1))
        for d in PL.VALIDACION:
            for nombre, semillas, rondas in (("cf01_m25", ref, 5), ("cf01_m25_s2", nuevas, 5), ("cf01_m25_hr", nuevas, 7),
                                             ("cf01_m25_hb", nuevas, 4), ("cf01_m25_b305", nuevas, 6),
                                             ("cf01_m25_z", nuevas, 3)):
                cls.fabricar(d, nombre, semillas, rondas)

    @classmethod
    def tearDownClass(cls):
        cls.falso.stop()
        cls.tmp.cleanup()

    @classmethod
    def fabricar(cls, d, nombre, semillas, rondas):
        X, clase, pred = datos_fabrica()
        cat = {"tratamiento": "ultimo_valor", "target_version": 2, "estrategias": [
            {"id": f"bin_{nombre}", "objetivo": "binary", "num_class": None, "columna_score": None,
             "params": {**PARAMS_FABRICA, "feature_fraction": 0.5}, "rondas": rondas,
             "modelos": [{"semilla": s, "archivo": f"bin_{nombre}/semilla_{s}.txt", "sha256": None} for s in semillas]}]}
        carpeta = cls.dir / str(d) / nombre
        hechos = F.entrenar(F.plan(cat), X, clase, pred, carpeta, 1)
        with mock.patch.object(K, "archivo", lambda n=None: RAIZ / "catalogo" / "x.json"):
            man = F.manifiesto(cat, hechos, nombre, meses=PL.train_de(d))
        (carpeta / f"estrategias_{nombre}.json").write_text(json.dumps(man), encoding="utf-8")

    def datos_falsos(self, pred, tratamiento, limpieza=None, relleno=None, meses=None, bloques=(), escala=None,
                     inyectar=None):
        (d,) = meses
        self.assertIn(d, PL.VALIDACION)
        return {d: (self.X, self.clase, np.arange(len(self.clase)))}, {}

    def correr(self, *extra) -> dict:
        from experimentos import cf01_cortes as CF
        salida = self.dir / f"tm01_{len(extra)}.json"
        rapido = mock.patch.object(PL.ruido_nulo, "__defaults__", (PL.TAM, 20, 1))
        with mock.patch.object(CF, "datos", self.datos_falsos), mock.patch("builtins.print"), rapido, \
                mock.patch.object(TM.EP, "referencia_de", lambda pool, meta: {d: 0.0 for d in pool}):
            TM.main(["--modelos", str(self.dir), "--hilos", "1", "--sin-controles", "--salida", str(salida), *extra])
        return json.loads(salida.read_text(encoding="utf-8"))

    def test_etapa_1_no_escribe_brazos(self):
        r = self.correr()
        self.assertEqual(r["experimento"], "tm01_etapa1")
        self.assertNotIn("brazos", r)
        self.assertEqual(set(r["filas_0"]), {"fila_0"})
        self.assertEqual(set(r["nulo"]["sigma"]), {str(d) for d in PL.VALIDACION})
        self.assertEqual(r["nulo"]["pliegues_fuera3"], [201908, 201909, 201910])
        self.assertEqual(r["sigma_201910"], r["nulo"]["sigma"]["201910"])
        self.assertEqual(r["pliegues"]["201910"]["train"], list(range(201903, 201909)))
        self.assertEqual(set(r["umbrales"]), set(TM.BRAZOS))
        for b, u in r["umbrales"].items():
            self.assertAlmostEqual(u["U"], 2 * r["nulo"]["sigma_suma"] - u["S4"])

    def test_solo_hr_y_hb_pueden_ser_la_receta(self):
        # tarea 1.4: un b305 o un rango_bz que mejoran (y se recomiendan) se informan, pero no son candidato de receta
        def con(mejoran):
            sumas = {"cf01_m25_b305": 50e6, "rango_bz": 60e6, "cf01_m25_hr": 10e6, "cf01_m25_hb": 20e6}

            def falsa(nombre, metrica, nulo, fila_0b, antes):
                return {"suma": sumas.get(nombre, 0.0), "mejora": nombre in mejoran, "delta_201910": 0.0,
                        "metrica": {}, "diferencia": {}}
            with mock.patch.object(TM, "lectura", falsa), \
                    mock.patch.object(TM.EP, "recomendado", lambda b, adoptable, s40: adoptable):
                return self.correr("--brazos", *TM.BRAZOS)
        r = con({"cf01_m25_b305", "rango_bz", "cf01_m25_hr", "cf01_m25_hb"})
        self.assertTrue(r["brazos"]["cf01_m25_b305"]["recomendado"] and r["brazos"]["rango_bz"]["recomendado"])
        self.assertEqual((r["candidato"], r["receta"]), ("cf01_m25_hb", "cf01_m25_hb"))   # el de mayor S5 de hr y hb
        r = con({"cf01_m25_b305", "rango_bz"})
        self.assertTrue(r["brazos"]["cf01_m25_b305"]["recomendado"])
        self.assertEqual((r["candidato"], r["receta"]), (None, "cf01_m25"))
        self.assertEqual(TM.CAMBIAN_LA_RECETA, ("cf01_m25_hr", "cf01_m25_hb"))

    def test_re01_con_los_pools_de_los_pliegues(self):
        from experimentos import cf01_cortes as CF
        salida = self.dir / "re01.json"
        rapido = mock.patch.object(RE.medir, "__defaults__", (RE.N, 20, RE.SEMILLA, PL.K))
        with mock.patch.object(CF, "datos", self.datos_falsos), mock.patch("builtins.print"), rapido:
            RE.main(["--modelos", str(self.dir), "--hilos", "1", "--salida", str(salida)])
        r = json.loads(salida.read_text(encoding="utf-8"))
        self.assertEqual(set(r["por_mes"]), {"201908", "201909", "201910"})
        self.assertAlmostEqual(r["S3"], sum(x["delta"] for x in r["por_mes"].values()))
        self.assertEqual(r["entra"], r["1_S3_mayor_que_k_sigma"] and not r["pliegues_que_vetan"])
        self.assertFalse(r["descriptivo"])
        with mock.patch.object(CF, "datos", self.datos_falsos), mock.patch("builtins.print"):
            with self.assertRaises(SystemExit):   # un pool que no es el del pliegue (las semillas de la fila 0b)
                otro = self.dir / "otro" / "201908" / "cf01_m25"
                shutil.copytree(self.dir / "201908" / "cf01_m25_s2", otro)
                (otro / "estrategias_cf01_m25_s2.json").rename(otro / "estrategias_cf01_m25.json")
                for d in (201906, 201907, 201909, 201910):
                    shutil.copytree(self.dir / str(d) / "cf01_m25", self.dir / "otro" / str(d) / "cf01_m25")
                RE.main(["--modelos", str(self.dir / "otro"), "--hilos", "1", "--salida", str(salida)])

    def test_etapa_2(self):
        r = self.correr("--brazos", *TM.BRAZOS)
        self.assertEqual(set(r["brazos"]), set(TM.BRAZOS))
        self.assertEqual(set(r["filas_0"]), {"fila_0", "fila_0b"})
        for b, x in r["brazos"].items():
            self.assertAlmostEqual(x["suma"], sum(x["diferencia"].values()))
            self.assertEqual(len(x["diferencia"]), 5)
            self.assertEqual(x["supera_U"], x["delta_201910"] > x["U"])
            self.assertEqual(x["adoptable"], x["mejora"] and r["compuerta"])
            self.assertFalse(x["contra_fila_0b"]["entra_en_la_regla"])
        for b in TM.DE_BUSQUEDA:
            self.assertEqual(r["brazos"][b]["pliegues_de_la_condicion_3"], list(PL.FUERA_TM01))
        self.assertIn("contra_40_semillas", r["brazos"]["rango_bz"])
        self.assertEqual(r["receta"], r["candidato"] or "cf01_m25")


# ---------------------------------------------------------------- 2.4: W01
class TestW01(unittest.TestCase):
    def test_candado(self):
        self.assertEqual(W.comprobar_ventana([201907, 201908], 201910), (201907, 201908))
        self.assertEqual(W.comprobar_ventana(list(range(201903, 201909)), 201910), PL.train_de(201910))
        for train, d in (([201907, 201908], 201909), ([201908, 201909], 201910), ([201901, 201902, 201903], 201910),
                         ([201905, 201907, 201908], 201910), (None, 201910)):
            with self.assertRaises(PermissionError):
                W.comprobar_ventana(train, d)

    def test_lectura_descriptiva(self):
        r = W.lectura({(201907, 201908): 107.0, (201905, 201908): 101.0, (201903, 201908): 100.0}, 99.0, 3.0)
        self.assertEqual(r["larga"], "201903-201908")
        self.assertEqual(list(r["ventanas"]), ["201907-201908", "201905-201908", "201903-201908"])
        self.assertEqual(r["ventanas"]["201907-201908"]["contra_la_larga"], 7.0)
        self.assertEqual(r["ventanas"]["201903-201908"]["contra_R_201910"], 1.0)
        self.assertTrue(r["riesgo"])   # la corta rinde más que la larga por más de 2·σ_201910
        self.assertEqual(r["cortas_que_rinden_mas"], ["201907-201908"])
        self.assertFalse(W.lectura({(201907, 201908): 105.0, (201903, 201908): 100.0}, 99.0, 3.0)["riesgo"])


# ---------------------------------------------------------------- 4.4: RE01, ensamble rodante
class TestRE01(unittest.TestCase):
    def test_candado(self):
        for d in RE.MESES:
            for k in (0, 1, 2):
                x = P.mes_mas(d, -k)
                self.assertEqual(RE.comprobar_ventana(PL.train_de(x), d), PL.train_de(x))
        for train, d in ((PL.train_de(201906), 201909), (PL.train_de(201909), 201908), (PL.train_de(201908), 201907),
                         (PL.train_de(201910), 201911), (None, 201910)):
            with self.assertRaises(PermissionError):
                RE.comprobar_ventana(train, d)

    def pools(self, viejos_sirven: bool):
        """Cada pliegue x puntuado en el mes d: la señal (las bajas) más ruido por semilla; si los pliegues viejos no
        sirven, sus modelos son solo ruido."""
        rng = np.random.default_rng(5)
        pool, meta = {}, {}
        for i, d in enumerate(RE.MESES):
            b2, cli = rng.random(3000) < 0.03, np.arange(3000)
            meta[d] = (b2, cli)
            for k in (0, 1, 2):
                senal = b2 if k == 0 or viejos_sirven else 0.0
                pool[(d, P.mes_mas(d, -k))] = senal + rng.normal(scale=4.0, size=(60, 3000))
        estatico = {d: PL.ganancia_banda(pool[(d, d)][:20].mean(axis=0), *meta[d]) for d in RE.MESES}
        return pool, meta, estatico

    def test_mas_modelos_utiles_entra_y_modelos_viejos_inutiles_no(self):
        r = RE.medir(*self.pools(True), sorteos=60)
        self.assertTrue(r["entra"])
        self.assertGreater(r["S3"], 2 * r["sigma_S3"])
        self.assertAlmostEqual(r["S3"], sum(x["delta"] for x in r["por_mes"].values()))
        for x in r["por_mes"].values():
            self.assertGreater(x["sigma"], 0)
            self.assertAlmostEqual(x["contra_estatico_20"], x["rodante"] - x["estatico_20"])
        r = RE.medir(*self.pools(False), sorteos=60)
        self.assertFalse(r["entra"])
        self.assertLess(r["S3"], 0)
        self.assertEqual(RE.medir(*self.pools(True), sorteos=10), RE.medir(*self.pools(True), sorteos=10))   # mismo sorteo
        with self.assertRaises(ValueError):   # fresca(3N) tiene que entrar en el pool de 60
            RE.medir(*self.pools(True), n=21, sorteos=2)

    def test_rodante_usa_las_mismas_semillas_en_los_tres_pliegues(self):
        # si los pools de d−1 y d−2 son el de d, rodante con las mismas semillas es fresca: Δ = 0 exacto
        pool, meta, estatico = self.pools(True)
        for d in RE.MESES:
            for k in (1, 2):
                pool[(d, P.mes_mas(d, -k))] = pool[(d, d)]
        r = RE.medir(pool, meta, estatico, sorteos=20)
        self.assertEqual([x["delta"] for x in r["por_mes"].values()], [0.0, 0.0, 0.0])
        self.assertTrue(all(x["sigma"] > 0 for x in r["por_mes"].values()))   # la nula: N contra N disjuntas

    def test_constantes_del_protocolo(self):
        self.assertEqual((RE.MESES, RE.N, RE.SORTEOS, RE.SEMILLA), ((201908, 201909, 201910), 6, 1000, 20261207))
        self.assertEqual(K.REAJUSTE_MAX_RODANTE, 2)


# ---------------------------------------------------------------- 2.5: scripts y verificación del protocolo
class TestScriptsYProtocolo(unittest.TestCase):
    def test_bash_n(self):
        for s in ("tm01_vm.sh", "tr01_vm.sh"):
            with self.subTest(s):
                r = subprocess.run(["bash", "-n", str(RAIZ / "scripts" / s)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                texto = (RAIZ / "scripts" / s).read_text(encoding="utf-8")
                self.assertIn("NO CORRER antes", texto)
                self.assertNotIn("gcloud compute instances create", texto)   # las VMs las crea quien orquesta

    def test_el_protocolo_coincide_con_el_codigo(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("verificar_tm01", RAIZ / "scripts" / "verificar_tm01.py")
        V = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(V)
        with mock.patch("builtins.print"):
            self.assertEqual(V.main(), 0)
            with mock.patch.object(TR, "MIN_SEMILLAS", 4):   # el mínimo de N cambiado en el código ya no coincide
                self.assertEqual(V.main(), 1)
            with mock.patch.object(PL, "SORTEOS", 2000):
                self.assertEqual(V.main(), 1)


class TestResultadosEscritos(unittest.TestCase):
    """§ 48 y la Sección 5 de MEJORAS contra los JSON de resultados/ (scripts/verificar_tm01_resultados.py)."""

    def test_las_cifras_coinciden_con_los_json(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("verificar_tm01_resultados",
                                                      RAIZ / "scripts" / "verificar_tm01_resultados.py")
        V = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(V)
        with mock.patch("builtins.print"):
            self.assertEqual(V.main(), 0)
            leer = V.leer

            def cambiado(nombre):   # una cifra del JSON distinta de la escrita ya no coincide
                d = leer(nombre)
                if nombre == "tm01_pliegues.json":
                    d["brazos"]["cf01_m25_b305"]["suma"] += 1e6
                return d
            with mock.patch.object(V, "leer", cambiado):
                self.assertEqual(V.main(), 1)


# ---------------------------------------------------------------- 5.1 y 6.1: los catálogos
class TestCatalogos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        self.specs = {n: {**K.CATALOGOS[n], "archivo": d / f"estrategias_{n}.json"}
                      for n in ("cf01_m25_t10", "cf01_m25_t10_rj")}
        p = mock.patch.dict(K.CATALOGOS, self.specs)
        p.start()
        self.addCleanup(p.stop)
        self.huellas = {x.name: sha256(x) for x in (RAIZ / "catalogo").glob("*.json")}
        self.t10 = K.derivar("cf01_m25_t10")

    def tearDown(self):   # derivar no toca ningún catálogo versionado
        self.assertEqual({x.name: sha256(x) for x in (RAIZ / "catalogo").glob("*.json")}, self.huellas)

    def rj(self, n=6):
        with mock.patch.object(K, "TR01_TIEMPO", Path(self.tmp.name) / "no_existe.json"):
            return K.derivar_reajuste("cf01_m25_t10_rj", semillas=n)

    def test_t10_es_cf01_m25_con_otra_ventana(self):
        base = K.cargar(K.archivo("cf01_m25"))
        K.validar(self.t10)
        self.assertEqual(self.t10["meses_train"], MESES_T10)
        self.assertEqual(K.meses_train(self.t10), tuple(MESES_T10))
        self.assertEqual(K.meses_train(base), P.ENTRENAMIENTO)
        for e, b in zip(self.t10["estrategias"], base["estrategias"]):
            self.assertEqual(e["id"], b["id"].replace("_cf01_m25_", "_cf01_m25_t10_"))
            for k in ("params", "rondas", "muestreo_continua", "objetivo", "rol"):
                self.assertEqual(e.get(k), b.get(k), k)
            self.assertEqual([m["semilla"] for m in e["modelos"]], [m["semilla"] for m in b["modelos"]])
            self.assertTrue(all(m["sha256"] is None and m["archivo"].startswith(e["id"] + "/") for m in e["modelos"]))
            self.assertEqual(e["corte"]["fraccion"], b["corte"]["fraccion"])
            self.assertEqual(e["corte"]["heredado_de"], f"{b['id']} (cf01_m25)")
        v = self.t10["validacion"]
        self.assertIsNone(v["propia"])
        for k in ("motivo", "receta_de", "evidencia_descriptiva", "cortes_heredados_de"):
            self.assertTrue(v[k], k)
        self.assertIn("W01", v["evidencia_descriptiva"])
        self.assertIn("no tiene validación propia", K.CATALOGOS["cf01_m25_t10"]["estado"].lower())

    def test_rj_valida_con_la_sustituta_primera(self):
        cat = self.rj()
        K.validar(cat)
        rec, sus, mc = cat["estrategias"]
        self.assertEqual((rec["rol"], rec["tipo"], rec["sustituta"]), (ROL_OFICIAL, "reajuste", sus["id"]))
        self.assertEqual((sus["rol"], mc["rol"]), (ROL_ALTERNATIVA, ROL_ALTERNATIVA))
        self.assertEqual(sus["id"], "binario_cf01_m25_t10_20s")
        self.assertEqual(K.sustituta_de(cat)["id"], sus["id"])
        self.assertIsNone(K.sustituta_de(self.t10))
        r = rec["receta"]
        self.assertEqual((r["params"], r["rondas"], r["muestreo_continua"]),
                         (sus["params"], sus["rondas"], sus["muestreo_continua"]))
        self.assertEqual(r["muestreo_continua"]["fraccion"], 0.25)
        self.assertEqual(r["semillas"], [m["semilla"] for m in sus["modelos"][:6]])
        self.assertEqual(r["ventana"], {"primer_mes": 201903, "max_meses": None, "ultimo": "M-2"})
        self.assertEqual((rec["corte"]["heredado_de"], rec["corte"]["fraccion"]), (sus["id"], sus["corte"]["fraccion"]))
        self.assertIn("PROVISORIO", r["tiempo"]["estado"])
        # las estáticas, con los mismos archivos y cortes que cf01_m25_t10
        self.assertEqual([{k: v for k, v in e.items() if k not in ("rol", "candidato")} for e in cat["estrategias"][1:]],
                         [{k: v for k, v in e.items() if k not in ("rol", "candidato")} for e in self.t10["estrategias"]])

    def test_rodante_apagado_por_defecto(self):
        cat = self.rj()
        self.assertNotIn("rodante", cat["estrategias"][0])
        for n in (1, 2):
            cat["estrategias"][0]["rodante"] = n
            K.validar(cat)
        spec = {**self.specs["cf01_m25_t10_rj"], "reajuste": {**self.specs["cf01_m25_t10_rj"]["reajuste"], "rodante": 2}}
        with mock.patch.dict(K.CATALOGOS, {"cf01_m25_t10_rj": spec}):
            self.assertEqual(self.rj()["estrategias"][0]["rodante"], 2)

    def test_n_la_fija_el_tiempo(self):
        with self.assertRaisesRegex(ValueError, "TR01"):
            self.rj(None)
        for n in (4, 21):
            with self.assertRaises(ValueError):
                self.rj(n)
        medido = Path(self.tmp.name) / "tr01.json"
        medido.write_text(json.dumps({"N": 7, "fijo_s": 88.0, "s_por_semilla": 61.0, "antes_s": 30.0, "despues_s": 91.0,
                                      "pico_memoria_mb": 9000, "ventana": {"meses": 17}}), encoding="utf-8")
        with mock.patch.object(K, "TR01_TIEMPO", medido):
            cat = K.derivar_reajuste("cf01_m25_t10_rj")
        r = cat["estrategias"][0]["receta"]
        self.assertEqual((len(r["semillas"]), r["tiempo"]["s_por_semilla"], r["tiempo"]["fijo_s"]), (7, 61.0, 88.0))
        self.assertNotIn("formula", r["tiempo"])
        # la fórmula escrita es la de TR01 (sin medir, la vigente de experimentos/tr01_tiempo) y dice el tope de 20
        self.assertIn(K.FORMULA_N, r["fuentes"]["semillas"])
        self.assertIn("nunca más que los 20 modelos de la sustituta", r["fuentes"]["semillas"])
        self.assertEqual(K.FORMULA_N, f"N = min({TR.MAXIMO}, ⌊({TR.FRACCION:.2f}·(plazo − T_antes) − f₁₇) / t₁₇⌋)"
                         .replace(".", ","))

    def rechaza(self, cambiar, texto):
        cat = copy.deepcopy(self.rj())
        cambiar(cat)
        with self.assertRaises(ValueError) as e:
            K.validar(cat)
        self.assertIn(texto, str(e.exception))

    def test_rechazos(self):
        rec = lambda c: c["estrategias"][0]  # noqa: E731
        casos = (
            (lambda c: rec(c).pop("sustituta"), "sin una sustituta"),
            (lambda c: c["estrategias"].insert(1, c["estrategias"].pop(2)), "tiene que ser la primera alternativa"),
            (lambda c: rec(c).update(sustituta="multiclase_p1_cf01_m25_t10_20s"), "la primera alternativa"),
            (lambda c: rec(c).update(sustituta="otra"), "estrategia estática del catálogo"),
            (lambda c: rec(c)["receta"].update(params={**rec(c)["receta"]["params"], "num_leaves": 3}),
             "hiperparámetros y las rondas"),
            (lambda c: rec(c)["receta"].update(muestreo_continua=None), "difiere de la sustituta en muestreo_continua"),
            (lambda c: rec(c)["receta"].update(semillas=rec(c)["receta"]["semillas"][1:]), "las primeras de"),
            (lambda c: rec(c)["receta"].update(semillas=rec(c)["receta"]["semillas"][:4]), "al menos 5"),
            (lambda c: c["estrategias"][1].update(pesos_clase={"BAJA+1": 0.5}), "declara pesos_clase"),
            (lambda c: rec(c)["receta"]["ventana"].update(max_meses=0), "ningún tope"),
            (lambda c: c["estrategias"].pop(2), "hace falta otra alternativa estática"),   # [reajuste, sustituta]
            (lambda c: rec(c).update(rodante=0), "rodante es cuántos meses anteriores"),
            (lambda c: rec(c).update(rodante=3), "rodante es cuántos meses anteriores"),
            (lambda c: rec(c).update(rodante="2"), "rodante es cuántos meses anteriores"),
            (lambda c: rec(c).update(rodante=True), "rodante es cuántos meses anteriores"),
        )
        for cambiar, texto in casos:
            with self.subTest(texto):
                self.rechaza(cambiar, texto)

    def test_con_meses_train_ni_relleno_ni_baja3(self):
        for cambiar in (lambda c: c.update(relleno={"metodo": "ultimo_valor"}),
                        lambda c: c["estrategias"][0].update(baja3={"meses": [201903]})):
            cat = copy.deepcopy(self.t10)
            cambiar(cat)
            with self.assertRaisesRegex(ValueError, "meses_train no puede declarar relleno ni baja3"):
                K.validar(cat)
            sin = {k: v for k, v in cat.items() if k != "meses_train"}   # sin ventana propia, como siempre
            K.comprobar_meses_train(sin)
        spec = {**self.specs["cf01_m25_t10"], "deriva_de": "cf01_i1"}   # un brazo de I01 (con relleno) con 201903–201910
        with mock.patch.dict(K.CATALOGOS, {"cf01_m25_t10": spec}), \
                self.assertRaisesRegex(ValueError, "meses_train no puede declarar relleno"):
            K.derivar("cf01_m25_t10")

    def test_reajuste_alternativo_sin_sustituta_y_cf01_rj_como_antes(self):
        rj = K.cargar(K.archivo("cf01_rj"))
        K.validar(rj)   # con su huella de siempre (tearDown)
        rj["estrategias"][-1]["sustituta"] = "binario_cf01_20s"
        with self.assertRaisesRegex(ValueError, "solo un reajuste recomendado tiene sustituta"):
            K.validar(rj)
        rj = K.cargar(K.archivo("cf01_rj"))
        rj["estrategias"][-1]["receta"]["ventana"]["max_meses"] = None   # sin tope también vale para una alternativa
        K.validar(rj)

    def test_la_fabrica_publica_la_ventana_del_catalogo(self):
        with mock.patch.object(K, "cargar", return_value=self.t10), mock.patch.object(F, "adaptar_a_meses") as adaptar:
            with self.assertRaises(SystemExit):   # 201903–201906 es una variante de cf01_m25_t10: no se sube
                with mock.patch("sys.stderr"):
                    F.main(["--catalogo", "cf01_m25_t10", "--meses", "201903", "201904", "201905", "201906", "--subir"])
            adaptar.assert_not_called()
        with tempfile.TemporaryDirectory() as d:   # la marca de una variante dice de qué ventana serían los modelos
            (Path(d) / "a.txt").write_text("x")
            with self.assertRaisesRegex(F.MesNoPermitido, str(tuple(MESES_T10))):
                F.comprobar_carpeta(Path(d), {"meses": [201903, 201904], "catalogo": "c", "catalogo_sha256": "s"},
                                    ["a.txt"], True, tuple(MESES_T10))


# ---------------------------------------------------------------- 6.2: el reajuste sin tope y con muestreo
class TestReajusteSinTope(unittest.TestCase):
    RECETA = {"ventana": {"primer_mes": 201903, "max_meses": None, "ultimo": "M-2"}}

    def test_ventanas(self):
        self.assertEqual(R.ventana(201910, self.RECETA), list(range(201903, 201909)))
        self.assertEqual(R.ventana(201912, self.RECETA), MESES_T10)
        self.assertEqual(R.ventana(202001, self.RECETA), list(range(201903, 201912)))   # 9 meses
        v = R.ventana(202009, self.RECETA)
        self.assertEqual((v[0], v[-1], len(v)), (201903, 202007, 17))
        R.comprobar_ventana(v, 202009, self.RECETA)
        self.assertEqual(R.meses_a_guardar(201912, self.RECETA), list(range(201903, 201913)))
        con_tope = {"ventana": {"primer_mes": 201903, "max_meses": 5, "ultimo": "M-2"}}   # cf01_rj: como antes
        self.assertEqual(R.ventana(202001, con_tope), [201907, 201908, 201909, 201910, 201911])

    def test_minimo_con_el_tiempo_medido(self):
        p = R.plazo_efectivo({"plazo_s": 680, "tiempo": {"fijo_s": 90, "s_por_semilla": 62}}, Path("/no/existe"))
        self.assertEqual(p["minimo_s"], 152.0)

    def test_mismas_filas_y_modelo_que_la_fabrica(self):
        X, clase, pred = datos_fabrica()
        etiqueta = (clase > 0).astype("int8")
        receta = {"params": PARAMS_FABRICA, "rondas": 6, "muestreo_continua": {"fraccion": 0.25, "peso": 4.0}}
        for s in (7, 8):
            fp_t = F.filas_y_pesos({"muestreo": receta["muestreo_continua"], "semilla": s}, clase)   # clase de 3
            fp_b = F.filas_y_pesos({"muestreo": receta["muestreo_continua"], "semilla": s}, etiqueta)   # binaria
            np.testing.assert_array_equal(fp_t[0], fp_b[0])
            np.testing.assert_array_equal(fp_t[1], fp_b[1])
        renglones = [{"objetivo": "binary", "num_class": None, "params": PARAMS_FABRICA, "rondas": 6, "semilla": s,
                      "muestreo": receta["muestreo_continua"], "archivo": f"semilla_{s}.txt", "sha256_versionado": "",
                      "sha256_equipo": ""} for s in (7, 8)]
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            hechos = F.entrenar(renglones, X, clase, pred, Path(a), hilos=1)
            datos = F.dataset_binado(X, etiqueta, pred, receta["params"])
            nuestros = [R.un_modelo(datos, etiqueta, receta, s, "binary", 1, Path(b), "x") for s in (7, 8)]
        self.assertEqual([h["sha256"] for h in hechos], [m["sha256"] for m in nuestros])
        self.assertEqual([h["muestra"]["sha256_filas"] for h in hechos], [m["muestra"]["sha256_filas"] for m in nuestros])
        sin = R.datos_de_la_semilla(datos, etiqueta, {"muestreo_continua": None}, 7)   # cf01_rj: el completo
        self.assertIs(sin[0], datos)
        self.assertIsNone(sin[1])


# ---------------------------------------------------------------- TR01 (a) y (b)
class TestTR01(unittest.TestCase):
    def test_formula_de_n(self):
        self.assertEqual(TR.plazo_vigente(90), 690)
        self.assertEqual(TR.plazo_vigente(150), 630)
        self.assertEqual(TR.semillas_que_entran(690, 31, 90, 62), 8)   # la guía del § 47 (0,90)
        self.assertEqual(TR.semillas_que_entran(690, 31, 90, 1), 30)    # nunca más de 30
        self.assertEqual(TR.semillas_que_entran(100, 90, 90, 62), 0)
        self.assertEqual(math.floor((0.90 * (690 - 31) - 90) / 62), 8)

    def test_ventana_sintetica(self):
        meses = list(range(201903, 201913)) + [202001, 202002, 202003, 202004]
        por_mes = {str(m): {"filas": 100 + i} for i, m in enumerate(meses)}
        n = sum(v["filas"] for v in por_mes.values())
        X = np.arange(n, dtype=float).reshape(-1, 1)
        y = (np.arange(n) % 7 == 0).astype("int8")
        Xs, ys, info = TR.ventana_sintetica(X, y, por_mes)
        extra = sum(100 + i + round(0.03 * (100 + i)) for i in (11, 12, 13))
        self.assertEqual((info["filas_reales"], info["filas"]), (n, n + extra))
        self.assertEqual(info["meses_reales"] + len(info["repetidos"]), TR.MESES_CLASE)
        np.testing.assert_array_equal(Xs[:n], X)
        inicio_202002 = sum(100 + i for i in range(11))
        np.testing.assert_array_equal(Xs[n:n + 111, 0], X[inicio_202002:inicio_202002 + 111, 0])   # 202002 otra vez
        self.assertEqual(len(ys), len(Xs))
        self.assertEqual(TR.ventana_sintetica(X, y, por_mes)[0].tobytes(), Xs.tobytes())   # mismo sorteo

    def test_antes_y_despues_de_la_carpeta(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "diagnosticos" / "202001").mkdir(parents=True)
            (d / "registro" / "meses").mkdir(parents=True)
            (d / "diagnosticos" / "202001" / "reporte.json").write_text(json.dumps(
                {"tiempos": {"recepcion_s": 1, "validacion_s": 10, "features_s": 20, "reajuste_s": 0.1,
                             "inferencia_x_s": 50}}))
            (d / "registro" / "meses" / "202001.json").write_text(json.dumps({"total_desde_entrada_s": 140}))
            self.assertEqual(TR.antes_y_despues(d, 202001), (31.1, 108.9))

    def tiempo_con_fraccion(self, d: Path, *extra) -> tuple[dict, list[int]]:
        """tr01_tiempo.main de punta a punta sobre una carpeta sintética con la receta de M25 (f = 0,25): la lectura
        (reajuste.cargar) devuelve 14 meses al azar; entrenan los modelos reales. Devuelve el resumen y las filas con
        que entrenó cada semilla (de reajuste.un_modelo)."""
        receta = {"params": S.PARAMS, "rondas": 3, "semillas": [11, 12],
                  "ventana": {"primer_mes": 201903, "max_meses": None, "ultimo": "M-2"},
                  "muestreo_continua": {"fraccion": 0.25, "peso": 4.0}, "plazo_s": 780, "medido_en": "prueba"}
        (d / "modelos").mkdir(parents=True, exist_ok=True)
        (d / "entorno.json").write_text("{}", encoding="utf-8")
        (d / "modelos" / "estrategias.json").write_text(json.dumps({"estrategias": [
            {"id": "reajuste_s", "tipo": K.REAJUSTE_TIPO, "objetivo": "binary", "receta": receta}]}), encoding="utf-8")
        (d / "modelos" / "predictores.json").write_text(json.dumps(
            {"predictores": [[p, "DOUBLE"] for p in ("a", "b", "c")]}), encoding="utf-8")
        meses = R.ventana(TR.MES, receta)
        rng = np.random.default_rng(3)
        X = rng.normal(size=(200 * len(meses), 3))
        y = (rng.random(len(X)) < 0.1).astype("int8")
        por_mes = {str(m): {"filas": 200} for m in meses}
        filas, real = [], R.un_modelo

        def un_modelo(*args, **kw):
            r = real(*args, **kw)
            filas.append(r["muestra"]["filas"])
            return {**r, "entrenar_s": 1.0 + 2 * len(filas)}   # modelos tan chicos tardan 0,0 s: un reloj fijo
        salida = d / "resumen.json"
        with mock.patch.object(TR.R, "cargar", return_value=(X, y, por_mes)), \
                mock.patch.object(TR.R, "un_modelo", side_effect=un_modelo):
            TR.main(["--ejecucion", str(d), "--antes", "30", "--despues", "90", "--semillas", "2", "--hilos", "1",
                     "--salida", str(salida), *extra])
        self.y_sintetica = TR.ventana_sintetica(X, y, por_mes)[1]
        return json.loads(salida.read_text(encoding="utf-8")), filas

    def test_fraccion_pisa_el_muestreo_solo_para_el_reloj(self):
        # MB01 (PLAN_PRUEBAS.md § 49, punto 6): con --fraccion 0.1 cada semilla entrena con todas las bajas y
        # round(0,1 · n_continua) CONTINUA; sin la opción, con las de f = 0,25 y el resumen de siempre más t17_s
        with tempfile.TemporaryDirectory() as d:
            sin, filas_sin = self.tiempo_con_fraccion(Path(d) / "sin")
            con, filas_con = self.tiempo_con_fraccion(Path(d) / "con", "--fraccion", "0.1")
        y = self.y_sintetica
        bajas, continua = int((y != 0).sum()), int((y == 0).sum())
        self.assertEqual(filas_sin, [bajas + round(0.25 * continua)] * 2)
        self.assertEqual(filas_con, [bajas + round(0.1 * continua)] * 2)
        self.assertEqual(con["receta_medida"]["filas_por_semilla"], filas_con)
        self.assertEqual(con["receta_medida"]["muestreo_continua"]["fraccion"], 0.1)
        self.assertEqual(con["receta_medida"]["muestreo_continua"]["peso"], 10)
        self.assertEqual(con["receta_medida"]["de_la_carpeta"], 0.25)
        for r in (con, sin):   # los tres estadísticos de t₁₇ en las dos (§ 49, punto 6)
            t = r["por_semilla"]
            self.assertEqual(r["t17_s"], {"media": r["s_por_semilla"], "mediana": round(float(np.median(t)), 1),
                                          "maximo": max(t)})
        self.assertEqual(set(con) - set(sin), {"receta_medida"})   # sin la opción, lo de siempre más t17_s
        self.assertNotIn("receta_medida", sin)
        self.assertEqual(sin["protocolo"], "PLAN_PRUEBAS.md § 47, TR01 (a)")
        self.assertIn("§ 49, MB01", con["protocolo"])
        # la receta de la carpeta no cambia: solo la copia que se mide
        receta = {"muestreo_continua": {"fraccion": 0.25, "peso": 4.0, "muestra": "texto"}, "rondas": 3}
        self.assertIs(TR.receta_medida(receta, None), receta)
        pisada = TR.receta_medida(receta, 0.1)
        self.assertEqual(pisada, {"muestreo_continua": {"fraccion": 0.1, "peso": 10.0, "muestra": "texto"}, "rondas": 3})
        self.assertEqual(receta["muestreo_continua"]["fraccion"], 0.25)
        with self.assertRaises(SystemExit):
            TR.main(["--ejecucion", "x", "--antes", "1", "--despues", "1", "--fraccion", "0"])

    def test_ensayo(self):
        with tempfile.TemporaryDirectory() as d:
            ens, v6 = Path(d) / "e", Path(d) / "v"
            for m in TE.MESES:
                origen = "sustituta" if m == 202003 else "reajuste"
                escribir_json(ens / "diagnosticos" / str(m) / "reporte.json", {"salida_de": {
                    "origen": origen, "estrategia": "b" if origen == "sustituta" else "rj", "reajuste": "rj",
                    "sustituta": "b", "motivo": "plazo" if origen == "sustituta" else None,
                    **({} if origen == "sustituta" else {"coincidencia_con_la_sustituta": {"jaccard": 0.8}})}})
                escribir_json(ens / "registro" / "meses" / f"{m}.json", {"estado": "completado",
                                                                         "total_desde_entrada_s": 500 + m % 100})
                if m in TE.CON_CLASE:
                    escribir_json(ens / "registro" / "retrospectiva" / f"{m}.json", {"estrategias": [
                        {"id": "rj", "ganancia": 10}, {"id": "b", "ganancia": 8}]})
                    escribir_json(v6 / "registro" / "retrospectiva" / f"{m}.json", {"estrategias": [
                        {"id": "binario_cf01_m25_20s", "ganancia": 7}]})
            r = TE.resumen(ens, v6, {str(m): {"ok": True} for m in TE.MESES})
            self.assertTrue(r["verificacion_ok"])
            self.assertEqual(r["meses_con_la_sustituta"], ["202003"])
            self.assertEqual([x["jaccard_con_la_sustituta"] for x in r["meses"].values()], [0.8, 0.8, None, 0.8, 0.8, 0.8])
            self.assertEqual(r["comparacion_descriptiva"]["202001"], {"reajuste": 10, "sustituta": 8, "v6_cf01_m25": 7,
                                                                       "salida_de": "reajuste"})
            self.assertFalse(TE.resumen(ens, v6, {str(m): {"ok": m != 202002} for m in TE.MESES})["verificacion_ok"])


def escribir_json(p: Path, d: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d), encoding="utf-8")


# ---------------------------------------------------------------- 6.3 a 6.5: la corrida con el reajuste recomendado
SEMILLAS_5 = [11, 12, 13, 14, 15]
REAJUSTE = "reajuste_r"
SUSTITUTA = "binario_5s"


def catalogos_recomendado(modelos: Path) -> None:
    """Dos catálogos más sobre los datos sintéticos del reajuste: `est`, un binario de 5 semillas con muestreo M25
    (recomendada) y el multiclase; `rr`, los mismos con el reajuste recomendado y el binario como sustituta."""
    base = json.loads((modelos / "estrategias_base.json").read_text(encoding="utf-8"))
    b, mc = base["estrategias"]
    ms = [{**S.modelo(modelos / SUSTITUTA / f"semilla_{s}.txt", "binary", s), "archivo": f"{SUSTITUTA}/semilla_{s}.txt"}
          for s in SEMILLAS_5]
    b5 = {**b, "id": SUSTITUTA, "modelos": ms, "muestreo_continua": {"fraccion": 0.25, "peso": 4.0}}
    rec = {"id": REAJUSTE, "rol": ROL_OFICIAL, "tipo": K.REAJUSTE_TIPO, "sustituta": SUSTITUTA, "objetivo": "binary",
           "columna_score": None, "num_class": None, "score": "P(BAJA+1 ∪ BAJA+2), reajustado",
           "score_corto": "P(BAJA+1∪BAJA+2), reajustado", "candidato": "reajuste recomendado sintético",
           "receta": {"params": S.PARAMS, "rondas": S.RONDAS, "semillas": SEMILLAS_5,
                      "ventana": {"primer_mes": 201903, "max_meses": None, "ultimo": "M-2"},
                      "muestreo_continua": b5["muestreo_continua"], "plazo_s": 600, "medido_en": "prueba"},
           "corte": {"tipo": "fraccion_clientes", "fraccion": b["corte"]["fraccion"], "redondeo": "techo",
                     "heredado_de": SUSTITUTA, "fuente": "heredado (prueba)"}, "modelos": []}
    est = {**base, "nombre": "est", "estrategias": [b5, mc]}
    rr = {**base, "nombre": "rr", "estrategias": [rec, {**b5, "rol": ROL_ALTERNATIVA}, mc]}
    rr2 = {**base, "nombre": "rr2", "estrategias": [{**rec, "rodante": 2}, {**b5, "rol": ROL_ALTERNATIVA}, mc]}
    for nombre, cat in (("est", est), ("rr", rr), ("rr2", rr2)):
        K.validar(cat)
        (modelos / f"estrategias_{nombre}.json").write_text(json.dumps(cat), encoding="utf-8")


def huella(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class TestCorridaConReajusteRecomendado(unittest.TestCase):
    """Cinco carpetas, 202001 con el comando real: `est` (solo estáticas); `ok`, `cero` (plazo 0), `falta` (sin las
    variables de 201905) y `falla` (las de 201909 rotas) con el reajuste recomendado."""
    MES = 202001

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.D = S.datos(Path(cls.tmp.name) / "datos")
        catalogos_recomendado(cls.D.modelos)
        cls.env = {n: S.preparar(cls.D, f"rr_{n}", "est" if n == "est" else "rr")
                   for n in ("est", "ok", "cero", "falta", "falla")}
        (cls.env["falta"] / "features" / "201905.parquet").unlink()
        (cls.env["falla"] / "features" / "201909.parquet").write_bytes(b"esto no es un parquet")

        def correr(n):
            return S.correr_mes(cls.D, cls.env[n], cls.MES, **({R.PLAZO_ENV: 0} if n == "cero" else {}))
        with ThreadPoolExecutor(5) as ex:
            cls.procesos = dict(zip(cls.env, ex.map(correr, cls.env)))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rep(self, n: str) -> dict:
        return json.loads((self.env[n] / "diagnosticos" / str(self.MES) / "reporte.json").read_text(encoding="utf-8"))

    def test_completan(self):
        for n, p in self.procesos.items():
            self.assertEqual(p.returncode, 0, f"{n}: {p.stdout[-2000:]} {p.stderr[-2000:]}")

    def test_carpeta_con_las_variables_desde_201903(self):
        self.assertEqual(sorted(p.stem for p in (self.env["ok"] / "features").glob("2019*.parquet")),
                         [str(m) for m in range(201903, 201913)])
        self.assertFalse((self.env["est"] / "features").exists())

    def test_disponible_la_salida_es_la_del_reajuste(self):
        rep = self.rep("ok")
        self.assertEqual([e["id"] for e in rep["estrategias"]], [REAJUSTE, SUSTITUTA, "multiclase_s"])
        self.assertEqual(rep["salida_oficial"]["estrategia"], REAJUSTE)
        s = rep["salida_de"]
        self.assertEqual((s["origen"], s["reajuste"], s["sustituta"], s["motivo"]), ("reajuste", REAJUSTE, SUSTITUTA, None))
        self.assertEqual(s["ventana"], list(range(201903, 201912)))   # 201903…M−2, sin tope
        self.assertEqual(s["semillas"], 5)
        self.assertEqual(s["coincidencia_con_la_sustituta"], rep["coincidencia"])
        man = R.guardado(self.env["ok"], self.MES)
        self.assertTrue(all(m["muestra"]["sha256_filas"] for m in man["modelos"]))   # muestreo de la receta
        import pandas as pd
        out = pd.read_csv(self.env["ok"] / "output" / f"churn_{self.MES}.csv").sort_values("numero_de_cliente")
        dec = pd.read_csv(self.env["ok"] / "diagnosticos" / str(self.MES) / f"decisiones_{self.MES}.csv",
                          float_precision="round_trip").sort_values("numero_de_cliente")
        np.testing.assert_array_equal(out["enviar"].to_numpy(), dec[f"enviar_{REAJUSTE}"].to_numpy())
        self.assertNotEqual(huella(self.env["ok"] / "output" / f"churn_{self.MES}.csv"),
                            huella(self.env["est"] / "output" / f"churn_{self.MES}.csv"))

    def test_no_disponible_la_salida_es_la_de_la_sustituta_byte_a_byte(self):
        base = huella(self.env["est"] / "output" / f"churn_{self.MES}.csv")
        rep_est = self.rep("est")
        for n, motivo in (("cero", "plazo en 0"),
                          ("falta", "faltan las variables guardadas de [201905] (features/<mes>.parquet); no se recalculan dentro del plazo. Se "
                                    "repite en cada mes siguiente cuya ventana incluya ese mes (sin tope de meses, en "
                                    "todos) hasta rehacerlas con `python -m pipeline_competencia02.reajuste variables "
                                    "--ejecucion <carpeta>`"),
                          ("falla", "el entrenamiento falló")):
            with self.subTest(n):
                self.assertEqual(huella(self.env[n] / "output" / f"churn_{self.MES}.csv"), base)
                self.assertEqual(huella(self.env[n] / "diagnosticos" / str(self.MES) / f"decisiones_{self.MES}.csv"),
                                 huella(self.env["est"] / "diagnosticos" / str(self.MES) / f"decisiones_{self.MES}.csv"))
                rep = self.rep(n)
                s = rep["salida_de"]
                self.assertEqual((s["origen"], s["estrategia"], s["reajuste"]), ("sustituta", SUSTITUTA, REAJUSTE))
                self.assertIn(motivo, s["motivo"])
                (rec, *_) = rep["estrategias"]
                self.assertEqual((rec["id"], rec["rol"], rec["sustituye_a"]), (SUSTITUTA, ROL_OFICIAL, REAJUSTE))
                self.assertEqual(rep["salida_oficial"]["estrategia"], SUSTITUTA)
                self.assertIsNone(rep["coincidencia"])   # la sustituta es la primera alternativa: no se mide
                self.assertEqual(rep["coincidencias_extra"]["multiclase_s"], rep_est["coincidencia"])
                self.assertEqual([(x["id"], x["rol"]) for x in rep["estrategias_no_disponibles"]], [(REAJUSTE, ROL_OFICIAL)])
                claves = por_clave(rep["estrategias"])
                self.assertEqual(list(claves), [ROL_OFICIAL, "multiclase_s"])   # el lugar de la alternativa, vacío

    def test_comprobaciones_del_ensayo(self):
        from pipeline_competencia02 import correr_meses as CM
        inicial = set(S.MESES[:12])
        for n in self.env:
            r = CM.comprobar(self.env[n], self.MES, inicial)
            self.assertTrue(r["ok"], (n, [k for k, v in r["checks"].items() if not v]))
            self.assertEqual("salida_de" in r, n != "est")

    def test_coincidencia_no_medida_y_rol_del_catalogo_en_agregados(self):
        import csv

        from pipeline_competencia02 import agregados as AG
        with open(self.env["cero"] / "registro" / "reporte_acumulado.csv", encoding="utf-8") as f:
            fila = next(csv.DictReader(f))
        self.assertEqual(fila.get("coinc_jaccard", ""), "")   # el par de siempre, sin medir ese mes
        self.assertNotEqual(fila["coinc_multiclase_s_jaccard"], "")
        f = AG.filas_del_mes(self.env["cero"], self.MES)
        self.assertEqual([x["par"] for x in f["h_coincidencia"]], ["recomendacion|multiclase_s"])
        roles = {x["estrategia"]: x["rol"] for x in f["dim_estrategia"]}
        self.assertEqual(roles[SUSTITUTA], ROL_ALTERNATIVA)   # el del catálogo, no el del mes
        f = AG.filas_del_mes(self.env["ok"], self.MES)
        self.assertEqual({x["estrategia"]: x["rol"] for x in f["dim_estrategia"]},
                         {REAJUSTE: ROL_OFICIAL, SUSTITUTA: ROL_ALTERNATIVA, "multiclase_s": ROL_ALTERNATIVA})
        self.assertIn("recomendacion|alternativa", [x["par"] for x in f["h_coincidencia"]])
        self.assertIsNone(H.datos(self.env["cero"])["meses"][0]["coincidencia"])

    def test_reporte_acumulado_y_tablero(self):
        import csv
        for n, origen in (("ok", "reajuste"), ("cero", "sustituta"), ("est", None)):
            with self.subTest(n):
                with open(self.env[n] / "registro" / "reporte_acumulado.csv", encoding="utf-8") as f:
                    fila = next(csv.DictReader(f))
                self.assertEqual(fila.get("salida_de"), origen)
                m = H.datos(self.env[n])["meses"][0]
                self.assertEqual((m.get("salida_de") or {}).get("origen"), origen)
        m = H.datos(self.env["cero"])["meses"][0]
        self.assertEqual(m["estr"][H.REC]["id"], SUSTITUTA)
        self.assertNotIn(H.ALT, m["estr"])
        self.assertEqual([(x["clave"], x["id"]) for x in m["no_disponibles"]], [(H.REC, REAJUSTE)])
        d = H.datos(self.env["cero"])
        self.assertEqual([e.get("clave") or e["rol"] for e in d["catalogo"]["estrategias"]], [H.REC, H.ALT, "multiclase_s"])
        m = H.datos(self.env["ok"])["meses"][0]
        self.assertEqual((m["estr"][H.REC]["id"], m["estr"][H.ALT]["id"]), (REAJUSTE, SUSTITUTA))
        self.assertEqual(m["salida_de"]["jaccard"], self.rep("ok")["coincidencia"]["jaccard"])

    @unittest.skipUnless(NODE, "Node no está instalado")
    def test_tablero_marca_los_meses_de_la_sustituta(self):
        meses = H.datos(self.env["ok"])["meses"] + [{**H.datos(self.env["cero"])["meses"][0], "mes": 202002}]
        js = r"""
const L = require(process.argv[2]); const M = JSON.parse(require("fs").readFileSync(process.argv[3], "utf8"));
console.log(JSON.stringify({serie: L.serie(M, L.REC, L.MET_NEGOCIO.envios, {costo: 1}),
  agAlt: L.agregarNegocio(M, L.ALT, {costo: 1}), agRec: L.agregarNegocio(M, L.REC, {costo: 1}),
  coinc: L.serieSimple(M, function (m) { return m.coincidencia ? m.coincidencia.jaccard : null; }),
  alt: L.serie(M, L.ALT, L.MET_NEGOCIO.envios, {costo: 1}), sust: L.salidaDeSustituta(M),
  entrenadas: L.entrenadasEnLaCorrida(M)}));
"""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "e.js").write_text(js, encoding="utf-8")
            (Path(d) / "m.json").write_text(json.dumps(meses), encoding="utf-8")
            r = subprocess.run([NODE, str(Path(d) / "e.js"), str(H.TABLERO / "logica.js"), str(Path(d) / "m.json")],
                               capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        self.assertEqual([p.get("sustituta", False) for p in o["serie"]], [False, True])
        self.assertTrue(all(p["valor"] is not None for p in o["serie"]))   # la serie sigue: no hay hueco
        self.assertEqual([p["estado"] for p in o["alt"]], ["ok", "no_disponible"])   # la de la sustituta, sí
        self.assertEqual(o["agAlt"]["noDisponible"], [202002])   # la alternativa no suma ese mes, y dice por qué
        self.assertEqual(o["agAlt"]["motivos"], {"202002": "es la salida del mes: sustituye al reentrenamiento"})
        self.assertEqual(o["agRec"]["noDisponible"], [])   # la recomendada suma los dos meses
        self.assertEqual(o["agRec"]["envios"], sum(p["valor"] for p in o["serie"]))
        self.assertEqual([p["estado"] for p in o["coinc"]], ["ok", "no_disponible"])   # hueco en la coincidencia
        self.assertEqual([(x["mes"], x["sustituta"]) for x in o["sust"]], [(202002, SUSTITUTA)])
        self.assertIn("plazo en 0", o["sust"][0]["motivo"])
        ent = {x["mes"]: x for x in o["entrenadas"]}
        self.assertEqual((ent[202001]["salida"], ent[202001]["clave"]), (True, H.REC))
        self.assertEqual((ent[202002]["disponible"], ent[202002]["sustituta"]), (False, SUSTITUTA))


class TestCorridaConEnsambleRodante(unittest.TestCase):
    """RE01 en la corrida, 202001–202003 con el comando real: `rr` (sin la opción), `rod` (rodante 2) y `hueco`
    (rodante 2, con 202002 en plazo 0: su reajuste no está)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.D = S.datos(Path(cls.tmp.name) / "datos")
        catalogos_recomendado(cls.D.modelos)
        cls.env = {"rr": S.preparar(cls.D, "rod_rr", "rr"), "rod": S.preparar(cls.D, "rod_rod", "rr2"),
                   "hueco": S.preparar(cls.D, "rod_hueco", "rr2"), "est": S.preparar(cls.D, "rod_est", "est")}

        def correr(n):
            out = []
            for m in (202001, 202002, 202003):
                extra = {R.PLAZO_ENV: 0} if (n, m) == ("hueco", 202002) else {}
                out.append(S.correr_mes(cls.D, cls.env[n], m, **extra))
            return out
        with ThreadPoolExecutor(4) as ex:
            cls.procesos = dict(zip(cls.env, ex.map(correr, cls.env)))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rep(self, n, mes):
        return json.loads((self.env[n] / "diagnosticos" / str(mes) / "reporte.json").read_text(encoding="utf-8"))

    def salida(self, n, mes):
        return huella(self.env[n] / "output" / f"churn_{mes}.csv")

    def test_completan_y_comprobaciones(self):
        from pipeline_competencia02 import correr_meses as CM
        for n, ps in self.procesos.items():
            for p in ps:
                self.assertEqual(p.returncode, 0, f"{n}: {p.stdout[-2000:]} {p.stderr[-2000:]}")
        for n in self.env:
            for m in (202001, 202002, 202003):
                r = CM.comprobar(self.env[n], m, set(S.MESES[:12]))
                self.assertTrue(r["ok"], (n, m, [k for k, v in r["checks"].items() if not v]))

    def test_sin_la_opcion_nada_cambia(self):
        for m in (202001, 202002, 202003):
            self.assertNotIn("rodante", self.rep("rr", m)["salida_de"])
            self.assertNotIn("rodante", self.rep("rr", m)["reajuste"])
        # el primer mes no tiene meses anteriores: la misma salida con y sin la opción
        self.assertEqual(self.salida("rod", 202001), self.salida("rr", 202001))
        self.assertEqual(self.rep("rod", 202001)["salida_de"]["rodante"], {"meses": [202001], "modelos": 5})

    def test_promedia_con_los_meses_anteriores(self):
        rep = self.rep("rod", 202003)
        self.assertEqual(rep["salida_de"]["rodante"], {"meses": [202003, 202002, 202001], "modelos": 15})
        (rec, *_) = rep["estrategias"]
        self.assertEqual(rec["id"], REAJUSTE)
        self.assertEqual(len(rec["modelos_sha256"]), 15)
        esperados = [m["sha256"] for mes in (202003, 202002, 202001) for m in R.guardado(self.env["rod"], mes)["modelos"]]
        self.assertEqual(rec["modelos_sha256"], esperados)
        self.assertEqual(rec["reajuste"]["semillas"], 5)   # las de este mes; el resto, de los anteriores
        self.assertNotEqual(self.salida("rod", 202003), self.salida("rr", 202003))
        cols = duckdb.connect().execute(
            f"DESCRIBE SELECT * FROM read_parquet('{(self.env['rod'] / 'diagnosticos' / '202003' / 'predicciones_202003.parquet').as_posix()}')"
        ).fetchall()
        nombres = [c[0] for c in cols if c[0].startswith(REAJUSTE + "__")]
        self.assertEqual(len(nombres), 16)   # 15 modelos (mes y semilla en el nombre) y el ensamble
        self.assertIn(f"{REAJUSTE}__202001_semilla_11", nombres)

    def test_un_mes_sin_reajuste_se_saltea_y_el_mes_sin_reajuste_es_la_sustituta(self):
        self.assertEqual(self.rep("hueco", 202003)["salida_de"]["rodante"]["meses"], [202003, 202001])
        rep = self.rep("hueco", 202002)
        self.assertEqual(rep["salida_de"]["origen"], "sustituta")   # los modelos viejos solos no se usan
        self.assertNotIn("rodante", rep["salida_de"])
        self.assertEqual(self.salida("hueco", 202002), self.salida("est", 202002))

    def test_anteriores_verifica_catalogo_y_huellas(self):
        env = self.env["rod"]
        cat = json.loads((env / "modelos" / "estrategias.json").read_text(encoding="utf-8"))
        e, huella_cat = R.estrategia(cat), sha256(env / "modelos" / "estrategias.json")
        self.assertEqual([p["mes"] for p in R.anteriores(env, 202004, e, huella_cat)], [202003, 202002])
        self.assertEqual(R.anteriores(env, 202004, e, "otro catálogo"), [])
        self.assertEqual([p["mes"] for p in R.anteriores(env, 202004, {**e, "rodante": 1}, huella_cat)], [202003])
        otra = Path(self.tmp.name) / "copia"
        shutil.copytree(env, otra)
        (otra / R.CARPETA / R.guardado(otra, 202003)["modelos"][0]["archivo"]).write_text("cambiado")
        self.assertEqual([p["mes"] for p in R.anteriores(otra, 202004, e, huella_cat)], [202002])


class TestSecuenciaConUnMesDeLaSustituta(unittest.TestCase):
    """correr_meses de 202001 a 202003 con el reajuste recomendado y 202002 en plazo 0: la secuencia llega al final, el
    mes de la sustituta pasa las comprobaciones y se imprime («no medido (sustituta)») sin caerse, y escribe el
    resumen."""

    def test_secuencia_completa(self):
        from pipeline_competencia02 import correr_meses as CM
        with tempfile.TemporaryDirectory() as tmp:
            D = S.datos(Path(tmp) / "datos")
            catalogos_recomendado(D.modelos)
            env = S.preparar(D, "secuencia", "rr")
            lanzar = CM.lanzar

            def lanzar_con_plazo(env_, mes, origen, falla=None):
                with mock.patch.dict(os.environ, {R.PLAZO_ENV: "0"} if mes == 202002 else {}):
                    return lanzar(env_, mes, origen, falla)
            resumen, impreso = Path(tmp) / "resumen.json", []
            entorno = {k: v for k, v in os.environ.items() if k not in ("DMEYF_PG_URL", "PIPELINE_C02_FALLA")}
            with mock.patch.dict(os.environ, {**entorno, "DMEYF_HILOS": "2"}, clear=True), \
                    mock.patch.object(CM, "insumo", lambda mes: D.insumos / f"{mes}.csv"), \
                    mock.patch.object(CM, "lanzar", lanzar_con_plazo), \
                    mock.patch("builtins.print", lambda *a, **k: impreso.append(" ".join(map(str, a)))):
                codigo = CM.main(["--ejecucion", str(env), "--desde", "202001", "--hasta", "202003",
                                  "--resumen", str(resumen)])
            r = json.loads(resumen.read_text(encoding="utf-8"))
            self.assertEqual(codigo, 0, impreso)
            self.assertTrue(r["ok"])
            self.assertEqual([(m["mes"], m["ok"]) for m in r["meses"]], [(202001, True), (202002, True), (202003, True)])
            self.assertEqual([m["salida_de"]["origen"] for m in r["meses"]], ["reajuste", "sustituta", "reajuste"])
            self.assertIsNone(r["meses"][1]["coincidencia"])
            self.assertTrue(any("[202002] OK" in x and "no medido (sustituta)" in x for x in impreso), impreso)


class TestActivo(unittest.TestCase):
    """Tarea 9.1: el predeterminado es cf01_m25_t10_rj; una carpeta nueva sin pedir catálogo lo recibe y una preparada
    con cf01_m25 sigue con el suyo (cambio de predeterminado sin efecto hacia atrás). Con los catálogos sintéticos:
    `rr` hace de cf01_m25_t10_rj y `est` de cf01_m25."""

    def test_el_activo_y_los_estados(self):
        self.assertEqual(K.ACTIVO, "cf01_m25_t10_rj")
        self.assertEqual(K.archivo(), K.CATALOGOS["cf01_m25_t10_rj"]["archivo"])
        self.assertTrue(K.archivo().exists() and K.archivo("cf01_m25_t10").exists() and K.archivo("cf01_m25").exists())
        self.assertTrue(K.CATALOGOS["cf01_m25_t10_rj"]["estado"].startswith("ACTIVO desde el 7-dic"))
        self.assertTrue(K.CATALOGOS["cf01_m25_t10"]["estado"].startswith("SUSTITUTA DEL ACTIVO"))
        self.assertNotIn("ACTIVO desde", K.CATALOGOS["cf01_m25"]["estado"])
        cat = K.cargar(K.archivo())
        K.validar(cat)
        rec = cat["estrategias"][0]
        self.assertEqual((rec["rol"], rec["sustituta"], len(rec["receta"]["semillas"])),
                         (ROL_OFICIAL, "binario_cf01_m25_t10_20s", 8))
        self.assertNotIn("rodante", rec)   # RE01 no entró (§ 48)

    def test_carpeta_nueva_y_carpeta_vieja(self):
        from pipeline_competencia02 import preparar_ejecucion as PE
        with tempfile.TemporaryDirectory() as tmp:
            D = S.datos(Path(tmp) / "datos")
            catalogos_recomendado(D.modelos)
            cats = {"cf01_m25_t10_rj": {**K.CATALOGOS["cf01_m25_t10_rj"], "archivo": D.modelos / "estrategias_rr.json"},
                    "cf01_m25": {**K.CATALOGOS["cf01_m25"], "archivo": D.modelos / "estrategias_est.json"}}

            def crear(nombre, catalogo=None, activo=None):
                with mock.patch.dict(K.CATALOGOS, cats), mock.patch.object(PE, "RUTAS", D), \
                        mock.patch.object(K, "PREDICTORES", D.modelos / "predictores.json"), \
                        mock.patch.object(K, "ACTIVO", activo or K.ACTIVO):
                    return PE.crear(nombre, 201912, catalogo)
            vieja = crear("vieja", activo="cf01_m25")   # preparada antes del cambio, sin pedir catálogo
            por_nombre = crear("por_nombre", catalogo="cf01_m25")
            nueva = crear("nueva")
            nombre = lambda e: json.loads((e / "entorno.json").read_text(encoding="utf-8"))["catalogo"]["nombre"]  # noqa: E731
            self.assertEqual((nombre(vieja), nombre(por_nombre), nombre(nueva)), ("cf01_m25", "cf01_m25", "cf01_m25_t10_rj"))
            self.assertTrue((nueva / "features" / "201903.parquet").exists())
            self.assertFalse((vieja / "features").exists())
            salidas = {}
            for n, e in (("vieja", vieja), ("por_nombre", por_nombre), ("nueva", nueva)):
                p = S.correr_mes(D, e, 202001)
                self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
                salidas[n] = (e / "output" / "churn_202001.csv").read_bytes()
            self.assertEqual(salidas["vieja"], salidas["por_nombre"])   # la vieja sigue igual
            self.assertNotEqual(salidas["vieja"], salidas["nueva"])     # la nueva sale del reentrenamiento


class TestEquivalenciaYReintento(unittest.TestCase):
    """En proceso, con hilos = 1: el reajuste de la carpeta da los modelos de la fábrica con las mismas filas y la
    misma receta (muestreo incluido), y un reintento del mes no cambia de opinión."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.D = S.datos(Path(cls.tmp.name) / "datos")
        catalogos_recomendado(cls.D.modelos)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def tipar(self, env: Path, mes: int = 202001) -> Path:
        shutil.copyfile(self.D.insumos / f"{mes}.csv", env / "input" / f"{mes}.csv")
        (env / "tmp" / "t").mkdir(parents=True, exist_ok=True)
        con = duckdb.connect()
        try:
            return validar_entrada(con, Entorno(env), env / "input" / f"{mes}.csv", mes, env / "tmp" / "t", {},
                                   I.Politica())[2]
        finally:
            con.close()

    def test_los_modelos_de_la_fabrica(self):
        env = S.preparar(self.D, "eq", "rr")
        actual = self.tipar(env)
        man = R.entrenar(env, 202001, actual, hilos=1)
        cat = json.loads((env / "modelos" / "estrategias.json").read_text(encoding="utf-8"))
        receta = R.estrategia(cat)["receta"]
        con = duckdb.connect()
        try:
            X, y, _ = R.cargar(con, Entorno(env), 202001, man["ventana"], receta, actual, S.PREDICTORES)
        finally:
            con.close()
        renglones = [{"objetivo": "binary", "num_class": None, "params": S.PARAMS, "rondas": S.RONDAS, "semilla": s,
                      "muestreo": receta["muestreo_continua"], "archivo": f"semilla_{s}.txt", "sha256_versionado": "",
                      "sha256_equipo": ""} for s in SEMILLAS_5]
        with tempfile.TemporaryDirectory() as tmp:
            hechos = F.entrenar(renglones, X, y, S.PREDICTORES, Path(tmp), hilos=1)
        self.assertEqual([h["sha256"] for h in hechos], [m["sha256"] for m in man["modelos"]])
        self.assertEqual([h["muestra"]["sha256_filas"] for h in hechos],
                         [m["muestra"]["sha256_filas"] for m in man["modelos"]])

    def test_un_reintento_no_cambia_de_opinion(self):
        env = S.preparar(self.D, "reintento", "rr")
        actual = self.tipar(env)
        (env / "registro").mkdir(exist_ok=True)

        def ctx():
            return Contexto(mes=202001, carpeta=env, datos={
                "env": Entorno(env), "pol": I.Politica(), "tiempos": {}, "t0": time.perf_counter(),
                "reg": env / "registro",
                "rep": {"ejecucion": "prueba", "entrada": {"sha256": sha256(env / "input" / "202001.csv")}}},
                resultados={"validacion": {"actual_pq": actual}})
        with mock.patch.dict(os.environ, {R.PLAZO_ENV: "0"}):
            primero = ER.correr(ctx())
        self.assertFalse(primero["disponible"])
        with mock.patch.object(ER.subprocess, "run", side_effect=AssertionError("no vuelve a entrenar")):
            segundo = ER.correr(ctx())
        self.assertEqual((segundo["origen"], segundo["disponible"], segundo["motivo"]),
                         ("guardado", False, primero["motivo"]))


class TestPorClave(unittest.TestCase):
    def test_la_sustituta_ocupa_la_recomendada_y_deja_vacia_la_alternativa(self):
        normal = [{"id": "r", "rol": ROL_OFICIAL}, {"id": "s", "rol": ROL_ALTERNATIVA}, {"id": "m", "rol": ROL_ALTERNATIVA}]
        self.assertEqual({k: v["id"] for k, v in por_clave(normal).items()},
                         {ROL_OFICIAL: "r", ROL_ALTERNATIVA: "s", "m": "m"})
        sust = [{"id": "s", "rol": ROL_OFICIAL, "sustituye_a": "r"}, {"id": "m", "rol": ROL_ALTERNATIVA}]
        self.assertEqual({k: v["id"] for k, v in por_clave(sust).items()}, {ROL_OFICIAL: "s", "m": "m"})


if __name__ == "__main__":
    unittest.main()
