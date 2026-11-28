"""Ejecución mensual con dos estrategias: input/<yyyymm>.csv -> output/churn_<yyyymm>.csv + reporte acumulado.

Estrategias (catálogo copiado en <ejecución>/modelos/estrategias.json; ver catalogo.py):
  recomendacion_provisional  binario_e01_300r        score = P(BAJA+1 ∪ BAJA+2) (objetivo binario)
  alternativa                multiclase_p1_e01_300r  score = P(BAJA+2) (multiclase, BAJA+1 con peso 1)
Cada una promedia las probabilidades de sus semillas (5 en tc01, 20 en ce02) y corta en su propia fracción de clientes.
La salida oficial lleva la recomendación (binario). Las predicciones y decisiones de las dos quedan en
diagnosticos/<mes>/ y se comparan en el reporte. Al publicar, las métricas con target del mes son pendientes; se
completan después en el reporte acumulado (retrospectiva.py) cuando llegan los dos meses siguientes, con la etiqueta
reconstruida por presencia. Son monitoreo: no cambian modelos, cortes ni salidas.

Etapas (una función `correr(ctx)` por módulo en etapas/, en orden; las corre ejecutor.py, que mide cada una y corta
en la primera falla): recepcion -> validacion -> perfil -> features (la misma definición del entrenamiento) ->
verificar_features (nombres, orden, tipos, lags) -> inferencia (semillas de las dos estrategias) -> estrategias ->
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
  python -m pipeline_competencia02.mensual --ejecucion <carpeta> --solo-reporte
Con --copiar-desde, el reloj arranca antes de copiar el archivo a input/: mide desde la entrada hasta la salida y
el reporte. Sin esa opción, arranca al iniciar el proceso, con el archivo ya en input/.
Códigos de salida: 0 completado (o recuperado), 2 fallido, 4 rechazado.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
import time
from pathlib import Path

import psutil

from . import incidentes as I
from .comun import EXIT_DUPLICADO, EXIT_FALLA, HILOS, Entorno, memoria
from .ejecutor import Contexto, Etapa, ejecutar
from .estado_mes import adquirir, anotar_intento, cerrar, previos_sin_completar, reconciliar, regenerar_reporte
from .etapas import (escritura, estrategias, features, inferencia, perfil, publicacion, recepcion, validacion,
                     verificar_features)
from .registro import comprobar_version, conectar
from .registro_corrida import RegistroCorrida, huella

log = logging.getLogger("pipeline_competencia02.mensual")

ETAPAS = [Etapa("recepcion", recepcion.correr), Etapa("validacion", validacion.correr),
          Etapa("perfil", perfil.correr), Etapa("features", features.correr),
          Etapa("verificar_features", verificar_features.correr), Etapa("inferencia", inferencia.correr),
          Etapa("estrategias", estrategias.correr), Etapa("escritura", escritura.correr),
          Etapa("publicacion", publicacion.correr)]

# Claves de tiempo del reporte del mes (las mismas de antes del reordenamiento). La inferencia y la publicación
# anotan además sus tiempos internos (carga de modelos, cada estrategia, publicación y reporte).
CLAVE_TIEMPO = {"recepcion": "recepcion_s", "validacion": "validacion_s", "perfil": "perfil_s",
                "features": "features_s", "verificar_features": "verificacion_features_s",
                "estrategias": "estrategias_s", "escritura": "escritura_s"}


class Cronometro:
    """Oyente del ejecutor: pasa la duración de cada etapa al reporte del mes."""

    def __init__(self, tiempos: dict):
        self.tiempos = tiempos

    def al_empezar(self, etapa: str, ctx: Contexto) -> None:
        pass

    def al_terminar(self, r, ctx: Contexto) -> None:
        if r.nombre in CLAVE_TIEMPO and r.duracion_s is not None:
            self.tiempos[CLAVE_TIEMPO[r.nombre]] = round(r.duracion_s, 1)


def rechazar(env: Entorno, rep: dict, motivo: str, registro: dict | None = None) -> int:
    rep.update({"estado": "rechazada", "motivo": motivo})
    anotar_intento(env, rep)
    log.error(motivo)
    if registro:
        RegistroCorrida.abrir(estado="rechazada", motivo=motivo, **registro).con.close()
    return EXIT_DUPLICADO


# --------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pipeline mensual con dos estrategias (recomendación y alternativa).")
    ap.add_argument("--ejecucion", type=Path, required=True, help="carpeta creada con preparar_ejecucion")
    ap.add_argument("--mes", type=int)
    ap.add_argument("--copiar-desde", type=Path, help="CSV a copiar a input/<mes>.csv; el reloj arranca antes de copiar")
    ap.add_argument("--solo-reporte", action="store_true", help="sólo regenera registro/reporte_acumulado.csv")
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
           "politica_incidentes": pol.resumen(), "hilos": HILOS, "reloj": "desde antes de copiar la entrada" if a.copiar_desde else
           "desde el inicio del proceso (entrada ya presente en input/)"}

    # Registro en la base, si la carpeta nombra su esquema: se conecta y comprueba la versión antes de tocar nada
    registro = None
    if env.cfg.get("registro"):
        registro = {"esquema": env.cfg["registro"]["esquema"], "tipo": "mensual", "mes": mes,
                    "huella_catalogo": env.cfg["catalogo"]["sha256"], "huella_config": huella(I.CONFIG),
                    "huella_entrada": huella(a.copiar_desde or entrada)}
        registro["con"] = conectar()
        comprobar_version(registro["con"], registro["esquema"])

    # Admisión: meses que no se procesan (historia inicial, previos sin completar) y candado del mes
    if str(mes) in env.cfg["historia"]["meses"]:
        return rechazar(env, rep, f"{mes} es parte de la historia inicial de la ejecución", registro)
    pendientes = previos_sin_completar(env, mes)
    if pendientes:
        return rechazar(env, rep, f"meses previos procesados sin estado completado: {pendientes}; "
                                  f"reintentá esos meses primero", registro)
    ok, motivo, est = adquirir(reg, mes, ejecucion, proc)
    if not ok:
        return rechazar(env, rep, f"Mes {mes} rechazado: {motivo}.", registro)
    oyentes: list = [Cronometro(tiempos)]
    rc_base = None
    if registro:
        try:
            rc_base = RegistroCorrida.abrir(**registro)
        except Exception:
            cerrar(reg, mes, est, "fallido", "no se pudo abrir la corrida en el registro")
            raise
        logging.getLogger("pipeline_competencia02").addHandler(rc_base)
        oyentes.append(rc_base)
        rep["corrida_id"] = rc_base.id

    trabajo = env.raiz / "tmp" / ejecucion
    ctx = Contexto(mes=mes, carpeta=env.raiz, datos={
        "env": env, "rep": rep, "pol": pol, "tiempos": tiempos, "proc": proc, "t0": t0, "entrada": entrada,
        "copiar_desde": a.copiar_desde, "trabajo": trabajo, "diag": trabajo / "diagnostico", "reg": reg, "est": est,
        "con": None})
    codigo = EXIT_FALLA
    try:
        situacion = reconciliar(env, mes, ejecucion, pol)
        rep["reconciliacion"] = situacion
        if situacion == "recuperado":
            rep.update({"estado": "completado", "incidentes": pol.incidentes})
            est["recuperado"] = True
            cerrar(reg, mes, est, "completado", "recuperado: publicado e íntegro por un intento anterior")
            regenerar_reporte(env)
            codigo = 0
            log.info("Mes %s recuperado sin recalcular.", mes)
            return codigo
        ctx.datos["diag"].mkdir(parents=True)
        log.info("Ejecución %s | %s | entrada %s", ejecucion, env.cfg["nombre"], rep["entrada"])
        res = ejecutar(ETAPAS, ctx, oyentes=oyentes)
        rep["etapas"] = [{"etapa": r.nombre, "estado": r.estado, "duracion_s": r.duracion_s} for r in res.etapas]
        if not res.ok:
            raise res.fallida.excepcion
        codigo = 0
    except Exception as e:  # noqa: BLE001
        rep["estado"] = "fallido"
        rep["error"] = repr(e)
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
            logging.getLogger("pipeline_competencia02").removeHandler(rc_base)
            motivo = rep.get("error") or ("recuperado sin recalcular" if rep.get("reconciliacion") == "recuperado" else None)
            rc_base.cerrar("completada" if codigo == 0 else "fallida", codigo, motivo)
            rc_base.con.close()
    return codigo


if __name__ == "__main__":
    sys.exit(main())
