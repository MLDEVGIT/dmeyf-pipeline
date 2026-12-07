"""Reajuste (cambio reajuste-mensual, design decisión 4): si el catálogo trae una estrategia de reajuste, la entrena
para el mes en un proceso hijo con un plazo; si no la trae, no hace nada. Va entre `verificar_features` e `inferencia`.

  - El plazo son segundos desde el inicio del comando (la receta, o DMEYF_REAJUSTE_PLAZO_S; 0 = no intentar), acotado
    por reajuste.plazo_efectivo: min(plazo, 900 − lo que tardan las etapas siguientes en esta carpeta − 120). Al hijo
    le queda `plazo − lo que ya pasó`, y lo recibe como hora límite: entre semillas, si pasó, corta solo; si no
    cortó GRACIA_S después, `subprocess.run(timeout=…)` lo mata. No se lanza si lo que queda no alcanza para lo fijo
    más una semilla, ni si el hijo de un intento anterior sigue vivo.
  - Todo o nada: el hijo (python -m pipeline_competencia02.reajuste entrenar) deja modelos_reajuste/<M>/ solo si
    entrenó todas las semillas. Si venció el plazo, falló o murió, lo que haya quedado a medias se borra y la
    estrategia queda «no disponible» ese mes, con el motivo: incidente `reajuste_no_disponible` (advertir) y la
    corrida sigue con las demás. Esta etapa nunca corta la corrida por culpa del reajuste.
  - El resultado, disponible o no, queda en modelos_reajuste/<M>/reajuste.json: un reintento del mes lo usa y no
    vuelve a entrenar (salvo que sea de otro catálogo o de otro archivo de entrada: entonces no se usa ni se rehace).

El motivo que va al reporte (que se publica) es un texto corto armado acá o por reajuste.NoDisponible; el detalle (el
final de la salida del hijo) queda solo en la carpeta y en el log.
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .. import reajuste as R
from ..config import RAIZ

log = logging.getLogger("pipeline_competencia02.mensual")
COLA_DETALLE = 1500   # caracteres del final de la salida del hijo que se guardan como detalle


GRACIA_S = 10   # lo que la etapa espera, pasada la hora límite, a que el hijo corte solo antes de matarlo


def intentar(env, mes: int, actual: Path, t0: float, salida: Path, receta: dict, entrada: str) -> tuple:
    """Lanza el hijo con lo que queda del plazo efectivo. Devuelve (motivo, detalle, lanzado, plazo): motivo None si
    el hijo terminó bien; `lanzado` dice si se llegó a entrenar algo."""
    p = R.plazo_efectivo(receta, env.raiz)
    plazo, resta = p["plazo_s"], p["plazo_s"] - (time.perf_counter() - t0)
    if p["declarado_s"] == 0:
        return "plazo en 0: el reajuste no se intenta", None, False, p
    if resta <= 0:
        return (f"el plazo de {plazo:g} s desde el inicio del comando venció antes de empezar el reajuste", None,
                False, p)
    if resta < p["minimo_s"]:
        return (f"quedan {resta:.0f} s del plazo de {plazo:g} s y hacen falta al menos {p['minimo_s']:.0f} s (lo fijo "
                "más una semilla): el reajuste no se intenta", None, False, p)
    otro = R.entrenamiento_en_curso(env.raiz, mes)
    if otro is not None:
        return (f"hay otro entrenamiento de {mes} todavía en curso (el de un intento anterior, proceso {otro}): el "
                "reajuste no se lanza", None, False, p)
    comando = [sys.executable, "-m", "pipeline_competencia02.reajuste", "entrenar", "--ejecucion", str(env.raiz),
               "--mes", str(mes), "--actual", str(actual), "--limite", repr(time.time() + resta),
               "--entrada-sha256", entrada]
    with open(salida, "w", encoding="utf-8") as f:
        try:   # el hijo corta solo al pasar la hora límite (entre semillas); si no, a los GRACIA_S se lo mata
            codigo = subprocess.run(comando, cwd=RAIZ, stdout=f, stderr=subprocess.STDOUT,
                                    timeout=resta + GRACIA_S).returncode
        except subprocess.TimeoutExpired:
            codigo = None
    texto = salida.read_text(encoding="utf-8", errors="replace")
    if codigo == 0:
        return None, None, True, p
    if codigo in (None, R.SALIDA_PLAZO):
        return f"no terminó dentro del plazo de {plazo:g} s desde el inicio del comando", texto[-COLA_DETALLE:], True, p
    if codigo == R.SALIDA_NO_DISPONIBLE:
        motivos = [l[len(R.PREFIJO_MOTIVO):] for l in texto.splitlines() if l.startswith(R.PREFIJO_MOTIVO)]
        if motivos:
            return motivos[-1], None, True, p
    return f"el entrenamiento falló (código de salida {codigo})", texto[-COLA_DETALLE:], True, p


def resolver(ctx, e: dict) -> tuple[dict, str]:
    """(resultado, origen, plazo) del reajuste del mes: el guardado si lo hay; si no, lo intenta y deja guardado lo que
    dio. origen: guardado | entrenado | fallido (se lanzó y no terminó bien) | no_intentado (no se llegó a lanzar)."""
    d = ctx.datos
    env, mes, rep = d["env"], ctx.mes, d["rep"]
    huella, entrada = env.cfg["catalogo"]["sha256"], rep["entrada"]["sha256"]
    res, origen, plazo = R.guardado(env.raiz, mes), "guardado", None
    if res is None:
        salida = d["reg"] / f"log_{rep['ejecucion']}_reajuste.txt"
        motivo, detalle, lanzado, plazo = intentar(env, mes, ctx.resultados["validacion"]["actual_pq"], d["t0"],
                                                   salida, e["receta"], entrada)
        if lanzado:   # lo que el hijo haya dejado a medias (lo mataron): no se usa
            for a_medias in (env.raiz / R.CARPETA).glob(f".tmp-{mes}-*"):
                shutil.rmtree(a_medias, ignore_errors=True)
        origen = "entrenado" if motivo is None else "fallido" if lanzado else "no_intentado"
        if motivo is None:
            res = R.guardado(env.raiz, mes)
            if res is None:
                motivo, origen = "el entrenamiento terminó sin dejar su resultado", "fallido"
        if motivo is not None:
            res = R.guardar_no_disponible(env.raiz, mes, {"estrategia": e["id"], "motivo": motivo, "detalle": detalle,
                                                         "catalogo_sha256": huella, "entrada_sha256": entrada})
    # lo guardado vale solo para este catálogo y este archivo de entrada; si no, no se usa (ni se vuelve a entrenar)
    if res.get("catalogo_sha256") != huella or res.get("entrada_sha256") != entrada:
        res = {"disponible": False, "motivo": "el resultado guardado del reajuste es de otro catálogo o de otro "
                                              "archivo de entrada: no se usa ni se vuelve a entrenar"}
    elif res["disponible"] and [m["semilla"] for m in res["modelos"]] != list(e["receta"]["semillas"]):
        res = {"disponible": False, "motivo": "el resultado guardado no tiene todas las semillas de la receta"}
    return res, origen, plazo


def correr(ctx) -> dict:
    d = ctx.datos
    env, rep = d["env"], d["rep"]
    # entorno.json dice si el catálogo de la carpeta trae reajuste (preparar_ejecucion): sin él, la etapa no lee nada
    if not env.cfg.get("catalogo", {}).get("reajuste"):
        return {"sin_reajuste": True}
    cat = json.loads(Path(env.leer(env.raiz / "modelos" / "estrategias.json")).read_text(encoding="utf-8"))
    e = R.estrategia(cat)
    if e is None:
        return {"sin_reajuste": True}
    t = time.perf_counter()
    try:
        res, origen, plazo = resolver(ctx, e)
    except Exception as x:  # noqa: BLE001 — el reajuste nunca le cuesta la salida a la corrida
        log.exception("[reajuste] la etapa falló; la corrida sigue sin esa estrategia")
        res, origen, plazo = ({"disponible": False, "motivo": f"la etapa de reajuste falló ({type(x).__name__})"},
                              "fallido", None)
    d["tiempos"]["reajuste_s"] = round(time.perf_counter() - t, 1)
    info = {"estrategia": e["id"], "disponible": bool(res["disponible"]), "origen": origen}
    if plazo:   # el plazo que se aplicó y de dónde salió (declarado, y lo que tardan las etapas siguientes acá)
        info["plazo"] = plazo
    modelos = res.get("modelos", []) if res["disponible"] else []
    if res["disponible"]:
        info.update({"ventana": res["ventana"], "semillas": len(res["modelos"]), "filas": res["filas"],
                     "positivos": res["positivos"], "segundos": res["segundos"],
                     "pico_memoria_mb": res.get("pico_memoria_mb")})
        if e.get("rodante"):   # RE01: con los reajustes completos de los meses anteriores (solo si este mes estuvo)
            previos = R.anteriores(env.raiz, ctx.mes, e, env.cfg["catalogo"]["sha256"])
            modelos = [{**m, "mes": p["mes"]} for p in [res, *previos] for m in p["modelos"]]
            info["rodante"] = {"meses": [ctx.mes, *[p["mes"] for p in previos]], "modelos": len(modelos)}
        log.info("[reajuste] %s disponible (%s): ventana %s–%s, %d semillas, %s s", e["id"], origen,
                 res["ventana"][0], res["ventana"][-1], len(res["modelos"]), res["segundos"])
    else:
        info["motivo"] = res["motivo"]
        d["pol"].registrar("reajuste_no_disponible", detalle=f"{e['id']}: {res['motivo']}")
    rep["reajuste"] = info
    return {**info, "modelos": modelos}
