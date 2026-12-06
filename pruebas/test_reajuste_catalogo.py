"""reajuste-mensual, grupo 4: la receta de reajuste en el catálogo (catalogo.validar, derivar_reajuste y cf01_rj).

python -m unittest pruebas.test_reajuste_catalogo -v
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.comun import ROL_ALTERNATIVA, ROL_OFICIAL

RAIZ = Path(__file__).resolve().parents[1]


def cargar(nombre: str) -> dict:
    return json.loads((RAIZ / "catalogo" / f"estrategias_{nombre}.json").read_text(encoding="utf-8"))


class TestCatalogoConReajuste(unittest.TestCase):
    def setUp(self):
        self.cat = cargar("cf01_rj")
        self.rj = self.cat["estrategias"][-1]

    def rechaza(self, texto: str):
        with self.assertRaises(ValueError) as e:
            K.validar(self.cat)
        self.assertIn(texto, str(e.exception))

    def test_cf01_rj_valida_y_es_cf01_mas_la_receta(self):
        K.validar(self.cat)
        cf01 = cargar("cf01")
        # las estáticas, con los archivos, las huellas y los cortes de cf01
        self.assertEqual(self.cat["estrategias"][:-1], cf01["estrategias"])
        self.assertEqual(self.cat["tratamiento"], cf01["tratamiento"])
        self.assertTrue(K.es_reajuste(self.rj))
        self.assertFalse(any(K.es_reajuste(e) for e in cf01["estrategias"]))
        self.assertEqual((self.rj["rol"], self.rj["modelos"], self.rj["objetivo"]), (ROL_ALTERNATIVA, [], "binary"))

    def test_receta_completa_con_la_fuente_de_cada_campo(self):
        binario = self.cat["estrategias"][0]
        r = self.rj["receta"]
        self.assertEqual((r["params"], r["rondas"]), (binario["params"], binario["rondas"]))
        self.assertEqual(r["semillas"], [m["semilla"] for m in binario["modelos"][:len(r["semillas"])]])
        self.assertGreaterEqual(len(r["semillas"]), K.REAJUSTE_MIN_SEMILLAS)
        self.assertEqual(r["ventana"], {"primer_mes": 201903, "max_meses": 5, "ultimo": "M-2"})
        self.assertIsNone(r["muestreo_continua"])
        self.assertGreater(r["plazo_s"], 0)
        self.assertLess(r["plazo_s"], 900)
        for campo in ("params y rondas", "semillas", "ventana", "muestreo_continua", "plazo_s"):
            self.assertIn(campo, r["fuentes"])
        self.assertIn("PROVISORIO", r["tiempo"]["estado"])   # hasta medir en la VM (tareas 2.1 y 8.2)
        # corte heredado: dice de quién y que no se volvió a derivar
        c = self.rj["corte"]
        self.assertEqual((c["heredado_de"], c["fraccion"]), (binario["id"], binario["corte"]["fraccion"]))
        self.assertIn("no se volvió a derivar", c["nota"])

    def test_reajuste_recomendada_se_rechaza(self):
        self.cat["estrategias"][0]["rol"] = ROL_ALTERNATIVA
        self.rj["rol"] = ROL_OFICIAL
        self.rechaza("no puede ser la recomendada")

    def test_reajuste_primera_alternativa_se_rechaza(self):
        e = self.cat["estrategias"]
        self.cat["estrategias"] = [e[0], e[2], e[1]]
        self.rechaza("la primera alternativa no puede ser de reajuste")

    def test_reajuste_con_bloques_de_variables_se_rechaza(self):
        self.cat["variables"] = {"bloques": ["tendencia"]}   # las variables guardadas para el reajuste son las 760
        self.rechaza("bloques de variables no puede traer una estrategia de reajuste")

    def test_receta_incompleta_nombra_el_campo(self):
        for campo in K.CAMPOS_RECETA:
            with self.subTest(campo):
                self.cat = cargar("cf01_rj")
                del self.cat["estrategias"][-1]["receta"][campo]
                self.rechaza(f"le falta el campo {campo}")
        for campo in K.CAMPOS_VENTANA:
            with self.subTest(campo):
                self.cat = cargar("cf01_rj")
                del self.cat["estrategias"][-1]["receta"]["ventana"][campo]
                self.rechaza(f"le falta el campo ventana.{campo}")
        self.cat = cargar("cf01_rj")
        del self.cat["estrategias"][-1]["receta"]
        self.rechaza("falta el campo receta")
        self.cat = cargar("cf01_rj")
        del self.cat["estrategias"][-1]["corte"]["heredado_de"]
        self.rechaza("al corte le falta el campo heredado_de")

    def test_otros_rechazos(self):
        casos = (
            (lambda e: e["receta"].update(muestreo_continua={"fraccion": 0.25}), "todas las filas"),
            (lambda e: e["receta"]["ventana"].update(ultimo="M-1"), "termina en M-2"),
            (lambda e: e["receta"].update(semillas=[]), "al menos una semilla"),
            (lambda e: e["receta"].update(semillas=[1, 2, 3]), "las primeras de binario_cf01_20s"),
            (lambda e: e["receta"].update(plazo_s=-1), "plazo_s"),
            (lambda e: e["receta"].update(rondas=500), "los hiperparámetros y las rondas de la receta son los de"),
            (lambda e: e["receta"].update(params={**e["receta"]["params"], "num_leaves": 31}), "sin búsqueda"),
            (lambda e: e["receta"]["ventana"].update(primer_mes=201901), "primer_mes es un mes (yyyymm) desde 201903"),
            (lambda e: e["receta"]["ventana"].update(primer_mes="201903"), "primer_mes es un mes"),
            (lambda e: e["receta"]["ventana"].update(primer_mes=201913), "primer_mes es un mes"),
            (lambda e: e["receta"]["ventana"].update(max_meses=0), "entre 1 y 12 meses"),
            (lambda e: e["receta"]["ventana"].update(max_meses=28), "entre 1 y 12 meses"),
            (lambda e: e["receta"].update(plazo_s=900), "sin llegar a él"),
            (lambda e: e.update(modelos=[{"semilla": 1}]), "no trae modelos"),
            (lambda e: e.update(objetivo="multiclass"), "solo está definido para el objetivo binario"),
            (lambda e: e["corte"].update(fraccion=0.03), "el corte se hereda"),
            (lambda e: e["corte"].update(heredado_de="otra"), "el corte se hereda"),
        )
        for cambiar, texto in casos:
            with self.subTest(texto):
                self.cat = cargar("cf01_rj")
                cambiar(self.cat["estrategias"][-1])
                self.rechaza(texto)

    def test_derivar_con_otras_semillas_y_otro_plazo_sin_tocar_codigo(self):
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "estrategias_cf01_rj.json"
            spec = {**K.CATALOGOS["cf01_rj"], "archivo": destino}
            with mock.patch.dict(K.CATALOGOS, {"cf01_rj": spec}):
                cat = K.derivar_reajuste("cf01_rj", semillas=5, plazo_s=600)
                r = cat["estrategias"][-1]["receta"]
                self.assertEqual((len(r["semillas"]), r["plazo_s"]), (5, 600))
                self.assertEqual(json.loads(destino.read_text(encoding="utf-8")), cat)
                for n in (K.REAJUSTE_MIN_SEMILLAS - 1, 21):   # menos de 5 no sigue sin otra decisión
                    with self.assertRaises(ValueError):
                        K.derivar_reajuste("cf01_rj", semillas=n)
                # sin argumentos, el versionado (salvo la fecha)
                sin_fecha = lambda c: {k: v for k, v in c.items() if k != "creado"}  # noqa: E731
                self.assertEqual(sin_fecha(K.derivar_reajuste("cf01_rj")), sin_fecha(cargar("cf01_rj")))

    def test_los_modelos_de_cf01_rj_son_los_de_cf01(self):
        # verificar recorre los modelos del manifiesto: los 40 de cf01 y ninguno del reajuste
        with tempfile.TemporaryDirectory() as tmp:
            malos = K.verificar(Path(tmp), "cf01_rj")
        self.assertEqual(len(malos), 40)
        self.assertEqual(K.CATALOGOS["cf01_rj"]["modelos_de"], "cf01")
        with mock.patch.object(K.subprocess, "run") as run, tempfile.TemporaryDirectory() as tmp:
            K.bajar("cf01_rj", Path(tmp))
        self.assertEqual([c[0][0][4] for c in run.call_args_list[1:]],   # solo las carpetas de su manifiesto, de cf01
                         [f"{K.BUCKET}/catalogo/cf01/binario_cf01_20s/", f"{K.BUCKET}/catalogo/cf01/multiclase_p1_cf01_20s/"])

    def test_sin_tipo_es_estatica(self):
        e = copy.deepcopy(self.rj)
        del e["tipo"]
        self.assertFalse(K.es_reajuste(e))


if __name__ == "__main__":
    unittest.main()
