"""Reporte HTML de seguimiento (el único reporte guardado), lectura de ejecuciones anteriores a la integración (con el
detector cero_anomalo de E06) y nuevas (etapa calidad, tratamiento del catálogo), E06 fuera del circuito y puntos de la
curva de ganancia.

python -m unittest discover -s pruebas -t . -v
"""
import json
import re
import tempfile
import unittest
from pathlib import Path

import numpy as np

from pipeline_competencia02 import estado_mes as EM
from pipeline_competencia02 import incidentes as I
from pipeline_competencia02 import mensual
from pipeline_competencia02 import reporte_html as H
from pipeline_competencia02 import retrospectiva as R
from pipeline_competencia02 import tratamiento as T


def escribir(p: Path, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def estrategia(rol, id_, envios, score_corto=None):
    score_corto = score_corto or ("P(BAJA+1∪BAJA+2)" if rol == "recomendacion_provisional" else "P(BAJA+2)")
    return {"id": id_, "rol": rol, "fraccion": 0.0235, "envios": envios, "probabilidad_minima_enviada": 0.07,
            "semillas": [1, 2], "modelos_sha256": ["a" * 64, "b" * 64], "score_corto": score_corto,
            "distribucion": {"media": 0.01, "mayor_0_5": 3, "exactamente_0": 0, "exactamente_1": 0,
                             "cuantiles": {"0.5": 0.001, "0.9": 0.01, "0.99": 0.2}}}


def ejecucion_falsa(raiz: Path):
    """Ejecución con el formato anterior a la integración (detector cero_anomalo de E06, sin etapa calidad)."""
    escribir(raiz / "entorno.json", {"nombre": "prueba", "catalogo": {"nombre": "ce02_b20m10", "sha256": "c" * 64},
                                     "esquema_crudo": [["numero_de_cliente", "BIGINT"], ["foto_mes", "BIGINT"], ["x", "BIGINT"]]})
    for mes, calidad in ((202001, "sin_alertas"), (202002, "con_alertas")):
        rep = {"mes": mes, "estado_calidad": calidad, "validacion": {"clientes": 1000, "historia_meses": [201901, 201912]},
               "features": {"clientes_sin_historia": 10, "con_lag1": 990, "con_lag2": 980},
               "verificacion_features": {"lags": {"clientes_con_algun_lag_distinto_del_calendario": 2}},
               "faltantes": {"celdas": 50, "columnas_con_faltantes": 1,
                             "ceros": {"celdas": 300, "celdas_observadas": 1000}},
               "categorias_columnas": {"observados_en_cero": ["x"]} if calidad == "con_alertas" else {},
               "deteccion_cero_anomalo": {"detectadas": [{"columna": "x", "esperados_no_cero": 500.0, "mes_referencia": 202001}]}
               if calidad == "con_alertas" else {"detectadas": []},
               "incidentes": [{"regla": "cero_anomalo", "variables": ["x"]}, {"regla": "observados_en_cero", "variables": ["x"]}]
               if calidad == "con_alertas" else [],
               "tiempos": {"validacion_s": 10, "features_s": 20, "inferencia_b_s": 100, "inferencia_m_s": 150},
               "coincidencia": {"jaccard": 0.7, "interseccion": 20, "solo_recomendacion": 3, "solo_alternativa": 5,
                                "correlacion_de_rangos": 0.97},
               "catalogo": {"sha256": "c" * 64}, "politica_incidentes": {"version": 3},
               "metricas_con_target": {"estado": "pendiente", "requiere_listas_de": "t+1 y t+2"},
               "estrategias": [estrategia("recomendacion_provisional", "b", 24), estrategia("alternativa", "m", 28)]}
        escribir(raiz / "diagnosticos" / str(mes) / "reporte.json", rep)
        escribir(raiz / "registro" / "meses" / f"{mes}.json", {"mes": mes, "estado": "completado", "intentos": [{}],
                                                                "total_desde_entrada_s": 470.0 if mes == 202002 else 300.0})
    curva = {"envios": [1, 24, 50], "ganancia": [1_072_500, 3_000_000, -500_000]}
    escribir(raiz / "registro" / "retrospectiva" / "202001.json", {
        "disponibilidad": {"estado": "completa", "falta": []}, "clases": {"BAJA+2": 9},
        "estrategias": [{"rol": "recomendacion_provisional", "id": "b", "envios": 24, "baja2_enviados": 3,
                         "ganancia": 2_640_000, "auc_baja2": 0.93, "ganancia_maxima_ex_post": 3_000_000,
                         "envios_ganancia_maxima_ex_post": 24, "curva": curva},
                        {"rol": "alternativa", "id": "m", "envios": 28, "baja2_enviados": 3, "ganancia": 2_530_000,
                         "auc_baja2": 0.92, "ganancia_maxima_ex_post": 3_000_000, "envios_ganancia_maxima_ex_post": 24,
                         "curva": curva}]})
    escribir(raiz / "registro" / "retrospectiva" / "202002.json", {"disponibilidad": {"estado": "pendiente",
                                                                                      "falta": ["202003", "202004"]}})


class TestSignificadoDelScore(unittest.TestCase):
    """peso-de-baja1, tarea 3.1: el significado del score sale del catálogo de cada mes."""
    PESO = "puntaje (BAJA+1 a peso 0.3)"

    def datos(self, scores):
        """Una ejecución falsa cuyos meses 202001 y 202002 usan los score_corto de `scores` en la recomendación."""
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            ejecucion_falsa(raiz)
            for mes, s in zip((202001, 202002), scores):
                p = raiz / "diagnosticos" / str(mes) / "reporte.json"
                rep = json.loads(p.read_text(encoding="utf-8"))
                rep["estrategias"][0] = {**estrategia("recomendacion_provisional", "b", 24, s), "score": "largo " + s}
                escribir(p, rep)
            return H.datos(raiz)

    def test_catalogo_de_la_clase_dice_lo_de_siempre(self):
        d = self.datos(["P(BAJA+1∪BAJA+2)", "P(BAJA+1∪BAJA+2)"])
        rec = d["catalogo"]["estrategias"][0]
        self.assertEqual(rec["score"], "P(BAJA+1 ∪ BAJA+2)")
        self.assertEqual(d["catalogo"]["cambios_score"], [])

    def test_catalogo_con_pesos_dice_el_texto_del_catalogo(self):
        d = self.datos([self.PESO, self.PESO])
        rec = d["catalogo"]["estrategias"][0]
        self.assertEqual(rec["score"], self.PESO)
        self.assertEqual(rec["score_largo"], "largo " + self.PESO)
        self.assertEqual(d["meses"][1]["estr"]["recomendacion_provisional"]["score"], self.PESO)

    def test_cambio_entre_meses(self):
        d = self.datos(["P(BAJA+1∪BAJA+2)", self.PESO])
        self.assertEqual(d["catalogo"]["cambios_score"], [{"mes": 202002, "rol": "recomendacion_provisional",
                                                           "antes": "P(BAJA+1∪BAJA+2)", "despues": self.PESO}])

    def test_score_corto_del_catalogo(self):
        from pipeline_competencia02 import catalogo as K
        cf01 = K.cargar(K.archivo("cf01"))
        self.assertEqual([K.score_corto(e) for e in cf01["estrategias"]], ["P(BAJA+1∪BAJA+2)", "P(BAJA+2)"])
        p03 = K.cargar(K.archivo("cf01_p03"))
        self.assertEqual([K.score_corto(e) for e in p03["estrategias"]], [self.PESO, "P(BAJA+2)"])


class TestReporteHTML(unittest.TestCase):
    """El generador (datos + HTML); la lógica y el dibujo del tablero se prueban en test_reporte_tablero.py (test_tablero.py es el tablero en vivo)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ejecucion_falsa(raiz)
        cls.d = H.datos(raiz)
        cls.p = H.generar(raiz)
        cls.html = cls.p.read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_meses_y_ubicacion(self):
        self.assertEqual(self.p.name, "reporte_seguimiento.html")
        self.assertIn('data-meses="202001,202002"', self.html)

    def test_autocontenido_sin_red(self):
        self.assertIsNone(re.search(r'(src|href)\s*=\s*"(https?:)?//', self.html))
        self.assertIsNone(re.search(r"<script[^>]*\ssrc=", self.html))
        self.assertNotIn("<link", self.html)
        self.assertNotIn("@import", self.html)
        self.assertNotIn("fetch(", self.html)

    def test_copia_sin_conexiones(self):
        """La misma página que el tablero en vivo, sin vivo.js: no abre eventos ni pide nada a /api/, y ofrece el
        enlace al tablero en vivo (un enlace, no un recurso que se cargue)."""
        self.assertNotIn("EventSource", self.html)
        self.assertNotIn("/api/", self.html)
        self.assertIn('data-tablero="https://', self.html)
        self.assertIn("copia del ", self.html)

    def test_datos_incrustados_son_los_generados(self):
        js = re.search(r'<script id="datos" type="application/json">(.*?)</script>', self.html, re.S).group(1)
        self.assertEqual(json.loads(js.replace("<\\/", "</"))["meses"], json.loads(json.dumps(self.d["meses"])))

    def test_limites_importes_y_scores(self):
        self.assertEqual((self.d["limites"]["limite_s"], self.d["limites"]["margen_s"]), (900, 600))
        self.assertEqual((self.d["importes"]["premio"], self.d["importes"]["costo"]), (1_100_000, 27_500))
        self.assertIn("pendiente", self.d["importes"]["estado_c02"])
        sc = {e["rol"]: e["score"] for e in self.d["catalogo"]["estrategias"]}
        self.assertEqual(sc, {"recomendacion_provisional": "P(BAJA+1 ∪ BAJA+2)", "alternativa": "P(BAJA+2)"})

    def test_el_margen_dibujado_es_el_del_aviso(self):
        """El lazo entre las dos fuentes del techo (design de techo-de-600-segundos, decisión 1): la política decide
        el aviso de la corrida; tablero/pagina.py, lo que dibujan el reporte y el tablero en vivo."""
        from pipeline_competencia02.tablero import pagina
        self.assertEqual(I.Politica().umbrales["margen_tiempo_s"], pagina.MARGEN_S)

    def test_pendiente_no_es_cero(self):
        m1, m2 = self.d["meses"]
        self.assertEqual(m1["target"]["estado"], "completa")
        self.assertEqual(m1["estr"]["recomendacion_provisional"]["retro"]["ganancia"], 2_640_000)
        self.assertEqual(m2["target"], {"estado": "pendiente", "falta": [202003, 202004]})
        self.assertIsNone(m2["estr"]["recomendacion_provisional"]["retro"])

    def test_alertas_y_tiempos(self):
        m2 = self.d["meses"][1]
        self.assertEqual({a["regla"] for a in m2["alertas"]}, {"cero_anomalo", "observados_en_cero"})
        self.assertEqual(m2["deteccion"]["detectadas"][0]["columna"], "x")
        self.assertEqual(m2["total_s"], 470.0)
        self.assertAlmostEqual(sum(v or 0 for v in m2["etapas"].values()), 470.0, places=1)


def ejecucion_nueva(raiz: Path):
    """Ejecución con la arquitectura por etapas: catálogo con tratamiento, etapa calidad, memoria de Linux (picos en 0)
    y el último mes todavía «publicado» (la etapa agregados_y_reporte lo incluye antes de pasar a completado)."""
    escribir(raiz / "entorno.json", {"nombre": "nueva", "catalogo": {"nombre": "cf01", "sha256": "f" * 64,
                                                                     "tratamiento": "ultimo_valor"},
                                     "esquema_crudo": [["numero_de_cliente", "BIGINT"], ["foto_mes", "BIGINT"], ["x", "BIGINT"]]})
    for mes, estado in ((202005, "completado"), (202006, "publicado")):
        rotas = ["x"] if mes == 202006 else []
        rep = {"mes": mes, "estado_calidad": "con_alertas" if rotas else "sin_alertas",
               "validacion": {"clientes": 1000, "historia_meses": [201901]}, "features": {"clientes_sin_historia": 10},
               "faltantes": {"celdas": 0, "por_columna": {},
                             "ceros": {"celdas": 0, "celdas_observadas": 1000, "por_columna": {}}},
               "calidad": {"politica_version": 6, "tratamiento": "ultimo_valor", "rotas": rotas,
                           "cambio_de_regimen": [], "degradado": False},
               "incidentes": [{"regla": "variable_rota", "variables": rotas, "detalle": {"tratamiento": "ultimo_valor"}}]
               if rotas else [],
               "tiempos": {"recepcion_s": 0.2, "validacion_s": 4.5, "perfil_s": 0.9, "calidad_s": 13.0,
                           "features_s": 12.0, "inferencia_b_s": 16.0, "inferencia_m_s": 57.0, "publicacion_s": 0.5,
                           "total_hasta_publicacion_s": 110.0},
               "memoria": {"rss_mb": 600.0, "pico_working_set_mb": 0.0, "pico_commit_privado_mb": 0.0},
               "versiones": {"python": "3.12.13"}, "coincidencia": {"jaccard": 0.73},
               "catalogo": {"sha256": "f" * 64}, "politica_incidentes": {"version": 6},
               "metricas_con_target": {"estado": "pendiente", "requiere_listas_de": "t+1 y t+2"},
               "estrategias": [estrategia("recomendacion_provisional", "b", 24), estrategia("alternativa", "m", 28)]}
        escribir(raiz / "diagnosticos" / str(mes) / "reporte.json", rep)
        escribir(raiz / "registro" / "meses" / f"{mes}.json", {"mes": mes, "estado": estado, "intentos": [{}]})


class TestEjecucionNueva(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        ejecucion_nueva(self.raiz)

    def tearDown(self):
        self.tmp.cleanup()

    def test_tratamiento_y_variables_rotas(self):
        d = H.datos(self.raiz, incluir=202006)
        self.assertEqual((d["catalogo"]["nombre"], d["catalogo"]["tratamiento"]), ("cf01", "ultimo_valor"))
        m = d["meses"][-1]
        self.assertEqual(m["tratamiento"], {"metodo": "ultimo_valor", "rotas": ["x"], "regimen": [], "degradado": False})
        self.assertEqual([a["regla"] for a in m["alertas"]], ["variable_rota"])
        self.assertIsNone(m["deteccion"])   # sin detector de E06 en el circuito

    def test_publicado_solo_si_se_pide(self):
        self.assertEqual([m["mes"] for m in H.datos(self.raiz)["meses"]], [202005])
        self.assertEqual([m["mes"] for m in H.datos(self.raiz, incluir=202006)["meses"]], [202005, 202006])
        self.assertIn('data-meses="202005,202006"', H.generar(self.raiz, incluir=202006).read_text(encoding="utf-8"))

    def test_etapa_calidad_y_memoria_de_linux(self):
        m = H.datos(self.raiz)["meses"][0]
        self.assertEqual(m["etapas"]["calidad"], 13.0)
        self.assertIsNone(m["memoria"]["pico_working_set_mb"])   # 0 en Linux: no disponible, no 0 MB
        self.assertEqual(m["memoria"]["rss_mb"], 600.0)

    def test_catalogo_por_ruta_sin_la_ruta_de_la_maquina(self):
        self.assertEqual(H.nombre_catalogo(r"C:\Users\alguien\modelos\estrategias_cf01.json"), "cf01")
        self.assertEqual(H.nombre_catalogo("/srv/datos/pipeline_competencia02/modelos/estrategias_cf01.json"), "cf01")
        self.assertEqual(H.nombre_catalogo("cf01"), "cf01")

    def test_mes_recuperado_sin_tiempo_total(self):
        # el reloj del intento que recupera sólo mide la reconciliación y las etapas posteriores
        self.assertIsNone(H.total_mes({"recuperado": True, "total_desde_entrada_s": 0.4}))
        self.assertEqual(H.total_mes({"total_desde_entrada_s": 150.0}), 150.0)

    def test_falla_del_html_no_corta(self):
        env = type("E", (), {"raiz": self.raiz / "no_existe"})()
        self.assertIsNotNone(EM.generar_html(env)["error"])


class TestE06FueraDelCircuito(unittest.TestCase):
    """E06 queda como antecedente (tratamiento.py, experimentos/e06_columnas_anomalas.py, test_e06_tratamiento.py): el
    circuito mensual detecta con la etapa calidad (calidad.py) y no corre dos detectores."""

    def test_etapas_sin_cero_anomalo(self):
        nombres = [e.nombre for e in mensual.ETAPAS]
        self.assertIn("calidad", nombres)
        self.assertFalse(any("cero_anomalo" in n for n in nombres))

    def test_politica_sin_la_regla_de_e06(self):
        pol = I.Politica()
        self.assertNotIn("cero_anomalo", pol.reglas)
        self.assertEqual(pol.reglas["variable_rota"]["accion"], "advertir")

    def test_detector_de_e06_sigue_disponible(self):
        r = T.detectar({"x": (1000, 0)}, {201908: {"x": (1000, 500)}}, 201909)
        self.assertEqual([d["columna"] for d in r["detectadas"]], ["x"])


class TestPSI(unittest.TestCase):
    """8.1 de tablero-unico: resumen del PSI de un mes para el bloque de deriva."""

    def test_mayor_su_variable_y_las_que_pasan_el_umbral(self):
        r = H.psi_mes({"psi": {"a": 0.05, "b": 0.31, "c": 0.26}, "psi_referencia": [201903, 201904]})
        self.assertEqual(r, {"max": 0.31, "variable": "b", "sobre_umbral": ["b", "c"], "referencia": [201903, 201904]})

    def test_mes_anterior_a_la_etapa_sin_psi(self):
        self.assertIsNone(H.psi_mes({"rotas": []}))
        self.assertIsNone(H.psi_mes(None))


class TestCurva(unittest.TestCase):
    def test_puntos_incluyen_corte_y_maximo(self):
        g = np.cumsum(np.where(np.arange(5000) < 300, 1_072_500, -27_500)).astype(np.int64)
        c = R.puntos_curva(g, [117, 300])
        self.assertIn(117, c["envios"])
        self.assertIn(300, c["envios"])
        self.assertEqual(c["ganancia"][c["envios"].index(300)], int(g[299]))
        self.assertEqual(c["envios"], sorted(c["envios"]))


if __name__ == "__main__":
    unittest.main()
