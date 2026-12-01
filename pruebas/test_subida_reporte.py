"""La copia pública del reporte sin atraso (tablero-unico, tarea 6.1), con la muestra chica y el Postgres local.

Se procesa 202001 con copia pública y `gs` simulado: un sitecustomize.py en una carpeta del PYTHONPATH reemplaza
respaldo.gs y envuelve RegistroCorrida.cerrar en cada proceso que lanza correr_meses, y anota en un archivo cada
subida (con los meses del reporte subido y el estado del mes en ese momento) y cada cierre de corrida.

- Al completar el mes, el reporte se sube dos veces: la etapa `respaldo` (el mes todavía publicado) y `mensual` al
  completar (el mes completado y con su tiempo total), antes de cerrar la corrida, con Cache-Control: no-store y como
  <esquema>/index.html.
- Si la subida del cierre falla, el mes queda completado y el código de salida no cambia; el error queda anotado.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pipeline_competencia02 import registro as R
from pruebas.test_registro import URL, base_local, hay_base_local

RAIZ = Path(__file__).resolve().parents[1]
MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")

SITECUSTOMIZE = r'''
import json, os, re
from pathlib import Path
from pipeline_competencia02 import respaldo, registro_corrida

ANOTAR = Path(os.environ["PRUEBA_GS_ANOTAR"])

def anotar(d):
    with open(ANOTAR, "a", encoding="utf-8") as f:
        f.write(json.dumps(d) + "\n")

def gs(*args, **opciones):
    if args[0] == "cp" and str(args[-1]).endswith("/index.html"):
        origen = Path(args[-2])
        meses = re.search(r'data-meses="([^"]*)"', origen.read_text(encoding="utf-8")).group(1)
        estado = json.loads((origen.parent / "meses" / "202001.json").read_text(encoding="utf-8"))
        anotar({"subida": list(args), "meses": meses, "estado": estado.get("estado"),
                "total": estado.get("total_desde_entrada_s")})
        if os.environ.get("PRUEBA_GS_FALLA") and estado.get("estado") == "completado":
            raise RuntimeError("bucket inalcanzable (simulado)")

respaldo.gs = gs
_cerrar = registro_corrida.RegistroCorrida.cerrar

def cerrar(self, *a, **k):
    anotar({"cerrar": a[0] if a else k.get("estado")})
    return _cerrar(self, *a, **k)

registro_corrida.RegistroCorrida.cerrar = cerrar
'''


@unittest.skipIf(not MUESTRA or not hay_base_local(), "sin muestra chica (DMEYF_MUESTRA_CONFIG) o sin Postgres local")
class TestSubidaAlCompletar(unittest.TestCase):
    def correr(self, falla: bool) -> tuple[int, list[dict], dict]:
        pid = os.getpid()
        esquema, nombre = f"pruebas_sub{pid}{int(falla)}", f"sub_{pid}_{int(falla)}"
        admin = base_local()
        R.migrar(admin, esquema)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
            anotado = Path(d) / "anotado.jsonl"
            entorno = {**os.environ, "DMEYF_CONFIG": MUESTRA, "DMEYF_PG_URL": URL, "PRUEBA_GS_ANOTAR": str(anotado),
                       "PYTHONPATH": os.pathsep.join([d, str(RAIZ)])}
            if falla:
                entorno["PRUEBA_GS_FALLA"] = "1"
            modelos, entornos = subprocess.run(
                [sys.executable, "-c", "from pipeline_competencia02.config import RUTAS; print(RUTAS.modelos, RUTAS.entornos)"],
                cwd=RAIZ, env=entorno, capture_output=True, text=True, check=True).stdout.split()
            carpeta = Path(entornos) / nombre
            try:
                rc = subprocess.run([sys.executable, "-m", "pipeline_competencia02.correr_meses", "--nueva", nombre,
                                     "--desde", "202001", "--hasta", "202001",
                                     "--catalogo", str(Path(modelos) / "estrategias_tc01.json"), "--registro", esquema,
                                     "--respaldo", "gs://falso-datos", "--reporte-publico", "gs://falso-reporte"],
                                    cwd=RAIZ, env=entorno, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
                lineas = [json.loads(x) for x in anotado.read_text(encoding="utf-8").splitlines()] if anotado.exists() else []
                est = json.loads((carpeta / "registro" / "meses" / "202001.json").read_text(encoding="utf-8"))
                return rc, lineas, est
            finally:
                shutil.rmtree(carpeta, ignore_errors=True)
                cur = admin.cursor()
                cur.execute(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
                admin.commit()
                admin.close()

    def test_dos_subidas_la_segunda_completada_antes_de_cerrar(self):
        rc, lineas, est = self.correr(falla=False)
        self.assertEqual(rc, 0)
        subidas = [x for x in lineas if "subida" in x]
        self.assertEqual([(x["estado"], x["meses"]) for x in subidas], [("publicado", "202001"), ("completado", "202001")])
        self.assertIsNotNone(subidas[1]["total"])   # con su tiempo total
        for x in subidas:
            self.assertEqual(x["subida"][:2], ["cp", "--cache-control=no-store"])
            self.assertTrue(x["subida"][-1].startswith("gs://falso-reporte/pruebas_sub"))   # <esquema>/index.html
        orden = ["subida" if "subida" in x else x["cerrar"] for x in lineas]
        self.assertEqual(orden[-2:], ["subida", "completada"])   # la segunda subida, antes de cerrar la corrida
        self.assertIsNone(est["tiempos_finales"]["subida_reporte_error"])

    def test_subida_que_falla_no_cambia_el_codigo(self):
        rc, lineas, est = self.correr(falla=True)
        self.assertEqual(rc, 0)
        self.assertEqual(est["estado"], "completado")
        self.assertIn("bucket inalcanzable", est["tiempos_finales"]["subida_reporte_error"])
        self.assertEqual([x["cerrar"] for x in lineas if "cerrar" in x], ["completada"])


if __name__ == "__main__":
    unittest.main()
