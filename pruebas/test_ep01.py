"""EP01, dos modelos combinados por rangos (PLAN_PRUEBAS.md § 45), con datos sintéticos: los catálogos de los
segundos modelos, el rango y la combinación con ejemplos hechos a mano, la regla de recomendación, el experimento de
punta a punta con sus controles (cada uno termina con error cuando falla), los comandos de la VM con programas falsos
y que el § 45 dice las constantes del código."""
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
from pruebas import test_r02 as R02
from pruebas.test_fabrica import PARAMS_M, datos

RAIZ = Path(__file__).resolve().parents[1]
SEMILLAS = list(range(PL.SEMILLAS_BRAZO[0], PL.SEMILLAS_POOL[1] + 1))   # las 20 del catálogo y las 60 del pool
NUEVAS = list(range(PL.SEMILLAS_NUEVAS[0], PL.SEMILLAS_NUEVAS[1] + 1))  # las de la fila 0b y los segundos modelos


class TestCatalogosEP01(unittest.TestCase):
    def setUp(self):
        self.base = K.cargar(K.archivo("cf01_m25"))
        self.mc = K.cargar(K.archivo("cf01_m25_s2mc"))
        self.z = K.cargar(K.archivo("cf01_m25_z"))

    def test_multiclase_con_las_semillas_de_la_fila_0b(self):
        bin_base, mc_base = self.base["estrategias"]
        binario, multi = self.mc["estrategias"]
        self.assertEqual(binario, bin_base)   # el binario es el de cf01_m25: no se fabrica
        self.assertEqual(multi["objetivo"], "multiclass")
        self.assertEqual(multi["columna_score"], 2)
        self.assertEqual([m["semilla"] for m in multi["modelos"]], NUEVAS)
        self.assertFalse(any(m["sha256"] for m in multi["modelos"]))
        self.assertEqual(multi["muestreo_continua"], mc_base["muestreo_continua"])
        self.assertEqual((multi["params"], multi["rondas"]), (mc_base["params"], mc_base["rondas"]))
        self.assertEqual(K.escala(self.mc), "ninguna")

    def test_cero_fijo_con_la_escala_y_las_semillas_de_la_fila_0b(self):
        self.assertEqual(K.escala(self.z), "rango_cero_fijo")
        self.assertEqual(K.bloques(self.z), ())
        self.assertEqual(K.predictores(self.z)["sha256_nombres"], K.predictores(self.base)["sha256_nombres"])
        for e, b in zip(self.z["estrategias"], self.base["estrategias"]):
            self.assertEqual([m["semilla"] for m in e["modelos"]], NUEVAS)
            self.assertFalse(any(m["sha256"] for m in e["modelos"]))
            self.assertEqual((e["params"], e["muestreo_continua"]), (b["params"], b["muestreo_continua"]))

    def test_la_fabrica_y_la_preparacion_los_aceptan(self):
        for cat in (self.mc, self.z):
            K.validar(cat)
            self.assertEqual(len(F.plan(cat)), 40)
        self.assertFalse(K.tiene_publicados("cf01_m25_s2mc", "multiclass"))
        self.assertTrue(K.tiene_publicados("cf01_m25_s2mc", "binary"))   # el de cf01_m25
        self.assertFalse(K.tiene_publicados("cf01_m25_z"))


class TestRangos(unittest.TestCase):
    def setUp(self):
        from experimentos import ep01_podio as EP
        self.EP = EP

    def test_combinacion_conocida(self):
        a, b = np.array([0.1, 0.4, 0.3, 0.2]), np.array([0.8, 0.2, 0.6, 0.4])
        np.testing.assert_allclose(self.EP.rango(a), [0.25, 1, 0.75, 0.5])
        np.testing.assert_allclose(self.EP.rango(b), [1, 0.25, 0.75, 0.5])
        np.testing.assert_allclose(self.EP.combinar(a, b), [0.625, 0.625, 0.75, 0.5])

    def test_empates_promediados_y_escala_que_no_importa(self):
        np.testing.assert_allclose(self.EP.rango(np.array([5.0, 1.0, 5.0, 3.0])), [0.875, 0.25, 0.875, 0.5])
        a = np.array([0.3, 0.1, 0.2])
        np.testing.assert_allclose(self.EP.combinar(a, a / 100), self.EP.rango(a))   # el rango no ve la escala

    def test_rango_de_semillas(self):
        P_ = np.array([[0.1, 0.2, 0.3], [0.3, 0.2, 0.1]])
        np.testing.assert_allclose(self.EP.rango_de_semillas(P_), [2 / 3, 2 / 3, 2 / 3])

    def test_recomendacion(self):
        rec = self.EP.recomendado
        self.assertTrue(rec("rango_bm", True, -5e6))    # no agrega modelos: S40 es descriptivo
        self.assertFalse(rec("rango_bz", True, -5e6))   # agrega 20 modelos: tiene que ganarle a 40 semillas
        self.assertTrue(rec("rango_bz", True, 1.0))
        self.assertFalse(rec("rango_bm", False, 5e6))


