"""P01 (experimentos/p01_peso_baja1.py): la elección del § 27 con reglas armadas a mano y, con la muestra chica
(DMEYF_MUESTRA_CONFIG), el script completo sobre catálogos chicos fabricados ahí mismo (3 semillas, 10 rondas)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from experimentos import p01_peso_baja1 as P

MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")
PESOS = {"cf01_p03": 0.3, "cf01_p05": 0.5}


def r(mejora):
    return {"mejora": mejora}


class TestEleccion(unittest.TestCase):
    def test_ninguno(self):
        e = P.elegir({"cf01_p03": r(False), "cf01_p05": r(False)}, PESOS, None)
        self.assertEqual((e["adopta"], e["peso_baja1"]), (None, 1.0))

    def test_uno_solo(self):
        for n in PESOS:
            e = P.elegir({k: r(k == n) for k in PESOS}, PESOS, None)
            self.assertEqual((e["adopta"], e["peso_baja1"]), (n, PESOS[n]))

    def test_los_dos_y_03_le_gana_a_05(self):
        e = P.elegir({"cf01_p03": r(True), "cf01_p05": r(True)}, PESOS, r(True))
        self.assertEqual(e["adopta"], "cf01_p03")

    def test_los_dos_y_03_no_le_gana_a_05(self):
        e = P.elegir({"cf01_p03": r(True), "cf01_p05": r(True)}, PESOS, r(False))
        self.assertEqual(e["adopta"], "cf01_p05")

    def test_los_dos_sin_la_comparacion_entre_pesos(self):
        with self.assertRaises(ValueError):
            P.elegir({"cf01_p03": r(True), "cf01_p05": r(True)}, PESOS, None)

    def test_tau_del_protocolo_es_el_de_cf01(self):
        cortes = json.loads(P.M.CORTES_REF.read_text(encoding="utf-8"))
        self.assertEqual(round(cortes["estrategias"]["binario"]["tau"], 4), P.TAU_PROTOCOLO)


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestP01ConLaMuestraChica(unittest.TestCase):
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
            for nombre, w in (("t_ref", 1.0), ("t_p03", 0.3), ("t_p05", 0.5)):
                cat = json.loads(json.dumps(cf01))
                for e in cat["estrategias"]:
                    e["rondas"] = 10
                    if e["objetivo"] == "binary":
                        e["id"] = f"binario_{nombre}"
                        if w < 1:
                            e["pesos_clase"] = {"CONTINUA": 1, "BAJA+1": w, "BAJA+2": 1}
                    else:
                        e["id"] = "multiclase_t_ref"   # los brazos comparten el multiclase de la referencia
                    e["modelos"] = [{"semilla": m["semilla"], "archivo": f"{e['id']}/semilla_{m['semilla']}.txt",
                                     "sha256": None} for m in e["modelos"][:3]]
                hechos = F.entrenar(F.plan(cat), X, clase, pred, d, hilos=2)
                man = F.manifiesto(cat, hechos, "cf01")
                (d / f"estrategias_{nombre}.json").write_text(json.dumps(man), encoding="utf-8")
                (d / f"fabrica_{nombre}.json").write_text(json.dumps({"resultado": hechos}), encoding="utf-8")
                specs[nombre] = {"archivo": d / f"estrategias_{nombre}.json"}   # versionado = fabricado
            with mock.patch.dict(K.CATALOGOS, specs):
                P.main(["--modelos", str(d), "--referencia", "t_ref", "--brazos", "t_p03", "t_p05", "--hilos", "2",
                        "--cortes-ref", "-", "--salida", str(d / "p01.json")])
            r_ = json.loads((d / "p01.json").read_text(encoding="utf-8"))
        self.assertEqual(set(r_["catalogos"]), {"t_ref", "t_p03", "t_p05"})
        self.assertEqual(r_["catalogos"]["t_p03"]["peso_baja1"], 0.3)
        self.assertNotIn("multiclase_p1", r_["catalogos"]["t_p03"])     # los brazos solo cambian el binario
        for n in ("t_p03", "t_p05"):
            self.assertEqual(set(r_["regla"][n]), {"1_ensamble_mayor_en_cada_mes", "2_semillas_a_favor_en_cada_mes",
                                                   "3_transferencia", "mejora"})
            self.assertEqual(r_["catalogos"][n]["tiempo"]["modelos"], 3)
            self.assertEqual(r_["regla"][n]["2_semillas_a_favor_en_cada_mes"]["por_mes"]["201908"]["de"], 3)
        self.assertTrue(r_["reutilizacion_cf01"]["3_sha256_del_manifiesto"]["ok"])
        self.assertIn(r_["decision"]["adopta"], (None, "t_p03", "t_p05"))


if __name__ == "__main__":
    unittest.main()
