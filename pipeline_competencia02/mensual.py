"""Ejecución mensual con dos o más estrategias: input/<yyyymm>.csv -> output/churn_<yyyymm>.csv + reporte acumulado.

Estrategias (catálogo copiado en <ejecución>/modelos/estrategias.json; ver catalogo.py):
  recomendacion_provisional  binario_e01_300r        score = P(BAJA+1 ∪ BAJA+2) (objetivo binario)
  alternativa                multiclase_p1_e01_300r  score = P(BAJA+2) (multiclase, BAJA+1 con peso 1)
El significado del score de cada estrategia es el que declara el catálogo (`score`, y `catalogo.score_corto` para el
nombre corto): con pesos por clase (peso-de-baja1) el binario deja de ser P(BAJA+1 ∪ BAJA+2).
Cada una promedia las probabilidades de sus semillas (5 en tc01, 20 en ce02) y corta en su propia fracción de clientes.
La salida oficial lleva la recomendación (binario). Las predicciones y decisiones de todas quedan en
diagnosticos/<mes>/ y se comparan en el reporte. Al publicar, las métricas con target del mes son pendientes; se
completan después en el reporte acumulado (retrospectiva.py) cuando llegan los dos meses siguientes, con la etiqueta
reconstruida por presencia. Son monitoreo: no cambian modelos, cortes ni salidas.

Etapas (una función `correr(ctx)` por módulo en etapas/, en orden; las corre ejecutor.py, que mide cada una y corta
en la primera falla): recepcion -> validacion -> perfil -> features (la misma definición del entrenamiento) ->
verificar_features (nombres, orden, tipos, lags) -> reajuste (solo si el catálogo trae una estrategia de reajuste: la
entrena en un proceso hijo con plazo; si no entra, esa alternativa queda no disponible y la corrida sigue;
etapas/reajuste.py) -> inferencia (semillas de cada estrategia) -> estrategias ->
escritura -> publicacion (todo o nada: diagnóstico, historia y, al final, la salida oficial; estado completado y
reporte acumulado). Antes de las etapas, la admisión del mes (rechazos, candado y reconciliación, estado_mes.py).

Reintentos y consistencia:
  - un mes completado se rechaza (código 4) sin tocar nada; un mes con otro intento vivo, también;
  - un mes se rechaza (código 4) si algún mes anterior ya procesado no está completado (por ejemplo, murió después
    de publicar): primero hay que reintentar ese mes, que se reconcilia;
  - si un intento anterior murió después de publicar, el mes se reconcilia: si diagnóstico, historia y salida
    existen y sus sha256 coinciden con reporte.json, se marca completado sin recalcular; si hay piezas sueltas,
    se mueven a cuarentena y el mes se recalcula;
  - registro/reporte_acumulado.csv no se edita: se regenera desde los meses completados (una fila por mes), así que
    no puede duplicar meses ni quedar desalineado con salida e historia. Los intentos fallidos o rechazados quedan en
    registro/ejecuciones.jsonl.

Uso:
  python -m pipeline_competencia02.mensual --ejecucion <carpeta> --mes 202001 [--copiar-desde <csv>]
  python -m pipeline_competencia02.mensual --ejecucion <carpeta> --solo-reporte   # CSV + HTML de seguimiento
Con --copiar-desde, el reloj arranca antes de copiar el archivo a input/: mide desde la entrada hasta la salida y
el reporte. Sin esa opción, arranca al iniciar el proceso, con el archivo ya en input/.
Códigos de salida: 0 completado (o recuperado), 2 fallido, 4 rechazado.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import platform
import shutil
import sys
import time
from pathlib import Path

import psutil

from . import incidentes as I
from .comun import EXIT_BASE_INALCANZABLE, EXIT_DUPLICADO, EXIT_FALLA, EXIT_REEMPLAZADA, HILOS, Entorno, memoria
from .ejecutor import Contexto, Etapa, ejecutar
from .estado_mes import (ULTIMO_HTML, adquirir, anotar_intento, cerrar, escribir_atomico, previos_sin_completar,
                         reconciliar, regenerar_reporte)
from .etapas import (agregados_y_reporte, calidad, escritura, estrategias, features, inferencia, perfil,
                     publicacion, reajuste, recepcion, respaldo, respaldo_datos, validacion, verificar_features)
from .registro import BaseInalcanzable, VersionDistinta, comprobar_version, conectar, usar_esquema
from .respaldo import subir_reporte
from .registro_corrida import (CorridaEnCurso, CorridaReemplazada, RegistroCorrida, cola_de_eventos,
                               meses_completados, meses_con_intentos,
                               comprobar_carpeta_y_base, huella, version_congelada, versiones)

log = logging.getLogger("pipeline_competencia02.mensual")

ETAPAS = [Etapa("recepcion", recepcion.correr), Etapa("validacion", validacion.correr),
          Etapa("perfil", perfil.correr), Etapa("calidad", calidad.correr), Etapa("features", features.correr),
          Etapa("verificar_features", verificar_features.correr), Etapa("reajuste", reajuste.correr),
          Etapa("inferencia", inferencia.correr),
          Etapa("estrategias", estrategias.correr), Etapa("escritura", escritura.correr),
          Etapa("publicacion", publicacion.correr), Etapa("respaldo_datos", respaldo_datos.correr),
          Etapa("agregados_y_reporte", agregados_y_reporte.correr), Etapa("respaldo", respaldo.correr)]
# Las que corren después de publicar: un reintento de un mes ya publicado e íntegro retoma desde acá, sin volver a
# puntuar (el mes pasa a completado recién cuando terminan).
POSTERIORES = ETAPAS[[e.nombre for e in ETAPAS].index("publicacion") + 1:]

# Claves de tiempo del reporte del mes (las mismas de antes del reordenamiento). La inferencia y la publicación
# anotan además sus tiempos internos (carga de modelos, cada estrategia, publicación y reporte).
CLAVE_TIEMPO = {"recepcion": "recepcion_s", "validacion": "validacion_s", "perfil": "perfil_s", "calidad": "calidad_s",
                "features": "features_s", "verificar_features": "verificacion_features_s",
                "estrategias": "estrategias_s", "escritura": "escritura_s"}


class Cronometro:
    """Oyente del ejecutor: pasa la duración de cada etapa al reporte del mes y deja una línea al empezar y al
    terminar cada etapa en el log (el archivo de la corrida y, por la cola, la tabla `evento`): si la base se corta,
    el archivo dice en qué etapa estaba y con qué error terminó."""

    def __init__(self, tiempos: dict):
        self.tiempos = tiempos

    def al_empezar(self, etapa: str, ctx: Contexto) -> None:
        log.info("[%s] empieza", etapa)
        # solo para pruebas (scripts/matriz_de_fallas.py): una falla en cualquier etapa
        falla = os.environ.get("PIPELINE_C02_FALLA", "")
        if falla == f"error_en_{etapa}":
            raise RuntimeError(f"falla inyectada para prueba en {etapa}")
        if falla == f"muerte_en_{etapa}":
            logging.shutdown()
            os._exit(3)

    def al_terminar(self, r, ctx: Contexto) -> None:
        if r.nombre in CLAVE_TIEMPO and r.duracion_s is not None:
            self.tiempos[CLAVE_TIEMPO[r.nombre]] = round(r.duracion_s, 1)
        if r.estado == "fallida":
            log.error("[%s] fallida en %s s: %s", r.nombre, r.duracion_s, r.error)
        elif r.estado == "completada":
            log.info("[%s] completada en %s s%s", r.nombre, r.duracion_s,
                     f" ({r.filas} filas)" if r.filas is not None else "")


def subir_al_completar(env: Entorno) -> dict:
    """La copia pública del reporte con el mes ya completado y su tiempo total, antes de cerrar la corrida: el cierre
    emite el aviso con el que el tablero vuelve a preguntar, y para entonces el objeto nuevo ya está. Fuera de
    total_desde_entrada_s, como la regeneración final. Si falla, el mes sigue completado (la salida ya está publicada
    y respaldada): queda anotado acá y en el log."""
    t = time.perf_counter()
    try:
        destino, error = subir_reporte(env.raiz, env.cfg), None
    except Exception as e:  # noqa: BLE001
        destino, error = None, repr(e)
        log.error("No se pudo subir el reporte a la copia pública: %r (el mes queda completado)", e)
    return {"subida_reporte_s": round(time.perf_counter() - t, 2), "subida_reporte_destino": destino,
            "subida_reporte_error": error}


def es_de_la_base(e: BaseException) -> bool:
    """La falla vino de la conexión al registro (base caída o red cortada), no del mes."""
    return isinstance(e, (BaseInalcanzable, ConnectionError)) or type(e).__module__.startswith("pg8000")


def rechazar(env: Entorno, rep: dict, motivo: str, registro: dict | None = None) -> int:
    rep.update({"estado": "rechazada", "motivo": motivo})
    anotar_intento(env, rep)
    log.error(motivo)
    if registro:
        RegistroCorrida.abrir(estado="rechazada", motivo=motivo, **registro).con.close()
    return EXIT_DUPLICADO


# --------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pipeline mensual con dos o más estrategias (una recomendación).")
    ap.add_argument("--ejecucion", type=Path, required=True, help="carpeta creada con preparar_ejecucion")
    ap.add_argument("--mes", type=int)
    ap.add_argument("--copiar-desde", type=Path, help="CSV a copiar a input/<mes>.csv; el reloj arranca antes de copiar")
    ap.add_argument("--solo-reporte", action="store_true",
                    help="sólo regenera registro/reporte_acumulado.csv y registro/reporte_seguimiento.html")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    env = Entorno(a.ejecucion)
    if a.solo_reporte:
        print(regenerar_reporte(env))
        return 0
    if a.mes is None:
        ap.error("--mes es obligatorio")
    mes = a.mes
    proc = psutil.Process()
    ejecucion = f"{mes}_{time.strftime('%Y%m%dT%H%M%S')}_{os.getpid()}"
    reg = env.raiz / "registro"
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S",
                        handlers=[logging.FileHandler(reg / f"log_{ejecucion}.txt", encoding="utf-8"),
                                  logging.StreamHandler(sys.stdout)])
    pol = I.Politica()
    tiempos: dict = {}
    entrada = env.raiz / "input" / f"{mes}.csv"
    rep = {"ejecucion": ejecucion, "mes": mes, "inicio": time.strftime("%Y-%m-%dT%H:%M:%S"), "pid": os.getpid(),
           "entorno": env.cfg["nombre"], "entrada": {"archivo": entrada.relative_to(env.raiz).as_posix()},
           "politica_incidentes": pol.resumen(), "hilos": HILOS,
           "versiones": {"python": platform.python_version(), **versiones()}, "reloj": "desde antes de copiar la entrada" if a.copiar_desde else
           "desde el inicio del proceso (entrada ya presente en input/)"}

    # Registro en la base, si la carpeta nombra su esquema: se conecta y comprueba la versión antes de tocar nada
    registro = None
    if env.cfg.get("registro"):
        registro = {"esquema": env.cfg["registro"]["esquema"], "tipo": "mensual", "mes": mes,
                    "huella_catalogo": env.cfg["catalogo"]["sha256"], "huella_config": huella(I.CONFIG),
                    "huella_entrada": huella(a.copiar_desde or entrada)}
        try:
            registro["con"] = conectar()
        except BaseInalcanzable as e:
            log.error("Base del registro inalcanzable: %s. No se tocó nada; reintentar cuando responda.", e)
            return EXIT_BASE_INALCANZABLE
        try:
            comprobar_version(registro["con"], registro["esquema"])
        except VersionDistinta as e:
            # no se registra en la base (el esquema no es de esta versión): rechazo con el comando, sin tocar nada
            registro["con"].close()
            return rechazar(env, rep, f"Mes {mes} rechazado: {e}")
        usar_esquema(registro["con"], registro["esquema"])
        distinta = comprobar_carpeta_y_base(registro["con"], env.raiz)
        registro["con"].commit()
        if distinta:
            return rechazar(env, rep, f"Mes {mes} rechazado: {distinta}.", registro)
        congelada = version_congelada(registro["esquema"])
        if congelada:
            return rechazar(env, rep, f"Mes {mes} rechazado: {congelada}.", registro)
        # con registro, el estado de los meses sale de la base (tarea 5.8); registro/meses/ se escribe pero no decide
        completados_base = meses_completados(registro["con"])
        intentos_base = meses_con_intentos(registro["con"])

    # Admisión: meses que no se procesan (historia inicial, completados, previos sin completar) y candado del mes
    if str(mes) in env.cfg["historia"]["meses"]:
        return rechazar(env, rep, f"{mes} es parte de la historia inicial de la ejecución", registro)
    if registro and mes in completados_base:
        return rechazar(env, rep, f"Mes {mes} rechazado: completado por la corrida {completados_base[mes]} "
                                  f"(según la base).", registro)
    pendientes = previos_sin_completar(env, mes, (intentos_base, set(completados_base)) if registro else None)
    if pendientes:
        return rechazar(env, rep, f"meses previos procesados sin estado completado: {pendientes}; "
                                  f"reintentá esos meses primero", registro)
    oyentes: list = [Cronometro(tiempos)]
    rc_base = None
    if registro:
        # la base es el candado: una sola corrida en curso por mes (índice único); se abre antes de tocar archivos
        try:
            rc_base = RegistroCorrida.abrir(**registro)
        except CorridaEnCurso as e:
            return rechazar(env, rep, f"Mes {mes} rechazado: {e}.", registro)
        except Exception as e:  # noqa: BLE001
            if es_de_la_base(e):   # la base dejó de responder al abrir la corrida: nada tocado, reintentar después
                log.error("Base del registro inalcanzable al abrir la corrida: %r. No se tocó nada.", e)
                return EXIT_BASE_INALCANZABLE
            raise
    ok, motivo, est = adquirir(reg, mes, ejecucion, proc, decidir=rc_base is None)
    if not ok:
        return rechazar(env, rep, f"Mes {mes} rechazado: {motivo}.", registro)
    if rc_base is not None:
        rc_base.iniciar_latido()
        cerrar_eventos = cola_de_eventos(rc_base, logging.getLogger("pipeline_competencia02"))
        oyentes.append(rc_base)
        rep["corrida_id"] = rc_base.id

    trabajo = env.raiz / "tmp" / ejecucion
    ctx = Contexto(mes=mes, carpeta=env.raiz, datos={
        "env": env, "rep": rep, "pol": pol, "tiempos": tiempos, "proc": proc, "t0": t0, "entrada": entrada,
        "copiar_desde": a.copiar_desde, "trabajo": trabajo, "diag": trabajo / "diagnostico", "reg": reg, "est": est,
        "con": None, "registro": rc_base})
    codigo = EXIT_FALLA
    try:
        huellas = rc_base.huellas_publicadas(mes) if rc_base is not None else None
        situacion = reconciliar(env, mes, ejecucion, pol, huellas)
        rep["reconciliacion"] = situacion
        if situacion == "recuperado" and huellas is not None:
            rc_base.publicado(huellas["corrida_id"])   # la publicación que había quedado a medias, verificada
        if situacion == "recuperado":
            # publicado e íntegro por un intento anterior: no se vuelve a puntuar, se retoma desde las etapas que
            # corren después de publicar
            log.info("Mes %s publicado e íntegro: se retoma desde %s sin recalcular.", mes,
                     [e.nombre for e in POSTERIORES])
            if huellas is not None:
                ctx.datos["corrida_que_publico"] = huellas["corrida_id"]
            est["recuperado"] = True
            etapas = POSTERIORES
        else:
            ctx.datos["diag"].mkdir(parents=True)
            log.info("Ejecución %s | %s | entrada %s", ejecucion, env.cfg["nombre"], rep["entrada"])
            etapas = ETAPAS
        res = ejecutar(etapas, ctx, oyentes=oyentes)
        rep["etapas"] = [{"etapa": r.nombre, "estado": r.estado, "duracion_s": r.duracion_s} for r in res.etapas]
        if not res.ok:
            raise res.fallida.excepcion
        rep.setdefault("estado", "completado")
        rep.setdefault("incidentes", pol.incidentes)
        cerrar(reg, mes, est, "completado", "recuperado: publicado e íntegro por un intento anterior"
               if situacion == "recuperado" else "")
        est["total_desde_entrada_s"] = round(time.perf_counter() - t0, 1)
        escribir_atomico(reg / "meses" / f"{mes}.json", est)
        t = time.perf_counter()
        # CSV y HTML con el mes ya completado y su tiempo total (con registro, los meses completados de la base)
        regenerar_reporte(env, sorted(set(completados_base) | {mes}) if registro else None)
        # fuera de total_desde_entrada_s (el HTML con el mes ya se generó en agregados_y_reporte): se anota aparte
        est["tiempos_finales"] = {"regeneracion_final_s": round(time.perf_counter() - t, 2),
                                  "reporte_html_s": ULTIMO_HTML.get("segundos"),
                                  "reporte_html_error": ULTIMO_HTML.get("error")}
        est["tiempos_finales"].update(subir_al_completar(env))
        escribir_atomico(reg / "meses" / f"{mes}.json", est)
        codigo = 0
    except Exception as e:  # noqa: BLE001
        rep["estado"] = "fallido"
        rep["error"] = repr(e)
        if isinstance(e, CorridaReemplazada):
            codigo = EXIT_REEMPLAZADA
        elif es_de_la_base(e):
            codigo = EXIT_BASE_INALCANZABLE
            log.error("La base del registro dejó de responder: %r. Si el mes llegó a publicarse, el reintento lo "
                      "reconcilia con sus sha256; si no, se procesa entero.", e)
        if isinstance(e, I.Rechazo):
            rep["rechazo"] = e.incidentes
            log.error("Entrada rechazada por la política de incidentes: %s", e)
        else:
            log.exception("La ejecución falló; no se publicó nada")
    finally:
        if ctx.datos.get("con") is not None:
            ctx.datos["con"].close()
        rep.setdefault("incidentes", pol.incidentes)
        rep["tiempos"] = tiempos
        rep.setdefault("memoria", memoria(proc))
        rep["total_desde_entrada_s"] = round(time.perf_counter() - t0, 1)
        if rep.get("estado") == "fallido":
            if trabajo.exists():
                shutil.rmtree(trabajo / "duckdb", ignore_errors=True)
                fallido = env.raiz / "diagnosticos" / f"{mes}.fallido-{ejecucion}"
                try:
                    os.rename(trabajo, fallido)
                    (fallido / "reporte.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False, default=str),
                                                          encoding="utf-8")
                    rep["diagnostico_fallido"] = fallido.relative_to(env.raiz).as_posix()
                except OSError as e2:
                    rep["diagnostico_fallido"] = f"quedó en tmp ({e2!r})"
            cerrar(reg, mes, est, "fallido", rep.get("error", ""))
        anotar_intento(env, rep)
        log.info("Estado %s | calidad %s | tiempos %s | total desde la entrada %s s", rep.get("estado"),
                 rep.get("estado_calidad"), tiempos, rep["total_desde_entrada_s"])
        if rc_base is not None:
            rc_base.detener_latido()
            try:
                cerrar_eventos()
                motivo = rep.get("error") or ("recuperado sin recalcular" if rep.get("reconciliacion") == "recuperado"
                                              else None)
                rc_base.cerrar("completada" if codigo == 0 else "fallida", codigo, motivo)
                rc_base.con.close()
            except Exception as e:  # noqa: BLE001 — la base caída no tapa el resultado; el log del archivo lo tiene
                log.error("No se pudo cerrar la corrida %s en el registro: %r", rc_base.id, e)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
