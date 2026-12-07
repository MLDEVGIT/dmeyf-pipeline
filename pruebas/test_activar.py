"""activar-cf01-m25: el resumen del ensayo no trae ninguna ganancia (tarea 1.2, decisión 5) y scripts/activar_vm.sh
llama lo que dice, con python y gcloud falsos que solo anotan cómo los llamaron. Y lo que encontró el control de
tiempo en la VM (5-dic): los catálogos de la fábrica no dicen `arboles` por modelo y la inferencia lo pedía, así que
cf01_m25 no corría; ahora catalogo.arboles_esperados lo deriva de las rondas y catalogo.validar lo comprueba al
preparar la carpeta, con una corrida sintética de punta a punta en el formato de la fábrica."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from unittest import mock

from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.comun import sha256
from scripts import resumen_activar as RA

RAIZ = Path(__file__).resolve().parents[1]
GANANCIA = 123456789.25   # un valor que no puede aparecer por casualidad


def mes(m: int, ok=True, segundos=300.0) -> dict:
    """Un mes como lo deja correr_meses.comprobar, con ganancias metidas donde podrían colarse."""
    return {"mes": m, "ok": ok, "checks": {"salida_valida": True, "decisiones_de_cada_estrategia": ok},
            "clientes": 160000, "envios": {"recomendada": 3700, "alternativa": 5600},
            "probabilidad_minima_enviada": {"rec": 0.03}, "distribucion": {"rec": {"ganancia": GANANCIA}},
            "coincidencia": {"jaccard": 0.6}, "reconciliacion": {"ganancia_rec": GANANCIA},
            "tiempos_internos": {"total_hasta_publicacion_s": segundos - 20}, "total_interno_desde_entrada_s": segundos - 5,
            "tiempo_total_s": segundos, "intentos": [{"pared_s": segundos, "codigo": 0}]}


def secuencia(meses=None) -> dict:
    meses = meses if meses is not None else [mes(m) for m in RA.MESES_ENSAYO]
    return {"inicio": "x", "desde": 202001, "hasta": 202006, "reloj": "pared", "ejecucion": "entornos/m25",
            "preparacion": {"pared_s": 40.0, "catalogo": {"nombre": "cf01_m25", "sha256": "ab" * 32,
                                                          "estrategias": ["b", "m"], "origen": "x"}},
            "meses": meses, "ok": True, "ganancia_total": GANANCIA,
            "retrospectiva": {202001: {"rec_ganancia": GANANCIA, "alt_ganancia": GANANCIA, "ganancia": GANANCIA}}}


def claves_y_textos(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from claves_y_textos(v)
    elif isinstance(x, list):
        for v in x:
            yield from claves_y_textos(v)
    else:
        yield str(x)


class TestResumenDelEnsayo(unittest.TestCase):
    def test_no_trae_ninguna_ganancia(self):
        r = RA.resumen_ensayo(secuencia())
        texto = json.dumps(r, ensure_ascii=False)
        self.assertNotIn(str(GANANCIA), texto)
        self.assertFalse([t for t in claves_y_textos(r) if "ganancia" in t.lower() and t != r["nota"]])
        self.assertNotIn("retrospectiva", r)
        for m in r["meses"]:
            self.assertEqual(set(m), set(RA.CAMPOS_MES))
        self.assertTrue(r["pasa"])
        self.assertEqual(r["catalogo"], {"nombre": "cf01_m25", "sha256": "ab" * 32, "estrategias": ["b", "m"]})
        self.assertEqual(r["mes_mas_largo_s"], 300.0)

    def test_no_pasa(self):
        casos = {"una verificación falsa": [mes(m, ok=(m != 202003)) for m in RA.MESES_ENSAYO],
                 "un mes sobre el límite": [mes(m, segundos=901.0 if m == 202006 else 300.0) for m in RA.MESES_ENSAYO],
                 "faltan meses": [mes(m) for m in RA.MESES_ENSAYO[:4]],
                 "sin meses": []}
        for caso, meses in casos.items():
            with self.subTest(caso):
                self.assertFalse(RA.resumen_ensayo(secuencia(meses))["pasa"])

    def test_tiempo(self):
        c = lambda m, p: {"mes": m, "codigo": 0 if p <= 900 else 1, "pared_s": p, "limite_s": 900.0,
                          "sobra_s": round(900 - p, 1), "hasta_publicar_s": p - 30, "ok": p <= 900}
        r = RA.resumen_tiempo([c(202001, 200.0), c(202006, 250.5)], "cf01_m25")
        self.assertEqual((r["pasa"], r["mes_mas_largo_s"], r["sobra_minima_s"]), (True, 250.5, 649.5))
        self.assertFalse(RA.resumen_tiempo([c(202001, 200.0), c(202006, 950.0)], "cf01_m25")["pasa"])
        self.assertFalse(RA.resumen_tiempo([c(202001, 200.0), {"mes": "202006", "ok": False}], "cf01_m25")["pasa"])
        self.assertFalse(RA.resumen_tiempo([c(202001, 200.0), c(202001, 200.0)], "cf01_m25")["pasa"])   # otro mes

    def test_linea_de_comandos(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "pruebas").mkdir()
            (d / "pruebas" / "secuencia_202001_202006.json").write_text(json.dumps(secuencia()), encoding="utf-8")
            self.assertEqual(RA.main(["ensayo", "--ejecucion", str(d), "--salida", str(d / "r.json")]), 0)
            self.assertNotIn("anancia", (d / "r.json").read_text(encoding="utf-8").replace(RA.resumen_ensayo({})["nota"], ""))
            vacia = d / "vacia"   # correr_meses murió sin escribir la secuencia: igual hay resumen, que no pasa
            self.assertEqual(RA.main(["ensayo", "--ejecucion", str(vacia), "--salida", str(d / "v.json")]), 1)
            self.assertIn("motivo", json.loads((d / "v.json").read_text(encoding="utf-8")))
            (d / "a.json").write_text("", encoding="utf-8")   # un control que no llegó a escribir
            self.assertEqual(RA.main(["tiempo", "--controles", str(d / "a.json"), "--salida", str(d / "t.json")]), 1)


@unittest.skipIf(os.name == "nt" or shutil.which("bash") is None, "necesita bash")
class TestActivarVM(unittest.TestCase):
    FALSO_PYTHON = """#!/usr/bin/env bash
