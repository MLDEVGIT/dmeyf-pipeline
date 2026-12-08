"""Catálogo candidato ce02 y respaldo ce02_b20m10 (docs/PLAN_PRUEBAS.md § 15), contra lo registrado por CE02.

Lee sólo archivos versionados (catalogo/, resultados/). python -m unittest discover -s pruebas -t . -v
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ
from pipeline_competencia02.estrategias import FraccionClientes


def leer(p):
    return json.loads(p.read_text(encoding="utf-8"))


class TestCatalogoCE02(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ce02 = leer(K.archivo("ce02"))
        cls.b20m10 = leer(K.archivo("ce02_b20m10"))
        cls.tc01 = leer(K.archivo("tc01"))
        cls.comp = leer(RAIZ / "resultados" / "ce02_composicion.json")

    def test_cf01_congelado_sigue_disponible(self):
        # 7.7: cf01 (ce02 reentrenado con último valor, cortes vueltos a derivar). Desde activar-cf01-m25 no es el
        # predeterminado (pruebas/test_activar.py) pero se pide por nombre y no cambia
        self.assertIn("cf01", K.CATALOGOS)
        cf01 = leer(K.archivo("cf01"))
        self.assertEqual(cf01["tratamiento"], "ultimo_valor")
        cortes = leer(RAIZ / "resultados" / "cf01_cortes.json")["estrategias"]
        for e in cf01["estrategias"]:
            brazo = "binario" if e["objetivo"] == "binary" else "multiclase_p1"
            self.assertEqual(e["corte"]["fraccion"], cortes[brazo]["corte_recomendado"])
            self.assertTrue(e["corte"]["fuente"].startswith("resultados/cf01_cortes.json"))
            self.assertEqual(len(e["modelos"]), 20)
            self.assertTrue(all(len(m["sha256"]) == 64 for m in e["modelos"]))

    def test_cortes_y_procedimiento(self):
        por_obj = {e["objetivo"]: e for e in self.ce02["estrategias"]}
        b, m = por_obj["binary"], por_obj["multiclass"]
        self.assertEqual((b["rol"], m["rol"]), ("recomendacion_provisional", "alternativa"))
        self.assertEqual(b["corte"]["fraccion"], 0.0235)
        self.assertEqual(b["corte"]["minimax_ensamble_20"], 0.03675)  # el minimax original queda registrado
        self.assertEqual(b["corte"]["minimax_ensamble_5"], 0.04475)
        self.assertIn("mínimo volumen equivalente", b["corte"]["procedimiento"])
        self.assertEqual(m["corte"]["fraccion"], 0.02725)

    def test_semillas_son_el_prefijo_registrado(self):
        semillas = self.comp["semillas"]
        for cat, tam in ((self.ce02, {"binary": 20, "multiclass": 20}), (self.b20m10, {"binary": 20, "multiclass": 10})):
            for e in cat["estrategias"]:
                self.assertEqual([x["semilla"] for x in e["modelos"]], semillas[:tam[e["objetivo"]]])
                self.assertEqual(cat["composicion"]["por_estrategia"][e["id"]]["indices"], list(range(tam[e["objetivo"]])))
                self.assertTrue(all(x["rondas"] == 300 for x in e["modelos"]))
            self.assertEqual(cat["target"]["version"], 2)
            self.assertEqual(cat["features"]["sha256_nombres"], self.tc01["features"]["sha256_nombres"])

    def test_las_5_primeras_son_los_modelos_de_tc01(self):
        for e, et in zip(self.ce02["estrategias"], self.tc01["estrategias"]):
            self.assertEqual(e["objetivo"], et["objetivo"])
            self.assertEqual([x["sha256"] for x in e["modelos"][:5]], [x["sha256"] for x in et["modelos"]])

    def test_respaldo_comparte_el_binario(self):
        b = {e["objetivo"]: e for e in self.b20m10["estrategias"]}
        c = {e["objetivo"]: e for e in self.ce02["estrategias"]}
        sha = lambda e, n=None: [x["sha256"] for x in e["modelos"]][:n]  # noqa: E731
        self.assertEqual(b["binary"]["modelos"], c["binary"]["modelos"])
        self.assertEqual(sha(b["multiclass"]), sha(c["multiclass"], 10))
        self.assertIn("nota_tamano", b["multiclass"]["corte"])


class TestCorteMulticlase10CA02(unittest.TestCase):
    """§ 17: el 2,725 % del multiclase de ce02_b20m10 está respaldado por el ensamble de 10 (semillas 0–9) en 2019."""

    @classmethod
    def setUpClass(cls):
        cls.r = leer(RAIZ / "resultados" / "ca02_corte_multiclase_10.json")
        cls.b20m10 = leer(K.archivo("ce02_b20m10"))

    def test_corte_del_catalogo_es_el_evaluado(self):
        m = next(e for e in self.b20m10["estrategias"] if e["objetivo"] == "multiclass")
        self.assertEqual(m["corte"]["fraccion"], self.r["corte_evaluado"])
        self.assertEqual(self.r["fuente"]["indices"], list(range(10)))

    def test_dentro_del_conjunto_equivalente_de_10(self):
        f = self.r["corte_evaluado"]
        self.assertTrue(self.r["respaldado"])
        self.assertTrue(any(a <= f <= b for a, b in self.r["conjunto_equivalente_10"]["tramos"]))
        self.assertLessEqual(self.r["peor_arrepentimiento"]["corte_evaluado"],
                             self.r["conjunto_equivalente_10"]["umbral_peor_arrepentimiento"])

    def test_reproduce_lo_registrado_por_ce02(self):
        self.assertTrue(all(self.r["consistencia_con_ce02"].values()))


class TestCondicionesMaquina(unittest.TestCase):
    def test_condiciones_registra_lo_necesario(self):
        from pipeline_competencia02.correr_meses import condiciones
        c = condiciones()
        if c.get("disponible") is False:
            self.skipTest("psutil no instalado")
        for k in ("frecuencia_mhz", "carga_cpu_pct", "ram_libre_gb", "enchufada", "plan_energia"):
            self.assertIn(k, c)


class TestSeleccionCA01(unittest.TestCase):
    def test_seleccion_igual_a_la_estrategia_del_pipeline(self):
        from experimentos.ca01_separar_efectos import seleccion
        rng = np.random.default_rng(5)
        cli = rng.permutation(10_000).astype(np.int64)
        score = np.round(rng.random(10_000), 3)  # con empates
        for f in (0.0235, 0.02725, 0.04475):
            np.testing.assert_array_equal(seleccion(score, cli, f), FraccionClientes(f).seleccionar(cli, score))


class TestBrazosI01(unittest.TestCase):
    """imputacion-de-faltantes, tarea 2.4: los brazos de I01 declaran el relleno aprendido con el train y reentrenan
    las dos estrategias en su propia carpeta."""
    EXCLUIDAS = {"tmobile_app", "cmobile_app_trx", "Master_Finiciomora", "Visa_Finiciomora"}

    def test_relleno_y_carpetas(self):
        base = K.cargar(K.archivo("cf01"))
        pred = {c for c, _ in leer(K.PREDICTORES)["predictores"]}
        for nombre, metodo in (("cf01_i1", "ultimo_valor"), ("cf01_i2", "ultimo_valor_mediana")):
            cat = K.cargar(K.archivo(nombre))
            self.assertEqual(cat["tratamiento"], base["tratamiento"])
            self.assertNotIn("limpieza", cat)
            self.assertEqual(cat["deriva_de"]["sha256"], K.sha256(K.archivo("cf01")))
            r = cat["relleno"]
            self.assertEqual(r["metodo"], metodo)
            self.assertEqual(r["meses_train"], [201903, 201904, 201905, 201906])
            self.assertEqual(set(r["excluidas"]), self.EXCLUIDAS)
            self.assertTrue(all(p > 0.95 for p in r["excluidas"].values()))
            self.assertEqual(len(r["variables"]), 148)
            self.assertFalse(set(r["variables"]) & self.EXCLUIDAS)
            self.assertTrue(set(r["variables"]) <= pred)
            if metodo == "ultimo_valor":
                self.assertNotIn("reemplazo", r)
            else:
                self.assertEqual(set(r["reemplazo"]), set(r["variables"]))
            self.assertIn("relleno", cat["features"])
            for e, eb in zip(cat["estrategias"], base["estrategias"]):
                self.assertEqual((e["score"], e["params"], e["rondas"]), (eb["score"], eb["params"], eb["rondas"]))
                self.assertEqual([m["semilla"] for m in e["modelos"]], [m["semilla"] for m in eb["modelos"]])
                self.assertTrue(all(m["archivo"].startswith(f"{e['id']}/") and nombre in e["id"] for m in e["modelos"]))
                self.assertNotIn("pesos_clase", e)

    def test_reemplazo_del_tipo_de_la_columna(self):
        r = K.cargar(K.archivo("cf01_i2"))["relleno"]["reemplazo"]
        tipos = dict(leer(K.PREDICTORES)["predictores"])
        for v, x in r.items():
            self.assertIsInstance(x, int if tipos[v] == "BIGINT" else float, v)

    def test_ningun_mes_posterior_a_201906_cambia_lo_aprendido(self):
        import duckdb
        with tempfile.TemporaryDirectory() as d:
            con = duckdb.connect()
            base = ("SELECT r AS numero_de_cliente, m AS foto_mes, "
                    "CASE WHEN r % 4 = 0 THEN NULL ELSE (r % 7 + m % 100)::DOUBLE END AS v, "
                    "(r % 3)::BIGINT AS n, NULL::DOUBLE AS z FROM range(200) t(r), "
                    "(SELECT unnest(range(201901, 201907)) AS m)")
            despues = ("SELECT r, m, 1e9::DOUBLE, 1000000::BIGINT, 5.0::DOUBLE FROM range(200) t(r), "
                       "(SELECT unnest(range(201907, 201913)) AS m)")
            for nombre, sql in (("hasta", base), ("con_despues", f"{base} UNION ALL {despues}")):
                con.execute(f"COPY ({sql}) TO '{d}/{nombre}.parquet' (FORMAT parquet)")
            a = K.relleno_de_train("ultimo_valor_mediana", "ultimo_valor", historia=Path(d) / "hasta.parquet")
            b = K.relleno_de_train("ultimo_valor_mediana", "ultimo_valor", historia=Path(d) / "con_despues.parquet")
        self.assertEqual(a, b)
        self.assertEqual(a["excluidas"], {"z": 1.0})
        self.assertEqual(set(a["reemplazo"]), {"v", "n"})


if __name__ == "__main__":
    unittest.main()


class TestVerificarContraManifiesto(unittest.TestCase):
    """catalogo.verificar: un modelo que falta o cuyo sha256 no coincide con el manifiesto se informa (tarea 3.5)."""

    def test_sha256_que_no_coincide_y_modelo_que_falta(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "bin").mkdir()
            for n in ("a", "b"):
                (d / "bin" / f"{n}.txt").write_text(f"modelo {n}")
            sha = {n: hashlib.sha256(f"modelo {n}".encode()).hexdigest() for n in ("a", "b", "c")}
            man = {"estrategias": [{"id": "x", "modelos": [{"archivo": f"bin/{n}.txt", "sha256": sha[n]}
                                                          for n in ("a", "b", "c")]}]}
            (d / "estrategias_prueba.json").write_text(json.dumps(man))
            (d / "bin" / "b.txt").write_text("modelo b alterado")
            malos = K.verificar(d, str(d / "estrategias_prueba.json"))
            self.assertEqual(malos, ["bin/b.txt: sha256 distinto del manifiesto", "bin/c.txt: falta"])
            (d / "bin" / "b.txt").write_text("modelo b")
            (d / "bin" / "c.txt").write_text("modelo c")
            self.assertEqual(K.verificar(d, str(d / "estrategias_prueba.json")), [])


class TestBrazosP01(unittest.TestCase):
    """peso-de-baja1, tarea 2.2: los brazos de P01 cambian solo el binario; el multiclase es el de cf01."""

    def test_binario_con_pesos_y_multiclase_de_cf01(self):
        base = K.cargar(K.archivo("cf01"))
        multi_base = next(e for e in base["estrategias"] if e["objetivo"] == "multiclass")
        for nombre, w in (("cf01_p03", 0.3), ("cf01_p05", 0.5)):
            cat = K.cargar(K.archivo(nombre))
            self.assertEqual(cat["deriva_de"]["catalogo"], "cf01")
            self.assertEqual(cat["tratamiento"], base["tratamiento"])
            b = next(e for e in cat["estrategias"] if e["objetivo"] == "binary")
            self.assertEqual(b["pesos_clase"], {"CONTINUA": 1, "BAJA+1": w, "BAJA+2": 1})
            self.assertNotIn("P(BAJA+1 ∪ BAJA+2):", b["score"])
            self.assertIn(f"BAJA+1 a peso {w:g}", b["score"])
            self.assertTrue(all(m["archivo"].startswith(f"binario_{nombre}_20s/") for m in b["modelos"]))
            self.assertNotIn("muestreo_continua", b)
            m = next(e for e in cat["estrategias"] if e["objetivo"] == "multiclass")
            self.assertEqual(m, multi_base)   # mismos archivos, sha256, corte y score que cf01

    def test_score_con_pesos(self):
        self.assertEqual(K.score_con_pesos({"CONTINUA": 1, "BAJA+1": 0.3, "BAJA+2": 1}),
                         "puntaje del objetivo binario con BAJA+1 a peso 0.3, CONTINUA y BAJA+2 a peso 1; "
                         "ordena clientes, no es P(BAJA+1 ∪ BAJA+2)")


class TestBrazosP03(unittest.TestCase):
    """peso-de-baja3, tarea 3.2: los brazos de P03 cambian solo el binario (BAJA+3 con su etiqueta de tc03); el
    multiclase es el de cf01."""

    def test_binario_con_baja3_y_multiclase_de_cf01(self):
        base = K.cargar(K.archivo("cf01"))
        multi_base = next(e for e in base["estrategias"] if e["objetivo"] == "multiclass")
        tc03 = json.loads((RAIZ / "resultados" / "tc03_target_b3.json").read_text(encoding="utf-8"))
        for nombre, w in (("cf01_b3025", 0.25), ("cf01_b305", 0.5)):
            cat = K.cargar(K.archivo(nombre))
            self.assertEqual(cat["deriva_de"]["catalogo"], "cf01")
            self.assertEqual(cat["tratamiento"], base["tratamiento"])
            self.assertNotIn("limpieza", cat)
            self.assertNotIn("relleno", cat)
            b = next(e for e in cat["estrategias"] if e["objetivo"] == "binary")
            self.assertEqual(b["pesos_clase"], {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": w})
            self.assertEqual(b["baja3"]["sha256"], tc03["salida"]["sha256"])
            self.assertEqual(b["baja3"]["meses"], [201903, 201904, 201905])
            self.assertEqual(b["baja3"]["filas"], {m: v["baja3"] for m, v in tc03["conteo"].items()})
            for texto in ("BAJA+3", f"a peso {w:g}", "201903–201905", "tercer mes", "no es P(BAJA+1 ∪ BAJA+2)"):
                self.assertIn(texto, b["score"])
            self.assertIn("BAJA+3", K.score_corto(b))
            self.assertIn("tercer mes", K.score_corto(b))
            self.assertTrue(all(m["archivo"].startswith(f"binario_{nombre}_20s/") for m in b["modelos"]))
            m = next(e for e in cat["estrategias"] if e["objetivo"] == "multiclass")
            self.assertEqual(m, multi_base)   # mismos archivos, sha256, corte y score que cf01

    def test_la_fabrica_acepta_el_brazo(self):
        from entrenamiento import fabrica as F
        cat = K.cargar(K.archivo("cf01_b3025"))
        self.assertEqual(len(F.plan(cat)), 40)
        self.assertEqual(F.necesita_baja3(cat)["sha256"], cat["estrategias"][0]["baja3"]["sha256"])

    def test_score_con_baja3(self):
        self.assertEqual(K.score_con_pesos({"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": 0.25},
                                           {"meses": [201903, 201904, 201905]}),
                         "puntaje del objetivo binario con BAJA+1 y BAJA+2 a peso 1 y BAJA+3 (se va al tercer mes; "
                         "solo 201903–201905) a peso 0.25; ordena clientes, no es P(BAJA+1 ∪ BAJA+2)")
        # sin BAJA+3, el texto de P01 no cambia
        self.assertEqual(K.score_con_pesos({"CONTINUA": 1, "BAJA+1": 0.3, "BAJA+2": 1}),
                         "puntaje del objetivo binario con BAJA+1 a peso 0.3, CONTINUA y BAJA+2 a peso 1; "
                         "ordena clientes, no es P(BAJA+1 ∪ BAJA+2)")


class TestBrazosL01(unittest.TestCase):
    """limpieza-de-datos-rotos, tarea 2.3: los brazos de L01 declaran la limpieza con las listas de l01_series y
    reentrenan las dos estrategias en su propia carpeta."""

    def test_limpieza_y_carpetas(self):
        series = json.loads((RAIZ / "resultados" / "l01_series.json").read_text(encoding="utf-8"))
        base = K.cargar(K.archivo("cf01"))
        for nombre, cierre, definicion in (("cf01_lt", True, False), ("cf01_ltd", True, True), ("cf01_ld", False, True)):
            cat = K.cargar(K.archivo(nombre))
            self.assertEqual(cat["tratamiento"], base["tratamiento"])
            lim = cat["limpieza"]
            self.assertEqual(lim.get("cierre_trimestre"), series["lista_cierre"] if cierre else None)
            self.assertEqual(lim.get("cambio_definicion"), series["cambio_definicion"] if definicion else None)
            for e, eb in zip(cat["estrategias"], base["estrategias"]):
                self.assertEqual(e["score"], eb["score"])
                self.assertEqual([m["semilla"] for m in e["modelos"]], [m["semilla"] for m in eb["modelos"]])
                self.assertTrue(all(m["archivo"].startswith(f"{e['id']}/") and nombre in e["id"] for m in e["modelos"]))
                self.assertNotIn("muestreo_continua", e)


class TestBrazoMB01(unittest.TestCase):
    """modelos-mas-baratos, tarea 2.2 (PLAN_PRUEBAS.md § 49, puntos 1 a 3): cf01_m25_c10 es el binario de cf01_m25 con
    una sola palanca (CONTINUA al 10 %, peso 10) y 60 semillas que nada usó; el multiclase queda el de cf01_m25."""
    NOMBRE = "cf01_m25_c10"
    SEMILLAS = list(range(20261244, 20261304))
    USADAS = set(range(20261124, 20261209)) | set(range(20261224, 20261244))   # catálogos, pools, R02, H01, A01

    @classmethod
    def setUpClass(cls):
        cls.base, cls.cat = K.cargar(K.archivo("cf01_m25")), K.cargar(K.archivo(cls.NOMBRE))
        cls.b0, cls.m0 = (next(e for e in cls.base["estrategias"] if e["objetivo"] == o) for o in ("binary", "multiclass"))
        cls.b, cls.m = (next(e for e in cls.cat["estrategias"] if e["objetivo"] == o) for o in ("binary", "multiclass"))

    def test_valida_y_deriva_del_cf01_m25_versionado(self):
        K.validar(self.cat)
        self.assertEqual(self.cat["deriva_de"], {"catalogo": "cf01_m25", "archivo": "catalogo/estrategias_cf01_m25.json",
                                                 "sha256": K.sha256(K.archivo("cf01_m25"))})
        self.assertFalse(K.tiene_publicados(self.NOMBRE))   # recién derivado: se fabrica en los pliegues
        self.assertIn("MB01", self.cat["estado"])

    def test_60_semillas_nuevas(self):
        self.assertEqual(K.SEMILLAS_MB01, (20261244, 20261303))
        self.assertEqual([x["semilla"] for x in self.b["modelos"]], self.SEMILLAS)
        self.assertFalse(set(self.SEMILLAS) & self.USADAS)
        self.assertTrue(all(x["archivo"].startswith("binario_cf01_m25_c10_60s/") and x["sha256"] is None
                            for x in self.b["modelos"]))
        for nombre in K.CATALOGOS:   # ningún otro catálogo versionado las usa
            if nombre == self.NOMBRE or not K.archivo(nombre).exists():
                continue
            usadas = {x["semilla"] for e in K.cargar(K.archivo(nombre))["estrategias"] for x in e["modelos"]}
            self.assertFalse(usadas & set(self.SEMILLAS), nombre)

    def test_una_sola_palanca(self):
        self.assertEqual(self.b["muestreo_continua"]["fraccion"], 0.1)
        self.assertEqual(self.b["muestreo_continua"]["peso"], 10)
        self.assertEqual((self.b0["muestreo_continua"]["fraccion"], self.b0["muestreo_continua"]["peso"]), (0.25, 4))
        distintos = {k for k in set(self.b) | set(self.b0) if self.b.get(k) != self.b0.get(k)}
        self.assertEqual(distintos, {"id", "modelos", "candidato", "corte", "muestreo_continua"})   # params y rondas iguales
        self.assertEqual(self.b["corte"]["fraccion"], 0.02325)   # heredado, no derivado (§ 49, punto 13)
        self.assertIn("f = 0.1;", self.b["candidato"])
        self.assertNotIn("f = 0.25", self.b["candidato"])
        for k in ("tratamiento", "target", "features", "promedio", "target_version"):   # las mismas variables
            self.assertEqual(self.cat[k], self.base[k], k)
        self.assertNotIn("variables", self.cat)
        self.assertEqual(self.m, self.m0)   # el multiclase de cf01_m25: mismos archivos y sha256, no se fabrica

    def test_la_fabrica_lo_acepta(self):
        from entrenamiento import fabrica as F
        self.assertEqual(len(F.plan(F.solo_objetivo(self.cat, "binary"))), 60)

    def test_el_versionado_es_el_que_sale_de_derivar(self):
        # el JSON no se escribió a mano: derivar otra vez da lo mismo salvo la hora
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            spec = {**K.CATALOGOS[self.NOMBRE], "archivo": Path(tmp) / "c.json"}
            with mock.patch.dict(K.CATALOGOS, {self.NOMBRE: spec}):
                otro = K.derivar(self.NOMBRE)
        self.assertEqual({k: v for k, v in otro.items() if k != "creado"},
                         {k: v for k, v in self.cat.items() if k != "creado"})
