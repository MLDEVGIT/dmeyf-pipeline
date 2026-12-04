"""reajuste-mensual, grupos 5 y 6: variables y etiqueta de la ventana, el reajuste, su etapa con plazo y la corrida
completa con una estrategia de reajuste, disponible o no. Todo con datos sintéticos (pruebas/sinteticos_reajuste.py):
la carpeta se prepara con preparar_ejecucion.crear y los meses se corren con el comando real.

python -m unittest pruebas.test_reajuste -v
"""
import hashlib
import json
import os
import shutil
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import duckdb
import numpy as np
import pandas as pd

from entrenamiento import fabrica as F
from evaluacion import target as T
from pipeline_competencia02 import agregados as A
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02 import incidentes as I
from pipeline_competencia02 import reajuste as R
from pipeline_competencia02 import reporte_html as H
from pipeline_competencia02.comun import Entorno, sha256
from pipeline_competencia02.ejecutor import Contexto
from pipeline_competencia02.etapas import reajuste as ER
from pipeline_competencia02.etapas.validacion import validar_entrada
from pruebas import sinteticos_reajuste as S

RECETA = {"ventana": {"primer_mes": 201903, "max_meses": 5, "ultimo": "M-2"}}
MES = 202001
VENTANA = [201907, 201908, 201909, 201910, 201911]


def setUpModule():
    """Una vez para todo el módulo: los datos sintéticos y una carpeta preparada con el catálogo con reajuste (la
    plantilla que cada prueba copia)."""
    global TMP, D, PLANTILLA
    TMP = tempfile.TemporaryDirectory()
    D = S.datos(Path(TMP.name) / "datos")
    PLANTILLA = S.preparar(D, "plantilla", "rj")


def tearDownModule():
    TMP.cleanup()


def copia(nombre: str) -> Path:
    destino = D.entornos / nombre
    shutil.copytree(PLANTILLA, destino)
    return destino


def tipar_mes(env: Path, mes: int = MES) -> Path:
    """Deja input/<mes>.csv y el mes tipado en tmp/t/ como la etapa validacion (el `actual` que recibe el reajuste)."""
    shutil.copyfile(D.insumos / f"{mes}.csv", env / "input" / f"{mes}.csv")
    trabajo = env / "tmp" / "t"
    trabajo.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    try:
        return validar_entrada(con, Entorno(env), env / "input" / f"{mes}.csv", mes, trabajo, {}, I.Politica())[2]
    finally:
        con.close()


def iguales(sql_a: str, sql_b: str) -> bool:
    """Las dos consultas dan las mismas filas, valor por valor (los NULL cuentan como iguales)."""
    con = duckdb.connect()
    try:
        na, nb = (con.execute(f"SELECT count(*) FROM ({q})").fetchone()[0] for q in (sql_a, sql_b))
        distintas = con.execute(f"SELECT count(*) FROM (({sql_a} EXCEPT {sql_b}) UNION ALL "
                                f"({sql_b} EXCEPT {sql_a}))").fetchone()[0]
        return na == nb > 0 and distintas == 0
    finally:
        con.close()


def pq(p: Path) -> str:
    return f"SELECT * FROM read_parquet('{Path(p).as_posix()}')"


def cargar(env: Path, actual: Path, mes: int = MES, meses=None):
    """R.cargar sobre la carpeta: (X, y, por_mes, claves de las filas en orden)."""
    cat = json.loads((env / "modelos" / "estrategias.json").read_text(encoding="utf-8"))
    receta = R.estrategia(cat)["receta"]
    con = duckdb.connect()
    try:
        X, y, por_mes = R.cargar(con, Entorno(env), mes, R.ventana(mes, receta) if meses is None else meses, receta,
                                 actual, S.PREDICTORES)
        claves = con.execute("SELECT numero_de_cliente, foto_mes FROM j ORDER BY fila").fetchall()
        return X, y, por_mes, claves
    finally:
        con.close()


