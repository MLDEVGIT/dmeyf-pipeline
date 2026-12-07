"""Muestreo solo al entrenar (cambio muestreo-de-continua, tarea 2.3): la corrida mensual no lee `muestreo_continua`.

Con la muestra chica (DMEYF_MUESTRA_CONFIG): 202001 con el catálogo tc01 de la muestra y con el mismo catálogo con
`muestreo_continua` declarado en cada estrategia dan el mismo churn_202001.csv, byte a byte. Sin la muestra, solo la
comprobación de que ningún módulo de la corrida nombra el campo."""
import hashlib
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


class TestCorridaNoLeeElMuestreo(unittest.TestCase):
    def test_ningun_modulo_de_la_corrida_nombra_el_campo(self):
        # catalogo.py lo escribe al derivar los brazos de M01; nada más del pipeline lo lee, salvo el reajuste, que desde
        # todos-los-meses (design, decisión 9) entrena con el muestreo de su receta, la de la sustituta. La inferencia y
        # las demás etapas de la corrida no lo leen.
        nombran = [p.name for p in (RAIZ / "pipeline_competencia02").rglob("*.py")
                   if "muestreo_continua" in p.read_text(encoding="utf-8") and p.name not in ("catalogo.py", "reajuste.py")]
        self.assertEqual(nombran, [])


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestMesConCatalogoConMuestreo(unittest.TestCase):
    def test_misma_salida(self):
        import importlib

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
        entorno = {k: v for k, v in os.environ.items() if k != "DMEYF_PG_URL"}
        entorno["DMEYF_CONFIG"] = MUESTRA
        base = rutas.modelos / "estrategias_tc01.json"
        pid = os.getpid()
        nombres = [f"muestreo_sin_{pid}", f"muestreo_con_{pid}"]
        with tempfile.TemporaryDirectory() as d:
            cat = json.loads(base.read_text(encoding="utf-8"))
            for e in cat["estrategias"]:
                e["muestreo_continua"] = {"fraccion": 0.25, "peso": 4.0, "muestra": "semilla del modelo"}
            con = Path(d) / "estrategias_con_muestreo.json"
            con.write_text(json.dumps(cat), encoding="utf-8")
            salidas = []
            try:
                for nombre, catalogo in zip(nombres, (base, con)):
                    subprocess.run([sys.executable, "-m", "pipeline_competencia02.preparar_ejecucion", "--nombre",
                                    nombre, "--hasta", "201912", "--catalogo", str(catalogo)], cwd=RAIZ,
                                   env=entorno, check=True, stdout=subprocess.DEVNULL)
                    env = rutas.entornos / nombre
                    subprocess.run([sys.executable, "-m", "pipeline_competencia02.correr_meses", "--ejecucion",
                                    str(env), "--desde", str(MES), "--hasta", str(MES)], cwd=RAIZ, env=entorno, check=True,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    salida = next(env.rglob(f"churn_{MES}.csv"))
                    salidas.append(hashlib.sha256(salida.read_bytes()).hexdigest())
                    filas = salida.read_text(encoding="utf-8").strip().splitlines()
                    self.assertGreater(len(filas), 1)
            finally:
                for nombre in nombres:
                    shutil.rmtree(rutas.entornos / nombre, ignore_errors=True)
        self.assertEqual(salidas[0], salidas[1])


if __name__ == "__main__":
    unittest.main()
