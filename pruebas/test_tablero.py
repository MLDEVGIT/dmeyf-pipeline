"""Tablero (pipeline_competencia02/tablero.py) en el Postgres local: avisos en la misma transacción, lista cerrada de
campos del tablero público y direcciones del servidor."""
import json
import os
import threading
import unittest
import time
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

from pipeline_competencia02 import registro as R
from pipeline_competencia02 import tablero as T
from pruebas.test_registro import URL, base_local, hay_base_local

PROHIBIDO = ("quien", "maquina", "traza", "error", "latido")


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestTablero(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.esquema = f"pruebas_tab{os.getpid()}"
        cls.admin = base_local()
        R.migrar(cls.admin, cls.esquema)
        cur = cls.admin.cursor()
        e = cls.esquema
        cur.execute(f"INSERT INTO {e}.corrida (tipo, mes, estado, quien, maquina, pid, motivo) VALUES "
                    f"('mensual', 202003, 'fallida', 'agustina@gmail.com', 'dmeyf-vm-1', 1, "
                    f"'ValueError(cliente 29183 repetido)') RETURNING id")
        cls.corrida = cur.fetchone()[0]
        cur.execute(f"INSERT INTO {e}.etapa (corrida_id, orden, nombre, estado, error, traza) VALUES "
                    f"(%s, 1, 'validacion', 'fallida', 'cliente 29183 repetido', 'Traceback …')", (cls.corrida,))
        for nivel, msg in (("info", "[validacion] empieza"), ("error", "numero_de_cliente 29183 repetido"),
                           ("info", "inferencia: bloque 3, 49152 clientes")):
            cur.execute(f"INSERT INTO {e}.evento (corrida_id, etapa, nivel, mensaje) VALUES (%s, 'validacion', %s, %s)",
                        (cls.corrida, nivel, msg))
        cls.admin.commit()
        with mock.patch.dict(os.environ, {"DMEYF_PG_URL": URL}):
            cls.base = T.Base()

    @classmethod
    def tearDownClass(cls):
        cls.base.con.close()
        cur = cls.admin.cursor()
        cur.execute(f"DROP SCHEMA {cls.esquema} CASCADE")
        cls.admin.commit()
        cls.admin.close()

    def test_aviso_solo_si_la_transaccion_se_confirma(self):
        oyente = base_local()
        oyente.autocommit = True
        oyente.cursor().execute("LISTEN registro")
        cur = self.admin.cursor()
        cur.execute(f"INSERT INTO {self.esquema}.evento (corrida_id, nivel, mensaje) VALUES (%s, 'info', 'deshecho')",
                    (self.corrida,))
        self.admin.rollback()
        cur.execute(f"INSERT INTO {self.esquema}.evento (corrida_id, nivel, mensaje) VALUES (%s, 'info', 'confirmado')",
                    (self.corrida,))
        self.admin.commit()
        oyente.cursor().execute("SELECT 1")
        avisos = [json.loads(n[2]) for n in oyente.notifications]
        oyente.close()
        self.assertEqual(len(avisos), 1)
        self.assertEqual((avisos[0]["esquema"], avisos[0]["tabla"], avisos[0]["corrida_id"]),
                         (self.esquema, "evento", self.corrida))

    def test_publico_lista_cerrada(self):
        local = T.estado(self.base, self.esquema, None, publico=False)
        publico = T.estado(self.base, self.esquema, None, publico=True)
        self.assertIn("quien", local["corridas"][0])
        texto = json.dumps(publico, default=T._json)

        def claves(o):
            if isinstance(o, dict):
                return set(o) | {k for v in o.values() for k in claves(v)}
            if isinstance(o, list):
                return {k for v in o for k in claves(v)}
            return set()
        self.assertEqual(claves(publico) & set(PROHIBIDO), set())
        self.assertNotIn("29183", texto)                  # ningún número de cliente, ni en errores ni en eventos
        self.assertNotIn("agustina", texto)
        self.assertNotIn("dmeyf-vm-1", texto)
        self.assertEqual([v["mensaje"] for v in publico["eventos"]],
                         ["[validacion] empieza", "inferencia: bloque 3, 49152 clientes"])

    def test_importancia_con_campos_nombrados(self):
        cur = self.admin.cursor()
        cur.execute(f"INSERT INTO {self.esquema}.h_importancia VALUES ('ab' || repeat('0', 62), 'tc01', 'binario', 1, "
                    f"'ctrx_quarter', 123.4, 0.2, 5) ON CONFLICT DO NOTHING")
        self.admin.commit()
        imp = T.estado(self.base, self.esquema, None, publico=True)["importancia"]
        self.assertEqual([(x["variable"], x["semillas"]) for x in imp], [("ctrx_quarter", 5)])
        self.assertEqual(set(imp[0]), {"catalogo_sha256", "catalogo", "estrategia", "puesto", "variable",
                                       "ganancia_lgbm", "proporcion", "semillas"})

    def test_resumen_marca_un_respaldo_fallido(self):
        cur = self.admin.cursor()
        cur.execute(f"INSERT INTO {self.esquema}.etapa (corrida_id, orden, nombre, estado, error) VALUES "
                    f"(%s, 13, 'respaldo', 'fallida', 'bucket inalcanzable')", (self.corrida,))
        self.admin.commit()
        r = T.estado(self.base, self.esquema, None, publico=True)["resumen"]["ultimo_respaldo"]
        self.assertEqual((r["mes"], r["nombre"], r["estado"]), (202003, "respaldo", "fallida"))

    def test_direcciones(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, True, [self.esquema]))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            raiz = f"http://127.0.0.1:{srv.server_address[1]}"
            self.assertIn(b"<!doctype html>", urllib.request.urlopen(raiz + "/").read())
            self.assertEqual(json.loads(urllib.request.urlopen(raiz + "/api/entornos").read()), [self.esquema])
            d = json.loads(urllib.request.urlopen(f"{raiz}/api/estado?entorno={self.esquema}").read())
            self.assertEqual(d["corrida"], self.corrida)
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(f"{raiz}/api/estado?entorno=produccion")   # fuera de la lista: 404
        finally:
            srv.shutdown()

    def test_reconecta_si_la_base_se_reinicio(self):
        # 1-dic: tras reiniciar Cloud SQL el tablero quedaba en 500: su conexión de consultas había muerto
        with mock.patch.dict(os.environ, {"DMEYF_PG_URL": URL}):
            self.base.con.close()                                 # la conexión murió (reinicio de la base)
            filas = self.base.consultar("SELECT 1 AS uno")
        self.assertEqual(filas, [{"uno": 1}])

    def test_error_de_sql_no_reconecta(self):
        # un error de SQL o de permisos se informa tal cual: reconectar en cada pedido no lo arregla
        con = self.base.con
        with self.assertRaises(Exception):
            self.base.consultar("SELECT * FROM tabla_que_no_existe")
        self.assertIs(self.base.con, con)

    def test_conexion_de_eventos_se_cierra_sola(self):
        # una conexión huérfana (navegador que se fue detrás del proxy) no puede ocupar un lugar más que el máximo
        srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, True, [self.esquema]))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with mock.patch.object(T, "DURACION_MAX_SSE_S", 0.5):
                t = time.monotonic()
                r = urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/eventos?entorno="
                                           f"{self.esquema}", timeout=10)
                cuerpo = r.read()                           # termina cuando el servidor cierra
                self.assertLess(time.monotonic() - t, 5)
                self.assertIn(b"retry: 2000", cuerpo)
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
