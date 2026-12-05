"""activar-cf01-m25: el resumen del ensayo no trae ninguna ganancia (tarea 1.2, decisión 5) y scripts/activar_vm.sh
llama lo que dice, con python y gcloud falsos que solo anotan cómo los llamaron."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
