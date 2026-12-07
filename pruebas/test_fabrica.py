"""Fábrica con datos sintéticos: plan del catálogo, reanudación por modelo, interrupción y manifiesto."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from entrenamiento import fabrica as F

PARAMS = dict(learning_rate=0.1, num_leaves=7, min_data_in_leaf=5, max_bin=31, data_random_seed=1,
              deterministic=True, force_col_wise=True, verbosity=-1)


def catalogo():
    def modelos(pref, semillas):
        return [{"semilla": s, "archivo": f"{pref}/semilla_{s}.txt", "sha256": "x" * 64} for s in semillas]
    return {"target": {"sha256": "t"}, "target_version": 2, "estrategias": [
        {"id": "bin", "objetivo": "binary", "num_class": None, "params": PARAMS, "rondas": 5,
         "modelos": modelos("bin", [1, 2, 3])},
        {"id": "multi", "objetivo": "multiclass", "num_class": 3, "params": PARAMS, "rondas": 5,
         "modelos": modelos("multi", [1, 2])},
        {"id": "bin_corto", "objetivo": "binary", "num_class": None, "params": PARAMS, "rondas": 5,
         "modelos": modelos("bin", [1, 2])}]}  # comparte modelos con "bin", como ce02_b20m10 con ce02


def datos():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(400, 4))
    clase = np.where(X[:, 0] > 1, 2, np.where(X[:, 1] > 1.2, 1, 0)).astype("int8")
    return X, clase, ["a", "b", "c", "d"]


class TestFabrica(unittest.TestCase):
    def test_plan_sin_repetidos(self):
        p = F.plan(catalogo())
        self.assertEqual([r["archivo"] for r in p], ["bin/semilla_1.txt", "bin/semilla_2.txt", "bin/semilla_3.txt",
                                                     "multi/semilla_1.txt", "multi/semilla_2.txt"])

    def test_reanuda_sin_reentrenar_y_es_determinista(self):
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d:
            destino = Path(d)
            p = F.plan(catalogo())
            primero = F.entrenar(p, X, clase, nombres, destino, hilos=1)
            self.assertTrue(all(h["origen"] == "fabrica" for h in primero))
            mtimes = {h["archivo"]: (destino / h["archivo"]).stat().st_mtime_ns for h in primero}
            (destino / "multi/semilla_2.txt").unlink()
            segundo = F.entrenar(p, X, clase, nombres, destino, hilos=1)
            origen = {h["archivo"]: h["origen"] for h in segundo}
            self.assertEqual(origen.pop("multi/semilla_2.txt"), "fabrica")
            self.assertEqual(set(origen.values()), {"reanudado"})
            for a in origen:
                self.assertEqual((destino / a).stat().st_mtime_ns, mtimes[a])
            # determinista: el modelo reentrenado es idéntico byte a byte
            self.assertEqual({h["archivo"]: h["sha256"] for h in primero}, {h["archivo"]: h["sha256"] for h in segundo})
            self.assertIn("feature_names=a b c d", (destino / "bin/semilla_1.txt").read_text())

    def test_interrumpida_y_relanzada(self):
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d:
            destino = Path(d)
            p = F.plan(catalogo())

            def cortar(info):
                if info["archivo"] == "bin/semilla_2.txt":
                    raise KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                F.entrenar(p, X, clase, nombres, destino, hilos=1, al_terminar=cortar)
            self.assertEqual(sorted(x.name for x in destino.rglob("*") if x.is_file()), ["semilla_1.txt", "semilla_2.txt"])
            hechos = F.entrenar(p, X, clase, nombres, destino, hilos=1)
            self.assertEqual([h["origen"] for h in hechos], ["reanudado", "reanudado", "fabrica", "fabrica", "fabrica"])
            self.assertFalse(list(destino.rglob("*.tmp-*")))

    def test_manifiesto(self):
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d:
            cat = catalogo()
            hechos = F.entrenar(F.plan(cat), X, clase, nombres, Path(d), hilos=1)
            man = F.manifiesto(cat, hechos, "tc01")
            sha = {h["archivo"]: h["sha256"] for h in hechos}
            for e in man["estrategias"]:
                for m in e["modelos"]:
                    self.assertEqual(m["sha256"], sha[m["archivo"]])
                    self.assertEqual(m["sha256_equipo"], "x" * 64)
            self.assertFalse(man["fabrica"]["todos_iguales_al_equipo"])
            self.assertFalse(man["fabrica"]["todos_iguales_al_versionado"])
            # un catálogo versionado que ya es fabricado conserva el sha256 del equipo
            man2 = F.manifiesto(man, F.entrenar(F.plan(man), X, clase, nombres, Path(d), hilos=1), "tc01")
            self.assertTrue(man2["fabrica"]["todos_iguales_al_versionado"])
            self.assertTrue(all(m["sha256_equipo"] == "x" * 64 for e in man2["estrategias"] for m in e["modelos"]))
            self.assertEqual(cat["estrategias"][0]["modelos"][0]["sha256"], "x" * 64)  # no toca el original
            json.dumps(man)



class TestCandadoDeMeses(unittest.TestCase):
    def test_mes_de_2020_en_la_configuracion_corta_antes_de_entrenar(self):
        from unittest import mock
        with mock.patch.object(F, "cargar_entrenamiento") as cargar, mock.patch.object(F, "entrenar") as entrenar, \
                tempfile.TemporaryDirectory() as d:
            with self.assertRaises(F.MesNoPermitido):
                F.main(["--catalogo", "tc01", "--modelos", d, "--meses", "201905", "202001"])
            cargar.assert_not_called()
            entrenar.assert_not_called()
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_carga_tambien_rechaza(self):
        with self.assertRaises(F.MesNoPermitido):
            F.cargar_entrenamiento(["a"], (201912, 202003))

    def test_meses_de_2019_pasan(self):
        self.assertEqual(F.comprobar_meses([201903, 201912]), (201903, 201912))

    def test_clase_de_201910_solo_de_su_archivo_y_201911_rechazada(self):
        # hasta el 7-dic: «solo en la evaluación final» (PermissionError); desde el § 47, 201910 es train y se lee de
        # su archivo aparte, y lo que se rechaza antes de entrenar es 201911 y 201912
        import duckdb
        from evaluacion import particiones as P
        con = duckdb.connect()
        with self.assertRaisesRegex(ValueError, "rutas_target"):
            P.leer_target(con, "no_importa.parquet", [201910])
        for m in (201911, 201912):
            with self.assertRaises(PermissionError):
                F.cargar_entrenamiento(["a"], (201906, m))


# Muestreo de CONTINUA (cambio muestreo-de-continua, tareas 2.1 y 2.2)
SHA_MAIN = {  # entrenar() de main (antes del muestreo) con catalogo() y datos(), macOS y Linux (docs/fabrica.md)
    "bin/semilla_1.txt": "0b08ab549c5d83b218b07c9e74255c0e5128f3c63de09ee129cc1c1155ea29cf",
    "multi/semilla_1.txt": "e7f0065368810bd973cecb2489498aeb5feea6d799c162aeba1c843dab781fda"}
PARAMS_M = {**PARAMS, "min_data_in_leaf": 20}   # 20 = el valor del Dataset: lgb.train no lo reconstruye


def catalogo_con_muestreo(fraccion=0.5):
    cat = catalogo()
    for e in cat["estrategias"]:
        e["params"] = PARAMS_M
        e["muestreo_continua"] = {"fraccion": fraccion, "peso": 1 / fraccion,
                                  "muestra": "semilla del modelo (numpy default_rng)"}
        for m in e["modelos"]:
            m["archivo"] = m["archivo"].replace("/", "_m/")
    return cat


class TestMuestraContinua(unittest.TestCase):
    def setUp(self):
        self.clase = datos()[1]
        self.n_cont = int((self.clase == 0).sum())

    def test_conserva_las_bajas_y_elige_round_f_n(self):
        for f in (0.5, 0.25, 0.1, 1.0):
            filas, pesos = F.muestra_continua(self.clase, f, 20261124)
            elegidas = self.clase[filas]
            self.assertEqual(set(filas[elegidas > 0]), set(np.flatnonzero(self.clase > 0)))
            self.assertEqual(int((elegidas == 0).sum()), round(f * self.n_cont))
            self.assertTrue(np.all(np.diff(filas) > 0))               # orden creciente, sin repetidos
            self.assertTrue(np.all(pesos[elegidas > 0] == 1))
            self.assertTrue(np.allclose(pesos[elegidas == 0], 1 / f))
            self.assertLess(abs(pesos[elegidas == 0].sum() - self.n_cont), 1 / f)

    def test_depende_solo_de_la_semilla(self):
        a, pa = F.muestra_continua(self.clase, 0.5, 1)
        b, pb = F.muestra_continua(self.clase.copy(), 0.5, 1)
        self.assertTrue(np.array_equal(a, b) and np.array_equal(pa, pb))
        c, _ = F.muestra_continua(self.clase, 0.5, 2)
        self.assertFalse(np.array_equal(a, c))
        self.assertEqual(set(a[self.clase[a] > 0]), set(c[self.clase[c] > 0]))   # las mismas bajas

    def test_fraccion_invalida(self):
        for f in (0, -0.5, 1.5):
            with self.assertRaises(ValueError):
                F.muestra_continua(self.clase, f, 1)


class TestFabricaConMuestreo(unittest.TestCase):
    def entrenar_capturando(self, cat, destino):
        """entrenar() con lgb.train espiado: devuelve los hechos y el Dataset con que se entrenó cada semilla."""
        from unittest import mock
        X, clase, nombres = datos()
        vistos = []
        real = F.lgb.train

        def espia(params, ds, **kw):
            b = real(params, ds, **kw)
            # el peso que usó LightGBM (el del handle), no el atributo de Python: con set_weight antes de construct
            # el atributo quedaba y el handle no
            vistos.append((params["seed"], ds.num_data(), ds.get_field("weight"), ds))
            return b
        with mock.patch.object(F.lgb, "train", side_effect=espia):
            hechos = F.entrenar(F.plan(cat), X, clase, nombres, destino, hilos=1)
        return hechos, vistos, clase

    def test_entrena_sobre_el_subconjunto_con_sus_pesos_y_los_bins_del_completo(self):
        with tempfile.TemporaryDirectory() as d:
            hechos, vistos, clase = self.entrenar_capturando(catalogo_con_muestreo(0.5), Path(d))
            self.assertEqual(len(vistos), 5)
            for semilla, n, w, ds in vistos:
                filas, pesos = F.muestra_continua(clase, 0.5, semilla)
                self.assertEqual(n, len(filas))
                self.assertTrue(np.allclose(w, pesos))
                self.assertIsNotNone(ds.used_indices)                       # es un subset ...
                self.assertTrue(np.array_equal(ds.used_indices, filas))
                completo = ds.reference
                self.assertEqual(completo.num_data(), len(clase))           # ... del Dataset completo
                self.assertEqual([ds.feature_num_bin(j) for j in range(4)],
                                 [completo.feature_num_bin(j) for j in range(4)])
            h = hechos[0]
            self.assertEqual(h["muestra"]["continua"], round(0.5 * int((clase == 0).sum())))
            man = F.manifiesto(catalogo_con_muestreo(0.5), hechos, "tc01")
            self.assertEqual(man["estrategias"][0]["muestreo_continua"]["fraccion"], 0.5)
            self.assertEqual(set(man["fabrica"]["muestreo_continua"].values()), {0.5})

    def test_el_peso_cambia_el_modelo(self):
        """El modelo con muestreo es distinto del mismo subconjunto sin pesos (el peso llega a LightGBM)."""
        import lightgbm as lgb
        X, clase, nombres = datos()
        cat = catalogo_con_muestreo(0.5)
        r = next(x for x in F.plan(cat) if x["objetivo"] == "multiclass")
        cat["estrategias"] = [e for e in cat["estrategias"] if e["objetivo"] == "multiclass"]
        with tempfile.TemporaryDirectory() as d:
            h = next(x for x in F.entrenar(F.plan(cat), X, clase, nombres, Path(d), hilos=1)
                     if x["semilla"] == r["semilla"])
            con = lgb.Booster(model_file=str(Path(d) / h["archivo"])).predict(X)
        filas, _ = F.muestra_continua(clase, 0.5, r["semilla"])
        completo = lgb.Dataset(X, label=clase, feature_name=nombres, free_raw_data=False,
                               params={"max_bin": r["params"]["max_bin"],
                                       "data_random_seed": r["params"]["data_random_seed"], "verbosity": -1}).construct()
        sin = lgb.train(F.parametros(r["params"], r["semilla"], "multiclass", r["num_class"], 1),
                        completo.subset(filas).construct(), num_boost_round=r["rondas"]).predict(X)
        self.assertGreater(float(np.abs(con - sin).max()), 1e-6)

    def test_reanudar_da_la_misma_muestra(self):
        with tempfile.TemporaryDirectory() as d:
            primero, _, _ = self.entrenar_capturando(catalogo_con_muestreo(0.25), Path(d))
            (Path(d) / "multi_m/semilla_2.txt").unlink()
            segundo, vistos, _ = self.entrenar_capturando(catalogo_con_muestreo(0.25), Path(d))
            self.assertEqual(len(vistos), 1)
            self.assertEqual([h["sha256"] for h in primero], [h["sha256"] for h in segundo])

    def test_sin_campo_o_f_1_no_llama_a_subset(self):
        from unittest import mock
        X, clase, nombres = datos()
        for cat in (catalogo(), catalogo_con_muestreo(1.0)):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(F.lgb.Dataset, "subset") as sub:
                F.entrenar(F.plan(cat), X, clase, nombres, Path(d), hilos=1)
                sub.assert_not_called()

    def test_sin_muestreo_la_huella_es_la_de_main(self):
        import sys
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d:
            sha = {h["archivo"]: h["sha256"] for h in F.entrenar(F.plan(catalogo()), X, clase, nombres, Path(d), 1)}
        if sys.platform != "win32":   # en Windows el texto del modelo difiere (docs/fabrica.md § Comparación)
            for archivo, esperado in SHA_MAIN.items():
                self.assertEqual(sha[archivo], esperado)
        # y, en cualquier sistema, igual al código de main reproducido acá (Dataset completo, sin pesos)
        import lightgbm as lgb
        r = F.plan(catalogo())[0]
        ds = lgb.Dataset(X, label=(clase > 0).astype("int8"), feature_name=nombres, free_raw_data=False,
                         params={"max_bin": 31, "data_random_seed": 1, "verbosity": -1}).construct()
        b = lgb.train(F.parametros(r["params"], r["semilla"], "binary", None, 1), ds, num_boost_round=r["rondas"])
        with tempfile.TemporaryDirectory() as d:
            b.save_model(str(Path(d) / "m.txt"))
            self.assertEqual(F.sha256(Path(d) / "m.txt"), sha["bin/semilla_1.txt"])


# Peso por clase (cambio peso-de-baja1, tarea 2.1)
def catalogo_con_pesos(baja1=0.3, fraccion=None):
    cat = catalogo_con_muestreo(fraccion) if fraccion else catalogo()
    cat["estrategias"] = [e for e in cat["estrategias"] if e["id"] == "bin"]
    e = cat["estrategias"][0]
    e["params"] = PARAMS_M
    e["pesos_clase"] = {"CONTINUA": 1, "BAJA+1": baja1, "BAJA+2": 1}
    for m in e["modelos"]:
        m["archivo"] = m["archivo"].replace("bin", "bin_p")
    return cat


class TestFabricaConPesosClase(TestFabricaConMuestreo.__base__):
    entrenar_capturando = TestFabricaConMuestreo.entrenar_capturando

    def test_el_peso_que_usa_lightgbm_es_el_de_la_clase(self):
        with tempfile.TemporaryDirectory() as d:
            hechos, vistos, clase = self.entrenar_capturando(catalogo_con_pesos(0.3), Path(d))
            self.assertEqual(len(vistos), 3)
            esperado = np.where(clase == 1, 0.3, 1.0)
            for _, n, w, ds in vistos:
                self.assertEqual(n, len(clase))                               # todas las filas
                self.assertTrue(np.allclose(w, esperado))                     # el peso del handle, tras entrenar
                self.assertEqual(ds.reference.num_data(), len(clase))         # subset del Dataset completo
            man = F.manifiesto(catalogo_con_pesos(0.3), hechos, "tc01")
            self.assertEqual(man["estrategias"][0]["pesos_clase"]["BAJA+1"], 0.3)
            self.assertEqual(man["fabrica"]["pesos_clase"]["bin"]["BAJA+1"], 0.3)

    def test_con_muestreo_se_multiplica(self):
        with tempfile.TemporaryDirectory() as d:
            _, vistos, clase = self.entrenar_capturando(catalogo_con_pesos(0.5, fraccion=0.25), Path(d))
            for semilla, n, w, _ in vistos:
                filas, pesos = F.muestra_continua(clase, 0.25, semilla)
                self.assertEqual(n, len(filas))
                self.assertTrue(np.allclose(w, pesos * np.where(clase[filas] == 1, 0.5, 1.0)))
                self.assertTrue(np.allclose(w[clase[filas] == 0], 4.0))

    def test_el_peso_cambia_el_modelo(self):
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d:
            sha = {}
            for w in (0.3, 1.0):
                hechos = F.entrenar(F.plan(catalogo_con_pesos(w)), X, clase, nombres, Path(d) / str(w), hilos=1)
                sha[w] = [h["sha256"] for h in hechos]
        self.assertTrue(all(a != b for a, b in zip(sha[0.3], sha[1.0])))

    def test_pesos_en_1_o_sin_campo_no_llaman_a_subset_y_dan_la_huella_de_siempre(self):
        from unittest import mock
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d:
            base = {h["archivo"]: h["sha256"] for h in F.entrenar(F.plan(catalogo()), X, clase, nombres, Path(d) / "a", 1)}
        cat = catalogo()
        for e in cat["estrategias"]:
            e["pesos_clase"] = {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(F.lgb.Dataset, "subset") as sub:
            hechos = F.entrenar(F.plan(cat), X, clase, nombres, Path(d), hilos=1)
            sub.assert_not_called()
        self.assertEqual({h["archivo"]: h["sha256"] for h in hechos}, base)

    def test_pesos_invalidos(self):
        clase = datos()[1]
        with self.assertRaises(ValueError):
            F.filas_y_pesos({"pesos_clase": {"BAJA+4": 0.5}, "semilla": 1}, clase)
        with self.assertRaises(ValueError):
            F.filas_y_pesos({"pesos_clase": {"BAJA+1": 0}, "semilla": 1}, clase)


# BAJA+3 (cambio peso-de-baja3, tarea 3.1). Las filas 0–299 hacen de 201903–201905 y 300–399 de 201906 (sin BAJA+3).
def baja3_sintetica():
    X, clase, nombres = datos()
    b3 = np.zeros(len(clase), bool)
    continua = np.flatnonzero((clase == 0) & (np.arange(len(clase)) < 300))
    b3[continua[::4]] = True
    return X, clase, nombres, b3


def catalogo_con_baja3(w3=0.25, fraccion=None):
    cat = catalogo_con_muestreo(fraccion) if fraccion else catalogo()
    cat["estrategias"] = [e for e in cat["estrategias"] if e["id"] == "bin"]
    e = cat["estrategias"][0]
    e["params"] = PARAMS_M
    e["pesos_clase"] = {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": w3}
    e["baja3"] = {"meses": [201903, 201904, 201905], "sha256": "s" * 64, "filas": {}}
    for m in e["modelos"]:
        m["archivo"] = m["archivo"].replace("bin", "bin_b3")
    return cat


class TestFabricaConBaja3(TestFabricaConMuestreo.__base__):
    def entrenar_capturando(self, cat, destino, b3):
        from unittest import mock
        X, clase, nombres, _ = baja3_sintetica()
        vistos, real = [], F.lgb.train

        def espia(params, ds, **kw):
            b = real(params, ds, **kw)
            # la etiqueta y el peso del handle, tras entrenar: los que usó LightGBM
            vistos.append((params["seed"], ds.num_data(), ds.get_field("label"), ds.get_field("weight"), ds))
            return b
        with mock.patch.object(F.lgb, "train", side_effect=espia):
            hechos = F.entrenar(F.plan(cat), X, clase, nombres, destino, hilos=1, b3=b3)
        return hechos, vistos, clase

    def test_etiqueta_y_peso_que_usa_lightgbm(self):
        b3 = baja3_sintetica()[3]
        with tempfile.TemporaryDirectory() as d:
            hechos, vistos, clase = self.entrenar_capturando(catalogo_con_baja3(0.25), Path(d), b3)
        self.assertEqual(len(vistos), 3)
        self.assertGreater(b3.sum(), 10)
        for _, n, label, w, ds in vistos:
            self.assertEqual(n, len(clase))                                     # todas las filas
            self.assertTrue(np.array_equal(label, ((clase > 0) | b3).astype("float32")))
            self.assertTrue(np.allclose(w, np.where(b3, 0.25, 1.0)))
            self.assertFalse(label[300:][clase[300:] == 0].any())               # «201906» sin BAJA+3
            self.assertEqual(ds.reference.num_data(), len(clase))
            self.assertTrue(np.array_equal(ds.reference.get_label(), (clase > 0)))   # el compartido no cambia
        self.assertEqual(hechos[0]["muestra"]["baja3"], int(b3.sum()))

    def test_el_modelo_cambia_respecto_de_sin_baja3(self):
        X, clase, nombres, b3 = baja3_sintetica()
        sin = catalogo_con_baja3()
        e = sin["estrategias"][0]
        del e["baja3"], e["pesos_clase"]
        with tempfile.TemporaryDirectory() as d:
            con = [h["sha256"] for h in F.entrenar(F.plan(catalogo_con_baja3(0.25)), X, clase, nombres,
                                                   Path(d) / "con", hilos=1, b3=b3)]
            sin = [h["sha256"] for h in F.entrenar(F.plan(sin), X, clase, nombres, Path(d) / "sin", hilos=1)]
        self.assertTrue(all(a != b for a, b in zip(con, sin)))

    def test_con_muestreo_se_conservan_todas_las_baja3(self):
        b3 = baja3_sintetica()[3]
        with tempfile.TemporaryDirectory() as d:
            _, vistos, clase = self.entrenar_capturando(catalogo_con_baja3(0.5, fraccion=0.25), Path(d), b3)
        for semilla, n, label, w, ds in vistos:
            filas, _ = F.muestra_continua(np.where(b3, 3, clase), 0.25, semilla)
            self.assertEqual(n, len(filas))
            self.assertTrue(set(np.flatnonzero(b3)) <= set(ds.used_indices))   # todas las BAJA+3
            es_b3 = b3[ds.used_indices]
            self.assertTrue(np.allclose(w[es_b3], 0.5))
            self.assertTrue(label[es_b3].all())
            continua = (clase[ds.used_indices] == 0) & ~es_b3
            self.assertTrue(np.allclose(w[continua], 4.0))
            self.assertEqual(int(continua.sum()), round(0.25 * int(((clase == 0) & ~b3).sum())))

    def test_sin_baja3_no_se_lee_ni_se_pide(self):
        self.assertIsNone(F.necesita_baja3(catalogo()))
        self.assertIsNone(F.necesita_baja3(catalogo_con_pesos(0.3)))
        self.assertEqual(F.necesita_baja3(catalogo_con_baja3())["meses"], [201903, 201904, 201905])
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d:   # sin b3: el camino de siempre, con la huella de main
            sha = {h["archivo"]: h["sha256"] for h in F.entrenar(F.plan(catalogo()), X, clase, nombres, Path(d), 1)}
        import sys
        if sys.platform != "win32":
            self.assertEqual(sha["bin/semilla_1.txt"], SHA_MAIN["bin/semilla_1.txt"])

    def test_con_baja3_y_sin_su_etiqueta_falla(self):
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(ValueError, "cargar_baja3"):
            F.entrenar(F.plan(catalogo_con_baja3()), X, clase, nombres, Path(d), hilos=1)

    def test_errores_en_plan_antes_de_entrenar(self):
        multi = catalogo_con_baja3()
        multi["estrategias"][0].update({"objetivo": "multiclass", "num_class": 3})
        with self.assertRaisesRegex(ValueError, "bin: BAJA\\+3 solo en el binario"):
            F.plan(multi)
        junio = catalogo_con_baja3()
        junio["estrategias"][0]["baja3"]["meses"] = [201904, 201905, 201906]
        with self.assertRaisesRegex(ValueError, "bin: .*201906.*201909"):
            F.plan(junio)
        sin_peso = catalogo_con_baja3()
        del sin_peso["estrategias"][0]["pesos_clase"]["BAJA+3"]
        with self.assertRaisesRegex(ValueError, "van juntos"):
            F.plan(sin_peso)
        sin_campo = catalogo_con_baja3()
        del sin_campo["estrategias"][0]["baja3"]
        with self.assertRaisesRegex(ValueError, "van juntos"):
            F.plan(sin_campo)

    def test_manifiesto(self):
        b3 = baja3_sintetica()[3]
        with tempfile.TemporaryDirectory() as d:
            hechos, _, _ = self.entrenar_capturando(catalogo_con_baja3(0.25), Path(d), b3)
        leida = {"meses": [201903, 201904, 201905], "filas": {"201903": 9}, "sha256_leido": "s" * 64}
        man = F.manifiesto(catalogo_con_baja3(0.25), hechos, "tc01", leida)
        self.assertEqual(man["fabrica"]["baja3"]["bin"], {"peso": 0.25, "meses": [201903, 201904, 201905],
                                                          "filas": {"201903": 9}, "sha256_catalogo": "s" * 64,
                                                          "sha256_leido": "s" * 64})


MUESTRA = __import__("os").environ.get("DMEYF_MUESTRA_CONFIG")


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestBaja3ConLaMuestraChica(unittest.TestCase):
    """cargar_baja3 con la muestra chica: alineada con cargar_entrenamiento, falsa en 201906 y con el sha256 controlado."""

    def test_cargar_baja3(self):
        import dataclasses
        import importlib
        import os
        from unittest import mock

        from experimentos import tc03_target_b3 as TC
        viejo = os.environ.get("DMEYF_CONFIG")
        os.environ["DMEYF_CONFIG"] = MUESTRA
        try:
            from pipeline_competencia02 import config
            importlib.reload(config)
            rutas = config.RUTAS
        finally:
            if viejo is None:
                os.environ.pop("DMEYF_CONFIG")
            else:
                os.environ["DMEYF_CONFIG"] = viejo
            importlib.reload(config)
        with tempfile.TemporaryDirectory() as d:
            rutas = dataclasses.replace(rutas, target_2019_b3=Path(d) / "b3.parquet")
            with mock.patch.object(TC, "RUTAS", rutas), mock.patch.object(TC, "RESUMEN", Path(d) / "r.json"):
                TC.main(["--actualizar-resumen"])
            r = json.loads((Path(d) / "r.json").read_text(encoding="utf-8"))
            spec = {"meses": [201903, 201904, 201905], "sha256": r["salida"]["sha256"]}
            with mock.patch.object(F, "RUTAS", rutas):
                pred = [c for c, _ in json.loads(F.K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]][:5]
                X, clase = F.cargar_entrenamiento(pred)
                b3, info = F.cargar_baja3(F.P.ENTRENAMIENTO, spec, clase)
                with self.assertRaisesRegex(ValueError, "no es la del catálogo"):
                    F.cargar_baja3(F.P.ENTRENAMIENTO, {**spec, "sha256": "0" * 64}, clase)
                with self.assertRaisesRegex(RuntimeError, "no se alinea"):
                    F.cargar_baja3(F.P.ENTRENAMIENTO, spec, clase[::-1].copy())
        self.assertEqual(info["filas"], {m: v["baja3"] for m, v in r["conteo"].items()})
        self.assertEqual(int(b3.sum()), sum(v["baja3"] for v in r["conteo"].values()))
        n_junio = int(r["conteo"]["201903"]["filas"] + r["conteo"]["201904"]["filas"] + r["conteo"]["201905"]["filas"])
        self.assertFalse(b3[n_junio:].any())                                   # 201906 sin BAJA+3
        self.assertTrue((clase[b3] == 0).all())


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestMuestreoConLaMuestraChica(unittest.TestCase):
    """Tarea 2.2: con el entrenamiento de la muestra chica (201903–201906, 760 variables), un modelo con muestreo se
    entrena sobre el subconjunto con los bins del completo y sus pesos."""

    def test_modelo_con_muestreo(self):
        import importlib
        import os
        from unittest import mock
        viejo = os.environ.get("DMEYF_CONFIG")
        os.environ["DMEYF_CONFIG"] = MUESTRA
        try:
            from pipeline_competencia02 import config
            importlib.reload(config)
            with mock.patch.object(F, "RUTAS", config.RUTAS):
                pred = [c for c, _ in json.loads(F.K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
                X, clase = F.cargar_entrenamiento(pred)
        finally:
            if viejo is None:
                os.environ.pop("DMEYF_CONFIG")
            else:
                os.environ["DMEYF_CONFIG"] = viejo
            importlib.reload(config)
        cat = F.K.cargar(F.K.archivo("cf01"))
        e = cat["estrategias"][0]
        e["modelos"] = e["modelos"][:1]
        e["muestreo_continua"] = {"fraccion": 0.5, "peso": 2.0}
        cat["estrategias"] = [e]
        r = F.plan(cat)[0]
        r["rondas"] = 3
        vistos = []
        real = F.lgb.train

        def espia(params, ds, **kw):
            b = real(params, ds, **kw)
            vistos.append((ds.num_data(), ds.get_field("weight"), ds))   # el peso del handle, tras entrenar
            return b
        with tempfile.TemporaryDirectory() as d, mock.patch.object(F.lgb, "train", side_effect=espia):
            F.entrenar([r], X, clase, pred, Path(d), hilos=2)
        filas, pesos = F.muestra_continua(clase, 0.5, r["semilla"])
        n, w, ds = vistos[0]
        self.assertEqual(n, len(filas))
        self.assertAlmostEqual(float(w.sum()), float(pesos.sum()))
        self.assertLess(abs(w[clase[filas] == 0].sum() - (clase == 0).sum()), 2)
        self.assertEqual([ds.feature_num_bin(j) for j in range(0, 760, 50)],
                         [ds.reference.feature_num_bin(j) for j in range(0, 760, 50)])


class TestRellenoEnElManifiesto(unittest.TestCase):
    """imputacion-de-faltantes, tarea 2.2: el manifiesto dice el relleno; uno desconocido falla antes de leer datos."""

    def test_sin_relleno(self):
        X, clase, nombres = datos()
        with tempfile.TemporaryDirectory() as d:
            cat = catalogo()
            man = F.manifiesto(cat, F.entrenar(F.plan(cat), X, clase, nombres, Path(d), hilos=1), "tc01")
        self.assertEqual(man["fabrica"]["relleno"], {"metodo": "ninguno"})
        self.assertNotIn("relleno", man)

    def test_con_relleno(self):
        X, clase, nombres = datos()
        relleno = {"metodo": "ultimo_valor_mediana", "variables": ["a", "b"], "excluidas": {"c": 0.99},
                   "reemplazo": {"a": 1.0}}
        with tempfile.TemporaryDirectory() as d:
            cat = {**catalogo(), "relleno": relleno}
            man = F.manifiesto(cat, F.entrenar(F.plan(cat), X, clase, nombres, Path(d), hilos=1), "tc01")
        self.assertEqual(man["fabrica"]["relleno"], {"metodo": "ultimo_valor_mediana", "variables": 2,
                                                     "excluidas": ["c"], "con_reemplazo": 1})
        self.assertEqual(man["relleno"], relleno)   # el catálogo completo, con variables y reemplazo

    def test_desconocido(self):
        with self.assertRaisesRegex(ValueError, "mice"):
            F.resumen_relleno({"metodo": "mice"})
        with self.assertRaisesRegex(ValueError, "historia cruda"):
            F.vista_features(None, [201903], "ninguno", relleno={"metodo": "ultimo_valor", "variables": ["a"]})


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestRellenoConLaMuestraChica(unittest.TestCase):
    """imputacion-de-faltantes, tarea 2.2: con la muestra chica (201903–201906, 760 variables), sin relleno la matriz
    es la de antes de este cambio (sql_limpieza como tabla src) y con relleno tiene las variables rellenadas."""

    @classmethod
    def setUpClass(cls):
        import importlib
        import os
        from unittest import mock

        from evaluacion import particiones as P
        from pipeline_competencia02 import calidad
        from pipeline_competencia02 import catalogo as K
        from pipeline_competencia02 import config
        from pipeline_competencia02.features import crear_prev, sql_limpieza, sql_mes, sql_tratada
        viejo = os.environ.get("DMEYF_CONFIG")
        os.environ["DMEYF_CONFIG"] = MUESTRA
        try:
            importlib.reload(config)
            rutas = config.RUTAS
        finally:
            if viejo is None:
                os.environ.pop("DMEYF_CONFIG")
            else:
                os.environ["DMEYF_CONFIG"] = viejo
            importlib.reload(config)
        cls.pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]

        def vista_anterior(con, meses, tratamiento, historia=None, limpieza=None, relleno=None):
            historia = historia or rutas.historico_2019
            con.execute(f"CREATE TEMP VIEW crudo AS SELECT * FROM read_parquet('{historia.as_posix()}') "
                        f"WHERE foto_mes <= {max(meses)}")
            cols = [c for c, *_ in con.execute("DESCRIBE crudo").fetchall() if c not in F.KEYS]
            props = calidad.proporciones_por_mes(con, "crudo", cols)
            rotas = {m: v for m, v in calidad.detectar_historia(props, calidad.umbrales()).items() if v}
            con.execute(f"CREATE TEMP VIEW src_tratada AS {sql_tratada('crudo', rotas, tratamiento)}")
            con.execute(f"CREATE TEMP TABLE src AS {sql_limpieza('src_tratada', limpieza)}")
            crear_prev(con, "src")
            con.execute("CREATE TEMP TABLE f AS " + " UNION ALL ".join(f"SELECT * FROM ({sql_mes('src', cols, m)})"
                                                                        for m in meses))
            return rotas
        cls.I1 = {"metodo": "ultimo_valor", "variables": ["Visa_msaldototal", "Master_msaldototal"]}
        with mock.patch.object(F, "RUTAS", rutas):
            cls.X, cls.clase = F.cargar_entrenamiento(cls.pred, P.ENTRENAMIENTO, "ultimo_valor")
            cls.X1, _ = F.cargar_entrenamiento(cls.pred, P.ENTRENAMIENTO, "ultimo_valor", relleno=cls.I1)
            with mock.patch.object(F, "vista_features", vista_anterior):
                cls.X0, cls.clase0 = F.cargar_entrenamiento(cls.pred, P.ENTRENAMIENTO, "ultimo_valor")

    def test_sin_relleno_la_matriz_de_antes(self):
        self.assertTrue(np.array_equal(self.clase, self.clase0))
        self.assertTrue(np.array_equal(self.X, self.X0, equal_nan=True))

    def test_con_relleno_menos_faltantes_solo_en_las_rellenables(self):
        for j, c in enumerate(self.pred):
            n0, n1 = np.isnan(self.X[:, j]).sum(), np.isnan(self.X1[:, j]).sum()
            base = c.split("_lag")[0].split("_delta")[0]
            if base in self.I1["variables"] and c == base:
                self.assertLess(n1, n0, c)
            elif base not in self.I1["variables"]:
                self.assertTrue(np.array_equal(self.X[:, j], self.X1[:, j], equal_nan=True), c)
        observados = ~np.isnan(self.X[:, self.pred.index("Visa_msaldototal")])
        j = self.pred.index("Visa_msaldototal")
        self.assertTrue(np.array_equal(self.X[observados, j], self.X1[observados, j]))   # lo observado no cambia


if __name__ == "__main__":
    unittest.main()
