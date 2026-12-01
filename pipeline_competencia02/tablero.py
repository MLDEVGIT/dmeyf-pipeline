"""Tablero de solo lectura (diseño, decisión 11): corridas con la forma de GitHub Actions, estrategias, datos, modelos y
operación, leídos del registro y de las tablas de lectura. Biblioteca estándar; la página es HTML y JavaScript sin
paso de compilación (tablero.html).

Los cambios se empujan: la base emite NOTIFY en la misma transacción que escribe corrida, etapa o evento (migración
0003); un hilo del servidor escucha el canal `registro` y avisa a cada navegador por Server-Sent Events. Al abrir o
al reconectar, la página pide el estado completo (/api/estado); si los eventos fallan tres veces seguidas o pasa un
minuto sin nada (ni el mensaje vacío de cada 20 s), pregunta cada 2 s y lo indica, y vuelve al empuje al reconectar.

  python -m pipeline_competencia02.tablero [--puerto 8080] [--publico] [--entornos ensayo produccion]

El reporte guardado (sin servidor ni base) no sale de acá: es registro/reporte_seguimiento.html (reporte_html.py), que
la etapa `agregados_y_reporte` genera y `respaldo` sube al bucket público.

Con --publico (Cloud Run) cada dirección devuelve una lista cerrada de campos: sin quién corrió, la máquina, trazas ni
textos de error (pueden nombrar un cliente), y de los eventos solo los de forma conocida. Si el tablero se cae, la
corrida no se entera: solo lee.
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
from urllib.parse import parse_qs, urlparse

from pg8000.exceptions import InterfaceError

from .registro import conectar, validar_esquema

PAGINA = Path(__file__).with_name("tablero.html")
LATIDO_SSE_S = 20
# Duración máxima de una conexión de eventos. Detrás del proxy de Cloud Run el servidor no se entera de que un navegador
# se fue (cortó la red, cerró la tapa): la conexión huérfana ocupa un lugar de la instancia hasta que vence. Con una
# instancia y conexiones de hasta una hora, unas cuantas reconexiones llenaban los lugares y todos recibían 429 (30-nov
# y 1-dic). Cerrándolas a los 5 min, el navegador reconecta solo (pide el estado completo) y una huérfana libera su
# lugar en minutos.
DURACION_MAX_SSE_S = float(os.environ.get("DMEYF_TABLERO_SSE_MAX_S", "300"))
# eventos que el tablero público puede mostrar tal cual (no nombran clientes)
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


def esquemas(base: Base, permitidos: list[str] | None) -> list[str]:
    filas = base.consultar("SELECT table_schema FROM information_schema.tables WHERE table_name = 'corrida' "
                           "ORDER BY 1")
    todos = [f["table_schema"] for f in filas]
    return [e for e in todos if not permitidos or e in permitidos]


def estado(base: Base, esquema: str, corrida: int | None, publico: bool) -> dict:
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
                            f"ORDER BY v.id DESC LIMIT 300")
    out = {"entorno": e, "ahora": datetime.now().astimezone(), "corrida": sel, "limite_s": 900, "margen_s": 450}
    out["corridas"] = [{k: c[k] for k in ("id", "tipo", "mes", "estado", "inicio", "fin", "duracion_s",
                                          "codigo_salida", "commit_git", "cambios_sin_commit", "motivo")}
                       | ({} if publico else {"quien": c["quien"], "maquina": c["maquina"], "latido": c["latido"]})
                       for c in corridas]
    if publico:   # el motivo de un rechazo puede citar un archivo; el de una falla, un cliente
        for c in out["corridas"]:
            c["motivo"] = None if c["estado"] == "fallida" else c["motivo"]
    out["etapas"] = [{k: x[k] for k in ("orden", "nombre", "estado", "inicio", "fin", "filas", "duracion_s",
                                        "pico_memoria_mb")} | ({} if publico else {"error": x["error"],
                                                                                   "traza": x["traza"]})
                     for x in etapas]
    out["eventos"] = [_evento(v, publico) for v in eventos if not publico or EVENTOS_PUBLICOS.match(v["mensaje"])]
    out["avisos"] = [_evento(v, publico) | {"mes": v["mes"]} for v in avisos]
    out["resumen"] = _resumen(base, e, out["corridas"])   # la lista ya filtrada: el público no ve más de lo debido
    out.update(_lectura(base, e))
    return out


def _evento(v: dict, publico: bool) -> dict:
    texto = v["mensaje"] if not publico or EVENTOS_PUBLICOS.match(v["mensaje"]) else None
    return {"id": v["id"], "etapa": v["etapa"], "hora": v["hora"], "nivel": v["nivel"], "regla": v["regla"],
            "mensaje": texto}


def _resumen(base: Base, e: str, corridas: list[dict]) -> dict:
    mensuales = [c for c in corridas if c["tipo"] == "mensual"]
    ultimo = base.consultar(f"SELECT max(mes) AS mes FROM {e}.publicacion WHERE estado = 'publicado'")[0]["mes"]
    ganancia = base.consultar(f"SELECT sum(ganancia) AS g FROM {e}.h_estrategia_mes m JOIN {e}.dim_estrategia d "
                              f"USING (estrategia) WHERE d.rol = 'recomendacion_provisional' "
                              f"AND m.estado_clase = 'realizado'")[0]["g"] if _hay(base, e, "h_estrategia_mes") else None
    return {"ultimo_mes_publicado": ultimo, "corrida_en_curso": next((c["id"] for c in mensuales
                                                                       if c["estado"] == "en_curso"), None),
            "ultima": mensuales[0] if mensuales else None, "ganancia_realizada_acumulada": ganancia,
            "avisos_y_errores": base.consultar(f"SELECT count(*) AS n FROM {e}.evento WHERE nivel IN ('aviso', 'error')")[0]["n"],
            "ultimo_respaldo": (base.consultar(
                f"SELECT c.mes, e.nombre, e.estado, e.fin FROM {e}.etapa e JOIN {e}.corrida c ON c.id = e.corrida_id "
                f"WHERE e.nombre IN ('respaldo', 'respaldo_datos') ORDER BY e.id DESC LIMIT 1") or [None])[0]}


def _hay(base: Base, e: str, tabla: str) -> bool:
    return bool(base.consultar("SELECT 1 FROM information_schema.tables WHERE table_schema = %s AND table_name = %s",
                               (e, tabla)))


def _lectura(base: Base, e: str) -> dict:
    """Tablas de lectura (vacías si el esquema todavía no tiene la migración 0002)."""
    if not _hay(base, e, "h_estrategia_mes"):
        return {"estrategias": [], "curvas": [], "calidad": [], "modelos": [], "operacion": [], "incidentes": [],
                "meses": [], "coincidencia": [], "mediciones": [], "respaldos": [], "importancia": []}
    return {
        "meses": base.consultar(f"SELECT * FROM {e}.dim_mes ORDER BY mes"),
        "mediciones": base.consultar(f"SELECT mes, motivo, hora FROM {e}.medicion_eventual ORDER BY id"),
        "respaldos": base.consultar(f"SELECT c.mes, e.nombre, e.estado, e.fin, "
                                    f"extract(epoch FROM e.fin - e.inicio) AS duracion_s FROM {e}.etapa e "
                                    f"JOIN {e}.corrida c ON c.id = e.corrida_id WHERE e.nombre IN "
                                    f"('respaldo', 'respaldo_datos') ORDER BY e.id DESC LIMIT 24"),
        "modelos": base.consultar(f"SELECT * FROM {e}.dim_estrategia ORDER BY rol DESC"),
        "estrategias": base.consultar(f"SELECT m.*, d.rol FROM {e}.h_estrategia_mes m JOIN {e}.dim_estrategia d "
                                      f"USING (estrategia) ORDER BY mes, rol DESC"),
        "curvas": base.consultar(f"SELECT mes, estrategia, envios, ganancia FROM {e}.h_curva_ganancia "
                                 f"ORDER BY mes, estrategia, envios"),
        "coincidencia": base.consultar(f"SELECT * FROM {e}.h_coincidencia ORDER BY mes"),
        "calidad": base.consultar(f"SELECT mes, variable, prop_ceros, prop_faltantes, psi, decision FROM {e}.h_calidad "
                                  f"WHERE variable IN (SELECT variable FROM {e}.h_calidad WHERE decision <> 'sana' "
                                  f"OR psi > 0.25) ORDER BY mes, variable"),
        "operacion": base.consultar(f"SELECT mes, etapa, duracion_s, filas, pico_memoria_mb FROM {e}.h_etapa_corrida "
                                    f"JOIN {e}.dim_etapa USING (etapa) ORDER BY mes, orden"),
        "incidentes": base.consultar(f"SELECT mes, regla, nivel, cantidad FROM {e}.h_incidente ORDER BY mes, regla"),
        # campos con nombre (la lista cerrada también vale para el público): nombres de variables, ningún cliente
        "importancia": base.consultar(f"SELECT catalogo_sha256, catalogo, estrategia, puesto, variable, ganancia_lgbm, "
                                      f"proporcion, semillas FROM {e}.h_importancia "
                                      f"ORDER BY catalogo_sha256, estrategia, puesto") if _hay(base, e, "h_importancia")
                      else [],
    }


def servidor(base: Base, publico: bool, permitidos: list[str] | None):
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
                    self.responder(200, PAGINA.read_bytes(), "text/html; charset=utf-8")
                elif u.path == "/api/entornos":
                    self.responder(200, json.dumps(esquemas(base, permitidos)).encode(), "application/json")
                elif u.path == "/api/estado":
                    e = q.get("entorno") or (esquemas(base, permitidos) or [""])[0]
                    if e not in esquemas(base, permitidos):
                        return self.responder(404, b'{"error": "entorno desconocido"}', "application/json")
                    c = int(q["corrida"]) if q.get("corrida", "").isdigit() else None
                    cuerpo = json.dumps(estado(base, e, c, publico), default=_json, ensure_ascii=False)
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
    ap = argparse.ArgumentParser(description="Tablero de solo lectura del registro de corridas.")
    ap.add_argument("--puerto", type=int, default=int(os.environ.get("PORT", "8080")))
    ap.add_argument("--publico", action="store_true", default=os.environ.get("DMEYF_TABLERO_PUBLICO") == "1")
    ap.add_argument("--entornos", nargs="*", default=re.split(r"[;\s]+", os.environ.get("DMEYF_TABLERO_ENTORNOS", "").strip())
                    if os.environ.get("DMEYF_TABLERO_ENTORNOS", "").strip() else None,
                    help="esquemas que se muestran (por defecto, todos los que tienen registro)")
    a = ap.parse_args(argv)
    base = Base()
    threading.Thread(target=base.escuchar, name="escucha", daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", a.puerto), servidor(base, a.publico, a.entornos))
    print(f"tablero en http://localhost:{a.puerto} ({'público' if a.publico else 'local'})", flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
