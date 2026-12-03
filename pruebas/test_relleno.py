"""Relleno de faltantes comunes (features.sql_rellena, aprender_relleno y conteo_relleno; PLAN_PRUEBAS.md § 31),
sobre datos armados a mano."""
import unittest

import duckdb

from pipeline_competencia02.features import (aprender_relleno, conteo_relleno, crear_prev, sql_limpieza, sql_mes,
                                             sql_rellena, sql_tratada)

I1 = {"metodo": "ultimo_valor", "variables": ["v", "n"]}
I2 = {"metodo": "ultimo_valor_mediana", "variables": ["v", "n"], "reemplazo": {"v": 99.0, "n": 7}}
NULL = None

# (cliente, mes, v DOUBLE, n BIGINT, x DOUBLE). Cliente 1: v observado en 201901 y faltante de 201902 a 201906 (cinco
# meses seguidos); n faltante en 201903. Cliente 2: v nunca observado. Cliente 3: aparece en 201905.
FILAS = ([(1, 201901, 1.5, 10, NULL)] + [(1, m, NULL, 10 * (m % 100), NULL) for m in range(201902, 201907)]
         + [(2, m, NULL, 1, 5.0) for m in range(201901, 201907)]
         + [(3, 201905, NULL, NULL, 5.0), (3, 201906, 4.0, 3, 5.0)])
FILAS[2] = (1, 201903, NULL, NULL, NULL)


def conexion(filas=FILAS):
    con = duckdb.connect()
    con.execute("CREATE TABLE crudo (numero_de_cliente BIGINT, foto_mes INTEGER, v DOUBLE, n BIGINT, x DOUBLE)")
    con.executemany("INSERT INTO crudo VALUES (?, ?, ?, ?, ?)", filas)
    return con


def valores(con, sql, col):
    return {(c, m): v for c, m, v in con.execute(f"SELECT numero_de_cliente, foto_mes, {col} FROM ({sql})").fetchall()}


