"""Tablero de seguimiento: registro/reporte_seguimiento.html, acumulativo, interactivo y autocontenido (sin red).

Es el único reporte guardado de la ejecución (con o sin registro en Postgres, en Windows, macOS o Linux):
  - la etapa `agregados_y_reporte` lo genera apenas se publica el mes (incluye ese mes, todavía «publicado»), y la
    etapa `respaldo` sube esa misma página al bucket público del reporte (respaldo.py);
  - estado_mes.regenerar_reporte lo vuelve a generar junto con registro/reporte_acumulado.csv cuando el mes pasa a
    completado, al recuperarlo y con `mensual --solo-reporte`.
El tablero en vivo (tablero/servidor.py, Cloud Run) es otra cosa: lee el registro de la base mientras corre un mes.
Es derivado: sólo lee lo publicado de la ejecución, no cambia salidas, historia ni modelos. Lee también las
ejecuciones anteriores a la integración (detector `cero_anomalo` de E06, sin etapa `calidad`) sin migrarlas.
  - entorno.json                         catálogo y nombre de la ejecución
  - registro/meses/<mes>.json            estado, intentos y tiempo total
  - registro/ejecuciones.jsonl           intentos rechazados o fallidos
  - diagnosticos/<mes>/reporte.json      tiempos, memoria, clientes, columnas, scores, envíos, alertas, versiones
  - registro/retrospectiva/<mes>.json    etiquetas por presencia, ganancia y curva (retrospectiva.py)

Este módulo arma un JSON con esos datos (`datos`) y tablero/pagina.py lo incrusta en la página, la misma del tablero
en vivo, junto con tablero/tablero.css, tablero/logica.js (selección, agregación y formato; probado con Node) y
tablero/interfaz.js (pestañas, filtros y gráficos SVG). Sin recursos externos: abre sin conexión. El estado de los filtros va en el fragmento de la URL
(#v=negocio&m=202001,202002&e=ambas&t=todos&c=202004), así una vista se puede compartir o verificar.

Uso: python -m pipeline_competencia02.reporte_html --ejecucion <carpeta> [--abrir]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import webbrowser
from pathlib import Path

from evaluacion.ganancia import COSTO_ENVIO, PREMIO_BRUTO

from .comun import ROL_ALTERNATIVA, ROL_OFICIAL, por_clave
from .tablero import pagina

ARCHIVO = "reporte_seguimiento.html"
TABLERO = Path(__file__).with_name("tablero")   # la página (tablero/pagina.py) y su JavaScript
UMBRAL_DERIVA_PP = 20.0  # el mismo umbral que la regla cambio_tasa_nulos (politica_incidentes.json)
UMBRAL_PSI = 0.25  # PSI de una variable contra 201903–201906 por encima del cual se cuenta como corrida (convención)
MIN_OBSERVADOS_DERIVA = 1000  # Δ ceros sólo con variables observadas en al menos estos clientes en los dos meses
REC, ALT = ROL_OFICIAL, ROL_ALTERNATIVA   # claves de la recomendada y de la primera alternativa (comun.por_clave)
ESTRATEGIAS = {
    REC: {"corto": "binario", "nombre": "Recomendación (binario)",
          "objetivo": "BAJA+1 ∪ BAJA+2: el cliente se va en t+1 o en t+2",
          "score": "P(BAJA+1 ∪ BAJA+2)"},
    ALT: {"corto": "multiclase", "nombre": "Alternativa (multiclase)",
          "objetivo": "BAJA+2: el cliente se va en t+2 (columna BAJA+2 del multiclase CONTINUA / BAJA+1 / BAJA+2)",
          "score": "P(BAJA+2)"}}
ETAPAS = [("validacion", "Recepción y validación", ("recepcion_s", "validacion_s", "perfil_s", "deteccion_cero_anomalo_s")),
          ("calidad", "Calidad de datos", ("calidad_s",)),
          ("features", "Features", ("features_s", "verificacion_features_s")),
          ("inf_rec", "Inferencia binario", ()), ("inf_alt", "Inferencia multiclase", ()),
          ("lectura", "Carga de modelos y lectura", ("carga_modelos_s", "lectura_y_conversion_s")),
          ("escritura", "Escritura, publicación y reporte", ("estrategias_s", "escritura_s", "publicacion_s"))]
# cero_anomalo: detector de E06 (PLAN_PRUEBAS.md § 19–20), sólo en ejecuciones anteriores a la integración.
# variable_rota, mes_degradado, cambio_de_regimen: etapa `calidad` (calidad.py, docs/calidad.md).
NOMBRE_REGLA = {"variable_rota": "variable rota", "mes_degradado": "mes degradado",
                "cambio_de_regimen": "cambio de régimen", "cero_anomalo": "columna en 0 inesperada (E06)",
                "observados_en_cero": "todos los observados en 0",
                "columna_100_nula": "columna 100 % nula", "constante_no_nula": "constante no nula",
                "cambio_tasa_nulos": "cambio de la tasa de nulos", "scores_saturados": "scores en 0 o 1"}
NOMBRE_TRATAMIENTO = {"ninguno": "ninguno (se conserva el dato recibido)",
                      "faltante": "faltante", "ultimo_valor": "último valor"}
REGLAS_CALIDAD = tuple(NOMBRE_REGLA)


def leer(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def r6(x):
    return None if x is None else round(float(x), 6)


def r4(x):
    return None if x is None else round(float(x), 4)


def total_mes(est: dict):
    """Tiempo total del mes. En un mes recuperado, el reloj del intento que lo recuperó no mide el mes (sólo la
    reconciliación y las etapas posteriores): no se informa y la vista lo explica."""
    return None if est.get("recuperado") else est.get("total_desde_entrada_s")


def nombre_catalogo(nombre):
    """Nombre del catálogo para mostrar: si la carpeta se preparó con la ruta de un catálogo fabricado, sólo el nombre
    (estrategias_cf01.json -> cf01), sin la ruta de la máquina (el reporte también se publica)."""
    if not nombre or not str(nombre).lower().endswith(".json"):
        return nombre
    base = str(nombre).replace("\\", "/").rsplit("/", 1)[-1][:-5]
    return base.removeprefix("estrategias_")


ETAPA_REAJUSTE = ("reajuste", "Reajuste (entrenamiento en la corrida)", ("reajuste_s",))


def etapas(extra: list[str], reajuste: bool = False) -> list[tuple]:
    """ETAPAS con una inferencia más por cada alternativa extra (n-estrategias), después de las dos de siempre, y con
    la etapa de reajuste después de las features si algún mes la midió (reajuste-mensual)."""
    i = [k for k, _, _ in ETAPAS].index("inf_alt") + 1
    out = ETAPAS[:i] + [(f"inf_{c}", f"Inferencia {c}", ()) for c in extra] + ETAPAS[i:]
    if reajuste:
        j = [k for k, _, _ in out].index("features") + 1
        out = out[:j] + [ETAPA_REAJUSTE] + out[j:]
    return out


def etapas_mes(rep: dict, est: dict, ids: dict) -> dict:
    """Segundos por etapa. La última absorbe la publicación y lo que el reloj del mes mide fuera de las etapas.
    `ids`: clave -> id de cada estrategia del mes; una alternativa extra tiene su propia etapa de inferencia."""
    t = rep.get("tiempos", {})
    out = {}
    for clave, _, campos in etapas([c for c in ids if c not in (REC, ALT)], t.get("reajuste_s") is not None):
        if clave == "inf_rec":
            v = t.get(f"inferencia_{ids.get(REC)}_s")
        elif clave == "inf_alt":
            v = t.get(f"inferencia_{ids.get(ALT)}_s")
        elif clave.startswith("inf_"):
            v = t.get(f"inferencia_{clave[4:]}_s")
        else:
            vals = [float(t[c]) for c in campos if t.get(c) is not None]
            v = sum(vals) if vals else None
        out[clave] = None if v is None else round(float(v), 2)
    total = total_mes(est)
    if total is not None:
        resto = float(total) - sum(v or 0 for v in out.values())
        if resto > 0:
            out["escritura"] = round((out["escritura"] or 0) + resto, 2)
    return out


def estado_target(rep: dict, retro: dict | None) -> dict:
    disp = (retro or {}).get("disponibilidad") or {}
    est = disp.get("estado") or rep.get("metricas_con_target", {}).get("estado") or "no_disponible"
    if (retro or {}).get("error"):
        est = "no_disponible"
    out = {"estado": est, "falta": [int(x) for x in disp.get("falta", [])]}
    cl = (retro or {}).get("clases") or {}
    if cl.get("definitivas"):
        out["clases"] = {k: cl.get(k) for k in ("BAJA+1", "BAJA+2", "CONTINUA", "clientes")}
    if (retro or {}).get("provisional"):
        out["provisional_ausentes_t1"] = retro["provisional"].get("ausentes_en_t1")
    return out


def psi_mes(cal: dict | None) -> dict | None:
    """Resumen del PSI del mes (etapa `calidad`): el mayor, su variable y las que pasan UMBRAL_PSI. None en los meses
    procesados antes de que la etapa lo dejara en reporte.json."""
    psi = (cal or {}).get("psi")
    if psi is None:
        return None
    v_max = max(psi, key=psi.get, default=None)
    return {"max": round(psi[v_max], 4) if v_max else None, "variable": v_max,
            "sobre_umbral": sorted(v for v, x in psi.items() if x > UMBRAL_PSI),
            "referencia": cal.get("psi_referencia")}


def psi_var(cal: dict | None) -> dict | None:
    """El PSI de cada variable del mes, con 4 decimales, para la grilla variable × mes y el PSI por variable
    (graficos-de-calidad). None en los meses procesados antes de que la etapa `calidad` lo dejara: la página dice «sin
    dato», no «sana»."""
    psi = (cal or {}).get("psi")
    return None if psi is None else {v: r4(x) for v, x in psi.items()}


def historia_2019(rep: dict | None) -> list[dict] | None:
    """Ceros y faltantes por variable (proporciones, 4 decimales) y variables rotas de cada mes de 2019, del reporte.json
    de un mes: `calidad_historia` y `calidad.meses_con_rotas_en_la_historia` (etapa `calidad`, que lista solo los meses
    con alguna rota: un mes que no está tuvo 0). None si el reporte no trae la historia (versión anterior)."""
    hist = (rep or {}).get("calidad_historia")
    if not hist:
        return None
    rotas = ((rep.get("calidad") or {}).get("meses_con_rotas_en_la_historia") or {})
    return [{"mes": int(m), "props": {v: [r4(c), r4(n)] for v, (c, n) in hist[m].items()}, "rotas": rotas.get(m, [])}
            for m in sorted(hist) if 201901 <= int(m) <= 201912]


def importancia_guardada(raiz: Path) -> list[dict]:
    """Las filas de diagnosticos/importancia_*.json (agregados.importancia_del_catalogo), una por catálogo ×
    estrategia × puesto, las mismas que h_importancia."""
    filas = []
    for p in sorted((raiz / "diagnosticos").glob("importancia_*.json")):
        filas += leer(p) or []
    return sorted(filas, key=lambda x: (x["catalogo_sha256"], x["estrategia"], x["puesto"]))


SCORES_DE_SIEMPRE = ("P(BAJA+1∪BAJA+2)", "P(BAJA+2)")   # catálogo.score_corto sin pesos por clase


def score_del_catalogo(e: dict) -> dict:
    """El score que declara el catálogo del último mes, si no es uno de los de siempre (entonces queda el texto de
    ESTRATEGIAS, como antes de peso-de-baja1)."""
    if not e.get("score") or e["score"] in SCORES_DE_SIEMPRE:
        return {}
    return {"score": e["score"], "score_largo": e.get("score_largo") or e["score"]}


def cambios_score(meses: list[dict]) -> list[dict]:
    """Meses en que cambió el significado del puntaje de una estrategia (otro catálogo, peso-de-baja1)."""
    out, antes = [], {}
    for x in meses:
        for rol, e in x["estr"].items():
            s = e.get("score")
            if s and rol in antes and antes[rol] != s:
                out.append({"mes": x["mes"], "rol": rol, "antes": antes[rol], "despues": s})
            if s:
                antes[rol] = s
    return out


def mes_datos(raiz: Path, est: dict, rechazos: dict) -> dict | None:
    m = int(est["mes"])
    rep = leer(raiz / "diagnosticos" / str(m) / "reporte.json")
    if rep is None:
        return None
    retro = leer(raiz / "registro" / "retrospectiva" / f"{m}.json")
    estr = por_clave(rep.get("estrategias", []))   # con dos estrategias, por rol como antes (n-estrategias)
    ids = {r: e["id"] for r, e in estr.items()}
    por_rol_retro = por_clave((retro or {}).get("estrategias", []))   # mismo orden que el reporte
    n = rep.get("validacion", {}).get("clientes")
    f = rep.get("features", {})
    fal = rep.get("faltantes", {})
    ceros = (fal.get("ceros") or {}).get("por_columna")
    alertas = [{"regla": i["regla"], "nombre": NOMBRE_REGLA[i["regla"]], "variables": i.get("variables") or [],
                "detalle": i.get("detalle")} for i in rep.get("incidentes", []) if i["regla"] in REGLAS_CALIDAD]
    det = rep.get("deteccion_cero_anomalo")
    cal = rep.get("calidad")   # etapa `calidad`: variables rotas del mes y tratamiento del catálogo
    # el pico de working set y el de commit privado sólo existen en Windows; en Linux y macOS valen 0: no disponibles
    mem = {k: (None if k.startswith("pico_") and not v else v) for k, v in (rep.get("memoria") or {}).items()} or None
    out = {
        "mes": m, "recuperado": bool(est.get("recuperado")),
        "intentos": [i.get("estado") for i in est.get("intentos", [])], "rechazos": rechazos.get(m, 0),
        "calidad": rep.get("estado_calidad"), "alertas": alertas,
        "clientes": n, "nuevos": f.get("clientes_sin_historia"), "con_lag1": f.get("con_lag1"), "con_lag2": f.get("con_lag2"),
        "lag_distinto": (rep.get("verificacion_features", {}).get("lags") or {}).get("clientes_con_algun_lag_distinto_del_calendario"),
        "historia_meses": len(rep.get("validacion", {}).get("historia_meses", [])) or None,
        "etapas": etapas_mes(rep, est, ids), "total_s": total_mes(est),
        "memoria": mem, "versiones": rep.get("versiones"),
        "tratamiento": None if cal is None else {
            "metodo": cal.get("tratamiento", "ninguno"), "rotas": cal.get("rotas") or [],
            "regimen": cal.get("cambio_de_regimen") or [], "degradado": bool(cal.get("degradado"))},
        "salto_cierre": (cal or {}).get("salto_cierre") or None,   # limpieza-de-datos-rotos
        "politica": (rep.get("politica_incidentes") or {}).get("version"),
        "catalogo_sha12": (rep.get("catalogo") or {}).get("sha256", "")[:12] or None,
        "target": estado_target(rep, retro), "regla_target": (retro or {}).get("version"),
        "coincidencia": rep.get("coincidencia"),
        "nulos": fal.get("por_columna", {}), "ceros": ceros,
        "deteccion": None if det is None else {"candidatas": det.get("candidatas"),
                                               "detectadas": [{"columna": d["columna"], "E": d.get("esperados_no_cero"),
                                                               "ref": d.get("mes_referencia")} for d in det.get("detectadas", [])]},
        "psi": psi_mes(cal), "psi_var": psi_var(cal),
        "estr": {}}
    if rep.get("coincidencias_extra"):   # solo con más de una alternativa: la recomendada contra cada extra, por id
        out["coincidencias_extra"] = rep["coincidencias_extra"]
    if rep.get("respaldo"):   # modelo-de-respaldo: qué habría enviado el respaldo; la salida fue la recomendada
        r = rep["respaldo"]
        out["respaldo"] = {"id": r["id"], "degradado": bool(r.get("degradado")), "envios": r.get("envios"),
                           "jaccard": (r.get("coincidencia") or {}).get("jaccard"),
                           "interseccion": (r.get("coincidencia") or {}).get("interseccion"), "salida": r.get("salida")}
    for rol, e in estr.items():
        d = e.get("distribucion") or {}
        r = por_rol_retro.get(rol) or {}
        out["estr"][rol] = {
            "id": e["id"], "envios": e.get("envios"), "fraccion": e.get("fraccion"),
            "score": e.get("score_corto"), "score_largo": e.get("score"),   # del catálogo del mes (peso-de-baja1)
            "prob_min": r6(e.get("probabilidad_minima_enviada")),
            "media": r6(d.get("media")), "mayor_0_5": d.get("mayor_0_5"),
            "q": {k: r6(v) for k, v in (d.get("cuantiles") or {}).items()},
            "modelos": [{"semilla": s, "sha12": h[:12]} for s, h in zip(e.get("semillas", []), e.get("modelos_sha256", []))],
            "retro": None if "ganancia" not in r else {
                "baja2": r.get("baja2_enviados"), "baja1": r.get("baja1_enviados"), "ganancia": r.get("ganancia"),
                "auc": r6(r.get("auc_baja2")), "max_ex_post": r.get("ganancia_maxima_ex_post"),
                "k_max": r.get("envios_ganancia_maxima_ex_post"), "curva": r.get("curva")},
            "provisional_ausentes_enviados": r.get("provisional_ausentes_en_t1_enviados")}
        if e.get("reajuste"):   # se entrenó en la corrida: meses de entrenamiento, semillas y segundos
            out["estr"][rol]["reajuste"] = {k: e["reajuste"].get(k) for k in ("ventana", "semillas", "segundos")}
    s = rep.get("salida_de")   # reajuste recomendado (todos-los-meses): de dónde salió la salida del mes
    if s:
        out["salida_de"] = {**{k: s.get(k) for k in ("origen", "estrategia", "reajuste", "sustituta", "motivo",
                                                     "ventana", "semillas", "segundos", "rodante")},
                            "jaccard": (s.get("coincidencia_con_la_sustituta") or {}).get("jaccard")}
    if rep.get("estrategias_no_disponibles"):   # reajuste que no terminó o falló: el motivo, sin envíos ni puntajes
        # el reajuste recomendado, los meses en que estuvo, va con la clave de la recomendada: la misma acá
        out["no_disponibles"] = [{"clave": REC if s and e["id"] == s.get("reajuste") else e["id"], "id": e["id"],
                                  "motivo": e.get("motivo"), "score": e.get("score_corto"), "score_largo": e.get("score"),
                                  "fraccion": e.get("fraccion")} for e in rep["estrategias_no_disponibles"]]
    return out


def estrategia_extra(clave: str, meses: list[dict]) -> dict:
    """Una alternativa extra en `catalogo.estrategias` (n-estrategias, decisión 5): sin textos fijos, con lo que
    declara el catálogo del último mes en que aparece. `clave` (su id) es lo que usa el tablero en lugar del rol. Una
    estrategia de reajuste que nunca estuvo disponible sale de `no_disponibles` (sin modelos)."""
    e = ([x["estr"][clave] for x in meses if clave in x["estr"]]
         or [n for x in meses for n in x.get("no_disponibles", []) if n["clave"] == clave])[-1]
    return {"rol": ALT, "clave": clave, "corto": clave, "nombre": f"Alternativa ({clave})",
            "objetivo": e.get("score_largo") or e.get("score"), "score": e.get("score"),
            "score_largo": e.get("score_largo") or e.get("score"), "id": e["id"], "fraccion": e.get("fraccion"),
            "modelos": e.get("modelos", [])}


def deriva(meses: list[dict], claves: list[str]) -> None:
    """Indicadores contra el mes procesado anterior (el PSI contra 201903–201906 va aparte: psi_mes). `claves`: las de
    todas las estrategias del reporte, para el cociente de la mediana del score."""
    prev = None
    for x in meses:
        d = {"contra": prev["mes"] if prev else None}
        if prev and x["clientes"] and prev["clientes"]:
            vars_ = set(x["nulos"]) | set(prev["nulos"])
            dn = {v: 100 * (x["nulos"].get(v, 0) / x["clientes"] - prev["nulos"].get(v, 0) / prev["clientes"]) for v in vars_}
            v_max = max(dn, key=lambda v: abs(dn[v]), default=None)
            d["nulos"] = {"max_pp": round(abs(dn[v_max]), 2) if v_max else 0.0, "variable": v_max,
                          "sobre_umbral": sorted(v for v, c in dn.items() if abs(c) > UMBRAL_DERIVA_PP)}
            if x["ceros"] is not None and prev["ceros"] is not None:
                def pz(m, v):
                    obs = m["clientes"] - m["nulos"].get(v, 0)
                    return 100 * m["ceros"].get(v, 0) / obs if obs >= MIN_OBSERVADOS_DERIVA else None
                dz = {}
                for v in set(x["ceros"]) | set(prev["ceros"]):
                    a, b = pz(x, v), pz(prev, v)
                    if a is not None and b is not None:
                        dz[v] = a - b
                z_max = max(dz, key=lambda v: abs(dz[v]), default=None)
                d["ceros"] = {"max_pp": round(abs(dz[z_max]), 2) if z_max else 0.0, "variable": z_max,
                              "sobre_umbral": sorted(v for v, c in dz.items() if abs(c) > UMBRAL_DERIVA_PP)}
            d["mediana_score"] = {r: (round(x["estr"][r]["q"]["0.5"] / prev["estr"][r]["q"]["0.5"], 4)
                                      if r in x["estr"] and r in prev["estr"] and x["estr"][r]["q"].get("0.5")
                                      and prev["estr"][r]["q"].get("0.5") else None) for r in claves}
        x["deriva"] = d
        prev = x


def datos(raiz: Path, incluir: int | None = None) -> dict:
    """`incluir`: un mes ya publicado que todavía no pasó a completado (la etapa `agregados_y_reporte` lo agrega para
    que la copia del bucket público tenga el mes que se acaba de publicar)."""
    raiz = Path(raiz)
    cfg = leer(raiz / "entorno.json") or {}
    rechazos: dict[int, int] = {}
    log = raiz / "registro" / "ejecuciones.jsonl"
    if log.exists():
        for linea in log.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if d.get("estado") in ("rechazada", "fallido") and d.get("mes"):
                rechazos[int(d["mes"])] = rechazos.get(int(d["mes"]), 0) + 1
    meses = []
    for p in sorted((raiz / "registro" / "meses").glob("*.json")):
        est = leer(p)
        if est and (est.get("estado") == "completado"
                    or (incluir is not None and int(est.get("mes", 0)) == incluir and est.get("estado") == "publicado")):
            x = mes_datos(raiz, est, rechazos)
            if x:
                meses.append(x)
    meses.sort(key=lambda x: x["mes"])
    # claves de las estrategias: las dos de siempre y las alternativas extra en el orden en que aparecen (n-estrategias)
    extra = []
    for x in meses:
        extra += [c for c in x["estr"] if c not in (REC, ALT) and c not in extra]
        extra += [n["clave"] for n in x.get("no_disponibles", []) if n["clave"] not in (REC, ALT, *extra)]
    deriva(meses, [REC, ALT] + extra)
    variables = [c for c, _ in cfg.get("esquema_crudo", []) if c not in ("numero_de_cliente", "foto_mes")]
    cat = cfg.get("catalogo", {})
    ultimo = meses[-1]["estr"] if meses else {}
    return {
        "generado": time.strftime("%Y-%m-%d %H:%M"), "ejecucion": cfg.get("nombre", raiz.name),
        "catalogo": {"nombre": nombre_catalogo(cat.get("nombre")), "sha12": (cat.get("sha256") or "")[:12] or None,
                     "tratamiento": cat.get("tratamiento", "ninguno"),
                     "tratamiento_nombre": NOMBRE_TRATAMIENTO.get(cat.get("tratamiento", "ninguno"),
                                                                  cat.get("tratamiento")),
                     "cambios_score": cambios_score(meses),
                     "estrategias": [{"rol": r, **ESTRATEGIAS[r],
                                      **score_del_catalogo(ultimo.get(r, {})),
                                      "id": ultimo.get(r, {}).get("id"),
                                      "fraccion": ultimo.get(r, {}).get("fraccion"),
                                      "modelos": ultimo.get(r, {}).get("modelos", [])} for r in (REC, ALT)]
                    + [estrategia_extra(c, meses) for c in extra]},
        "importes": {"premio": PREMIO_BRUTO, "costo": COSTO_ENVIO, "fuente": "competencia 01",
                     "estado_c02": "pendiente de confirmación (docs/GANANCIA.md)"},
        "limites": {"limite_s": pagina.LIMITE_S,
                    "umbral_deriva_pp": UMBRAL_DERIVA_PP, "min_observados_deriva": MIN_OBSERVADOS_DERIVA, "umbral_psi": UMBRAL_PSI},
        "importancia": importancia_guardada(raiz),
        "etapas": [{"clave": k, "nombre": n} for k, n, _ in
                   etapas([c for c in extra if any(c in x["estr"] for x in meses)],
                          any("reajuste" in x["etapas"] for x in meses))],
        "variables": variables, "meses": meses,
        # ceros, faltantes y rotas de 2019 para la grilla y el dataset entero: del reporte.json del último mes, que trae
        # la historia completa (todo sale de la carpeta, así que también está en la copia guardada)
        "historia_2019": historia_2019(leer(raiz / "diagnosticos" / str(meses[-1]["mes"]) / "reporte.json"))
                         if meses else None}


def generar(raiz: Path, incluir: int | None = None) -> Path:
    raiz = Path(raiz)
    destino = raiz / "registro" / ARCHIVO
    texto = pagina.html(datos(raiz, incluir))
    tmp = destino.with_name(destino.name + f".tmp-{os.getpid()}")
    tmp.write_text(texto, encoding="utf-8", newline="\n")
    os.replace(tmp, destino)
    return destino


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Genera (y opcionalmente abre) el tablero HTML de seguimiento.")
    ap.add_argument("--ejecucion", type=Path, required=True)
    ap.add_argument("--abrir", action="store_true", help="abre el archivo en el navegador predeterminado")
    a = ap.parse_args(argv)
    t = time.perf_counter()
    p = generar(a.ejecucion.resolve())
    print(f"{p} ({time.perf_counter() - t:.2f} s)")
    if a.abrir:
        webbrowser.open(p.resolve().as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
