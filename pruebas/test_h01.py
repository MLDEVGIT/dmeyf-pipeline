"""H01 — rondas y búsqueda de hiperparámetros (PLAN_PRUEBAS.md § 41): el efecto detectable, la curva de rondas, el
candado de meses y semillas, el estudio de Optuna (muestra, reanudar, topes, elección), la condición 3 de la regla y
los brazos del catálogo. Datos sintéticos: ninguna prueba lee el dataset."""
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lightgbm as lgb
import numpy as np

from entrenamiento import fabrica as F
from evaluacion import pliegues as PL
from experimentos import h01_busqueda as HB
from experimentos import h01_rondas as HR
from experimentos import r01_pliegues as R
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ
from pruebas.test_fabrica import PARAMS
from pruebas.test_pliegues import NULO, brazo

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


def sintetico(n=1200, semilla=0):
    """X, clase (0, 1, 2), es_baja2 y clientes: una señal que LightGBM aprende en pocas rondas."""
    rng = np.random.default_rng(semilla)
    X = rng.normal(size=(n, 5))
    clase = np.where(X[:, 0] + 0.5 * rng.normal(size=n) > 1.6, 2, np.where(X[:, 1] > 1.5, 1, 0)).astype("int8")
    return X, clase, clase == 2, np.arange(n) + 1000


ESTRATEGIA = {"id": "bin", "params": {**PARAMS, "min_data_in_leaf": 20},
              "muestreo_continua": {"fraccion": 0.5, "peso": 2.0}}
NOMBRES = [f"v{i}" for i in range(5)]


def dataset(X, clase, params=ESTRATEGIA["params"]):
    return F.dataset_binado(X, (clase > 0).astype("int8"), NOMBRES, params)


class TestCurva(unittest.TestCase):
    def setUp(self):
        self.X, self.clase, self.b2, self.cli = sintetico()
        self.Xv, _, self.b2v, self.cliv = sintetico(semilla=1)
        self.ds = dataset(self.X, self.clase)

    def test_los_primeros_k_arboles_son_el_modelo_de_k_rondas(self):
        largo = HR.entrenar(self.ds, self.clase, ESTRATEGIA, ESTRATEGIA["params"], 20261204, 30, 1)
        c = HR.curva([largo], self.Xv, self.b2v, self.cliv, [10, 20, 30], 1)
        for k in (10, 20, 30):
            corto = HR.entrenar(dataset(self.X, self.clase), self.clase, ESTRATEGIA, ESTRATEGIA["params"], 20261204,
                                k, 1)
            self.assertEqual(c[k], PL.ganancia_banda(corto.predict(self.Xv), self.b2v, self.cliv), k)
            self.assertTrue(np.allclose(largo.predict(self.Xv, num_iteration=k), corto.predict(self.Xv), atol=1e-12))

    def test_ensamble_es_el_promedio_de_probabilidades(self):
        ms = [HR.entrenar(self.ds, self.clase, ESTRATEGIA, ESTRATEGIA["params"], s, 15, 1) for s in (1, 2, 3)]
        c = HR.curva(ms, self.Xv, self.b2v, self.cliv, [15], 1)
        ens = np.mean([m.predict(self.Xv) for m in ms], axis=0)
        self.assertAlmostEqual(c[15], PL.ganancia_banda(ens, self.b2v, self.cliv), delta=1e-6)

    def test_entrena_como_la_fabrica(self):
        # mismo modelo que fabrica.entrenar con la misma receta, semilla y rondas
        r = {"estrategia": "bin", "objetivo": "binary", "num_class": None, "params": ESTRATEGIA["params"],
             "rondas": 12, "semilla": 7, "muestreo": ESTRATEGIA["muestreo_continua"], "pesos_clase": None,
             "baja3": None, "archivo": "bin/semilla_7.txt", "sha256_versionado": None, "sha256_equipo": None}
        with tempfile.TemporaryDirectory() as d:
            F.entrenar([r], self.X, self.clase, NOMBRES, Path(d), hilos=1)
            de_la_fabrica = lgb.Booster(model_file=str(Path(d) / r["archivo"]))
        mio = HR.entrenar(self.ds, self.clase, ESTRATEGIA, ESTRATEGIA["params"], 7, 12, 1)
        self.assertTrue(np.array_equal(de_la_fabrica.predict(self.Xv), mio.predict(self.Xv)))

    def test_grilla_mas_larga_que_el_modelo_o_desordenada(self):
        m = HR.entrenar(self.ds, self.clase, ESTRATEGIA, ESTRATEGIA["params"], 1, 10, 1)
        c = HR.curva([m], self.Xv, self.b2v, self.cliv, [5, 10, 20], 1)   # después del último árbol, lo mismo
        self.assertEqual(c[20], c[10])
        self.assertEqual(c[10], PL.ganancia_banda(m.predict(self.Xv), self.b2v, self.cliv))
        with self.assertRaises(ValueError):
            HR.curva([m], self.Xv, self.b2v, self.cliv, [10, 5], 1)

    def test_sin_baja3(self):
        with self.assertRaises(ValueError):
            HR.renglon({**ESTRATEGIA, "baja3": {"meses": [201903]}}, 1)


