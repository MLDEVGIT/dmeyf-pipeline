"""cierres-de-la-v7, tareas 1.1 y 1.5: scripts/leer_cierres_v7.py (sin red: registros y reportes de ejemplo) y
scripts/verificar_cierres_v7.py (las cifras de docs/tiempos.md y del § 48 contra resultados/cierres_v7.json)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]


def cargar(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, RAIZ / "scripts" / f"{nombre}.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


L = cargar("leer_cierres_v7")
B = L.BUCKET


def registro(segundos: float) -> bytes:
    return (f"00:12:20 [publicacion] completada en 0.117 s\n00:12:23 [{L.ETAPA}] empieza\n"
            f"00:12:25 [{L.ETAPA}] completada en {segundos} s\n00:12:30 [respaldo] completada en 4.4 s\n").encode()


def reporte(jaccard: float) -> bytes:
    return json.dumps({"salida_de": {"origen": "reajuste",
                                     "coincidencia_con_la_sustituta": {"jaccard": jaccard}}}).encode()


def bucket_de_ejemplo(sin_v6: tuple[int, ...] = (), dos_v7: tuple[int, ...] = ()) -> dict[str, bytes]:
    objetos = {}
    for mes in L.MESES:
        if mes not in sin_v6:
            objetos[f"{B}/archivo/produccion-v6/registro/log_{mes}_20261207T001024_1.txt"] = registro(1.0)
        objetos[f"{B}/entornos/produccion/registro/log_{mes}_20261207T204822_2.txt"] = registro(1.5)
        objetos[f"{B}/entornos/produccion/registro/log_{mes}_20261207T204822_2_reajuste.txt"] = b"[reajuste] ...\n"
        if mes in dos_v7:
            objetos[f"{B}/entornos/produccion/registro/log_{mes}_20261207T230000_3.txt"] = registro(9.0)
        objetos[f"{B}/entornos/produccion/diagnosticos/{mes}/reporte.json"] = reporte(
            float(L.JACCARD_PLAN_48[mes].replace(",", ".")))
    return objetos


def armar(objetos: dict[str, bytes]) -> dict:
    """El resumen con un bucket falso: `listar` resuelve el comodín del patrón y `leer` devuelve los bytes."""
    import fnmatch
    return L.resumen(lambda patron: sorted(r for r in objetos if fnmatch.fnmatch(r, patron)), objetos.__getitem__)


class TestFuncionesPuras(unittest.TestCase):
    def test_log_principal(self):
        nombres = ["gs://b/registro/log_202001_20261207T204822_20390.txt",
                   "gs://b/registro/log_202001_20261207T204822_20390_reajuste.txt",
                   "gs://b/registro/log_202002_20261207T205539_25763.txt"]
        self.assertEqual(L.log_principal(nombres, 202001), nombres[0])   # el `_reajuste` no cuenta
        self.assertIsNone(L.log_principal(nombres, 202003))
        with self.assertRaises(ValueError):
            L.log_principal(nombres + ["gs://b/registro/log_202001_20261208T000000_1.txt"], 202001)

    def test_duracion_etapa(self):
        self.assertEqual(L.duracion_etapa(registro(1.367).decode()), 1.367)
        self.assertIsNone(L.duracion_etapa("[respaldo] completada en 4.4 s\n"))
        with self.assertRaises(ValueError):
            L.duracion_etapa(registro(1.0).decode() * 2)

    def test_jaccard_y_coincide(self):
        self.assertEqual(L.jaccard(json.loads(reporte(0.85958))), 0.85958)
        self.assertIsNone(L.jaccard({"salida_de": {"origen": "sustituta"}}))
        self.assertTrue(L.coincide(0.85958, "0,860"))     # redondea a la cifra de tres decimales
        self.assertTrue(L.coincide(0.75843, "0,758"))
        self.assertFalse(L.coincide(0.7586, "0,758"))
        self.assertTrue(L.coincide(0.811351, "0,811351"))
        self.assertFalse(L.coincide(0.811352, "0,811351"))


class TestResumen(unittest.TestCase):
    def test_completo(self):
        objetos = bucket_de_ejemplo()
        r = armar(objetos)
        self.assertEqual(r["faltantes"], [])
        self.assertTrue(r["todos_coinciden"])
        m = r["meses"]["202001"]
        self.assertEqual(m["agregados_y_reporte_s"], {"v6": 1.0, "v7": 1.5})
        self.assertEqual(m["diferencia_s"], 0.5)
        self.assertEqual(m["sobra_s"], round(900 - L.PARED_V7_S[202001], 1))
        ruta = m["fuentes"]["v7"]["ruta"]
        self.assertFalse(ruta.endswith("_reajuste.txt"))
        self.assertEqual(m["fuentes"]["v7"]["sha256"], hashlib.sha256(objetos[ruta]).hexdigest())
        self.assertIn("jaccard_v7", m["fuentes"])
        self.assertEqual(r["meses"]["202002"]["sobra_s"], 449.7)   # pared sin anotar: la duración del registro

    def test_mes_sin_registro_no_es_cero(self):
        r = armar(bucket_de_ejemplo(sin_v6=(202003,)))
        m = r["meses"]["202003"]
        self.assertEqual(m["agregados_y_reporte_s"]["v6"], L.SIN_REGISTRO)
        self.assertEqual(m["diferencia_s"], L.SIN_REGISTRO)
        self.assertNotIn("v6", m["fuentes"])
        self.assertEqual(r["faltantes"], ["202003 v6: sin registro"])

    def test_dos_registros_principales_es_error(self):
        with self.assertRaises(ValueError):
            armar(bucket_de_ejemplo(dos_v7=(202005,)))

    def test_jaccard_que_no_coincide(self):
        objetos = bucket_de_ejemplo()
        objetos[f"{B}/entornos/produccion/diagnosticos/202006/reporte.json"] = reporte(0.7095)
        r = armar(objetos)
        self.assertFalse(r["meses"]["202006"]["coincide"])
        self.assertFalse(r["todos_coinciden"])


class TestCifrasEscritas(unittest.TestCase):
    """docs/tiempos.md y el § 48 contra resultados/cierres_v7.json; falla si se cambia una cifra del documento."""

    def setUp(self):
        self.V = cargar("verificar_cierres_v7")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        for rel in ("docs/tiempos.md", "docs/PLAN_PRUEBAS.md", self.V.ARCHIVO):
            (self.raiz / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(RAIZ / rel, self.raiz / rel)

    def cambiar(self, rel: str, viejo: str, nuevo: str):
        p = self.raiz / rel
        texto = p.read_text(encoding="utf-8")
        self.assertIn(viejo, texto)
        p.write_text(texto.replace(viejo, nuevo, 1), encoding="utf-8")

    def correr(self) -> int:
        with mock.patch.object(self.V, "RAIZ", self.raiz), mock.patch("builtins.print"):
            return self.V.main()

    def test_coinciden(self):
        self.assertEqual(self.correr(), 0)

    def test_falla_con_una_cifra_de_tiempos_cambiada(self):
        self.cambiar("docs/tiempos.md", "| 202006 | 1,748 |", "| 202006 | 1,749 |")
        self.assertEqual(self.correr(), 1)

    def test_falla_con_un_jaccard_del_plan_cambiado(self):
        self.cambiar("docs/PLAN_PRUEBAS.md", "0,758430", "0,758431")
        self.assertEqual(self.correr(), 1)


if __name__ == "__main__":
    unittest.main()
