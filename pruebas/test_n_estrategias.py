"""n-estrategias: un catálogo con N ≥ 2 estrategias corre sin tocar ninguna etapa, y con dos todo queda como antes.

- Validación del catálogo (catalogo.validar): los rechazos y los catálogos versionados, que validan sin cambios.
- Dos estrategias como antes: lo que el reporte deriva de las ejecuciones sintéticas de dos estrategias es idéntico a
  pruebas/referencia_dos_estrategias.json, capturado con el código de main antes del cambio. (Las salidas byte a byte
  contra la línea de base las prueban test_punta_a_punta y test_etapas_solas con la muestra chica.)
- Tres estrategias con modelos sintéticos (la prueba que pedía la tarea 6.10 de esqueleto-del-pipeline): las etapas
  reales de inferencia, estrategias y escritura, sin cambios, con un catálogo de una recomendada y dos alternativas;
  después el reporte, las filas del registro, el reporte acumulado y el tablero dibujado (Chrome).
- Con la muestra chica (DMEYF_MUESTRA_CONFIG): un mes por el comando real con el tc01 de la muestra más una tercera
  estrategia; la salida es la de la línea de base de dos.

python -m unittest pruebas.test_n_estrategias -v
"""
import copy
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
import lightgbm as lgb
import numpy as np
import pandas as pd
import psutil

from pipeline_competencia02 import agregados as A
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02 import estado_mes as EM
from pipeline_competencia02 import incidentes as I
from pipeline_competencia02 import reporte_html as H
from pipeline_competencia02.comun import ROL_ALTERNATIVA, ROL_OFICIAL, Entorno, por_clave, sha256
from pipeline_competencia02.ejecutor import Contexto, Etapa, ejecutar
from pipeline_competencia02.etapas import escritura, estrategias, inferencia
from pruebas import referencia_dos_estrategias as REF
from pruebas.test_reporte_tablero import CHROME

RAIZ = Path(__file__).resolve().parents[1]
MUESTRA = os.environ.get("DMEYF_MUESTRA_CONFIG")
MES = 202001
TERCERA = "binario_bis"


def cat_de(*roles_ids) -> dict:
    return {"estrategias": [{"rol": r, "id": i} for r, i in roles_ids]}


class TestValidacionDelCatalogo(unittest.TestCase):
    def rechaza(self, cat, texto):
        with self.assertRaises(ValueError) as e:
            K.validar(cat)
        self.assertIn(texto, str(e.exception))

    def test_rechazos(self):
        self.rechaza(cat_de((ROL_OFICIAL, "b")), "al menos dos estrategias; tiene 1")
        self.rechaza(cat_de(), "al menos dos estrategias; tiene 0")
        self.rechaza(cat_de((ROL_ALTERNATIVA, "a"), (ROL_ALTERNATIVA, "b")), "exactamente una estrategia "
                     "recomendacion_provisional; tiene 0")
        self.rechaza(cat_de((ROL_OFICIAL, "a"), (ROL_OFICIAL, "b"), (ROL_ALTERNATIVA, "c")), "tiene 2")
        self.rechaza(cat_de((ROL_OFICIAL, "a"), (ROL_ALTERNATIVA, "b"), (ROL_ALTERNATIVA, "b")),
                     "ids de estrategia repetidos: ['b']")
        self.rechaza(cat_de((ROL_OFICIAL, "a"), ("respaldo", "b")), "rol desconocido ['respaldo']")
        self.rechaza(cat_de((ROL_OFICIAL, "a"), (ROL_ALTERNATIVA, ROL_ALTERNATIVA)), "no puede ser el nombre de un rol")

    def test_tres_y_mas(self):
        K.validar(cat_de((ROL_ALTERNATIVA, "m"), (ROL_OFICIAL, "b"), (ROL_ALTERNATIVA, "r")))
        K.validar(cat_de((ROL_OFICIAL, "b"), *[(ROL_ALTERNATIVA, f"a{i}") for i in range(6)]))

    def test_catalogos_versionados_validan(self):
        archivos = sorted((RAIZ / "catalogo").glob("estrategias*.json"))
        self.assertGreater(len(archivos), 10)
        for p in archivos:
            with self.subTest(p.name):
                K.validar(json.loads(p.read_text(encoding="utf-8")))

    def test_clave_de_cada_estrategia(self):
        # la recomendada y la primera alternativa conservan los roles como clave; las demás, su id
        e = cat_de((ROL_ALTERNATIVA, "m"), (ROL_ALTERNATIVA, "r"), (ROL_OFICIAL, "b"))["estrategias"]
        self.assertEqual({k: x["id"] for k, x in por_clave(e).items()},
                         {ROL_OFICIAL: "b", ROL_ALTERNATIVA: "m", "r": "r"})
        self.assertEqual(list(por_clave(e)), [ROL_OFICIAL, ROL_ALTERNATIVA, "r"])