echo "python $*" >> "$REGISTRO"
case "$*" in *print\\(RUTAS.entornos*) echo /e/m25 ;; esac
case "$*" in
  *resumen_activar.py*)   # escribe su --salida, como el de verdad, pase o no
    while [ $# -gt 0 ]; do [ "$1" = --salida ] && echo '{}' > "$2"; shift; done
    [ -z "${RESUMEN_FALLA:-}" ] || exit 1 ;;
  *control_de_tiempo.py*|*correr_meses*) [ -z "${MES_FALLA:-}" ] || exit 2 ;;
esac
exit 0
"""
    FALSO_GCLOUD = """#!/usr/bin/env bash
echo "gcloud $*" >> "$REGISTRO"
[ "$3" != cp ] || [ -s "$4" ]   # como el de verdad: sin el archivo, falla
"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for nombre, texto in (("python", self.FALSO_PYTHON),
                              ("gcloud", self.FALSO_GCLOUD)):
            (self.dir / nombre).write_text(texto, encoding="utf-8")
            (self.dir / nombre).chmod(0o755)

    def correr(self, *args, codigo=0, **entorno):
        registro = self.dir / "registro.txt"
        registro.unlink(missing_ok=True)
        env = {**os.environ, "PATH": f"{self.dir}{os.pathsep}{os.environ['PATH']}", "REGISTRO": str(registro),
               "DMEYF_PYTHON": str(self.dir / "python"), "DMEYF_BUCKET": "gs://b",
               "DMEYF_RESULTADOS": str(self.dir / "res"), **entorno}
        r = subprocess.run(["bash", str(RAIZ / "scripts" / "activar_vm.sh"), *args], env=env, capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, codigo, r.stdout + r.stderr)
        ultima = (r.stdout.splitlines() or [""])[-1]
        if codigo != 2:   # 2: acción desconocida, sale antes de empezar
            self.assertTrue(ultima.endswith(" fin") if codigo == 0 else "FALLO" in ultima, ultima)
        lineas = registro.read_text(encoding="utf-8").splitlines() if registro.exists() else []
        return [l.replace(str(self.dir / "res"), "/res") for l in lineas if not l.startswith("python -c")]

    def test_sintaxis_y_accion_desconocida(self):
        self.assertEqual(subprocess.run(["bash", "-n", str(RAIZ / "scripts" / "activar_vm.sh")]).returncode, 0)
        self.assertEqual(self.correr("otra", codigo=2), [])   # no hace nada

    def test_tiempo(self):
        self.assertEqual(self.correr("tiempo"), [
            "python -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25",
            "python scripts/control_de_tiempo.py --catalogo cf01_m25 --mes 202001 --limite 900",
            "python scripts/control_de_tiempo.py --catalogo cf01_m25 --mes 202006 --limite 900",
            "python scripts/resumen_activar.py tiempo --catalogo cf01_m25 --controles /res/activar_control_202001.json "
            "/res/activar_control_202006.json --salida /res/activar_tiempo.json",
            "gcloud storage cp /res/activar_tiempo.json gs://b/activar/activar_tiempo.json"])

    def test_ensayo_sin_comparar_ni_copiar_la_secuencia(self):
        llamadas = self.correr("ensayo")
        self.assertEqual(llamadas[0], "python -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25")
        self.assertRegex(llamadas[1], r"^python -m pipeline_competencia02.correr_meses --nueva m25_ensayo_\d{8}T\d{6}Z? "
                                      r"--desde 202001 --hasta 202006 --catalogo cf01_m25$")
        self.assertEqual(llamadas[2:], [
            "python scripts/resumen_activar.py ensayo --ejecucion /e/m25 --salida /res/activar_ensayo.json",
            "gcloud storage cp /res/activar_ensayo.json gs://b/activar/activar_ensayo.json"])
        todo = " ".join(llamadas)
        for prohibido in ("--catalogo cf01 ", "--resumen", "--registro", "--medicion", "secuencia_"):
            self.assertNotIn(prohibido, todo + " ")

    def test_si_no_pasa_sube_el_resumen_y_termina_en_fallo(self):
        for accion in ("tiempo", "ensayo"):
            with self.subTest(accion):
                llamadas = self.correr(accion, codigo=1, RESUMEN_FALLA="1")
                self.assertTrue(llamadas[-1].startswith("gcloud storage cp"), llamadas)


