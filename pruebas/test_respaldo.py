"""modelo-de-respaldo: variables por estrategia, los brazos de S01, el catálogo con respaldo, la corrida y el reporte
con un respaldo, la inyección de variables rotas y la regla de S01 (PLAN_PRUEBAS.md § 43). Datos sintéticos.

python -m unittest pruebas.test_respaldo -v
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
import psutil

from entrenamiento import fabrica as F
from evaluacion import pliegues as PL
from experimentos import r01_pliegues as R1
from experimentos import s01_respaldo as S
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02 import incidentes as I
from pipeline_competencia02 import reporte_html as H
from pipeline_competencia02.comun import ROL_ALTERNATIVA, ROL_OFICIAL, Entorno, sha256
from pipeline_competencia02.ejecutor import Contexto, Etapa, ejecutar
from pipeline_competencia02.etapas import escritura, estrategias, inferencia
from pruebas.test_bloques import COLS, historia
from pruebas.test_n_estrategias import MES, publicar_reporte

RAIZ = Path(__file__).resolve().parents[1]
DEL_MES = ["f1", "f2"]
PRED = DEL_MES + [f"{c}_{s}" for s in ("lag1", "delta1", "lag2", "delta2") for c in DEL_MES]   # como la clase


class TestVariablesDeLaEstrategia(unittest.TestCase):
    def test_sin_campo_la_lista_entera(self):
        self.assertEqual(K.predictores_de({"id": "x"}, PRED), PRED)

    def test_solo_mes_y_excluidas(self):
        self.assertEqual(K.predictores_de({"variables": {"solo_mes": True}}, PRED), DEL_MES)
        self.assertEqual(K.predictores_de({"variables": {"excluidas": ["f2"]}}, PRED),
                         ["f1", "f1_lag1", "f1_delta1", "f1_lag2", "f1_delta2"])
        self.assertEqual(K.predictores_de({"variables": {"solo_mes": True, "excluidas": ["f1"]}}, PRED), ["f2"])

    def test_errores(self):
        for v in ({"otra": 1}, {"excluidas": ["f9"]}, {"excluidas": ["f1_lag1"]},
                  {"solo_mes": True, "sha256_nombres": "otra"}):
            with self.assertRaises(ValueError, msg=v):
                K.predictores_de({"id": "x", "variables": v}, PRED)
        with self.assertRaises(ValueError):   # con bloques de ventana, «solo el mes» no se puede leer de los nombres
            K.predictores_de({"variables": {"solo_mes": True}}, PRED + ["f1_tend4"])
        ok = {"solo_mes": True, "sha256_nombres": K.sha_lista(DEL_MES)}
        self.assertEqual(K.predictores_de({"variables": ok}, PRED), DEL_MES)


class TestBrazosS01(unittest.TestCase):
    def test_brazos_versionados(self):
        pred = [c for c, _ in K.predictores()["predictores"]]
        s2 = K.cargar(K.archivo("cf01_m25_s2"))
        multi_s2 = [e for e in s2["estrategias"] if e["objetivo"] == "multiclass"]
        excluidas = K.rotas_hasta(K.ROTAS_HASTA_S01)
        self.assertEqual(len(excluidas), 10)
        self.assertIn("mrentabilidad", excluidas)
        for nombre, n, fuera in (("cf01_m25_sh", 152, None), ("cf01_m25_shr", 142, excluidas)):
            cat = K.cargar(K.archivo(nombre))
            K.validar(cat)
            (b,) = [e for e in cat["estrategias"] if e["objetivo"] == "binary"]
            lista = K.predictores_de(b, pred)
            self.assertEqual((len(lista), b["variables"]["n"]), (n, n))
            self.assertEqual(b["variables"].get("excluidas"), fuera)
            self.assertFalse(any(c.endswith(("_lag1", "_delta1", "_lag2", "_delta2")) for c in lista))
            self.assertEqual([m["semilla"] for m in b["modelos"]], R1.de(PL.SEMILLAS_NUEVAS))
            self.assertTrue(all(m["sha256"] is None for m in b["modelos"]))
            self.assertEqual(b["muestreo_continua"]["fraccion"], 0.25)
            self.assertEqual([e for e in cat["estrategias"] if e["objetivo"] == "multiclass"], multi_s2)
            self.assertEqual(cat["deriva_de"]["catalogo"], "cf01_m25_s2")

    def test_rotas_hasta_201905(self):
        r = json.loads(K.CALIDAD_2019.read_text(encoding="utf-8"))["rotas_por_mes"]
        self.assertEqual(set(K.rotas_hasta(201905)), set(r["201903"]) | set(r["201904"]) | set(r["201905"]))
        self.assertFalse(set(K.rotas_hasta(201905)) & ({"chomebanking_transacciones"} - set(r["201905"])))


class TestCatalogoConRespaldo(unittest.TestCase):
    def test_deriva_cf01_m25_mas_el_respaldo(self):
        self.assertNotIn("cf01_m25_rs", K.CATALOGOS)   # se registra solo con el resultado de S01
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(
                K.CATALOGOS, {"cf01_m25_rs": {**K.con_respaldo("cf01_m25_sh"), "archivo": Path(d) / "rs.json"}}):
            cat = K.derivar("cf01_m25_rs")
            self.assertEqual(json.loads((Path(d) / "rs.json").read_text(encoding="utf-8")), cat)
        base = K.cargar(K.archivo("cf01_m25"))
        self.assertEqual(cat["estrategias"][:2], base["estrategias"])
        r = cat["estrategias"][2]
        self.assertEqual((r["rol"], r["respaldo"], r["objetivo"]), (ROL_ALTERNATIVA, True, "binary"))
        self.assertEqual(r["corte"]["fraccion"], base["estrategias"][0]["corte"]["fraccion"])
        self.assertEqual(r["variables"]["n"], 152)
        self.assertTrue(all(m["sha256"] is None and m["archivo"].startswith(r["id"] + "/") for m in r["modelos"]))

    def test_validar_rechaza_respaldos_mal_puestos(self):
        bien = {"estrategias": [{"id": "a", "rol": ROL_OFICIAL}, {"id": "b", "rol": ROL_ALTERNATIVA, "respaldo": True}]}
        K.validar(bien)
        for cat in ({"estrategias": [{"id": "a", "rol": ROL_OFICIAL, "respaldo": True}, {"id": "b", "rol": ROL_ALTERNATIVA}]},
                    {"estrategias": [{"id": "a", "rol": ROL_OFICIAL}, {"id": "b", "rol": ROL_ALTERNATIVA, "respaldo": True},
                                     {"id": "c", "rol": ROL_ALTERNATIVA, "respaldo": True}]}):
            with self.assertRaises(ValueError):
                K.validar(cat)


def renglon(archivo: str, variables: dict | None) -> dict:
    return {"estrategia": "e", "objetivo": "binary", "num_class": None, "rondas": 3, "semilla": 7,
            "params": {"num_leaves": 4, "min_data_in_leaf": 5, "verbosity": -1, "max_bin": 15, "data_random_seed": 1,
                       "deterministic": True},
            "muestreo": None, "pesos_clase": None, "baja3": None, "variables": variables, "archivo": archivo,
            "sha256_versionado": None, "sha256_equipo": None}


class TestFabricaConVariables(unittest.TestCase):
    def test_modelo_con_las_variables_de_su_estrategia(self):
        rng = np.random.default_rng(0)
        X = rng.normal(size=(600, len(PRED)))
        clase = (X[:, 0] + X[:, 3] > 1).astype("int8") * 2
        with tempfile.TemporaryDirectory() as d:
            hechos = F.entrenar([renglon("sh/m.txt", {"solo_mes": True}), renglon("todo/m.txt", None)],
                                X, clase, PRED, Path(d), 1)
            sh = lgb.Booster(model_file=str(Path(d) / "sh/m.txt"))
            todo = lgb.Booster(model_file=str(Path(d) / "todo/m.txt"))
            self.assertEqual(sh.feature_name(), DEL_MES)
            self.assertEqual(todo.feature_name(), PRED)
            # el modelo de las del mes es el que sale de entrenar con esas columnas solas
            solo = lgb.train(F.parametros(renglon("", None)["params"], 7, "binary", None, 1),
                             F.dataset_binado(X[:, :2], (clase > 0).astype("int8"), DEL_MES, renglon("", None)["params"]),
                             num_boost_round=3)
            np.testing.assert_array_equal(sh.predict(X[:, :2]), solo.predict(X[:, :2]))
            self.assertEqual(len(hechos), 2)

    def test_manifiesto_dice_cuantas(self):
        cat = K.cargar(K.archivo("cf01_m25_shr"))
        (b,) = [e for e in cat["estrategias"] if e["objetivo"] == "binary"]
        self.assertEqual(F.variables_de(b, cat), {"n": 142, "sha256_nombres": b["variables"]["sha256_nombres"]})


# ---------------------------------------------------------------------------------------------- corrida y reporte
def _modelo(destino: Path, semilla: int, X, y, nombres) -> dict:
    b = lgb.train({"objective": "binary", "seed": semilla, "verbose": -1, "num_leaves": 7, "num_threads": 1,
                   "deterministic": True}, lgb.Dataset(X, y, feature_name=nombres), 10)
    destino.parent.mkdir(parents=True, exist_ok=True)
    b.save_model(str(destino))
    return {"semilla": semilla, "sha256": sha256(destino), "arboles": b.num_trees()}


def armar(raiz: Path, con_respaldo: bool, nombres_respaldo=DEL_MES, n: int = 400) -> Path:
    """Carpeta de ejecución sintética: binario recomendado y binario alternativo con las 10 variables y, si se pide,
    un respaldo con las del mes (entrenado con `nombres_respaldo`)."""
    rng = np.random.default_rng(0)
    X = rng.normal(size=(2000, len(PRED)))
    y = (X[:, 0] + X[:, 2] + rng.normal(scale=0.5, size=2000) > 1.2).astype(int)
    estr = []
    filas = [("binario_s", ROL_OFICIAL, (1, 2), None), ("binario_alt", ROL_ALTERNATIVA, (3,), None)]
    if con_respaldo:
        filas.append(("respaldo_s", ROL_ALTERNATIVA, (4, 5), {"solo_mes": True, "n": 2}))
    for id_, rol, semillas, variables in filas:
        nombres = PRED if variables is None else list(nombres_respaldo)
        cols = [PRED.index(c) for c in nombres]
        modelos = [{**_modelo(raiz / "modelos" / f"{id_}/s{s}.txt", s, X[:, cols], y, nombres), "archivo": f"{id_}/s{s}.txt"}
                   for s in semillas]
        e = {"id": id_, "rol": rol, "objetivo": "binary", "columna_score": None, "score": "P(BAJA+1 ∪ BAJA+2)",
             "candidato": "sintético", "corte": {"tipo": "fraccion_clientes", "fraccion": 0.05, "fuente": "prueba"},
             "modelos": modelos}
        if variables:
            e.update(variables=variables, respaldo=True)
        estr.append(e)
    (raiz / "modelos" / "estrategias.json").write_text(json.dumps(
        {"nombre": "resp", "version": 1, "estado": "prueba", "estrategias": estr}), encoding="utf-8")
    (raiz / "modelos" / "predictores.json").write_text(json.dumps(
        {"predictores": [[c, "DOUBLE"] for c in PRED]}), encoding="utf-8")
    (raiz / "entorno.json").write_text(json.dumps({"nombre": "resp", "catalogo": {
        "nombre": "resp", "sha256": sha256(raiz / "modelos" / "estrategias.json")}}), encoding="utf-8")
    feat = raiz / "tmp" / f"features_{MES}.parquet"
    feat.parent.mkdir(parents=True)
    Xm = np.random.default_rng(1).normal(size=(n, len(PRED)))
    df = pd.DataFrame({"numero_de_cliente": np.arange(1000, 1000 + n)[::-1].astype(np.int64),
                       **{c: Xm[:, i] for i, c in enumerate(PRED)}})
    con = duckdb.connect()
    con.register("df", df)
    con.execute(f"COPY (SELECT * FROM df) TO '{feat.as_posix()}' (FORMAT parquet)")
    con.close()
    return feat


def correr(raiz: Path, con_respaldo: bool, degradado: bool, **kw):
    feat = armar(raiz, con_respaldo, **kw)
    trabajo = raiz / "tmp" / "trabajo"
    (trabajo / "diagnostico").mkdir(parents=True)
    rep = {"features": {"clientes_sin_historia": 0}, "calidad": {"degradado": degradado, "rotas": []}}
    ctx = Contexto(mes=MES, carpeta=raiz, datos={
        "env": Entorno(raiz), "rep": rep, "pol": I.Politica(), "tiempos": {}, "proc": psutil.Process(),
        "con": duckdb.connect(), "trabajo": trabajo, "diag": trabajo / "diagnostico"})
    etapas = [Etapa("validacion", lambda c: {"filas": 400}),
              Etapa("features", lambda c: {"archivo": feat, "predictores": PRED}),
              Etapa("inferencia", inferencia.correr), Etapa("estrategias", estrategias.correr),
              Etapa("escritura", escritura.correr)]
    return ctx, ejecutar(etapas, ctx)


class TestCorridaConRespaldo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def salida(self, raiz: Path) -> bytes:
        return (raiz / "tmp" / "trabajo" / f"churn_{MES}.csv").read_bytes()

    def test_mes_degradado_salida_de_la_recomendada(self):
        ctx, res = correr(self.raiz / "con", True, True)
        self.assertTrue(res.ok, res.etapas)
        _, res2 = correr(self.raiz / "sin", False, True)
        self.assertTrue(res2.ok, res2.etapas)
        self.assertEqual(self.salida(self.raiz / "con"), self.salida(self.raiz / "sin"))
        rep = ctx.datos["rep"]
        r = rep["respaldo"]
        self.assertEqual((r["id"], r["degradado"], r["salida"]), ("respaldo_s", True, "binario_s"))
        self.assertEqual(r["envios"], rep["estrategias"][2]["envios"])
        self.assertEqual(r["coincidencia"], rep["coincidencias_extra"]["respaldo_s"])
        self.assertEqual((rep["estrategias"][2]["variables"], rep["estrategias"][2]["respaldo"]), (2, True))
        self.assertNotIn("variables", rep["estrategias"][0])
        # el reporte: la nota del mes degradado tiene de dónde salir
        publicar_reporte(self.raiz / "con", ctx)
        m = H.mes_datos(self.raiz / "con", {"mes": MES, "intentos": [{}]}, {})
        self.assertEqual((m["respaldo"]["envios"], m["respaldo"]["degradado"]), (r["envios"], True))
        self.assertEqual(m["respaldo"]["jaccard"], r["coincidencia"]["jaccard"])

    def test_mes_sano_y_catalogo_sin_respaldo(self):
        ctx, res = correr(self.raiz / "con", True, False)
        self.assertTrue(res.ok, res.etapas)
        self.assertFalse(ctx.datos["rep"]["respaldo"]["degradado"])
        ctx2, _ = correr(self.raiz / "sin", False, False)
        self.assertNotIn("respaldo", ctx2.datos["rep"])

    def test_modelo_con_otras_variables_corta_la_corrida(self):
        _, res = correr(self.raiz, True, False, nombres_respaldo=["f2", "f1"])
        self.assertFalse(res.ok)
        self.assertIn("nombres", json.dumps(res.etapas, default=str))

    def test_puntajes_del_respaldo_no_dependen_de_la_historia(self):
        """Romper los lags y deltas del mes no cambia los puntajes del respaldo (sí los de la recomendada)."""
        feat = armar(self.raiz, True)
        env = Entorno(self.raiz)
        _, est = inferencia.cargar_estrategias(env)
        con = duckdb.connect()
        _, _, ens = inferencia.inferir(con, env, feat, PRED, est, {})
        roto = self.raiz / "tmp" / "roto.parquet"
        historicas = ", ".join(f'0.0 AS "{c}"' for c in PRED[2:])
        con.execute(f"COPY (SELECT numero_de_cliente, f1, f2, {historicas} FROM read_parquet('{feat.as_posix()}')) "
                    f"TO '{roto.as_posix()}' (FORMAT parquet)")
        _, _, ens_roto = inferencia.inferir(con, env, roto, PRED, est, {})
        np.testing.assert_array_equal(ens["respaldo_s"], ens_roto["respaldo_s"])
        self.assertFalse(np.array_equal(ens["binario_s"], ens_roto["binario_s"]))


# ---------------------------------------------------------------------------------------------- medición
class TestInyeccion(unittest.TestCase):
    MESES = [201901, 201902, 201903, 201904, 201905, 201906]

    def vista(self, inyectar=None):
        with tempfile.TemporaryDirectory() as d:
            con = duckdb.connect()
            historia(con, self.MESES, n=300)
            ruta = Path(d) / "h.parquet"
            con.execute(f"COPY h TO '{ruta.as_posix()}' (FORMAT parquet)")
            cf = duckdb.connect()
            rotas = F.vista_features(cf, [201906], "ultimo_valor", historia=ruta, inyectar=inyectar)
            f = cf.execute('SELECT numero_de_cliente, "x", "x_lag1", "mpayroll" FROM f ORDER BY 1').fetchall()
        return rotas, f

    def test_la_deteccion_las_ve_y_el_tratamiento_las_reemplaza(self):
        rotas0, f0 = self.vista()
        rotas, f = self.vista({201906: ["x", "mpayroll"]})
        self.assertNotIn("x", rotas0.get(201906, []))
        self.assertLessEqual({"x", "mpayroll"}, set(rotas[201906]))
        # último valor: el mes roto toma el de la observación anterior (ningún mes anterior está roto)
        con_lag = [(x, lag) for _, x, lag, _ in f if lag is not None]
        self.assertTrue(con_lag and all(x == lag for x, lag in con_lag))
        self.assertNotEqual(f, f0)

    def test_invalidos(self):
        for iny in ({201906: ["no_existe"]}, {201907: ["x"]}):
            with self.assertRaises(ValueError):
                self.vista(iny)

    def test_clave_de_la_cache(self):
        man = {"tratamiento": "ultimo_valor"}
        self.assertNotEqual(R1.clave_datos(man), R1.clave_datos(man, {201906: ["x"]}))
        self.assertEqual(R1.clave_datos(man, {201906: ["b", "a"]}), R1.clave_datos(man, {201906: ["a", "b"]}))


class TestS01(unittest.TestCase):
    def test_patrones_y_escenarios(self):
        pat = S.patrones()
        self.assertEqual({k: len(v) for k, v in pat.items()}, S.PATRONES)
        self.assertLessEqual(set(pat["n20"]), set(pat["n40"]))
        esc = S.escenarios()
        self.assertEqual(len(esc), 9)
        self.assertLessEqual(set(S.DECISIVOS), set(esc))

    def test_mes_inyectado(self):
        pat = S.patrones()
        self.assertIsNone(S.inyeccion("limpio", 201906, pat))
        self.assertEqual(S.inyeccion("n9_d-1", 201906, pat), {201905: pat["n9"]})
        self.assertEqual(S.inyeccion("n40_d", 201908, pat), {201908: pat["n40"]})
        for d in PL.CUATRO_PLIEGUES:   # nunca un mes de train
            for e in S.escenarios()[1:]:
                (m,) = S.inyeccion(e, d, pat)
                self.assertGreater(m, max(PL.train_de(d)))
                self.assertLessEqual(m, d)

    def test_decision(self):
        def res(salva_sh, salva_shr, limpio_sh=-20e6, limpio_shr=-25e6):
            esc = {e: {"brazos": {"cf01_m25_sh": {"salva": e in salva_sh}, "cf01_m25_shr": {"salva": e in salva_shr}}}
                   for e in S.escenarios()}
            esc["limpio"]["brazos"]["cf01_m25_sh"]["suma"] = limpio_sh
            esc["limpio"]["brazos"]["cf01_m25_shr"]["suma"] = limpio_shr
            return {"escenarios": esc}
        self.assertIsNone(S.decidir(res((), ("n40_d-1", "real_d")), S.BRAZOS)["entra"])   # no deciden
        self.assertEqual(S.decidir(res((), ("n40_d",)), S.BRAZOS)["entra"], "cf01_m25_shr")
        self.assertEqual(S.decidir(res(("n20_d",), ("n40_d",)), S.BRAZOS)["entra"], "cf01_m25_sh")   # pierde menos
        self.assertEqual(S.decidir(res(("n20_d",), ("n40_d",), -30e6), S.BRAZOS)["entra"], "cf01_m25_shr")

    def test_punta_a_punta_con_puntajes_sinteticos(self):
        """main con todos los escenarios: los puntajes son de mentira (el brazo `shr` ordena mejor cuando hay 40 rotas
        en el mes validado); lo que se prueba es el recorrido, el ruido por escenario, la regla y la decisión."""
        rng = np.random.default_rng(3)
        n = 4000
        baja2 = rng.random(n) < 0.03
        cli = np.arange(n)
        llamadas = []

        def puntajes(nombre, carpeta, d, cache, hilos, primeros=None, inyectar=None):
            llamadas.append((nombre, d, json.dumps({str(k): len(v) for k, v in (inyectar or {}).items()})))
            semillas = (R1.de(PL.SEMILLAS_BRAZO) + R1.de(PL.SEMILLAS_POOL) if nombre == S.REFERENCIA
                        else R1.de(PL.SEMILLAS_NUEVAS))
            fuerza = 3.0 if (nombre == "cf01_m25_shr" and inyectar and len(next(iter(inyectar.values()))) == 40
                             and d in inyectar) else 0.3
            P_ = rng.normal(size=(len(semillas), n)) + fuerza * baja2   # solo importa el orden
            man = {"estrategias": [{"objetivo": "binary", "modelos": [{"semilla": s} for s in semillas]}],
                   "tratamiento": "ultimo_valor"}
            cache[R1.clave_datos(man, inyectar)] = (None, None, None, {m: v for m, v in (inyectar or {}).items()})
            return P_, baja2, cli, man

        with tempfile.TemporaryDirectory() as d, mock.patch.object(S.R1, "puntajes", puntajes), \
                mock.patch.object(PL.ruido_nulo, "__defaults__", (PL.TAM, 50, PL.SEMILLA_SORTEO)):   # 50 sorteos
            salida = Path(d) / "s01.json"
            self.assertEqual(S.main(["--modelos", d, "--sin-controles", "--hilos", "1", "--salida", str(salida)]), 0)
            r = json.loads(salida.read_text(encoding="utf-8"))
        self.assertEqual(list(r["escenarios"]), S.escenarios())
        self.assertEqual(len(llamadas), 9 * 4 * 4)   # escenarios × pliegues × (referencia, fila 0b, dos brazos)
        n40 = r["escenarios"]["n40_d"]
        self.assertTrue(n40["brazos"]["cf01_m25_shr"]["salva"])
        self.assertTrue(all(x["degradado"] for x in n40["deteccion"].values()))
        self.assertEqual(r["escenarios"]["real_d"]["deteccion"]["201906"]["rotas_del_mes"], 7)
        self.assertEqual(r["decision"]["entra"], "cf01_m25_shr")
        self.assertEqual(r["escenarios"]["limpio"]["costo_de_la_rotura"], 0.0)

    def test_control_mismas_filas_que_la_fila_0b(self):
        def informe(carpeta: Path, nombre: str, huellas: dict):
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / f"fabrica_{nombre}.json").write_text(json.dumps({"resultado": [
                {"semilla": s, "origen": "fabrica", "muestra": {"sha256_filas": h}} for s, h in huellas.items()]}))
        bien = {s: f"h{s}" for s in R1.de(PL.SEMILLAS_NUEVAS)}
        with tempfile.TemporaryDirectory() as d:
            for mes in PL.CUATRO_PLIEGUES:
                for n in (S.FILA_0B, *S.BRAZOS):
                    informe(Path(d) / str(mes) / n, n, bien)
            self.assertTrue(S.controles({}, None, Path(d), S.BRAZOS)["mismas_filas_que_la_fila_0b"]["ok"])
            informe(Path(d) / "201907" / "cf01_m25_shr", "cf01_m25_shr", {**bien, PL.SEMILLAS_NUEVAS[0]: "otra"})
            self.assertFalse(S.controles({}, None, Path(d), S.BRAZOS)["mismas_filas_que_la_fila_0b"]["ok"])

    def test_protocolo_con_las_constantes_del_codigo(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts" / "verificar_s01.py")], cwd=RAIZ,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_script_de_la_vm(self):
        r = subprocess.run(["bash", "-n", str(RAIZ / "scripts" / "s01_vm.sh")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run(["bash", str(RAIZ / "scripts" / "s01_vm.sh"), "brazos", "cf01_m25"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)   # solo los brazos de S01


if __name__ == "__main__":
    unittest.main()
