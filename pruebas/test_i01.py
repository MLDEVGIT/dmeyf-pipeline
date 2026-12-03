"""I01 (experimentos/i01_relleno.py): la decisión de los dos pasos, la referencia del paso 2, las celdas rellenadas con
datos armados a mano y, con la muestra chica (DMEYF_MUESTRA_CONFIG), los dos pasos sobre catálogos chicos fabricados
ahí mismo (3 semillas, 10 rondas) y el tiempo del cálculo de variables."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb

from experimentos import i01_relleno as I

MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")


class TestDecision(unittest.TestCase):
    def test_no_mejora_ninguno(self):
        d = I.decidir(False, False)
        self.assertEqual((d["ganador_paso_1"], d["adopta"]), ("cf01", "cf01"))
        self.assertIn("no se corre", d["i3"])

    def test_mejora_i1_y_no_i2(self):
        d = I.decidir(True, False)
        self.assertEqual((d["ganador_paso_1"], d["adopta"]), ("cf01_i1", "cf01_i1"))
        self.assertIn("corresponde", d["i3"])

    def test_mejoran_i1_e_i2_sobre_i1(self):
        self.assertEqual(I.decidir(True, True)["adopta"], "cf01_i2")

    def test_i1_no_mejora_e_i2_si_sobre_cf01(self):
        d = I.decidir(False, True)
        self.assertEqual((d["ganador_paso_1"], d["adopta"]), ("cf01", "cf01_i2"))

    def test_sin_paso_2(self):
        self.assertIsNone(I.decidir(True, None)["adopta"])

    def test_paso_2_segun_el_paso_1(self):
        self.assertEqual(I.pasos({"pasos": {"1": {"mejora": True}}}), ("cf01_i1", "cf01_i2"))
        self.assertEqual(I.pasos({"pasos": {"1": {"mejora": False}}}), ("cf01", "cf01_i2"))
        with self.assertRaises(SystemExit):
            I.pasos({"pasos": {}})

    def test_siguiente_lee_el_resumen(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "i01.json"
            p.write_text(json.dumps({"pasos": {"1": {"mejora": True}}}), encoding="utf-8")
            with mock.patch("builtins.print") as imp:
                I.main(["--siguiente", "--salida", str(p)])
            imp.assert_called_once_with("cf01_i1")

    def test_tau_del_protocolo_es_el_de_cf01(self):
        cortes = json.loads(I.M.CORTES_REF.read_text(encoding="utf-8"))
        self.assertEqual(round(cortes["estrategias"]["binario"]["tau"], 4), I.TAU_PROTOCOLO)


class TestCeldas(unittest.TestCase):
    def test_conteo_por_mes(self):
        with tempfile.TemporaryDirectory() as d:
            h = Path(d) / "h.parquet"
            # proporción de faltantes estable (no la marca rota): cada mes falta v en 10 de los clientes 0–99, que
            # rotan (tienen un valor anterior), y en los clientes 100–104, que nunca la tienen
            duckdb.connect().execute(
                "COPY (SELECT c AS numero_de_cliente, m AS foto_mes, "
                "CASE WHEN c >= 100 OR (c + m) % 10 = 0 THEN NULL ELSE c + 0.5 END::DOUBLE AS v, 1::BIGINT AS n "
                "FROM range(105) a(c), (SELECT unnest(range(201901, 201910)) AS m)) "
                f"TO '{h.as_posix()}' (FORMAT parquet)")
            man = {"tratamiento": "ultimo_valor",
                   "relleno": {"metodo": "ultimo_valor_mediana", "variables": ["v"], "reemplazo": {"v": 1.0}}}
            c = I.celdas(h, man, meses=(201903, 201909))
            self.assertEqual(c["201903"], {"faltantes": 15, "ultimo_valor": 10, "reemplazo": 5, "quedan": 0})
            self.assertEqual(set(c), {"201903", "201909"})
            self.assertEqual(I.celdas(h, {"tratamiento": "ultimo_valor"}), {})


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestI01ConLaMuestraChica(unittest.TestCase):
    def test_dos_pasos_y_tiempo(self):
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
        rellenos = {"cf01": None, "cf01_i1": K.cargar(K.archivo("cf01_i1"))["relleno"],
                    "cf01_i2": K.cargar(K.archivo("cf01_i2"))["relleno"]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(F, "RUTAS", rutas), \
                mock.patch.object(CF, "RUTAS", rutas):
            d = Path(d)
            for nombre, rel in rellenos.items():
                cat = json.loads(json.dumps(cf01))
                if rel:
                    cat["relleno"] = rel
                for e in cat["estrategias"]:
                    e["id"] = f"{e['objetivo']}_{nombre}"
                    e["rondas"] = 10
                    e["modelos"] = [{"semilla": m["semilla"], "archivo": f"{e['id']}/semilla_{m['semilla']}.txt",
                                     "sha256": None} for m in e["modelos"][:3]]
                X, clase = F.cargar_entrenamiento(pred, tratamiento=cat["tratamiento"], relleno=rel)
                hechos = F.entrenar(F.plan(cat), X, clase, pred, d, hilos=2)
                (d / f"estrategias_{nombre}.json").write_text(json.dumps(F.manifiesto(cat, hechos, "cf01")),
                                                             encoding="utf-8")
                (d / f"fabrica_{nombre}.json").write_text(json.dumps({"resultado": hechos}), encoding="utf-8")
            comun = ["--modelos", str(d), "--hilos", "2", "--cortes-ref", "-", "--salida", str(d / "i01.json"),
                     "--historia", str(rutas.historico_2019)]
            with mock.patch.dict(K.CATALOGOS, {n: {**K.CATALOGOS[n], "archivo": d / f"estrategias_{n}.json"}
                                               for n in rellenos}):
                I.main(["--paso", "1", *comun])
                r1 = json.loads((d / "i01.json").read_text(encoding="utf-8"))
                I.main(["--paso", "2", *comun])
                I.main(["--tiempo", *comun])
            r = json.loads((d / "i01.json").read_text(encoding="utf-8"))
        p1, p2 = r["pasos"]["1"], r["pasos"]["2"]
        self.assertEqual((p1["referencia"], p1["brazo"]), ("cf01", "cf01_i1"))
        self.assertEqual((p2["referencia"], p2["brazo"]), I.pasos(r1))
        for p in (p1, p2):
            self.assertEqual(set(p["regla_binario"]), {"1_ensamble_mayor_en_cada_mes", "2_semillas_a_favor_en_cada_mes",
                                                       "3_transferencia", "mejora"})
            self.assertEqual(set(p["catalogos"][p["brazo"]]), {"binario", "multiclase_p1", "tiempo"})
            self.assertEqual(set(p["celdas_rellenadas"]), {str(m) for m in I.MESES_CONTEO})
        self.assertGreater(p1["celdas_rellenadas"]["201909"]["ultimo_valor"], 0)
        self.assertEqual(p1["celdas_rellenadas"]["201909"]["reemplazo"], 0)          # I1: sin mediana
        self.assertEqual(p2["celdas_rellenadas"]["201909"]["quedan"], 0)              # I2: no queda nada
        self.assertEqual(p2["relleno"]["cf01_i2"], "ultimo_valor_mediana")
        self.assertTrue(p1["reutilizacion_referencia"]["3_sha256_del_manifiesto"]["ok"])
        self.assertEqual(r["decision"], I.decidir(p1["mejora"], p2["mejora"]))
        t = r["tiempo_features"]
        self.assertEqual(set(t), {"sin_relleno", "cf01_i1", "cf01_i2"})
        self.assertGreater(t["cf01_i2"]["extrapolado_202108_s"], t["cf01_i2"]["segundos"])


if __name__ == "__main__":
    unittest.main()
