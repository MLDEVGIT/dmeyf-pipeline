"""Estado de cada mes en la carpeta de ejecución (registro en archivos): candado del intento, estado del mes,
reconciliación de un intento que murió después de publicar, meses previos sin completar, intentos y reporte
acumulado. Sin base, estos archivos deciden la admisión; con registro en la base, la base decide y acá solo se
escriben, como registro del modo sin base e insumo del reporte guardado (tarea 5.8, docs/registro.md)."""
from __future__ import annotations

import csv
import json
import logging
import os
import time
from pathlib import Path

import psutil

from . import incidentes as I
from . import reporte_html as H
from . import retrospectiva as R
from .comun import ROL_ALTERNATIVA, ROL_OFICIAL, Entorno, escribir_atomico, por_clave, sha256

log = logging.getLogger("pipeline_competencia02.mensual")
ULTIMO_HTML: dict = {"segundos": None, "error": None}  # medición del último reporte HTML generado


def generar_html(env: Entorno, incluir: int | None = None) -> dict:
    """registro/reporte_seguimiento.html (reporte_html.py). Derivado de lo publicado: si falla, la salida y el CSV no
    cambian; se anota el error y se sigue."""
    t = time.perf_counter()
    try:
        destino = H.generar(env.raiz, incluir)
        ULTIMO_HTML.update(segundos=round(time.perf_counter() - t, 2), error=None, archivo=str(destino))
    except Exception as e:  # noqa: BLE001
        ULTIMO_HTML.update(segundos=round(time.perf_counter() - t, 2), error=repr(e), archivo=None)
        log.warning("No se pudo generar el reporte HTML: %r", e)
    return dict(ULTIMO_HTML)


def proceso_vivo(info: dict) -> bool:
    """El PID puede reutilizarse: se exige además la misma hora de creación del proceso."""
    try:
        return abs(psutil.Process(info["pid"]).create_time() - info["creado"]) < 1e-3
    except (psutil.NoSuchProcess, KeyError):
        return False


def adquirir(reg: Path, mes: int, ejecucion: str, proc, decidir: bool = True) -> tuple[bool, str, dict]:
    """Toma el candado del mes y lo pasa a en_curso. Rechaza meses completados o con un intento vivo.

    Con `decidir=False` (carpeta con registro en la base) no rechaza nada: la base ya decidió (mes completado, corrida
    en curso) y acá solo se escribe el registro en archivos, que sigue siendo el insumo del reporte guardado."""
    candado = reg / "meses" / f"{mes}.lock"
    yo = {"pid": os.getpid(), "creado": proc.create_time(), "ejecucion": ejecucion}
    if not decidir:
        escribir_atomico(candado, yo)
        estado_path = reg / "meses" / f"{mes}.json"
        est = json.loads(estado_path.read_text(encoding="utf-8")) if estado_path.exists() else {"mes": mes, "intentos": []}
        for i in est["intentos"]:
            if i.get("estado") in ("en_curso", "publicado"):
                i["estado"] = "fallido"   # un intento anterior que murió: la base ya lo marcó interrumpido
        est.update({"estado": "en_curso", "ejecucion": ejecucion, "inicio": time.strftime("%Y-%m-%dT%H:%M:%S")})
        est["intentos"].append({"ejecucion": ejecucion, "estado": "en_curso"})
        escribir_atomico(estado_path, est)
        return True, "", est
    for _ in range(2):
        try:
            with open(candado, "x", encoding="utf-8") as f:
                json.dump(yo, f)
            break
        except FileExistsError:
            otro = json.loads(candado.read_text(encoding="utf-8"))
            if proceso_vivo(otro):
                return False, f"en_curso por la ejecución {otro['ejecucion']}", otro
            # Intento interrumpido (proceso muerto): queda registrado como fallido
            estado_path = reg / "meses" / f"{mes}.json"
            if estado_path.exists():
                est = json.loads(estado_path.read_text(encoding="utf-8"))
                if est.get("estado") == "en_curso":
                    est.update({"estado": "fallido", "motivo": f"interrumpida (candado huérfano de {otro['ejecucion']})"})
                    if est.get("intentos") and est["intentos"][-1].get("estado") == "en_curso":
                        est["intentos"][-1]["estado"] = "fallido"  # el intento interrumpido también queda fallido
                    escribir_atomico(estado_path, est)
            candado.unlink()
    else:
        return False, "no se pudo tomar el candado", {}
    estado_path = reg / "meses" / f"{mes}.json"
    est = json.loads(estado_path.read_text(encoding="utf-8")) if estado_path.exists() else {"mes": mes, "intentos": []}
    if est.get("estado") == "completado":
        candado.unlink()
        return False, f"completado por la ejecución {est['ejecucion']}", est
    est.update({"estado": "en_curso", "ejecucion": ejecucion, "inicio": time.strftime("%Y-%m-%dT%H:%M:%S")})
    est["intentos"].append({"ejecucion": ejecucion, "estado": "en_curso"})
    escribir_atomico(estado_path, est)
    return True, "", est


