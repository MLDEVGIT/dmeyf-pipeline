"""M01 (experimentos/m01_muestreo.py): la regla del § 25 con cifras inventadas y, con la muestra chica
(DMEYF_MUESTRA_CONFIG), el script completo sobre catálogos chicos fabricados ahí mismo (3 semillas, 10 rondas)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from experimentos import m01_muestreo as M

MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")


def ev(g08, g09, transf, tau=0.01):
    return {"por_mes": {"201908": {"ganancia": g08}, "201909": {"ganancia": g09}}, "transferencia_peor_caso": transf,
            "tau": tau}


class TestRegla(unittest.TestCase):
    def setUp(self):
        self.ref = {"binario": ev(200e6, 240e6, 0.02), "multiclase_p1": ev(198e6, 231e6, 0.03)}
        self.delta = {"binario": {"201908": 1.7e6, "201909": 2.1e6},
                      "multiclase_p1": {"201908": 1.8e6, "201909": 2.0e6}}
        self.t_ref = {"por_semilla_s": 180.0}

    def test_cumple_con_las_tres(self):
        b = {"binario": ev(198.5e6, 238e6, 0.029), "multiclase_p1": ev(199e6, 229.1e6, 0.039)}
        r = M.regla(b, self.ref, self.delta, {"por_semilla_s": 100.0}, self.t_ref)
        self.assertTrue(r["cumple"])
        self.assertAlmostEqual(r["3_tiempo"]["aceleracion"], 1.8)

    def test_cada_condicion_sola_alcanza_para_no_cumplir(self):
        casos = [
            ({"binario": ev(198.2e6, 240e6, 0.02), "multiclase_p1": ev(198e6, 231e6, 0.03)}, 100.0),  # cae 1,8 > 1,7
            ({"binario": ev(200e6, 240e6, 0.02), "multiclase_p1": ev(198e6, 231e6, 0.0401)}, 100.0),  # transferencia
            ({"binario": ev(200e6, 240e6, 0.02), "multiclase_p1": ev(198e6, 231e6, 0.03)}, 121.0),    # 1,49×
        ]
        for b, t in casos:
            self.assertFalse(M.regla(b, self.ref, self.delta, {"por_semilla_s": t}, self.t_ref)["cumple"])

    def test_tiempo_por_semilla_usa_solo_lo_entrenado(self):
        inf = {"resultado": [{"objetivo": "binary", "origen": "fabrica", "entrenar_s": x} for x in (40, 50, 60)]
               + [{"objetivo": "multiclass", "origen": "fabrica", "entrenar_s": x} for x in (130, 140)]
               + [{"objetivo": "binary", "origen": "reanudado"}]}
        t = M.tiempo_por_semilla(inf)
        self.assertEqual((t["mediana_binario_s"], t["mediana_multiclase_s"], t["por_semilla_s"]), (50, 135, 185))

    def test_delta_del_protocolo_sale_de_cf01_cortes(self):
        d = M.deltas(json.loads(M.CORTES_REF.read_text(encoding="utf-8")))
        for b, v in M.DELTA_PROTOCOLO.items():
            for m, x in v.items():
                self.assertEqual(round(d[b][m] / 1e6, 2), x)


class TestFidelidadPesos(unittest.TestCase):
    def test_peso_de_la_clase_por_1_sobre_f(self):
        import numpy as np

        from experimentos import m01_fidelidad as MF
        clase = np.array([0] * 80 + [1] * 10 + [2] * 10, dtype="int8")
        filas, w = MF.filas_y_pesos(clase, 1.0, 7, 0.5)
        self.assertEqual(len(filas), 100)
        self.assertEqual({float(x) for x in w[clase == 0]} | {float(x) for x in w[clase == 2]}, {1.0})
        self.assertTrue(np.all(w[clase == 1] == 0.5))
        filas, w = MF.filas_y_pesos(clase, 0.5, 7, 0.5)
        c = clase[filas]
        self.assertEqual(int((c == 0).sum()), 40)
        self.assertTrue(np.all(w[c == 0] == 2.0) and np.all(w[c == 1] == 0.5) and np.all(w[c == 2] == 1.0))


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestM01ConLaMuestraChica(unittest.TestCase):
    def test_script_completo(self):
        import importlib

        from entrenamiento import fabrica as F
        from experimentos import cf01_cortes as CF
        from pipeline_competencia02 import catalogo as K
        from pipeline_competencia02 import config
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
        cf01 = K.cargar(K.archivo("cf01"))
        pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(F, "RUTAS", rutas), \
                mock.patch.object(CF, "RUTAS", rutas):
            d = Path(d)
            X, clase = F.cargar_entrenamiento(pred, tratamiento=cf01["tratamiento"])
            specs = {}
            for nombre, f in (("t_ref", 1.0), ("t_m50", 0.5)):
                cat = json.loads(json.dumps(cf01))
                for e in cat["estrategias"]:
                    e["id"] = f"{e['objetivo']}_{nombre}"
                    e["rondas"] = 10
                    if f < 1:
                        e["muestreo_continua"] = {"fraccion": f, "peso": 1 / f}
                    e["modelos"] = [{"semilla": m["semilla"], "archivo": f"{e['id']}/semilla_{m['semilla']}.txt",
                                     "sha256": None} for m in e["modelos"][:3]]
                hechos = F.entrenar(F.plan(cat), X, clase, pred, d, hilos=2)
                man = F.manifiesto(cat, hechos, "cf01")
                (d / f"estrategias_{nombre}.json").write_text(json.dumps(man), encoding="utf-8")
                (d / f"fabrica_{nombre}.json").write_text(json.dumps({"resultado": hechos}), encoding="utf-8")
                specs[nombre] = {"archivo": d / f"estrategias_{nombre}.json"}   # versionado = fabricado
            with mock.patch.dict(K.CATALOGOS, specs):
                M.main(["--modelos", str(d), "--referencia", "t_ref", "--brazos", "t_m50", "--hilos", "2",
                        "--tiempo-ref", str(d / "fabrica_t_ref.json"), "--cortes-ref", "-",
                        "--salida", str(d / "m01.json")])
            r = json.loads((d / "m01.json").read_text(encoding="utf-8"))
        self.assertEqual(set(r["catalogos"]), {"t_ref", "t_m50"})
        self.assertEqual(r["catalogos"]["t_m50"]["fraccion"], 0.5)
        regla = r["regla"]["t_m50"]
        self.assertEqual(set(regla["estrategias"]), {"binario", "multiclase_p1"})
        for x in regla["estrategias"].values():
            self.assertEqual(set(x), {"1_ganancia_no_cae_mas_que_delta", "2_transferencia"})
        self.assertIn("aceleracion", regla["3_tiempo"])
        self.assertTrue(r["reutilizacion_f1"]["3_sha256_del_manifiesto"]["ok"])
        self.assertIsNone(r["reutilizacion_f1"]["2_reproduce_cf01_cortes"]["ok"])
        for e in r["catalogos"]["t_ref"]["estrategias"].values():
            self.assertEqual(len(e["por_mes"]["201908"]["por_semilla"]), 3)
        self.assertIn(r["decision"]["adopta"], (None, "t_m50"))


if __name__ == "__main__":
    unittest.main()
