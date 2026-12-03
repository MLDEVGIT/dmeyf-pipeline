"""Limpieza de datos rotos (features.sql_limpieza, PLAN_PRUEBAS.md § 29): cierre de trimestre y cambio de definición,
sobre datos armados a mano."""
import unittest

import duckdb

from pipeline_competencia02.features import crear_prev, sql_limpieza, sql_mes, sql_tratada

LIMPIEZA = {"cierre_trimestre": ["v"], "cambio_definicion": {"d": 201906}}


def conexion(filas):
    """filas: (cliente, mes, v, d, x)."""
    con = duckdb.connect()
    con.execute("CREATE TABLE crudo (numero_de_cliente BIGINT, foto_mes INTEGER, v DOUBLE, d DOUBLE, x DOUBLE)")
    con.executemany("INSERT INTO crudo VALUES (?, ?, ?, ?, ?)", filas)
    return con


def valores(con, sql, col):
    return {(c, m): v for c, m, v in con.execute(f"SELECT numero_de_cliente, foto_mes, {col} FROM ({sql})").fetchall()}


# cliente 1 en todos los meses 201901–201907; cliente 2 aparece en 201906 (sin el mes anterior);
# cliente 3 falta en 201902 y está en 201903 (su observación anterior es de 201901, no del mes calendario anterior)
FILAS = ([(1, m, 10.0 * (m % 100), 1.0 * (m % 100), 5.0) for m in range(201901, 201908)]
         + [(2, 201906, 60.0, 6.0, 5.0), (2, 201907, 70.0, 7.0, 5.0)]
         + [(3, 201901, 1.0, 1.0, 5.0), (3, 201903, 3.0, 3.0, 5.0)])


class TestSqlLimpieza(unittest.TestCase):
    def setUp(self):
        self.con = conexion(FILAS)

    def test_cierre_toma_el_mes_calendario_anterior(self):
        v = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "v")
        self.assertEqual(v[(1, 201903)], 20.0)    # el de 201902
        self.assertEqual(v[(1, 201906)], 50.0)    # el de 201905

    def test_no_toca_los_meses_que_no_son_cierre(self):
        v = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "v")
        for m in (201901, 201902, 201904, 201905, 201907):
            self.assertEqual(v[(1, m)], 10.0 * (m % 100))

    def test_sin_el_mes_anterior_queda_null(self):
        v = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "v")
        self.assertIsNone(v[(2, 201906)])         # cliente nuevo en el cierre
        self.assertIsNone(v[(3, 201903)])         # su anterior es de 201901, no de 201902

    def test_cambio_de_definicion(self):
        d = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "d")
        for m in range(201901, 201906):
            self.assertIsNone(d[(1, m)])
        self.assertEqual(d[(1, 201906)], 6.0)
        self.assertEqual(d[(1, 201907)], 7.0)

    def test_columnas_no_declaradas_sin_cambios(self):
        x = valores(self.con, sql_limpieza("crudo", LIMPIEZA), "x")
        self.assertTrue(all(v == 5.0 for v in x.values()))

    def test_sin_limpieza_es_la_misma_fuente(self):
        for lim in (None, {}, {"cierre_trimestre": [], "cambio_definicion": {}}):
            self.assertEqual(sql_limpieza("crudo", lim), "SELECT * FROM crudo")

    def test_cierre_con_el_mes_anterior_roto_usa_el_valor_tratado(self):
        # v está rota (en cero) en 201902 para todos: «último valor» la reemplaza por el de 201901, y el cierre de
        # 201903 toma ese valor tratado, no el cero que llegó
        filas = [(1, 201901, 10.0, 1.0, 5.0), (1, 201902, 0.0, 2.0, 5.0), (1, 201903, 99.0, 3.0, 5.0)]
        con = conexion(filas)
        con.execute(f"CREATE VIEW t AS {sql_tratada('crudo', {201902: ['v']}, 'ultimo_valor')}")
        v = valores(con, sql_limpieza("t", LIMPIEZA), "v")
        self.assertEqual(v[(1, 201902)], 10.0)
        self.assertEqual(v[(1, 201903)], 10.0)

    def test_lag_del_mes_siguiente_usa_el_valor_tratado(self):
        con = self.con
        con.execute(f"CREATE TABLE src AS {sql_limpieza('crudo', LIMPIEZA)}")
        crear_prev(con, "src")
        f = con.execute(f"SELECT v, v_lag1, v_delta1 FROM ({sql_mes('src', ['v', 'd', 'x'], 201904)}) "
                        "WHERE numero_de_cliente = 1").fetchone()
        self.assertEqual(f, (40.0, 20.0, 20.0))   # lag1 = 201903 tratado (= 201902), delta con ese valor

    def test_historia_cruda_sin_cambios(self):
        antes = self.con.execute("SELECT * FROM crudo ORDER BY 1, 2").fetchall()
        self.con.execute(f"CREATE TABLE s AS {sql_limpieza('crudo', LIMPIEZA)}")
        self.assertEqual(self.con.execute("SELECT * FROM crudo ORDER BY 1, 2").fetchall(), antes)




