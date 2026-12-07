"""Escala por mes de los montos (estrategias-del-podio, PLAN_PRUEBAS.md § 45): el rango de cero fijo con ejemplos
hechos a mano, empates, cero y faltante, que solo mira el mes, el lag del rango contra una cuenta en Python, que sin
escala nada cambia, una escala desconocida, y que la fábrica y la corrida dan lo mismo con la escala."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import duckdb

from pipeline_competencia02 import catalogo as K
from pipeline_competencia02 import features as FE
from pruebas.test_bloques import COLS, historia

RAIZ = Path(__file__).resolve().parents[1]


def escalada(filas: list[tuple], escala="rango_cero_fijo") -> dict:
    """{(cliente, mes): (mx, Visa_mpagado, cx, x)} después de features.escalar sobre una tabla con esas filas."""
    con = duckdb.connect()
    con.execute("CREATE TABLE t (numero_de_cliente BIGINT, foto_mes BIGINT, mx DOUBLE, Visa_mpagado DOUBLE, "
                "cx BIGINT, x DOUBLE)")
    con.executemany("INSERT INTO t VALUES (?, ?, ?, ?, ?, ?)", filas)
    FE.escalar(con, "t", "e", escala)
    return {(f[0], f[1]): f[2:] for f in con.execute("SELECT * FROM e").fetchall()}


def rango_a_mano(valores: list) -> list:
    """La definición, contada en Python: el cero queda 0 y el faltante faltante; un positivo es la proporción de los
    positivos del mes con valor menor o igual; un negativo, menos la proporción de los negativos con |x| menor o igual."""
    out = []
    for v in valores:
        if v is None or v == 0:
            out.append(v if v is None else 0.0)
            continue
        grupo = [abs(w) for w in valores if w is not None and w != 0 and (w > 0) == (v > 0)]
        out.append((1 if v > 0 else -1) * sum(w <= abs(v) for w in grupo) / len(grupo))
    return out


class TestRangoCeroFijo(unittest.TestCase):
    MONTOS = [300.0, 100.0, 0.0, None, -50.0, -200.0]

    def test_valores_conocidos(self):
        filas = [(i, 201901, v, 7.0, i, v) for i, v in enumerate(self.MONTOS)]
        e = escalada(filas)
        self.assertEqual([e[(i, 201901)][0] for i in range(6)], [1.0, 0.5, 0.0, None, -0.5, -1.0])
        self.assertEqual({e[(i, 201901)][1] for i in range(6)}, {1.0})          # Visa_m… también es un monto
        self.assertEqual([e[(i, 201901)][2:] for i in range(6)], [(i, v) for i, v in enumerate(self.MONTOS)])

    def test_empates_reciben_la_posicion_mas_alta(self):
        e = escalada([(i, 201901, v, None, 0, 0.0) for i, v in enumerate([100.0, 100.0, 50.0, -3.0, -3.0])])
        self.assertEqual([e[(i, 201901)][0] for i in range(5)], [1.0, 1.0, 1 / 3, -1.0, -1.0])

    def test_igual_a_la_cuenta_en_python(self):
        valores = [((i * 37) % 23 - 9) * 1.5 if i % 7 else None for i in range(60)]
        e = escalada([(i, 201902, v, v, 0, 0.0) for i, v in enumerate(valores)])
        for i, esperado in enumerate(rango_a_mano(valores)):
            obtenido = e[(i, 201902)][0]
            self.assertTrue(obtenido == esperado or abs(obtenido - esperado) < 1e-12, (i, obtenido, esperado))

    def test_solo_mira_el_mes(self):
        solo = escalada([(i, 201901, v, None, 0, 0.0) for i, v in enumerate(self.MONTOS)])
        otros = [(i, m, v * 1000 if v else v, None, 0, 0.0) for m in (201812, 201902)
                 for i, v in enumerate(self.MONTOS + [5.0, -7.0])]
        con_otros = escalada([(i, 201901, v, None, 0, 0.0) for i, v in enumerate(self.MONTOS)] + otros)
        self.assertEqual({k: v for k, v in con_otros.items() if k[1] == 201901}, solo)

    def test_sin_escala_es_la_misma_tabla(self):
        filas = [(i, 201901, v, 7.0, i, v) for i, v in enumerate(self.MONTOS)]
        for escala in (None, "ninguna"):
            self.assertEqual(escalada(filas, escala), {(f[0], f[1]): f[2:] for f in filas})

    def test_escala_desconocida(self):
        for f in (lambda: FE.comprobar_escala("ipc"), lambda: escalada([(1, 201901, 1.0, 1.0, 1, 1.0)], "ipc"),
                  lambda: K.escala({"variables": {"escala": "ipc"}}),
                  lambda: K.validar({"variables": {"escala": "ipc"}, "estrategias": []})):
            with self.assertRaisesRegex(ValueError, "ipc"):
                f()

    def test_los_73_montos_de_las_152(self):
        originales = [c for c, _ in json.loads((RAIZ / "catalogo" / "predictores.json").read_text(
            encoding="utf-8"))["predictores"][:152]]
        lista = FE.montos(originales)
        self.assertEqual(len(lista), 73)
        self.assertTrue(all(c.startswith(("m", "Visa_m", "Master_m")) for c in lista))
        self.assertNotIn("ctrx_quarter", lista)


class TestLagDelRango(unittest.TestCase):
    """Por el camino de la fábrica (crear_src y sql_mes): el lag 1 de un monto es el rango del cliente en su
    observación anterior, calculado dentro de ese mes; y el delta 1, la diferencia de los dos rangos."""

    def test_lag_y_delta_sobre_el_rango(self):
        meses = [201901, 201902, 201903]
        con = duckdb.connect()
        historia(con, meses)
        crudo = {(c, m): v for c, m, v in con.execute("SELECT numero_de_cliente, foto_mes, mpayroll FROM h").fetchall()}
        rangos = {}
        for m in meses:
            clientes = sorted(c for c, mm in crudo if mm == m)
            for c, r in zip(clientes, rango_a_mano([crudo[(c, m)] for c in clientes])):
                rangos[(c, m)] = r
        FE.crear_src(con, "h", {}, "ninguno", escala="rango_cero_fijo")
        filas = con.execute(FE.sql_mes("src", COLS, 201903)).fetchall()
        nombres = [d[0] for d in con.execute(FE.sql_mes("src", COLS, 201903)).description]
        i, l1, d1 = (nombres.index(n) for n in ("mpayroll", "mpayroll_lag1", "mpayroll_delta1"))
        revisados = 0
        for f in filas:
            cliente = f[0]
            previo = max((m for c, m in crudo if c == cliente and m < 201903), default=None)
            self.assertAlmostEqual(f[i], rangos[(cliente, 201903)], places=12)
            if previo is not None and rangos[(cliente, previo)] is not None and f[i] is not None:
                self.assertAlmostEqual(f[l1], rangos[(cliente, previo)], places=12)
                self.assertAlmostEqual(f[d1], f[i] - f[l1], places=12)
                revisados += 1
        self.assertGreater(revisados, 50)


def los_dos_caminos(mes: int, meses: list[int], escala) -> tuple[list, list]:
    """Las variables de `mes` por el camino de la fábrica (vista_features) y por el de la corrida (etapa features),
    con el catálogo `{"tratamiento": "ultimo_valor", "variables": {"escala": escala}}` (como test_bloques)."""
    import tempfile

    from entrenamiento.fabrica import vista_features
    from pipeline_competencia02 import incidentes
    from pipeline_competencia02.ejecutor import Contexto
    from pipeline_competencia02.etapas import calidad as etapa_calidad
    from pipeline_competencia02.etapas import features as etapa_features

    class Env:
        cfg = {"catalogo": {"tratamiento": "ultimo_valor", "variables": {"escala": escala}}}

        def leer(self, p):
            return Path(p).as_posix()
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        con = duckdb.connect()
        historia(con, meses, n=600)
        con.execute(f"COPY h TO '{(d / 'historia.parquet').as_posix()}' (FORMAT parquet)")
        por_mes = []
        for m in [m for m in meses if m <= mes]:
            ruta = d / f"foto_mes={m}.parquet"
            con.execute(f"COPY (SELECT * FROM h WHERE foto_mes = {m} ORDER BY numero_de_cliente) "
                        f"TO '{ruta.as_posix()}' (FORMAT parquet)")
            por_mes.append(ruta.as_posix())
        cf = duckdb.connect()
        vista_features(cf, [mes], "ultimo_valor", historia=d / "historia.parquet", escala=escala)
        fabrica = cf.execute("SELECT * FROM f ORDER BY numero_de_cliente").fetchall()
        cm = duckdb.connect()
        ctx = Contexto(mes=mes, datos={"con": cm, "rep": {}, "pol": incidentes.Politica(), "env": Env(), "diag": d})
        n = con.execute(f"SELECT count(*) FROM h WHERE foto_mes = {mes}").fetchone()[0]
        ctx.resultados = {"validacion": {"hist": por_mes[:-1], "actual_pq": por_mes[-1], "filas": n},
                          "perfil": {"columnas": COLS}}
        ctx.resultados["calidad"] = etapa_calidad.correr(ctx)
        etapa_features.correr(ctx)
        archivo = (d / f"features_{mes}.parquet").as_posix()
        corrida = cm.execute(f"SELECT * FROM read_parquet('{archivo}') ORDER BY numero_de_cliente").fetchall()
        rep = ctx.datos["rep"]["features"]
    return fabrica, corrida, rep


class TestMismosValoresEnFabricaYCorrida(unittest.TestCase):
    MESES = [201901, 201902, 201903, 201904]

    def test_con_la_escala_los_dos_caminos_dan_lo_mismo(self):
        fabrica, corrida, rep = los_dos_caminos(201904, self.MESES, "rango_cero_fijo")
        self.assertGreater(len(fabrica), 100)
        self.assertEqual(fabrica, corrida)   # mismos valores, fila por fila
        self.assertEqual(rep["escala"], "rango_cero_fijo")
        sin_escala, _, rep_sin = los_dos_caminos(201904, self.MESES, None)
        self.assertNotEqual(fabrica, sin_escala)   # la escala cambia los montos
        self.assertNotIn("escala", rep_sin)        # y sin escala el reporte es el de siempre

    def test_escala_desconocida_antes_de_calcular(self):
        from entrenamiento.fabrica import vista_features
        with self.assertRaisesRegex(ValueError, "ipc"):
            los_dos_caminos(201904, self.MESES, "ipc")
        with self.assertRaisesRegex(ValueError, "historia cruda"):
            vista_features(None, [201903], "ninguno", escala="rango_cero_fijo")


if __name__ == "__main__":
    unittest.main()
