"""6.8: punta a punta con la muestra chica. Tres meses seguidos por el comando real (correr_meses → mensual), con el
registro en un esquema nuevo del Postgres local; las salidas tienen que tener los sha256 de la línea de base y el
registro las corridas, etapas y eventos esperados. Corre solo si DMEYF_MUESTRA_CONFIG apunta al config.toml de la
muestra (scripts/muestra_chica.py) y hay Postgres local; si no, se saltea (en GitHub Actions no hay datos)."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from pipeline_competencia02 import registro as R
from pruebas.test_registro import URL, base_local, hay_base_local

RAIZ = Path(__file__).resolve().parents[1]
MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")
BASE = RAIZ / "resultados" / "l01_linea_de_base_muestra_tc01.json"


@unittest.skipIf(not MUESTRA or not hay_base_local(), "sin muestra chica (DMEYF_MUESTRA_CONFIG) o sin Postgres local")
class TestPuntaAPunta(unittest.TestCase):
    def test_tres_meses_contra_la_linea_de_base(self):
        esquema, nombre = f"pruebas_e2e{os.getpid()}", f"e2e_{os.getpid()}"
        admin = base_local()
        R.migrar(admin, esquema)
        entorno = {**os.environ, "DMEYF_CONFIG": MUESTRA, "DMEYF_PG_URL": URL}
        modelos = subprocess.run([sys.executable, "-c", "from pipeline_competencia02.config import RUTAS; "
                                  "print(RUTAS.modelos, RUTAS.entornos)"], cwd=RAIZ, env=entorno,
                                 capture_output=True, text=True, check=True).stdout.split()
        try:
            rc = subprocess.run([sys.executable, "-m", "pipeline_competencia02.correr_meses", "--nueva", nombre,
                                 "--desde", "202001", "--hasta", "202003", "--catalogo",
                                 f"{modelos[0]}/estrategias_tc01.json", "--registro", esquema], cwd=RAIZ, env=entorno,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
            self.assertEqual(rc, 0)
            carpeta = Path(modelos[1]) / nombre
            comparar = subprocess.run([sys.executable, "scripts/linea_de_base.py", "--ejecucion", str(carpeta),
                                       "--comparar", str(BASE)], cwd=RAIZ, capture_output=True, text=True)
            self.assertEqual(comparar.returncode, 0, comparar.stdout)
            cur = admin.cursor()
            cur.execute(f"SELECT mes, estado, codigo_salida FROM {esquema}.corrida ORDER BY id")
            self.assertEqual([list(f) for f in cur.fetchall()],
                             [[202001, "completada", 0], [202002, "completada", 0], [202003, "completada", 0]])
            cur.execute(f"SELECT count(*) FILTER (WHERE estado = 'completada'), count(*) FROM {esquema}.etapa")
            completadas, total = cur.fetchone()
            self.assertEqual(completadas, total)
            from pipeline_competencia02.mensual import ETAPAS
            self.assertEqual(total, 3 * len(ETAPAS))
            cur.execute(f"SELECT count(DISTINCT corrida_id), count(*) FROM {esquema}.evento")
            corridas_con_eventos, eventos = cur.fetchone()
            self.assertEqual(corridas_con_eventos, 3)
            self.assertGreater(eventos, 3 * 28)
            cur.execute(f"SELECT count(*) FROM {esquema}.publicacion WHERE estado = 'publicado'")
            self.assertEqual(cur.fetchone()[0], 3)
        finally:
            cur = admin.cursor()
            cur.execute(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
            admin.commit()
            admin.close()


if __name__ == "__main__":
    unittest.main()