def marcar(reg: Path, mes: int, est: dict, estado: str) -> None:
    """Cambia el estado del mes sin soltar el candado (publicado: las etapas posteriores todavía corren)."""
    est["estado"] = estado
    est["intentos"][-1]["estado"] = estado
    escribir_atomico(reg / "meses" / f"{mes}.json", est)


def cerrar(reg: Path, mes: int, est: dict, estado: str, motivo: str = ""):
    est.update({"estado": estado, "fin": time.strftime("%Y-%m-%dT%H:%M:%S"), "motivo": motivo})
    est["intentos"][-1]["estado"] = estado
    escribir_atomico(reg / "meses" / f"{mes}.json", est)
    (reg / "meses" / f"{mes}.lock").unlink(missing_ok=True)


def rutas_mes(env: Entorno, mes: int) -> dict:
    return {"diagnostico": env.raiz / "diagnosticos" / str(mes), "historia": env.raiz / "historia" / f"foto_mes={mes}.parquet",
            "salida": env.raiz / "output" / f"churn_{mes}.csv"}


def integridad(env: Entorno, mes: int, rep: dict) -> bool:
    r = rutas_mes(env, mes)
    esp = rep.get("integridad", {})
    try:
        return (sha256(r["salida"]) == esp.get("salida") and sha256(r["historia"]) == esp.get("historia")
                and sha256(r["diagnostico"] / f"decisiones_{mes}.csv") == esp.get("decisiones"))
    except FileNotFoundError:
        return False


def reconciliar(env: Entorno, mes: int, ejecucion: str, pol: I.Politica, huellas: dict | None = None) -> str:
    """'nada' (no hay nada publicado), 'recuperado' (publicado e íntegro) o 'cuarentena' (piezas sueltas movidas).

    Con registro en la base, `huellas` son los sha256 que la corrida anterior anotó en `publicacion` antes de mover
    los archivos (decisión 5): si los tres archivos están y coinciden, el mes se recupera sin recalcular. Sin base,
    las huellas salen del reporte.json publicado."""
    r = rutas_mes(env, mes)
    presentes = {k: p for k, p in r.items() if p.exists()}
    if not presentes:
        return "nada"
    rep_path = r["diagnostico"] / "reporte.json"
    if len(presentes) == 3 and huellas is not None:
        try:
            iguales = (sha256(r["salida"]) == huellas["salida"] and sha256(r["historia"]) == huellas["historia"]
                       and sha256(r["diagnostico"] / f"decisiones_{mes}.csv") == huellas["decisiones"])
        except FileNotFoundError:
            iguales = False
        if iguales:
            pol.registrar("mes_recuperado", detalle={"corrida_que_publico": huellas["corrida_id"]})
            return "recuperado"
    elif len(presentes) == 3 and rep_path.exists():
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        if rep.get("estado") == "completado" and integridad(env, mes, rep):
            pol.registrar("mes_recuperado", detalle={"ejecucion_que_publico": rep.get("ejecucion")})
            return "recuperado"
    cuarentena = env.raiz / "diagnosticos" / f"{mes}.cuarentena-{ejecucion}"
    cuarentena.mkdir(parents=True)
    for k, p in presentes.items():
        os.rename(p, cuarentena / p.name)
    pol.registrar("publicacion_parcial_en_cuarentena", sorted(presentes),
                  {"cuarentena": cuarentena.relative_to(env.raiz).as_posix()})
    return "cuarentena"


