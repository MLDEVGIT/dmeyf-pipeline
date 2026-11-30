"""6.6: archivos que se rechazan. Sobre una carpeta de ejecución sintética, cada archivo mal formado termina con un
mensaje que dice qué encontró, no publica nada, y el mismo mes se procesa después con el archivo correcto."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import duckdb

from pipeline_competencia02 import incidentes as I
from pipeline_competencia02.comun import Entorno
from pipeline_competencia02.ejecutor import Contexto
from pipeline_competencia02.etapas import recepcion
from pipeline_competencia02.etapas.validacion import validar_entrada

ESQUEMA = [["numero_de_cliente", "BIGINT"], ["foto_mes", "BIGINT"], ["a", "BIGINT"], ["b", "DOUBLE"]]
BIEN = "numero_de_cliente,foto_mes,a,b\n1,202003,5,0.5\n2,202003,7,1.25\n3,202003,,2\n"
CASOS = {   # nombre -> (contenido del CSV, regla esperada, texto que el mensaje tiene que nombrar)
    "vacio": ("numero_de_cliente,foto_mes,a,b\n", "entrada_vacia", "0 filas"),
    "otro_mes": (BIEN.replace("202003", "202004"), "mes_distinto_del_pedido", "202004"),
    "repetidos": (BIEN + "2,202003,1,1\n", "claves_duplicadas", "numero_de_cliente"),
    "columna_de_mas": ("numero_de_cliente,foto_mes,a,b,c\n1,202003,5,0.5,9\n", "columnas_adicionales", "c"),
    "columna_de_menos": ("numero_de_cliente,foto_mes,a\n1,202003,5\n", "columnas_faltantes", "b"),
    "otro_orden": ("numero_de_cliente,foto_mes,b,a\n1,202003,0.5,5\n", "orden_de_columnas_distinto", "a"),
    "no_numerica": (BIEN.replace("7,1.25", "siete,1.25"), "valores_no_tipables", "a"),
}


class TestArchivosRechazados(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        for d in ("input", "output", "historia", "tmp"):
            (self.raiz / d).mkdir()
        (self.raiz / "entorno.json").write_text(json.dumps({"nombre": "t", "esquema_crudo": ESQUEMA,
                                                           "historia": {"meses": {}}}))
        con = duckdb.connect()
        for mes in (202001, 202002):
            con.execute(f"COPY (SELECT r::BIGINT AS numero_de_cliente, {mes}::BIGINT AS foto_mes, r::BIGINT AS a, "
                        f"r::DOUBLE AS b FROM range(1, 4) t(r)) TO "
                        f"'{(self.raiz / 'historia' / f'foto_mes={mes}.parquet').as_posix()}' (FORMAT parquet)")
        self.env = Entorno(self.raiz)

    def tearDown(self):
        self.tmp.cleanup()

    def validar(self, contenido: str):
        entrada = self.raiz / "input" / "202003.csv"
        entrada.write_text(contenido)
        trabajo = self.raiz / "tmp" / "t"
        shutil.rmtree(trabajo, ignore_errors=True)
        trabajo.mkdir()
        return validar_entrada(duckdb.connect(), self.env, entrada, 202003, trabajo, {}, I.Politica())

    def test_cada_caso_se_rechaza_con_su_motivo_y_despues_pasa(self):
        for nombre, (contenido, regla, texto) in CASOS.items():
            with self.subTest(nombre):
                with self.assertRaises(I.Rechazo) as r:
                    self.validar(contenido)
                reglas = [i["regla"] for i in r.exception.incidentes]
                self.assertIn(regla, reglas)
                self.assertIn(texto, str(r.exception))
                self.assertEqual(list((self.raiz / "output").iterdir()), [])        # no publica nada
                self.assertEqual(len(list((self.raiz / "historia").iterdir())), 2)
                hist, esquema, actual = self.validar(BIEN)                         # con el archivo correcto, pasa
                self.assertEqual(len(hist), 2)
                self.assertTrue(actual.exists())

    def test_archivo_que_falta(self):
        ctx = Contexto(mes=202003, datos={"rep": {"entrada": {"archivo": "input/202003.csv"}},
                                          "entrada": self.raiz / "input" / "202003.csv"})
        with self.assertRaisesRegex(FileNotFoundError, "no existe input/202003.csv"):
            recepcion.correr(ctx)


if __name__ == "__main__":
    unittest.main()