class TestMismosValoresEnFabricaYCorridaConLimpieza(unittest.TestCase):
    """Tarea 2.2: con la limpieza del catálogo, las features de un mes de cierre (201906) y del mes siguiente (201907,
    cuyo lag1 es el cierre tratado) son iguales por el camino de la fábrica y por el de la corrida."""
    LIM = {"cierre_trimestre": ["v"], "cambio_definicion": {"d": 201906}}

    def features(self, mes):
        import tempfile
        from pathlib import Path

        from entrenamiento.fabrica import vista_features
        from pipeline_competencia02 import incidentes
        from pipeline_competencia02.ejecutor import Contexto
        from pipeline_competencia02.etapas import calidad as etapa_calidad
        from pipeline_competencia02.etapas import features as etapa_features
        lim = self.LIM

        class Env:
            cfg = {"catalogo": {"tratamiento": "ultimo_valor", "limpieza": lim}}

            def leer(self, p):
                return Path(p).as_posix()
        meses = list(range(201901, mes + 1))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            con = duckdb.connect()
            # v salta en los cierres; d cambia en 201906; cada 7.º cliente falta en 201905 (sin mes anterior al cierre)
            con.execute("CREATE TABLE h AS SELECT r AS numero_de_cliente, m AS foto_mes, "
                        "(r % 9 + m % 100 + CASE WHEN m % 100 IN (3, 6) THEN 100 ELSE 0 END)::DOUBLE AS v, "
                        "(r % 5 * CASE WHEN m < 201906 THEN 10 ELSE 1 END)::DOUBLE AS d, (r % 4)::DOUBLE AS y "
                        f"FROM range(400) t(r), (SELECT unnest({meses}) AS m) WHERE NOT (r % 7 = 0 AND m = 201905)")
            con.execute(f"COPY h TO '{(d / 'historia.parquet').as_posix()}' (FORMAT parquet)")
            por_mes = []
            for m in meses:
                ruta = d / f"foto_mes={m}.parquet"
                con.execute(f"COPY (SELECT * FROM h WHERE foto_mes = {m} ORDER BY numero_de_cliente) "
                            f"TO '{ruta.as_posix()}' (FORMAT parquet)")
                por_mes.append(ruta.as_posix())
            cf = duckdb.connect()
            vista_features(cf, [mes], "ultimo_valor", historia=d / "historia.parquet", limpieza=lim)
            fabrica = cf.execute("SELECT * FROM f ORDER BY numero_de_cliente").fetchall()
            cols = [c for c, *_ in cf.execute("DESCRIBE f").fetchall()]
            cm = duckdb.connect()
            ctx = Contexto(mes=mes, datos={"con": cm, "rep": {}, "pol": incidentes.Politica(), "env": Env(), "diag": d})
            n = con.execute(f"SELECT count(*) FROM h WHERE foto_mes = {mes}").fetchone()[0]
            ctx.resultados = {"validacion": {"hist": por_mes[:-1], "actual_pq": por_mes[-1], "filas": n},
                              "perfil": {"columnas": ["v", "d", "y"]}}
            ctx.resultados["calidad"] = etapa_calidad.correr(ctx)
            etapa_features.correr(ctx)
            corrida = cm.execute(f"SELECT * FROM read_parquet('{(d / f'features_{mes}.parquet').as_posix()}') "
                                 "ORDER BY numero_de_cliente").fetchall()
        return fabrica, corrida, cols, ctx.datos["rep"]

    def test_mes_de_cierre(self):
        fabrica, corrida, cols, rep = self.features(201906)
        self.assertEqual(fabrica, corrida)
        salto = rep["calidad"]["salto_cierre"]["v"]   # evidencia del salto: llegó con +100, tratada = la de 201905
        self.assertGreater(salto["media_llego"], salto["media_mes_anterior"] + 99)
        self.assertLess(abs(salto["media_tratada"] - salto["media_mes_anterior"]), 1.0)
        f = dict(zip(cols, fabrica[1]))   # cliente 1: v de 201905 = 1 + 5
        self.assertEqual(f["v"], 6.0)
        self.assertIsNone(dict(zip(cols, fabrica[0]))["v"])   # cliente 0: falta en 201905 → NULL
        self.assertIsNone(f["d_lag1"])    # d de 201905: antes del cambio de definición

    def test_mes_siguiente_al_cierre(self):
        fabrica, corrida, cols, rep = self.features(201907)
        self.assertEqual(fabrica, corrida)
        self.assertNotIn("salto_cierre", rep.get("calidad", {}))   # 201907 no es cierre
        f = dict(zip(cols, fabrica[1]))
        self.assertEqual((f["v"], f["v_lag1"], f["v_delta1"]), (8.0, 6.0, 2.0))   # lag1 = 201906 tratado


