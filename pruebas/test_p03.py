"""P03 (experimentos/p03_peso_baja3.py): la elección del § 33 con reglas armadas a mano y, con la muestra chica
(DMEYF_MUESTRA_CONFIG), el script completo sobre catálogos chicos fabricados ahí mismo (3 semillas, 10 rondas), con
la etiqueta BAJA+3 de la muestra generada por tc03."""
import dataclasses
import importlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from experimentos import p03_peso_baja3 as P

MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")
PESOS = {"cf01_b3025": 0.25, "cf01_b305": 0.5}


def r(mejora):
    return {"mejora": mejora}


class TestEleccion(unittest.TestCase):
    def test_ninguno(self):
        e = P.elegir({"cf01_b3025": r(False), "cf01_b305": r(False)}, PESOS, None)
        self.assertEqual((e["adopta"], e["peso_baja3"]), (None, 0.0))
        self.assertIn("queda peso 0", e["motivo"])

    def test_uno_solo(self):
        for n in PESOS:
            e = P.elegir({k: r(k == n) for k in PESOS}, PESOS, None)
            self.assertEqual((e["adopta"], e["peso_baja3"]), (n, PESOS[n]))

    def test_los_dos_y_05_no_le_gana_a_025(self):
        e = P.elegir({"cf01_b3025": r(True), "cf01_b305": r(True)}, PESOS, r(False))
        self.assertEqual(e["adopta"], "cf01_b3025")   # el cambio más chico
        self.assertIn("0.5 no cumple la regla contra 0.25", e["motivo"])

    def test_los_dos_y_05_le_gana_a_025(self):
        e = P.elegir({"cf01_b3025": r(True), "cf01_b305": r(True)}, PESOS, r(True))
        self.assertEqual(e["adopta"], "cf01_b305")

    def test_los_dos_sin_la_comparacion_entre_pesos(self):
        with self.assertRaises(ValueError):
            P.elegir({"cf01_b3025": r(True), "cf01_b305": r(True)}, PESOS, None)

    def test_el_orden_de_p01_no_cambia(self):
        pesos = {"cf01_p03": 0.3, "cf01_p05": 0.5}
        self.assertEqual(P.P1.elegir({k: r(True) for k in pesos}, pesos, r(False))["adopta"], "cf01_p05")
        self.assertEqual(P.preferencia(PESOS), ["cf01_b3025", "cf01_b305"])

    def test_tercer_mes(self):
        meta = {201908: (np.array([0, 0, 2, 0, 0], "int8"), np.array([1, 2, 3, 4, 5])),
                201909: (np.array([2, 0, 2, 0], "int8"), np.array([1, 2, 4, 9]))}
        P_ = {201908: np.array([[0.9, 0.1, 0.8, 0.7, 0.2]])}
        t = P.tercer_mes(P_, meta, 0.6)   # envía 3: clientes 1, 3 y 4; se van al tercer mes 1 y 4
        self.assertEqual((t["enviados"], t["se_van_al_tercer_mes"], t["en_el_mes"], t["son_continua"]), (3, 2, 2, True))


