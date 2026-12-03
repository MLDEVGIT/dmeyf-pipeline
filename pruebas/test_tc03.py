"""TC03 (experimentos/tc03_target_b3.py) con la muestra chica (DMEYF_MUESTRA_CONFIG): las comprobaciones en verde y,
con una implementación rota a propósito, que no publica nada."""
import contextlib
import dataclasses
import importlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from experimentos import tc03_target_b3 as TC

MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")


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


class TestMeses(unittest.TestCase):
    def test_solo_201903_a_201905(self):
        self.assertEqual(TC.MESES, [201903, 201904, 201905])

    def test_resumen_versionado(self):
        r = json.loads(TC.RESUMEN.read_text(encoding="utf-8"))
        self.assertTrue(all(r["checks"].values()))
        self.assertEqual(sorted(r["conteo"]), ["201903", "201904", "201905"])
        self.assertEqual(len(r["salida"]["sha256"]), 64)


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestTC03ConLaMuestraChica(unittest.TestCase):
    def correr(self, d: Path, **parches):
        rutas = dataclasses.replace(rutas_de_la_muestra(), target_2019_b3=d / "b3.parquet")
        with mock.patch.object(TC, "RUTAS", rutas), mock.patch.object(TC, "RESUMEN", d / "resumen.json"):
            with mock.patch.multiple(TC.T, **parches) if parches else contextlib.nullcontext():
                TC.main(["--actualizar-resumen"])
        return rutas

    def test_comprobaciones_en_verde(self):
        import duckdb
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.correr(d)
            r = json.loads((d / "resumen.json").read_text(encoding="utf-8"))
            self.assertTrue(all(r["checks"].values()))
            self.assertEqual(len(r["checks"]), 4)   # otra población que la del resumen versionado
            con = duckdb.connect()
            meses = dict(con.execute(f"SELECT foto_mes, count(*) FILTER (WHERE baja3) FROM "
                                     f"read_parquet('{(d / 'b3.parquet').as_posix()}') GROUP BY 1").fetchall())
            con.close()
            self.assertEqual(sorted(meses), [201903, 201904, 201905])
            self.assertEqual({str(m): k for m, k in meses.items()}, {m: v["baja3"] for m, v in r["conteo"].items()})

    def test_una_comprobacion_que_falla_no_publica(self):
        def rota(en1, en2, en3):   # olvida t+3: marca también a los que siguen
            return np.asarray(en1, bool) & np.asarray(en2, bool)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            with self.assertRaisesRegex(SystemExit, "sql_igual_numpy"):
                self.correr(d, etiquetar_b3=rota)
            self.assertEqual(list(d.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