def catalogo(nombre, semillas, objetivo="binary", fraccion=0.25, escala=None) -> dict:
    e = {"id": f"{objetivo}_{nombre}", "objetivo": objetivo, "num_class": 3 if objetivo == "multiclass" else None,
         "columna_score": 2 if objetivo == "multiclass" else None, "params": {**PARAMS_M, "feature_fraction": 0.5},
         "rondas": 5, "muestreo_continua": {"fraccion": fraccion, "peso": 1 / fraccion},
         "modelos": [{"semilla": s, "archivo": f"{objetivo}_{nombre}/semilla_{s}.txt", "sha256": None}
                     for s in semillas]}
    return {"tratamiento": "ultimo_valor", "target_version": 2, "estrategias": [e],
            **({"variables": {"escala": escala}} if escala else {})}


class TestEP01Completo(unittest.TestCase):
    """El experimento de punta a punta con modelos LightGBM chicos y un mes sintético por pliegue: la referencia con
    80 semillas, la fila 0b y los dos segundos modelos con las 20 nuevas. Primero sin controles, para escribir los
    resúmenes «de R02» (etapa 1 y etapa 2) con los que después se comprueba."""

    @classmethod
    def setUpClass(cls):
        from experimentos import ep01_podio as EP
        cls.EP = EP
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.base = Path(cls._tmp.name) / "pliegues"
        cls.X, cls.clase, cls.pred = datos()
        for d in PL.CUATRO_PLIEGUES:
            cls.fabricar(d, "cf01_m25", catalogo("cf01_m25", SEMILLAS))
            cls.fabricar(d, "cf01_m25_s2", catalogo("cf01_m25_s2", NUEVAS))
            cls.fabricar(d, "cf01_m25_s2mc", catalogo("cf01_m25_s2mc", NUEVAS, "multiclass"))
            cls.fabricar(d, "cf01_m25_z", catalogo("cf01_m25_z", NUEVAS, escala="rango_cero_fijo"))
        cls.dir = Path(cls._tmp.name)
        cls.etapa1, cls.r02 = cls.dir / "r02_etapa1.json", cls.dir / "r02.json"
        r = cls.correr_en(cls.base, cls.dir / "sin.json", "--sin-controles")
        cls.etapa1.write_text(json.dumps({"nulo": r["nulo"]}), encoding="utf-8")
        cls.r02.write_text(json.dumps({"vigente_como_brazo": {"metrica": r["filas_0"]["fila_0"]["metrica"]},
                                       "nulo_de_los_brazos": {"metrica": r["filas_0"]["fila_0b"]["metrica"]}}),
                           encoding="utf-8")

    @classmethod
    def fabricar(cls, d, nombre, cat, base=None):
        carpeta = (base or cls.base) / str(d) / nombre
        hechos = F.entrenar(F.plan(cat), cls.X, cls.clase, cls.pred, carpeta, 1)
        with R02.predictores_sinteticos(cls.pred):
            man = F.manifiesto(cat, hechos, "cf01", meses=PL.train_de(d))
        (carpeta / f"estrategias_{nombre}.json").write_text(json.dumps(man), encoding="utf-8")
        (carpeta / f"fabrica_{nombre}.json").write_text(json.dumps({"resultado": hechos}), encoding="utf-8")

    @classmethod
    def correr_en(cls, modelos, salida, *extra, anterior=None):
        EP, pedidas = cls.EP, []

        def datos_falsos(pred, tratamiento, limpieza=None, relleno=None, meses=None, bloques=(), escala=None,
                         inyectar=None):
            pedidas.append(escala)
            (d,) = meses
            return {d: (cls.X, cls.clase, np.arange(len(cls.clase)))}, {}
        parches = [mock.patch.object(EP.R.CF, "datos", datos_falsos), mock.patch("builtins.print"),
                   mock.patch.object(PL.ruido_nulo, "__defaults__", (PL.TAM, 20, 1)),   # 20 sorteos
                   mock.patch.object(EP.referencia_de, "__defaults__", (EP.TAM_40, 20, 1)),
                   mock.patch.dict(EP.R.ETAPA_1, {"cf01_m25": cls.etapa1}),
                   mock.patch.object(EP, "ANTERIOR", anterior or cls.r02),
                   R02.predictores_sinteticos(cls.pred)]
        with contextlib.ExitStack() as pila:
            for p in parches:
                pila.enter_context(p)
            EP.main(["--modelos", str(modelos), "--hilos", "1", "--salida", str(salida), *extra])
        cls.escalas_pedidas = pedidas
        return json.loads(Path(salida).read_text(encoding="utf-8"))

    def correr(self, *extra, modelos=None, anterior=None):
        return self.correr_en(modelos or self.base, self.dir / "ep01.json", *extra, anterior=anterior)

    def copia(self, cambiar: dict) -> Path:
        """Los pliegues enlazados, con `cambiar` = {catálogo: catálogo sintético} fabricado en su lugar."""
        otra = Path(tempfile.mkdtemp(dir=self.dir))
        for d in PL.CUATRO_PLIEGUES:
            for c in ("cf01_m25", "cf01_m25_s2", "cf01_m25_s2mc", "cf01_m25_z"):
                if c in cambiar:
                    self.fabricar(d, c, cambiar[c], base=otra)
                else:
                    (otra / str(d)).mkdir(exist_ok=True)
                    (otra / str(d) / c).symlink_to(self.base / str(d) / c)
        return otra

    def test_de_punta_a_punta_con_sus_controles(self):
        r = self.correr()
        self.assertEqual((r["experimento"], r["protocolo"], r["referencia"], r["fila_0b"]),
                         ("ep01_podio", "PLAN_PRUEBAS.md § 45", "cf01_m25", "cf01_m25_s2"))
        self.assertTrue(r["controles"]["nulo_igual_a_la_etapa_1"]["ok"])
        self.assertTrue(r["controles"]["igual_a_r02"]["ok"])
        self.assertTrue(r["controles"]["semillas_del_protocolo"])
        self.assertEqual(len(r["controles"]["mismas_filas"]), 8)    # dos segundos modelos × cuatro pliegues
        self.assertTrue(all(r["controles"]["mismas_filas"].values()))
        self.assertIn("rango_cero_fijo", self.escalas_pedidas)       # el de cero fijo pidió sus propias variables
        self.assertEqual(set(r["brazos"]), {"rango_bm", "rango_bz"})
        self.assertEqual(set(r["descriptivos"]), {"multiclase", "cero_fijo", "rango_de_semillas"})
        self.assertEqual(set(r["referencia_40"]), {str(d) for d in PL.CUATRO_PLIEGUES})
        for k, b in r["brazos"].items():
            self.assertEqual(b["contra_vigente_mismas_semillas"]["contra"], "cf01_m25_s2")
            self.assertAlmostEqual(b["contra_40_semillas"]["suma"],
                                   sum(b["metrica"][d] - r["referencia_40"][d] for d in b["metrica"]))
            self.assertEqual(b["recomendado"], self.EP.recomendado(k, b["adoptable"],
                                                                   b["contra_40_semillas"]["suma"]))
        self.assertFalse(any(x["adoptable"] for x in r["descriptivos"].values()))

    def test_metrica_distinta_de_r02(self):
        r02 = json.loads(self.r02.read_text(encoding="utf-8"))
        r02["nulo_de_los_brazos"]["metrica"]["201907"] += 1.0
        otro = self.dir / "r02_otro.json"
        otro.write_text(json.dumps(r02), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "igual_a_r02"):
            self.correr(anterior=otro)

    def test_segundo_modelo_con_otras_filas(self):
        otra = self.copia({"cf01_m25_s2mc": catalogo("cf01_m25_s2mc", NUEVAS, "multiclass", fraccion=0.5)})
        with self.assertRaisesRegex(SystemExit, "filas de cf01_m25_s2"):
            self.correr(modelos=otra)

    def test_segundo_modelo_con_otras_semillas(self):
        otra = self.copia({"cf01_m25_z": catalogo("cf01_m25_z", SEMILLAS[:PL.TAM], escala="rango_cero_fijo")})
        with self.assertRaisesRegex(SystemExit, "semillas"):
            self.correr(modelos=otra)

    def test_un_modelo_reanudado_no_tiene_huella(self):
        otra = self.copia({})
        d = PL.CUATRO_PLIEGUES[0]
        destino = otra / str(d) / "cf01_m25_z"
        destino.unlink()
        shutil.copytree(self.base / str(d) / "cf01_m25_z", destino)
        informe = destino / "fabrica_cf01_m25_z.json"
        hechos = json.loads(informe.read_text(encoding="utf-8"))
        hechos["resultado"][3]["origen"] = "reanudado"
        informe.write_text(json.dumps(hechos), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, str(NUEVAS[3])):
            self.correr(modelos=otra)