class TestArbolesEsperados(unittest.TestCase):
    def test_del_modelo_o_de_las_rondas(self):
        b = {"id": "b", "objetivo": "binary", "num_class": None, "rondas": 300}
        mc = {"id": "m", "objetivo": "multiclass", "num_class": 3, "rondas": 300}
        self.assertEqual(K.arboles_esperados(b, {"arboles": 120}), 120)   # el campo del modelo manda
        self.assertEqual(K.arboles_esperados(b, {"archivo": "x"}), 300)
        self.assertEqual(K.arboles_esperados(mc, {"archivo": "x"}), 900)
        for e in ({"id": "s"}, {"id": "s", "rondas": 0}, {"id": "s", "rondas": "300"}):
            with self.subTest(e=e), self.assertRaises(ValueError):
                K.arboles_esperados(e, {"archivo": "x"})

    def test_validar_rechaza_un_modelo_sin_arboles_ni_rondas(self):
        cat = {"estrategias": [{"id": "a", "rol": "recomendacion_provisional", "modelos": [{"archivo": "a/1.txt"}]},
                               {"id": "b", "rol": "alternativa", "rondas": 10, "modelos": [{"archivo": "b/1.txt"}]}]}
        with self.assertRaisesRegex(ValueError, "a/1.txt"):
            K.validar(cat)
        cat["estrategias"][0]["rondas"] = 10
        K.validar(cat)

    def test_todos_los_catalogos_versionados_se_pueden_verificar(self):
        # el control que faltaba: un catálogo con modelos publicados tiene que poder pasar por la inferencia
        for nombre in sorted(K.CATALOGOS):
            if not K.archivo(nombre).exists():
                continue   # un brazo de H01 se deriva después de su etapa (PLAN_PRUEBAS § 41)
            cat = K.cargar(K.archivo(nombre))
            if not all(m.get("sha256") for e in cat["estrategias"] for m in e.get("modelos") or []):
                continue   # un brazo recién derivado, sin modelos: no se puede preparar una carpeta con él
            with self.subTest(nombre):
                K.validar(cat)

    def test_la_cuenta_da_lo_que_dicen_los_modelos_de_cf01(self):
        # en los catálogos que sí escriben `arboles`, la cuenta sin el campo da lo mismo
        for nombre in ("cf01", "ce02", "tc01"):
            for e in K.cargar(K.archivo(nombre))["estrategias"]:
                for m in e["modelos"]:
                    with self.subTest(nombre=nombre, modelo=m["archivo"]):
                        sin = {k: v for k, v in m.items() if k != "arboles"}
                        self.assertEqual(K.arboles_esperados(e, sin), m["arboles"])


