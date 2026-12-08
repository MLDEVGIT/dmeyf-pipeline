"""MB01 (docs/PLAN_PRUEBAS.md § 49): experimentos/mb01_baratos.py con puntajes sintéticos (sin modelos ni datos) y
scripts/verificar_mb01.py y scripts/mb01_vm.sh."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from evaluacion import pliegues as PL
from experimentos import mb01_baratos as MB
from experimentos import r01_pliegues as R
from experimentos import re01_rodante as RE
from pipeline_competencia02 import catalogo as K

RAIZ = Path(__file__).resolve().parents[1]
N = 4000            # clientes por pliegue: la banda es de 80 a 140 envíos
SORTEOS = 30        # en vez de 1.000, para que las pruebas sean rápidas
VENTANA = 11        # en vez de 501: con 4.000 clientes la ventana de 501 deja la grilla de E01 sin curva


def clase(d: int) -> tuple:
    rng = np.random.default_rng(d)
    return rng.random(N) < 0.025, np.arange(1, N + 1)


def pool(d: int, semillas: int, senal: float = 1.0, semilla: int = 0) -> np.ndarray:
    """semillas × clientes: una señal común en las BAJA+2 más ruido por cliente y por semilla."""
    b2, _ = clase(d)
    rng = np.random.default_rng(d * 1000 + semilla)
    comun = senal * b2 + rng.normal(size=N)
    return comun + 0.7 * rng.normal(size=(semillas, N))


def perfecto(d: int, desde: float = 0.0) -> np.ndarray:
    """60 × clientes que ponen a todas las BAJA+2 en los puestos a partir de la fracción `desde` (0: arriba de todo)."""
    b2, _ = clase(d)
    rng = np.random.default_rng(d + 7)
    s = rng.random(N)                    # los demás, al azar en [0, 1)
    if desde == 0:
        s[b2] = 2 + rng.random(b2.sum())
    else:                                # justo debajo de los ⌈desde·n⌉ primeros
        orden = np.argsort(-s[~b2])
        umbral = s[~b2][orden[int(desde * N)]]
        s[b2] = umbral - 1e-6 * (1 + rng.random(b2.sum()))
    return np.tile(s, (PL.POOL, 1))


def manifiesto(d: int, semillas: list[int], receta: dict | None = None) -> dict:
    """El de la fábrica: la receta del binario de catalogo/estrategias_cf01_m25_c10.json (o `receta`) con sus modelos."""
    e = receta or R.binario(K.cargar(K.archivo(MB.NUEVO)))
    return {"fabrica": {"meses": list(PL.train_de(d))},
            "estrategias": [{**e, "modelos": [{"semilla": s, "archivo": f"m{s}.txt"} for s in semillas]}]}


class Base(unittest.TestCase):
    """Una carpeta con los puntajes sintéticos de M25 (80 por pliegue) y de la receta nueva (60), las anclas de RE01 y
    TM01 calculadas con esos puntajes y R.puntajes reemplazado por uno que los devuelve y anota qué carpeta abrió."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.modelos, self.res = self.dir / "pliegues", self.dir / "resultados"
        self.res.mkdir()
        self.meta = {d: clase(d) for d in PL.VALIDACION}
        self.m25 = {d: pool(d, PL.TAM + PL.POOL) for d in PL.VALIDACION}
        self.c10 = {d: perfecto(d) for d in PL.VALIDACION}
        self.sem_m25 = R.de(PL.SEMILLAS_BRAZO) + R.de(PL.SEMILLAS_POOL)
        self.sem_c10 = R.de(MB.SEMILLAS_NUEVO)
        self.abiertas = []
        for d in PL.VALIDACION:   # el informe de la fábrica de la receta nueva: 60 huellas distintas
            c = self.modelos / str(d) / MB.NUEVO
            c.mkdir(parents=True)
            (c / f"fabrica_{MB.NUEVO}.json").write_text(json.dumps({"resultado": [
                {"archivo": f"m{s}.txt", "origen": "fabrica", "muestra": {"sha256_filas": f"h{s}"}}
                for s in self.sem_c10]}), encoding="utf-8")
        self.parches = [mock.patch.object(MB, "SORTEOS", SORTEOS), mock.patch.object(MB, "VENTANA", VENTANA),
                        mock.patch.object(R, "puntajes", self.puntajes), mock.patch("builtins.print")]
        for p in self.parches:
            p.start()
        self.anclas()

    def tearDown(self):
        for p in self.parches:
            p.stop()
        self.tmp.cleanup()

    def puntajes(self, nombre, carpeta, d, cache, hilos):
        self.abiertas.append((nombre, Path(carpeta)))
        P_, sem = (self.m25[d], self.sem_m25) if nombre == MB.REFERENCIA else (self.c10[d], self.sem_c10)
        return P_, *self.meta[d], manifiesto(d, sem)

    def anclas(self):
        """re01_rodante_n8.json y tm01_etapa1.json como si los hubieran escrito RE01 y TM01 con estos puntajes."""
        nulo = MB.medir_nulo({d: self.m25[d][PL.TAM:] for d in PL.VALIDACION}, self.meta)
        re = {"n": 8, "semilla": MB.SEMILLA, "sorteos": SORTEOS,
              "por_mes": {str(d): {"R_d": nulo["R_d"][d], "sigma": nulo["sigma"][d]} for d in RE.MESES}}
        fila0 = {str(d): PL.ganancia_banda(self.m25[d][:PL.TAM].mean(axis=0), *self.meta[d]) for d in PL.VALIDACION}
        (self.res / MB.RE01_N8).write_text(json.dumps(re), encoding="utf-8")
        (self.res / MB.TM01_E1).write_text(json.dumps({"filas_0": {"fila_0": {"metrica": fila0}}}), encoding="utf-8")

    def correr(self, modo):
        MB.main([modo, "--modelos", str(self.modelos), "--hilos", "1", "--resultados", str(self.res)])
        return json.loads((self.res / (MB.NULO if modo == "nulo" else MB.SALIDA)).read_text(encoding="utf-8"))

    def tiempo(self, n=14, **m25):
        """Los dos resúmenes del paso 1, de la misma sesión; `m25` pisa campos del de M25."""
        sesion = {"carpeta": "entornos/mb01_tiempo_x", "antes_s": 31.0, "despues_s": 90.0, "hilos": 8}
        (self.res / MB.TIEMPO_C10).write_text(json.dumps({**sesion, "N": n, "receta_medida": {
            "muestreo_continua": {"fraccion": 0.1, "peso": 10.0}}}), encoding="utf-8")
        (self.res / MB.TIEMPO_M25).write_text(json.dumps({**sesion, "N": 8, **m25}), encoding="utf-8")


