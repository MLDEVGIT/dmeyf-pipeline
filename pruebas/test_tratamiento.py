"""Tratamiento de variables rotas antes de lags y deltas (features.sql_tratada), con valores calculados a mano.

La máscara es por mes (como la de control_calidad): una variable rota en un mes está rota para todos los clientes,
que la traen en 0.
"""
import unittest

import duckdb

from pipeline_competencia02.features import crear_prev, sql_mes, sql_tratada

SANO = {1: [10, 20, 30, 40, 50], 2: [11, 21, 31, 41, 51]}   # x de cada cliente en 201901..201905 sin romper
MESES = [201901, 201902, 201903, 201904, 201905]


def tabla(rotas, tratamiento):
    con = duckdb.connect()
    con.execute("CREATE TABLE crudo (numero_de_cliente BIGINT, foto_mes INTEGER, x DOUBLE, y DOUBLE)")
    filas = [(c, m, 0.0 if m in rotas else float(v), 1.0) for c, vs in SANO.items() for m, v in zip(MESES, vs)]
    con.executemany("INSERT INTO crudo VALUES (?, ?, ?, ?)", filas)
    con.execute(f"CREATE VIEW src AS {sql_tratada('crudo', {m: ['x'] for m in rotas}, tratamiento)}")
    return con


def x(con, cliente):
    return [r[0] for r in con.execute(f"SELECT x FROM src WHERE numero_de_cliente = {cliente} ORDER BY foto_mes").fetchall()]


def derivadas(con, mes, cliente):
    crear_prev(con, "src")
    return con.execute(f"SELECT x, x_lag1, x_delta1, x_lag2, x_delta2 FROM ({sql_mes('src', ['x', 'y'], mes)}) "
                       f"WHERE numero_de_cliente = {cliente}").fetchone()


class TestTratamiento(unittest.TestCase):
    def test_ninguno_deja_el_cero(self):
        self.assertEqual(x(tabla([201903], "ninguno"), 1), [10, 20, 0, 40, 50])

    def test_faltante_en_m_y_en_las_derivadas_de_m1_y_m2(self):
        con = tabla([201903], "faltante")
        self.assertEqual(x(con, 1), [10, 20, None, 40, 50])
        self.assertEqual(derivadas(con, 201904, 1), (40, None, None, 20, 20))   # M+1: lag1 y delta1 faltantes
        self.assertEqual(derivadas(con, 201905, 1), (50, 40, 10, None, None))   # M+2: lag2 y delta2 faltantes

    def test_ultimo_valor_rota_en_m(self):
        con = tabla([201903], "ultimo_valor")
        self.assertEqual(x(con, 1), [10, 20, 20, 40, 50])
        self.assertEqual(derivadas(con, 201904, 1), (40, 20, 20, 20, 20))       # M+1 usa el tratado, no el 0
        self.assertEqual(derivadas(con, 201905, 1), (50, 40, 10, 20, 30))       # M+2: lag2 = el tratado de M
        self.assertEqual(derivadas(con, 201903, 2), (21, 21, 0, 11, 10))

    def test_ultimo_valor_rota_en_m_menos_1_y_en_m(self):
        con = tabla([201903, 201904], "ultimo_valor")
        self.assertEqual(x(con, 2), [11, 21, 21, 21, 51])                     # nunca toma un mes roto

    def test_tres_meses_seguidos_cambio_de_regimen(self):
        con = tabla([201902, 201903, 201904], "ultimo_valor")
        self.assertEqual(x(con, 1), [10, 10, 10, None, 50])                   # al tercero deja de arrastrar

    def test_toda_la_historia_del_cliente_rota(self):
        # el cliente 3 aparece recién en 201903 y la variable está rota en 201903 y 201904: no hay valor sano
        con = tabla([201903, 201904], "ultimo_valor")
        con.execute("INSERT INTO crudo VALUES (3, 201903, 0, 1), (3, 201904, 0, 1)")
        self.assertEqual(x(con, 3), [None, None])
        self.assertEqual(derivadas(con, 201904, 3)[:3], (None, None, None))

    def test_otra_variable_no_se_toca(self):
        con = tabla([201903], "ultimo_valor")
        self.assertEqual(con.execute("SELECT sum(y), count(*) FROM src").fetchone(), (10.0, 10))


class TestMismosValoresEnFabricaYCorrida(unittest.TestCase):
    """7.5: con un tratamiento, las features de un mes son iguales por el camino de la fábrica (vista_features sobre
    la historia cruda) y por el de la corrida mensual (etapas calidad y features sobre la historia por mes)."""

    def test_igualdad(self):
        import tempfile
        from pathlib import Path

        from entrenamiento.fabrica import vista_features
        from pipeline_competencia02 import incidentes
        from pipeline_competencia02.ejecutor import Contexto
        from pipeline_competencia02.etapas import calidad as etapa_calidad
        from pipeline_competencia02.etapas import features as etapa_features

        class Env:   # la carpeta de la corrida: su catálogo declara el tratamiento con que se entrenó
            cfg = {"catalogo": {"tratamiento": "ultimo_valor"}}

            def leer(self, p):
                return Path(p).as_posix()
        meses = [201901, 201902, 201903, 201904, 201905]
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            con = duckdb.connect()
            con.execute("CREATE TABLE h AS SELECT r AS numero_de_cliente, m AS foto_mes, "
                        "CASE WHEN m = 201904 THEN 0 ELSE (r % 9 + m % 100)::DOUBLE END AS x, (r % 4)::DOUBLE AS y "
                        f"FROM range(400) t(r), (SELECT unnest({meses}) AS m)")
            con.execute(f"COPY h TO '{(d / 'historia.parquet').as_posix()}' (FORMAT parquet)")
            por_mes = []
            for m in meses:
                ruta = d / f"foto_mes={m}.parquet"
                con.execute(f"COPY (SELECT * FROM h WHERE foto_mes = {m} ORDER BY numero_de_cliente) "
                            f"TO '{ruta.as_posix()}' (FORMAT parquet)")
                por_mes.append(ruta.as_posix())
            # fábrica
            cf = duckdb.connect()
            rotas = vista_features(cf, [201905], "ultimo_valor", historia=d / "historia.parquet")
            fabrica = cf.execute("SELECT * FROM f ORDER BY numero_de_cliente").fetchall()
            # corrida mensual
            cm = duckdb.connect()
            ctx = Contexto(mes=201905, datos={"con": cm, "rep": {}, "pol": incidentes.Politica(), "env": Env(),
                                              "diag": d})
            ctx.resultados = {"validacion": {"hist": por_mes[:-1], "actual_pq": por_mes[-1], "filas": 400},
                              "perfil": {"columnas": ["x", "y"]}}
            ctx.resultados["calidad"] = etapa_calidad.correr(ctx)
            etapa_features.correr(ctx)
            corrida = cm.execute(f"SELECT * FROM read_parquet('{(d / 'features_201905.parquet').as_posix()}') "
                                 "ORDER BY numero_de_cliente").fetchall()
        self.assertEqual(rotas.get(201904), ["x"])
        self.assertEqual(ctx.resultados["calidad"]["rotas"].get(201904), ["x"])
        self.assertEqual(fabrica, corrida)
        self.assertTrue(all(fila[4] is not None for fila in corrida))   # x_lag1 (201904, rota): último valor, no NULL


if __name__ == "__main__":
    unittest.main()