MUESTRA = __import__("os").environ.get("DMEYF_MUESTRA_CONFIG")


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestSinLimpiezaElEntrenamientoNoCambia(unittest.TestCase):
    """Tarea 2.2: sin `limpieza` (el catálogo de la clase), la matriz de entrenamiento de la muestra chica es la misma
    que por el camino anterior a este cambio (sql_tratada como tabla src), así que los modelos de cf01 no cambian."""

    def test_misma_matriz(self):
        import importlib
        import json
        import os
        from unittest import mock

        import numpy as np

        from entrenamiento import fabrica as F
        from evaluacion import particiones as P
        from pipeline_competencia02 import calidad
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
        pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]

        def vista_de_main(con, meses, tratamiento, historia=None, limpieza=None, relleno=None):   # sin limpieza
            historia = historia or rutas.historico_2019
            con.execute(f"CREATE TEMP VIEW crudo AS SELECT * FROM read_parquet('{historia.as_posix()}') "
                        f"WHERE foto_mes <= {max(meses)}")
            cols = [c for c, *_ in con.execute("DESCRIBE crudo").fetchall() if c not in F.KEYS]
            props = calidad.proporciones_por_mes(con, "crudo", cols)
            rotas = {m: v for m, v in calidad.detectar_historia(props, calidad.umbrales()).items() if v}
            con.execute(f"CREATE TEMP TABLE src AS {sql_tratada('crudo', rotas, tratamiento)}")
            crear_prev(con, "src")
            con.execute("CREATE TEMP TABLE f AS " + " UNION ALL ".join(f"SELECT * FROM ({sql_mes('src', cols, m)})"
                                                                        for m in meses))
            return rotas
        with mock.patch.object(F, "RUTAS", rutas):
            X, clase = F.cargar_entrenamiento(pred, P.ENTRENAMIENTO, "ultimo_valor")
            with mock.patch.object(F, "vista_features", vista_de_main):
                X0, clase0 = F.cargar_entrenamiento(pred, P.ENTRENAMIENTO, "ultimo_valor")
        self.assertTrue(np.array_equal(clase, clase0))
        self.assertTrue(np.array_equal(X, X0, equal_nan=True))




if __name__ == "__main__":
    unittest.main()