@unittest.skipIf(os.name == "nt" or shutil.which("bash") is None, "necesita bash")
class TestComandosEP01(unittest.TestCase):
    """scripts/ep01_vm.sh con los programas falsos de test_r02: fabrica cada segundo modelo con su objetivo en
    ep01/pliegues/, baja R02 y EP01 y mide; R01 y R02 siguen fabricando el binario."""
    FALSO_PYTHON = R02.TestComandosDeLaVM.FALSO_PYTHON
    setUp = R02.TestComandosDeLaVM.setUp
    correr = R02.TestComandosDeLaVM.correr

    def test_sintaxis(self):
        self.assertEqual(subprocess.run(["bash", "-n", str(RAIZ / "scripts" / "ep01_vm.sh")]).returncode, 0)

    def test_brazos(self):
        for c, objetivo in (("cf01_m25_s2mc", "multiclass"), ("cf01_m25_z", "binary")):
            lineas = self.correr("ep01_vm.sh", "brazo", c)
            publicados = [l for l in lineas if "tiene_publicados" in l]   # del objetivo que se fabrica
            self.assertTrue(publicados and all(l.endswith(f" {c} {objetivo}") for l in publicados), publicados)
            self.assertFalse([l for l in lineas if "copiar-publicados" in l or "gs://b/catalogo" in l])
            self.assertEqual(sum(f"entrenamiento.fabrica --catalogo {c} --objetivo {objetivo} --semillas-extra 0" in l
                                 for l in lineas), 4)
            self.assertEqual([l for l in lineas if l.startswith("gcloud")],
                             [f"gcloud storage rsync --recursive /pl/{d}/{c} gs://b/ep01/pliegues/{d}/{c}/"
                              for d in PL.CUATRO_PLIEGUES])
        self.assertEqual(self.correr("ep01_vm.sh", "brazo", "cf01_m25", codigo=2), [])

    def test_evaluar(self):
        lineas = self.correr("ep01_vm.sh", "evaluar")
        self.assertEqual(lineas[:-2], [f"gcloud storage rsync --recursive gs://b/{de}/pliegues/{d}/{c}/ /pl/{d}/{c}"
                                       for d in PL.CUATRO_PLIEGUES
                                       for de, c in (("r02", "cf01_m25"), ("r02", "cf01_m25_s2"),
                                                     ("ep01", "cf01_m25_s2mc"), ("ep01", "cf01_m25_z"))])
        self.assertEqual(lineas[-2:], [
            "python -m experimentos.ep01_podio --modelos /pl --hilos 8 --salida resultados/ep01_podio.json",
            "gcloud storage cp resultados/ep01_podio.json gs://b/ep01/ep01_podio.json"])


class TestProtocoloEP01(unittest.TestCase):
    def test_el_45_dice_las_constantes_del_codigo(self):
        r = subprocess.run([os.sys.executable, str(RAIZ / "scripts" / "verificar_ep01.py")], capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