class TestDosEstrategiasComoAntes(unittest.TestCase):
    def test_reporte_igual_a_la_referencia_de_main(self):
        esperado = (RAIZ / "pruebas" / "referencia_dos_estrategias.json").read_text(encoding="utf-8")
        self.assertEqual(json.dumps(REF.capturar(), ensure_ascii=False, indent=1) + "\n", esperado)


# ---------------------------------------------------------------------------------------------- tres estrategias
PRED = ["f1", "f2", "f3"]


def _modelo(destino: Path, objetivo: str, semilla: int, X, y) -> dict:
    params = {"objective": objetivo, "seed": semilla, "verbose": -1, "num_leaves": 7, "num_threads": 1,
              "deterministic": True, **({"num_class": 3} if objetivo == "multiclass" else {})}
    b = lgb.train(params, lgb.Dataset(X, y, feature_name=PRED), 10)
    destino.parent.mkdir(parents=True, exist_ok=True)
    b.save_model(str(destino))
    return {"semilla": semilla, "sha256": sha256(destino), "arboles": b.num_trees()}


def armar_tres(raiz: Path, n: int = 400) -> Path:
    """Carpeta de ejecución sintética: catálogo de tres estrategias (binario recomendado, multiclase y otro binario
    alternativos), sus modelos chicos y las features de MES. Devuelve el parquet de features."""
    rng = np.random.default_rng(0)
    X = rng.normal(size=(2000, 3))
    y3 = np.digitize(X[:, 0] + rng.normal(scale=0.5, size=2000), [1.2, 1.8])   # 0 CONTINUA, 1 BAJA+1, 2 BAJA+2
    estr = []
    for id_, rol, objetivo, col, fraccion, semillas in (
            ("binario_s", ROL_OFICIAL, "binary", None, 0.05, (1, 2)),
            ("multiclase_s", ROL_ALTERNATIVA, "multiclass", 2, 0.06, (1, 2)),
            (TERCERA, ROL_ALTERNATIVA, "binary", None, 0.08, (3,))):
        y = y3 if objetivo == "multiclass" else (y3 > 0).astype(int)
        modelos = []
        for s in semillas:
            archivo = f"{id_}/semilla_{s}.txt"
            modelos.append({**_modelo(raiz / "modelos" / archivo, objetivo, s, X, y), "archivo": archivo})
        estr.append({"id": id_, "rol": rol, "objetivo": objetivo, "columna_score": col,
                     "score": "P(BAJA+1 ∪ BAJA+2)" if col is None else "P(BAJA+2)", "candidato": "sintético",
                     "corte": {"tipo": "fraccion_clientes", "fraccion": fraccion, "fuente": "prueba"},
                     "modelos": modelos})
    (raiz / "modelos" / "estrategias.json").write_text(json.dumps(
        {"nombre": "tres", "version": 1, "estado": "prueba", "estrategias": estr}), encoding="utf-8")
    (raiz / "modelos" / "predictores.json").write_text(json.dumps(
        {"predictores": [[c, "DOUBLE"] for c in PRED]}), encoding="utf-8")
    (raiz / "entorno.json").write_text(json.dumps({"nombre": "tres", "catalogo": {
        "nombre": "tres", "sha256": sha256(raiz / "modelos" / "estrategias.json")}}), encoding="utf-8")
    feat = raiz / "tmp" / f"features_{MES}.parquet"
    feat.parent.mkdir(parents=True)
    Xm = np.random.default_rng(1).normal(size=(n, 3))
    df = pd.DataFrame({"numero_de_cliente": np.arange(1000, 1000 + n)[::-1].astype(np.int64),
                       **{c: Xm[:, i] for i, c in enumerate(PRED)}})
    con = duckdb.connect()   # el parquet con DuckDB, como la etapa features (sin pyarrow)
    con.register("df", df)
    con.execute(f"COPY (SELECT * FROM df) TO '{feat.as_posix()}' (FORMAT parquet)")
    con.close()
    return feat


