"""Estrategias: cada una corta su ensamble en su fracción de clientes; coincidencia de la recomendada con cada
alternativa y salida oficial (la recomendada, también en un mes degradado). Una estrategia de reajuste que no estuvo disponible en el mes no tiene
puntajes, envíos ni coincidencia: queda en `estrategias_no_disponibles` del reporte del mes, con el motivo."""
from __future__ import annotations

import numpy as np

from .. import catalogo as K
from ..comun import siguiente

CUANTILES = [0, 0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99, 0.999, 1]


def distribucion(prob: np.ndarray) -> dict:
    return {"cuantiles": {str(c): float(v) for c, v in zip(CUANTILES, np.quantile(prob, CUANTILES))},
            "media": float(prob.mean()), "exactamente_0": int((prob == 0).sum()),
            "exactamente_1": int((prob == 1).sum()), "mayor_0_5": int((prob > 0.5).sum())}


def coincidencia(a: np.ndarray, b: np.ndarray, sa: np.ndarray, sb: np.ndarray) -> dict:
    inter, union = int((a & b).sum()), int((a | b).sum())
    # correlación de Pearson de los puntajes puestos en rangos; None si no está definida (un puntaje constante, que un
    # modelo reentrenado en la corrida podría dar): nunca un NaN suelto en reporte.json
    r = float(np.corrcoef(rango(sa), rango(sb))[0, 1]) if np.ptp(sa) > 0 and np.ptp(sb) > 0 else float("nan")
    return {"interseccion": inter, "solo_recomendacion": int((a & ~b).sum()), "solo_alternativa": int((b & ~a).sum()),
            "jaccard": round(inter / union, 6) if union else None,
            "correlacion_de_rangos": round(r, 6) if np.isfinite(r) else None}


def rango(s: np.ndarray) -> np.ndarray:
    return np.argsort(np.argsort(-s))



def correr(ctx) -> dict:
    d = ctx.datos
    rep, pol, mes = d["rep"], d["pol"], ctx.mes
    inf = ctx.resultados["inferencia"]
    estrategias, clientes, ensamble, n = inf["estrategias"], inf["clientes"], inf["ensamble"], inf["filas"]
    decisiones, rep["estrategias"] = {}, []
    for e in estrategias:
        prob = ensamble[e["id"]]
        dec = e["estrategia"].seleccionar(clientes, prob)
        decisiones[e["id"]] = dec
        dist = distribucion(prob)
        if dist["exactamente_0"] or dist["exactamente_1"]:
            pol.registrar("scores_saturados", [e["id"]], {"iguales_a_0": dist["exactamente_0"],
                                                           "iguales_a_1": dist["exactamente_1"]})
        pol.registrar("estrategia_provisional", [e["id"]], e["estrategia"].nota)
        umbral = float(prob[dec].min())
        rep["estrategias"].append({
            "id": e["id"], "rol": e["rol"], "objetivo": e["objetivo"], "score": e["score"],
            "score_corto": K.score_corto(e),   # del catálogo (peso-de-baja1): con pesos, no es una probabilidad
            "candidato": e["candidato"], "semillas": [m["semilla"] for m in e["modelos"]],
            "modelos_sha256": [m["sha256"] for m in e["modelos"]], "corte": e["corte"],
            "fraccion": e["corte"]["fraccion"], "envios": int(dec.sum()), "proporcion": round(float(dec.sum()) / n, 6),
            "probabilidad_minima_enviada": umbral, "empates_en_el_corte": int((prob == umbral).sum()),
            "distribucion": dist})
        if e.get("variables"):   # el respaldo (modelo-de-respaldo): con cuántas variables y si es el respaldo
            rep["estrategias"][-1].update({"variables": e["variables"].get("n"), "respaldo": bool(e.get("respaldo"))})
        if e.get("reajuste"):   # se entrenó en esta corrida: con qué meses, cuántas semillas y cuánto tardó
            rep["estrategias"][-1].update({"tipo": e["tipo"], "reajuste": e["reajuste"]})
    if inf.get("no_disponibles"):
        motivo = (ctx.resultados.get("reajuste") or {}).get("motivo") or "sin resultado de la etapa de reajuste"
        rep["estrategias_no_disponibles"] = [
            {"id": e["id"], "rol": e["rol"], "tipo": e.get("tipo"), "objetivo": e["objetivo"], "score": e["score"],
             "score_corto": K.score_corto(e), "fraccion": e["corte"]["fraccion"], "disponible": False,
             "motivo": motivo} for e in inf["no_disponibles"]]
    # la recomendada es la primera (inferencia la ordena). `coincidencia`: contra la primera alternativa, como con dos
    # estrategias; `coincidencias_extra`, solo si hay más, contra cada una de las demás (n-estrategias, decisión 4)
    rec, alt, *extra = estrategias

    def par(a):
        return coincidencia(decisiones[rec["id"]], decisiones[a["id"]], ensamble[rec["id"]], ensamble[a["id"]])

    rep["coincidencia"] = par(alt)
    if extra:
        rep["coincidencias_extra"] = {a["id"]: par(a) for a in extra}
    resp = [a for a in estrategias if a.get("respaldo")]
    if resp:   # modelo-de-respaldo, opción (b): el respaldo se puntúa y se muestra; la salida sigue siendo la recomendada
        r = resp[0]
        rep["respaldo"] = {"id": r["id"], "degradado": bool((rep.get("calidad") or {}).get("degradado")),
                           "envios": int(decisiones[r["id"]].sum()), "coincidencia": par(r),
                           "salida": rec["id"]}
    rep["salida_oficial"] = {"archivo": f"output/churn_{mes}.csv", "estrategia": rec["id"],
                             "columnas": "numero_de_cliente, probabilidad (= " + rec["score"] + "), enviar"}
    rep["metricas_con_target"] = {
        "estado": "pendiente", "requiere_listas_de": f"{siguiente(mes)} y {siguiente(siguiente(mes))}",
        "metricas": ["ganancia por estrategia", "AUC de BAJA+2", "aciertos en el corte"],
        "motivo": "la etiqueta de este mes depende de la presencia de cada cliente en los dos meses siguientes; "
                  "se calcula cuando lleguen y si su uso es válido (CONSIGNA R1, PLAN_PRUEBAS § 1)"}
    pol.cortar_si_rechazo()
    return {"decisiones": decisiones}
