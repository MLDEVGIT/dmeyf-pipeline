"""4.6: una prueba por etapa. Se corre 202001 completo con la muestra chica (la referencia) y después cada etapa sola,
en una carpeta preparada igual, a partir de las salidas guardadas de las anteriores (el mes tipado, el reporte, las
variables, las predicciones); cada una tiene que dar lo mismo que dentro de la corrida completa. Corre solo con
DMEYF_MUESTRA_CONFIG (el config.toml de scripts/muestra_chica.py); si no, se saltea."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import duckdb
import numpy as np
import psutil

RAIZ = Path(__file__).resolve().parents[1]
MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")
MES = 202001


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestEtapasSolas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["DMEYF_CONFIG"] = MUESTRA
        import importlib

        from pipeline_competencia02 import config
        importlib.reload(config)
        from pipeline_competencia02.config import RUTAS
        cls.RUTAS = RUTAS
        catalogo = str(RUTAS.modelos / "estrategias_tc01.json")
        entorno = {k: v for k, v in os.environ.items() if k != "DMEYF_PG_URL"}
        pid = os.getpid()
        cls.nombres = [f"etapas_ref_{pid}", f"etapas_sola_{pid}"]
        for n in cls.nombres:
            subprocess.run([sys.executable, "-m", "pipeline_competencia02.preparar_ejecucion", "--nombre", n,
                            "--hasta", "201912", "--catalogo", catalogo], cwd=RAIZ, env=entorno, check=True,
                           stdout=subprocess.DEVNULL)
        cls.ref, cls.sola = (RUTAS.entornos / n for n in cls.nombres)
        from pipeline_competencia02 import correr_meses
        importlib.reload(correr_meses)   # si otra prueba lo importó antes, tiene las rutas de la otra configuración
        cls.insumo = correr_meses.insumo(MES)
        rc = subprocess.run([sys.executable, "-m", "pipeline_competencia02.mensual", "--ejecucion", str(cls.ref),
                             "--mes", str(MES), "--copiar-desde", str(cls.insumo)], cwd=RAIZ, env=entorno,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
        assert rc == 0
        # las salidas guardadas de la referencia, copiadas adentro de la carpeta de la prueba (Entorno.leer no lee
        # fuera de su carpeta)
        cls.guardadas = cls.sola / "tmp" / "guardadas"
        shutil.copytree(cls.ref / "diagnosticos" / str(MES), cls.guardadas)
        shutil.copy(cls.ref / "historia" / f"foto_mes={MES}.parquet", cls.guardadas / f"foto_mes={MES}.parquet")
        cls.diag = cls.guardadas
        cls.rep = json.loads((cls.diag / "reporte.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        for p in (cls.ref, cls.sola):
            shutil.rmtree(p, ignore_errors=True)

    def contexto(self, con=None):
        from pipeline_competencia02 import incidentes as I
        from pipeline_competencia02.comun import Entorno
        from pipeline_competencia02.ejecutor import Contexto
        trabajo = Path(tempfile.mkdtemp(dir=self.sola / "tmp"))
        (trabajo / "diagnostico").mkdir()
        return Contexto(mes=MES, carpeta=self.sola, datos={
            "env": Entorno(self.sola), "rep": {"entrada": {"archivo": f"input/{MES}.csv"}}, "pol": I.Politica(),
            "tiempos": {}, "proc": psutil.Process(), "t0": 0.0, "entrada": self.sola / "input" / f"{MES}.csv",
            "copiar_desde": self.insumo, "trabajo": trabajo, "diag": trabajo / "diagnostico", "con": con,
            "registro": None})

    def con_mes(self):
        """DuckDB con la vista `actual` del mes tipado que guardó la referencia (su historia publicada)."""
        con = duckdb.connect()
        con.execute(f"CREATE VIEW actual AS SELECT * FROM read_parquet('{(self.guardadas / f'foto_mes={MES}.parquet').as_posix()}')")
        return con

    def validacion_guardada(self, ctx):
        hist = sorted(str(p) for p in (self.sola / "historia").glob("foto_mes=*.parquet"))
        esquema = {c: t for c, t in ctx.datos["env"].cfg["esquema_crudo"]}
        return {"hist": hist, "esquema": esquema, "actual_pq": self.guardadas / f"foto_mes={MES}.parquet",
                "filas": self.rep["validacion"]["filas"]}

    # ------------------------------------------------------------------ una prueba por etapa
    def test_recepcion(self):
        from pipeline_competencia02.etapas import recepcion
        ctx = self.contexto()
        recepcion.correr(ctx)
        self.assertEqual(ctx.datos["rep"]["entrada"]["sha256"], self.rep["entrada"]["sha256"])

    def test_validacion(self):
        from pipeline_competencia02.etapas import recepcion, validacion
        ctx = self.contexto()
        recepcion.correr(ctx)
        r = validacion.correr(ctx)
        ctx.datos["con"].close()
        self.assertEqual(sha(r["actual_pq"]), sha(self.ref / "historia" / f"foto_mes={MES}.parquet"))
        self.assertEqual(ctx.datos["rep"]["validacion"], self.rep["validacion"])

    def test_perfil(self):
        from pipeline_competencia02.etapas import perfil
        ctx = self.contexto(self.con_mes())
        ctx.datos["rep"]["validacion"] = self.rep["validacion"]
        ctx.resultados["validacion"] = self.validacion_guardada(ctx)
        perfil.correr(ctx)
        self.assertEqual(ctx.datos["rep"]["faltantes"], self.rep["faltantes"])
        self.assertEqual(ctx.datos["rep"]["categorias_columnas"], self.rep["categorias_columnas"])

    def test_calidad(self):
        from pipeline_competencia02.etapas import calidad
        ctx = self.contexto(duckdb.connect())
        ctx.resultados["validacion"] = self.validacion_guardada(ctx)
        ctx.resultados["perfil"] = {"columnas": [c for c in ctx.resultados["validacion"]["esquema"]
                                                 if c not in ("numero_de_cliente", "foto_mes")]}
        calidad.correr(ctx)
        self.assertEqual(ctx.datos["rep"]["calidad"], self.rep["calidad"])

    def test_features_y_verificacion(self):
        from pipeline_competencia02.etapas import features, verificar_features
        ctx = self.contexto(duckdb.connect())
        ctx.resultados["validacion"] = self.validacion_guardada(ctx)
        cols = [c for c in ctx.resultados["validacion"]["esquema"] if c not in ("numero_de_cliente", "foto_mes")]
        ctx.resultados["perfil"] = {"columnas": cols}
        cal = self.rep["calidad"]   # la máscara que guardó la corrida
        rotas = {int(m): v for m, v in cal["meses_con_rotas_en_la_historia"].items()}
        if cal["rotas"]:
            rotas[MES] = cal["rotas"]
        ctx.resultados["calidad"] = {"rotas": rotas, "tratamiento": cal["tratamiento"]}
        r = features.correr(ctx)
        con = ctx.datos["con"]
        q = lambda p: f"SELECT * FROM read_parquet('{Path(p).as_posix()}')"   # noqa: E731
        distintas = con.execute(f"SELECT count(*) FROM (({q(r['archivo'])}) EXCEPT ({q(self.diag / f'features_{MES}.parquet')}))").fetchone()[0]
        self.assertEqual(distintas, 0)
        self.assertEqual(r["filas"], self.rep["features"]["filas"])
        ctx.resultados["features"] = r
        verificar_features.correr(ctx)
        self.assertEqual(ctx.datos["rep"]["verificacion_features"], self.rep["verificacion_features"])
        con.close()

    def predicciones_guardadas(self):
        return duckdb.connect().execute(f"SELECT * FROM read_parquet('{(self.diag / f'predicciones_{MES}.parquet').as_posix()}') "
                                        f"ORDER BY numero_de_cliente").df()

    def test_inferencia(self):
        from pipeline_competencia02.etapas import inferencia
        ctx = self.contexto(duckdb.connect())
        ctx.datos["rep"]["features"] = self.rep["features"]
        ctx.resultados["validacion"] = {"filas": self.rep["validacion"]["filas"]}
        pred = [c for c, _ in json.loads((self.sola / "modelos" / "predictores.json").read_text())["predictores"]]
        ctx.resultados["features"] = {"archivo": self.diag / f"features_{MES}.parquet", "predictores": pred}
        r = inferencia.correr(ctx)
        ctx.datos["con"].close()
        p = self.predicciones_guardadas()
        orden = np.argsort(r["clientes"], kind="stable")
        self.assertTrue(np.array_equal(r["clientes"][orden], p["numero_de_cliente"].to_numpy()))
        for e in r["estrategias"]:
            self.assertTrue(np.array_equal(r["ensamble"][e["id"]][orden], p[f"{e['id']}__ensamble"].to_numpy()))

    def test_estrategias_y_escritura(self):
        from pipeline_competencia02.etapas import escritura, estrategias
        from pipeline_competencia02.etapas.inferencia import cargar_estrategias
        ctx = self.contexto(duckdb.connect())
        _, ests = cargar_estrategias(ctx.datos["env"])
        p = self.predicciones_guardadas()
        clientes = p["numero_de_cliente"].to_numpy(np.int64)
        semillas = {e["id"]: [p[f"{e['id']}__semilla_{m['semilla']}"].to_numpy() for m in e["modelos"]] for e in ests}
        ensamble = {e["id"]: p[f"{e['id']}__ensamble"].to_numpy() for e in ests}
        ctx.resultados["inferencia"] = {"estrategias": ests, "clientes": clientes, "semillas": semillas,
                                        "ensamble": ensamble, "filas": len(clientes)}
        ctx.resultados["estrategias"] = estrategias.correr(ctx)
        self.assertEqual(ctx.datos["rep"]["coincidencia"], self.rep["coincidencia"])
        r = escritura.correr(ctx)
        self.assertEqual(sha(ctx.datos["diag"] / f"decisiones_{MES}.csv"), sha(self.diag / f"decisiones_{MES}.csv"))
        self.assertEqual(sha(r["salida"]), sha(self.ref / "output" / f"churn_{MES}.csv"))


if __name__ == "__main__":
    unittest.main()