class TestBajarSoloLoDelManifiesto(unittest.TestCase):
    def test_carpetas(self):
        with mock.patch.object(K.subprocess, "run") as run, tempfile.TemporaryDirectory() as tmp:
            K.bajar("cf01_m25", Path(tmp))
        self.assertEqual(run.call_args_list[0][0][0][1:], ["storage", "cp", f"{K.BUCKET}/catalogo/cf01_m25/*.json", tmp])
        self.assertEqual([c[0][0][4:] for c in run.call_args_list[1:]], [
            [f"{K.BUCKET}/catalogo/cf01_m25/binario_cf01_m25_20s/", str(Path(tmp) / "binario_cf01_m25_20s")],
            [f"{K.BUCKET}/catalogo/cf01_m25/multiclase_p1_cf01_m25_20s/", str(Path(tmp) / "multiclase_p1_cf01_m25_20s")]])
        for nombre in sorted(K.CATALOGOS):   # todos los manifiestos tienen cada modelo en la carpeta de su estrategia
            if not K.archivo(nombre).exists():
                continue   # un brazo de H01 se deriva después de su etapa (PLAN_PRUEBAS § 41)
            with self.subTest(nombre):
                self.assertTrue(K.carpetas_de_modelos(K.cargar(K.archivo(nombre))) or nombre == "cf01_rj")
        with self.assertRaises(ValueError):
            K.carpetas_de_modelos({"estrategias": [{"modelos": [{"archivo": "suelto.txt"}]}]})

    def test_sin_acceso_al_bucket(self):
        # gcloud falla al copiar los manifiestos (sin sesión o sin acceso de lectura; o no está instalado): el
        # comando termina con código 1 y un mensaje que dice qué pedir, sin intentar ninguna carpeta de modelos
        for falla in (subprocess.CalledProcessError(1, ["gcloud"]), FileNotFoundError("gcloud")):
            with self.subTest(falla=type(falla).__name__), tempfile.TemporaryDirectory() as tmp, \
                    mock.patch.object(K.subprocess, "run", side_effect=falla) as run:
                with self.assertRaises(SystemExit) as fin:
                    K.main(["bajar", "--destino", tmp])
                self.assertEqual(run.call_count, 1)   # solo la copia de los manifiestos: ningún rsync de modelos
                self.assertIsInstance(fin.exception.code, str)   # SystemExit con texto: código de salida 1
                for texto in ("acceso de lectura al bucket", "administradora", "README", K.BUCKET):
                    self.assertIn(texto, fin.exception.code)

    def test_corte_al_bajar_modelos_no_culpa_al_acceso(self):
        # los manifiestos bajan y se corta la copia de una carpeta de modelos: sale el error de gcloud, tal cual
        corte = subprocess.CalledProcessError(1, ["gcloud", "storage", "rsync"])
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(K.subprocess, "run", side_effect=[None, corte]):
            with self.assertRaises(subprocess.CalledProcessError):
                K.main(["bajar", "--destino", tmp])


