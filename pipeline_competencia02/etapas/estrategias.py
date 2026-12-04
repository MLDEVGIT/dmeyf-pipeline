"""Estrategias: cada una corta su ensamble en su fracción de clientes; coincidencia de la recomendada con cada
alternativa y salida oficial (la recomendada)."""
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
    ra, rb = np.argsort(np.argsort(-sa)), np.argsort(np.argsort(-sb))
    return {"interseccion": inter, "solo_recomendacion": int((a & ~b).sum()), "solo_alternativa": int((b & ~a).sum()),
            "jaccard": round(inter / union, 6) if union else None,
            "correlacion_de_rangos": round(float(np.corrcoef(ra, rb)[0, 1]), 6)}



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
    # la recomendada es la primera (inferencia la ordena). `coincidencia`: contra la primera alternativa, como con dos
    # estrategias; `coincidencias_extra`, solo si hay más, contra cada una de las demás (n-estrategias, decisión 4)
    rec, alt, *extra = estrategias

    def par(a):
        return coincidencia(decisiones[rec["id"]], decisiones[a["id"]], ensamble[rec["id"]], ensamble[a["id"]])

    rep["coincidencia"] = par(alt)
    if extra:
        rep["coincidencias_extra"] = {a["id"]: par(a) for a in extra}
    rep["salida_oficial"] = {"archivo": f"output/churn_{mes}.csv", "estrategia": rec["id"],
                             "columnas": "numero_de_cliente, probabilidad (= " + rec["score"] + "), enviar"}
    rep["metricas_con_target"] = {
        "estado": "pendiente", "requiere_listas_de": f"{siguiente(mes)} y {siguiente(siguiente(mes))}",
        "metricas": ["ganancia por estrategia", "AUC de BAJA+2", "aciertos en el corte"],
        "motivo": "la etiqueta de este mes depende de la presencia de cada cliente en los dos meses siguientes; "
                  "se calcula cuando lleguen y si su uso es válido (CONSIGNA R1, PLAN_PRUEBAS § 1)"}
    pol.cortar_si_rechazo()
    return {"decisiones": decisiones}