class TestElegirK(unittest.TestCase):
    def test_maximo_interior(self):
        k, suma = HR.elegir_k({201906: {300: 1.0, 500: 3.0, 1000: 2.0}, 201907: {300: 1.0, 500: 1.0, 1000: 1.5}})
        self.assertEqual((k, suma[500]), (500, 4.0))

    def test_empate_el_menor(self):
        self.assertEqual(HR.elegir_k({201906: {300: 1.0, 500: 2.0, 750: 2.0}, 201907: {300: 0.0, 500: 1.0, 750: 1.0}})[0],
                         500)

    def test_maximo_en_300_no_hay_brazo(self):
        self.assertEqual(HR.elegir_k({201906: {300: 5.0, 400: 4.0}, 201907: {300: 5.0, 400: 4.0}})[0], 300)

    def test_grillas_distintas(self):
        with self.assertRaises(ValueError):
            HR.elegir_k({201906: {300: 1.0}, 201907: {400: 1.0}})

    def test_grilla_de_la_elegida(self):
        self.assertEqual(HR.grilla_hasta(1200), [300, 400, 500, 750, 1000, 1200])
        self.assertEqual(HR.grilla_hasta(3000), list(HR.GRILLA_LARGA))


class TestCandado(unittest.TestCase):
    def test_meses_fuera_de_la_busqueda(self):
        for d in (201908, 201909, 201910, 202001):
            with self.assertRaisesRegex(PermissionError, str(d)):
                PL.comprobar_busqueda(d)
        self.assertEqual(HR.MESES_BUSQUEDA, (201906, 201907))

    def test_error_antes_de_leer_ningun_dato(self):
        cat = K.cargar(K.archivo(HR.REFERENCIA))
        with mock.patch.object(F, "cargar_entrenamiento") as tr, mock.patch.object(HR.CF, "datos") as va:
            for d in (201908, 201910, 202001):
                with self.assertRaisesRegex(PermissionError, str(d)):
                    HR.entrenamiento(cat, d)
                with self.assertRaisesRegex(PermissionError, str(d)):
                    HR.validacion(cat, d)
                with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(PermissionError, str(d)):
                    HR.pool_de(Path(tmp), d, [])
        tr.assert_not_called()
        va.assert_not_called()

    def test_semillas_ni_de_brazos_ni_del_pool(self):
        HR.comprobar_semillas((*HR.SEMILLAS_CURVA, HB.SEMILLA))
        self.assertEqual(HR.SEMILLAS_CURVA, tuple(range(20261204, 20261209)))
        self.assertEqual(HB.SEMILLAS_PRUEBA, (20261204, 20261205, 20261206))
        for s in (PL.SEMILLAS_BRAZO[0], PL.SEMILLAS_POOL[1], PL.SEMILLAS_NUEVAS[0]):
            with self.assertRaises(ValueError):
                HR.comprobar_semillas((20261204, s))

    def test_la_corrida_mensual_no_importa_optuna(self):
        importa = re.compile(r"^\s*(import|from)\s+optuna\b", re.M)
        fuentes = list((RAIZ / "pipeline_competencia02").rglob("*.py")) + list((RAIZ / "entrenamiento").rglob("*.py"))
        self.assertTrue(fuentes)
        self.assertEqual([f.name for f in fuentes if importa.search(f.read_text(encoding="utf-8"))], [])