class TestCatalogoDeLaFabricaCorre(unittest.TestCase):
    """Un catálogo con el formato de la fábrica (modelos sin `rondas` ni `arboles`) se prepara y corre un mes con el
    código real, y da la misma salida que el mismo catálogo con esos campos."""

    def test_punta_a_punta(self):
        from pipeline_competencia02 import preparar_ejecucion as PE
        from pruebas import sinteticos_reajuste as S
        with tempfile.TemporaryDirectory() as t:
            D = S.datos(Path(t) / "datos")
            base = json.loads((D.modelos / "estrategias_base.json").read_text(encoding="utf-8"))
            fab = {**base, "estrategias": [{**e, "modelos": [{k: v for k, v in m.items() if k not in ("rondas", "arboles")}
                                                              for m in e["modelos"]]} for e in base["estrategias"]]}
            self.assertFalse([m for e in fab["estrategias"] for m in e["modelos"] if "arboles" in m])
            (D.modelos / "estrategias_fab.json").write_text(json.dumps(fab), encoding="utf-8")
            salidas = {}
            for nombre in ("base", "fab"):
                env = S.preparar(D, f"corrida_{nombre}", nombre)
                p = S.correr_mes(D, env, 202001)
                self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
                salidas[nombre] = (env / "output" / "churn_202001.csv").read_bytes()
            self.assertEqual(salidas["fab"], salidas["base"])
            # y uno que no dice ni árboles ni rondas se rechaza al preparar, antes de copiar nada
            mal = {**fab, "estrategias": [{k: v for k, v in e.items() if k != "rondas"} for e in fab["estrategias"]]}
            (D.modelos / "estrategias_mal.json").write_text(json.dumps(mal), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no dice cuántos árboles"):
                S.preparar(D, "corrida_mal", "mal")
            self.assertEqual(list((D.entornos / "corrida_mal" / "modelos").iterdir()), [])


class TestPredeterminadoCf01M25(unittest.TestCase):
    """Tarea 3.2: los escenarios de los requisitos «Catálogo predeterminado respaldado» y «Cambio de predeterminado
    sin efecto hacia atrás», con datos sintéticos (pruebas/sinteticos_reajuste.py) y el código real de
    preparar_ejecucion y mensual. Los nombres cf01 y cf01_m25 apuntan a dos catálogos sintéticos distintos."""

    @classmethod
    def setUpClass(cls):
        from pruebas import sinteticos_reajuste as S
        cls.S = S
        cls.tmp = tempfile.TemporaryDirectory()
        cls.D = S.datos(Path(cls.tmp.name) / "datos")
        base = json.loads((cls.D.modelos / "estrategias_base.json").read_text(encoding="utf-8"))
        nuevo = {**base, "nombre": "m25_sintetico",   # otro catálogo: otro corte en el binario
                 "estrategias": [{**base["estrategias"][0], "corte": {**base["estrategias"][0]["corte"], "fraccion": 0.08}},
                                 base["estrategias"][1]]}
        (cls.D.modelos / "estrategias_m25.json").write_text(json.dumps(nuevo), encoding="utf-8")
        cls.nombres = {"cf01": cls.D.modelos / "estrategias_base.json", "cf01_m25": cls.D.modelos / "estrategias_m25.json"}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def preparar(self, nombre, catalogo=None, activo=None):
        from pipeline_competencia02 import catalogo as K
        from pipeline_competencia02 import preparar_ejecucion as PE
        cats = {n: {**K.CATALOGOS[n], "archivo": a} for n, a in self.nombres.items()}
        with mock.patch.dict(K.CATALOGOS, cats), mock.patch.object(PE, "RUTAS", self.D), \
                mock.patch.object(K, "PREDICTORES", self.D.modelos / "predictores.json"), \
                mock.patch.object(K, "ACTIVO", activo or K.ACTIVO):
            return PE.crear(nombre, 201912, catalogo)

    def entorno(self, env):
        return json.loads((env / "entorno.json").read_text(encoding="utf-8"))

    def salida(self, env, mes=202001):
        p = self.S.correr_mes(self.D, env, mes)
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
        return (env / "output" / f"churn_{mes}.csv").read_bytes()

    def test_cf01_m25_y_cf01_siguen_disponibles(self):
        # hasta el 7-dic esta prueba exigía K.ACTIVO == "cf01_m25"; desde la tarea 9.1 de todos-los-meses el activo es
        # cf01_m25_t10_rj (pruebas/test_todos_los_meses.py) y cf01_m25 y cf01 se piden por nombre
        from pipeline_competencia02 import catalogo as K
        self.assertTrue(K.archivo("cf01_m25").exists())
        self.assertTrue(K.archivo("cf01").exists())
        self.assertNotIn("ACTIVO", K.CATALOGOS["cf01_m25"]["estado"])
        self.assertNotIn("ACTIVO,", K.CATALOGOS["cf01"]["estado"])

    def test_carpeta_nueva_sin_pedir_catalogo(self):
        env = self.preparar("sin_catalogo", activo="cf01_m25")   # el mecanismo de activar-cf01-m25
        cfg = self.entorno(env)
        self.assertEqual(cfg["catalogo"]["nombre"], "cf01_m25")
        self.assertEqual(cfg["catalogo"]["sha256"], sha256(self.nombres["cf01_m25"]))

    def test_carpeta_preparada_antes_y_cf01_pedido_por_nombre(self):
        antes = self.preparar("antes_del_cambio", activo="cf01")   # sin catálogo, cuando el activo era cf01
        por_nombre = self.preparar("cf01_por_nombre", catalogo="cf01")
        nueva = self.preparar("activo_nuevo", activo="cf01_m25")
        for env in (antes, por_nombre):
            self.assertEqual(self.entorno(env)["catalogo"]["nombre"], "cf01")
            self.assertEqual(self.entorno(env)["catalogo"]["sha256"], sha256(self.nombres["cf01"]))
        a, b, c = self.salida(antes), self.salida(por_nombre), self.salida(nueva)
        self.assertEqual(a, b)   # las mismas salidas que antes del cambio
        self.assertNotEqual(a, c)   # y el activo nuevo es otro catálogo (si no, la prueba no distingue nada)


if __name__ == "__main__":
    unittest.main()