class TestNulo(Base):
    def test_sorteo_reproducible_y_el_de_re01(self):
        p = {d: self.m25[d][PL.TAM:] for d in PL.VALIDACION}
        a, b = MB.medir_nulo(p, self.meta), MB.medir_nulo(p, self.meta)
        self.assertEqual(a, b)
        # el lado de M25 es fresca(8) y nula(8) de RE01 con la misma semilla: mismos R_d y σ_d en 201908–201910
        re = RE.medir({(d, x): p[x] for d in RE.MESES for x in (d, d - 1, d - 2)}, {d: self.meta[d] for d in RE.MESES},
                      {d: 0.0 for d in RE.MESES}, n=8, sorteos=SORTEOS)
        for d in RE.MESES:
            self.assertEqual(a["R_d"][d], re["por_mes"][str(d)]["R_d"])
            self.assertEqual(a["sigma"][d], re["por_mes"][str(d)]["sigma"])

    def test_nulo_no_lee_la_receta_nueva(self):
        r = self.correr("nulo")
        self.assertEqual({n for n, _ in self.abiertas}, {MB.REFERENCIA})
        self.assertFalse(any(MB.NUEVO in c.parts for _, c in self.abiertas))
        texto = (self.res / MB.NULO).read_text(encoding="utf-8")
        self.assertNotIn(MB.NUEVO, texto)
        self.assertNotIn("delta", texto)
        self.assertTrue(r["controles"]["m25_igual_a_re01_n8"]["ok"] and r["controles"]["fila0_igual"]["ok"])
        self.assertEqual(set(r["nulo"]["sigma"]), {str(d) for d in PL.VALIDACION})
        g = r["guia_punto_15"]
        self.assertAlmostEqual(g["desvio_de_S5"], r["nulo"]["sigma_S5"] * (8 / 60) ** 0.5)
        self.assertAlmostEqual(g["p_adoptar_si_el_efecto_por_mes_es"]["+0.0 M"], 0.5)

    def test_el_control_falla_si_cambia_un_puntaje_de_m25(self):
        self.m25[201909] = self.m25[201909].copy()
        self.m25[201909][PL.TAM + 3, :200] += 5.0     # un modelo del pool
        with self.assertRaisesRegex(SystemExit, "m25_igual_a_re01_n8"):
            self.correr("nulo")
        self.anclas()
        self.m25[201906] = self.m25[201906].copy()
        self.m25[201906][0, :200] += 5.0              # uno de las 20 del catálogo: la fila 0
        with self.assertRaisesRegex(SystemExit, "fila0_igual"):
            self.correr("nulo")

    def test_semillas_de_m25_fuera_del_protocolo(self):
        self.sem_m25 = self.sem_m25[::-1]
        with self.assertRaisesRegex(SystemExit, "semillas"):
            self.correr("nulo")


