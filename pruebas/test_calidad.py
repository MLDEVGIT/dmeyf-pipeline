"""Detección de variables rotas (pipeline_competencia02/calidad.py).

Casos sintéticos y la historia de 2019, desde las proporciones versionadas en resultados/c01_calidad_2019.json
(agregados por mes, sin el dataset).
"""
import json
import unittest
from pathlib import Path

import duckdb

from pipeline_competencia02 import calidad

RAIZ = Path(__file__).resolve().parents[1]
RESULTADO = RAIZ / "resultados" / "c01_calidad_2019.json"
U = calidad.umbrales()
RENTABILIDAD_Y_COMISIONES = {"mrentabilidad", "mrentabilidad_annual", "mcomisiones", "ccomisiones_otras",
                             "mcomisiones_otras", "mactivos_margen", "mpasivos_margen"}


def p(ceros, nulos=0.0):
    return {"ceros": ceros, "nulos": nulos}


class Sinteticos(unittest.TestCase):
    def test_variable_toda_en_cero(self):
        hist = [{"x": p(0.30)}, {"x": p(0.32)}, {"x": p(0.31)}]
        d = calidad.detectar({"x": p(1.0)}, hist, U)
        self.assertTrue(d["x"]["rota"])
        self.assertEqual(d["x"]["motivo"], "ceros_casi_todo")

    def test_siempre_casi_toda_cero_no_se_marca(self):
        hist = [{"x": p(0.995)}, {"x": p(0.997)}, {"x": p(0.996)}]
        self.assertFalse(calidad.detectar({"x": p(1.0)}, hist, U)["x"]["rota"])

    def test_salto_de_faltantes(self):
        hist = [{"x": p(0.1, 0.05)}, {"x": p(0.1, 0.04)}]
        d = calidad.detectar({"x": p(0.1, 0.60)}, hist, U)
        self.assertEqual(d["x"]["motivo"], "nulos_salto")

    def test_variable_nueva_no_se_marca(self):
        # vale NULL hasta un mes (sin proporción de ceros) y desde ahí trae valores: no está rota
        hist = [{"x": p(None, 1.0)}, {"x": p(None, 1.0)}]
        self.assertFalse(calidad.detectar({"x": p(0.45, 0.0)}, hist, U)["x"]["rota"])

    def test_primer_mes_sin_historia(self):
        self.assertEqual(calidad.rotas(calidad.detectar({"x": p(1.0)}, [], U)), [])

    def test_baja_de_ceros_no_se_marca(self):
        hist = [{"x": p(0.9)}, {"x": p(0.9)}]
        self.assertFalse(calidad.detectar({"x": p(0.1)}, hist, U)["x"]["rota"])

    def test_proporciones_con_duckdb(self):
        con = duckdb.connect()
        con.execute("CREATE TABLE t AS SELECT * FROM (VALUES (201901, 1, 0, NULL), (201901, 2, 5, NULL), "
                    "(201901, 3, 0, NULL), (201901, 4, NULL, NULL)) v(foto_mes, numero_de_cliente, a, b)")
        props = calidad.proporciones_por_mes(con, "t", ["foto_mes", "numero_de_cliente", "a", "b"])
        self.assertEqual(set(props[201901]), {"a", "b"})
        self.assertAlmostEqual(props[201901]["a"]["ceros"], 2 / 3)   # sobre los observados
        self.assertAlmostEqual(props[201901]["a"]["nulos"], 1 / 4)   # sobre todas las filas
        self.assertIsNone(props[201901]["b"]["ceros"])


