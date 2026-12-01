"""5.8: con registro en la base, el estado de los meses sale de la base y no de registro/meses/ (que se sigue
escribiendo para el modo sin base y el reporte guardado). Cada regla de la admisión de `mensual`, con la carpeta en
desacuerdo con la base: gana la base. (El mes fuera de orden lo decide la historia de la carpeta, que es dato y no
registro: test_operacion.py::test_mes_fuera_de_orden.)"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import psutil

from pipeline_competencia02 import comun as C
from pipeline_competencia02 import estado_mes as EM
from pipeline_competencia02 import mensual
from pipeline_competencia02 import registro as R
from pipeline_competencia02.registro_corrida import RegistroCorrida, meses_completados, meses_con_intentos
from pruebas.test_registro import URL, base_local, hay_base_local


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestEstadoEnLaBase(unittest.TestCase):
    def setUp(self):
        self.esquema = f"pruebas_eb{os.getpid()}"
        self.admin = base_local()
        R.migrar(self.admin, self.esquema)
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        for d in ("input", "output", "historia", "registro/meses", "diagnosticos", "tmp", "modelos"):
            (self.raiz / d).mkdir(parents=True)
        (self.raiz / "entorno.json").write_text(json.dumps({
            "nombre": "eb", "historia": {"meses": {"202001": "x"}}, "catalogo": {"sha256": "c" * 64},
            "registro": {"esquema": self.esquema}}))
        self.env = mock.patch.dict(os.environ, {"DMEYF_PG_URL": URL, "DMEYF_PG_INTENTOS": "1"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()
        self.admin.rollback()
        cur = self.admin.cursor()
        cur.execute(f"DROP SCHEMA IF EXISTS {self.esquema} CASCADE")
        self.admin.commit()
        self.admin.close()

    def corrida(self, mes, estado):
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=mes, estado=estado)
        return reg

    def archivo_mes(self, mes, estado):
        (self.raiz / "registro" / "meses" / f"{mes}.json").write_text(
            json.dumps({"mes": mes, "estado": estado, "ejecucion": "vieja", "intentos": [{"estado": estado}]}))

    def correr(self, mes):
        return mensual.main(["--ejecucion", str(self.raiz), "--mes", str(mes)])

    def ultima(self, mes):
        cur = self.admin.cursor()
        self.admin.rollback()
        cur.execute(f"SELECT estado, motivo FROM {self.esquema}.corrida WHERE mes = %s ORDER BY id DESC LIMIT 1", (mes,))
        return cur.fetchone()

    def test_consultas_de_estado(self):
        self.corrida(202002, "completada").con.close()
        self.corrida(202003, "interrumpida").con.close()
        self.corrida(202004, "rechazada").con.close()
        con = base_local()
        R.usar_esquema(con, self.esquema)
        self.assertEqual(set(meses_completados(con)), {202002})
        self.assertEqual(meses_con_intentos(con), {202002, 202003})   # la rechazada no fue admitida
        con.close()

    def test_mes_completado_en_la_base_sin_archivo_se_rechaza(self):
        self.corrida(202003, "completada").con.close()
        self.assertEqual(self.correr(202003), C.EXIT_DUPLICADO)
        estado, motivo = self.ultima(202003)
        self.assertEqual(estado, "rechazada")
        self.assertIn("según la base", motivo)
        self.assertFalse((self.raiz / "registro" / "meses" / "202003.json").exists())   # no tocó el archivo del mes

    def test_previo_completado_en_archivo_pero_no_en_la_base_se_rechaza(self):
        self.corrida(202002, "completada").con.close()
        self.corrida(202003, "interrumpida").con.close()
        self.archivo_mes(202003, "completado")               # el archivo dice completado; la base, interrumpida
        self.assertEqual(self.correr(202004), C.EXIT_DUPLICADO)
        self.assertIn("[202003]", self.ultima(202004)[1])

    def test_previos_sin_completar_con_la_base(self):
        env = SimpleNamespace(raiz=self.raiz, cfg={"historia": {"meses": {"202001": "x"}}})
        self.archivo_mes(202002, "fallido")                  # sin base, el archivo lo marcaría pendiente
        self.assertEqual(EM.previos_sin_completar(env, 202003), [202002])
        self.assertEqual(EM.previos_sin_completar(env, 202003, ({202002}, {202002})), [])
        self.assertEqual(EM.previos_sin_completar(env, 202003, ({202002}, set())), [202002])

    def test_candado_de_archivo_no_decide(self):
        # un .lock de un proceso vivo (este) sin corrida en curso en la base: la admisión pasa y la corrida empieza
        yo = psutil.Process()
        (self.raiz / "registro" / "meses" / "202002.lock").write_text(
            json.dumps({"pid": os.getpid(), "creado": yo.create_time(), "ejecucion": "otra"}))
        codigo = self.correr(202002)                         # falla después (no hay entrada), pero fue admitida
        self.assertNotEqual(codigo, C.EXIT_DUPLICADO)
        self.assertEqual(self.ultima(202002)[0], "fallida")

    def test_esquema_sin_migraciones_se_rechaza_con_codigo_4(self):
        cur = self.admin.cursor()
        cur.execute(f"CREATE SCHEMA {self.esquema}_vacio")
        self.admin.commit()
        try:
            cfg = json.loads((self.raiz / "entorno.json").read_text())
            cfg["registro"]["esquema"] = f"{self.esquema}_vacio"
            (self.raiz / "entorno.json").write_text(json.dumps(cfg))
            with self.assertLogs("pipeline_competencia02.mensual", "ERROR") as logs:
                self.assertEqual(self.correr(202002), C.EXIT_DUPLICADO)   # antes: traza sin capturar, código 1
            self.assertIn("registro migrar", "\n".join(logs.output))
            self.assertEqual(list((self.raiz / "registro" / "meses").iterdir()), [])
        finally:
            cur.execute(f"DROP SCHEMA {self.esquema}_vacio CASCADE")
            self.admin.commit()

    def test_base_que_se_corta_al_abrir_la_corrida_da_codigo_5(self):
        with mock.patch.object(mensual.RegistroCorrida, "abrir", side_effect=ConnectionError("network error")):
            self.assertEqual(self.correr(202002), C.EXIT_BASE_INALCANZABLE)
        self.assertEqual(list((self.raiz / "registro" / "meses").iterdir()), [])

    def test_corrida_en_curso_en_la_base_se_rechaza_sin_tocar_archivos(self):
        otra = self.corrida(202002, "en_curso")               # este mismo proceso, vivo: no se marca interrumpida
        self.assertEqual(self.correr(202002), C.EXIT_DUPLICADO)
        self.assertEqual(self.ultima(202002)[0], "rechazada")
        self.assertEqual(list((self.raiz / "registro" / "meses").iterdir()), [])
        otra.con.close()


if __name__ == "__main__":
    unittest.main()