def pliegues_sinteticos():
    """Dos pliegues de búsqueda chicos, con la receta de ESTRATEGIA."""
    out = {}
    for i, d in enumerate(PL.BUSQUEDA):
        X, clase, _, _ = sintetico(3000, 10 + i)
        Xv, _, b2v, cliv = sintetico(1000, 20 + i)
        out[d] = HB.pliegue(X, clase, ESTRATEGIA, NOMBRES, (Xv, b2v, cliv))
    return out


class TestBusqueda(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pliegues = pliegues_sinteticos()
        cls.base = {**ESTRATEGIA["params"], "learning_rate": 0.05, "num_leaves": 63, "min_data_in_leaf": 200,
                    "feature_fraction": 0.5}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.archivo = Path(self.tmp.name) / "estudio.db"
        parche = mock.patch.object(HB, "rondas_de", lambda lr: 200)   # pruebas rápidas: 200 rondas, curva cada 100
        parche.start()
        self.addCleanup(parche.stop)
        self.addCleanup(self.tmp.cleanup)

    def buscar(self, **kw):
        return HB.buscar(self.archivo, self.pliegues, self.base, 1, **kw)

    def test_rondas_y_muestra(self):
        mock.patch.stopall()   # la cuenta de verdad, no la de las pruebas rápidas
        self.assertEqual([HB.rondas_de(lr) for lr in (0.05, 0.02, 0.10, 0.042, 0.03)], [1200, 3000, 600, 1400, 2000])
        a, b = HB.muestra(1000), HB.muestra(1000)
        self.assertTrue(np.array_equal(a, b))
        self.assertEqual((len(a), len(set(a))), (100, 100))
        self.assertTrue(np.all(np.diff(a) > 0))
        self.assertFalse(np.array_equal(a, HB.muestra(1000, semilla=1)))

    def test_escala_de_min_data_in_leaf(self):
        _, clase, _, _ = sintetico(3000, 10)
        n_receta = int((clase > 0).sum()) + round(0.5 * int((clase == 0).sum()))
        self.assertEqual(HB.filas_de_la_receta(clase, ESTRATEGIA), n_receta)
        self.assertAlmostEqual(self.pliegues[201906]["escala"], 300 / n_receta)
        self.assertEqual(HB.filas_de_la_receta(clase, {"params": {}}), 3000)

    def test_la_primera_es_la_referencia_y_todas_con_las_mismas_filas(self):
        e = self.buscar(max_pruebas=3)
        hechas = HB.terminadas(e)
        self.assertEqual(len(hechas), 3)
        self.assertEqual(hechas[0].user_attrs["inicial"], HR.REFERENCIA)
        self.assertEqual(hechas[0].params, {k: self.base[k] for k in HB.ESPACIO})
        self.assertEqual(hechas[1].params, HB.ABREGU)
        self.assertEqual(len({json.dumps(t.user_attrs["muestra"]) for t in hechas}), 1)   # mismas filas
        for t in hechas:
            self.assertEqual(t.value, sum(t.user_attrs["por_pliegue"].values()))

    def test_cortado_y_relanzado_sigue_sin_repetir(self):
        e = self.buscar(max_pruebas=2)
        antes = {t.number: t.value for t in HB.terminadas(e)}
        e.ask()   # una prueba que quedó a mitad (la VM se cortó)
        e = self.buscar(max_pruebas=3)
        hechas = HB.terminadas(e)
        self.assertEqual(len(hechas), 3)
        self.assertEqual({t.number: t.value for t in hechas[:2]}, antes)   # las dos primeras conservan su valor
        self.assertEqual([t.state.name for t in e.trials].count("FAIL"), 1)   # la cortada, marcada fallida
        self.assertEqual(len(self.buscar(max_pruebas=3).trials), len(e.trials))   # con el tope cumplido no corre nada
        e = self.buscar(max_pruebas=4)   # la que sortea al relanzar no es una de las anteriores
        params = [json.dumps(t.params, sort_keys=True) for t in HB.terminadas(e)]
        self.assertEqual(len(params), len(set(params)))

    def test_tope_de_tiempo_cero_no_empieza_ninguna(self):
        e = self.buscar(max_segundos=0)
        self.assertEqual(HB.terminadas(e), [])
        self.assertEqual({t.state.name for t in e.trials}, {"WAITING"})   # las dos iniciales, encoladas
        r = HB.resumen(e, self.archivo, 60, 0, {})
        self.assertEqual((r["terminadas"], r["elegida"], r["motivo_del_final"]), (0, None, "tope de tiempo"))

    def test_tope_de_tiempo_cuenta_los_segundos_de_antes(self):
        e = self.buscar(max_pruebas=1)
        usados = HB.terminadas(e)[0].user_attrs["segundos"]
        e = self.buscar(max_pruebas=60, max_segundos=usados)   # el tope ya se gastó en la sesión anterior
        self.assertEqual(len(HB.terminadas(e)), 1)

    def test_copia_despues_de_cada_prueba(self):
        copias = []
        self.buscar(max_pruebas=2, al_terminar=copias.append)
        self.assertEqual(copias, [self.archivo, self.archivo])

    def test_resumen_con_todas_las_pruebas(self):
        e = self.buscar(max_pruebas=2)
        r = HB.resumen(e, self.archivo, 2, 3600, {"201906": {"filas": 300}})
        self.assertEqual((r["terminadas"], r["motivo_del_final"], len(r["pruebas"])), (2, "tope de pruebas", 2))
        self.assertEqual(r["estudio"]["sha256"], K.sha256(self.archivo))
        self.assertEqual(r["pruebas"][0]["inicial"], HR.REFERENCIA)


def prueba(numero, valor, inicial=None, estado="COMPLETE"):
    return {"numero": numero, "estado": estado, "valor": valor, "inicial": inicial, "rondas": 1200, "k": 900,
            "params": {"learning_rate": 0.05 + numero / 1000, "num_leaves": 30, "min_data_in_leaf": 100,
                       "feature_fraction": 0.4}}


class TestElegirPrueba(unittest.TestCase):
    def test_gana_una_prueba(self):
        e = HB.elegir([prueba(0, 10.0, HR.REFERENCIA), prueba(1, 9.0, "Abregú"), prueba(2, 12.0),
                       prueba(3, 99.0, estado="FAIL")])
        self.assertEqual((e["numero"], e["rondas"]), (2, 1200))
        self.assertAlmostEqual(e["params"]["learning_rate"], 0.052)

    def test_gana_la_referencia_no_hay_brazo(self):
        self.assertIsNone(HB.elegir([prueba(0, 10.0, HR.REFERENCIA), prueba(1, 9.0, "Abregú"), prueba(2, 9.5)]))

    def test_empate_la_de_numero_menor(self):
        self.assertEqual(HB.elegir([prueba(0, 1.0, HR.REFERENCIA), prueba(4, 12.0), prueba(2, 12.0)])["numero"], 2)
        self.assertIsNone(HB.elegir([prueba(0, 12.0, HR.REFERENCIA), prueba(2, 12.0)]))

    def test_sin_pruebas_terminadas(self):
        with self.assertRaises(ValueError):
            HB.elegir([prueba(0, 1.0, estado="FAIL")])


NULO_H01 = {**NULO, "sigma_confirmacion": 3.0}   # σ_suma 4, σ_d 2, σ_fuera 3


class TestCondicion3(unittest.TestCase):
    def test_pasa_las_tres(self):
        r = PL.regla(brazo(1, 1, 4, 3), NULO_H01, de_busqueda=True)   # S = 9 > 8; fuera = 7 > 6
        self.assertTrue(r["mejora"] and r["3_confirmacion_mayor_que_k_sigma"])
        self.assertEqual((r["suma_confirmacion"], r["intervalo_confirmacion"]), (7.0, [1.0, 13.0]))
        self.assertEqual(r["usados_en_la_busqueda"], [201906, 201907])
        self.assertIn("sesgados", r["advertencia"])

    def test_pasa_1_y_2_y_falla_la_3(self):
        r = PL.regla(brazo(5, 5, 3, 3), NULO_H01, de_busqueda=True)   # S = 16 > 8; fuera = 6, no supera 6
        self.assertTrue(r["1_suma_mayor_que_k_sigma"] and r["2_ningun_pliegue_pierde_mas_que_k_sigma"])
        self.assertFalse(r["3_confirmacion_mayor_que_k_sigma"])
        self.assertFalse(r["mejora"])

    def test_un_brazo_comun_da_lo_de_antes(self):
        for dif in ((1, 1, 4, 3), (5, 5, 3, 3), (10, 10, 10, -5)):
            self.assertEqual(PL.regla(brazo(*dif), NULO_H01), PL.regla(brazo(*dif), NULO))

    def test_sin_sigma_de_confirmacion(self):
        with self.assertRaises(ValueError):
            PL.regla(brazo(1, 1, 4, 3), NULO, de_busqueda=True)

    def test_sigma_fuera_del_mismo_sorteo(self):
        from pruebas.test_pliegues import referencia_sintetica
        P_, meta = referencia_sintetica()
        todo = PL.ruido_nulo(P_, meta, sorteos=40)
        solo = PL.ruido_nulo({d: P_[d] for d in PL.CONFIRMACION}, {d: meta[d] for d in PL.CONFIRMACION}, sorteos=40)
        self.assertAlmostEqual(todo["sigma_confirmacion"], solo["sigma_suma"], places=6)
        self.assertNotIn("sigma_confirmacion", PL.ruido_nulo({d: P_[d] for d in PL.BUSQUEDA},
                                                             {d: meta[d] for d in PL.BUSQUEDA}, sorteos=5))


def manifiesto(origen=None, meses=(201906, 201907)):
    b = {"objetivo": "binary", "modelos": []}
    if origen:
        b["hiperparametros_de"] = {"origen": origen, "meses_de_busqueda": list(meses)}
    return {"estrategias": [b]}


class TestDeBusquedaEnLaMedicion(unittest.TestCase):
    def test_brazo_sin_declarar_es_error(self):
        for origen in ("búsqueda", "curva de rondas"):
            with self.assertRaisesRegex(SystemExit, "DE_BUSQUEDA"):
                R.declarado_de_busqueda("cf01_otro", manifiesto(origen))
        with self.assertRaisesRegex(SystemExit, "DE_BUSQUEDA"):   # declarado, pero con otros meses
            R.declarado_de_busqueda("cf01_m25_hb", manifiesto("búsqueda", (201906, 201908)))

    def test_declarados_y_comunes_pasan(self):
        R.declarado_de_busqueda("cf01_m25_hr", manifiesto("curva de rondas"))
        R.declarado_de_busqueda("cf01_m25_hb", manifiesto("búsqueda"))
        R.declarado_de_busqueda("cf01_m25_p05", manifiesto())
        R.declarado_de_busqueda("cf01_m25_p05", manifiesto("sin búsqueda"))
        self.assertEqual(set(R.DE_BUSQUEDA), {"cf01_m25_hr", "cf01_m25_hb"})

    def test_lectura_de_un_brazo_de_busqueda(self):
        out = R.lectura("cf01_m25_hr", brazo(1, 1, 4, 3), NULO_H01, brazo(0, 0, 0, 0), True)
        self.assertTrue(out["mejora"] and out["adoptable"] and out["elegible"])
        self.assertEqual(out["de_busqueda"]["pliegues_de_busqueda"], [201906, 201907])
        out = R.lectura("cf01_m25_hb", brazo(5, 5, 3, 3), NULO_H01, brazo(0, 0, 0, 0), True)
        self.assertFalse(out["adoptable"])
        self.assertNotIn("suma_confirmacion", R.lectura("cf01_m25_p05", brazo(5, 5, 3, 3), NULO_H01, None, True))


class TestBrazosDelCatalogo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.res = {k: self.tmp / v.name for k, v in K.RESULTADOS_H01.items()}
        self.escribir("largas", {"hay_brazo": True, "k_elegido": 1000, "grilla": list(HR.GRILLA_LARGA)})
        params = {"learning_rate": 0.03, "num_leaves": 40, "min_data_in_leaf": 500, "feature_fraction": 0.35}
        self.escribir("estudio", {"elegida": {"numero": 17, "params": params, "rondas": 2000}})
        self.escribir("elegida", {"hay_brazo": True, "prueba": 17, "k_elegido": 1500})

    def escribir(self, clave, contenido):
        self.res[clave].write_text(json.dumps(contenido), encoding="utf-8")

    def derivar(self, nombre):
        spec = {**K.CATALOGOS[nombre], "archivo": self.tmp / f"estrategias_{nombre}.json"}
        with mock.patch.dict(K.CATALOGOS, {nombre: spec}), mock.patch.dict(K.RESULTADOS_H01, self.res):
            return K.derivar(nombre)

    def partes(self, cat):
        return [next(e for e in cat["estrategias"] if e["objetivo"] == o) for o in ("binary", "multiclass")]

    def test_hr_cambia_solo_las_rondas(self):
        base_b, base_m = self.partes(K.cargar(K.archivo("cf01_m25")))
        b, m = self.partes(self.derivar("cf01_m25_hr"))
        self.assertEqual((b["rondas"], b["params"]), (1000, base_b["params"]))
        self.assertEqual(b["muestreo_continua"], base_b["muestreo_continua"])
        self.assertEqual([x["semilla"] for x in b["modelos"]], R.de(PL.SEMILLAS_NUEVAS))
        h = b["hiperparametros_de"]
        self.assertEqual((h["origen"], h["meses_de_busqueda"]), ("curva de rondas", [201906, 201907]))
        self.assertEqual(h["resultados"][0]["sha256"], K.sha256(self.res["largas"]))
        self.assertEqual(m["hiperparametros_de"], {"origen": "sin búsqueda"})
        self.assertEqual({k: v for k, v in m.items() if k != "hiperparametros_de"}, base_m)   # mismos modelos
        K.validar(self.derivar("cf01_m25_hr"))

    def test_hb_cambia_los_cuatro_y_las_rondas(self):
        base_b, _ = self.partes(K.cargar(K.archivo("cf01_m25")))
        b, _ = self.partes(self.derivar("cf01_m25_hb"))
        self.assertEqual(b["rondas"], 1500)
        self.assertEqual(b["params"], {**base_b["params"], "learning_rate": 0.03, "num_leaves": 40,
                                       "min_data_in_leaf": 500, "feature_fraction": 0.35})
        self.assertEqual((b["hiperparametros_de"]["origen"], b["hiperparametros_de"]["prueba"]), ("búsqueda", 17))

    def test_sin_brazo_no_se_deriva(self):
        self.escribir("largas", {"hay_brazo": False, "k_elegido": 300, "grilla": list(HR.GRILLA_LARGA)})
        with self.assertRaisesRegex(ValueError, "no hay brazo H1"):
            self.derivar("cf01_m25_hr")
        self.escribir("estudio", {"elegida": None})
        with self.assertRaisesRegex(ValueError, "no hay brazo H2"):
            self.derivar("cf01_m25_hb")

    def test_rondas_de_otra_prueba(self):
        self.escribir("elegida", {"hay_brazo": True, "prueba": 3, "k_elegido": 1500})
        with self.assertRaisesRegex(ValueError, "prueba 3"):
            self.derivar("cf01_m25_hb")

    def test_la_fabrica_lo_copia_al_manifiesto(self):
        from pruebas.test_fabrica import catalogo
        cat = catalogo()
        cat["estrategias"][0]["hiperparametros_de"] = {"origen": "búsqueda", "prueba": 17}
        p = F.plan(cat)
        with tempfile.TemporaryDirectory() as d:
            X, clase, _, _ = sintetico(400)
            hechos = F.entrenar(p, X, clase, NOMBRES, Path(d), hilos=1)
        with mock.patch.object(K, "archivo", lambda n=None: RAIZ / "catalogo" / "x.json"):
            man = F.manifiesto(cat, hechos, "x")
        self.assertEqual(man["estrategias"][0]["hiperparametros_de"], {"origen": "búsqueda", "prueba": 17})
        self.assertNotIn("hiperparametros_de", man["estrategias"][1])   # sin el campo: como siempre


class TestProtocoloYDocumentacion(unittest.TestCase):
    def test_el_protocolo_coincide_con_el_codigo(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("verificar_h01", RAIZ / "scripts" / "verificar_h01.py")
        V = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(V)
        with mock.patch("builtins.print"):
            self.assertEqual(V.main(), 0)
            with mock.patch.object(HB, "MAX_PRUEBAS", 61):   # un tope cambiado en el código ya no coincide
                self.assertEqual(V.main(), 1)
            with mock.patch.dict(HB.ABREGU, {"num_leaves": 37}):   # ni una celda de la tabla del espacio
                self.assertEqual(V.main(), 1)

    def test_lo_que_nombra_docs_fabrica_existe(self):
        texto = (RAIZ / "docs" / "fabrica.md").read_text(encoding="utf-8")
        sec = texto[texto.index("## Búsqueda de hiperparámetros"):texto.index("## Costo de reentrenar")]
        for modulo, nombres in ((HR, ("curva", "elegir_k", "entrenar")), (PL, ("comprobar_busqueda",)),
                                (HB, ("muestra", "rondas_de", "filas_de_la_receta", "buscar", "elegir")),
                                (K, ("hiperparametros_h01", "derivar")), (R, ("DE_BUSQUEDA",)),
                                (F, ("dataset_binado", "filas_y_pesos", "parametros"))):
            for n in nombres:
                self.assertTrue(hasattr(modulo, n), n)
                self.assertRegex(sec, rf"[`.]{n}\b", n)   # `n…` o módulo.n
        for campo in ("origen", "meses_de_busqueda", "prueba", "resultados", "resumen"):
            self.assertIn(f"`{campo}`", sec)


from pruebas.test_r02 import TestComandosDeLaVM as _VM   # noqa: E402 (python, gcloud y nproc falsos)


@unittest.skipIf(os.name == "nt" or shutil.which("bash") is None, "necesita bash")
class TestComandosDeH01(unittest.TestCase):
    """scripts/h01_vm.sh con los comandos falsos de test_r02: qué llama cada acción."""
    FALSO_PYTHON = _VM.FALSO_PYTHON
    setUp = _VM.setUp
    correr = _VM.correr

    def h01(self, *args, **entorno):
        return self.correr("h01_vm.sh", *args, DMEYF_H01=str(self.dir / "h01"), **entorno)

    def test_sintaxis(self):
        self.assertEqual(subprocess.run(["bash", "-n", str(RAIZ / "scripts" / "h01_vm.sh")]).returncode, 0)

    def test_etapa_1_baja_solo_los_pliegues_de_busqueda(self):
        r = self.h01("rondas-existentes")
        self.assertEqual([l for l in r if "rsync" in l], [
            f"gcloud storage rsync --recursive gs://b/r02/pliegues/{d}/cf01_m25/ /pl/{d}/cf01_m25" for d in PL.BUSQUEDA])
        self.assertIn("python -m experimentos.h01_rondas existentes --modelos /pl --hilos 8", r)
        self.assertEqual(r[-1], "gcloud storage cp resultados/h01_rondas_existentes.json "
                                "gs://b/h01/h01_rondas_existentes.json")
        segunda = self.h01("sigma-fuera")   # misma VM: no vuelve a preparar los datos
        self.assertFalse([l for l in segunda if "tc04_target_201907" in l or "tc01_target_2019" in l])
        self.assertIn("python -m experimentos.r01_pliegues --modelos /pl --hilos 8 --referencia cf01_m25 --salida "
                      "resultados/h01_nulo.json --experimento h01_nulo --protocolo PLAN_PRUEBAS.md § 41", segunda)

    def test_busqueda_y_rondas(self):
        self.assertIn("python -m experimentos.h01_rondas largas --hilos 8", self.h01("rondas-largas"))
        r = self.h01("buscar")
        self.assertIn(f"python -m experimentos.h01_busqueda --estudio {self.dir / 'h01'}/h01_estudio.db --copiar-a "
                      "gs://b/h01/h01_estudio.db --hilos 8", r)
        self.assertEqual(r[0], "gcloud storage ls gs://b/h01/h01_estudio.db")   # retoma el del bucket si hay uno

    def test_confirmacion_con_la_referencia_y_la_fila_0b_de_r02(self):
        r = [l for l in self.h01("evaluar", "cf01_m25_hr", "cf01_m25_hb") if "tiene_publicados" not in l]
        self.assertEqual(r[:8], [f"gcloud storage rsync --recursive gs://b/r02/pliegues/{d}/{c}/ /pl/{d}/{c}"
                                 for d in PL.CUATRO_PLIEGUES for c in ("cf01_m25", "cf01_m25_s2")])
        self.assertEqual(r[8:16], [f"gcloud storage rsync --recursive gs://b/h01/pliegues/{d}/{c}/ /pl/{d}/{c}"
                                   for d in PL.CUATRO_PLIEGUES for c in ("cf01_m25_hr", "cf01_m25_hb")])
        self.assertEqual(r[16:], [
            "python -m experimentos.r01_pliegues --modelos /pl --hilos 8 --referencia cf01_m25 --brazos cf01_m25_hr "
            "cf01_m25_hb --nulo-brazos cf01_m25_s2 --descriptivos --salida resultados/h01_busqueda.json "
            "--experimento h01_busqueda --protocolo PLAN_PRUEBAS.md § 41",
            "gcloud storage cp resultados/h01_busqueda.json gs://b/h01/h01_busqueda.json"])
        brazos = self.h01("brazos", "cf01_m25_hr")
        self.assertEqual([l for l in brazos if l.startswith("gcloud")],
                         [f"gcloud storage rsync --recursive /pl/{d}/cf01_m25_hr gs://b/h01/pliegues/{d}/cf01_m25_hr/"
                          for d in PL.CUATRO_PLIEGUES])


if __name__ == "__main__":
    unittest.main()