def correr_tres(raiz: Path) -> tuple[Contexto, object]:
    """Las etapas reales de inferencia, estrategias y escritura, sin cambios; validación y features de mentira con su
    mismo contrato (filas del mes; archivo y predictores)."""
    feat = armar_tres(raiz)
    trabajo = raiz / "tmp" / "trabajo"
    (trabajo / "diagnostico").mkdir(parents=True)
    rep = {"features": {"clientes_sin_historia": 0}}
    ctx = Contexto(mes=MES, carpeta=raiz, datos={
        "env": Entorno(raiz), "rep": rep, "pol": I.Politica(), "tiempos": {}, "proc": psutil.Process(),
        "con": duckdb.connect(), "trabajo": trabajo, "diag": trabajo / "diagnostico"})
    etapas = [Etapa("validacion", lambda c: {"filas": 400}),
              Etapa("features", lambda c: {"archivo": feat, "predictores": PRED}),
              Etapa("inferencia", inferencia.correr), Etapa("estrategias", estrategias.correr),
              Etapa("escritura", escritura.correr)]
    return ctx, ejecutar(etapas, ctx)


def publicar_reporte(raiz: Path, ctx: Contexto) -> dict:
    """reporte.json y estado del mes como los deja la publicación, con los campos que agregan las etapas que acá no
    corren (validación, verificación de features, perfil, publicación)."""
    rep = {**ctx.datos["rep"], "mes": MES, "ejecucion": "tres", "estado": "completado",
           "estado_calidad": "sin_alertas", "validacion": {"clientes": 400, "historia_meses": [201912]},
           "verificacion_features": {"lags": {"clientes_con_algun_lag_distinto_del_calendario": 0}},
           "incidentes": [i for i in ctx.datos["pol"].incidentes], "categorias_columnas": {},
           "faltantes": {"celdas": 0}, "tiempos": ctx.datos["tiempos"], "memoria": {"pico_working_set_mb": 0.0}}
    diag = raiz / "diagnosticos" / str(MES)
    diag.mkdir(parents=True)
    (diag / "reporte.json").write_text(json.dumps(rep, default=str), encoding="utf-8")
    (raiz / "registro" / "meses").mkdir(parents=True)
    (raiz / "registro" / "meses" / f"{MES}.json").write_text(json.dumps(
        {"mes": MES, "estado": "completado", "intentos": [{}], "total_desde_entrada_s": 30.0}), encoding="utf-8")
    return rep


