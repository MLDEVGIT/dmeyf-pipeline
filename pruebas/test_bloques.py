"""Bloques de variables (variables-de-tendencia-y-evento, PLAN_PRUEBAS.md § 38): tendencia, razones del mes y evento.

Todo con historias sintéticas (sin el dataset). Cada bloque se compara contra una cuenta independiente hecha en Python
(`referencia`), y además: ejemplos de la pendiente hechos a mano, cambio de año, 201903 con la ventana truncada, sin
fuga (los meses posteriores no cambian nada), variables rotas dentro de la ventana, e igualdad bit a bit entre el
camino de la fábrica y el de la corrida mensual.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb
import numpy as np

from pipeline_competencia02 import catalogo as K
from pipeline_competencia02 import features as FE

# las columnas que necesitan los bloques, y una cualquiera (`x`) para la tendencia
COLS = sorted(set(FE.NECESITA["razones"]) | set(FE.EVENTO)) + ["x"]


def historia(con, meses, n=240, tabla="h"):
    """Una historia sintética: valores que dependen del cliente, la columna y el mes, con NULL, ceros y negativos;
    cada mes falta 1 de cada 9 clientes (meses salteados) y los clientes ≥ 200 recién aparecen en el tercer mes."""
    exprs = []
    for j, c in enumerate(COLS):
        valor = f"((r * 31 + {j} * 17 + (m % 100) * (m % 100) * 3 + (m % 7) * r) % 1000 - 300)"
        tipo = "BIGINT" if c.startswith("c") else "DOUBLE"
        exprs.append(f"CASE WHEN (r * 7 + {j} * 13 + m) % 11 = 0 THEN NULL WHEN (r + {j} + m) % 5 = 0 THEN 0 "
                     f"ELSE {valor} * {'1' if tipo == 'BIGINT' else '1.5'} END::{tipo} AS \"{c}\"")
    con.execute(f"CREATE OR REPLACE TABLE {tabla} AS SELECT r AS numero_de_cliente, m AS foto_mes, {', '.join(exprs)} "
                f"FROM range({n}) t(r), (SELECT unnest({list(meses)}) AS m) "
                f"WHERE (r + m) % 9 <> 0 AND NOT (r >= 200 AND m < {list(meses)[2]})")


def variables(con, src, mes, bloques):
    """{cliente: {variable: valor}} del mes con sql_mes (la fuente pasa antes por sql_razones, como en la corrida)."""
    con.execute(f"CREATE OR REPLACE TEMP VIEW fuente AS {FE.sql_razones(src, bloques)}")
    FE.crear_prev(con, "fuente")
    cur = con.execute(FE.sql_mes("fuente", COLS, mes, bloques))
    nombres = [d[0] for d in cur.description]
    return {f[0]: dict(zip(nombres, f)) for f in cur.fetchall()}, nombres


def filas(con, src):
    cur = con.execute(f"SELECT * FROM {src}")
    nombres = [d[0] for d in cur.description]
    return {(f[0], f[1]): dict(zip(nombres, f)) for f in cur.fetchall()}


def referencia(h: dict, cliente: int, mes: int) -> dict:
    """Las variables de ventana y las razones de (cliente, mes), contadas en Python sobre las filas de la historia."""
    ventana = [h.get((cliente, m)) for m in FE.meses_ventana(mes)]   # [t, t−1, t−2, t−3]; None si no estuvo
    out = {"meses_presentes4": sum(f is not None for f in ventana)}
    for c in COLS:
        puntos = [(-k, float(f[c])) for k, f in enumerate(ventana) if f is not None and f[c] is not None]
        out[f"{c}_tend4"] = (float(np.polyfit(*zip(*puntos), 1)[0]) if len(puntos) >= 3 else None)
    for c in FE.EVENTO:
        out[f"{c}_ceros4"] = sum(f is not None and f[c] == 0 for f in ventana)
        out[f"{c}_desde4"] = next((k for k, f in enumerate(ventana) if f is not None and f[c] is not None
                                   and f[c] > 0), 4)
    actual = ventana[0]
    for n, cs in FE.SUMAS.items():
        vals = [actual[c] for c in cs]
        out[n] = None if all(v is None for v in vals) else float(sum(v or 0 for v in vals))
    for n, (num, den) in FE.COCIENTES.items():
        out[n] = out[num] / out[den] if out[num] is not None and out[den] is not None and out[den] > 0 else None
    return out


class TestVentana(unittest.TestCase):
    def test_cruza_el_cambio_de_ano(self):
        self.assertEqual(FE.meses_ventana(202002), [202002, 202001, 201912, 201911])
        self.assertEqual(FE.meses_ventana(202001), [202001, 201912, 201911, 201910])

    def test_dentro_del_ano(self):
        self.assertEqual(FE.meses_ventana(201903), [201903, 201902, 201901, 201812])

    def test_bloque_desconocido_o_repetido(self):
        for malos in (["tendencias"], ["evento", "evento"]):
            with self.assertRaises(ValueError):
                FE.comprobar_bloques(malos)
        self.assertEqual(FE.comprobar_bloques(["evento", "razones"]), ("razones", "evento"))   # orden fijo
        self.assertEqual(FE.comprobar_bloques(None), ())


class TestPendienteAMano(unittest.TestCase):
    """x0 es el mes t; x3, el mes t−3."""
    def pendiente(self, x0, x1, x2, x3):
        con = duckdb.connect()
        con.execute("CREATE TABLE t (x0 DOUBLE, x1 DOUBLE, x2 DOUBLE, x3 DOUBLE)")
        con.execute("INSERT INTO t VALUES (?, ?, ?, ?)", [x0, x1, x2, x3])
        return con.execute(f"SELECT {FE.pendiente(['x0', 'x1', 'x2', 'x3'])} FROM t").fetchone()[0]

    def test_cuatro_puntos(self):
        self.assertEqual(self.pendiente(40, 30, 20, 10), 10.0)                 # 10, 20, 30, 40: sube 10 por mes
        self.assertEqual(self.pendiente(5, 0, 0, 0), (3 * 5 + 0 - 0 - 0) / 10)  # (3·x0 + x1 − x2 − 3·x3) / 10 = 1,5
        self.assertEqual(self.pendiente(7, 7, 7, 7), 0.0)

    def test_tres_puntos_sin_el_mas_viejo_es_medio_delta2(self):
        self.assertEqual(self.pendiente(7, 4, 1, None), (7 - 1) / 2)
        self.assertEqual(self.pendiente(2, 100, 8, None), (2 - 8) / 2)          # el punto del medio no pesa

    def test_tres_puntos_con_un_mes_salteado(self):
        # puntos (p, x) = (0, 9), (−2, 3), (−3, 0): recta exacta de pendiente 3
        self.assertAlmostEqual(self.pendiente(9, None, 3, 0), 3.0, places=12)

    def test_menos_de_tres_puntos_es_faltante(self):
        self.assertIsNone(self.pendiente(5, 4, None, None))
        self.assertIsNone(self.pendiente(5, None, None, None))
        self.assertIsNone(self.pendiente(None, None, None, None))

    def test_serie_plana_da_cero_exacto_aunque_falte_un_mes(self):
        for v in (7.3, 0.1, 1e9 / 3, -123456.789):
            for x in ((v, v, v, v), (v, v, v, None), (v, None, v, v), (v, v, None, v), (None, v, v, v)):
                self.assertEqual(self.pendiente(*x), 0.0, x)

    def test_igual_a_minimos_cuadrados_de_numpy(self):
        rng = np.random.default_rng(1)
        for _ in range(200):
            x = [None if rng.random() < 0.2 else float(rng.integers(-1000, 1000)) for _ in range(4)]
            puntos = [(-k, v) for k, v in enumerate(x) if v is not None]
            obtenida = self.pendiente(*x)
            if len(puntos) < 3:
                self.assertIsNone(obtenida)
            else:
                self.assertAlmostEqual(obtenida, float(np.polyfit(*zip(*puntos), 1)[0]), places=8)


class TestBloquesContraLaCuentaEnPython(unittest.TestCase):
    """Cada variable nueva del mes, contra `referencia`, en una historia con meses salteados, NULL y clientes nuevos."""
    MESES = [201909, 201910, 201911, 201912, 202001, 202002]

    @classmethod
    def setUpClass(cls):
        cls.con = duckdb.connect()
        historia(cls.con, cls.MESES)
        cls.h = filas(cls.con, "h")

    def comparar(self, mes, bloques, sufijos):
        v, _ = variables(self.con, "h", mes, bloques)
        self.assertEqual(sorted(v), sorted(c for c, m in self.h if m == mes))   # una fila por cliente del mes
        vistos = 0
        for cliente, fila in v.items():
            ref = referencia(self.h, cliente, mes)
            for n, esperado in ref.items():
                if not n.endswith(sufijos) and n not in sufijos:
                    continue
                vistos += 1
                if esperado is None or fila[n] is None:
                    self.assertEqual(fila[n], esperado, (cliente, n))
                else:
                    self.assertAlmostEqual(fila[n], esperado, places=6, msg=(cliente, n))
        self.assertGreater(vistos, 0)

    def test_tendencia_en_el_cambio_de_ano(self):
        for mes in (201912, 202001, 202002):   # 202002 mira 201911–202002
            self.comparar(mes, ("tendencia",), ("_tend4",))

    def test_evento(self):
        for mes in (201912, 202002):
            self.comparar(mes, ("evento",), ("_ceros4", "_desde4", "meses_presentes4"))

    def test_razones(self):
        self.comparar(202002, ("razones",), tuple(FE.RAZONES))

    def test_lag_y_delta_de_una_razon(self):
        v, _ = variables(self.con, "h", 202002, ("razones",))
        con_previo = 0
        for cliente, fila in v.items():
            previos = sorted(m for c, m in self.h if c == cliente and m < 202002)
            if not previos:
                continue
            antes = referencia(self.h, cliente, previos[-1])["tc_msaldototal"]   # la observación anterior, no t−1
            self.assertEqual(fila["tc_msaldototal_lag1"], antes)
            if antes is not None and fila["tc_msaldototal"] is not None:
                self.assertEqual(fila["tc_msaldototal_delta1"], fila["tc_msaldototal"] - antes)
                con_previo += 1
        self.assertGreater(con_previo, 50)

    def test_cliente_con_un_mes_salteado_no_toma_un_mes_mas_viejo(self):
        # clientes que estuvieron en 201909, 201910 y 201912 pero no en 201911: en 201912 su lag1 es 201910 (por
        # fila), pero la ventana es por calendario: 3 meses presentes y el punto de t−1 es NULL, no el de 201910
        salteados = [c for c in range(200) if (c, 201911) not in self.h
                     and all((c, m) in self.h for m in (201909, 201910, 201912))]
        self.assertTrue(salteados)
        v, _ = variables(self.con, "h", 201912, ("evento", "tendencia"))
        con_tres = 0
        for c in salteados:
            self.assertEqual(v[c]["meses_presentes4"], 3)
            x = [self.h[(c, m)]["x"] for m in (201912, 201910, 201909)]
            if None not in x:   # puntos en p = 0, −2 y −3 (si 201910 se tomara como t−1, serían 0, −1 y −3)
                self.assertAlmostEqual(v[c]["x_tend4"], float(np.polyfit([0, -2, -3], x, 1)[0]), places=8)
                con_tres += 1
        self.assertGreater(con_tres, 0)

    def test_cliente_nuevo(self):
        nuevos = [c for c, m in self.h if m == 201911 and (c, 201910) not in self.h and (c, 201909) not in self.h]
        self.assertTrue(nuevos)
        v, _ = variables(self.con, "h", 201911, ("evento", "tendencia"))
        for c in nuevos:
            self.assertEqual(v[c]["meses_presentes4"], 1)
            self.assertIsNone(v[c]["x_tend4"])
            self.assertIn(v[c]["mpayroll_desde4"], (0, 4))   # solo el mes t: hubo actividad en t o no hubo en la ventana

    def test_nombres_orden_y_tipos(self):
        for bloques in (("tendencia",), ("razones",), ("evento",), ("razones", "tendencia", "evento")):
            _, nombres = variables(self.con, "h", 202002, bloques)
            self.assertEqual(nombres[2:], FE.nombres(COLS, bloques))
            tipos = {c: t for c, t, *_ in self.con.execute(
                f"DESCRIBE {FE.sql_mes('fuente', COLS, 202002, bloques)}").fetchall()}
            for n, t in FE.tipos_nuevos(COLS, bloques).items():
                self.assertEqual(tipos[n], t, n)

    def test_valores_de_evento_acotados(self):
        v, _ = variables(self.con, "h", 202002, ("evento",))
        for fila in v.values():
            self.assertIn(fila["meses_presentes4"], (1, 2, 3, 4))
            for c in FE.EVENTO:
                self.assertIn(fila[f"{c}_ceros4"], (0, 1, 2, 3, 4))
                self.assertIn(fila[f"{c}_desde4"], (0, 1, 2, 3, 4))

    def test_sin_bloques_la_consulta_es_la_de_siempre(self):
        sql = FE.sql_mes("fuente", COLS, 202002)
        self.assertNotIn("MATERIALIZED", sql)
        self.assertNotIn("v1", sql)
        self.assertEqual(FE.sql_razones("h"), "SELECT * FROM h")
        self.assertEqual(FE.nombres(COLS), COLS + [f"{c}_{s}" for s in FE.SUFIJOS for c in COLS])

    def test_faltan_columnas_del_bloque(self):
        with self.assertRaises(ValueError) as e:
            FE.sql_mes("fuente", ["x"], 202002, ("evento",))
        self.assertIn("mpayroll", str(e.exception))


class TestSinFuga(unittest.TestCase):
    """Las variables del mes t no cambian si la historia tiene además meses posteriores (con otros valores)."""
    def test_meses_posteriores_no_cambian_nada(self):
        bloques = FE.BLOQUES
        con = duckdb.connect()
        historia(con, [201909, 201910, 201911, 201912, 202001, 202002], tabla="larga")
        con.execute("CREATE TABLE corta AS SELECT * FROM larga WHERE foto_mes <= 201912")
        for mes in (201911, 201912):
            a, _ = variables(con, "corta", mes, bloques)
            b, _ = variables(con, "larga", mes, bloques)
            self.assertEqual(a, b)

    def test_la_prueba_detecta_una_ventana_que_mira_adelante(self):
        """Mutación: si la ventana leyera t+1 en lugar de t−3, la comparación de arriba tiene que dar distinto."""
        def con_fuga(mes):   # [t, t+1, t−1, t−2]: mira un mes hacia adelante
            t, t1, t2, _ = original(mes)
            a, m = divmod(t, 100)
            return [t, a * 100 + m + 1 if m < 12 else (a + 1) * 100 + 1, t1, t2]
        original = FE.meses_ventana
        con = duckdb.connect()
        historia(con, [201909, 201910, 201911, 201912, 202001, 202002], tabla="larga")
        con.execute("CREATE TABLE corta AS SELECT * FROM larga WHERE foto_mes <= 201912")
        with mock.patch.object(FE, "meses_ventana", con_fuga):
            self.assertEqual(FE.meses_ventana(201912), [201912, 202001, 201911, 201910])
            for bloque in ("tendencia", "evento"):
                a, _ = variables(con, "corta", 201912, (bloque,))
                b, _ = variables(con, "larga", 201912, (bloque,))
                self.assertNotEqual(a, b, bloque)
        a, _ = variables(con, "corta", 201912, FE.BLOQUES)   # sin la mutación vuelve a dar igual
        b, _ = variables(con, "larga", 201912, FE.BLOQUES)
        self.assertEqual(a, b)


class TestTruncadoEn201903(unittest.TestCase):
    """El train empieza en 201903 y la historia en 201901: la ventana tiene 3 meses."""
    def test_tres_puntos(self):
        con = duckdb.connect()
        historia(con, [201901, 201902, 201903])
        h = filas(con, "h")
        v, _ = variables(con, "h", 201903, ("tendencia", "evento"))
        completos = 0
        for cliente, fila in v.items():
            self.assertLessEqual(fila["meses_presentes4"], 3)
            x0, x2 = fila["x"], (h.get((cliente, 201901)) or {}).get("x")
            x1 = (h.get((cliente, 201902)) or {}).get("x")
            if None in (x0, x1, x2):
                self.assertIsNone(fila["x_tend4"])   # menos de 3 puntos
            else:
                self.assertEqual(fila["x_tend4"], (x0 - x2) / 2)   # medio delta2, exacto
                self.assertEqual(fila["x_tend4"], fila["x_delta2"] / 2)
                completos += 1
        self.assertGreater(completos, 50)


class TestVariableRotaEnLaVentana(unittest.TestCase):
    """La ventana se arma sobre la fuente tratada: un mes roto entra con su valor tratado, nunca con lo que llegó."""
    def setUp(self):
        self.con = duckdb.connect()
        historia(self.con, [201901, 201902, 201903, 201904, 201905, 201906])
        self.con.execute("UPDATE h SET x = 0 WHERE foto_mes = 201903")   # x llega rota (toda en cero) en 201903

    def tratada(self, tratamiento):
        self.con.execute(f"CREATE OR REPLACE TABLE t AS {FE.sql_tratada('h', {201903: ['x']}, tratamiento)}")
        return filas(self.con, "t")

    def test_faltante_deja_el_punto_afuera(self):
        t = self.tratada("faltante")
        v, _ = variables(self.con, "t", 201906, ("tendencia",))
        crudo, _ = variables(self.con, "h", 201906, ("tendencia",))
        distintos = 0
        for cliente, fila in v.items():
            ref = referencia(t, cliente, 201906)["x_tend4"]
            self.assertEqual(fila["x_tend4"] is None, ref is None)
            if ref is not None:
                self.assertAlmostEqual(fila["x_tend4"], ref, places=8)
            distintos += fila["x_tend4"] != crudo[cliente]["x_tend4"]
        self.assertGreater(distintos, 50)   # con el cero que llegó, la pendiente sería otra

    def test_ultimo_valor_entra_con_el_valor_arrastrado(self):
        t = self.tratada("ultimo_valor")
        self.assertTrue(any(f["x"] not in (0, None) for (c, m), f in t.items() if m == 201903))
        v, _ = variables(self.con, "t", 201906, ("tendencia",))
        for cliente, fila in v.items():
            ref = referencia(t, cliente, 201906)["x_tend4"]
            if ref is None:
                self.assertIsNone(fila["x_tend4"])
            else:
                self.assertAlmostEqual(fila["x_tend4"], ref, places=8)


class TestMismosValoresEnFabricaYCorrida(unittest.TestCase):
    """Las variables de un mes por el camino de la fábrica (vista_features) y por el de la corrida mensual (etapa
    features) son iguales bit a bit, con los nombres, el orden y los tipos que declara el catálogo."""
    def los_dos_caminos(self, mes, bloques, meses, romper=None):
        from entrenamiento.fabrica import vista_features
        from pipeline_competencia02 import incidentes
        from pipeline_competencia02.ejecutor import Contexto
        from pipeline_competencia02.etapas import calidad as etapa_calidad
        from pipeline_competencia02.etapas import features as etapa_features

        class Env:
            cfg = {"catalogo": {"tratamiento": "ultimo_valor", "variables": {"bloques": list(bloques)}}}

            def leer(self, p):
                return Path(p).as_posix()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            con = duckdb.connect()
            historia(con, meses, n=600)
            if romper:   # (columna, mes): la columna llega toda en cero ese mes
                con.execute(f'UPDATE h SET "{romper[0]}" = 0 WHERE foto_mes = {romper[1]}')
            con.execute(f"COPY h TO '{(d / 'historia.parquet').as_posix()}' (FORMAT parquet)")
            por_mes = []
            for m in [m for m in meses if m <= mes]:
                ruta = d / f"foto_mes={m}.parquet"
                con.execute(f"COPY (SELECT * FROM h WHERE foto_mes = {m} ORDER BY numero_de_cliente) "
                            f"TO '{ruta.as_posix()}' (FORMAT parquet)")
                por_mes.append(ruta.as_posix())
            cf = duckdb.connect()
            self.rotas_fabrica = vista_features(cf, [mes], "ultimo_valor", historia=d / "historia.parquet",
                                                bloques=bloques)
            fabrica = cf.execute("SELECT * FROM f ORDER BY numero_de_cliente").fetchall()
            tipos_f = [(c, t) for c, t, *_ in cf.execute("DESCRIBE f").fetchall()]
            cm = duckdb.connect()
            ctx = Contexto(mes=mes, datos={"con": cm, "rep": {}, "pol": incidentes.Politica(), "env": Env(), "diag": d})
            n = con.execute(f"SELECT count(*) FROM h WHERE foto_mes = {mes}").fetchone()[0]
            ctx.resultados = {"validacion": {"hist": por_mes[:-1], "actual_pq": por_mes[-1], "filas": n},
                              "perfil": {"columnas": COLS}}
            ctx.resultados["calidad"] = etapa_calidad.correr(ctx)
            self.rotas_corrida = ctx.resultados["calidad"]["rotas"]
            r = etapa_features.correr(ctx)
            archivo = (d / f"features_{mes}.parquet").as_posix()
            corrida = cm.execute(f"SELECT * FROM read_parquet('{archivo}') ORDER BY numero_de_cliente").fetchall()
            tipos_c = [(c, t) for c, t, *_ in cm.execute(f"DESCRIBE SELECT * FROM read_parquet('{archivo}')").fetchall()]
        return fabrica, tipos_f, corrida, tipos_c, r

    def comprobar(self, mes, bloques, meses, romper=None):
        fabrica, tipos_f, corrida, tipos_c, r = self.los_dos_caminos(mes, bloques, meses, romper)
        self.assertEqual(tipos_f, tipos_c)
        self.assertEqual([c for c, _ in tipos_c][2:], FE.nombres(COLS, bloques))
        self.assertEqual(r["predictores"], FE.nombres(COLS, bloques))
        for n, t in FE.tipos_nuevos(COLS, bloques).items():
            self.assertEqual(dict(tipos_c)[n], t, n)
        self.assertGreater(len(fabrica), 100)
        self.assertEqual(fabrica, corrida)   # mismos valores, fila por fila: == de Python sobre los float de DuckDB

    def test_cada_bloque_en_el_cambio_de_ano(self):
        meses = [201909, 201910, 201911, 201912, 202001, 202002, 202003]   # la fábrica corta la historia en 202002
        for bloque in FE.BLOQUES:
            with self.subTest(bloque=bloque):
                self.comprobar(202002, (bloque,), meses)

    def test_los_tres_bloques_en_201903(self):
        self.comprobar(201903, FE.BLOQUES, [201901, 201902, 201903, 201904])

    def test_sin_bloques(self):
        self.comprobar(201904, (), [201901, 201902, 201903, 201904])

    def test_con_una_variable_rota_dentro_de_la_ventana(self):
        """El tratamiento y los bloques juntos, por los dos caminos: mpayroll (entra en tendencia y en evento) llega
        en cero en 201904; las variables de 201906 la tienen en su ventana."""
        meses = [201901, 201902, 201903, 201904, 201905, 201906]
        self.comprobar(201906, FE.BLOQUES, meses, romper=("mpayroll", 201904))
        self.assertIn("mpayroll", self.rotas_fabrica.get(201904, []))   # los dos caminos la detectaron y la trataron
        self.assertIn("mpayroll", {int(m): v for m, v in self.rotas_corrida.items()}.get(201904, []))
        sin_tratar, *_ = self.los_dos_caminos(201906, FE.BLOQUES, meses)
        con_rota, *_ = self.los_dos_caminos(201906, FE.BLOQUES, meses, romper=("mpayroll", 201904))
        self.assertNotEqual(sin_tratar, con_rota)

    def test_bloques_sin_historia_cruda(self):
        from entrenamiento.fabrica import vista_features
        with self.assertRaises(ValueError):
            vista_features(None, [201903], "ninguno", bloques=("tendencia",))
        with self.assertRaises(ValueError):
            vista_features(None, [201903], "ultimo_valor", bloques=("otra",))


class TestCatalogosDeV01(unittest.TestCase):
    BRAZOS = {"cf01_vt": ("tendencia", 912), "cf01_vr": ("razones", 830), "cf01_ve": ("evento", 777)}

    def test_brazos(self):
        cf01 = K.cargar(K.archivo("cf01"))
        for nombre, (bloque, n) in self.BRAZOS.items():
            cat = K.cargar(K.archivo(nombre))
            K.validar(cat)
            self.assertEqual(K.bloques(cat), (bloque,))
            pr = K.predictores(cat)
            self.assertEqual(len(pr["predictores"]), n)
            self.assertEqual((cat["features"]["n"], cat["features"]["sha256_nombres"]), (n, pr["sha256_nombres"]))
            self.assertEqual(len({c for c, _ in pr["predictores"]}), n)   # sin nombres repetidos
            self.assertFalse(K.tiene_publicados(nombre))
            for e, base in zip(cat["estrategias"], cf01["estrategias"]):   # todo lo demás, como cf01
                self.assertEqual((e["params"], e["rondas"], [m["semilla"] for m in e["modelos"]]),
                                 (base["params"], base["rondas"], [m["semilla"] for m in base["modelos"]]))
                self.assertTrue(all(m["sha256"] is None and nombre in m["archivo"] for m in e["modelos"]))
            self.assertEqual(cat["tratamiento"], cf01["tratamiento"])

    def test_sin_bloques_la_consulta_y_los_nombres_estan_fijados(self):
        """La consulta de un catálogo sin bloques, con las 152 columnas reales, es byte a byte la de antes de este
        cambio (sha256 calculado con la versión anterior de features.py), y los 760 nombres son los versionados."""
        base = K.predictores()
        cols = [c for c, _ in base["predictores"][:152]]
        self.assertEqual(hashlib.sha256(FE.sql_mes("src", cols, 201906).encode()).hexdigest(),
                         "c0fa41b23bb13d165793ef2a9eaf1532d85741f4670881560af52a1a15a3fbf0")
        self.assertEqual(FE.nombres(cols), [c for c, _ in base["predictores"]])
        self.assertEqual(K.sha_lista(FE.nombres(cols)),
                         "70759f43cfd86cb4cf430716375efcaeb98dc33b41e125c347bc8a7ea43f272f")

    def test_cf01_sigue_con_las_760(self):
        cf01 = K.cargar(K.archivo("cf01"))
        self.assertEqual(K.bloques(cf01), ())
        self.assertEqual(K.predictores(cf01), json.loads(K.PREDICTORES.read_text(encoding="utf-8")))
        self.assertTrue(K.tiene_publicados("cf01"))

    def test_las_viejas_conservan_su_tipo_y_su_lugar(self):
        base = K.predictores()["predictores"]
        vt = K.predictores(K.cargar(K.archivo("cf01_vt")))["predictores"]
        self.assertEqual(vt[:760], base)                       # la tendencia va al final
        self.assertTrue(all(t == "DOUBLE" and c.endswith("_tend4") for c, t in vt[760:]))
        vr = dict(K.predictores(K.cargar(K.archivo("cf01_vr")))["predictores"])
        self.assertEqual({c: vr[c] for c, _ in base}, dict(base))
        self.assertEqual(vr["tc_saldo_sobre_limite_delta2"], "DOUBLE")
        ve = K.predictores(K.cargar(K.archivo("cf01_ve")))["predictores"]
        self.assertEqual([c for c, _ in ve[-3:]], ["mtransferencias_recibidas_ceros4",
                                                   "mtransferencias_recibidas_desde4", "meses_presentes4"])

    def test_listas_del_protocolo(self):
        """Las listas del código son las del § 38: 14 razones y 8 variables de evento, con columnas que existen."""
        cols = {c for c, _ in K.predictores()["predictores"][:152]}
        self.assertEqual((len(FE.RAZONES), len(FE.EVENTO), FE.VENTANA), (14, 8, 4))
        self.assertEqual(set(FE.RAZONES), set(FE.SUMAS) | set(FE.COCIENTES))
        self.assertLessEqual(set(FE.NECESITA["razones"]) | set(FE.EVENTO), cols)
        protocolo = (K.RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8").split("## 38.")[1]
        for nombre in FE.RAZONES + FE.EVENTO + ["cf01_vt", "cf01_vr", "cf01_ve", "_tend4", "_ceros4", "_desde4",
                                                "meses_presentes4"]:
            self.assertIn(nombre, protocolo)


class TestMedicionDeUnBrazoSinPublicados(unittest.TestCase):
    def test_sin_modelos_publicados_no_hay_control(self):
        from experimentos import r01_pliegues as R
        man = K.cargar(K.archivo("cf01_vt"))
        self.assertIsNone(R.modelos_publicados("cf01_vt", man))
        self.assertTrue(R.modelos_publicados("cf01", K.cargar(K.archivo("cf01"))))

    def test_el_nulo_tiene_que_ser_el_de_la_etapa_1(self):
        from experimentos import r01_pliegues as R
        e1 = json.loads(R.ETAPA_1["cf01"].read_text(encoding="utf-8"))["nulo"]
        nulo = {"sigma_suma": e1["sigma_suma"], "sigma": {int(d): v for d, v in e1["sigma"].items()},
                "referencia": {int(d): v for d, v in e1["referencia"].items()}}
        self.assertTrue(R.nulo_de_la_etapa_1("cf01", nulo)["ok"])
        for cambiar in (lambda n: n["sigma"].__setitem__(201908, n["sigma"][201908] * 1.001),
                        lambda n: n.__setitem__("sigma_suma", n["sigma_suma"] * 1.001),
                        lambda n: n["referencia"].__setitem__(201906, n["referencia"][201906] + 1.0)):
            otro = json.loads(json.dumps(nulo))
            otro = {**otro, "sigma": {int(d): v for d, v in otro["sigma"].items()},
                    "referencia": {int(d): v for d, v in otro["referencia"].items()}}
            cambiar(otro)
            self.assertFalse(R.nulo_de_la_etapa_1("cf01", otro)["ok"])

    def test_no_escribe_el_resumen_de_r01(self):
        """Con un brazo sin modelos publicados, el evaluador se niega (antes de leer nada) si no se le da una salida
        y un nombre de experimento propios."""
        from experimentos import r01_pliegues as R
        for args in (["--brazos", "cf01_vt"],
                     ["--brazos", "cf01_vt", "--salida", "otro.json"],
                     ["--brazos", "cf01_b305", "cf01_ve", "--experimento", "v01_variables"]):
            with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as e:
                R.main(args)
            self.assertEqual(e.exception.code, 2)


class TestElEvaluadorCompruebaLasVariables(unittest.TestCase):
    """r01_pliegues.puntajes con un modelo chico de 912 variables (las de cf01_vt) y datos al azar."""
    def setUp(self):
        import lightgbm as lgb
        from experimentos import r01_pliegues as R
        self.R, self.lgb = R, lgb
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        cat = K.cargar(K.archivo("cf01_vt"))
        self.pr = K.predictores(cat)
        self.pred = [c for c, _ in self.pr["predictores"]]
        rng = np.random.default_rng(0)
        self.X = rng.random((200, len(self.pred)))
        self.y = (rng.random(200) < 0.3).astype(int)
        self.man = {"tratamiento": "ultimo_valor", "variables": cat["variables"],
                    "fabrica": {"meses": [201903, 201904], "variables": {"sha256_nombres": self.pr["sha256_nombres"]}},
                    "estrategias": [{"objetivo": "binary", "modelos": [{"semilla": 1, "archivo": "m.txt"}]}]}

    def puntuar(self, nombres, man=None):
        man = json.loads(json.dumps(man or self.man))
        ds = self.lgb.Dataset(self.X, label=self.y, feature_name=nombres)
        self.lgb.train({"objective": "binary", "verbosity": -1, "num_leaves": 4, "min_data_in_leaf": 5}, ds,
                       num_boost_round=3).save_model(str(self.dir / "m.txt"))
        man["estrategias"][0]["modelos"][0]["sha256"] = K.sha256(self.dir / "m.txt")
        (self.dir / "estrategias_cf01_vt.json").write_text(json.dumps(man), encoding="utf-8")
        pedido = {}

        def datos(pred, tratamiento, limpieza=None, relleno=None, meses=None, bloques=(), escala=None, inyectar=None):
            pedido.update(pred=pred, bloques=bloques)
            return {meses[0]: (self.X, self.y * 2, np.arange(len(self.y)))}, {}
        with mock.patch.object(self.R.CF, "datos", datos):
            return self.R.puntajes("cf01_vt", self.dir, 201906, {}, 1), pedido

    def test_modelo_con_las_variables_del_manifiesto(self):
        (P_, es_baja2, cli, _), pedido = self.puntuar(self.pred)
        self.assertEqual(P_.shape, (1, 200))
        self.assertEqual((pedido["pred"], pedido["bloques"]), (self.pred, ("tendencia",)))

    def test_modelo_con_otros_nombres_o_en_otro_orden(self):
        otro_orden = [self.pred[1], self.pred[0], *self.pred[2:]]
        for nombres in (otro_orden, [f"v{i}" for i in range(len(self.pred))]):
            with self.assertRaises(SystemExit) as e:
                self.puntuar(nombres)
            self.assertIn("no se entrenó con las variables", str(e.exception))

    def test_lista_del_manifiesto_distinta_de_la_de_sus_bloques(self):
        man = json.loads(json.dumps(self.man))
        man["fabrica"]["variables"]["sha256_nombres"] = "0" * 64   # p. ej. fabricado con otra versión de las listas
        with self.assertRaises(SystemExit) as e:
            self.puntuar(self.pred, man)
        self.assertIn("lista de variables", str(e.exception))

    def test_manifiesto_del_humo(self):
        """El manifiesto de una semilla que arma la prueba de humo: una estrategia, un modelo, las 912 variables."""
        from experimentos import v01_humo as H
        cat = K.cargar(K.archivo("cf01_vt"))
        archivo = cat["estrategias"][0]["modelos"][0]["archivo"]
        man = H.manifiesto_de_una("cf01_vt", (201903, 201904), [
            {"archivo": archivo, "sha256": "abc", "igual_al_versionado": False, "igual_al_equipo": False}])
        (e,) = man["estrategias"]
        self.assertEqual((e["objetivo"], [m["archivo"] for m in e["modelos"]], e["modelos"][0]["sha256"]),
                         ("binary", [archivo], "abc"))
        self.assertEqual(man["fabrica"]["meses"], [201903, 201904])
        self.assertEqual(man["fabrica"]["variables"],
                         {"bloques": ["tendencia"], "n": 912, "sha256_nombres": self.pr["sha256_nombres"]})

    def test_potencia_del_protocolo(self):
        """Los números del § 38, punto 7, recalculados con la σ de la etapa 1."""
        from evaluacion import pliegues as PL
        from experimentos import r01_pliegues as R
        s = json.loads(R.ETAPA_1["cf01"].read_text(encoding="utf-8"))["nulo"]["sigma_suma"]
        self.assertAlmostEqual(2 * s / 1e6, 11.45, places=2)
        for efecto, esperada in ((2.86e6, 0.50), (3.84e6, 0.80), (5e6, 0.97), (2e6, 0.23)):
            self.assertAlmostEqual(PL.potencia(efecto, s), esperada, places=2)


class TestResultadosDeV01(unittest.TestCase):
    """Las cifras de «Resultados de V01» (PLAN_PRUEBAS § 38) y de las filas de MEJORAS son las de
    resultados/v01_variables.json (hace de scripts/verificar_v01.py)."""
    MESES = ("201906", "201907", "201908", "201909")

    @classmethod
    def setUpClass(cls):
        cls.r = json.loads((K.RAIZ / "resultados" / "v01_variables.json").read_text(encoding="utf-8"))
        plan = (K.RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
        cls.texto = plan.split("### Resultados de V01")[1]
        cls.mejoras = (K.RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8")

    @staticmethod
    def M(x):
        return ("+" if x >= 0 else "−") + f"{abs(x) / 1e6:.2f}".replace(".", ",") + " M"

    def test_es_el_experimento_del_protocolo_y_los_controles_pasaron(self):
        r = self.r
        self.assertEqual((r["experimento"], r["protocolo"]), ("v01_variables", "PLAN_PRUEBAS.md § 38"))
        self.assertEqual(set(r["brazos"]), {"cf01_vt", "cf01_vr", "cf01_ve"})
        c = r["controles"]
        self.assertTrue(c["reproduce_cf01_cortes"]["ok"] and c["semillas_del_protocolo"]
                        and c["nulo_igual_a_la_etapa_1"]["ok"] and c["modelos_publicados"]["cf01"])
        etapa1 = json.loads((K.RAIZ / "resultados" / "r01_pliegues_etapa1.json").read_text(encoding="utf-8"))
        self.assertEqual(r["nulo"], etapa1["nulo"])
        self.assertEqual(r["vigente_como_brazo"]["suma"], etapa1["vigente_como_brazo"]["suma"])

    def test_cifras_del_texto_y_de_las_filas(self):
        nulo = self.r["nulo"]
        for nombre, b in self.r["brazos"].items():
            fila = next(x for x in self.texto.splitlines() if x.startswith(f"| `{nombre}`"))
            registro = next(x for x in self.mejoras.splitlines() if f"`cf01` → `{nombre}`" in x)
            for m in self.MESES:
                self.assertIn(self.M(b["diferencia"][m]), fila)
                self.assertIn(self.M(b["diferencia"][m]), registro)
                razon = b["diferencia"][m] / nulo["sigma"][m]
                self.assertIn(("+" if razon >= 0 else "−") + f"{abs(razon):.2f}".replace(".", ",") + " σ_d", fila)
            for x in (b["suma"], *b["intervalo"], b["contra_vigente_mismas_semillas"]["suma"]):
                self.assertIn(self.M(x), fila)
                self.assertIn(self.M(x), registro)
            self.assertAlmostEqual(b["suma"], sum(b["diferencia"].values()), places=3)
            self.assertFalse(b["mejora"])
            self.assertIn("| **no** |", fila)
            self.assertIn("| no | no |", registro)
            vetan = [m for m in self.MESES if b["diferencia"][m] < -2 * nulo["sigma"][m]]
            self.assertEqual([str(m) for m in b["pliegues_que_vetan"]], vetan)
        self.assertEqual(self.r["brazos"]["cf01_vr"]["pliegues_que_vetan"], [201908])
        self.assertIn(self.M(2 * nulo["sigma_suma"])[1:], self.texto)   # el umbral

    def test_lo_que_dice_la_lectura(self):
        """«A menos de un tercio de σ_S», «una sola de 12 lecturas pasa de 2 σ_d» y «cf01_ve dentro de ±1 σ_d»."""
        nulo = self.r["nulo"]
        razones = {(n, m): b["diferencia"][m] / nulo["sigma"][m] for n, b in self.r["brazos"].items()
                   for m in self.MESES}
        self.assertEqual([k for k, v in razones.items() if abs(v) > 2], [("cf01_vr", "201908")])
        self.assertTrue(all(abs(v) < 1 for (n, _), v in razones.items() if n == "cf01_ve"))
        for b in self.r["brazos"].values():
            self.assertLess(abs(b["suma"]) / nulo["sigma_suma"], 1 / 3)
            self.assertLess(b["intervalo"][1] / 4, 3.01e6)    # «hasta ≈ 2,5 a 3 M por mes»
            self.assertGreater(b["intervalo"][1] / 4, 2.4e6)


if __name__ == "__main__":
    unittest.main()
