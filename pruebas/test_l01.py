"""L01 (experimentos/l01_limpieza.py): la referencia del paso 2 según el paso 1, el tamaño del salto en 201909 con
datos armados a mano y, con la muestra chica (DMEYF_MUESTRA_CONFIG), los dos pasos sobre catálogos chicos fabricados
ahí mismo (3 semillas, 10 rondas)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb

from experimentos import l01_limpieza as L

MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")


class TestPasos(unittest.TestCase):
    def test_paso_2_segun_el_paso_1(self):
        self.assertEqual(L.pasos({"pasos": {"1": {"mejora": True}}}), ("cf01_lt", "cf01_ltd"))
        self.assertEqual(L.pasos({"pasos": {"1": {"mejora": False}}}), ("cf01", "cf01_ld"))

    def test_sin_paso_1(self):
        with self.assertRaises(SystemExit):
            L.pasos({"pasos": {}})

    def test_siguiente_lee_el_resumen(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l01.json"
            p.write_text(json.dumps({"pasos": {"1": {"mejora": False}}}), encoding="utf-8")
            with mock.patch("builtins.print") as imp:
                L.main(["--siguiente", "--salida", str(p)])
            imp.assert_called_once_with("cf01_ld")

    def test_tau_del_protocolo_es_el_de_cf01(self):
        cortes = json.loads(L.M.CORTES_REF.read_text(encoding="utf-8"))
        self.assertEqual(round(cortes["estrategias"]["binario"]["tau"], 4), L.TAU_PROTOCOLO)


class TestSalto(unittest.TestCase):
    def test_medias_cruda_tratada_y_anterior(self):
        with tempfile.TemporaryDirectory() as d:
            h = Path(d) / "h.parquet"
            con = duckdb.connect()
            con.execute("COPY (SELECT * FROM (VALUES (1, 201908, 10.0), (2, 201908, 20.0), (1, 201909, 100.0), "
                        "(2, 201909, 200.0), (3, 201909, 300.0)) v(numero_de_cliente, foto_mes, v)) "
                        f"TO '{h.as_posix()}' (FORMAT parquet)")
            s = L.salto_cierre(h, {"cierre_trimestre": ["v"]})
        self.assertEqual(s["v"]["media_cruda"], 200.0)
        self.assertEqual(s["v"]["media_mes_anterior"], 15.0)
        self.assertEqual(s["v"]["media_tratada"], 15.0)   # el cliente 3 no estaba en 201908: NULL, no cuenta
        self.assertEqual(L.salto_cierre(h, {}), {})


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestL01ConLaMuestraChica(unittest.TestCase):
    def test_dos_pasos(self):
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
        limpiezas = {"cf01": None, "cf01_lt": K.cargar(K.archivo("cf01_lt"))["limpieza"],
                     "cf01_ltd": K.cargar(K.archivo("cf01_ltd"))["limpieza"],
                     "cf01_ld": K.cargar(K.archivo("cf01_ld"))["limpieza"]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(F, "RUTAS", rutas), \
                mock.patch.object(CF, "RUTAS", rutas):
            d = Path(d)
            for nombre, lim in limpiezas.items():
                cat = json.loads(json.dumps(cf01))
                if lim:
                    cat["limpieza"] = lim
                for e in cat["estrategias"]:
                    e["id"] = f"{e['objetivo']}_{nombre}"
                    e["rondas"] = 10
                    e["modelos"] = [{"semilla": m["semilla"], "archivo": f"{e['id']}/semilla_{m['semilla']}.txt",
                                     "sha256": None} for m in e["modelos"][:3]]
                X, clase = F.cargar_entrenamiento(pred, tratamiento=cat["tratamiento"], limpieza=lim)
                hechos = F.entrenar(F.plan(cat), X, clase, pred, d, hilos=2)
                (d / f"estrategias_{nombre}.json").write_text(json.dumps(F.manifiesto(cat, hechos, "cf01")),
                                                             encoding="utf-8")
            comun = ["--modelos", str(d), "--hilos", "2", "--cortes-ref", "-", "--salida", str(d / "l01.json"),
                     "--historia", str(rutas.historico_2019)]
            with mock.patch.dict(K.CATALOGOS, {n: {"archivo": d / f"estrategias_{n}.json"} for n in limpiezas}):
                L.main(["--paso", "1", *comun])
                r1 = json.loads((d / "l01.json").read_text(encoding="utf-8"))
                L.main(["--paso", "2", *comun])
            r = json.loads((d / "l01.json").read_text(encoding="utf-8"))
        p1, p2 = r["pasos"]["1"], r["pasos"]["2"]
        self.assertEqual((p1["referencia"], p1["brazo"]), ("cf01", "cf01_lt"))
        self.assertEqual((p2["referencia"], p2["brazo"]), L.pasos(r1))
        for p in (p1, p2):
            self.assertEqual(set(p["regla_binario"]), {"1_ensamble_mayor_en_cada_mes", "2_semillas_a_favor_en_cada_mes",
                                                       "3_transferencia", "mejora"})
            self.assertEqual(set(p["catalogos"][p["brazo"]]), {"binario", "multiclase_p1"})
        self.assertEqual(set(p1["salto_201909"]), set(limpiezas["cf01_lt"]["cierre_trimestre"]))
        self.assertTrue(p1["reutilizacion_referencia"]["3_sha256_del_manifiesto"]["ok"])


if __name__ == "__main__":
    unittest.main()