def fila_reporte(env: Entorno, mes: int, est: dict, retro: dict | None = None) -> dict:
    rep = json.loads((rutas_mes(env, mes)["diagnostico"] / "reporte.json").read_text(encoding="utf-8"))
    # columnas rec_* y alt_* como con dos estrategias; las alternativas extra, con su id de prefijo (n-estrategias)
    estr = por_clave(rep["estrategias"])
    prefijo = {ROL_OFICIAL: "rec", ROL_ALTERNATIVA: "alt"}
    cat = rep.get("categorias_columnas", {})
    t = rep.get("tiempos", {})
    fila = {"mes": mes, "ejecucion": rep["ejecucion"], "estado_operativo": est.get("estado"),
            "recuperado": est.get("recuperado", False), "estado_calidad": rep.get("estado_calidad"),
            "integridad_ok": integridad(env, mes, rep),
            "clientes": rep["validacion"]["clientes"], "clientes_sin_historia": rep["features"]["clientes_sin_historia"],
            "clientes_lag_fila_distinto_calendario":
                rep["verificacion_features"]["lags"]["clientes_con_algun_lag_distinto_del_calendario"],
            "reglas_activadas": ";".join(f"{i['regla']}:{i['accion']}:{len(i['variables']) or 1}" for i in rep["incidentes"]),
            "columnas_100_nulas": len(cat.get("nula_100", [])), "columnas_observados_en_cero": len(cat.get("observados_en_cero", [])),
            "columnas_constantes_no_nulas": len(cat.get("constante_no_nula", [])),
            # E06 (detector cero_anomalo): sólo las ejecuciones anteriores a la integración lo tienen
            "columnas_cero_anomalo": (len(rep["deteccion_cero_anomalo"]["detectadas"])
                                      if "deteccion_cero_anomalo" in rep else "no_evaluado"),
            # etapa calidad: variables rotas del mes y tratamiento del catálogo
            "tratamiento": (rep.get("calidad") or {}).get("tratamiento", "no_evaluado"),
            "variables_rotas": len((rep.get("calidad") or {}).get("rotas", [])) if "calidad" in rep else "no_evaluado",
            "mes_degradado": (rep.get("calidad") or {}).get("degradado", "no_evaluado"),
            "celdas_faltantes": rep["faltantes"]["celdas"]}
    for clave, x in estr.items():
        pref = prefijo.get(clave, clave)
        d = x["distribucion"]
        fila.update({f"{pref}_id": x["id"], f"{pref}_score": x["score_corto"], f"{pref}_p50": d["cuantiles"]["0.5"],
                     f"{pref}_p99": d["cuantiles"]["0.99"], f"{pref}_media": d["media"],
                     f"{pref}_saturados": d["exactamente_0"] + d["exactamente_1"], f"{pref}_fraccion": x["fraccion"],
                     f"{pref}_envios": x["envios"], f"{pref}_prob_minima_enviada": x["probabilidad_minima_enviada"],
                     f"{pref}_modelos_sha12": "|".join(m[:12] for m in x["modelos_sha256"])})
    for pref, c in [("coinc", rep["coincidencia"])] + [(f"coinc_{i}", x) for i, x in
                                                        rep.get("coincidencias_extra", {}).items()]:
        if c is None:   # mes con la sustituta (todos-los-meses): el par de siempre no se midió; columnas vacías
            continue
        fila.update({f"{pref}_interseccion": c["interseccion"], f"{pref}_solo_recomendacion": c["solo_recomendacion"],
                     f"{pref}_solo_alternativa": c["solo_alternativa"], f"{pref}_jaccard": c["jaccard"],
                     f"{pref}_correlacion_rangos": c["correlacion_de_rangos"]})
    # Métricas retrospectivas (retrospectiva.py): sólo cuando ya llegaron los meses que etiquetan este mes
    disp = (retro or {}).get("disponibilidad", {})
    estado_target = "error" if (retro or {}).get("error") else disp.get("estado", rep["metricas_con_target"]["estado"])
    fila.update({"metricas_con_target": estado_target,
                 "etiqueta_falta_lista_de": "|".join(disp.get("falta", [])) if disp else
                 rep["metricas_con_target"]["requiere_listas_de"]})
    # Clases sólo si son definitivas (t+1 y t+2 recibidos); con t+1 solo, los ausentes van aparte como provisionales
    cl = (retro or {}).get("clases", {})
    prov = (retro or {}).get("provisional", {})
    fila.update({"target_regla_version": (retro or {}).get("version", ""),
                 "target_baja1": cl.get("BAJA+1", "pendiente"), "target_baja2": cl.get("BAJA+2", "pendiente"),
                 "target_continua": cl.get("CONTINUA", "pendiente"),
                 "target_retornos_t1_ausente_t2_presente": cl.get("ausentes_en_t1_que_vuelven_en_t2", "pendiente"),
                 "provisional_ausentes_t1": prov.get("ausentes_en_t1", "")})
    retro_por_clave = por_clave((retro or {}).get("estrategias", []))   # mismo orden que el reporte del mes
    for clave in estr:
        pref, r = prefijo.get(clave, clave), retro_por_clave.get(clave, {})
        for k in ("baja1_enviados", "baja2_enviados", "ganancia", "auc_baja2", "ganancia_maxima_ex_post",
                  "envios_ganancia_maxima_ex_post"):
            fila[f"{pref}_{k}"] = r.get(k, "pendiente")
        fila[f"{pref}_provisional_ausentes_t1_enviados"] = r.get("provisional_ausentes_en_t1_enviados", "")
    if rep.get("estrategias_no_disponibles"):   # reajuste que no entró en el plazo o falló: sin columnas ese mes
        fila["no_disponibles"] = "; ".join(f"{x['id']}: {x['motivo']}" for x in rep["estrategias_no_disponibles"])
    if rep.get("salida_de"):   # reajuste recomendado (todos-los-meses): de dónde salió la salida y, si fue la sustituta, por qué
        fila["salida_de"] = rep["salida_de"]["origen"]
        fila["salida_motivo"] = rep["salida_de"]["motivo"] or ""
    fila["catalogo_sha12"] = rep["catalogo"]["sha256"][:12]
    for k, v in t.items():
        fila[f"t_{k}"] = v
    fila["t_total_desde_entrada_s"] = est.get("total_desde_entrada_s")
    fila["pico_working_set_mb"] = rep["memoria"]["pico_working_set_mb"]
    return fila