class TestVentana(unittest.TestCase):
    def test_ventanas(self):
        for mes, esperado in ((201908, [201903, 201904, 201905, 201906]),            # la del pliegue que valida 201908
                              (201909, [201903, 201904, 201905, 201906, 201907]),
                              (202001, [201907, 201908, 201909, 201910, 201911]),
                              (202003, [201909, 201910, 201911, 201912, 202001]),    # entra 2020: es la corrida (F1)
                              (201905, [201903]), (201904, [])):
            with self.subTest(mes):
                self.assertEqual(R.ventana(mes, RECETA), esperado)

    def test_candado(self):
        R.comprobar_ventana([201909, 201910, 201911, 201912, 202001], 202003, RECETA)
        for meses, texto in (([201910, 201911, 201912, 202001, 202002], "sin clase madura"),   # M−1
                             ([201911, 201912, 202001, 202002, 202003], "sin clase madura"),   # M
                             ([201910, 201911, 201912, 202001], "no es la que la receta define"),
                             ([201908, 201909, 201910, 201911, 201912, 202001], "no es la que la receta define"),
                             ([], "no es la que la receta define")):
            with self.subTest(meses), self.assertRaises(R.NoDisponible) as e:
                R.comprobar_ventana(meses, 202003, RECETA)
            self.assertIn(texto, str(e.exception))

    def test_meses_a_guardar(self):
        # primer mes a procesar 202001 (historia hasta 201912), ventana máxima de cinco: seis meses
        self.assertEqual(R.meses_a_guardar(201912, RECETA), [201907, 201908, 201909, 201910, 201911, 201912])
        self.assertEqual(R.meses_a_guardar(201905, RECETA), [201903, 201904, 201905])   # nunca antes de primer_mes

    def test_el_comando_no_acepta_receta_por_argumentos(self):
        base = ["entrenar", "--ejecucion", "x", "--mes", "202001", "--actual", "y"]
        for extra in (["--semillas", "1"], ["--rondas", "5"], ["--meses", "201912"], ["--corte", "0.1"],
                      ["--learning-rate", "0.1"]):
            with self.subTest(extra), self.assertRaises(SystemExit), mock.patch("sys.stderr"):
                R.main(base + extra)

    def test_plazo(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(R.PLAZO_ENV, None)
            self.assertEqual(R.plazo_s({"plazo_s": 680}), 680)
            os.environ[R.PLAZO_ENV] = "0"
            self.assertEqual(R.plazo_s({"plazo_s": 680}), 0)
            for mal in ("-5", "900", "no es un número"):   # nunca llega al límite de la corrida
                os.environ[R.PLAZO_ENV] = mal
                with self.assertRaises(ValueError):
                    R.plazo_s({"plazo_s": 680})


class TestPlazoEfectivo(unittest.TestCase):
    """min(plazo declarado, 900 − lo que tardan las etapas siguientes en esta carpeta − 120)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        (self.raiz / "registro" / "meses").mkdir(parents=True)
        parche = mock.patch.dict(os.environ)
        parche.start()
        self.addCleanup(parche.stop)
        os.environ.pop(R.PLAZO_ENV, None)

    def mes(self, mes: int, total: float, tiempos: dict, **estado):
        (self.raiz / "registro" / "meses" / f"{mes}.json").write_text(json.dumps(
            {"mes": mes, "estado": "completado", "total_desde_entrada_s": total, **estado}), encoding="utf-8")
        (self.raiz / "diagnosticos" / str(mes)).mkdir(parents=True)
        (self.raiz / "diagnosticos" / str(mes) / "reporte.json").write_text(json.dumps({"tiempos": tiempos}),
                                                                            encoding="utf-8")

    def test_sin_meses_medidos_el_valor_declarado(self):
        self.assertIsNone(R.despues_medido(self.raiz))
        p = R.plazo_efectivo({"plazo_s": 680, "tiempo": {"fijo_s": 60, "s_por_semilla_5_meses": 57.2}}, self.raiz)
        self.assertEqual(p, {"declarado_s": 680.0, "despues_s": 100, "despues_medido": False, "plazo_s": 680.0,
                             "minimo_s": 117.2})
        self.assertEqual(R.plazo_efectivo({"plazo_s": 850}, self.raiz)["plazo_s"], 680)   # nunca más de 900 − 220

    def test_una_maquina_mas_lenta_acorta_el_plazo(self):
        # el mes anterior tardó 300 s desde el fin del reajuste hasta el final (700 − 400): 900 − 300 − 120 = 480
        self.mes(202001, 700.0, {"recepcion_s": 5, "validacion_s": 15, "perfil_s": 5, "calidad_s": 10,
                                 "features_s": 60, "verificacion_features_s": 5, "reajuste_s": 300,
                                 "escritura_s": 40})
        self.mes(202002, 500.0, {"features_s": 100, "reajuste_s": 250})                       # 150: no es el mayor
        self.mes(202003, 9000.0, {"features_s": 1}, recuperado=True)                          # recuperado: no mide
        self.assertEqual(R.despues_medido(self.raiz), 300.0)
        p = R.plazo_efectivo({"plazo_s": 680}, self.raiz)
        self.assertEqual((p["plazo_s"], p["despues_s"], p["despues_medido"]), (480.0, 300.0, True))
        self.assertEqual(R.plazo_efectivo({"plazo_s": 200}, self.raiz)["plazo_s"], 200)       # el declarado, si es menor
        os.environ[R.PLAZO_ENV] = "0"
        self.assertEqual(R.plazo_efectivo({"plazo_s": 680}, self.raiz)["plazo_s"], 0)

    def test_etapas_siguientes_mas_largas_que_el_limite(self):
        self.mes(202001, 1000.0, {"features_s": 50})
        self.assertEqual(R.plazo_efectivo({"plazo_s": 680}, self.raiz)["plazo_s"], 0)


class TestCoincidenciaConPuntajeConstante(unittest.TestCase):
    def test_correlacion_sin_definir_es_null_no_nan(self):
        from pipeline_competencia02.etapas.estrategias import coincidencia
        a = np.array([True, False, True, False])
        s = np.array([0.9, 0.1, 0.8, 0.2])
        c = coincidencia(a, a, s, np.full(4, 0.5))
        self.assertIsNone(c["correlacion_de_rangos"])
        self.assertNotIn("NaN", json.dumps(c))
        self.assertEqual(coincidencia(a, a, s, s)["correlacion_de_rangos"], 1.0)


class TestVariablesGuardadas(unittest.TestCase):
    def test_la_carpeta_preparada_tiene_los_seis_meses_anteriores(self):
        self.assertEqual(sorted(p.name for p in (PLANTILLA / "features").iterdir()),
                         [f"{m}.parquet" for m in (201907, 201908, 201909, 201910, 201911, 201912)])
        cfg = json.loads((PLANTILLA / "entorno.json").read_text(encoding="utf-8"))["catalogo"]["reajuste"]
        self.assertEqual(cfg["estrategia"], S.REAJUSTE)
        self.assertEqual(cfg["variables"]["filas"], {str(m): D.filas[m] for m in range(201907, 201913)})

    def test_sin_reajuste_no_se_guarda_nada(self):
        env = S.preparar(D, "sin_reajuste", "base")
        self.assertFalse((env / "features").exists())
        self.assertNotIn("reajuste", json.loads((env / "entorno.json").read_text(encoding="utf-8"))["catalogo"])

    def test_iguales_a_las_de_la_fabrica_con_el_tratamiento_del_catalogo(self):
        con = duckdb.connect()
        try:
            F.vista_features(con, [201909, 201910, 201912], "ultimo_valor",
                             historia=PLANTILLA / "historia" / "foto_mes=*.parquet")
            for m in (201909, 201910, 201912):
                con.execute(f"CREATE TEMP TABLE g{m} AS {pq(PLANTILLA / 'features' / f'{m}.parquet')}")
                n, dif = con.execute(
                    f"SELECT (SELECT count(*) FROM g{m}), (SELECT count(*) FROM ((SELECT * FROM g{m} EXCEPT SELECT * "
                    f"FROM f WHERE foto_mes = {m}) UNION ALL (SELECT * FROM f WHERE foto_mes = {m} EXCEPT SELECT * "
                    f"FROM g{m})))").fetchone()
                self.assertEqual((n, dif), (D.filas[m], 0), m)
        finally:
            con.close()

    def test_la_variable_rota_entra_tratada(self):
        # `c` llegó toda en 0 en 201910 (la historia la guarda cruda); en las variables guardadas vale el último valor
        con = duckdb.connect()
        try:
            crudo = con.execute(f"SELECT count(*) FILTER (WHERE c = 0), count(*) FROM "
                                f"read_parquet('{(PLANTILLA / 'historia' / 'foto_mes=201910.parquet').as_posix()}')").fetchone()
            self.assertEqual(crudo[0], crudo[1])
            ceros, iguales_al_lag = con.execute(
                f"SELECT count(*) FILTER (WHERE c = 0), count(*) FILTER (WHERE c = c_lag1) FROM "
                f"({pq(PLANTILLA / 'features' / '201910.parquet')})").fetchone()
            self.assertEqual(ceros, 0)
            self.assertGreater(iguales_al_lag, 250)
            self.assertEqual(con.execute(f"SELECT count(*) FILTER (WHERE c_lag1 = 0) FROM "
                                         f"({pq(PLANTILLA / 'features' / '201911.parquet')})").fetchone()[0], 0)
        finally:
            con.close()

    def test_guardadas_iguales_a_recalculadas_con_historia_posterior(self):
        # con dos meses más en la historia, las variables de 201911 y 201912 no cambian (solo miran hacia atrás)
        env = copia("posterior")
        for m in (202001, 202002):
            shutil.copyfile(tipar_mes(env, m), env / "historia" / f"foto_mes={m}.parquet")
        guardadas = env / "guardadas"
        (env / "features").rename(guardadas)
        r = R.guardar_variables(env, [201911, 201912], hasta=202002)
        self.assertEqual(r["historia_hasta"], 202002)
        for m in (201911, 201912):
            self.assertTrue(iguales(pq(guardadas / f"{m}.parquet"), pq(env / "features" / f"{m}.parquet")), m)

    def test_mes_que_no_esta_en_la_historia(self):
        with self.assertRaises(FileNotFoundError):
            R.guardar_variables(PLANTILLA, [202005])


class TestEtiqueta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = copia("etiqueta")
        cls.actual = tipar_mes(cls.env)
        cls.X, cls.y, cls.por_mes, cls.claves = cargar(cls.env, cls.actual)

    def clientes(self, mes: int) -> set:
        return {f[0] for f in S.filas(S.MESES.index(mes))}

    def test_igual_a_la_regla_unica_cliente_por_cliente(self):
        # la otra implementación de la regla (numpy, evaluacion.target.etiquetar) con la presencia de los datos
        self.assertEqual([m for _, m in self.claves], sorted(m for _, m in self.claves))   # por mes y cliente
        self.assertEqual(sorted({m for _, m in self.claves}), VENTANA)
        esperado = []
        for c, m in self.claves:
            en1 = c in self.clientes(R.siguiente(m))
            en2 = c in self.clientes(R.siguiente(R.siguiente(m)))
            esperado.append(T.etiquetar(np.array([en1]), np.array([en2]))[0] != "CONTINUA")
        self.assertEqual(self.y.tolist(), [int(x) for x in esperado])
        self.assertEqual(len(self.y), sum(D.filas[m] for m in VENTANA))
        self.assertEqual(self.por_mes["201911"], {"filas": D.filas[201911], "positivos": int(sum(
            y for y, (_, m) in zip(self.y, self.claves) if m == 201911))})
        self.assertGreater(self.y.sum(), 20)

    def test_la_clase_de_M_menos_2_madura_con_el_archivo_del_mes(self):
        # un cliente de 201911 que no está en 202001 (el archivo que acaba de llegar) es positivo
        se_van = self.clientes(201911) - self.clientes(202001)
        self.assertTrue(se_van)
        y = dict(zip(self.claves, self.y))
        self.assertTrue(all(y[(c, 201911)] == 1 for c in se_van))

    def test_el_cliente_que_vuelve_en_t_mas_2_es_negativo(self):
        vuelven = [(c, m) for c, m in self.claves if c not in self.clientes(R.siguiente(m))
                   and c in self.clientes(R.siguiente(R.siguiente(m)))]
        self.assertTrue(vuelven)
        y = dict(zip(self.claves, self.y))
        self.assertTrue(all(y[k] == 0 for k in vuelven))

    def test_matriz_en_el_orden_de_los_predictores(self):
        self.assertEqual(self.X.shape, (len(self.y), len(S.PREDICTORES)))
        fila = self.claves.index(next(k for k in self.claves if k[1] == 201909))
        con = duckdb.connect()
        esperado = con.execute(f"SELECT {', '.join(S.PREDICTORES)} FROM "
                               f"({pq(self.env / 'features' / '201909.parquet')}) WHERE numero_de_cliente = "
                               f"{self.claves[fila][0]}").fetchone()
        con.close()
        np.testing.assert_array_equal(self.X[fila], np.array([np.nan if v is None else v for v in esperado], float))

    def test_un_mes_sin_t_mas_2_falla(self):
        env = copia("sin_t2")
        actual = tipar_mes(env)
        (env / "historia" / "foto_mes=201912.parquet").unlink()   # 201911 se queda sin t+1 y 201910 sin t+2
        with self.assertRaises(R.NoDisponible) as e:
            cargar(env, actual)
        self.assertIn("todavía no tiene clase: falta 201912", str(e.exception))

    def test_candado_antes_de_leer(self):
        # un mes posterior a M−2 en la ventana: falla antes de crear ninguna vista (no llega a leer variables ni clases)
        con = mock.Mock()
        receta = R.estrategia(json.loads((self.env / "modelos" / "estrategias.json").read_text()))["receta"]
        with self.assertRaises(R.NoDisponible) as e:
            R.cargar(con, Entorno(self.env), MES, VENTANA[1:] + [201912], receta, self.actual, S.PREDICTORES)
        self.assertIn("posteriores a 201911", str(e.exception))
        con.execute.assert_not_called()

    def test_falta_un_mes_de_variables(self):
        env = copia("falta_variable")
        actual = tipar_mes(env)
        (env / "features" / "201909.parquet").unlink()
        with self.assertRaises(R.NoDisponible) as e:
            cargar(env, actual)
        self.assertIn("faltan las variables guardadas de [201909]", str(e.exception))

    def test_variables_que_no_son_las_de_la_historia(self):
        env = copia("otras_variables")
        actual = tipar_mes(env)
        shutil.copyfile(env / "features" / "201908.parquet", env / "features" / "201909.parquet")
        with self.assertRaises(R.NoDisponible) as e:
            cargar(env, actual)
        self.assertIn("no coinciden con la historia", str(e.exception))


class TestEntrenar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = copia("entrenar")
        cls.man = R.entrenar(cls.env, MES, tipar_mes(cls.env), hilos=1)

    def test_manifiesto(self):
        m = self.man
        self.assertEqual(m, R.guardado(self.env, MES))
        self.assertEqual((m["disponible"], m["estrategia"], m["ventana"], m["semillas"]),
                         (True, S.REAJUSTE, VENTANA, S.SEMILLAS))
        self.assertEqual(m["filas"], sum(D.filas[x] for x in VENTANA))
        self.assertEqual(m["positivos"], sum(v["positivos"] for v in m["por_mes"].values()))
        self.assertEqual(m["catalogo_sha256"], sha256(self.env / "modelos" / "estrategias.json"))
        self.assertEqual(m["entrada_sha256"], sha256(D.insumos / f"{MES}.csv"))
        for x in m["modelos"]:
            archivo = self.env / R.CARPETA / x["archivo"]
            self.assertEqual((sha256(archivo), x["arboles"], x["rondas"]), (x["sha256"], S.RONDAS, S.RONDAS))
        self.assertGreaterEqual(m["segundos"], 0)
        self.assertEqual(sorted(p.name for p in (self.env / R.CARPETA).iterdir()), [str(MES)])   # sin carpetas a medias

    def test_dos_veces_las_mismas_huellas(self):
        otra = copia("entrenar_bis")
        man = R.entrenar(otra, MES, tipar_mes(otra), hilos=1)
        self.assertEqual([x["sha256"] for x in man["modelos"]], [x["sha256"] for x in self.man["modelos"]])

    def test_los_mismos_modelos_que_la_fabrica_con_las_mismas_filas(self):
        # lo que la tarea 8.1 comprueba en la VM contra el pliegue: mismas filas, etiqueta y receta -> mismo modelo
        X, y, _, _ = cargar(self.env, self.env / "tmp" / "t" / f"foto_mes={MES}.parquet")
        renglones = [{"objetivo": "binary", "num_class": None, "params": S.PARAMS, "rondas": S.RONDAS, "semilla": s,
                      "archivo": f"semilla_{s}.txt", "sha256_versionado": "", "sha256_equipo": ""} for s in S.SEMILLAS]
        with tempfile.TemporaryDirectory() as tmp:
            hechos = F.entrenar(renglones, X, y, S.PREDICTORES, Path(tmp), hilos=1)
        self.assertEqual([h["sha256"] for h in hechos], [x["sha256"] for x in self.man["modelos"]])

    def test_no_se_vuelve_a_entrenar(self):
        with self.assertRaises(R.NoDisponible) as e:
            R.entrenar(self.env, MES, self.env / "tmp" / "t" / f"foto_mes={MES}.parquet")
        self.assertIn("ya tiene un resultado guardado", str(e.exception))

    def test_catalogo_cambiado_desde_la_preparacion(self):
        env = copia("catalogo_cambiado")
        actual = tipar_mes(env)
        p = env / "modelos" / "estrategias.json"
        cat = json.loads(p.read_text(encoding="utf-8"))
        cat["estrategias"][-1]["receta"]["rondas"] = 50
        p.write_text(json.dumps(cat), encoding="utf-8")
        with self.assertRaises(R.NoDisponible) as e:
            R.entrenar(env, MES, actual)
        self.assertIn("el catálogo de la carpeta cambió", str(e.exception))
        self.assertFalse((env / R.CARPETA).exists())

    def test_la_fabrica_sigue_rechazando_2020(self):
        with self.assertRaises(F.MesNoPermitido):
            F.comprobar_meses(R.ventana(202003, RECETA))   # la ventana del reajuste de 202003 tiene 202001


def contexto(env: Path, actual: Path, mes: int = MES) -> Contexto:
    """El contexto que recibe la etapa: lo que dejan recepcion (sha256 de la entrada) y validacion (el mes tipado)."""
    (env / "registro").mkdir(exist_ok=True)
    return Contexto(mes=mes, carpeta=env, datos={
        "env": Entorno(env), "rep": {"ejecucion": "prueba", "entrada": {"sha256": sha256(env / "input" / f"{mes}.csv")}},
        "pol": I.Politica(), "tiempos": {}, "t0": time.perf_counter(), "reg": env / "registro"},
        resultados={"validacion": {"actual_pq": actual}})


class TestEtapa(unittest.TestCase):
    """La etapa `reajuste` sola, con el proceso hijo real."""

    def setUp(self):
        parche = mock.patch.dict(os.environ, {"DMEYF_HILOS": "1"})
        parche.start()
        self.addCleanup(parche.stop)
        os.environ.pop(R.PLAZO_ENV, None)
        os.environ.pop("PIPELINE_C02_FALLA", None)

    def preparar(self, nombre: str) -> tuple[Path, Contexto]:
        env = copia(nombre)
        return env, contexto(env, tipar_mes(env))

    def no_disponible(self, env: Path, ctx: Contexto, r: dict, texto: str):
        self.assertFalse(r["disponible"])
        self.assertEqual(r["modelos"], [])
        self.assertIn(texto, r["motivo"])
        self.assertEqual(ctx.datos["rep"]["reajuste"]["motivo"], r["motivo"])
        inc = [i for i in ctx.datos["pol"].incidentes if i["regla"] == "reajuste_no_disponible"]
        self.assertEqual(len(inc), 1)
        self.assertEqual((inc[0]["accion"], inc[0]["tipo"]), ("advertir", "informativo"))
        self.assertIn(texto, inc[0]["detalle"])
        self.assertEqual(ctx.datos["pol"].estado_calidad(), "no_evaluada")   # no cuenta como alerta de calidad
        # ni modelos a medias ni carpetas temporales
        self.assertEqual([p.name for p in (env / R.CARPETA).rglob("*") if p.name != R.MANIFIESTO], [str(MES)])

    def test_sin_estrategia_de_reajuste_no_hace_nada(self):
        env = S.preparar(D, "etapa_sin_reajuste", "base")
        ctx = Contexto(mes=MES, carpeta=env, datos={"env": Entorno(env), "rep": {}, "tiempos": {}})
        with mock.patch.object(ER.subprocess, "run", side_effect=AssertionError("no tiene que lanzar nada")):
            self.assertEqual(ER.correr(ctx), {"sin_reajuste": True})
        self.assertEqual((ctx.datos["rep"], ctx.datos["tiempos"]), ({}, {}))   # el reporte de cf01 no cambia
        self.assertFalse((env / R.CARPETA).exists())

    def test_disponible(self):
        env, ctx = self.preparar("etapa_ok")
        r = ER.correr(ctx)
        self.assertTrue(r["disponible"], r)
        self.assertEqual((r["origen"], r["ventana"], r["semillas"]), ("entrenado", VENTANA, 2))
        self.assertEqual(r["plazo"], {"declarado_s": 600.0, "despues_s": 100, "despues_medido": False,
                                      "plazo_s": 600.0, "minimo_s": 0.0})
        # la huella de la entrada es la que calculó la corrida (no se vuelve a calcular al final)
        self.assertEqual(R.guardado(env, MES)["entrada_sha256"], ctx.datos["rep"]["entrada"]["sha256"])
        self.assertEqual([m["semilla"] for m in r["modelos"]], S.SEMILLAS)
        self.assertEqual(ctx.datos["pol"].incidentes, [])
        self.assertIn("reajuste_s", ctx.datos["tiempos"])
        self.assertIn("semilla 11", (env / "registro" / "log_prueba_reajuste.txt").read_text(encoding="utf-8"))

    def test_plazo_cero_no_se_intenta(self):
        env, ctx = self.preparar("etapa_plazo_0")
        os.environ[R.PLAZO_ENV] = "0"
        with mock.patch.object(ER.subprocess, "run", side_effect=AssertionError("no tiene que lanzar nada")):
            r = ER.correr(ctx)
        self.no_disponible(env, ctx, r, "plazo en 0")
        self.assertEqual(r["origen"], "no_intentado")
        self.assertFalse(R.guardado(env, MES)["disponible"])

    def test_plazo_ya_vencido_no_se_intenta(self):
        env, ctx = self.preparar("etapa_plazo_vencido")
        os.environ[R.PLAZO_ENV] = "5"
        ctx.datos["t0"] = time.perf_counter() - 6   # el comando ya lleva 6 s
        with mock.patch.object(ER.subprocess, "run", side_effect=AssertionError("no tiene que lanzar nada")):
            r = ER.correr(ctx)
        self.no_disponible(env, ctx, r, "venció antes de empezar")

    def test_plazo_que_vence_con_modelos_a_medias(self):
        env, ctx = self.preparar("etapa_a_medias")
        os.environ.update({R.PLAZO_ENV: "8", "PIPELINE_C02_FALLA": "demora_en_reajuste"})
        t = time.perf_counter()
        r = ER.correr(ctx)
        self.assertLess(time.perf_counter() - t, 12)
        self.no_disponible(env, ctx, r, "no terminó dentro del plazo de 8 s")
        self.assertEqual(r["origen"], "fallido")
        # el hijo había entrenado la primera semilla; al pasar la hora límite cortó solo (antes de que lo maten),
        # borró lo suyo y salió con el código del plazo: ese modelo no quedó en ningún lado
        registro = (env / "registro" / "log_prueba_reajuste.txt").read_text(encoding="utf-8")
        self.assertIn("semilla 11", registro)
        self.assertIn("venció la hora límite del reajuste", registro)
        self.assertNotIn("semilla 12", registro)
        self.assertLess(time.perf_counter() - t, 8 + ER.GRACIA_S)
        self.assertEqual(sorted(env.rglob("semilla_11.txt")), [env / "modelos" / "binario_s" / "semilla_11.txt",
                                                               env / "modelos" / "multiclase_s" / "semilla_11.txt"])
        self.assertIn("semilla 11", R.guardado(env, MES)["detalle"])

    def test_hijo_que_falla(self):
        env, ctx = self.preparar("etapa_falla")
        (env / "features" / "201909.parquet").write_bytes(b"esto no es un parquet")
        r = ER.correr(ctx)
        self.no_disponible(env, ctx, r, "el entrenamiento falló (código de salida 1)")
        self.assertEqual(r["origen"], "fallido")
        self.assertIn("Error", R.guardado(env, MES)["detalle"])   # el detalle queda en la carpeta, no en el motivo
        self.assertNotIn(str(env), r["motivo"])

    def test_falta_un_mes_de_variables_el_motivo_lo_nombra(self):
        env, ctx = self.preparar("etapa_falta_mes")
        (env / "features" / "201910.parquet").unlink()
        r = ER.correr(ctx)
        self.no_disponible(env, ctx, r, "faltan las variables guardadas de [201910]")

    def test_un_reintento_usa_lo_guardado_y_no_vuelve_a_entrenar(self):
        for nombre, plazo in (("etapa_reintento_ok", None), ("etapa_reintento_no", "0")):
            with self.subTest(nombre):
                env, ctx = self.preparar(nombre)
                if plazo is not None:
                    os.environ[R.PLAZO_ENV] = plazo
                primero = ER.correr(ctx)
                os.environ.pop(R.PLAZO_ENV, None)   # el reintento, con el plazo de la receta: no cambia de opinión
                guardado = (env / R.CARPETA / str(MES) / R.MANIFIESTO).read_bytes()
                otro = contexto(env, ctx.resultados["validacion"]["actual_pq"])
                with mock.patch.object(ER.subprocess, "run", side_effect=AssertionError("no vuelve a entrenar")):
                    segundo = ER.correr(otro)
                self.assertEqual(segundo["origen"], "guardado")
                self.assertEqual((segundo["disponible"], segundo["modelos"]), (primero["disponible"], primero["modelos"]))
                self.assertEqual((env / R.CARPETA / str(MES) / R.MANIFIESTO).read_bytes(), guardado)

    def test_lo_guardado_de_otra_entrada_no_se_usa(self):
        env, ctx = self.preparar("etapa_otra_entrada")
        self.assertTrue(ER.correr(ctx)["disponible"])
        otro = contexto(env, ctx.resultados["validacion"]["actual_pq"])
        otro.datos["rep"]["entrada"]["sha256"] = "0" * 64
        with mock.patch.object(ER.subprocess, "run", side_effect=AssertionError("no vuelve a entrenar")):
            r = ER.correr(otro)
        self.assertFalse(r["disponible"])
        self.assertIn("de otro archivo de entrada", r["motivo"])

    def test_no_se_lanza_si_no_alcanza_para_lo_fijo_y_una_semilla(self):
        env, ctx = self.preparar("etapa_no_alcanza")
        receta = {"plazo_s": 600, "tiempo": {"fijo_s": 60, "s_por_semilla_5_meses": 57}}
        ctx.datos["t0"] = time.perf_counter() - 500   # quedan 100 s y hacen falta 117
        with mock.patch.object(ER.subprocess, "run", side_effect=AssertionError("no tiene que lanzar nada")):
            motivo, _, lanzado, p = ER.intentar(Entorno(env), MES, Path("x"), ctx.datos["t0"], Path("y"), receta, "h")
        self.assertIn("hacen falta al menos 117 s", motivo)
        self.assertEqual((lanzado, p["minimo_s"]), (False, 117.0))

    def test_no_se_lanza_con_el_hijo_de_otro_intento_todavia_vivo(self):
        import subprocess
        import sys
        env, ctx = self.preparar("etapa_huerfano")
        # un proceso vivo que es un reajuste (por su línea de comandos) con su carpeta a medias
        otro = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)",
                                 "pipeline_competencia02.reajuste"])
        try:
            a_medias = env / R.CARPETA / f".tmp-{MES}-{otro.pid}"
            a_medias.mkdir(parents=True)
            muerta = env / R.CARPETA / f".tmp-{MES}-999999"   # la de un proceso que ya no existe: se borra
            muerta.mkdir()
            self.assertEqual(R.entrenamiento_en_curso(env, MES), otro.pid)
            self.assertFalse(muerta.exists())
            with mock.patch.object(ER.subprocess, "run", side_effect=AssertionError("no tiene que lanzar nada")):
                r = ER.correr(ctx)
            self.assertFalse(r["disponible"])
            self.assertEqual(r["origen"], "no_intentado")
            self.assertIn(f"todavía en curso (el de un intento anterior, proceso {otro.pid})", r["motivo"])
            self.assertTrue(a_medias.exists())   # no se le borra la carpeta a un proceso vivo
        finally:
            otro.kill()
            otro.wait()
        self.assertIsNone(R.entrenamiento_en_curso(env, MES))
        self.assertFalse(a_medias.exists())

    def test_el_hijo_corta_si_su_padre_ya_no_esta_o_vencio_la_hora(self):
        R.seguir(os.getppid(), None)
        R.seguir(os.getppid(), time.time() + 60)
        with self.assertRaises(R.Interrumpido) as e:
            R.seguir(os.getppid() + 1, None)   # ya no es hijo de quien lo lanzó
        self.assertEqual(e.exception.codigo, R.SALIDA_SIN_PADRE)
        with self.assertRaises(R.Interrumpido) as e:
            R.seguir(os.getppid(), time.time() - 1)
        self.assertEqual(e.exception.codigo, R.SALIDA_PLAZO)
        # dentro de entrenar: con la hora ya vencida no entrena ninguna semilla y no deja nada a medias
        env = copia("etapa_hora_vencida")
        with self.assertRaises(R.Interrumpido):
            R.entrenar(env, MES, tipar_mes(env), hilos=1, limite=time.time() - 1)
        self.assertEqual(list((env / R.CARPETA).iterdir()), [])

    def test_modelos_del_mes_que_no_verifican_no_cortan_la_corrida(self):
        from pipeline_competencia02.etapas.inferencia import cargar_estrategias
        env, ctx = self.preparar("etapa_modelo_roto")
        r = ER.correr(ctx)
        self.assertTrue(r["disponible"])
        cat, estr = cargar_estrategias(Entorno(env), dict(r))
        self.assertEqual([e["id"] for e in estr], ["binario_s", "multiclase_s", S.REAJUSTE])
        self.assertEqual(estr[2]["reajuste"]["ventana"], VENTANA)
        (env / R.CARPETA / r["modelos"][1]["archivo"]).write_text("roto", encoding="utf-8")
        cat, estr = cargar_estrategias(Entorno(env), r)
        self.assertEqual([e["id"] for e in estr], ["binario_s", "multiclase_s"])
        self.assertEqual((r["disponible"], r["motivo"]),
                         (False, "los modelos del mes no pasaron la verificación (RuntimeError)"))
        # un modelo estático que no verifica sí corta, como siempre
        (env / "modelos" / "binario_s" / "semilla_11.txt").write_text("roto", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            cargar_estrategias(Entorno(env), None)

    def test_el_archivo_del_mes_tiene_que_ser_de_ese_mes(self):
        env = copia("etapa_otro_mes")
        tipar_mes(env)
        with self.assertRaises(R.NoDisponible) as e:   # como `actual`, un archivo de otro mes
            cargar(env, env / "historia" / "foto_mes=201912.parquet")
        self.assertIn("tiene que traer solo 202001; trae [201912]", str(e.exception))

    def test_una_falla_de_la_etapa_no_corta_la_corrida(self):
        env, ctx = self.preparar("etapa_error")
        os.environ[R.PLAZO_ENV] = "no es un número"
        r = ER.correr(ctx)   # no lanza
        self.assertFalse(r["disponible"])
        self.assertIn("la etapa de reajuste falló (ValueError)", r["motivo"])


def con_hojas_nan(modelo: str) -> str:
    """El texto de un modelo de LightGBM con todas las hojas en NaN y los tamaños de árbol (`tree_sizes`) rehechos:
    carga, tiene los mismos árboles y nombres, y todos sus puntajes son NaN."""
    import re
    cabecera, resto = modelo.split("\nTree=0\n", 1)
    cuerpo, fin = resto.split("end of trees", 1)
    arboles = []
    for a in ("Tree=0\n" + cuerpo).split("\n\n\n"):
        if a.strip():
            arboles.append("\n".join("leaf_value=" + " ".join("nan" for _ in l.split("=")[1].split())
                                     if l.startswith("leaf_value=") else l for l in a.split("\n")) + "\n\n\n")
    cabecera = re.sub(r"tree_sizes=.*", "tree_sizes=" + " ".join(str(len(a.encode())) for a in arboles), cabecera)
    return cabecera + "\n" + "".join(arboles) + "end of trees" + fin


def huella(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class TestCorridaCompleta(unittest.TestCase):
    """Tres carpetas iguales, con el comando real de cada mes:
      base   catálogo sin reajuste, 202001–202003;
      rj     el mismo catálogo más el reajuste, 202001–202003 (disponible los tres meses);
      mixta  con reajuste: 202001 con el plazo en 0 (no disponible) y 202002 con el plazo de la receta."""

    @classmethod
    def setUpClass(cls):
        cls.env = {"base": S.preparar(D, "corrida_base", "base"), "rj": S.preparar(D, "corrida_rj", "rj"),
                   "mixta": S.preparar(D, "corrida_mixta", "rj")}

        def correr(nombre):
            meses = (202001, 202002) if nombre == "mixta" else (202001, 202002, 202003)
            out = []
            for m in meses:
                extra = {R.PLAZO_ENV: 0} if (nombre, m) == ("mixta", 202001) else {}
                out.append(S.correr_mes(D, cls.env[nombre], m, **extra))
            return out
        with ThreadPoolExecutor(3) as ex:
            cls.procesos = dict(zip(cls.env, ex.map(correr, cls.env)))

    def rep(self, nombre: str, mes: int) -> dict:
        return json.loads((self.env[nombre] / "diagnosticos" / str(mes) / "reporte.json").read_text(encoding="utf-8"))

    def test_todos_los_meses_se_completan(self):
        for nombre, ps in self.procesos.items():
            for p in ps:
                self.assertEqual(p.returncode, 0, f"{nombre}: {p.stdout[-2000:]} {p.stderr[-2000:]}")

    def test_la_salida_es_identica_byte_a_byte_con_y_sin_reajuste(self):
        for mes in (202001, 202002, 202003):
            base = huella(self.env["base"] / "output" / f"churn_{mes}.csv")
            self.assertEqual(huella(self.env["rj"] / "output" / f"churn_{mes}.csv"), base, mes)   # reajuste disponible
        for mes in (202001, 202002):   # 202001: plazo 0, no disponible; 202002: disponible después de un mes sin él
            self.assertEqual(huella(self.env["mixta"] / "output" / f"churn_{mes}.csv"),
                             huella(self.env["base"] / "output" / f"churn_{mes}.csv"), mes)
        # con el reajuste no disponible, también las decisiones son las del catálogo sin reajuste
        self.assertEqual(huella(self.env["mixta"] / "diagnosticos" / "202001" / "decisiones_202001.csv"),
                         huella(self.env["base"] / "diagnosticos" / "202001" / "decisiones_202001.csv"))

    def test_mes_con_reajuste_disponible(self):
        rep = self.rep("rj", 202003)
        self.assertEqual([e["id"] for e in rep["estrategias"]], ["binario_s", "multiclase_s", S.REAJUSTE])
        self.assertNotIn("estrategias_no_disponibles", rep)
        self.assertEqual(rep["salida_oficial"]["estrategia"], "binario_s")
        e = rep["estrategias"][2]
        self.assertEqual((e["tipo"], e["reajuste"]["ventana"], e["reajuste"]["semillas"], e["semillas"]),
                         ("reajuste", [201909, 201910, 201911, 201912, 202001], 2, S.SEMILLAS))
        man = R.guardado(self.env["rj"], 202003)
        self.assertEqual(e["modelos_sha256"], [m["sha256"] for m in man["modelos"]])
        self.assertEqual(rep["reajuste"]["origen"], "entrenado")
        self.assertIn("reajuste_s", rep["tiempos"])
        self.assertEqual([i for i in rep["incidentes"] if i["regla"] == "reajuste_no_disponible"], [])
        self.assertEqual(rep["politica_incidentes"]["version"], 9)
        dec = pd.read_csv(self.env["rj"] / "diagnosticos" / "202003" / "decisiones_202003.csv")
        self.assertEqual(int(dec[f"enviar_{S.REAJUSTE}"].sum()), int(np.ceil(0.05 * len(dec))))
        self.assertIn(S.REAJUSTE, rep["coincidencias_extra"])
        # la ventana de 202003 leyó las variables de 202001 que dejó la etapa features de ese mes, iguales a las del
        # diagnóstico publicado
        self.assertEqual(huella(self.env["rj"] / "features" / "202001.parquet"),
                         huella(self.env["rj"] / "diagnosticos" / "202001" / "features_202001.parquet"))

    def test_mes_con_reajuste_no_disponible(self):
        rep, base = self.rep("mixta", 202001), self.rep("base", 202001)
        self.assertEqual([e["id"] for e in rep["estrategias"]], ["binario_s", "multiclase_s"])
        nd = rep["estrategias_no_disponibles"]
        self.assertEqual([(x["id"], x["disponible"], x["tipo"]) for x in nd], [(S.REAJUSTE, False, "reajuste")])
        self.assertIn("plazo en 0", nd[0]["motivo"])
        self.assertTrue(all(k not in nd[0] for k in ("envios", "distribucion", "modelos_sha256")))
        self.assertNotIn("coincidencias_extra", rep)
        self.assertEqual(rep["estado"], "completado")
        self.assertEqual(rep["estado_calidad"], base["estado_calidad"])   # no es una alerta de calidad
        inc = [i for i in rep["incidentes"] if i["regla"] == "reajuste_no_disponible"]
        self.assertEqual(len(inc), 1)
        self.assertEqual(rep["estrategias"], base["estrategias"])
        self.assertEqual(rep["coincidencia"], base["coincidencia"])
        self.assertFalse(R.guardado(self.env["mixta"], 202001)["disponible"])
        # el mes siguiente sí lo tuvo
        self.assertEqual([e["id"] for e in self.rep("mixta", 202002)["estrategias"]][-1], S.REAJUSTE)

    def test_catalogo_sin_reajuste_queda_como_antes(self):
        env, rep = self.env["base"], self.rep("base", 202001)
        self.assertFalse((env / "features").exists())
        self.assertFalse((env / R.CARPETA).exists())
        self.assertNotIn("reajuste", rep)
        self.assertNotIn("reajuste_s", rep["tiempos"])
        self.assertNotIn("guardadas_en", rep["features"])
        self.assertEqual(list(env.glob("registro/log_*_reajuste.txt")), [])

    def test_retrospectiva_y_agregados(self):
        # 202001 maduró con 202003: las tres estrategias tienen ganancia; en la carpeta mixta, 202001 solo dos
        retro = json.loads((self.env["rj"] / "registro" / "retrospectiva" / "202001.json").read_text(encoding="utf-8"))
        self.assertEqual([e["id"] for e in retro["estrategias"]], ["binario_s", "multiclase_s", S.REAJUSTE])
        self.assertTrue(all("ganancia" in e for e in retro["estrategias"]))
        f = A.filas_del_mes(self.env["mixta"], 202001)
        self.assertEqual([x["estrategia"] for x in f["h_estrategia_mes"]], ["binario_s", "multiclase_s"])
        self.assertEqual([x["regla"] for x in f["h_incidente"] if x["regla"] == "reajuste_no_disponible"],
                         ["reajuste_no_disponible"])
        f = A.filas_del_mes(self.env["mixta"], 202002)
        self.assertEqual([x["estrategia"] for x in f["h_estrategia_mes"]][-1], S.REAJUSTE)
        self.assertEqual(f["dim_estrategia"][-1]["semillas"], 2)
        # la importancia por catálogo saltea la estrategia sin modelos propios
        self.assertEqual(sorted(A.importancia(self.env["rj"])), ["binario_s", "multiclase_s"])
        self.assertEqual(len(list((self.env["rj"] / "diagnosticos").glob("importancia_*.json"))), 1)

    def test_variables_de_la_etapa_iguales_a_las_de_la_fabrica_con_historia_posterior(self):
        # design I6: lo que guardó la etapa `features` de cada mes procesado (y la preparación, para 201912) es lo que
        # da el camino de la fábrica con toda la historia, incluido 202002, que llegó con `b` rota, y 202003, cuyos
        # lags miran ese mes
        env, meses = self.env["rj"], [201912, 202001, 202002, 202003]
        con = duckdb.connect()
        try:
            F.vista_features(con, meses, "ultimo_valor", historia=env / "historia" / "foto_mes=*.parquet")
            for m in meses:
                con.execute(f"CREATE TEMP TABLE g{m} AS {pq(env / 'features' / f'{m}.parquet')}")
                n, dif = con.execute(
                    f"SELECT (SELECT count(*) FROM g{m}), (SELECT count(*) FROM ((SELECT * FROM g{m} EXCEPT SELECT * "
                    f"FROM f WHERE foto_mes = {m}) UNION ALL (SELECT * FROM f WHERE foto_mes = {m} EXCEPT SELECT * "
                    f"FROM g{m})))").fetchone()
                self.assertEqual((n, dif), (D.filas[m], 0), m)
            crudo = con.execute(f"SELECT count(*) FILTER (WHERE b = 0), count(b) FROM read_parquet("
                                f"'{(env / 'historia' / 'foto_mes=202002.parquet').as_posix()}')").fetchone()
            self.assertEqual(crudo[0], crudo[1])   # llegó rota…
            self.assertEqual(con.execute("SELECT count(*) FILTER (WHERE b = 0) FROM g202002").fetchone()[0], 0)
            self.assertIn("b", self.rep("rj", 202002)["calidad"]["rotas"])   # …y la etapa calidad la marcó
        finally:
            con.close()

    def test_modelo_del_mes_que_carga_pero_puntua_mal_no_corta_ni_se_vuelve_a_usar(self):
        # un resultado guardado «disponible» con un modelo que verifica (su sha256 es el del manifiesto) y da NaN
        env = S.preparar(D, "corrida_modelo_malo", "rj")
        actual = tipar_mes(env)
        R.entrenar(env, MES, actual, hilos=1)
        man = R.guardado(env, MES)
        archivo = env / R.CARPETA / man["modelos"][0]["archivo"]
        archivo.write_text(con_hojas_nan(archivo.read_text(encoding="utf-8")), encoding="utf-8")
        man["modelos"][0]["sha256"] = sha256(archivo)
        (env / R.CARPETA / str(MES) / R.MANIFIESTO).write_text(json.dumps(man), encoding="utf-8")
        shutil.rmtree(env / "tmp" / "t")
        (env / "input" / f"{MES}.csv").unlink()
        p = S.correr_mes(D, env, MES)
        self.assertEqual(p.returncode, 0, p.stdout[-3000:])
        self.assertEqual(huella(env / "output" / f"churn_{MES}.csv"),
                         huella(self.env["base"] / "output" / f"churn_{MES}.csv"))
        self.assertEqual(huella(env / "diagnosticos" / str(MES) / f"decisiones_{MES}.csv"),
                         huella(self.env["base"] / "diagnosticos" / str(MES) / f"decisiones_{MES}.csv"))
        texto = (env / "diagnosticos" / str(MES) / "reporte.json").read_text(encoding="utf-8")
        self.assertNotIn("NaN", texto)
        rep = json.loads(texto)
        self.assertEqual([e["id"] for e in rep["estrategias"]], ["binario_s", "multiclase_s"])
        self.assertEqual((rep["reajuste"]["disponible"], rep["reajuste"]["origen"]), (False, "guardado"))
        self.assertIn("puntajes no finitos", rep["reajuste"]["motivo"])
        self.assertIn("puntajes no finitos", rep["estrategias_no_disponibles"][0]["motivo"])
        self.assertNotIn(f"inferencia_{S.REAJUSTE}_s", rep["tiempos"])
        self.assertEqual(len([i for i in rep["incidentes"] if i["regla"] == "reajuste_no_disponible"]), 1)
        # el resultado guardado quedó marcado: un reintento no vuelve a usar esos modelos
        g = R.guardado(env, MES)
        self.assertEqual((g["disponible"], g["fallo_despues_de_entrenar"], g["entrada_sha256"]),
                         (False, True, man["entrada_sha256"]))

    def test_comprobaciones_del_ensayo_secuencial(self):
        # las de correr_meses (el comando del ensayo, tarea 8.3), con el reajuste disponible y con un mes sin él
        from pipeline_competencia02 import correr_meses as CM
        inicial = set(S.MESES[:12])
        for nombre, meses in (("base", (202001, 202003)), ("rj", (202001, 202003)), ("mixta", (202001, 202002))):
            for mes in meses:
                r = CM.comprobar(self.env[nombre], mes, inicial)
                self.assertTrue(r["ok"], (nombre, mes, [k for k, v in r["checks"].items() if not v]))
                self.assertEqual("reajuste" in r, nombre != "base")
        r = CM.comprobar(self.env["mixta"], 202001, inicial)
        self.assertEqual((r["reajuste"]["disponible"], list(r["envios"])), (False, ["recomendacion", "alternativa"]))
        self.assertIn(S.REAJUSTE, CM.comprobar(self.env["rj"], 202003, inicial)["envios"])

    def test_reporte_acumulado(self):
        filas = pd.read_csv(self.env["mixta"] / "registro" / "reporte_acumulado.csv").set_index("mes")
        self.assertIn("plazo en 0", filas.loc[202001, "no_disponibles"])
        self.assertTrue(pd.isna(filas.loc[202001, f"{S.REAJUSTE}_envios"]))   # vacío, no cero
        self.assertGreater(filas.loc[202002, f"{S.REAJUSTE}_envios"], 0)
        self.assertTrue(pd.isna(filas.loc[202002, "no_disponibles"]))
        self.assertNotIn("no_disponibles", pd.read_csv(self.env["base"] / "registro" / "reporte_acumulado.csv"))

    def test_datos_del_reporte_guardado(self):
        Dm = H.datos(self.env["mixta"])
        self.assertEqual([e.get("clave") or e["rol"] for e in Dm["catalogo"]["estrategias"]][-1], S.REAJUSTE)
        m1, m2 = Dm["meses"]
        self.assertEqual([(n["clave"], n["motivo"]) for n in m1["no_disponibles"]],
                         [(S.REAJUSTE, "plazo en 0: el reajuste no se intenta")])
        self.assertNotIn(S.REAJUSTE, m1["estr"])
        self.assertEqual(m2["estr"][S.REAJUSTE]["reajuste"]["ventana"], [201908, 201909, 201910, 201911, 201912])
        self.assertEqual(m2["estr"][S.REAJUSTE]["reajuste"]["semillas"], 2)
        self.assertIsNotNone(m2["estr"][S.REAJUSTE]["reajuste"]["segundos"])
        self.assertNotIn("no_disponibles", m2)
        self.assertIn("reajuste", [e["clave"] for e in Dm["etapas"]])
        self.assertIsNotNone(m2["etapas"]["reajuste"])
        self.assertTrue((self.env["mixta"] / "registro" / "reporte_seguimiento.html").exists())
        # sin reajuste en el catálogo, las etapas del reporte son las de siempre
        self.assertNotIn("reajuste", [e["clave"] for e in H.datos(self.env["base"])["etapas"]])

    def test_estrategia_que_nunca_estuvo_disponible_figura_en_el_reporte(self):
        env = Path(TMP.name) / "solo_202001"
        shutil.copytree(self.env["mixta"], env)
        (env / "registro" / "meses" / "202002.json").unlink()
        Dm = H.datos(env)
        e = Dm["catalogo"]["estrategias"][-1]
        self.assertEqual((e["clave"], e["modelos"], e["score"]), (S.REAJUSTE, [], "P(BAJA+1∪BAJA+2), reajustado"))
        self.assertNotIn(f"inf_{S.REAJUSTE}", [x["clave"] for x in Dm["etapas"]])


@unittest.skipIf(not os.environ.get("DMEYF_MUESTRA_CONFIG"), "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestMuestraConReajuste(unittest.TestCase):
    """Con la muestra chica y el comando real: 202001 con el tc01 de la muestra más una estrategia de reajuste (la
    receta del binario, sus semillas) da la salida de la línea de base, con el reajuste disponible y con el plazo en 0.
    No corrió todavía en ninguna máquina con la muestra: se escribió junto con el cambio (tarea 6.3)."""

    def test_misma_salida_que_la_linea_de_base(self):
        import subprocess
        import sys
        raiz = Path(__file__).resolve().parents[1]
        entorno = {k: v for k, v in os.environ.items() if k not in ("DMEYF_PG_URL", R.PLAZO_ENV)}
        entorno["DMEYF_CONFIG"] = os.environ["DMEYF_MUESTRA_CONFIG"]
        rutas = subprocess.run([sys.executable, "-c", "from pipeline_competencia02.config import RUTAS; "
                                "print(RUTAS.modelos, RUTAS.entornos)"], cwd=raiz, env=entorno,
                               capture_output=True, text=True, check=True).stdout.split()
        modelos, entornos = Path(rutas[0]), Path(rutas[1])
        base = json.loads((raiz / "resultados" / "l01_linea_de_base_muestra_tc01.json").read_text(encoding="utf-8"))
        cat = json.loads((modelos / "estrategias_tc01.json").read_text(encoding="utf-8"))
        binario = next(e for e in cat["estrategias"] if e["rol"] == "recomendacion_provisional")
        cat["estrategias"].append({
            "id": "reajuste_muestra", "rol": "alternativa", "tipo": K.REAJUSTE_TIPO, "objetivo": "binary",
            "columna_score": None, "num_class": None, "score": binario["score"], "candidato": "reajuste de prueba",
            "receta": {"params": binario["params"], "rondas": binario["rondas"],
                       "semillas": [m["semilla"] for m in binario["modelos"]],
                       "ventana": {"primer_mes": 201903, "max_meses": 5, "ultimo": "M-2"},
                       "muestreo_continua": None, "plazo_s": 800, "medido_en": "prueba"},
            "corte": {"tipo": "fraccion_clientes", "fraccion": binario["corte"]["fraccion"],
                      "heredado_de": binario["id"], "fuente": f"heredado de {binario['id']}"}, "modelos": []})
        archivo = modelos / f"estrategias_rj_{os.getpid()}.json"
        archivo.write_text(json.dumps(cat), encoding="utf-8")
        nombres = {"disponible": f"rj_{os.getpid()}", "plazo_0": f"rj0_{os.getpid()}"}
        try:
            for caso, nombre in nombres.items():
                subprocess.run([sys.executable, "-m", "pipeline_competencia02.preparar_ejecucion", "--nombre", nombre,
                                "--hasta", "201912", "--catalogo", str(archivo)], cwd=raiz, env=entorno, check=True,
                               stdout=subprocess.DEVNULL)
                env = entornos / nombre
                self.assertEqual(sorted(p.stem for p in (env / "features").iterdir()),
                                 [str(m) for m in range(201907, 201913)])
                extra = {R.PLAZO_ENV: "0"} if caso == "plazo_0" else {}
                rc = subprocess.run([sys.executable, "-m", "pipeline_competencia02.correr_meses", "--ejecucion",
                                     str(env), "--desde", "202001", "--hasta", "202001"], cwd=raiz,
                                    env={**entorno, **extra}, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL).returncode
                self.assertEqual(rc, 0, caso)
                self.assertEqual(huella(env / "output" / "churn_202001.csv"), base["sha256"]["output/churn_202001.csv"])
                rep = json.loads((env / "diagnosticos" / "202001" / "reporte.json").read_text(encoding="utf-8"))
                self.assertEqual(rep["reajuste"]["disponible"], caso == "disponible", rep["reajuste"])
                if caso == "disponible":
                    self.assertEqual(rep["reajuste"]["ventana"], [201907, 201908, 201909, 201910, 201911])
                    self.assertEqual(rep["estrategias"][-1]["id"], "reajuste_muestra")
                else:
                    self.assertIn("plazo en 0", rep["estrategias_no_disponibles"][0]["motivo"])
        finally:
            archivo.unlink(missing_ok=True)
            for nombre in nombres.values():
                shutil.rmtree(entornos / nombre, ignore_errors=True)


def script(nombre: str):
    """Un módulo de scripts/ (no es un paquete)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(nombre, Path(__file__).resolve().parents[1] / "scripts" / f"{nombre}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestEquivalenciaConElPliegue(unittest.TestCase):
    """scripts/equivalencia_reajuste.py (tarea 8.1) con datos sintéticos: el reajuste de 201909 contra un «pliegue»
    fabricado con la fábrica sobre las mismas filas."""

    @classmethod
    def setUpClass(cls):
        cls.EQ = script("equivalencia_reajuste")

    def pliegue(self, env: Path, actual: Path, destino: Path, rondas: int) -> Path:
        X, y, _, _ = cargar(env, actual, mes=201909)
        cat = {"estrategias": [{"id": "bin", "objetivo": "binary", "num_class": None, "params": S.PARAMS,
                                "rondas": rondas, "modelos": [{"semilla": s, "archivo": f"bin/semilla_{s}.txt",
                                                               "sha256": None} for s in [*S.SEMILLAS, 99]]}]}
        with mock.patch("builtins.print"):
            hechos = F.entrenar(F.plan(cat), X, y, S.PREDICTORES, destino, 1)
        for m, h in zip(cat["estrategias"][0]["modelos"], hechos):
            m["sha256"] = h["sha256"]
        (destino / "estrategias_cf01.json").write_text(json.dumps(
            {**cat, "fabrica": {"meses": [201903, 201904, 201905, 201906, 201907]}}), encoding="utf-8")
        return destino

    def test_mismas_huellas_que_el_pliegue(self):
        env = S.preparar(D, "equivalencia_ok", "rj", hasta=201908)
        self.assertEqual(sorted(p.stem for p in (env / "features").iterdir()),
                         [str(m) for m in range(201903, 201909)])
        actual = self.EQ.mes_tipado(env, 201909, D.historico_2019)
        pliegue = self.pliegue(env, actual, Path(TMP.name) / "pliegue_ok", S.RONDAS)
        with mock.patch("builtins.print"):
            r = self.EQ.comparar(env, 201909, actual, pliegue, "cf01", hilos=1)
        self.assertTrue(r["todos_iguales"] and r["misma_ventana"], r)
        self.assertEqual(r["ventana_reajuste"], [201903, 201904, 201905, 201906, 201907])
        self.assertEqual((r["diferencia_maxima_de_puntaje"], r["diferencia_maxima_del_ensamble"]), (0.0, 0.0))
        self.assertEqual([m["semilla"] for m in r["modelos"]], S.SEMILLAS)
        self.assertEqual(r["puntuado_con"], f"features/201908.parquet ({D.filas[201908]} clientes)")
        self.assertEqual(r["pico_memoria_mb"], R.guardado(env, 201909)["pico_memoria_mb"])
        self.assertGreater(r["pico_memoria_mb"], 0)

    def test_modelos_distintos_informa_la_diferencia_de_puntaje(self):
        env = S.preparar(D, "equivalencia_no", "rj", hasta=201908)
        actual = self.EQ.mes_tipado(env, 201909, D.historico_2019)
        pliegue = self.pliegue(env, actual, Path(TMP.name) / "pliegue_no", S.RONDAS + 5)
        with mock.patch("builtins.print"):
            r = self.EQ.comparar(env, 201909, actual, pliegue, "cf01", hilos=1)
        self.assertFalse(r["todos_iguales"])
        self.assertGreater(r["diferencia_maxima_de_puntaje"], 0)
        self.assertGreater(r["diferencia_maxima_del_ensamble"], 0)
        self.assertTrue(r["misma_ventana"])


class TestMedirPico(unittest.TestCase):
    def test_tiempo_pico_y_codigo_del_comando(self):
        import sys
        MP = script("medir_pico")
        salida = Path(TMP.name) / "pico.json"
        with mock.patch("builtins.print"):
            rc = MP.main(["--salida", str(salida), "--nombre", "prueba", "--", sys.executable, "-c",
                          "import sys; x = bytearray(50 * 2**20); sys.exit(3)"])
        r = json.loads(salida.read_text(encoding="utf-8"))
        self.assertEqual((rc, r["codigo"], r["nombre"]), (3, 3, "prueba"))
        self.assertGreater(r["pico_memoria_mb"], 40)
        self.assertGreaterEqual(r["segundos"], 0)


class TestScriptDeLaVM(unittest.TestCase):
    def test_reajuste_vm(self):
        import subprocess
        raiz = Path(__file__).resolve().parents[1]
        texto = (raiz / "scripts" / "reajuste_vm.sh").read_text(encoding="utf-8")
        for t in ("set -Eeuo pipefail", "FALLO en la línea", 'paso "fin"', "NO CORRER antes", "equivalencia_reajuste.py",
                  "control_de_tiempo.py --catalogo $CATALOGO --mes $mes --limite 900", "medir_pico.py",
                  '"$BUCKET/reajuste/reajuste_equivalencia.json"', '"$BUCKET/reajuste/reajuste_tiempo.json"',
                  '"$BUCKET/reajuste/reajuste_ensayo.json"', "--desde 202001 --hasta 202006"):
            self.assertIn(t, texto)
        self.assertNotIn("--medicion", texto)   # ningún mes reservado (desde 202007 solo con una medición eventual)
        self.assertEqual(subprocess.run(["bash", "-n", str(raiz / "scripts" / "reajuste_vm.sh")]).returncode, 0)
        r = subprocess.run(["bash", str(raiz / "scripts" / "reajuste_vm.sh"), "otra"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)   # una acción desconocida no hace nada


class TestPreparacionRechazaReajusteRecomendada(unittest.TestCase):
    def test_se_rechaza_antes_de_copiar_modelos(self):
        cat = json.loads((D.modelos / "estrategias_rj.json").read_text(encoding="utf-8"))
        cat["estrategias"][0]["rol"], cat["estrategias"][2]["rol"] = "alternativa", "recomendacion_provisional"
        (D.modelos / "estrategias_mal.json").write_text(json.dumps(cat), encoding="utf-8")
        with self.assertRaises(ValueError) as e:
            S.preparar(D, "mal", "mal")
        self.assertIn("no puede ser la recomendada", str(e.exception))
        self.assertEqual(list((D.entornos / "mal" / "modelos").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
