"""Tablero (pipeline_competencia02/tablero/servidor.py) en el Postgres local: avisos en la misma transacción, lista cerrada de
campos del tablero público y direcciones del servidor."""
import json
import os
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

from pipeline_competencia02 import acceso as A
from pipeline_competencia02 import registro as R
from pipeline_competencia02.tablero import servidor as T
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
        srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, True))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            raiz = f"http://127.0.0.1:{srv.server_address[1]}"
            self.assertIn(b"<!doctype html>", urllib.request.urlopen(raiz + "/").read())
            self.assertIn(self.esquema, json.loads(urllib.request.urlopen(raiz + "/api/entornos").read()))
            d = json.loads(urllib.request.urlopen(f"{raiz}/api/estado?entorno={self.esquema}").read())
            self.assertEqual(d["corrida"], self.corrida)
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(f"{raiz}/api/estado?entorno=no_existe")   # sin registro: 404
        finally:
            srv.shutdown()



@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestEntornos(unittest.TestCase):
    """Sin lista configurada: el tablero muestra los esquemas que su rol puede leer, y el permiso lo da `migrar`."""

    @classmethod
    def setUpClass(cls):
        n = os.getpid()
        cls.viejo, cls.nuevo, cls.propio = f"tent_viejo{n}", f"tent_nuevo{n}", f"pruebas_tent{n}"
        cls.usuario = f"t_tablero{n}"
        cls.admin = base_local()
        A.preparar_roles(cls.admin)
        for e in (cls.viejo, cls.nuevo):
            A.preparar_entorno(cls.admin, e)   # dueño operador: un entorno compartido
            R.migrar(cls.admin, e)             # migrar le da la lectura al rol tablero
        R.migrar(cls.admin, cls.propio)        # el de un integrante: sin permiso para el tablero
        cur = cls.admin.cursor()
        for e, inicio in ((cls.viejo, "2026-11-01"), (cls.nuevo, "2026-11-30"), (cls.propio, "2026-12-01")):
            cur.execute(f"INSERT INTO {e}.corrida (tipo, mes, estado, inicio, quien, maquina, pid) VALUES "
                        f"('mensual', 202001, 'completada', %s, 'x', 'x', 1)", (inicio,))
        cur.execute(f"CREATE ROLE {cls.usuario} LOGIN PASSWORD 'clave'")
        A.dar_acceso_tablero(cls.admin, cls.usuario)
        cls.admin.commit()
        url = URL.replace("://dmeyf:dmeyf@", f"://{cls.usuario}:clave@")
        with mock.patch.dict(os.environ, {"DMEYF_PG_URL": url}):
            cls.base = T.Base()

    @classmethod
    def tearDownClass(cls):
        cls.base.con.close()
        cur = cls.admin.cursor()
        for e in (cls.viejo, cls.nuevo, cls.propio):
            cur.execute(f"DROP SCHEMA {e} CASCADE")
        cur.execute(f"DROP OWNED BY {cls.usuario}")
        cur.execute(f"DROP ROLE {cls.usuario}")
        cls.admin.commit()
        cls.admin.close()

    def test_entornos_por_permiso_el_mas_reciente_primero(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, True))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            raiz = f"http://127.0.0.1:{srv.server_address[1]}"
            lista = json.loads(urllib.request.urlopen(raiz + "/api/entornos").read())
            nuestros = [e for e in lista if e in (self.viejo, self.nuevo, self.propio)]
            self.assertEqual(nuestros, [self.nuevo, self.viejo])
            d = json.loads(urllib.request.urlopen(f"{raiz}/api/estado?entorno={self.nuevo}").read())
            self.assertEqual(d["entorno"], self.nuevo)
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(f"{raiz}/api/estado?entorno={self.propio}")
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
