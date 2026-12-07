"""R02, la remedición sobre M25 (PLAN_PRUEBAS.md § 39), con datos sintéticos: los catálogos de los brazos y de la
fila 0b con sus semillas nuevas, la reutilización de los modelos de otro pliegue, la composición de pesos (muestreo × peso de clase × BAJA+3) contada a mano, que cada semilla sortea otras filas, el
experimento de punta a punta con otra referencia y sus controles, y los comandos de la VM con programas falsos."""
import contextlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from entrenamiento import fabrica as F
from evaluacion import pliegues as PL
from pipeline_competencia02 import catalogo as K
from pruebas.test_fabrica import PARAMS_M, baja3_sintetica, datos

RAIZ = Path(__file__).resolve().parents[1]
BRAZOS = ("cf01_m25_p05", "cf01_m25_b305")
COMBINADO = "cf01_m25_p05_b305"
FILA_0B = "cf01_m25_s2"
SEMILLAS = list(range(PL.SEMILLAS_BRAZO[0], PL.SEMILLAS_POOL[1] + 1))   # las 20 del catálogo y las 60 del pool
NUEVAS = list(range(PL.SEMILLAS_NUEVAS[0], PL.SEMILLAS_NUEVAS[1] + 1))  # las 20 de los brazos y de la fila 0b
SEGUNDOS_EP01 = ("cf01_m25_s2mc", "cf01_m25_z")   # los usan a propósito: los segundos modelos de EP01 (§ 45)