class Historia2019(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        res = json.loads(RESULTADO.read_text(encoding="utf-8"))
        cls.props = {int(m): {v: p(c, n) for v, (c, n) in pm.items()} for m, pm in res["proporciones"].items()}
        cls.rotas = calidad.detectar_historia(cls.props, U)

    def test_solo_2019(self):
        self.assertEqual((min(self.props), max(self.props)), (201901, 201912))

    def test_marca_rentabilidad_y_comisiones_en_201905_y_201910(self):
        self.assertTrue(RENTABILIDAD_Y_COMISIONES <= set(self.rotas[201905]), self.rotas[201905])
        self.assertTrue(RENTABILIDAD_Y_COMISIONES <= set(self.rotas[201910]), self.rotas[201910])

    def test_no_marca_las_que_siempre_fueron_casi_todas_cero(self):
        casi_cero = {v for v in self.props[201901]
                     if all((self.props[m][v]["ceros"] or 0) > 0.99 for m in self.props)}
        self.assertGreater(len(casi_cero), 10)
        marcadas = {v for vs in self.rotas.values() for v in vs}
        self.assertEqual(casi_cero & marcadas, set())

    def test_meses_sanos(self):
        for m in (201902, 201908, 201911, 201912):
            self.assertEqual(self.rotas[m], [], m)


class EtapaCalidad(unittest.TestCase):
    """La etapa calidad con una variable sintética toda en cero en el mes: queda rota y hay una fila por variable
    para el mes en control_calidad (7.2)."""

    def test_variable_toda_en_cero(self):
        import tempfile
        from pipeline_competencia02.ejecutor import Contexto
        from pipeline_competencia02.etapas import calidad as etapa
        from pipeline_competencia02 import incidentes as I

        class Registro:
            id, filas = 1, None

            def control_calidad(self, filas):
                self.filas = filas

        class Env:
            def leer(self, p):
                return Path(p).as_posix()

        with tempfile.TemporaryDirectory() as d:
            con = duckdb.connect()
            rutas = []
            for i, mes in enumerate((201903, 201904, 201905, 201906, 201907)):
                ruta = Path(d) / f"foto_mes={mes}.parquet"
                rota = mes == 201907
                con.execute(f"COPY (SELECT r AS numero_de_cliente, {mes} AS foto_mes, "
                            f"{'0' if rota else '(r % 7 + 1)'}::DOUBLE AS x, (r % 5)::DOUBLE AS y "
                            f"FROM range(500) t(r)) TO '{ruta.as_posix()}' (FORMAT parquet)")
                rutas.append(ruta.as_posix())
            registro, pol = Registro(), I.Politica()
            ctx = Contexto(mes=201907, datos={"con": con, "rep": {}, "pol": pol, "env": Env(), "registro": registro})
            ctx.resultados = {"validacion": {"hist": rutas[:-1], "actual_pq": rutas[-1]},
                              "perfil": {"columnas": ["x", "y"]}}
            r = etapa.correr(ctx)
        self.assertEqual(r["rotas"].get(201907), ["x"])
        self.assertEqual(sorted(f[2] for f in registro.filas), ["x", "y"])          # una fila por variable
        fila_x = next(f for f in registro.filas if f[2] == "x")
        self.assertEqual((fila_x[1], fila_x[3], fila_x[6]), (201907, 1.0, "rota_ninguno"))   # sin catálogo: ninguno
        self.assertGreater(fila_x[5], 1.0)                                            # PSI alto
        self.assertIn("variable_rota", [i["regla"] for i in pol.incidentes])


class MesDegradadoYRegimen(unittest.TestCase):
    """7.6: pocas rotas = aviso; más rotas que el límite = mes degradado con la lista, misma estrategia; tres meses
    seguidos = cambio de régimen."""

    def correr(self, rotas_por_mes: dict[int, list[str]], n_variables=14):
        import tempfile
        from pipeline_competencia02 import incidentes as I
        from pipeline_competencia02.ejecutor import Contexto
        from pipeline_competencia02.etapas import calidad as etapa

        class Env:
            def leer(self, p):
                return Path(p).as_posix()
        variables = [f"v{i}" for i in range(n_variables)]
        meses = (201903, 201904, 201905, 201906, 201907, 201908)
        with tempfile.TemporaryDirectory() as d:
            con = duckdb.connect()
            rutas = []
            for mes in meses:
                cols = ", ".join(f"{'0' if v in rotas_por_mes.get(mes, []) else '(r % 7 + 1)'}::DOUBLE AS {v}"
                                 for v in variables)
                ruta = Path(d) / f"foto_mes={mes}.parquet"
                con.execute(f"COPY (SELECT r AS numero_de_cliente, {mes} AS foto_mes, {cols} FROM range(300) t(r)) "
                            f"TO '{ruta.as_posix()}' (FORMAT parquet)")
                rutas.append(ruta.as_posix())
            rep, pol = {}, I.Politica()
            ctx = Contexto(mes=meses[-1], datos={"con": con, "rep": rep, "pol": pol, "env": Env()})
            ctx.resultados = {"validacion": {"hist": rutas[:-1], "actual_pq": rutas[-1]},
                              "perfil": {"columnas": variables}}
            etapa.correr(ctx)
        return rep["calidad"], [i["regla"] for i in pol.incidentes]

    def test_marca_exactamente_las_inyectadas(self):
        # 6.3: una sola, las 9 de un patrón como el de 201905 y 40 a la vez; la corrida sigue y el reporte las lista
        for n in (1, 9, 40):
            with self.subTest(rotas=n):
                inyectadas = [f"v{i}" for i in range(n)]
                cal, reglas = self.correr({201908: inyectadas}, n_variables=45)
                self.assertEqual(sorted(cal["rotas"]), sorted(inyectadas))
                self.assertIn("variable_rota", reglas)
                self.assertEqual(cal["degradado"], n > U["limite_degradado"])

    def test_casi_toda_cero_siempre_no_se_marca(self):
        cal, _ = self.correr({m: ["v1"] for m in (201903, 201904, 201905, 201906, 201907, 201908)})
        self.assertNotIn("v1", cal["rotas"])

    def test_pocas_rotas_avisan(self):
        cal, reglas = self.correr({201908: ["v0", "v1"]})
        self.assertEqual((cal["rotas"], cal["degradado"]), (["v0", "v1"], False))
        self.assertEqual(reglas, ["variable_rota"])

    def test_muchas_rotas_degradan_el_mes(self):
        muchas = [f"v{i}" for i in range(U["limite_degradado"] + 1)]
        cal, reglas = self.correr({201908: muchas})
        self.assertTrue(cal["degradado"])
        self.assertEqual(sorted(cal["rotas"]), sorted(muchas))
        self.assertIn("mes_degradado", reglas)

    def test_tres_meses_seguidos_cambio_de_regimen(self):
        cal, reglas = self.correr({201906: ["v3"], 201907: ["v3"], 201908: ["v3"]})
        self.assertEqual(cal["cambio_de_regimen"], ["v3"])
        self.assertIn("cambio_de_regimen", reglas)


if __name__ == "__main__":
    unittest.main()