class TestSqlRellena(unittest.TestCase):
    def setUp(self):
        self.con = conexion()

    def test_sin_relleno_devuelve_src(self):
        for r in (None, {}, {"metodo": "ninguno", "variables": ["v"]}, {"metodo": "ultimo_valor", "variables": []}):
            self.assertEqual(sql_rellena("crudo", {}, r), "SELECT * FROM crudo")

    def test_ultimo_valor_sin_limite(self):
        v = valores(self.con, sql_rellena("crudo", {}, I1), "v")
        for m in range(201902, 201907):   # hasta cinco meses después del último observado
            self.assertEqual(v[(1, m)], 1.5)
        n = valores(self.con, sql_rellena("crudo", {}, I1), "n")
        self.assertEqual(n[(1, 201903)], 20)   # el de 201902
        self.assertEqual(v[(3, 201906)], 4.0)  # observado: no cambia

    def test_sin_valor_anterior(self):
        v1 = valores(self.con, sql_rellena("crudo", {}, I1), "v")
        v2 = valores(self.con, sql_rellena("crudo", {}, I2), "v")
        n2 = valores(self.con, sql_rellena("crudo", {}, I2), "n")
        self.assertIsNone(v1[(2, 201903)])
        self.assertIsNone(v1[(3, 201905)])
        self.assertEqual(v2[(2, 201903)], 99.0)
        self.assertEqual(n2[(3, 201905)], 7)
        self.assertEqual(v2[(1, 201904)], 1.5)   # el último valor antes que el reemplazo

    def test_solo_meses_anteriores(self):
        # el faltante de 201905 del cliente 3 no toma su valor de 201906
        self.assertIsNone(valores(self.con, sql_rellena("crudo", {}, I1), "v")[(3, 201905)])
        # agregar meses posteriores no cambia los anteriores
        con = conexion(FILAS + [(1, 201907, 8.0, 70, NULL), (2, 201907, 3.0, 1, 5.0)])
        antes = valores(self.con, sql_rellena("crudo", {}, I2), "v")
        despues = valores(con, sql_rellena("crudo", {}, I2), "v")
        self.assertEqual({k: x for k, x in despues.items() if k[1] <= 201906}, antes)

    def test_celdas_rotas_no_se_tocan_ni_son_fuente(self):
        filas = [(1, 201901, 1.0, 1, NULL), (1, 201902, 0.0, 2, NULL), (1, 201903, NULL, 3, NULL),
                 (2, 201901, NULL, 1, NULL), (2, 201902, NULL, 1, NULL)]
        con = conexion(filas)
        rotas = {201902: ["v"]}
        # con «faltante» la celda rota queda NULL; el relleno no la completa, y 201903 toma el valor de 201901
        src = sql_tratada("crudo", rotas, "faltante")
        v = valores(con, sql_rellena(f"({src})", rotas, I2), "v")
        self.assertIsNone(v[(1, 201902)])
        self.assertEqual(v[(1, 201903)], 1.0)
        self.assertIsNone(v[(2, 201902)])   # rota y faltante: ni el reemplazo
        self.assertEqual(v[(2, 201901)], 99.0)
        # con «ninguno» el cero que llegó roto tampoco sirve de fuente
        v = valores(con, sql_rellena("crudo", rotas, I1), "v")
        self.assertEqual(v[(1, 201902)], 0.0)
        self.assertEqual(v[(1, 201903)], 1.0)

    def test_celdas_de_la_limpieza_no_se_tocan(self):
        filas = [(1, m, float(m % 100), 1, NULL) for m in range(201901, 201908)] + [(1, 201908, NULL, 1, NULL)]
        con = conexion(filas)
        limpieza = {"cambio_definicion": {"v": 201906}}
        src = sql_limpieza("crudo", limpieza)
        v = valores(con, sql_rellena(f"({src})", {}, I2, limpieza), "v")
        for m in range(201901, 201906):
            self.assertIsNone(v[(1, m)])      # «todavía no se medía así»: ni último valor ni reemplazo
        self.assertEqual(v[(1, 201908)], 7.0)

    def test_variables_fuera_de_la_lista(self):
        x = valores(self.con, sql_rellena("crudo", {}, I2), "x")
        self.assertIsNone(x[(1, 201902)])
        self.assertEqual(x[(2, 201901)], 5.0)

    def test_tipos(self):
        tipos = lambda sql: [t for _, t, *_ in self.con.execute(f"DESCRIBE {sql}").fetchall()]  # noqa: E731
        self.assertEqual(tipos(sql_rellena("crudo", {}, I2)), tipos("SELECT * FROM crudo"))

    def test_metodo_desconocido(self):
        with self.assertRaisesRegex(ValueError, "mice"):
            sql_rellena("crudo", {}, {"metodo": "mice", "variables": ["v"]})
        with self.assertRaisesRegex(ValueError, "no numérico"):
            sql_rellena("crudo", {}, {**I2, "reemplazo": {"v": "1"}})

    def test_lags_de_un_valor_rellenado_y_cliente_sin_historia(self):
        self.con.execute(f"CREATE TABLE src AS {sql_rellena('crudo', {}, I1)}")
        crear_prev(self.con, "src")
        f = self.con.execute(f"SELECT numero_de_cliente, v, v_lag1, v_delta1 FROM ({sql_mes('src', ['v'], 201905)})"
                             ).fetchall()
        f = {c: r for c, *r in f}
        self.assertEqual(f[1], [1.5, 1.5, 0.0])   # el lag de 201904 es el valor rellenado
        self.assertEqual(f[3][1:], [None, None])  # cliente nuevo: lags faltantes