class TestBrazosR02(unittest.TestCase):
    """Los tres catálogos derivan de cf01_m25: su muestreo en las dos estrategias; pesos y BAJA+3 solo en el binario."""
    PESOS = {"cf01_m25_p05": {"CONTINUA": 1, "BAJA+1": 0.5, "BAJA+2": 1},
             "cf01_m25_b305": {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": 0.5},
             COMBINADO: {"CONTINUA": 1, "BAJA+1": 0.5, "BAJA+2": 1, "BAJA+3": 0.5}}

    def test_binario_con_el_cambio_y_multiclase_de_m25(self):
        base = K.cargar(K.archivo("cf01_m25"))
        bin_base, multi_base = (next(e for e in base["estrategias"] if e["objetivo"] == o)
                                for o in ("binary", "multiclass"))
        for nombre, pesos in self.PESOS.items():
            cat = K.cargar(K.archivo(nombre))
            self.assertEqual(cat["deriva_de"], {"catalogo": "cf01_m25", "archivo": "catalogo/estrategias_cf01_m25.json",
                                                "sha256": K.sha256(K.archivo("cf01_m25"))})
            self.assertEqual(cat["tratamiento"], base["tratamiento"])
            b = next(e for e in cat["estrategias"] if e["objetivo"] == "binary")
            self.assertEqual(b["muestreo_continua"], bin_base["muestreo_continua"])   # f = 0,25 y peso 4
            self.assertEqual((b["muestreo_continua"]["fraccion"], b["muestreo_continua"]["peso"]), (0.25, 4.0))
            self.assertEqual(b["pesos_clase"], pesos)
            self.assertEqual("baja3" in b, "BAJA+3" in pesos)
            self.assertEqual((b["params"], b["rondas"]), (bin_base["params"], bin_base["rondas"]))
            self.assertEqual([m["semilla"] for m in b["modelos"]], NUEVAS)   # no las del catálogo de cf01_m25
            self.assertTrue(all(m["archivo"].startswith(f"binario_{nombre}_20s/") and m["sha256"] is None
                                for m in b["modelos"]))
            self.assertIn("no es P(BAJA+1 ∪ BAJA+2)", b["score"])
            m = next(e for e in cat["estrategias"] if e["objetivo"] == "multiclass")
            self.assertEqual(m, multi_base)   # mismos archivos y sha256 que cf01_m25: no se reentrena
            K.validar(cat)

    def test_semillas_nuevas_que_nada_uso(self):
        self.assertEqual(K.SEMILLAS_R02, PL.SEMILLAS_NUEVAS)
        self.assertEqual(len(NUEVAS), PL.TAM)
        self.assertFalse(set(NUEVAS) & set(SEMILLAS))                       # ni las del catálogo ni las del pool
        self.assertGreater(NUEVAS[0], 20261208)                             # 20261204–08: reservadas a H01 y A01
        for nombre, spec in K.CATALOGOS.items():                            # ningún otro catálogo versionado las usa
            # los brazos de S01 (PLAN_PRUEBAS.md § 43) y de H01 (§ 41) usan las de la fila 0b a propósito: mismas
            # semillas y filas
            if nombre in (FILA_0B, *self.PESOS, *SEGUNDOS_EP01, "cf01_m25_sh", "cf01_m25_shr", "cf01_m25_hr",
                          "cf01_m25_hb") or not spec["archivo"].exists():
                continue
            usadas = {m["semilla"] for e in K.cargar(spec["archivo"])["estrategias"] for m in e["modelos"]}
            self.assertFalse(usadas & set(NUEVAS), nombre)

    def test_la_fila_0b_es_m25_con_las_semillas_nuevas_y_nada_mas(self):
        base, cat = K.cargar(K.archivo("cf01_m25")), K.cargar(K.archivo(FILA_0B))
        (b0, m0), (b, m) = ([next(e for e in c["estrategias"] if e["objetivo"] == o) for o in ("binary", "multiclass")]
                            for c in (base, cat))
        self.assertEqual(m, m0)
        self.assertEqual([x["semilla"] for x in b["modelos"]], NUEVAS)
        self.assertTrue(all(x["archivo"].startswith("binario_cf01_m25_s2_20s/") and x["sha256"] is None
                            for x in b["modelos"]))
        distintos = {k for k in set(b) | set(b0) if b.get(k) != b0.get(k)}
        self.assertEqual(distintos, {"id", "modelos", "candidato", "corte"})   # misma receta: params, rondas, muestreo
        self.assertEqual(b["corte"]["fraccion"], b0["corte"]["fraccion"])
        self.assertNotIn("pesos_clase", b)
        self.assertFalse(K.tiene_publicados(FILA_0B))

    def test_la_fabrica_acepta_los_brazos(self):
        for nombre in self.PESOS:
            cat = F.solo_objetivo(K.cargar(K.archivo(nombre)), "binary")
            self.assertEqual(len(F.plan(cat)), PL.TAM)
            self.assertEqual(F.necesita_baja3(cat) is not None, "BAJA+3" in self.PESOS[nombre])

    def test_baja3_recortada_al_horizonte_de_cada_pliegue(self):
        cat = F.solo_objetivo(K.cargar(K.archivo("cf01_m25_b305")), "binary")
        meses = {d: F.adaptar_a_meses(cat, PL.train_de(d))["estrategias"][0]["baja3"]["meses"] for d in PL.CUATRO_PLIEGUES}
        self.assertEqual(meses, {201906: [201903], 201907: [201903, 201904], 201908: [201903, 201904, 201905],
                                 201909: [201903, 201904, 201905]})

    def test_publicados(self):
        self.assertTrue(K.tiene_publicados("cf01") and K.tiene_publicados("cf01_m25"))
        for nombre in self.PESOS:   # recién derivados: sus cuatro pliegues se fabrican
            self.assertFalse(K.tiene_publicados(nombre))

    def test_el_combinado_esta_condicionado_a_los_dos_brazos(self):
        from experimentos import r01_pliegues as R
        self.assertEqual(R.CONDICIONADOS, {COMBINADO: BRAZOS})


class TestReutilizarElPliegueDeR01(unittest.TestCase):
    """R02 no vuelve a fabricar las 20 semillas de cf01_m25: las copia de la carpeta del pliegue de R01, comprobadas
    contra el manifiesto de ese pliegue y su marca. La fábrica después las reanuda y entrena solo el pool."""
    MESES = [201903, 201904]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.origen, self.destino = Path(tmp.name) / "origen", Path(tmp.name) / "destino"
        (self.origen / "bin").mkdir(parents=True)
        (self.origen / "multi").mkdir()
        modelos = []
        for s in (1, 2):
            (self.origen / "bin" / f"semilla_{s}.txt").write_text(f"modelo {s}")
            modelos.append({"semilla": s, "archivo": f"bin/semilla_{s}.txt",
                            "sha256": K.sha256(self.origen / "bin" / f"semilla_{s}.txt")})
        (self.origen / "multi" / "semilla_1.txt").write_text("otro objetivo")
        self.man = {"fabrica": {"meses": self.MESES}, "estrategias": [
            {"objetivo": "binary", "modelos": modelos},
            {"objetivo": "multiclass", "modelos": [{"semilla": 1, "archivo": "multi/semilla_1.txt", "sha256": "x"}]}]}
        self.marca = {"meses": self.MESES, "catalogo": "cf01_m25", "catalogo_sha256": K.sha256(K.archivo("cf01_m25"))}
        self.escribir()

    def escribir(self):
        (self.origen / "estrategias_cf01_m25.json").write_text(json.dumps(self.man), encoding="utf-8")
        (self.origen / F.MARCA_VENTANA).write_text(json.dumps(self.marca) + "\n", encoding="utf-8")

    def test_copia_los_binarios_y_la_marca_y_nada_mas(self):
        copiados = K.copiar_de_pliegue("cf01_m25", self.origen, self.destino, self.MESES)
        self.assertEqual(copiados, ["bin/semilla_1.txt", "bin/semilla_2.txt"])
        en_destino = sorted(f.relative_to(self.destino).as_posix() for f in self.destino.rglob("*") if f.is_file())
        self.assertEqual(en_destino, [*copiados, F.MARCA_VENTANA])   # ni el manifiesto ni el multiclase
        # la marca copiada es la que la fábrica va a pedir: reanuda en vez de rechazar la carpeta
        F.comprobar_carpeta(self.destino, self.marca, copiados, variante=True)

    def test_otro_pliegue_otro_catalogo_o_un_modelo_cambiado_no_copian_nada(self):
        with self.assertRaisesRegex(ValueError, "se pide"):
            K.copiar_de_pliegue("cf01_m25", self.origen, self.destino, [201903, 201904, 201905])
        self.marca["catalogo_sha256"] = "0" * 64   # el catálogo versionado cambió desde que se fabricó
        self.escribir()
        with self.assertRaisesRegex(ValueError, "se pide"):
            K.copiar_de_pliegue("cf01_m25", self.origen, self.destino, self.MESES)
        self.setUp()
        (self.origen / "bin" / "semilla_2.txt").write_text("otro modelo")
        with self.assertRaisesRegex(ValueError, "semilla_2"):
            K.copiar_de_pliegue("cf01_m25", self.origen, self.destino, self.MESES)
        self.assertFalse(self.destino.exists())


class TestPesosR02(unittest.TestCase):
    """Doce filas, para seguir la cuenta a mano: ocho CONTINUA (0–7), una BAJA+1 (8), una BAJA+2 (9) y dos CONTINUA
    que son BAJA+3 (10 y 11). Con f = 0,25 se conservan round(0,25 · 8) = 2 CONTINUA."""
    CLASE = np.array([0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 0, 0], dtype="int8")
    B3 = np.array([False] * 10 + [True, True])
    M25 = {"semilla": 20261124, "muestreo": {"fraccion": 0.25, "peso": 4.0}}

    def renglon(self, pesos, baja3):
        return {**self.M25, "pesos_clase": pesos, "baja3": {"meses": [201903]} if baja3 else None}

    def clase_del_renglon(self, r):   # como fabrica.entrenar: un 3 en las BAJA+3 si el renglón las declara
        return np.where(self.B3, 3, self.CLASE).astype("int8") if F.con_baja3(r) else self.CLASE

    def test_m25_con_baja1_a_05_y_baja3_a_05(self):
        r = self.renglon({"CONTINUA": 1, "BAJA+1": 0.5, "BAJA+2": 1, "BAJA+3": 0.5}, True)
        filas, pesos = F.filas_y_pesos(r, self.clase_del_renglon(r))
        self.assertEqual(len(filas), 6)                       # 2 CONTINUA + BAJA+1 + BAJA+2 + 2 BAJA+3
        self.assertEqual(list(filas[2:]), [8, 9, 10, 11])     # todas las bajas, BAJA+3 incluidas
        self.assertTrue(set(filas[:2]) <= set(range(8)))      # las CONTINUA salen de las ocho que no son BAJA+3
        self.assertEqual(list(pesos), [4.0, 4.0, 0.5, 1.0, 0.5, 0.5])
        self.assertEqual(pesos[:2].sum(), 8)                  # 2 · 4: las CONTINUA pesan lo que pesaban las ocho
        self.assertEqual(pesos.sum(), 10.5)

    def test_m25_con_baja1_a_05(self):
        r = self.renglon({"CONTINUA": 1, "BAJA+1": 0.5, "BAJA+2": 1}, False)
        filas, pesos = F.filas_y_pesos(r, self.clase_del_renglon(r))
        # sin BAJA+3 declarada, las filas 10 y 11 son CONTINUA: son diez, y round(0,25 · 10) = 2 (2,5 va al par)
        self.assertEqual(len(filas), 4)
        por_clase = {c: list(pesos[self.CLASE[filas] == c]) for c in (0, 1, 2)}
        self.assertEqual(por_clase, {0: [4.0, 4.0], 1: [0.5], 2: [1.0]})
        # el sorteo no depende del peso: son las mismas filas que las de cf01_m25 con esa semilla
        de_m25, _ = F.filas_y_pesos(self.M25, self.CLASE)
        np.testing.assert_array_equal(filas, de_m25)

    def test_con_baja3_el_sorteo_es_otro_que_el_de_m25(self):
        X, clase, _, b3 = baja3_sintetica()
        de_m25, _ = F.muestra_continua(clase, 0.25, 20261124)
        con_b3, _ = F.muestra_continua(np.where(b3, 3, clase), 0.25, 20261124)
        n_cont, n_b3 = int((clase == 0).sum()), int(b3.sum())
        self.assertEqual(int((clase[de_m25] == 0).sum()), round(0.25 * n_cont))
        self.assertEqual(int(((clase[con_b3] == 0) & ~b3[con_b3]).sum()), round(0.25 * (n_cont - n_b3)))
        self.assertTrue(set(np.flatnonzero(b3)) <= set(con_b3))   # todas las BAJA+3, sin sortear
        self.assertNotEqual(set(de_m25) - set(np.flatnonzero(b3)), set(con_b3) - set(np.flatnonzero(b3)))

    def test_cada_semilla_del_protocolo_sortea_otras_filas(self):
        clase = datos()[1]
        muestras = {s: F.muestra_continua(clase, 0.25, s)[0] for s in [*SEMILLAS, *NUEVAS]}
        self.assertEqual(len(muestras), PL.TAM + PL.POOL + PL.TAM)
        self.assertEqual(len({F.huella_filas(f) for f in muestras.values()}), len(muestras))   # 100 muestras distintas
        self.assertEqual(len({len(f) for f in muestras.values()}), 1)                           # del mismo tamaño
        otra_vez = F.muestra_continua(clase.copy(), 0.25, SEMILLAS[0])[0]                       # solo clase y semilla
        self.assertEqual(F.huella_filas(otra_vez), F.huella_filas(muestras[SEMILLAS[0]]))

    def test_etiqueta_y_peso_que_usa_lightgbm_y_huella_en_el_informe(self):
        X, clase, nombres, b3 = baja3_sintetica()
        cat = catalogo_sintetico("x", [1, 2, 3], 0.25, {"CONTINUA": 1, "BAJA+1": 0.5, "BAJA+2": 1, "BAJA+3": 0.5}, True)
        vistos, real = [], F.lgb.train

        def espia(params, ds, **kw):
            b = real(params, ds, **kw)
            vistos.append((params["seed"], ds.get_field("label"), ds.get_field("weight"), ds.used_indices))
            return b
        with tempfile.TemporaryDirectory() as d, mock.patch.object(F.lgb, "train", side_effect=espia):
            hechos = F.entrenar(F.plan(cat), X, clase, nombres, Path(d), hilos=1, b3=b3)
        self.assertEqual(len(vistos), 3)
        for (semilla, label, w, usadas), h in zip(vistos, hechos):
            usadas = np.asarray(usadas)
            esperadas, _ = F.muestra_continua(np.where(b3, 3, clase), 0.25, semilla)
            np.testing.assert_array_equal(usadas, esperadas)
            self.assertEqual(h["muestra"]["sha256_filas"], F.huella_filas(esperadas))
            c, es_b3 = clase[usadas], b3[usadas]
            self.assertTrue(np.allclose(w[(c == 0) & ~es_b3], 4.0))    # CONTINUA conservada: 1/f
            self.assertTrue(np.allclose(w[c == 1], 0.5))               # BAJA+1
            self.assertTrue(np.allclose(w[c == 2], 1.0))               # BAJA+2
            self.assertTrue(np.allclose(w[es_b3], 0.5))                # BAJA+3
            np.testing.assert_array_equal(label, ((c > 0) | es_b3).astype("float32"))
        self.assertEqual(len({h["muestra"]["sha256_filas"] for h in hechos}), 3)


def catalogo_sintetico(nombre, semillas, fraccion=None, pesos=None, baja3=False, rondas=5) -> dict:
    e = {"id": f"bin_{nombre}", "objetivo": "binary", "num_class": None, "columna_score": None,
         "params": {**PARAMS_M, "feature_fraction": 0.5}, "rondas": rondas,   # la semilla cambia el modelo
         "modelos": [{"semilla": s, "archivo": f"bin_{nombre}/semilla_{s}.txt", "sha256": None} for s in semillas]}
    if fraccion:
        e["muestreo_continua"] = {"fraccion": fraccion, "peso": 1 / fraccion}
    if pesos:
        e["pesos_clase"] = pesos
    if baja3:
        e["baja3"] = {"meses": [201903], "sha256": "s" * 64, "filas": {}}
    return {"tratamiento": "ultimo_valor", "target_version": 2, "estrategias": [e]}


def predictores_sinteticos(nombres):
    """La lista de variables de los modelos sintéticos en lugar de las 760: la fábrica la anota en el manifiesto y el
    evaluador comprueba que cada modelo tiene esos nombres, en ese orden (V01, PLAN_PRUEBAS § 38)."""
    lista = {"predictores": [[c, "DOUBLE"] for c in nombres], "sha256_nombres": K.sha_lista(list(nombres))}
    return mock.patch.object(K, "predictores", lambda cat=None: lista)


class TestR02Completo(unittest.TestCase):
    """El experimento con otra referencia, de punta a punta, con modelos LightGBM chicos y un mes sintético por
    pliegue. La referencia (cf01_m25) sortea filas y tiene sus 20 semillas y las 60 del pool; la fila 0b (cf01_m25_s2)
    y los brazos usan las 20 semillas nuevas; cf01 tiene 80 modelos con los mismos números de semilla que la
    referencia (como en el bucket) y se puntúa como descriptivo con los 20 primeros."""

    @classmethod
    def setUpClass(cls):
        from experimentos import r01_pliegues as R
        cls.R = R
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.base = Path(cls._tmp.name) / "base"
        cls.X, cls.clase, cls.pred, cls.b3 = baja3_sintetica()
        p05 = {"CONTINUA": 1, "BAJA+1": 0.5, "BAJA+2": 1}
        b305 = {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": 0.5}
        for d in PL.CUATRO_PLIEGUES:
            cls.fabricar(d, catalogo_sintetico("cf01_m25", SEMILLAS, 0.25), "cf01_m25")
            cls.fabricar(d, catalogo_sintetico("cf01", SEMILLAS, rondas=4), "cf01")
            cls.fabricar(d, catalogo_sintetico(FILA_0B, NUEVAS, 0.25), FILA_0B)
            cls.fabricar(d, catalogo_sintetico("cf01_m25_p05", NUEVAS, 0.25, p05), "cf01_m25_p05")
            cls.fabricar(d, catalogo_sintetico("cf01_m25_b305", NUEVAS, 0.25, b305, True), "cf01_m25_b305")
            cls.fabricar(d, catalogo_sintetico(COMBINADO, NUEVAS, 0.25, {**b305, "BAJA+1": 0.5}, True), COMBINADO)
            # un brazo mal fabricado: con las semillas del catálogo de la referencia
            cls.fabricar(d, catalogo_sintetico("viejas", SEMILLAS[:PL.TAM], 0.25, p05), "viejas")

    @classmethod
    def fabricar(cls, d, cat, nombre, base=None):
        carpeta = (base or cls.base) / str(d) / nombre
        hechos = F.entrenar(F.plan(cat), cls.X, cls.clase, cls.pred, carpeta, 1, b3=cls.b3)
        with predictores_sinteticos(cls.pred):
            man = F.manifiesto(cat, hechos, "cf01", meses=PL.train_de(d))
        (carpeta / f"estrategias_{nombre}.json").write_text(json.dumps(man), encoding="utf-8")
        (carpeta / f"fabrica_{nombre}.json").write_text(json.dumps({"resultado": hechos}), encoding="utf-8")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.etapa1, self.anterior = self.dir / "r02_etapa1.json", self.dir / "r01.json"
        # el resumen «de R01»: lo que dan sin controles cf01 (fila 0 de R01) y cf01_m25 (un brazo de R01)
        r = self.correr("--sin-controles", "--descriptivos", "cf01")
        self.anterior.write_text(json.dumps({
            "vigente_como_brazo": {"catalogo": "cf01", "metrica": r["descriptivos"]["cf01"]["metrica"]},
            "brazos": {"cf01_m25": {"metrica": r["vigente_como_brazo"]["metrica"]}}}), encoding="utf-8")

    def datos_falsos(self, pred, tratamiento, limpieza=None, relleno=None, meses=None, bloques=(), escala=None,
                     inyectar=None):
        (d,) = meses
        return {d: (self.X, self.clase, np.arange(len(self.clase)))}, {}

    def correr(self, *extra, modelos=None):
        R = self.R
        self.salida = salida = self.dir / "r02.json"
        salida.unlink(missing_ok=True)
        parches = [mock.patch.object(R.CF, "datos", self.datos_falsos), mock.patch("builtins.print"),
                   mock.patch.object(PL.ruido_nulo, "__defaults__", (PL.TAM, 20, 1)),   # 20 sorteos
                   mock.patch.dict(R.ETAPA_1, {"cf01_m25": self.etapa1}),
                   mock.patch.dict(R.ANTERIOR, {"cf01_m25": self.anterior}),
                   # los catálogos versionados no son los de estos modelos sintéticos, ni cf01_cortes.json
                   mock.patch.object(R, "modelos_publicados", lambda n, man: None if n != "cf01_m25" else True),
                   mock.patch.object(R, "reproduce_cf01", lambda *a: {"ok": True}),
                   predictores_sinteticos(self.pred)]
        with contextlib.ExitStack() as pila:
            for p in parches:
                pila.enter_context(p)
            R.main(["--modelos", str(modelos or self.base), "--referencia", "cf01_m25", "--hilos", "1",
                    "--salida", str(salida), "--experimento", "r02_pliegues", "--protocolo", "PLAN_PRUEBAS.md § 39",
                    *extra])
        return json.loads(salida.read_text(encoding="utf-8"))

    def etapa_1(self):
        r = self.correr()
        self.etapa1.write_text(json.dumps(r), encoding="utf-8")
        return r

    def etapa_2(self, *brazos, **kw):
        return self.correr("--nulo-brazos", FILA_0B, "--brazos", *brazos, **kw)

    def test_etapa_1_con_sus_controles(self):
        r = self.etapa_1()
        self.assertEqual((r["experimento"], r["protocolo"], r["referencia"]),
                         ("r02_pliegues", "PLAN_PRUEBAS.md § 39", "cf01_m25"))
        self.assertEqual(r["vigente_como_brazo"]["catalogo"], "cf01_m25")
        self.assertEqual((r["brazos"], r["descriptivos"]), ({}, {}))
        c = r["controles"]
        self.assertTrue(c["semillas_del_protocolo"])
        self.assertEqual(c["modelos_publicados"], {"cf01_m25": True})
        self.assertEqual(c["muestras_distintas"], {str(d): {"del_pool": 60, "con_huella": 60, "distintas": 60,
                                                            "ok": True} for d in PL.CUATRO_PLIEGUES})
        self.assertNotIn("nulo_de_los_brazos", r)          # la fila 0b es de la etapa 2
        self.assertEqual(c["igual_a_la_medicion_anterior"]["catalogos"], {"cf01_m25": True})
        self.assertNotIn("reproduce_cf01_cortes", c)       # cf01 no se puntúa en la etapa 1 de R02
        self.assertNotIn("nulo_igual_a_la_etapa_1", c)     # es la etapa 1

    def test_etapa_2_con_los_dos_brazos_y_cf01_descriptivo(self):
        r1 = self.etapa_1()
        r = self.etapa_2(*BRAZOS, "--descriptivos", "cf01")
        self.assertEqual(r["nulo"]["sigma"], r1["nulo"]["sigma"])
        f0, f0b = r["vigente_como_brazo"], r["nulo_de_los_brazos"]
        self.assertEqual((f0["catalogo"], f0b["catalogo"]), ("cf01_m25", FILA_0B))
        self.assertEqual(f0b["dentro_de_k_sigma"], abs(f0b["suma"]) <= 2 * r["nulo"]["sigma_suma"])
        self.assertNotIn("contra_vigente_mismas_semillas", f0b)
        compuerta = f0["dentro_de_k_sigma"] and f0b["dentro_de_k_sigma"]
        c = r["controles"]
        self.assertTrue(c["nulo_igual_a_la_etapa_1"]["ok"])
        self.assertEqual(c["igual_a_la_medicion_anterior"]["catalogos"], {"cf01_m25": True, "cf01": True})
        self.assertEqual(c["modelos_publicados"], {"cf01_m25": True, "cf01": None, FILA_0B: None,
                                                   **{b: None for b in BRAZOS}})
        self.assertTrue(c["semillas_del_protocolo"])
        self.assertEqual(c["reproduce_cf01_cortes"], {"ok": True})   # cf01 puntuado: su control corre
        for b in BRAZOS:
            x = r["brazos"][b]
            for d in PL.CUATRO_PLIEGUES:
                self.assertAlmostEqual(x["diferencia"][str(d)], x["metrica"][str(d)] - r["nulo"]["referencia"][str(d)])
            par = x["contra_vigente_mismas_semillas"]   # contra la fila 0b (mismas semillas), nunca contra la fila 0
            self.assertEqual((par["contra"], par["mismas_semillas"]), (FILA_0B, True))
            self.assertAlmostEqual(par["suma"], x["suma"] - f0b["suma"])
            self.assertNotIn("contra_el_mejor_componente", x)
            self.assertEqual(x["adoptable"], x["mejora"] and compuerta)
        d = r["descriptivos"]["cf01"]
        self.assertEqual((d["entra_en_la_regla"], d["adoptable"]), (False, False))
        self.assertNotIn("contra_vigente_mismas_semillas", d)
        self.assertAlmostEqual(d["suma"], sum(d["metrica"][str(m)] - r["nulo"]["referencia"][str(m)]
                                              for m in PL.CUATRO_PLIEGUES))
        self.assertNotIn("cf01", r["brazos"])

    def test_el_combinado_se_lee_contra_el_mejor_componente(self):
        self.etapa_1()
        r = self.etapa_2(*BRAZOS, COMBINADO)
        b = r["brazos"]
        c = b[COMBINADO]["contra_el_mejor_componente"]
        mejor = max(BRAZOS, key=lambda n: b[n]["suma"])
        self.assertEqual((c["componentes"], c["mejor_componente"]), (list(BRAZOS), mejor))
        self.assertAlmostEqual(c["suma"], b[COMBINADO]["suma"] - b[mejor]["suma"])
        self.assertEqual(c["componentes_que_no_mejoran"], [n for n in BRAZOS if not b[n]["mejora"]])
        if c["componentes_que_no_mejoran"]:
            self.assertFalse(b[COMBINADO]["adoptable"])
            self.assertIsNone(c["candidato"])
        if not b[COMBINADO]["adoptable"]:
            self.assertNotEqual(c["candidato"], COMBINADO)

    def test_el_combinado_no_se_puntua_sin_sus_componentes(self):
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as e:
            self.etapa_2(BRAZOS[0], COMBINADO)
        self.assertEqual(e.exception.code, 2)   # error de argumentos, antes de leer nada

    def test_los_brazos_no_se_puntuan_sin_la_fila_0b(self):
        self.etapa_1()
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as e:
            self.correr("--brazos", *BRAZOS)
        self.assertEqual(e.exception.code, 2)

    def test_un_brazo_con_las_semillas_del_catalogo_o_del_pool(self):
        self.etapa_1()
        with self.assertRaisesRegex(SystemExit, "viejas en 201906: no usa las semillas de la fila 0b"):
            self.etapa_2(BRAZOS[0], "viejas")
        otra = self.dir / "modelos"
        self.enlazar(otra)
        self.fabricar(201906, catalogo_sintetico("del_pool", [*NUEVAS[:19], SEMILLAS[25]], 0.25), "del_pool", base=otra)
        with self.assertRaisesRegex(SystemExit, "del_pool en 201906: usa semillas del pool"):
            self.etapa_2("del_pool", modelos=otra)

    def test_la_fila_0b_con_semillas_del_catalogo(self):
        self.etapa_1()
        with self.assertRaisesRegex(SystemExit, "usa semillas del catálogo de la referencia"):
            self.correr("--nulo-brazos", "viejas", "--brazos", *BRAZOS, "--sin-controles")

    def test_el_pool_en_otro_orden_en_un_pliegue_que_no_es_201908(self):
        otra, _ = self.copia_de_un_pliegue(201906)
        p = otra / "201906" / "cf01_m25" / "estrategias_cf01_m25.json"
        man = json.loads(p.read_text(encoding="utf-8"))
        m = man["estrategias"][0]["modelos"]
        m[30], m[31] = m[31], m[30]
        p.write_text(json.dumps(man), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, r"controles fallidos: \['semillas_del_protocolo'\]"):
            self.correr(modelos=otra)

    def test_comprobar_anterior_termina_antes_de_leer_modelos(self):
        with mock.patch.dict(self.R.ANTERIOR, {"cf01_m25": self.anterior}):
            self.assertEqual(self.R.main(["--referencia", "cf01_m25", "--comprobar-anterior",
                                          "--modelos", str(self.dir / "no_existe")]), 0)
            self.anterior.unlink()
            with self.assertRaisesRegex(SystemExit, "PR #40"):
                self.R.main(["--referencia", "cf01_m25", "--comprobar-anterior"])
        self.assertEqual(self.R.main(["--comprobar-anterior"]), 0)   # cf01 no tiene medición anterior

    def test_otra_referencia_no_escribe_el_resumen_de_r01(self):
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as e:
            self.R.main(["--modelos", str(self.base), "--referencia", "cf01_m25", "--sin-controles"])
        self.assertEqual(e.exception.code, 2)

    def test_metrica_distinta_de_la_medicion_anterior(self):
        r = json.loads(self.anterior.read_text(encoding="utf-8"))
        r["brazos"]["cf01_m25"]["metrica"]["201907"] += 1.0
        self.anterior.write_text(json.dumps(r), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "igual_a_la_medicion_anterior"):
            self.correr()
        self.assertFalse(self.salida.exists())   # con un control fallido no se escribe el resumen

    def test_la_medicion_anterior_no_trae_a_la_referencia(self):
        r = json.loads(self.anterior.read_text(encoding="utf-8"))
        r["brazos"] = {}   # el resumen de la etapa 1 de R01, sin brazos (main antes del PR #40)
        self.anterior.write_text(json.dumps(r), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "PR #40"):
            self.correr()

    def test_sin_la_etapa_1_escrita_o_con_otro_ruido_no_se_puntuan_brazos(self):
        with self.assertRaisesRegex(SystemExit, "etapa 1"):
            self.etapa_2(*BRAZOS)
        r1 = self.etapa_1()
        r1["nulo"]["sigma_suma"] *= 1.001
        self.etapa1.write_text(json.dumps(r1), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "nulo_igual_a_la_etapa_1"):
            self.etapa_2(*BRAZOS)

    def enlazar(self, otra, salvo=None):
        """Otra carpeta de modelos con todo enlazado a la base, salvo el pliegue `salvo` de la referencia."""
        for x in PL.CUATRO_PLIEGUES:
            (otra / str(x)).mkdir(parents=True)
            for c in (self.base / str(x)).iterdir():
                if (x, c.name) != (salvo, "cf01_m25"):
                    os.symlink(c, otra / str(x) / c.name)

    def copia_de_un_pliegue(self, d):
        """La carpeta de modelos con el pliegue d de la referencia copiado (para cambiarlo); el resto, enlazado."""
        otra = self.dir / "modelos"
        self.enlazar(otra, salvo=d)
        shutil.copytree(self.base / str(d) / "cf01_m25", otra / str(d) / "cf01_m25")
        return otra, otra / str(d) / "cf01_m25" / "fabrica_cf01_m25.json"

    def test_la_fabrica_relanzada_no_pasa_por_un_subconjunto(self):
        otra, informe = self.copia_de_un_pliegue(201906)
        rep = json.loads(informe.read_text(encoding="utf-8"))
        for h in rep["resultado"][40:50]:   # diez modelos del pool, como los deja una fábrica relanzada
            h["origen"] = "reanudado"
            del h["muestra"]
        informe.write_text(json.dumps(rep), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "10 modelos del pool sin huella .* la fábrica se relanzó"):
            self.correr(modelos=otra)

    def test_las_20_reutilizadas_no_necesitan_huella(self):
        otra, informe = self.copia_de_un_pliegue(201908)
        rep = json.loads(informe.read_text(encoding="utf-8"))
        for h in rep["resultado"][:PL.TAM]:   # las del catálogo, copiadas de R01: la fábrica las reanuda
            h["origen"] = "reanudado"
            del h["muestra"]
        informe.write_text(json.dumps(rep), encoding="utf-8")
        r = self.correr(modelos=otra)
        self.assertTrue(r["controles"]["muestras_distintas"]["201908"]["ok"])

    def test_dos_modelos_con_la_misma_muestra(self):
        otra, informe = self.copia_de_un_pliegue(201907)
        rep = json.loads(informe.read_text(encoding="utf-8"))
        rep["resultado"][30]["muestra"]["sha256_filas"] = rep["resultado"][31]["muestra"]["sha256_filas"]   # del pool
        informe.write_text(json.dumps(rep), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "muestras_distintas en 201907"):
            self.correr(modelos=otra)

    def test_sin_el_informe_de_la_fabrica(self):
        otra, informe = self.copia_de_un_pliegue(201909)
        informe.unlink()
        with self.assertRaisesRegex(SystemExit, "muestras_distintas en 201909"):
            self.correr(modelos=otra)


class TestLecturasR02(unittest.TestCase):
    """Las cuentas del brazo condicionado, a mano. Ruido: σ_d = 2 en cada pliegue y σ_S = 4 (umbral 8)."""
    NULO = {"referencia": {d: 100.0 for d in PL.CUATRO_PLIEGUES}, "sigma": {d: 2.0 for d in PL.CUATRO_PLIEGUES},
            "sigma_suma": 4.0}

    def setUp(self):
        from experimentos import r01_pliegues as R
        self.R = R

    def metrica(self, *dif):
        return {d: 100.0 + x for d, x in zip(PL.CUATRO_PLIEGUES, dif)}

    def leer(self, a, b, combinado, compuerta=True):
        """Las lecturas de los tres brazos como las deja main: la regla, la compuerta de las filas 0 y 0b y, después,
        los condicionados. Devuelve (lectura del combinado, su `contra_el_mejor_componente`)."""
        m = {BRAZOS[0]: self.metrica(*a), BRAZOS[1]: self.metrica(*b), COMBINADO: self.metrica(*combinado)}
        brazos = {n: self.R.lectura(n, m[n], self.NULO, self.NULO["referencia"], True) for n in m}
        for r in brazos.values():
            r["adoptable"] = r["adoptable"] and compuerta
        self.R.aplicar_condicionados(brazos, m, self.NULO)
        self.assertNotIn("contra_el_mejor_componente", brazos[BRAZOS[0]])
        return brazos[COMBINADO], brazos[COMBINADO]["contra_el_mejor_componente"]

    def test_agrega_y_el_combinado_es_adoptable(self):
        r, c = self.leer((3, 3, 3, 3), (4, 4, 4, 4), (7, 7, 7, 6))   # S = 12 y 16; el combinado, 27: 11 más que el mejor
        self.assertEqual((c["mejor_componente"], c["suma"], c["agrega"]), (BRAZOS[1], 11.0, True))
        self.assertEqual(c["diferencia"], {"201906": 3.0, "201907": 3.0, "201908": 3.0, "201909": 2.0})
        self.assertEqual((c["componentes_que_no_mejoran"], r["mejora"], r["adoptable"], c["candidato"]),
                         ([], True, True, COMBINADO))

    def test_no_agrega_y_el_candidato_es_el_mejor(self):
        r, c = self.leer((3, 3, 3, 3), (4, 4, 4, 4), (6, 6, 6, 6))   # 8 más que el mejor: no supera 2·σ_S = 8
        self.assertEqual((c["suma"], c["agrega"], r["adoptable"], c["candidato"]), (8.0, False, False, BRAZOS[1]))

    def test_un_pliegue_veta(self):
        r, c = self.leer((3, 3, 3, 3), (4, 4, 4, 4), (10, 10, 10, -1))   # suma +13, pero 201909 pierde 5 > 2·σ_d = 4
        self.assertEqual((c["agrega"], c["pliegues_que_vetan"], r["adoptable"], c["candidato"]),
                         (False, [201909], False, BRAZOS[1]))

    def test_un_componente_no_mejora(self):
        r, c = self.leer((1, 1, 1, 1), (4, 4, 4, 4), (9, 9, 9, 9))   # el primero suma 4 < 8: no debía fabricarse
        self.assertEqual((c["componentes_que_no_mejoran"], c["agrega"], r["adoptable"], c["candidato"]),
                         ([BRAZOS[0]], True, False, None))

    def test_con_una_fila_0_fuera_del_ruido_no_hay_candidato(self):
        r, c = self.leer((3, 3, 3, 3), (4, 4, 4, 4), (7, 7, 7, 6), compuerta=False)   # el caso que agrega, sin compuerta
        self.assertEqual((c["agrega"], r["adoptable"], c["candidato"]), (True, False, None))

    def test_puede_fabricarse(self):
        with tempfile.TemporaryDirectory() as d:
            res = Path(d) / "r02_pliegues.json"
            self.assertEqual(self.R.puede_fabricarse(BRAZOS[0], res), [])   # un brazo sin condición, siempre
            self.assertIn("falta", self.R.puede_fabricarse(COMBINADO, res)[0])
            res.write_text(json.dumps({"brazos": {BRAZOS[0]: {"mejora": True}}}), encoding="utf-8")
            self.assertEqual(self.R.puede_fabricarse(COMBINADO, res), [f"{BRAZOS[1]} no está en {self.R.mostrar(res)}"])
            res.write_text(json.dumps({"brazos": {BRAZOS[0]: {"mejora": True}, BRAZOS[1]: {"mejora": False}}}),
                           encoding="utf-8")
            self.assertEqual(self.R.puede_fabricarse(COMBINADO, res), [f"{BRAZOS[1]} no mejora"])
            with self.assertRaisesRegex(SystemExit, "no se fabrica"):
                self.R.main(["--puede-fabricarse", COMBINADO, "--salida", str(res)])
            res.write_text(json.dumps({"brazos": {b: {"mejora": True} for b in BRAZOS}}), encoding="utf-8")
            self.assertEqual(self.R.main(["--puede-fabricarse", COMBINADO, "--salida", str(res)]), 0)

    def test_la_fila_0b_esta_declarada(self):
        self.assertEqual(self.R.NULO_DE_BRAZOS, {"cf01_m25": FILA_0B})

    def test_publicados_con_tres_estados(self):
        versionado = K.cargar(K.archivo("cf01_m25"))
        self.assertTrue(self.R.modelos_publicados("cf01_m25", versionado))
        otro = json.loads(json.dumps(versionado))
        self.R.binario(otro)["modelos"][3]["sha256"] = "0" * 64
        self.assertFalse(self.R.modelos_publicados("cf01_m25", otro))
        self.assertIsNone(self.R.modelos_publicados("cf01_m25_p05", K.cargar(K.archivo("cf01_m25_p05"))))

    def test_la_etapa_1_es_de_la_referencia(self):
        self.assertEqual(self.R.ETAPA_1["cf01"].name, "r01_pliegues_etapa1.json")
        self.assertEqual(self.R.ETAPA_1["cf01_m25"].name, "r02_pliegues_etapa1.json")
        self.assertEqual(self.R.ANTERIOR["cf01_m25"], self.R.SALIDA)   # el resumen de R01, donde m25 fue un brazo
        nulo_r01 = json.loads(self.R.ETAPA_1["cf01"].read_text(encoding="utf-8"))["nulo"]
        nulo = {"sigma_suma": nulo_r01["sigma_suma"], **{k: {int(d): v for d, v in nulo_r01[k].items()}
                                                         for k in ("sigma", "referencia")}}
        self.assertTrue(self.R.nulo_de_la_etapa_1("cf01", nulo)["ok"])   # el control nuevo no cambia R01
        nulo["sigma"][201906] += 1.0
        self.assertFalse(self.R.nulo_de_la_etapa_1("cf01", nulo)["ok"])


class TestProtocoloR02(unittest.TestCase):
    """Lo que el § 39 declara es lo que tiene el código."""
    def test_constantes_y_nombres(self):
        from experimentos import r01_pliegues as R
        plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
        i = plan.index("## 39. R02")
        j = plan.find("\n## ", i + 1)
        sec = plan[i:] if j < 0 else plan[i:j]
        esperado = [f"`{n}`" for n in (*BRAZOS, COMBINADO, FILA_0B, "cf01_m25", "cf01")]
        esperado += ["–".join(map(str, PL.SEMILLAS_BRAZO)), "–".join(map(str, PL.SEMILLAS_POOL)),
                     "–".join(map(str, PL.SEMILLAS_NUEVAS)), "R01_NULO_BRAZOS=cf01_m25_s2", "R01_REUSAR=pliegues",
                     f"**{PL.TAM} semillas**", f"**{PL.POOL} semillas**", f"semilla {PL.SEMILLA_SORTEO}",
                     f"K = {PL.K:g}", "⌈0,020·n⌉", "⌈0,035·n⌉", *map(str, PL.CUATRO_PLIEGUES),
                     "R01_REFERENCIA=cf01_m25", "R01_NOMBRE=r02_pliegues", "R01_DESCRIPTIVOS=cf01",
                     "R01_PLIEGUES=r02/pliegues", "numpy.random.default_rng(semilla)"]
        self.assertEqual([x for x in esperado if x not in sec], [])
        self.assertEqual(list(R.CONDICIONADOS), [COMBINADO])
        # los porcentajes y factores del § 39 salen de la fórmula de la potencia
        sin_efecto = PL.potencia(0.0, 1.0)
        self.assertEqual((round(100 * sin_efecto, 1), round(200 * sin_efecto, 1)), (0.7, 1.4))
        for potencia, factor in ((0.5, 0.500), (0.8, 0.672), (0.9, 0.762)):
            self.assertAlmostEqual(PL.potencia(factor, 1.0), potencia, places=2)
        for sigma, potencia in ((5.72, 0.97), (7.44, 0.80), (8.58, 0.66), (10.0, 0.50)):
            self.assertAlmostEqual(PL.potencia(5.0, sigma), potencia, places=2)


@unittest.skipIf(os.name == "nt" or shutil.which("bash") is None, "necesita bash")
class TestComandosDeLaVM(unittest.TestCase):
    """scripts/r01_vm.sh y scripts/r02_vm.sh con python, gcloud y nproc falsos que solo anotan cómo los llamaron:
    sin variables, R01 hace lo de siempre; r02_vm.sh cambia la referencia, el resumen y la carpeta del bucket."""
    FALSO_PYTHON = """#!/usr/bin/env bash
echo "python $*" >> "$REGISTRO"
if [ "$1" = -c ]; then
  case "$2" in
    *tiene_publicados*) case "$3" in cf01|cf01_m25|cf01_p05) echo si ;; *) echo no ;; esac ;;
    *train_de*) case "$3" in 201906) echo 201903 201904 ;; 201908) echo 201903 201904 201905 201906 ;;
                *) echo 201903 201904 201905 ;; esac ;;
  esac
fi
case "$*" in *--puede-fabricarse*) [ -z "${NO_MEJORAN:-}" ] || { echo "no se fabrica" >&2; exit 1; } ;; esac
"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for nombre, texto in (("python", self.FALSO_PYTHON), ("gcloud", '#!/usr/bin/env bash\necho "gcloud $*" >> "$REGISTRO"\n'),
                              ("nproc", "#!/usr/bin/env bash\necho 8\n")):
            (self.dir / nombre).write_text(texto, encoding="utf-8")
            (self.dir / nombre).chmod(0o755)

    def correr(self, script, *args, codigo=0, **entorno):
        registro = self.dir / "registro.txt"
        registro.unlink(missing_ok=True)
        limpio = {k: v for k, v in os.environ.items() if not k.startswith("R01_")}
        env = {**limpio, "PATH": f"{self.dir}{os.pathsep}{os.environ['PATH']}", "REGISTRO": str(registro),
               "DMEYF_PYTHON": str(self.dir / "python"), "DMEYF_BUCKET": "gs://b", "DMEYF_PLIEGUES": str(self.dir / "pl"), **entorno}
        r = subprocess.run(["bash", str(RAIZ / "scripts" / script), *args], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, codigo, r.stdout + r.stderr)
        self.assertEqual("fin" in (r.stdout.splitlines() or [""])[-1], codigo == 0)
        if not registro.exists():
            return []
        return [l.replace(str(self.dir / "pl"), "/pl") for l in registro.read_text(encoding="utf-8").splitlines()
                if "legado/" not in l and "target" not in l]   # sin la cadena desde el crudo; /pl: la carpeta local

    def test_sintaxis(self):
        for s in ("r01_vm.sh", "r02_vm.sh"):
            self.assertEqual(subprocess.run(["bash", "-n", str(RAIZ / "scripts" / s)]).returncode, 0)

    def test_r01_sin_variables_es_el_de_siempre(self):
        pliegues = [f"gcloud storage rsync --recursive gs://b/pliegues/{d}/{c}/ /pl/{d}/{c}"
                    for d in PL.CUATRO_PLIEGUES for c in ("cf01",)]
        self.assertEqual(self.correr("r01_vm.sh", "nulo"), [
            "python -m experimentos.r01_pliegues --referencia cf01 --comprobar-anterior --salida "
            "resultados/r01_pliegues.json",   # cf01 no tiene medición anterior: no comprueba nada
            *pliegues,
            "python -m experimentos.r01_pliegues --modelos /pl --hilos 8 --referencia cf01 --salida "
            "resultados/r01_pliegues.json --experimento r01_pliegues --protocolo PLAN_PRUEBAS.md § 35",
            "gcloud storage cp resultados/r01_pliegues.json gs://b/r01/r01_pliegues_etapa1.json"])
        evaluar = self.correr("r01_vm.sh", "evaluar", "cf01_p05")
        evaluar = [l for l in evaluar if "tiene_publicados" not in l]   # el candado de V01 (publicados)
        self.assertEqual(evaluar[:8], [f"gcloud storage rsync --recursive gs://b/pliegues/{d}/{c}/ /pl/{d}/{c}"
                                       for d in PL.CUATRO_PLIEGUES for c in ("cf01", "cf01_p05")])
        self.assertEqual(evaluar[8:], [
            "python -m experimentos.r01_pliegues --modelos /pl --hilos 8 --referencia cf01 --brazos cf01_p05 "
            "--descriptivos --salida resultados/r01_pliegues.json --experimento r01_pliegues "
            "--protocolo PLAN_PRUEBAS.md § 35",
            "gcloud storage cp resultados/r01_pliegues.json gs://b/r01/r01_pliegues.json"])
        ref = self.correr("r01_vm.sh", "referencia-pliegue", "201908")
        self.assertIn("python -m pipeline_competencia02.catalogo copiar-publicados --catalogo cf01", " ".join(ref))
        self.assertIn("python -m entrenamiento.fabrica --catalogo cf01 --objetivo binary --semillas-extra 60 "
                      "--meses 201903 201904 201905 201906 --modelos /pl/201908/cf01 --hilos 8", ref)
        self.assertEqual(ref[-1], "gcloud storage rsync --recursive /pl/201908/cf01 gs://b/pliegues/201908/cf01/")

    def test_r02_cambia_la_referencia_el_resumen_y_la_carpeta(self):
        ref = self.correr("r02_vm.sh", "referencia-pliegue", "201908")
        # las 20 del catálogo se copian de la carpeta de R01 (no se entrenan ni se bajan del catálogo publicado)
        self.assertIn("gcloud storage rsync --recursive gs://b/pliegues/201908/cf01_m25/ ", " ".join(ref))
        self.assertIn("python -m pipeline_competencia02.catalogo copiar-de-pliegue --catalogo cf01_m25 --origen",
                      " ".join(ref))
        self.assertIn("--destino /pl/201908/cf01_m25 --meses 201903 201904 201905 201906", " ".join(ref))
        self.assertFalse([l for l in ref if "gs://b/catalogo" in l or "copiar-publicados" in l])
        self.assertIn("python -m entrenamiento.fabrica --catalogo cf01_m25 --objetivo binary --semillas-extra 60 "
                      "--meses 201903 201904 201905 201906 --modelos /pl/201908/cf01_m25 --hilos 8", ref)
        self.assertEqual(ref[-1],
                         "gcloud storage rsync --recursive /pl/201908/cf01_m25 gs://b/r02/pliegues/201908/cf01_m25/")
        self.assertFalse([l for l in ref if l.split()[-1].startswith("gs://b/pliegues/")])   # en la de R01 no se escribe

        nulo = self.correr("r02_vm.sh", "nulo")
        self.assertEqual(nulo[0], "python -m experimentos.r01_pliegues --referencia cf01_m25 --comprobar-anterior "
                                  "--salida resultados/r02_pliegues.json")   # antes de bajar nada
        self.assertEqual(nulo[-2:], [
            "python -m experimentos.r01_pliegues --modelos /pl --hilos 8 --referencia cf01_m25 --salida "
            "resultados/r02_pliegues.json --experimento r02_pliegues --protocolo PLAN_PRUEBAS.md § 39",
            "gcloud storage cp resultados/r02_pliegues.json gs://b/r02/r02_pliegues_etapa1.json"])

        brazos = self.correr("r02_vm.sh", "brazos", "cf01_m25_p05")
        self.assertFalse([l for l in brazos if "copiar-publicados" in l or "gs://b/catalogo" in l])   # se entrena en 201908
        self.assertEqual(sum("entrenamiento.fabrica --catalogo cf01_m25_p05" in l and "--semillas-extra 0" in l
                             for l in brazos), 4)
        self.assertEqual([l for l in brazos if l.startswith("gcloud")],
                         [f"gcloud storage rsync --recursive /pl/{d}/cf01_m25_p05 gs://b/r02/pliegues/{d}/cf01_m25_p05/"
                          for d in PL.CUATRO_PLIEGUES])

        evaluar = self.correr("r02_vm.sh", "evaluar", *BRAZOS)
        evaluar = [l for l in evaluar if "tiene_publicados" not in l]   # el candado de V01 (publicados)
        self.assertEqual(evaluar[:16], [f"gcloud storage rsync --recursive gs://b/r02/pliegues/{d}/{c}/ /pl/{d}/{c}"
                                        for d in PL.CUATRO_PLIEGUES for c in ("cf01_m25", FILA_0B, *BRAZOS)])
        self.assertEqual(evaluar[16:20], [f"gcloud storage rsync --recursive gs://b/pliegues/{d}/cf01/ /pl/{d}/cf01"
                                          for d in PL.CUATRO_PLIEGUES])   # cf01, de la carpeta de R01, solo lectura
        self.assertEqual(evaluar[20:], [
            "python -m experimentos.r01_pliegues --modelos /pl --hilos 8 --referencia cf01_m25 --brazos "
            "cf01_m25_p05 cf01_m25_b305 --nulo-brazos cf01_m25_s2 --descriptivos cf01 --salida resultados/r02_pliegues.json "
            "--experimento r02_pliegues --protocolo PLAN_PRUEBAS.md § 39",
            "gcloud storage cp resultados/r02_pliegues.json gs://b/r02/r02_pliegues.json"])

        paso3 = self.correr("r02_vm.sh", "evaluar", *BRAZOS, COMBINADO, R01_NOMBRE="r02_combinado")
        self.assertIn("--salida resultados/r02_combinado.json --experimento r02_combinado", paso3[-2])
        self.assertEqual(paso3[-1], "gcloud storage cp resultados/r02_combinado.json gs://b/r02/r02_combinado.json")

    def test_el_combinado_no_se_fabrica_si_la_etapa_2_no_lo_habilita(self):
        negado = self.correr("r02_vm.sh", "brazos", COMBINADO, codigo=1, NO_MEJORAN="1")
        self.assertEqual(negado, ["python -m experimentos.r01_pliegues --puede-fabricarse cf01_m25_p05_b305 --salida "
                                  "resultados/r02_pliegues.json"])   # ni prepara datos ni entrena
        habilitado = self.correr("r02_vm.sh", "brazos", COMBINADO)
        self.assertEqual(sum("entrenamiento.fabrica --catalogo cf01_m25_p05_b305" in l for l in habilitado), 4)
        forzado = self.correr("r02_vm.sh", "brazos", COMBINADO, NO_MEJORAN="1", R01_FORZAR="1")
        self.assertFalse([l for l in forzado if "--puede-fabricarse" in l])
        self.assertEqual(sum("entrenamiento.fabrica --catalogo cf01_m25_p05_b305" in l for l in forzado), 4)

    def test_otra_referencia_con_el_nombre_o_la_carpeta_de_r01(self):
        for entorno in ({}, {"R01_NOMBRE": "r02_pliegues"}, {"R01_PLIEGUES": "r02/pliegues"}):
            self.assertEqual(self.correr("r01_vm.sh", "nulo", codigo=2, R01_REFERENCIA="cf01_m25", **entorno), [])


if __name__ == "__main__":
    unittest.main()