class TestEvaluar(Base):
    def preparar(self):
        self.correr("nulo")
        self.tiempo()

    def test_se_niega_sin_lo_escrito_antes(self):
        with self.assertRaisesRegex(SystemExit, MB.NULO):      # sin el nulo
            self.correr("evaluar")
        self.preparar()
        with self.assertRaisesRegex(SystemExit, MB.NULO):      # escrito pero no commiteado (no hay git acá)
            self.correr("evaluar")
        self.assertEqual(self.abiertas.count((MB.NUEVO, self.modelos / "201906" / MB.NUEVO)), 0)
        with mock.patch.object(MB, "comprometido", lambda a: a.name == MB.NULO):   # sin N′ commiteado
            with self.assertRaisesRegex(SystemExit, MB.TIEMPO_C10):
                self.correr("evaluar")
        with mock.patch.object(MB, "comprometido", lambda a: a.exists()):
            self.tiempo(8)                                     # N′ ≤ 8: el cambio termina
            with self.assertRaisesRegex(SystemExit, "N′ = 8"):
                self.correr("evaluar")
            (self.res / MB.TIEMPO_C10).write_text(json.dumps({"N": 14}), encoding="utf-8")   # el resumen de M25
            with self.assertRaisesRegex(SystemExit, "no la receta nueva"):
                self.correr("evaluar")
            (self.res / MB.TIEMPO_C10).unlink()
            with self.assertRaisesRegex(SystemExit, MB.TIEMPO_C10):
                self.correr("evaluar")
        self.assertNotIn(MB.NUEVO, {n for n, _ in self.abiertas})   # nada de esto abrió un modelo de la receta nueva

    def test_control_de_m25_de_la_sesion(self):
        # § 49, punto 7: el N de M25 de la sesión tiene que ser 8, sin --fraccion y en la misma sesión que N′
        self.preparar()
        with mock.patch.object(MB, "comprometido", lambda a: a.exists()):
            self.assertEqual(MB.leer_n_prima(self.res), 14)
            for pisar, motivo in (({"N": 9}, "N de M25 de la sesión es 9"),
                                  ({"receta_medida": {}}, "con --fraccion"),
                                  ({"carpeta": "otra"}, r"misma sesión .*carpeta"),
                                  ({"antes_s": 30.0}, r"misma sesión .*antes_s"),
                                  ({"despues_s": 91.0}, r"misma sesión .*despues_s"),
                                  ({"hilos": 4}, r"misma sesión .*hilos")):
                with self.subTest(pisar):
                    self.tiempo(**pisar)
                    with self.assertRaisesRegex(SystemExit, motivo):
                        self.correr("evaluar")
            (self.res / MB.TIEMPO_M25).unlink()
            with self.assertRaisesRegex(SystemExit, MB.TIEMPO_M25):
                MB.main(["n-prima", "--resultados", str(self.res)])
        self.tiempo()
        with mock.patch.object(MB, "comprometido", lambda a: a.name != MB.TIEMPO_M25):   # sin commitear
            with self.assertRaisesRegex(SystemExit, f"falta .*{MB.TIEMPO_M25}"):
                MB.leer_n_prima(self.res)
        self.assertEqual(self.abiertas, [(MB.REFERENCIA, self.modelos / str(d) / MB.REFERENCIA)
                                         for d in PL.VALIDACION])   # solo los del nulo

    def test_evaluar_completo(self):
        self.preparar()
        with mock.patch.object(MB, "comprometido", lambda a: a.exists()):
            r = self.correr("evaluar")
        c = r["controles"]
        for k in ("m25_igual_a_re01_n8", "fila0_igual", "nulo_escrito", "n_prima_escrito", "receta"):
            self.assertTrue(c[k]["ok"], k)
        self.assertTrue(all(v["ok"] for v in c["muestras_distintas"].values()))
        self.assertEqual(r["n_prima"], 14)
        self.assertAlmostEqual(r["S5"], sum(x["delta"] for x in r["por_pliegue"].values()))
        self.assertGreater(r["S5"], 0)   # la receta nueva ordena perfecto
        regla = r["regla"]
        self.assertEqual(r["se_adopta"], regla["1_S5_mayor_o_igual_a_0"] and regla["2_ningun_pliegue_veta"]
                         and r["control_del_corte"]["pasa"])
        self.assertEqual(len(r["control_del_corte"]["detalle"][MB.NUEVO]["pares"]), 20)
        self.assertIn("corte_mve", r["descriptivos_no_entran_en_la_regla"])

    def test_nulo_escrito_distinto(self):
        self.preparar()
        n = json.loads((self.res / MB.NULO).read_text(encoding="utf-8"))
        n["nulo"]["sigma_S5"] *= 1.01
        (self.res / MB.NULO).write_text(json.dumps(n), encoding="utf-8")
        with mock.patch.object(MB, "comprometido", lambda a: a.exists()):
            with self.assertRaisesRegex(SystemExit, "nulo_escrito"):
                self.correr("evaluar")

    def test_semilla_del_pool_de_m25_en_la_receta(self):
        self.preparar()
        self.sem_c10 = [PL.SEMILLAS_POOL[0]] + self.sem_c10[1:]
        with mock.patch.object(MB, "comprometido", lambda a: a.exists()):
            with self.assertRaisesRegex(SystemExit, "semillas de cf01_m25 en la receta nueva"):
                self.correr("evaluar")

    def test_otra_receta_en_el_bucket(self):
        # los pools bajados tienen que ser de la receta commiteada: otra fracción, otros params, otras rondas
        self.preparar()
        e = R.binario(K.cargar(K.archivo(MB.NUEVO)))
        viejo = self.puntajes
        for otra in ({**e, "muestreo_continua": {**e["muestreo_continua"], "fraccion": 0.25, "peso": 4.0}},
                     {**e, "params": {**e["params"], "learning_rate": 0.5}}, {**e, "rondas": 299},
                     {**e, "variables": ["x"]}):
            def puntajes(nombre, carpeta, d, cache, hilos, otra=otra):
                P_, b2, cli, man = viejo(nombre, carpeta, d, cache, hilos)
                return (P_, b2, cli, manifiesto(d, self.sem_c10, otra)) if nombre == MB.NUEVO else (P_, b2, cli, man)
            with self.subTest(otra), mock.patch.object(R, "puntajes", puntajes), \
                    mock.patch.object(MB, "comprometido", lambda a: a.exists()):
                with self.assertRaisesRegex(SystemExit, r"201906/cf01_m25_c10: la receta del binario"):
                    self.correr("evaluar")

    def test_muestras_repetidas(self):
        self.preparar()
        f = self.modelos / "201908" / MB.NUEVO / f"fabrica_{MB.NUEVO}.json"
        inf = json.loads(f.read_text(encoding="utf-8"))
        inf["resultado"][5]["origen"] = "reanudado"
        f.write_text(json.dumps(inf), encoding="utf-8")
        with mock.patch.object(MB, "comprometido", lambda a: a.exists()):
            with self.assertRaisesRegex(SystemExit, "muestras_distintas 201908"):
                self.correr("evaluar")

    def test_otros_clientes(self):
        self.preparar()
        meta = dict(self.meta)
        viejo = self.puntajes

        def puntajes(nombre, carpeta, d, cache, hilos):
            P_, b2, cli, man = viejo(nombre, carpeta, d, cache, hilos)
            return (P_, b2, cli + 1, man) if nombre == MB.NUEVO and d == 201910 else (P_, b2, cli, man)
        with mock.patch.object(R, "puntajes", puntajes), mock.patch.object(MB, "comprometido", lambda a: a.exists()):
            with self.assertRaisesRegex(SystemExit, "mismos_clientes"):
                self.correr("evaluar")
        self.assertEqual(meta, self.meta)