def meses_completados(env: Entorno) -> list[int]:
    out = []
    for p in sorted((env.raiz / "registro" / "meses").glob("*.json")):
        est = json.loads(p.read_text(encoding="utf-8"))
        if est.get("estado") == "completado":
            out.append(int(est["mes"]))
    return out


def regenerar_reporte(env: Entorno, meses: list[int] | None = None) -> Path:
    """Una fila por mes completado, ordenadas; se reescribe entero (tmp + replace). Después, el reporte HTML de
    seguimiento (generar_html), con los mismos meses.

    Antes actualiza la retrospectiva (retrospectiva.actualizar) de los meses completados. Si falla, el reporte se
    regenera igual y esas filas quedan con metricas_con_target = error (la salida ya publicada no depende de esto).

    `meses`: los completados según la base, cuando la carpeta tiene registro (tarea 5.8); sin base, los de
    registro/meses/. De cada archivo de mes se toma solo lo que muestra la fila (tiempo total, recuperado).
    """
    reg = env.raiz / "registro"
    completados = {}
    if meses is not None:
        for m in meses:
            p = reg / "meses" / f"{m}.json"
            est = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"mes": m}
            completados[int(m)] = {**est, "estado": "completado"}
    for p in sorted((reg / "meses").glob("*.json")) if meses is None else []:
        est = json.loads(p.read_text(encoding="utf-8"))
        if est.get("estado") == "completado":
            completados[int(est["mes"])] = est
    retro_error = None
    try:
        R.actualizar(env.raiz, list(completados))
    except Exception as e:  # noqa: BLE001
        retro_error = repr(e)
        log.warning("No se pudo actualizar la retrospectiva: %s", retro_error)
    filas = []
    for mes, est in sorted(completados.items()):
        retro = {"error": retro_error} if retro_error else R.cargar(env.raiz, mes)
        filas.append(fila_reporte(env, mes, est, retro))
    destino = reg / "reporte_acumulado.csv"
    tmp = destino.with_name(destino.name + f".tmp-{os.getpid()}")
    campos = []
    for f in filas:
        campos += [k for k in f if k not in campos]
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos or ["mes"], lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    os.replace(tmp, destino)
    generar_html(env)
    return destino


def previos_sin_completar(env: Entorno, mes: int, base: tuple[set[int], set[int]] | None = None) -> list[int]:
    """Meses anteriores a `mes` que están en historia/ o en el registro sin ser historia inicial ni completados.

    Caso típico: un intento murió después de publicar (la historia del mes ya está) y antes de marcarlo completado.
    El mes siguiente no se procesa hasta reintentar (y así reconciliar) ese mes.

    `base` = (meses con intentos, meses completados) según la base, cuando la carpeta tiene registro (tarea 5.8);
    sin base, salen de registro/meses/.
    """
    inicial = {int(m) for m in env.cfg["historia"]["meses"]}
    candidatos = {int(p.stem.split("=")[1]) for p in (env.raiz / "historia").glob("foto_mes=*.parquet")}
    if base is not None:
        intentos, completos = base
        return sorted(m for m in candidatos | intentos if m < mes and m not in inicial and m not in completos)
    candidatos |= {int(p.stem) for p in (env.raiz / "registro" / "meses").glob("*.json")}
    out = []
    for m in sorted(c for c in candidatos if c < mes and c not in inicial):
        est_path = env.raiz / "registro" / "meses" / f"{m}.json"
        est = json.loads(est_path.read_text(encoding="utf-8")) if est_path.exists() else {}
        if est.get("estado") != "completado":
            out.append(m)
    return out


def anotar_intento(env: Entorno, rep: dict):
    with open(env.raiz / "registro" / "ejecuciones.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({k: v for k, v in rep.items() if k not in ("lecturas",)}, ensure_ascii=False, default=str) + "\n")

