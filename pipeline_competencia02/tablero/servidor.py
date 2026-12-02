"""Servidor del tablero en vivo (design de tablero-unico): la misma página que el reporte guardado (pagina.py), con
dos fuentes, una por clase de dato.

  R (reporte por mes)  /api/reporte  el reporte ya publicado en el bucket (<esquema>/index.html), que armó
                                     reporte_html.datos() con los archivos de la carpeta de ejecución;
  E (en vivo)          /api/estado   el registro de la base: corridas, etapas, eventos, avisos, respaldos, mediciones
                                     eventuales e importancia de las variables.

Los cambios se empujan: la base emite NOTIFY en la misma transacción que escribe corrida, etapa o evento (migración
0003); un hilo del servidor escucha el canal `registro` y avisa a cada navegador por Server-Sent Events (/api/eventos).
La página pide /api/estado al abrir, al reconectar y con cada aviso, y /api/reporte solo cuando /api/estado informa
otra generación del objeto del bucket (vivo.js).

  python -m pipeline_competencia02.tablero [--puerto 8080] [--publico] [--reportes gs://<bucket> | <carpeta>]

Muestra todos los esquemas con registro (el rol `tablero` lee todo: pg_read_all_data; sin lista que mantener), con el
de la corrida más reciente primero. Que el público no vea datos por cliente lo aseguran las consultas fijas de acá y
la lista cerrada de campos, no la base.

El reporte se lee por generación (docs/nube.md § Caché del bucket público del reporte): primero los metadatos del
objeto, que no se cachean, y después el contenido de esa generación exacta. Sin credenciales: el bucket ya es
público. Con --reportes <carpeta>, la carpeta tiene <esquema>/index.html (pruebas y uso local sin red).

Con --publico (Cloud Run) cada dirección devuelve una lista cerrada de campos: sin quién corrió, la máquina, trazas ni
textos de error (pueden nombrar un cliente), y de los eventos solo los de forma conocida. El reporte no se vuelve a
filtrar: es por construcción lo que ya es público. Si el tablero se cae, la corrida no se entera: solo lee.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import re
import threading
import time
from datetime import date, datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import urlopen

from pg8000.exceptions import DatabaseError, InterfaceError

from ..registro import conectar, validar_esquema
from . import pagina

LATIDO_SSE_S = 20
API_GCS = "https://storage.googleapis.com/storage/v1/b"
DATOS = re.compile(r'<script id="datos" type="application/json">(.*?)</script>', re.S)
# Duración máxima de una conexión de eventos. Detrás del proxy de Cloud Run el servidor no se entera de que un navegador
# se fue (cortó la red, cerró la tapa): la conexión huérfana ocupa un lugar de la instancia hasta que vence. Con una
# instancia y conexiones de hasta una hora, unas cuantas reconexiones llenaban los lugares y todos recibían 429 (30-nov
# y 1-dic). Cerrándolas a los 5 min, el navegador reconecta solo (pide el estado completo) y una huérfana libera su
# lugar en minutos.
DURACION_MAX_SSE_S = float(os.environ.get("DMEYF_TABLERO_SSE_MAX_S", "300"))
# eventos que el tablero público puede mostrar, hasta donde llega el patrón: «[etapa] fallida en 1.2 s:» sí, el texto
# del error que sigue (puede nombrar un cliente) no
EVENTOS_PUBLICOS = re.compile(r"^(\[\w+\] (empieza|completada en [\d.]+ s( \(\d+ filas\))?|fallida.*?:)|"
                              r"inferencia: bloque \d+, \d+ clientes|\[calidad\] .*)")


def _json(o):
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    if isinstance(o, Decimal):
        return float(o)
    raise TypeError(type(o))


class Base:
    """Una conexión para las consultas (con candado) y otra que escucha los avisos."""

    def __init__(self):
        self.con, self.candado = conectar(), threading.Lock()
        self.con.autocommit = True
        self.suscriptores: list[queue.Queue] = []

    def consultar(self, sql: str, args=()) -> list[dict]:
        """Si la consulta falla (la base se reinició y la conexión murió), reconecta una vez y reintenta. Si la base
        todavía no responde, lanza: el pedido da 500, la página sigue sondeando, y el próximo pedido vuelve a probar
        (1-dic: tras reiniciar Cloud SQL el tablero quedaba en 500 hasta que Cloud Run reiniciaba la instancia)."""
        with self.candado:
            for intento in (1, 2):
                try:
                    cur = self.con.cursor()
                    cur.execute(sql, args)
                    cols = [d[0] for d in cur.description]
                    filas = [dict(zip(cols, f)) for f in cur.fetchall()]
                    cur.close()
                    return filas
                except (InterfaceError, OSError):   # solo conexión muerta o base reiniciándose; un error de SQL
                    # o de permisos se informa tal cual, sin reconectar en cada pedido
                    if intento == 2:
                        raise
                    try:
                        self.con.close()
                    except Exception:  # noqa: BLE001 — ya estaba cerrada
                        pass
                    self.con = conectar(intentos=1)
                    self.con.autocommit = True

    def escuchar(self) -> None:
        """Hilo: LISTEN registro y reparte cada aviso a los navegadores conectados. Si la base se reinicia, se
        reconecta y avisa `reconexion` para que las páginas pidan el estado completo."""
        while True:
            try:
                con = conectar()
                con.autocommit = True
                con.run("LISTEN registro") if hasattr(con, "run") else con.cursor().execute("LISTEN registro")
                self._repartir({"tipo": "reconexion"})
                while True:
                    con.cursor().execute("SELECT 1")   # pg8000 recoge los avisos en cada ida y vuelta
                    while con.notifications:
                        _, _, carga = con.notifications.popleft()
                        self._repartir({"tipo": "cambio", **json.loads(carga)})
                    time.sleep(0.5)
            except Exception:  # noqa: BLE001 — base caída: reintentar sin tumbar el tablero
                time.sleep(5)

    def _repartir(self, aviso: dict) -> None:
        for q in list(self.suscriptores):
            q.put(aviso)


def esquemas(base: Base) -> list[str]:
    """Los esquemas con una tabla `corrida` que el usuario puede leer (information_schema solo lista las tablas sobre
    las que tiene algún permiso), el de la corrida más reciente primero."""
    filas = base.consultar("SELECT table_schema FROM information_schema.tables WHERE table_name = 'corrida'")
    ultima = {}
    for f in filas:   # un esquema raro (nombre inválido, otra tabla `corrida`) se saltea: no tira la lista entera
        try:
            e = validar_esquema(f["table_schema"])
            ultima[e] = base.consultar(f"SELECT max(inicio) AS t FROM {e}.corrida")[0]["t"]
        except (ValueError, DatabaseError):   # la base caída sí se informa (InterfaceError, OSError)
            continue
    return sorted(ultima, key=lambda e: (ultima[e] is not None, ultima[e] or 0, e), reverse=True)


def estado(base: Base, esquema: str, corrida: int | None, publico: bool) -> dict:
    """E: lo que pasa en vivo, del registro. Las cifras por mes no salen de acá sino del reporte (R)."""
    e = validar_esquema(esquema)
    corridas = base.consultar(
        f"SELECT id, tipo, mes, estado, inicio, fin, latido, codigo_salida, commit_git, cambios_sin_commit, "
        f"quien, maquina, motivo, extract(epoch FROM coalesce(fin, now()) - inicio) AS duracion_s "
        f"FROM {e}.corrida ORDER BY id DESC LIMIT 100")
    sel = corrida or (corridas[0]["id"] if corridas else None)
    etapas = base.consultar(f"SELECT orden, nombre, estado, inicio, fin, filas, pico_memoria_mb, error, traza, "
                            f"extract(epoch FROM coalesce(fin, now()) - inicio) AS duracion_s FROM {e}.etapa "
                            f"WHERE corrida_id = %s ORDER BY orden", (sel,)) if sel else []
    eventos = base.consultar(f"SELECT id, etapa, hora, nivel, regla, mensaje FROM {e}.evento WHERE corrida_id = %s "
                             f"ORDER BY id", (sel,)) if sel else []
    avisos = base.consultar(f"SELECT v.id, c.mes, v.etapa, v.hora, v.nivel, v.regla, v.mensaje FROM {e}.evento v "
                            f"JOIN {e}.corrida c ON c.id = v.corrida_id WHERE v.nivel IN ('aviso', 'error') "
                            f"ORDER BY v.id DESC LIMIT 1000")
    out = {"entorno": e, "ahora": datetime.now().astimezone(), "corrida": sel,
           "limite_s": pagina.LIMITE_S, "margen_s": pagina.MARGEN_S}
    out["corridas"] = [{k: c[k] for k in ("id", "tipo", "mes", "estado", "inicio", "fin", "duracion_s",
                                          "codigo_salida", "commit_git", "cambios_sin_commit", "motivo")}
                       | ({} if publico else {"quien": c["quien"], "maquina": c["maquina"], "latido": c["latido"]})
                       for c in corridas]
    if publico:   # el motivo de una falla puede nombrar un cliente; el de un rechazo, un archivo; el de una corrida
        for c in out["corridas"]:   # liberada, quién la liberó y la máquina: en público, ninguno
            c["motivo"] = None
    out["etapas"] = [{k: x[k] for k in ("orden", "nombre", "estado", "inicio", "fin", "filas", "duracion_s",
                                        "pico_memoria_mb")} | ({} if publico else {"error": x["error"],
                                                                                   "traza": x["traza"]})
                     for x in etapas]
    out["eventos"] = [_evento(v, publico) for v in eventos if not publico or EVENTOS_PUBLICOS.match(v["mensaje"] or "")]
    out["avisos"] = [_evento(v, publico) | {"mes": v["mes"]} for v in avisos]
    out["publicado"] = base.consultar(f"SELECT max(mes) AS mes FROM {e}.publicacion "
                                      f"WHERE estado = 'publicado'")[0]["mes"]
    out["respaldos"] = base.consultar(f"SELECT c.mes, e.nombre, e.estado, e.fin, "
                                      f"extract(epoch FROM e.fin - e.inicio) AS duracion_s FROM {e}.etapa e "
                                      f"JOIN {e}.corrida c ON c.id = e.corrida_id WHERE e.nombre IN "
                                      f"('respaldo', 'respaldo_datos') ORDER BY e.id DESC LIMIT 24")
    out["mediciones"] = base.consultar(f"SELECT mes, motivo, hora FROM {e}.medicion_eventual ORDER BY id")
    # nombres de variables, ningún cliente; campos con nombre (la lista cerrada también vale para el público).
    # Un entorno anterior a la migración 0005 (produccion con la versión de la clase) no tiene la tabla: null
    out["importancia"] = base.consultar(
        f"SELECT catalogo_sha256, catalogo, estrategia, puesto, variable, ganancia_lgbm, proporcion, semillas "
        f"FROM {e}.h_importancia "
        f"ORDER BY catalogo_sha256, estrategia, puesto") if _hay(base, e, "h_importancia") else None
    return out


def _evento(v: dict, publico: bool) -> dict:
    if not publico:
        texto = v["mensaje"]
    else:   # solo la parte que reconoce el patrón
        m = EVENTOS_PUBLICOS.match(v["mensaje"] or "")
        texto = m.group(0) if m else None
    return {"id": v["id"], "etapa": v["etapa"], "hora": v["hora"], "nivel": v["nivel"], "regla": v["regla"],
            "mensaje": texto}


def _hay(base: Base, e: str, tabla: str) -> bool:
    return bool(base.consultar("SELECT 1 FROM information_schema.tables WHERE table_schema = %s AND table_name = %s",
                               (e, tabla)))


class Reportes:
    """R de cada entorno: el JSON de <script id="datos"> del <esquema>/index.html publicado, guardado en memoria por
    generación (si la generación no cambió, no se vuelve a bajar). `origen`: gs://<bucket> o una carpeta local."""

    def __init__(self, origen: str | None):
        self.origen = origen
        self.memoria: dict[str, tuple[str, dict]] = {}
        self.bajadas = 0   # cuántas veces se leyó un contenido (las pruebas comprueban que no se repite)
        self.candado = threading.Lock()

    def _objeto(self, esquema: str) -> str:
        return f"{validar_esquema(esquema)}/index.html"

    def generacion(self, esquema: str) -> str | None:
        """La generación del objeto, o None si no existe. En el bucket, de los metadatos (no se cachean); en una
        carpeta, la fecha de modificación del archivo."""
        if not self.origen:
            return None
        if self.origen.startswith("gs://"):
            bucket = self.origen[5:].strip("/")
            try:
                with urlopen(f"{API_GCS}/{bucket}/o/{quote(self._objeto(esquema), safe='')}?fields=generation",
                             timeout=10) as r:
                    return json.loads(r.read())["generation"]
            except HTTPError as ex:
                if ex.code == 404:
                    return None
                raise
        p = Path(self.origen) / self._objeto(esquema)
        return str(p.stat().st_mtime_ns) if p.exists() else None

    def _bajar(self, esquema: str, gen: str) -> bytes:
        self.bajadas += 1
        if self.origen.startswith("gs://"):
            bucket = self.origen[5:].strip("/")
            with urlopen(f"{API_GCS}/{bucket}/o/{quote(self._objeto(esquema), safe='')}?alt=media&generation={gen}",
                         timeout=30) as r:
                return r.read()
        return (Path(self.origen) / self._objeto(esquema)).read_bytes()

    def leer(self, esquema: str) -> dict:
        """{"disponible": true, "generacion": …, "datos": R} o {"disponible": false, "motivo": …}. Nunca lanza: si
        el reporte no se puede leer, las corridas y los avisos siguen andando."""
        try:
            gen = self.generacion(esquema)
            if gen is None:
                motivo = ("el tablero no tiene de dónde leer reportes (--reportes)" if not self.origen else
                          f"sin reporte publicado para {esquema} (preparar_ejecucion --reporte-publico gs://…)")
                return {"disponible": False, "motivo": motivo}
            with self.candado:
                guardado = self.memoria.get(esquema)
                if guardado and guardado[0] == gen:
                    return guardado[1]
                m = DATOS.search(self._bajar(esquema, gen).decode("utf-8"))
                # un objeto sin datos (una copia del formato viejo) se recuerda por generación como no disponible, así
                # no se vuelve a bajar en cada pedido; un error de red, no: se reintenta
                r = ({"disponible": True, "generacion": gen, "datos": json.loads(m.group(1).replace("<\\/", "</"))}
                     if m else {"disponible": False, "motivo": "el reporte publicado no tiene datos incrustados"})
                self.memoria[esquema] = (gen, r)
            return r
        except Exception as ex:  # noqa: BLE001 — red, bucket o archivo: se informa y sigue
            return {"disponible": False, "motivo": f"no se pudo leer el reporte publicado ({type(ex).__name__})"}

    def generacion_o_nada(self, esquema: str) -> str | None:
        try:
            return self.generacion(esquema)
        except Exception:  # noqa: BLE001
            return None