def rutas_de_la_muestra():
    from pipeline_competencia02 import config
    viejo = os.environ.get("DMEYF_CONFIG")
    os.environ["DMEYF_CONFIG"] = MUESTRA
    try:
        importlib.reload(config)
        return config.RUTAS
    finally:
        if viejo is None:
            os.environ.pop("DMEYF_CONFIG")
        else:
            os.environ["DMEYF_CONFIG"] = viejo
        importlib.reload(config)


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestP03ConLaMuestraChica(unittest.TestCase):
    def test_script_completo(self):
        from entrenamiento import fabrica as F
        from experimentos import cf01_cortes as CF
        from experimentos import tc03_target_b3 as TC
        from pipeline_competencia02 import catalogo as K
        cf01 = K.cargar(K.archivo("cf01"))
        pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            rutas = dataclasses.replace(rutas_de_la_muestra(), target_2019_b3=d / "b3.parquet")
            with mock.patch.object(TC, "RUTAS", rutas), mock.patch.object(TC, "RESUMEN", d / "tc03.json"):
                TC.main(["--actualizar-resumen"])
            tc03 = json.loads((d / "tc03.json").read_text(encoding="utf-8"))
            with mock.patch.object(F, "RUTAS", rutas), mock.patch.object(CF, "RUTAS", rutas):
                X, clase = F.cargar_entrenamiento(pred, tratamiento=cf01["tratamiento"])
                specs = {}
                for nombre, w in (("t_ref", 0.0), ("t_b3025", 0.25), ("t_b305", 0.5)):
                    cat = json.loads(json.dumps(cf01))
                    for e in cat["estrategias"]:
                        e["rondas"] = 10
                        if e["objetivo"] == "binary":
                            e["id"] = f"binario_{nombre}"
                            if w > 0:
                                e["pesos_clase"] = {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": w}
                                e["baja3"] = {"meses": [201903, 201904, 201905], "sha256": tc03["salida"]["sha256"],
                                              "filas": {m: v["baja3"] for m, v in tc03["conteo"].items()}}
                        else:
                            e["id"] = "multiclase_t_ref"   # los brazos comparten el multiclase de la referencia
                        e["modelos"] = [{"semilla": m["semilla"], "archivo": f"{e['id']}/semilla_{m['semilla']}.txt",
                                         "sha256": None} for m in e["modelos"][:3]]
                    b3, info = (F.cargar_baja3(F.P.ENTRENAMIENTO, F.necesita_baja3(cat), clase)
                                if F.necesita_baja3(cat) else (None, None))
                    hechos = F.entrenar(F.plan(cat), X, clase, pred, d, hilos=2, b3=b3)
                    man = F.manifiesto(cat, hechos, "cf01", info)
                    (d / f"estrategias_{nombre}.json").write_text(json.dumps(man), encoding="utf-8")
                    (d / f"fabrica_{nombre}.json").write_text(
                        json.dumps({"resultado": hechos, "entradas": {"target_2019_b3": info}}), encoding="utf-8")
                    specs[nombre] = {"archivo": d / f"estrategias_{nombre}.json"}   # versionado = fabricado
                with mock.patch.dict(K.CATALOGOS, specs):
                    P.main(["--modelos", str(d), "--referencia", "t_ref", "--brazos", "t_b3025", "t_b305",
                            "--hilos", "2", "--cortes-ref", "-", "--salida", str(d / "p03.json")])
            r_ = json.loads((d / "p03.json").read_text(encoding="utf-8"))
        self.assertEqual(set(r_["catalogos"]), {"t_ref", "t_b3025", "t_b305"})
        self.assertEqual(r_["catalogos"]["t_b3025"]["peso_baja3"], 0.25)
        self.assertEqual(r_["catalogos"]["t_ref"]["peso_baja3"], 0.0)
        for n in ("t_b3025", "t_b305"):
            self.assertEqual(set(r_["regla"][n]), {"1_ensamble_mayor_en_cada_mes", "2_semillas_a_favor_en_cada_mes",
                                                   "3_transferencia", "mejora"})
            self.assertEqual(r_["catalogos"][n]["tiempo"]["modelos"], 3)
            self.assertEqual(r_["regla"][n]["2_semillas_a_favor_en_cada_mes"]["por_mes"]["201908"]["de"], 3)
            self.assertEqual(r_["catalogos"][n]["baja3"]["leido_por_la_fabrica"]["filas"],
                             {m: v["baja3"] for m, v in tc03["conteo"].items()})
            t = r_["catalogos"][n]["binario"]["tercer_mes_201908"]
            self.assertTrue(t["son_continua"])
            self.assertLessEqual(t["se_van_al_tercer_mes"], min(t["enviados"], t["en_el_mes"]))
        self.assertTrue(r_["reutilizacion_cf01"]["3_sha256_del_manifiesto"]["ok"])
        self.assertIn(r_["decision"]["adopta"], (None, "t_b3025", "t_b305"))


if __name__ == "__main__":
    unittest.main()
