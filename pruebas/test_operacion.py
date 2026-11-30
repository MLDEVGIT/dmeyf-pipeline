"""6.7: pruebas de operación, cada una con rechazo o error claro y sin publicación, sobre carpetas sintéticas.
(Dos corridas a la vez: pruebas/test_registro_corrida.py::test_dos_corridas_a_la_vez.)"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import duckdb
import psutil

from pipeline_competencia02 import estado_mes as EM
from pipeline_competencia02 import incidentes as I
from pipeline_competencia02.comun import ROL_ALTERNATIVA, ROL_OFICIAL, Entorno
from pipeline_competencia02.etapas.inferencia import cargar_estrategias
from pipeline_competencia02.etapas.verificar_features import verificar_features
from pruebas.test_archivos_rechazados import BIEN, ESQUEMA


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class TestOperacion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        for d in ("input", "output", "historia", "tmp/t", "modelos/bin", "registro/meses", "diagnosticos"):
            (self.raiz / d).mkdir(parents=True)
        self.cfg = {"nombre": "t", "esquema_crudo": ESQUEMA, "historia": {"meses": {}}, "catalogo": {}}
        self.escribir_cfg()

    def escribir_cfg(self):
        (self.raiz / "entorno.json").write_text(json.dumps(self.cfg))

    def tearDown(self):
        self.tmp.cleanup()

    def historia(self, meses):
        con = duckdb.connect()
        for mes in meses:
            con.execute(f"COPY (SELECT r::BIGINT AS numero_de_cliente, {mes}::BIGINT AS foto_mes, r::BIGINT AS a, "
                        f"r::DOUBLE AS b FROM range(1, 4) t(r)) TO "
                        f"'{(self.raiz / 'historia' / f'foto_mes={mes}.parquet').as_posix()}' (FORMAT parquet)")

    def validar(self):
        from pipeline_competencia02.etapas.validacion import validar_entrada
        entrada = self.raiz / "input" / "202003.csv"
        entrada.write_text(BIEN)
        return validar_entrada(duckdb.connect(), Entorno(self.raiz), entrada, 202003, self.raiz / "tmp" / "t", {},
                               I.Politica())

    def test_mes_ya_procesado(self):
        (self.raiz / "registro" / "meses" / "202003.json").write_text(
            json.dumps({"mes": 202003, "estado": "completado", "ejecucion": "x", "intentos": []}))
        ok, motivo, _ = EM.adquirir(self.raiz / "registro", 202003, "y", psutil.Process())
        self.assertFalse(ok)
        self.assertIn("completado", motivo)

    def test_mes_fuera_de_orden(self):
        self.historia([202001])                    # falta 202002: pedir 202003 está fuera de orden
        with self.assertRaises(I.Rechazo) as r:
            self.validar()
        self.assertIn("mes_fuera_de_secuencia", [i["regla"] for i in r.exception.incidentes])
        self.assertEqual(list((self.raiz / "output").iterdir()), [])

    def test_disco_sin_la_historia_del_mes_anterior(self):
        self.historia([202001, 202002])
        (self.raiz / "historia" / "foto_mes=202002.parquet").unlink()
        with self.assertRaisesRegex(I.Rechazo, "se esperaba que terminara en 202002"):
            self.validar()

    def test_catalogo_con_un_modelo_alterado(self):
        modelo = self.raiz / "modelos" / "bin" / "semilla_1.txt"
        modelo.write_text("tree\nversion=v4\n")
        cat = {"version": 1, "estado": "x", "estrategias": [
            {"id": "b", "rol": ROL_OFICIAL, "objetivo": "binary", "modelos": [
                {"archivo": "bin/semilla_1.txt", "sha256": sha(modelo), "arboles": 1}]},
            {"id": "m", "rol": ROL_ALTERNATIVA, "objetivo": "multiclass", "modelos": []}]}
        (self.raiz / "modelos" / "estrategias.json").write_text(json.dumps(cat))
        (self.raiz / "modelos" / "predictores.json").write_text(json.dumps({"predictores": [["a", "BIGINT"]]}))
        self.cfg["catalogo"]["sha256"] = sha(self.raiz / "modelos" / "estrategias.json")
        self.escribir_cfg()
        modelo.write_text("tree\nversion=v4\nalterado\n")
        with self.assertRaisesRegex(RuntimeError, "sha256 distinto del catálogo"):
            cargar_estrategias(Entorno(self.raiz))
        (self.raiz / "modelos" / "estrategias.json").write_text(json.dumps({**cat, "estado": "y"}))
        with self.assertRaisesRegex(RuntimeError, "el catálogo de la ejecución cambió"):
            cargar_estrategias(Entorno(self.raiz))

    def test_variables_que_no_coinciden_con_el_catalogo(self):
        (self.raiz / "modelos" / "predictores.json").write_text(json.dumps(
            {"predictores": [["a", "BIGINT"], ["b", "DOUBLE"]], "definicion": "x"}))
        feat = self.raiz / "tmp" / "f.parquet"
        con = duckdb.connect()
        con.execute(f"COPY (SELECT 1::BIGINT AS numero_de_cliente, 202003 AS foto_mes, 1.5::DOUBLE AS a, "
                    f"2.0::DOUBLE AS b) TO '{feat.as_posix()}' (FORMAT parquet)")
        con.execute("CREATE TABLE prev AS SELECT 1::BIGINT AS numero_de_cliente, 202003 AS foto_mes, "
                    "NULL::INTEGER AS m1, NULL::INTEGER AS m2")
        with self.assertRaisesRegex(ValueError, "no coinciden con las del entrenamiento"):
            verificar_features(con, Entorno(self.raiz), feat, ["a", "b"], 202003, I.Politica())   # a no es BIGINT


if __name__ == "__main__":
    unittest.main()