def servidor(base: Base, publico: bool, reportes: Reportes | None = None):
    reportes = reportes or Reportes(None)

    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *a):   # sin ruido en la consola
            pass

        def responder(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_GET(self):  # noqa: N802
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path in ("/", "/index.html"):
                    self.responder(200, pagina.html().encode("utf-8"), "text/html; charset=utf-8")
                elif u.path == "/api/entornos":
                    self.responder(200, json.dumps(esquemas(base)).encode(), "application/json")
                elif u.path == "/api/estado":
                    visibles = esquemas(base)
                    e = q.get("entorno") or (visibles or [""])[0]
                    if e not in visibles:
                        return self.responder(404, b'{"error": "entorno desconocido"}', "application/json")
                    c = int(q["corrida"]) if q.get("corrida", "").isdigit() else None
                    E = estado(base, e, c, publico) | {"reporte_generacion": reportes.generacion_o_nada(e)}
                    cuerpo = json.dumps(E, default=_json, ensure_ascii=False)
                    self.responder(200, cuerpo.encode("utf-8"), "application/json; charset=utf-8")
                elif u.path == "/api/reporte":
                    e = q.get("entorno", "")
                    if e not in esquemas(base):
                        return self.responder(404, b'{"error": "entorno desconocido"}', "application/json")
                    cuerpo = json.dumps(reportes.leer(e), ensure_ascii=False, separators=(",", ":"))
                    self.responder(200, cuerpo.encode("utf-8"), "application/json; charset=utf-8")
                elif u.path == "/api/eventos":
                    self.eventos(q.get("entorno"))
                else:
                    self.responder(404, b"no encontrado", "text/plain")
            except BrokenPipeError:
                pass
            except Exception as ex:  # noqa: BLE001
                cuerpo = {"error": "error del tablero"} if publico else {"error": repr(ex)}
                self.responder(500, json.dumps(cuerpo).encode(), "application/json")

        def eventos(self, entorno: str | None) -> None:
            """Server-Sent Events: un mensaje por aviso de la base del entorno, uno vacío cada 20 s, y se cierra a los
            DURACION_MAX_SSE_S (el navegador reconecta en 2 s y pide el estado completo)."""
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            cola: queue.Queue = queue.Queue()
            base.suscriptores.append(cola)
            n = int(self.headers.get("Last-Event-ID") or 0)
            fin = time.monotonic() + DURACION_MAX_SSE_S
            try:
                self.wfile.write(b"retry: 2000\n\n")
                self.wfile.flush()
                while time.monotonic() < fin:
                    try:
                        aviso = cola.get(timeout=min(LATIDO_SSE_S, max(0.1, fin - time.monotonic())))
                    except queue.Empty:
                        # un mensaje (no un comentario): el navegador lo ve y sabe que la conexión vive
                        self.wfile.write(b"data: latido\n\n")
                        self.wfile.flush()
                        continue
                    if aviso.get("esquema") not in (None, entorno):
                        continue
                    n += 1
                    datos = {k: aviso.get(k) for k in ("tipo", "tabla", "corrida_id")}
                    self.wfile.write(f"id: {n}\nevent: cambio\ndata: {json.dumps(datos)}\n\n".encode())
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                base.suscriptores.remove(cola)

    return Manejador


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline_competencia02.tablero",
                                 description="Tablero de solo lectura del registro de corridas.")
    ap.add_argument("--puerto", type=int, default=int(os.environ.get("PORT", "8080")))
    ap.add_argument("--publico", action="store_true", default=os.environ.get("DMEYF_TABLERO_PUBLICO") == "1")
    ap.add_argument("--reportes", default=os.environ.get("DMEYF_REPORTES"),
                    help="de dónde leer el reporte publicado de cada entorno: gs://<bucket> o una carpeta con "
                         "<esquema>/index.html (por defecto, DMEYF_REPORTES)")
    a = ap.parse_args(argv)
    base = Base()
    threading.Thread(target=base.escuchar, name="escucha", daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", a.puerto), servidor(base, a.publico, Reportes(a.reportes)))
    print(f"tablero en http://localhost:{a.puerto} ({'público' if a.publico else 'local'})", flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
