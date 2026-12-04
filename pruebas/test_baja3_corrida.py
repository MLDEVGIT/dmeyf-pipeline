"""BAJA+3 solo al entrenar (cambio peso-de-baja3, tarea 4.1): la corrida mensual no lee ni calcula la etiqueta BAJA+3,
y el diagnóstico del mes y el reporte dicen el significado del puntaje que declara el catálogo.

Con la muestra chica (DMEYF_MUESTRA_CONFIG): 202001 con el catálogo tc01 de la muestra, con el binario declarado como
entrenado con BAJA+3 a peso 0,25 (los modelos son los de tc01: la corrida no reentrena), y con RUTAS.target_2019_b3
apuntado a un archivo que no existe. Sin la muestra, solo la comprobación de que ningún módulo de la corrida nombra la
etiqueta."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")
MES = 202001


class TestCorridaNoLeeBaja3(unittest.TestCase):
    def test_ningun_modulo_de_la_corrida_nombra_la_etiqueta(self):
        # config.py define la ruta y catalogo.py escribe el texto del puntaje al derivar; nada más del pipeline la usa
        nombran = [p.name for p in (RAIZ / "pipeline_competencia02").rglob("*.py")
                   if any(x in p.read_text(encoding="utf-8") for x in ("target_2019_b3", "etiquetar_b3", "baja3"))
                   and p.name not in ("config.py", "catalogo.py")]
        self.assertEqual(nombran, [])


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestMesConCatalogoConBaja3(unittest.TestCase):
    def test_diagnostico_y_reporte_dicen_el_texto_del_catalogo(self):
        import importlib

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
        nombre = f"baja3_{os.getpid()}"
        with tempfile.TemporaryDirectory() as d:
            entorno = {k: v for k, v in os.environ.items() if k != "DMEYF_PG_URL"}
            entorno["DMEYF_CONFIG"] = MUESTRA
            entorno["DMEYF_TARGET_2019_B3"] = str(Path(d) / "no_existe" / "target_2019_b3.parquet")
            cat = json.loads((rutas.modelos / "estrategias_tc01.json").read_text(encoding="utf-8"))
            b = next(e for e in cat["estrategias"] if e["objetivo"] == "binary")
            pesos = {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": 0.25}
            baja3 = {"meses": [201903, 201904, 201905], "sha256": "0" * 64, "filas": {}}
            b.update({"pesos_clase": pesos, "baja3": baja3, "score": K.score_con_pesos(pesos, baja3),
                      "score_corto": K.score_corto({"pesos_clase": pesos, "baja3": baja3})})
            archivo = Path(d) / "estrategias_baja3.json"
            archivo.write_text(json.dumps(cat), encoding="utf-8")
            try:
                subprocess.run([sys.executable, "-m", "pipeline_competencia02.preparar_ejecucion", "--nombre", nombre,
                                "--hasta", "201912", "--catalogo", str(archivo)], cwd=RAIZ, env=entorno, check=True,
                               stdout=subprocess.DEVNULL)
                env = rutas.entornos / nombre
                subprocess.run([sys.executable, "-m", "pipeline_competencia02.correr_meses", "--ejecucion", str(env),
                                "--desde", str(MES), "--hasta", str(MES)], cwd=RAIZ, env=entorno, check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.assertFalse((Path(d) / "no_existe").exists())
                diag = json.loads(next(env.rglob(f"diagnosticos/{MES}/reporte.json")).read_text(encoding="utf-8"))
                rec = next(e for e in diag["estrategias"] if e["id"] == b["id"])
                self.assertEqual(rec["score_corto"], b["score_corto"])
                self.assertIn("tercer mes", rec["score_corto"])
                html = "\n".join(p.read_text(encoding="utf-8") for p in env.rglob("*.html"))
                self.assertIn("BAJA+3 a peso 0.25", html)
                self.assertIn("incluye bajas al tercer mes", html)
            finally:
                shutil.rmtree(rutas.entornos / nombre, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