class TestAprenderYContar(unittest.TestCase):
    def setUp(self):
        self.con = conexion()

    def test_aprender(self):
        r = aprender_relleno(self.con, "crudo", ["v", "n", "x"], {}, None, [201903, 201904], "ultimo_valor_mediana",
                             umbral=0.8)
        self.assertEqual(r["variables"], ["n", "x"])
        self.assertEqual(r["excluidas"], {"v": 1.0})   # v: todo faltante en 201903–201904
        self.assertEqual(r["reemplazo"]["n"], 1)      # mediana de {40, 1, 1} (n de 201903 del cliente 1 es NULL)
        self.assertIsInstance(r["reemplazo"]["n"], int)
        self.assertIsInstance(r["reemplazo"]["x"], float)

    def test_meses_posteriores_no_cambian_lo_aprendido(self):
        con = conexion(FILAS + [(1, 201907, 8.0, 7000, NULL), (2, 201907, 3.0, 9000, 5.0)])
        a = aprender_relleno(self.con, "crudo", ["v", "n", "x"], {}, None, [201903, 201904], "ultimo_valor_mediana")
        b = aprender_relleno(con, "crudo", ["v", "n", "x"], {}, None, [201903, 201904], "ultimo_valor_mediana")
        self.assertEqual(a, b)

    def test_aprender_sin_celdas_rotas(self):
        filas = [(c, 201903, 0.0, 1, NULL) for c in range(1, 6)] + [(c, 201904, 9.0, 1, NULL) for c in range(1, 3)]
        r = aprender_relleno(conexion(filas), "crudo", ["v"], {201903: ["v"]}, None, [201903, 201904],
                             "ultimo_valor_mediana")
        self.assertEqual(r["reemplazo"]["v"], 9.0)   # los ceros rotos de 201903 no cuentan

    def test_conteo(self):
        c = conteo_relleno(self.con, "crudo", {}, I2, None, [201903, 201905])
        # 201903: cliente 1 (v y n faltantes, los dos con valor anterior), cliente 2 (v sin anterior: reemplazo)
        self.assertEqual(c["201903"], {"faltantes": 3, "ultimo_valor": 2, "reemplazo": 1, "quedan": 0})
        # 201905: cliente 1 (v), cliente 2 (v), cliente 3 (v y n, sin anterior)
        self.assertEqual(c["201905"], {"faltantes": 4, "ultimo_valor": 1, "reemplazo": 3, "quedan": 0})
        c1 = conteo_relleno(self.con, "crudo", {}, I1, None, [201905])
        self.assertEqual(c1["201905"]["quedan"], 3)
        self.assertEqual(conteo_relleno(self.con, "crudo", {}, None, None, [201905]), {})


