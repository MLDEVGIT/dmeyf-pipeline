"""Tablero (pipeline_competencia02/tablero/servidor.py) en el Postgres local: avisos en la misma transacción, lista cerrada de
campos del tablero público en todas las direcciones, el reporte publicado leído por generación, entornos por permiso y
(con Chrome) las mismas cifras en la página en vivo que en el reporte guardado."""
import json
import os
import re
import subprocess
import tempfile
import threading
import unittest
import time
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from pipeline_competencia02 import acceso as A
from pipeline_competencia02 import registro as R
from pipeline_competencia02.tablero import servidor as T
from pipeline_competencia02 import reporte_html as H
from pruebas.test_registro import URL, base_local, hay_base_local
from pruebas.test_reporte_tablero import CHROME, NODE, ejecucion_con_calidad

NAVEGADOR = Path(__file__).with_name("navegador.js")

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
        # una corrida liberada a mano: el motivo dice quién la liberó y en qué máquina (registro_corrida.liberar)
        cur.execute(f"INSERT INTO {e}.corrida (tipo, mes, estado, quien, maquina, pid, motivo) VALUES "
                    f"('mensual', 202003, 'reemplazada', 'agustina@gmail.com', 'dmeyf-vm-1', 1, "
                    f"'liberada por agustina@gmail.com: colgada en vm dmeyf-vm-1')")
        cur.execute(f"INSERT INTO {e}.corrida (tipo, mes, estado, quien, maquina, pid, motivo) VALUES "
                    f"('mensual', 202003, 'fallida', 'agustina@gmail.com', 'dmeyf-vm-1', 1, "
                    f"'ValueError(cliente 29183 repetido)') RETURNING id")
        cls.corrida = cur.fetchone()[0]
        cur.execute(f"INSERT INTO {e}.etapa (corrida_id, orden, nombre, estado, error, traza) VALUES "
                    f"(%s, 1, 'validacion', 'fallida', 'cliente 29183 repetido', 'Traceback …')", (cls.corrida,))
        for nivel, msg in (("info", "[validacion] empieza"), ("error", "numero_de_cliente 29183 repetido"),
                           # el formato real con el que mensual anota una etapa fallida (mensual.Oyente)
                           ("error", "[validacion] fallida en 1.2 s: ValueError('numero_de_cliente 29183 repetido')"),
                           ("info", "inferencia: bloque 3, 49152 clientes")):
            cur.execute(f"INSERT INTO {e}.evento (corrida_id, etapa, nivel, mensaje) VALUES (%s, 'validacion', %s, %s)",
                        (cls.corrida, nivel, msg))
        cls.admin.commit()
        with mock.patch.dict(os.environ, {"DMEYF_PG_URL": URL}):
            cls.base = T.Base()
        # el reporte publicado del entorno, como lo deja `respaldo` en el bucket: <esquema>/index.html
        cls.tmp = tempfile.TemporaryDirectory()
        cls.carpeta = Path(cls.tmp.name) / "ejecucion"
        ejecucion_con_calidad(cls.carpeta)   # con los bloques de calidad (graficos-de-calidad), para comparar también esos
        cls.guardado = H.generar(cls.carpeta)
        cls.reportes = Path(cls.tmp.name) / "bucket"
        (cls.reportes / cls.esquema).mkdir(parents=True)
        (cls.reportes / cls.esquema / "index.html").write_bytes(cls.guardado.read_bytes())

    @classmethod
    def tearDownClass(cls):
        cls.base.con.close()
        cls.tmp.cleanup()
        cur = cls.admin.cursor()
        cur.execute(f"DROP SCHEMA {cls.esquema} CASCADE")
        cls.admin.commit()
        cls.admin.close()

    def levantar(self, publico: bool, reportes: T.Reportes):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, publico, reportes))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_address[1]}"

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
                         ["[validacion] empieza", "[validacion] fallida en 1.2 s:", "inferencia: bloque 3, 49152 clientes"])
        self.assertEqual({c["motivo"] for c in publico["corridas"]}, {None})

    def test_importancia_con_campos_nombrados(self):
        cur = self.admin.cursor()
        cur.execute(f"INSERT INTO {self.esquema}.h_importancia VALUES ('ab' || repeat('0', 62), 'tc01', 'binario', 1, "
                    f"'ctrx_quarter', 123.4, 0.2, 5) ON CONFLICT DO NOTHING")
        self.admin.commit()
        imp = T.estado(self.base, self.esquema, None, publico=True)["importancia"]
        self.assertEqual([(x["variable"], x["semillas"]) for x in imp], [("ctrx_quarter", 5)])
        self.assertEqual(set(imp[0]), {"catalogo_sha256", "catalogo", "estrategia", "puesto", "variable",
                                       "ganancia_lgbm", "proporcion", "semillas"})

    def test_respaldos_con_el_ultimo_fallido_primero(self):
        cur = self.admin.cursor()
        cur.execute(f"INSERT INTO {self.esquema}.etapa (corrida_id, orden, nombre, estado, error) VALUES "
                    f"(%s, 13, 'respaldo', 'fallida', 'bucket inalcanzable')", (self.corrida,))
        self.admin.commit()
        r = T.estado(self.base, self.esquema, None, publico=True)["respaldos"][0]   # logica.ultimoRespaldo lo marca
        self.assertEqual((r["mes"], r["nombre"], r["estado"]), (202003, "respaldo", "fallida"))

    def test_reporte_desde_la_carpeta_por_generacion(self):
        rep = T.Reportes(str(self.reportes))
        raiz = self.levantar(True, rep)
        r = json.loads(urllib.request.urlopen(f"{raiz}/api/reporte?entorno={self.esquema}").read())
        self.assertTrue(r["disponible"])
        self.assertEqual([m["mes"] for m in r["datos"]["meses"]], [202001, 202002, 202003])
        self.assertEqual(r["datos"], json.loads(json.dumps(H.datos(self.carpeta) | {"generado": r["datos"]["generado"]})))
        e = json.loads(urllib.request.urlopen(f"{raiz}/api/estado?entorno={self.esquema}").read())
        self.assertEqual(e["reporte_generacion"], r["generacion"])
        urllib.request.urlopen(f"{raiz}/api/reporte?entorno={self.esquema}").read()
        self.assertEqual(rep.bajadas, 1)   # misma generación: no se vuelve a leer
        archivo = self.reportes / self.esquema / "index.html"
        contenido = archivo.read_bytes()
        archivo.unlink()
        try:
            r = json.loads(urllib.request.urlopen(f"{raiz}/api/reporte?entorno={self.esquema}").read())
            self.assertEqual(r["disponible"], False)
            self.assertIn("sin reporte publicado", r["motivo"])
            e = json.loads(urllib.request.urlopen(f"{raiz}/api/estado?entorno={self.esquema}").read())
            self.assertIsNone(e["reporte_generacion"])
            self.assertEqual(e["corrida"], self.corrida)   # las corridas siguen andando
        finally:
            archivo.write_bytes(contenido)

    def test_reporte_sin_datos_no_se_vuelve_a_bajar(self):
        """Una copia del formato viejo (sin <script id="datos">): no disponible, y se recuerda por generación."""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / self.esquema).mkdir()
            (Path(d) / self.esquema / "index.html").write_text("<!doctype html><p>formato viejo</p>", encoding="utf-8")
            rep = T.Reportes(d)
            for _ in range(3):
                r = rep.leer(self.esquema)
            self.assertEqual(r, {"disponible": False, "motivo": "el reporte publicado no tiene datos incrustados"})
            self.assertEqual(rep.bajadas, 1)

    def test_publico_en_todas_las_direcciones(self):
        raiz = self.levantar(True, T.Reportes(str(self.reportes)))

        def claves(o):
            if isinstance(o, dict):
                return set(o) | {k for v in o.values() for k in claves(v)}
            if isinstance(o, list):
                return {k for v in o for k in claves(v)}
            return set()
        for d in ("/", "/api/entornos", f"/api/estado?entorno={self.esquema}",
                  f"/api/estado?entorno={self.esquema}&corrida={self.corrida}", f"/api/reporte?entorno={self.esquema}"):
            texto = urllib.request.urlopen(raiz + d).read().decode("utf-8")
            for prohibido in ("29183", "agustina", "dmeyf-vm-1", "@gmail"):
                self.assertNotIn(prohibido, texto, d)
            if d != "/":
                self.assertEqual(claves(json.loads(texto)) & set(PROHIBIDO), set(), d)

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
        srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, True))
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


    @unittest.skipUnless(CHROME and NODE, "sin Chrome o sin Node")
    def test_mismas_cifras_en_vivo_y_en_el_guardado(self):
        """Cada vista de meses, dibujada por la página en vivo (servidor + base + reporte publicado) y por el archivo
        guardado de la misma carpeta: lo que sale del reporte es idéntico; cambia solo lo que viene del registro."""
        raiz = self.levantar(True, T.Reportes(str(self.reportes)))
        for v in ("negocio", "modelo", "operacion"):
            # en vivo, cuando llegaron el reporte (filtros) y el estado del registro (franja)
            vivo = cuerpo_de_meses(navegar(f"{raiz}/#v={v}&entorno={self.esquema}", "document.querySelector('.filtros') && document.querySelector('.franja')"))
            guardado = cuerpo_de_meses(navegar(self.guardado.resolve().as_uri() + f"#v={v}", "document.querySelector('.filtros')"))
            self.assertGreater(len(guardado), 1000, v)
            self.assertEqual(vivo, guardado, v)
            if v == "modelo":   # los bloques de calidad están dentro de lo que se compara
                for t in ("Calidad de datos: variable × mes", "Ceros y faltantes del dataset entero",
                          "Variables con señales por mes", 'aria-label="PSI por variable 2020-03"',
                          "Deriva de las variables más importantes"):
                    self.assertIn(t, guardado)

    @unittest.skipUnless(CHROME and NODE, "sin Chrome o sin Node")
    def test_corridas_avanza_sin_recargar(self):
        """Una etapa que la corrida escribe en la base aparece en la pestaña Corridas abierta (NOTIFY → eventos →
        /api/estado), sin recargar la página."""
        with mock.patch.dict(os.environ, {"DMEYF_PG_URL": URL}):   # el hilo que escucha la base
            threading.Thread(target=self.base.escuchar, daemon=True).start()
        raiz = self.levantar(True, T.Reportes(str(self.reportes)))
        nombre = f"etapa_nueva_{os.getpid()}"
        p = subprocess.Popen([NODE, str(NAVEGADOR), CHROME, f"{raiz}/#v=corridas&entorno={self.esquema}",
                              "document.querySelector('.corridas details.etapa') && document.querySelector('#marca.vivo')",
                              f"document.body.innerText.includes('{nombre}')"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        try:
            self.assertEqual(p.stdout.readline().strip(), "LISTO")
            cur = self.admin.cursor()
            cur.execute(f"INSERT INTO {self.esquema}.etapa (corrida_id, orden, nombre, estado) VALUES "
                        f"(%s, 50, %s, 'en_curso')", (self.corrida, nombre))
            self.admin.commit()
            self.assertEqual(p.wait(timeout=60), 0, p.stderr.read())
        finally:
            p.kill()
            cur = self.admin.cursor()
            cur.execute(f"DELETE FROM {self.esquema}.etapa WHERE nombre = %s", (nombre,))
            self.admin.commit()

def navegar(url: str, condicion: str, condicion2: str | None = None) -> str:
    """El HTML de la página abierta en Chrome cuando se cumple la condición (pruebas/navegador.js)."""
    r = subprocess.run([NODE, str(NAVEGADOR), CHROME, url, condicion] + ([condicion2] if condicion2 else []),
                       capture_output=True, text=True,
                       encoding="utf-8", timeout=90)
    if r.returncode:
        raise RuntimeError(f"{url}: {r.stderr}")
    return r.stdout


def cuerpo_de_meses(texto: str) -> str:
    """Los filtros y la vista, hasta donde empiezan los bloques del registro (<!--en vivo-->)."""
    m = re.search(r'<div class="filtros">.*?(?=<!--en vivo-->)', texto, re.S)
    return m.group(0) if m else ""


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestEntornos(unittest.TestCase):
    """Sin lista configurada: el tablero muestra todos los esquemas con registro (compartidos y pruebas_<usuario>),
    porque el rol lee todo (pg_read_all_data)."""

    @classmethod
    def setUpClass(cls):
        n = os.getpid()
        cls.viejo, cls.nuevo, cls.propio = f"tent_viejo{n}", f"tent_nuevo{n}", f"pruebas_tent{n}"
        cls.usuario = f"t_tablero{n}"
        cls.admin = base_local()
        A.preparar_roles(cls.admin)
        for e in (cls.viejo, cls.nuevo):
            A.preparar_entorno(cls.admin, e)   # dueño operador: un entorno compartido
            R.migrar(cls.admin, e)
        R.migrar(cls.admin, cls.propio)        # el de un integrante: también se muestra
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

    @unittest.skipUnless(CHROME and NODE, "sin Chrome o sin Node")
    def test_cambiar_de_entorno_limpia_los_meses(self):
        """Los meses elegidos en un entorno no valen en otro: al cambiar en el selector, la URL queda con todos."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, True))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            raiz = f"http://127.0.0.1:{srv.server_address[1]}"
            elegir = (f"(window.__elegido || (window.__elegido = 1, (s => {{ s.value = '{self.nuevo}'; "
                      f"s.dispatchEvent(new Event('change', {{bubbles: true}})); }})("
                      f"document.querySelector('[data-ctl=entorno]')), false)) && "
                      f"location.hash.includes('entorno={self.nuevo}') && document.querySelector('#marca.vivo')")
            html = navegar(f"{raiz}/#v=negocio&m=202002&entorno={self.viejo}",
                           f"document.querySelector('[data-ctl=entorno] option') && location.hash.includes('m=202002')",
                           elegir)
            hash_ = re.search(r"^HASH (\S*)", html, re.M)
        finally:
            srv.shutdown()
        self.assertIsNotNone(hash_)
        self.assertIn("m=todos", hash_.group(1))
        self.assertIn(f"entorno={self.nuevo}", hash_.group(1))

    def test_un_esquema_raro_no_tira_la_lista(self):
        cur = self.admin.cursor()
        cur.execute('CREATE SCHEMA "Raro"')
        cur.execute('CREATE TABLE "Raro".corrida (x int)')   # nombre inválido y una `corrida` que no es la nuestra
        cur.execute(f"CREATE SCHEMA rara{os.getpid()}")
        cur.execute(f"CREATE TABLE rara{os.getpid()}.corrida (x int)")   # nombre válido, sin la columna inicio
        self.admin.commit()
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, True))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                lista = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/entornos").read())
            finally:
                srv.shutdown()
            self.assertIn(self.nuevo, lista)
            self.assertNotIn("Raro", lista)
            self.assertNotIn(f"rara{os.getpid()}", lista)
        finally:
            cur.execute('DROP SCHEMA "Raro" CASCADE')
            cur.execute(f"DROP SCHEMA rara{os.getpid()} CASCADE")
            self.admin.commit()

    def test_todos_los_entornos_el_mas_reciente_primero(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), T.servidor(self.base, True))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            raiz = f"http://127.0.0.1:{srv.server_address[1]}"
            lista = json.loads(urllib.request.urlopen(raiz + "/api/entornos").read())
            nuestros = [e for e in lista if e in (self.viejo, self.nuevo, self.propio)]
            self.assertEqual(nuestros, [self.propio, self.nuevo, self.viejo])   # todos, el más reciente primero
            d = json.loads(urllib.request.urlopen(f"{raiz}/api/estado?entorno={self.propio}").read())
            self.assertEqual(d["entorno"], self.propio)
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