class TestRegla(Base):
    corte_pasa = {"C1": {"pasa": True}, "C2": {"pasa": True}, "pasa": True}

    def pools(self):
        return {d: self.m25[d][PL.TAM:] for d in PL.VALIDACION}

    def test_efecto_conocido(self):
        m = MB.medir(self.pools(), self.c10, self.meta, 14, sorteos=SORTEOS)
        for d in PL.VALIDACION:   # nuevo ordena perfecto con cualquier N′: Δ̄_d = M_d(perfecto) − R_d(8), exacto
            esperado = PL.ganancia_banda(self.c10[d][0], *self.meta[d]) - m["nulo"]["R_d"][d]
            self.assertAlmostEqual(m["por_pliegue"][d]["delta"], esperado, delta=1e-6 * abs(esperado))
        m = MB.medir(self.pools(), self.pools(), self.meta, 14, sorteos=SORTEOS)
        # el mismo pool de los dos lados: con 8, las mismas posiciones; la diferencia es 0
        self.assertTrue(all(x["nuevo_8_menos_M25_8"] == 0 for x in m["por_pliegue"].values()))
        self.assertEqual(MB.medir(self.pools(), self.c10, self.meta, 14, sorteos=5),
                         MB.medir(self.pools(), self.c10, self.meta, 14, sorteos=5))
        with self.assertRaises(ValueError):
            MB.medir(self.pools(), self.c10, self.meta, 8, sorteos=2)

    def test_un_pliegue_veta(self):
        c10 = dict(self.c10)
        c10[201907] = -self.c10[201907]   # las BAJA+2 abajo de todo en un pliegue
        m = MB.medir(self.pools(), c10, self.meta, 14, sorteos=SORTEOS)
        r = MB.regla(m, self.corte_pasa)
        self.assertGreaterEqual(m["S5"], 0)
        self.assertTrue(r["1_S5_mayor_o_igual_a_0"])
        self.assertFalse(r["se_adopta"])
        self.assertEqual(r["pliegues_que_vetan"], [201907])
        self.assertEqual(r["falla"], ["2_veta_201907"])
        self.assertTrue(MB.regla(MB.medir(self.pools(), self.c10, self.meta, 14, sorteos=SORTEOS),
                                 self.corte_pasa)["se_adopta"])

    def test_s5_negativa(self):
        m = MB.medir(self.pools(), {d: -p for d, p in self.c10.items()}, self.meta, 14, sorteos=SORTEOS)
        r = MB.regla(m, self.corte_pasa)
        self.assertLess(m["S5"], 0)
        self.assertIn("1_S5_negativa", r["falla"])
        self.assertFalse(r["se_adopta"])

    def test_c2_falla(self):
        # la receta nueva pone las BAJA+2 entre el 5 % y el 7,5 %: en 2,325 % se arrepiente mucho, en todos los pliegues
        c10 = {d: perfecto(d, 0.05) for d in PL.VALIDACION}
        c = MB.control_del_corte(self.pools(), c10, self.meta)
        self.assertFalse(c["C2"]["pasa"])
        self.assertGreater(c["C2"][MB.NUEVO], c["C2"]["tope"])
        self.assertAlmostEqual(c["C2"]["tope"], c["C2"][MB.REFERENCIA] + MB.TAU)
        r = MB.regla(MB.medir(self.pools(), self.c10, self.meta, 14, sorteos=5), c)
        self.assertIn("C2", r["falla"])
        self.assertFalse(r["se_adopta"])

    def test_c1_falla(self):
        # arriba de todo en tres pliegues y entre el 5 % y el 7,5 % en dos: el corte de uno no sirve en el otro
        c10 = {d: perfecto(d, 0.05 if d in (201907, 201909) else 0.0) for d in PL.VALIDACION}
        c = MB.control_del_corte(self.pools(), c10, self.meta)
        self.assertFalse(c["C1"]["pasa"])
        self.assertEqual(len(c["detalle"][MB.NUEVO]["pares"]), 20)
        r = MB.regla(MB.medir(self.pools(), self.c10, self.meta, 14, sorteos=5), c)
        self.assertIn("C1", r["falla"])
        self.assertFalse(r["se_adopta"])

    def test_el_corte_igual_pasa(self):
        c = MB.control_del_corte(self.pools(), self.pools(), self.meta)
        self.assertTrue(c["C1"]["pasa"] and c["C2"]["pasa"] and c["pasa"])