class TestTresEstrategias(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.raiz = Path(cls.tmp.name)
        cls.ctx, cls.res = correr_tres(cls.raiz)
        cls.rep = publicar_reporte(cls.raiz, cls.ctx) if cls.res.ok else None

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_corre_sin_tocar_ninguna_etapa(self):
        self.assertTrue(self.res.ok, self.res.etapas)
        self.assertEqual([e["id"] for e in self.rep["estrategias"]], ["binario_s", "multiclase_s", TERCERA])
        self.assertLessEqual({f"inferencia_{i}_s" for i in ("binario_s", "multiclase_s", TERCERA)},
                             set(self.ctx.datos["tiempos"]))

    def test_una_recomendacion_por_cliente_la_de_la_recomendada(self):
        trabajo = self.ctx.datos["trabajo"]
        salida = pd.read_csv(trabajo / f"churn_{MES}.csv", float_precision="round_trip")
        dec = pd.read_csv(trabajo / "diagnostico" / f"decisiones_{MES}.csv", float_precision="round_trip")
        self.assertEqual(list(salida.columns), ["numero_de_cliente", "probabilidad", "enviar"])
        self.assertEqual(len(salida), 400)
        self.assertEqual(salida["numero_de_cliente"].nunique(), 400)
        self.assertTrue(np.array_equal(salida["probabilidad"], dec["probabilidad_binario_s"]))
        self.assertTrue(np.array_equal(salida["enviar"], dec["enviar_binario_s"]))
        self.assertEqual(int(salida["enviar"].sum()), 20)   # techo(0,05 · 400)
        for i, k in (("multiclase_s", 24), (TERCERA, 32)):
            self.assertEqual(int(dec[f"enviar_{i}"].sum()), k)
        self.assertFalse(np.array_equal(dec["enviar_binario_s"], dec[f"enviar_{TERCERA}"]))

    def test_coincidencia_con_cada_alternativa(self):
        self.assertEqual(self.rep["salida_oficial"]["estrategia"], "binario_s")
        self.assertIn("jaccard", self.rep["coincidencia"])
        self.assertEqual(list(self.rep["coincidencias_extra"]), [TERCERA])
        # el binario bis (8 %) contiene a los 20 enviados por el binario (5 %): mismo orden de clientes
        self.assertEqual(self.rep["coincidencias_extra"][TERCERA]["interseccion"], 20)

    def test_reporte_registro_y_acumulado_con_las_tres(self):
        D = H.datos(self.raiz)
        claves = [e.get("clave") or e["rol"] for e in D["catalogo"]["estrategias"]]
        self.assertEqual(claves, [ROL_OFICIAL, ROL_ALTERNATIVA, TERCERA])
        self.assertEqual(D["catalogo"]["estrategias"][2]["corto"], TERCERA)
        m = D["meses"][0]
        self.assertEqual(list(m["estr"]), [ROL_OFICIAL, ROL_ALTERNATIVA, TERCERA])
        self.assertEqual(m["estr"][TERCERA]["envios"], 32)
        self.assertIn(f"inf_{TERCERA}", [e["clave"] for e in D["etapas"]])
        self.assertIsNotNone(m["etapas"][f"inf_{TERCERA}"])
        self.assertIn(TERCERA, m["coincidencias_extra"])
        self.assertEqual(list(m["deriva"]), ["contra"])   # un solo mes: sin anterior
        f = A.filas_del_mes(self.raiz, MES)
        self.assertEqual([x["estrategia"] for x in f["dim_estrategia"]], ["binario_s", "multiclase_s", TERCERA])
        self.assertEqual([x["par"] for x in f["h_coincidencia"]],
                         ["recomendacion|alternativa", f"recomendacion|{TERCERA}"])
        for d in ("output", "historia"):
            (self.raiz / d).mkdir(exist_ok=True)
        fila = EM.fila_reporte(Entorno(self.raiz), MES, {"estado": "completado"})
        self.assertEqual((fila["rec_envios"], fila["alt_envios"], fila[f"{TERCERA}_envios"]), (20, 24, 32))
        self.assertEqual(fila[f"coinc_{TERCERA}_interseccion"], 20)
        self.assertEqual(fila[f"{TERCERA}_ganancia"], "pendiente")


@unittest.skipUnless(CHROME, "Chrome no está instalado")
class TestTableroConTresEstrategias(unittest.TestCase):
    """El reporte guardado de la ejecución de tres estrategias, dibujado en Chrome sin interfaz (sin red)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ctx, res = correr_tres(raiz)
        assert res.ok, res.etapas
        publicar_reporte(raiz, ctx)
        cls.url = H.generar(raiz).resolve().as_uri()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def dom(self, h: str) -> str:
        from pruebas.test_reporte_tablero import TestDibujo
        return TestDibujo.dom(self, h)

    def test_filtro_y_negocio_con_las_tres(self):
        d = self.dom("#v=negocio")
        for corto in ("binario", "multiclase", TERCERA):
            self.assertIn(f'data-valor="{corto}"', d)
        self.assertIn(">todas</button>", d)
        self.assertIn(f"{TERCERA} · 1 meses</small>", d)   # tarjeta de envíos de la tercera
        self.assertIn(f"<td>Alternativa ({TERCERA})</td>", d)   # tabla de estrategias y modelos del catálogo
        self.assertIn(f"<th>{TERCERA}</th>", d)   # tabla de la evolución mensual, sin columna de diferencia

    def test_modelo_filtrado_por_la_tercera(self):
        d = self.dom(f"#v=modelo&e={TERCERA}")
        self.assertIn(f'data-valor="{TERCERA}" aria-pressed="true"', d)
        self.assertIn(f"{TERCERA} = P(BAJA+1∪BAJA+2)", d)
        self.assertNotIn("multiclase = P(BAJA+2)", d)
        self.assertIn(f"mediana {TERCERA}", d)
        self.assertIn(f"binario – {TERCERA}", d)   # una serie de coincidencia por alternativa

    def test_operacion_con_las_tres_inferencias(self):
        d = self.dom("#v=operacion")
        for t in ("Inferencia binario", "Inferencia multiclase", f"Inferencia {TERCERA}"):
            self.assertIn(t, d)


@unittest.skipUnless(CHROME, "Chrome no está instalado")
class TestTableroConDatosDeAntes(unittest.TestCase):
    """Los datos de un reporte de dos estrategias generados con el código de antes (la referencia de main), dibujados
    con la página nueva: es lo que hace el tablero en vivo con un reporte publicado antes del cambio. Se ve como
    antes: filtro «ambas / binario / multiclase», diferencia binario − multiclase y las dos medianas."""

    @classmethod
    def setUpClass(cls):
        from pipeline_competencia02.tablero import pagina
        cls.tmp = tempfile.TemporaryDirectory()
        D = json.loads((RAIZ / "pruebas" / "referencia_dos_estrategias.json").read_text(encoding="utf-8"))["tablero"]
        archivo = Path(cls.tmp.name) / "antes.html"
        archivo.write_text(pagina.html({**D["datos"], "generado": "2026-12-03 00:00"}), encoding="utf-8")
        cls.url = archivo.resolve().as_uri()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    dom = TestTableroConTresEstrategias.dom

    def test_negocio_y_modelo_como_antes(self):
        d = self.dom("#v=negocio&e=ambas")
        self.assertIn('data-valor="ambas" aria-pressed="true">ambas</button>', d)
        for t in ('data-valor="binario"', 'data-valor="multiclase"', "Tabla y diferencia binario − multiclase",
                  "<th>binario − multiclase</th>", "2,6 M"):
            self.assertIn(t, d)
        d = self.dom("#v=modelo&e=multiclase")
        for t in ("mediana binario", "mediana multiclase", "multiclase = P(BAJA+2)",
                  "Binario: BAJA+1 ∪ BAJA+2: el cliente se va en t+1 o en t+2. Multiclase:"):
            self.assertIn(t, d)
        self.assertNotIn("binario = P(BAJA+1", d)


@unittest.skipIf(not MUESTRA, "sin muestra chica (DMEYF_MUESTRA_CONFIG)")
class TestMuestraConTresEstrategias(unittest.TestCase):
    """202001 por el comando real (preparar_ejecucion y correr_meses) con el tc01 de la muestra más una tercera
    estrategia (el binario con otro id y otro corte, los mismos modelos): la salida es la de la línea de base."""

    def test_mes_con_tres(self):
        entorno = {k: v for k, v in os.environ.items() if k != "DMEYF_PG_URL"}
        entorno["DMEYF_CONFIG"] = MUESTRA
        rutas = subprocess.run([sys.executable, "-c", "from pipeline_competencia02.config import RUTAS; "
                                "print(RUTAS.modelos, RUTAS.entornos)"], cwd=RAIZ, env=entorno,
                               capture_output=True, text=True, check=True).stdout.split()
        modelos, entornos = Path(rutas[0]), Path(rutas[1])
        base = json.loads((RAIZ / "resultados" / "l01_linea_de_base_muestra_tc01.json").read_text(encoding="utf-8"))
        cat = json.loads((modelos / "estrategias_tc01.json").read_text(encoding="utf-8"))
        bis = copy.deepcopy(next(e for e in cat["estrategias"] if e["rol"] == ROL_OFICIAL))
        bis.update(id=TERCERA, rol=ROL_ALTERNATIVA)
        bis["corte"]["fraccion"] = 0.04
        cat["estrategias"].append(bis)
        nombre = f"tres_{os.getpid()}"
        # junto a los modelos de la muestra: preparar_ejecucion copia cada modelo desde RUTAS.modelos
        archivo = modelos / f"estrategias_tres_{os.getpid()}.json"
        archivo.write_text(json.dumps(cat), encoding="utf-8")
        try:
            subprocess.run([sys.executable, "-m", "pipeline_competencia02.preparar_ejecucion", "--nombre", nombre,
                            "--hasta", "201912", "--catalogo", str(archivo)], cwd=RAIZ, env=entorno, check=True,
                           stdout=subprocess.DEVNULL)
            env = entornos / nombre
            rc = subprocess.run([sys.executable, "-m", "pipeline_competencia02.correr_meses", "--ejecucion", str(env),
                                 "--desde", str(MES), "--hasta", str(MES)], cwd=RAIZ, env=entorno,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
            self.assertEqual(rc, 0)
            salida = env / "output" / f"churn_{MES}.csv"
            self.assertEqual(hashlib.sha256(salida.read_bytes()).hexdigest(), base["sha256"][f"output/churn_{MES}.csv"])
            dec = pd.read_csv(env / "diagnosticos" / str(MES) / f"decisiones_{MES}.csv")
            self.assertIn(f"enviar_{TERCERA}", dec.columns)
            datos = H.datos(env)
            self.assertEqual(list(datos["meses"][0]["estr"])[-1], TERCERA)
            self.assertIn(f"{TERCERA}_envios", (env / "registro" / "reporte_acumulado.csv").read_text().split("\n")[0])
        finally:
            archivo.unlink(missing_ok=True)
            shutil.rmtree(entornos / nombre, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