class TestMismosValoresEnFabricaYCorridaConRelleno(unittest.TestCase):
    """Tarea 2.3: con el relleno del catálogo, las features de un mes de 2019 son iguales por el camino de la fábrica y
    por el de la corrida, y la calidad del mes dice el relleno y sus celdas."""
    RELLENO = {"metodo": "ultimo_valor_mediana", "variables": ["v", "n"], "reemplazo": {"v": 50.0, "n": 3}}

    def features(self, mes, relleno):
        import tempfile
        from pathlib import Path

        from entrenamiento.fabrica import vista_features
        from pipeline_competencia02 import incidentes
        from pipeline_competencia02.ejecutor import Contexto
        from pipeline_competencia02.etapas import calidad as etapa_calidad
        from pipeline_competencia02.etapas import features as etapa_features

        class Env:
            cfg = {"catalogo": {"tratamiento": "ultimo_valor", "relleno": relleno}}

            def leer(self, p):
                return Path(p).as_posix()
        meses = list(range(201901, mes + 1))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            con = duckdb.connect()
            # v faltante en tramos (cada 3.er cliente de 201902 a 201905: más de dos meses seguidos); n BIGINT faltante
            # para los clientes nuevos de 201904; y nunca se rellena; cada 7.º cliente falta en 201905
            con.execute("CREATE TABLE h AS SELECT r AS numero_de_cliente, m AS foto_mes, "
                        "CASE WHEN r % 3 = 0 AND m BETWEEN 201902 AND 201905 THEN NULL "
                        "     ELSE (r % 9 + m % 100)::DOUBLE END AS v, "
                        "CASE WHEN r >= 380 AND m = 201904 THEN NULL ELSE (r % 5 + m % 100)::BIGINT END AS n, "
                        "CASE WHEN r % 2 = 0 THEN NULL ELSE (r % 4)::DOUBLE END AS y "
                        f"FROM range(400) t(r), (SELECT unnest({meses}) AS m) "
                        "WHERE NOT (r % 7 = 0 AND m = 201905) AND NOT (r >= 380 AND m < 201904)")
            con.execute(f"COPY h TO '{(d / 'historia.parquet').as_posix()}' (FORMAT parquet)")
            por_mes = []
            for m in meses:
                ruta = d / f"foto_mes={m}.parquet"
                con.execute(f"COPY (SELECT * FROM h WHERE foto_mes = {m} ORDER BY numero_de_cliente) "
                            f"TO '{ruta.as_posix()}' (FORMAT parquet)")
                por_mes.append(ruta.as_posix())
            cf = duckdb.connect()
            vista_features(cf, [mes], "ultimo_valor", historia=d / "historia.parquet", relleno=relleno)
            fabrica = cf.execute("SELECT * FROM f ORDER BY numero_de_cliente").fetchall()
            cols = [c for c, *_ in cf.execute("DESCRIBE f").fetchall()]
            tipos_f = [t for _, t, *_ in cf.execute("DESCRIBE f").fetchall()]
            cm = duckdb.connect()
            ctx = Contexto(mes=mes, datos={"con": cm, "rep": {}, "pol": incidentes.Politica(), "env": Env(), "diag": d})
            n = con.execute(f"SELECT count(*) FROM h WHERE foto_mes = {mes}").fetchone()[0]
            ctx.resultados = {"validacion": {"hist": por_mes[:-1], "actual_pq": por_mes[-1], "filas": n},
                              "perfil": {"columnas": ["v", "n", "y"]}}
            ctx.resultados["calidad"] = etapa_calidad.correr(ctx)
            etapa_features.correr(ctx)
            ruta = (d / f"features_{mes}.parquet").as_posix()
            corrida = cm.execute(f"SELECT * FROM read_parquet('{ruta}') ORDER BY numero_de_cliente").fetchall()
            tipos_c = [t for _, t, *_ in cm.execute(f"DESCRIBE SELECT * FROM read_parquet('{ruta}')").fetchall()]
        return fabrica, corrida, cols, (tipos_f, tipos_c), ctx.datos["rep"]

    def test_mes_con_relleno(self):
        fabrica, corrida, cols, (tf, tc), rep = self.features(201905, self.RELLENO)
        self.assertEqual(fabrica, corrida)
        self.assertEqual(tf, tc)
        f = {r[0]: dict(zip(cols, r)) for r in fabrica}
        self.assertEqual(f[3]["v"], 3 % 9 + 1)                  # último valor: el de 201901, cuatro meses atrás
        self.assertEqual((f[3]["v_lag1"], f[3]["v_delta1"]), (4.0, 0.0))   # el lag de 201904 también rellenado
        self.assertEqual(f[380]["n_lag1"], 3)                   # cliente nuevo de 201904 sin n: el reemplazo
        self.assertIsNone(f[380]["n_lag2"])                     # sin segunda observación previa
        self.assertIsNone(f[2]["y"])                            # y no está en la lista
        cal = rep["calidad"]["relleno"]
        self.assertEqual((cal["metodo"], cal["variables"]), ("ultimo_valor_mediana", 2))
        self.assertGreater(cal["celdas"]["ultimo_valor"], 0)
        self.assertEqual(cal["celdas"]["quedan"], 0)

    def test_sin_relleno_no_hay_registro_ni_cambios(self):
        fabrica, corrida, cols, _, rep = self.features(201905, None)
        self.assertEqual(fabrica, corrida)
        self.assertNotIn("relleno", rep.get("calidad", {}))
        self.assertIsNone({r[0]: dict(zip(cols, r)) for r in fabrica}[3]["v"])


if __name__ == "__main__":
    unittest.main()
