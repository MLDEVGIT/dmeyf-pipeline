"""8.8: variables más importantes de cada estrategia (agregados.importancia → h_importancia → vista Modelo y datos).

- Con dos modelos chicos entrenados acá: el gain es el promedio entre semillas, ordenado, cortado en el top y con
  proporciones sobre el total.
- Con la muestra chica y el Postgres local: 202001 procesado con tc01 y 202002 con otro catálogo (los mismos modelos,
  3 semillas en lugar de 5) puesto en la misma carpeta, como haría quien cambia el catálogo de un entorno; la vista
  Modelo y datos del tablero muestra el cambio (dos huellas en el reporte y dos juegos de variables en el registro,
  asignados a sus meses por la huella con logica.importanciaPorCatalogo) y la importancia se calcula una sola vez por
  catálogo.
- Fase 2 de tablero-unico (8.1 y 8.2), con la misma corrida: el reporte guardado (R, sin base) trae las mismas filas
  de importancia que h_importancia (de diagnosticos/importancia_<huella>.json), y el PSI de cada variable que la
  etapa `calidad` deja en reporte.json es el mismo que h_calidad para el mes.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lightgbm as lgb
import numpy as np

from pipeline_competencia02 import agregados as A
from pipeline_competencia02 import registro as R
from pipeline_competencia02 import reporte_html as H
from pipeline_competencia02.tablero import servidor as T
from pipeline_competencia02.comun import sha256
from pruebas.test_registro import URL, base_local, hay_base_local

RAIZ = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")


class TestCalculo(unittest.TestCase):
    def test_promedio_entre_semillas_y_top(self):
        rng = np.random.default_rng(0)
        X = rng.normal(size=(2000, 6))
        y = (X[:, 2] + 0.5 * X[:, 4] + rng.normal(scale=0.3, size=2000) > 0).astype(int)
        nombres = [f"v{i}" for i in range(6)]
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "modelos" / "bin").mkdir(parents=True)
            modelos, esperado = [], []
            for s in (1, 2):
                b = lgb.train({"objective": "binary", "seed": s, "verbose": -1, "num_leaves": 7,
                               "feature_fraction": 0.7}, lgb.Dataset(X, y, feature_name=nombres), 20)
                b.save_model(str(raiz / "modelos" / "bin" / f"s{s}.txt"))
                modelos.append({"archivo": f"bin/s{s}.txt"})
                esperado.append(b.feature_importance(importance_type="gain"))
            (raiz / "modelos" / "estrategias.json").write_text(json.dumps(
                {"estrategias": [{"id": "bin", "modelos": modelos}]}))
            imp = A.importancia(raiz, top=3)["bin"]
        media = np.mean(esperado, axis=0)
        self.assertEqual([x["variable"] for x in imp], [nombres[j] for j in np.argsort(-media)[:3]])
        self.assertEqual(imp[0]["variable"], "v2")
        self.assertEqual([x["puesto"] for x in imp], [1, 2, 3])
        self.assertAlmostEqual(imp[0]["ganancia_lgbm"], float(media.max()))
        self.assertAlmostEqual(imp[0]["proporcion"], float(media.max() / media.sum()))
        self.assertEqual(imp[0]["semillas"], 2)


@unittest.skipIf(not MUESTRA or not hay_base_local(), "sin muestra chica (DMEYF_MUESTRA_CONFIG) o sin Postgres local")
class TestCambioDeCatalogo(unittest.TestCase):
    def test_la_vista_modelos_muestra_el_cambio(self):
        pid = os.getpid()
        esquema = f"pruebas_imp{pid}"
        admin = base_local()
        R.migrar(admin, esquema)
        entorno = {**os.environ, "DMEYF_CONFIG": MUESTRA, "DMEYF_PG_URL": URL}
        modelos, entornos = subprocess.run(
            [sys.executable, "-c", "from pipeline_competencia02.config import RUTAS; print(RUTAS.modelos, RUTAS.entornos)"],
            cwd=RAIZ, env=entorno, capture_output=True, text=True, check=True).stdout.split()
        tc01 = Path(modelos) / "estrategias_tc01.json"
        nombre = f"imp_{pid}"
        carpeta = Path(entornos) / nombre
        try:
            rc = subprocess.run([sys.executable, "-m", "pipeline_competencia02.correr_meses", "--nueva", nombre,
                                 "--desde", "202001", "--hasta", "202001", "--catalogo", str(tc01),
                                 "--registro", esquema], cwd=RAIZ, env=entorno,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
            self.assertEqual(rc, 0)
            # otro catálogo en la misma carpeta (una carpeta = un entorno del registro): los mismos modelos con 3
            # semillas por estrategia; cambian la huella y el promedio
            cat = json.loads(tc01.read_text(encoding="utf-8"))
            cat["nombre"] = "tc01_tres_semillas"
            for e in cat["estrategias"]:
                e["modelos"] = e["modelos"][:3]
            (carpeta / "modelos" / "estrategias.json").write_text(json.dumps(cat, indent=2, ensure_ascii=False),
                                                                  encoding="utf-8")
            cfg = json.loads((carpeta / "entorno.json").read_text(encoding="utf-8"))
            cfg["catalogo"].update(nombre="tc01_tres_semillas", sha256=sha256(carpeta / "modelos" / "estrategias.json"))
            (carpeta / "entorno.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
            rc = subprocess.run([sys.executable, "-m", "pipeline_competencia02.correr_meses", "--ejecucion",
                                 str(carpeta), "--desde", "202002", "--hasta", "202002"], cwd=RAIZ, env=entorno,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
            self.assertEqual(rc, 0)
            with mock.patch.dict(os.environ, {"DMEYF_PG_URL": URL}):
                base = T.Base()
            try:
                local = T.estado(base, esquema, None, publico=False)
                publico = T.estado(base, esquema, None, publico=True)
            finally:
                base.con.close()
            # la huella de cada mes sale del reporte (R, la carpeta); la importancia, del registro (E)
            sha12 = {m["mes"]: m["catalogo_sha12"] for m in H.datos(carpeta)["meses"]}
            self.assertEqual(sorted(sha12), [202001, 202002])
            self.assertNotEqual(sha12[202001], sha12[202002])
            imp = local["importancia"]
            huella = {x["catalogo"]: x["catalogo_sha256"] for x in imp}
            self.assertEqual((huella["tc01"][:12], huella["tc01_tres_semillas"][:12]), (sha12[202001], sha12[202002]))
            meses = {202001: {"catalogo": "tc01", "catalogo_sha256": huella["tc01"]},
                     202002: {"catalogo": "tc01_tres_semillas", "catalogo_sha256": huella["tc01_tres_semillas"]}}
            if NODE:   # la página asigna cada catálogo a sus meses por la huella, el más reciente primero
                js = ("const L = require(process.argv[1]); const d = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                      "console.log(JSON.stringify(L.importanciaPorCatalogo(d.imp, d.meses).map(b => [b.catalogo, b.meses, b.estrategias.length])))")
                r = subprocess.run([NODE, "-e", js, str(RAIZ / "pipeline_competencia02" / "tablero" / "logica.js")],
                                   input=json.dumps({"imp": imp, "meses": [{"mes": m, "catalogo_sha12": s} for m, s in sha12.items()]}),
                                   capture_output=True, text=True, check=True)
                self.assertEqual(json.loads(r.stdout), [["tc01_tres_semillas", [202002], 2], ["tc01", [202001], 2]])
            por = {}
            for x in imp:
                por.setdefault((x["catalogo_sha256"], x["estrategia"]), []).append(x)
            self.assertEqual(len(por), 4)                     # 2 catálogos × 2 estrategias
            self.assertTrue(all(len(v) == A.TOP_IMPORTANCIA for v in por.values()))
            semillas = {m["catalogo"]: {x["semillas"] for x in imp if x["catalogo_sha256"] == m["catalogo_sha256"]}
                        for m in meses.values()}
            self.assertEqual(semillas, {"tc01": {5}, "tc01_tres_semillas": {3}})
            # los valores coinciden con los modelos (el catálogo actual de la carpeta es el de 202002)
            for est, filas in A.importancia(carpeta).items():
                guardadas = por[(meses[202002]["catalogo_sha256"], est)]
                self.assertEqual([x["variable"] for x in guardadas], [x["variable"] for x in filas])
                np.testing.assert_allclose([x["ganancia_lgbm"] for x in guardadas], [x["ganancia_lgbm"] for x in filas])
            # y con 5 semillas el ranking es otro promedio: algún valor distinto
            cinco = [x["ganancia_lgbm"] for x in imp if x["catalogo_sha256"] == meses[202001]["catalogo_sha256"]]
            tres = [x["ganancia_lgbm"] for x in imp if x["catalogo_sha256"] == meses[202002]["catalogo_sha256"]]
            self.assertNotEqual(cinco, tres)
            # 8.2: el reporte guardado trae las mismas filas, sin base (un archivo por catálogo en diagnosticos/)
            self.assertEqual(sorted(p.name for p in (carpeta / "diagnosticos").glob("importancia_*.json")),
                             sorted(f"importancia_{h[:12]}.json" for h in huella.values()))
            clave = lambda x: (x["catalogo_sha256"], x["estrategia"], x["puesto"])
            self.assertEqual(sorted(H.datos(carpeta)["importancia"], key=clave), sorted(imp, key=clave))
            # 8.1: el PSI de reporte.json es el de h_calidad, variable por variable, y el resumen del reporte su máximo
            cur = admin.cursor()
            cur.execute(f"SELECT variable, psi FROM {esquema}.h_calidad WHERE mes = 202002 AND psi IS NOT NULL")
            en_base = dict(cur.fetchall())
            admin.commit()   # sin transacción abierta: reconstruir, más abajo, vacía las tablas
            rep = json.loads((carpeta / "diagnosticos" / "202002" / "reporte.json").read_text(encoding="utf-8"))
            self.assertGreater(len(en_base), 10)
            self.assertEqual(rep["calidad"]["psi"], en_base)
            resumen = {m["mes"]: m["psi"] for m in H.datos(carpeta)["meses"]}[202002]
            self.assertEqual((resumen["variable"], resumen["max"]),
                             (max(en_base, key=en_base.get), round(max(en_base.values()), 4)))
            # el tablero público ve lo mismo, con la lista cerrada de campos
            self.assertEqual(publico["importancia"], imp)
            self.assertEqual(set(imp[0]), {"catalogo_sha256", "catalogo", "estrategia", "puesto", "variable",
                                           "ganancia_lgbm", "proporcion", "semillas"})
            # una vez por catálogo: repetir agregados del mes no agrega ni cambia filas
            con = base_local()
            try:
                R.usar_esquema(con, esquema)
                r = A.actualizar(con, carpeta, 202002, None)
            finally:
                con.close()
            self.assertNotIn("importancia", r)
            cur = admin.cursor()
            cur.execute(f"SELECT count(*) FROM {esquema}.h_importancia")
            self.assertEqual(cur.fetchone()[0], 4 * A.TOP_IMPORTANCIA)
            # reconstruir no le pone a tc01 los modelos del catálogo que la carpeta tiene ahora: sus filas quedan
            antes = sorted((x["catalogo_sha256"], x["estrategia"], x["puesto"], x["variable"], x["ganancia_lgbm"])
                           for x in imp)
            def reconstruir():
                con = base_local()
                try:
                    R.usar_esquema(con, esquema)
                    return [h.get("importancia_omitida") is not None for h in A.reconstruir(con, carpeta)]
                finally:
                    con.close()

            def filas():
                cur.execute(f"SELECT catalogo_sha256, estrategia, puesto, variable, ganancia_lgbm FROM "
                            f"{esquema}.h_importancia ORDER BY 1, 2, 3")
                return sorted(tuple(f) for f in cur.fetchall())
            reconstruir()
            self.assertEqual(filas(), antes)
            # si faltan las de tc01, vuelven del archivo de la carpeta (diagnosticos/importancia_<huella>.json)
            cur.execute(f"DELETE FROM {esquema}.h_importancia WHERE catalogo = 'tc01'")
            admin.commit()
            self.assertEqual(reconstruir(), [False, False])
            self.assertEqual(filas(), antes)
            # y sin el archivo no se recalculan con los modelos que la carpeta tiene ahora: se omiten
            cur.execute(f"DELETE FROM {esquema}.h_importancia WHERE catalogo = 'tc01'")
            admin.commit()
            (carpeta / "diagnosticos" / f"importancia_{huella['tc01'][:12]}.json").unlink()
            self.assertEqual(reconstruir(), [True, False])
            self.assertEqual(filas(), [f for f in antes if f[0] == meses[202002]["catalogo_sha256"]])
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)
            admin.rollback()
            cur = admin.cursor()
            cur.execute(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
            admin.commit()
            admin.close()


if __name__ == "__main__":
    unittest.main()