class TestComprometido(unittest.TestCase):
    def test_en_git_y_sin_cambios(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            sin_firma = ["-c", "user.email=x@x", "-c", "user.name=x", "-c", "commit.gpgsign=false"]
            git = lambda *a: subprocess.run(["git", *sin_firma, *a], cwd=t, capture_output=True, check=True)  # noqa: E731
            git("init", "-q")
            f = t / "a.json"
            f.write_text("{}", encoding="utf-8")
            self.assertFalse(MB.comprometido(f))     # sin agregar
            git("add", "a.json")
            git("commit", "-qm", "a")
            self.assertTrue(MB.comprometido(f))
            f.write_text("{\"x\": 1}", encoding="utf-8")
            self.assertFalse(MB.comprometido(f))     # cambiado después del commit
            self.assertFalse(MB.comprometido(t / "b.json"))


class TestScriptYProtocolo(unittest.TestCase):
    def test_bash_n(self):
        s = RAIZ / "scripts" / "mb01_vm.sh"
        r = subprocess.run(["bash", "-n", str(s)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        texto = s.read_text(encoding="utf-8")
        self.assertIn("NO CORRER antes", texto)
        self.assertNotIn("gcloud compute instances create", texto)
        for accion in ("pool)", "nulo)", "evaluar)"):
            self.assertIn(accion, texto)
        # la evidencia: el log va al bucket al salir, bien o mal; y el acceso se comprueba antes de mirar si está vacía
        self.assertIn("trap copiar_log EXIT", texto)
        self.assertIn('"$DESTINO/logs/${ACCION:-sin_accion}_$MARCA.log"', texto)
        self.assertLess(texto.index('gcloud storage ls "$BUCKET/r02/pliegues/"'),
                        texto.index('gcloud storage ls "$DESTINO/pliegues/$d/$NUEVO/"'))

    def test_el_protocolo_coincide_con_el_codigo(self):
        spec = importlib.util.spec_from_file_location("verificar_mb01", RAIZ / "scripts" / "verificar_mb01.py")
        V = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(V)
        with mock.patch("builtins.print"):
            self.assertEqual(V.main(), 0)
            for constante, valor in (("SORTEOS", 2000), ("SEMILLA", 20261203), ("TAU", 0.0075), ("CORTE", 0.0245),
                                     ("N_M25", 6), ("SEMILLAS_NUEVO", (20261144, 20261203)), ("NUEVO", "cf01_m10"),
                                     ("EFECTOS_GUIA", (1e6, 0.0, -0.5e6, -1e6))):
                with self.subTest(constante), mock.patch.object(MB, constante, valor):
                    self.assertEqual(V.main(), 1)


if __name__ == "__main__":
    unittest.main()
