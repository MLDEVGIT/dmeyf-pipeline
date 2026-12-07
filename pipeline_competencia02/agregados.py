"""Tablas de lectura (diseño, decisión 6): de lo transaccional a lo agregado, solo los meses que cambiaron.

Al publicar el mes M cambian dos meses:
  - M: lo que se sabe al puntuar (envíos, distribución de puntajes, coincidencia, calidad, duraciones, incidentes);
  - M−2: su clase madura con M (la presencia de cada cliente en M−1 y M, retrospectiva.py), así que se completan la
    ganancia realizada, el AUC, los aciertos, la captura, el lift, el mejor corte posible y la curva de ganancia.
`actualizar` recalcula las filas de esos dos meses en una sola transacción, con INSERT … ON CONFLICT DO UPDATE sobre
claves naturales: repetirla no cambia nada, y una corrida que falla antes de publicar no llega a llamarla. Escribe
cada tabla en una sola sentencia (registro.insertar_lote): una sentencia son 3 idas y vueltas con la base, ≈ 0,5 s
desde la Mac, así que la cantidad de sentencias no puede crecer con las filas (docs/reporte.md, «Cómo escribe»).
`reconstruir` (python -m pipeline_competencia02.reconstruir) vacía las tablas y las rehace mes a mes con la misma
función: es la herramienta para cuando cambia la definición de una métrica.

La importancia de las variables (h_importancia) no depende del mes sino del catálogo: se calcula con los modelos de
la carpeta la primera vez que un mes publicado trae una huella de catálogo que la base todavía no tiene, y no se
vuelve a calcular mientras el catálogo no cambie. Solo se calcula si el catálogo de la carpeta es el de esa huella (una
carpeta a la que se le cambió el catálogo ya no tiene los modelos de los meses anteriores), y `reconstruir` no la vacía:
la huella determina los modelos, así que esas filas no dependen de cómo se definan las métricas. El cálculo queda
además en la carpeta, `diagnosticos/importancia_<huella de 12>.json` (`importancia_del_catalogo`), que la etapa
`agregados_y_reporte` escribe con o sin base: de ahí la lee el reporte guardado, y de ahí la toma la base.

Las agregaciones por cliente se calculan con los archivos publicados (decisiones del mes y presencia en la historia);
a la base van solo las filas resultantes, nunca datos de clientes.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

from evaluacion.ganancia import COSTO_ENVIO, PREMIO_BRUTO, curva
from evaluacion.target import etiquetar
from . import retrospectiva as R
from .comun import ROL_ALTERNATIVA, anterior, sha256
from .registro import insertar_lote

PASO_CURVA = 250           # la curva de ganancia se guarda cada 250 envíos
TOPE_CURVA = 20_000
TOP_IMPORTANCIA = 20       # variables más importantes que se guardan por estrategia
# las etapas posteriores a publicar no entran en h_etapa_corrida: la que escribe esta tabla no puede medirse a sí
# misma (sus duraciones se ven en vivo en `etapa`)
ETAPAS_POSTERIORES = ("agregados_y_reporte", "respaldo")
TABLAS = ("h_curva_ganancia", "h_estrategia_mes", "h_coincidencia", "h_calidad", "h_incidente", "h_etapa_corrida",
          "dim_mes", "dim_estrategia", "dim_variable", "dim_etapa")


def _upsert(cur, tabla: str, claves: tuple[str, ...], filas: list[dict], pisar: bool = True) -> None:
    """Todas las filas de una tabla (diccionarios con las mismas columnas) en una sentencia, con ON CONFLICT (claves):
    DO UPDATE de las demás columnas, o DO NOTHING si no hay otras o si `pisar` es falso."""
    if not filas:
        return
    cols = list(filas[0])
    if any(list(f) != cols for f in filas):
        raise ValueError(f"{tabla}: filas con columnas distintas")
    insertar_lote(cur, tabla, cols, [tuple(f[c] for c in cols) for f in filas], claves, pisar)


def filas_del_mes(raiz: Path, mes: int) -> dict:
    """Lo que se sabe al puntuar M, desde su reporte.json publicado."""
    rep = json.loads((raiz / "diagnosticos" / str(mes) / "reporte.json").read_text(encoding="utf-8"))
    if not rep.get("catalogo", {}).get("nombre"):   # reportes anteriores al nombre: el de entorno.json
        cfg = json.loads((raiz / "entorno.json").read_text(encoding="utf-8"))
        rep.setdefault("catalogo", {})["nombre"] = Path(str(cfg["catalogo"].get("nombre", ""))).stem or None
    out = {"dim_mes": [{"mes": mes, "clientes": rep["validacion"]["clientes"],
                        "degradado": bool(rep.get("calidad", {}).get("degradado", False)),
                        "catalogo": rep.get("catalogo", {}).get("nombre"),
                        "catalogo_sha256": rep.get("catalogo", {}).get("sha256")}],
           "dim_estrategia": [], "h_estrategia_mes": [], "h_coincidencia": [], "h_incidente": []}
    for e in rep["estrategias"]:
        d = e["distribucion"]
        # el rol del catálogo: un mes con la sustituta (todos-los-meses) es la recomendada del mes (`sustituye_a`),
        # pero en la dimensión sigue siendo una alternativa; el rol del mes queda en el reporte del mes
        rol = ROL_ALTERNATIVA if e.get("sustituye_a") else e["rol"]
        out["dim_estrategia"].append({"estrategia": e["id"], "rol": rol, "objetivo": e["objetivo"],
                                      "score": e["score_corto"], "semillas": len(e["semillas"]),
                                      "corte": e["fraccion"], "fuente_corte": e["corte"].get("fuente")})
        out["h_estrategia_mes"].append({
            "mes": mes, "estrategia": e["id"], "envios": e["envios"], "fraccion": e["fraccion"],
            "probabilidad_minima": e["probabilidad_minima_enviada"], "p50": d["cuantiles"]["0.5"],
            "p99": d["cuantiles"]["0.99"], "media": d["media"], "saturados": d["exactamente_0"] + d["exactamente_1"],
            "estado_clase": "pendiente"})
    # una fila por par: la recomendada contra la primera alternativa (el par de siempre) y contra cada alternativa
    # extra, con su id en `par` (n-estrategias, decisión 4; la clave (mes, par) ya lo admite, sin migración)
    pares = [("recomendacion|alternativa", rep["coincidencia"])]
    pares += [(f"recomendacion|{i}", c) for i, c in rep.get("coincidencias_extra", {}).items()]
    for par, c in pares:
        if c is None:   # mes con la sustituta: el par de siempre no se midió, sin fila
            continue
        out["h_coincidencia"].append({"mes": mes, "par": par, "interseccion": c["interseccion"],
                                      "jaccard": c["jaccard"], "correlacion_rangos": c["correlacion_de_rangos"]})
    cuenta: dict = {}
    for i in rep.get("incidentes", []):
        nivel = "error" if i["accion"] == "rechazar" else ("aviso" if i["tipo"] == "calidad_datos" else "info")
        k = cuenta.setdefault(i["regla"], {"mes": mes, "regla": i["regla"], "nivel": nivel, "cantidad": 0})
        k["cantidad"] += len(i["variables"]) or 1
    out["h_incidente"] = list(cuenta.values())
    return out


def importancia(raiz: Path, top: int = TOP_IMPORTANCIA) -> dict[str, list[dict]]:
    """Por estrategia del catálogo de la carpeta: importancia por gain de LightGBM de cada modelo (una semilla),
    promediada entre las semillas, y sus `top` primeras variables. En el multiclase el gain suma los árboles de las
    tres clases. `proporcion` es la parte del gain total del ensamble que se lleva la variable."""
    cat = json.loads((raiz / "modelos" / "estrategias.json").read_text(encoding="utf-8"))
    out = {}
    for e in cat["estrategias"]:
        if not e["modelos"]:   # una estrategia de reajuste no tiene modelos en el catálogo (cambian cada mes)
            continue
        boosters = [lgb.Booster(model_file=str(raiz / "modelos" / m["archivo"])) for m in e["modelos"]]
        nombres = boosters[0].feature_name()
        gain = np.mean([b.feature_importance(importance_type="gain") for b in boosters], axis=0)
        total = float(gain.sum()) or 1.0
        orden = np.argsort(-gain, kind="stable")[:top]
        out[e["id"]] = [{"puesto": i + 1, "variable": nombres[j], "ganancia_lgbm": float(gain[j]),
                         "proporcion": float(gain[j]) / total, "semillas": len(boosters)}
                        for i, j in enumerate(orden)]
    return out


def importancia_del_catalogo(raiz: Path, huella: str | None, nombre: str | None) -> list[dict] | None:
    """Las filas de importancia del catálogo `huella` (las mismas columnas que h_importancia), guardadas en
    diagnosticos/importancia_<huella de 12>.json. Si el archivo no está, se calculan con los modelos de la carpeta y se
    guardan, solo si el catálogo de la carpeta es el de esa huella; si no, None (la carpeta ya no tiene esos modelos)."""
    if not huella:
        return None
    archivo = raiz / "diagnosticos" / f"importancia_{huella[:12]}.json"
    if archivo.exists():
        return json.loads(archivo.read_text(encoding="utf-8"))
    if sha256(raiz / "modelos" / "estrategias.json") != huella:
        return None
    filas = [{"catalogo_sha256": huella, "catalogo": nombre, "estrategia": estrategia, **fila}
             for estrategia, fs in importancia(raiz).items() for fila in fs]
    archivo.parent.mkdir(parents=True, exist_ok=True)
    tmp = archivo.with_name(archivo.name + ".tmp")
    tmp.write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(archivo)
    return filas


def catalogo_del_mes(raiz: Path, mes: int) -> tuple[str | None, str | None]:
    """(huella, nombre) del catálogo con el que se puntuó `mes`, del reporte.json del mes."""
    rep = json.loads((raiz / "diagnosticos" / str(mes) / "reporte.json").read_text(encoding="utf-8"))
    cat = rep.get("catalogo") or {}
    return cat.get("sha256"), cat.get("nombre")


def filas_maduras(raiz: Path, mes: int) -> dict | None:
    """Lo que madura de `mes` cuando están t+1 y t+2 en la historia; None si todavía no."""
    disp = R.disponibilidad(raiz / "historia", mes)
    if disp["estado"] != "completa":
        return None
    rep = json.loads((raiz / "diagnosticos" / str(mes) / "reporte.json").read_text(encoding="utf-8"))
    dec = pd.read_csv(raiz / "diagnosticos" / str(mes) / f"decisiones_{mes}.csv", float_precision="round_trip")
    cli = dec["numero_de_cliente"].to_numpy(np.int64)
    con = duckdb.connect()
    try:
        m1, m2 = disp["requiere"]
        en1 = np.isin(cli, R.presentes(con, raiz / "historia" / f"foto_mes={m1}.parquet"))
        en2 = np.isin(cli, R.presentes(con, raiz / "historia" / f"foto_mes={m2}.parquet"))
    finally:
        con.close()
    clase = etiquetar(en1, en2)
    baja1, baja2 = clase == "BAJA+1", clase == "BAJA+2"
    tasa = float(baja2.mean())
    out = {"h_estrategia_mes": [], "h_curva_ganancia": []}
    for e in rep["estrategias"]:
        p = dec[f"probabilidad_{e['id']}"].to_numpy(np.float64)
        env = dec[f"enviar_{e['id']}"].to_numpy() == 1
        k, tp = int(env.sum()), int((env & baja2).sum())
        g = curva(p, baja2, cli)
        kmax = int(np.argmax(g)) + 1
        precision = tp / k if k else None
        out["h_estrategia_mes"].append({
            "mes": mes, "estrategia": e["id"], "estado_clase": "realizado",
            "ganancia": float(PREMIO_BRUTO * tp - COSTO_ENVIO * k), "auc_baja2": R.auc(p, baja2),
            "baja2_enviados": tp, "baja1_enviados": int((env & baja1).sum()), "precision_corte": precision,
            "captura_baja2": tp / int(baja2.sum()) if baja2.any() else None,
            "lift": precision / tasa if precision is not None and tasa else None,
            "ganancia_maxima": float(g[kmax - 1]), "envios_ganancia_maxima": kmax, "tasa_baja2": tasa})
        for envios in range(PASO_CURVA, min(len(g), TOPE_CURVA) + 1, PASO_CURVA):
            out["h_curva_ganancia"].append({"mes": mes, "estrategia": e["id"], "envios": envios,
                                            "ganancia": float(g[envios - 1])})
    return out


def actualizar(con, raiz: Path, mes: int, corrida_id: int | None) -> dict:
    """Recalcula, en una transacción de `con`, las filas de `mes` y las de `mes`−2 si maduró. Devuelve un resumen."""
    cur = con.cursor()
    resumen = {"mes": mes, "madurado": None}
    try:
        f = filas_del_mes(raiz, mes)
        f["dim_mes"][0]["corrida_id"] = corrida_id
        _upsert(cur, "dim_mes", ("mes",), f["dim_mes"])
        _upsert(cur, "dim_estrategia", ("estrategia",), f["dim_estrategia"])
        for fila in f["h_estrategia_mes"]:
            # lo que se sabe al puntuar no pisa lo realizado (si se repite la etapa después de madurar). Una sentencia
            # por estrategia (son 2): lo que crece solo con las estrategias puede ir fila por fila (docs/reporte.md)
            cur.execute("INSERT INTO h_estrategia_mes (mes, estrategia, envios, fraccion, probabilidad_minima, p50, "
                        "p99, media, saturados, estado_clase) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (mes, estrategia) DO UPDATE SET envios = EXCLUDED.envios, "
                        "fraccion = EXCLUDED.fraccion, probabilidad_minima = EXCLUDED.probabilidad_minima, "
                        "p50 = EXCLUDED.p50, p99 = EXCLUDED.p99, media = EXCLUDED.media, "
                        "saturados = EXCLUDED.saturados, actualizado = now()",
                        [fila[c] for c in ("mes", "estrategia", "envios", "fraccion", "probabilidad_minima", "p50",
                                           "p99", "media", "saturados", "estado_clase")])
        _upsert(cur, "h_coincidencia", ("mes", "par"), f["h_coincidencia"])
        huella, nombre = f["dim_mes"][0]["catalogo_sha256"], f["dim_mes"][0]["catalogo"]
        if huella:   # reportes anteriores a la migración 0004 no traen huella: sin importancia
            cur.execute("SELECT 1 FROM h_importancia WHERE catalogo_sha256 = %s LIMIT 1", (huella,))
            if cur.fetchone() is not None:
                pass                                  # una vez por catálogo
            elif (filas := importancia_del_catalogo(raiz, huella, nombre)) is None:
                resumen["importancia_omitida"] = "la carpeta ya no tiene los modelos de ese catálogo"
            else:
                _upsert(cur, "h_importancia", ("catalogo_sha256", "estrategia", "puesto"), filas)
                resumen["importancia"] = nombre or huella[:12]
        cur.execute("DELETE FROM h_incidente WHERE mes = %s", (mes,))
        _upsert(cur, "h_incidente", ("mes", "regla"), f["h_incidente"])
        if corrida_id is not None:
            cur.execute("DELETE FROM h_calidad WHERE mes = %s", (mes,))
            cur.execute("INSERT INTO h_calidad (mes, variable, prop_ceros, prop_faltantes, psi, decision) "
                        "SELECT mes, variable, prop_ceros, prop_faltantes, psi, decision FROM control_calidad "
                        "WHERE corrida_id = %s", (corrida_id,))
            cur.execute("INSERT INTO dim_variable (variable) SELECT variable FROM control_calidad "
                        "WHERE corrida_id = %s ON CONFLICT DO NOTHING", (corrida_id,))
            cur.execute("INSERT INTO h_etapa_corrida (corrida_id, etapa, mes, estado, duracion_s, filas, "
                        "pico_memoria_mb) SELECT e.corrida_id, e.nombre, c.mes, e.estado, "
                        "extract(epoch FROM e.fin - e.inicio), e.filas, e.pico_memoria_mb FROM etapa e "
                        "JOIN corrida c ON c.id = e.corrida_id WHERE e.corrida_id = %s AND e.nombre <> ALL(%s) "
                        "ON CONFLICT (corrida_id, etapa) DO UPDATE SET estado = EXCLUDED.estado, "
                        "duracion_s = EXCLUDED.duracion_s, filas = EXCLUDED.filas, "
                        "pico_memoria_mb = EXCLUDED.pico_memoria_mb", (corrida_id, list(ETAPAS_POSTERIORES)))
            cur.execute("INSERT INTO dim_etapa (etapa, orden) SELECT nombre, orden FROM etapa WHERE corrida_id = %s "
                        "ON CONFLICT (etapa) DO UPDATE SET orden = EXCLUDED.orden", (corrida_id,))
        # la historia de calidad que trae el reporte (todos los meses anteriores: 2019 y los ya publicados) se manda
        # completa todos los meses, sin psi, y DO NOTHING conserva lo que ya estaba: solo cuentan los meses que la
        # tabla todavía no tiene (2019 la primera vez). Es una sentencia, tenga 150 filas o 2.000 (docs/reporte.md)
        rep_mes = json.loads((raiz / "diagnosticos" / str(mes) / "reporte.json").read_text(encoding="utf-8"))
        rotas_hist = {int(m): set(v) for m, v in rep_mes.get("calidad", {}).get("meses_con_rotas_en_la_historia",
                                                                                 {}).items()}
        _upsert(cur, "h_calidad", ("mes", "variable"),
                [{"mes": int(m), "variable": var, "prop_ceros": ceros, "prop_faltantes": nulos,
                  "decision": "rota" if var in rotas_hist.get(int(m), ()) else "sana"}
                 for m, pm in rep_mes.get("calidad_historia", {}).items() for var, (ceros, nulos) in pm.items()],
                pisar=False)
        madura = anterior(anterior(mes))
        if (raiz / "diagnosticos" / str(madura) / "reporte.json").exists():
            m = filas_maduras(raiz, madura)
            if m:
                for fila in m["h_estrategia_mes"]:   # una por estrategia, como el alta
                    cols = [c for c in fila if c not in ("mes", "estrategia")]
                    cur.execute(f"UPDATE h_estrategia_mes SET {', '.join(f'{c} = %s' for c in cols)}, "
                                f"actualizado = now() WHERE mes = %s AND estrategia = %s",
                                [fila[c] for c in cols] + [fila["mes"], fila["estrategia"]])
                _upsert(cur, "h_curva_ganancia", ("mes", "estrategia", "envios"), m["h_curva_ganancia"])
                resumen["madurado"] = madura
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        cur.close()
    return resumen


def reconstruir(con, raiz: Path) -> list[dict]:
    """Vacía las tablas de lectura y las rehace con los meses publicados de la carpeta, en orden."""
    cur = con.cursor()
    cur.execute(f"TRUNCATE {', '.join(TABLAS)}")
    con.commit()
    meses = sorted(int(p.name) for p in (raiz / "diagnosticos").iterdir()
                   if p.name.isdigit() and (p / "reporte.json").exists())
    out = []
    for mes in meses:
        # la corrida que publicó el mes (la que calculó su calidad y sus etapas), aunque otra lo haya recuperado
        cur.execute("SELECT max(corrida_id) FROM publicacion WHERE mes = %s AND estado = 'publicado'", (mes,))
        corrida = cur.fetchone()[0]
        con.commit()
        out.append(actualizar(con, raiz, mes, corrida))
    cur.close()
    return out
