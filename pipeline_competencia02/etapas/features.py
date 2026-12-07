"""Features del mes con la definición del entrenamiento (features.py): lags y deltas por fila sobre historia + mes.
Si el catálogo trae una estrategia de reajuste, las deja además en features/<mes>.parquet de la carpeta."""
from __future__ import annotations

import os
import shutil

from ..features import (comprobar_bloques, comprobar_escala, conteo_relleno, crear_prev, escalar, metodo_relleno,
                        nombres, salto_cierre, sql_limpieza, sql_mes, sql_razones, sql_rellena, sql_tratada)


def correr(ctx) -> dict:
    d = ctx.datos
    con, env, mes, rep = d["con"], d["env"], ctx.mes, d["rep"]
    v = ctx.resultados["validacion"]
    cols, n = ctx.resultados["perfil"]["columnas"], v["filas"]
    # bloques de variables que declara el catálogo (variables-de-tendencia-y-evento); sin ellos, las 760 de siempre
    variables = getattr(env, "cfg", {}).get("catalogo", {}).get("variables") or {}
    bloques = comprobar_bloques(variables.get("bloques"))
    # y la escala de los montos (estrategias-del-podio); una desconocida falla antes de calcular variables
    escala = comprobar_escala(variables.get("escala"))
    pred = nombres(cols, bloques)
    con.execute(f"CREATE VIEW crudo_mes AS SELECT * FROM read_parquet({v['hist'] + [env.leer(v['actual_pq'])]})")
    # las variables rotas se tratan antes de lags y deltas, con la máscara de la etapa calidad (la historia en disco
    # sigue con el valor crudo); con tratamiento «ninguno», src es la historia tal cual
    cal = ctx.resultados.get("calidad") or {"rotas": {}, "tratamiento": "ninguno"}
    con.execute(f"CREATE VIEW src_tratada AS {sql_tratada('crudo_mes', cal['rotas'], cal['tratamiento'])}")
    # y después la limpieza que declara el catálogo (cierre de trimestre, cambio de definición; limpieza-de-datos-rotos)
    limpieza = getattr(env, "cfg", {}).get("catalogo", {}).get("limpieza")
    con.execute(f"CREATE VIEW src_limpia AS {sql_limpieza('src_tratada', limpieza)}")
    salto = salto_cierre(con, "crudo_mes", "src_limpia", mes, limpieza)
    if salto:   # en un mes de cierre: tamaño del salto que llegó y del tratado, con la evidencia de calidad del mes
        rep.setdefault("calidad", {})["salto_cierre"] = salto
    # y al final el relleno de faltantes comunes que declara el catálogo (imputacion-de-faltantes), con sus variables y
    # su reemplazo escritos en el catálogo: la corrida no aprende nada
    relleno = getattr(env, "cfg", {}).get("catalogo", {}).get("relleno")
    metodo = metodo_relleno(relleno)   # un método desconocido falla antes de calcular variables
    con.execute(f"CREATE VIEW src_rellena AS {sql_rellena('src_limpia', cal['rotas'], relleno, limpieza)}")
    # los montos en la escala del catálogo (sin escala, una vista igual), antes de lags y deltas
    escalar(con, "src_rellena", "src_escalada", escala)
    # las razones del mes (si el catálogo declara el bloque) son columnas de la fuente: reciben lag y delta
    con.execute(f"CREATE VIEW src AS {sql_razones('src_escalada', bloques)}")
    if metodo != "ninguno":   # en la calidad del mes, aparte de las rotas: método y celdas rellenadas del mes
        rep.setdefault("calidad", {})["relleno"] = {
            "metodo": metodo, "variables": len(relleno.get("variables") or []),
            "celdas": conteo_relleno(con, "src_limpia", cal["rotas"], relleno, limpieza, [mes]).get(str(mes))}
    crear_prev(con, "src")
    futuro, n_k, con_l1, con_l2 = con.execute(
        f"SELECT (SELECT count(*) FROM prev WHERE m1 >= foto_mes OR m2 >= m1), count(*), count(m1), count(m2) "
        f"FROM prev WHERE foto_mes = {mes}").fetchone()
    if futuro:
        raise RuntimeError("hay observaciones previas con mes >= al actual")
    feat = d["diag"] / f"features_{mes}.parquet"
    con.execute(f"COPY ({sql_mes('src', cols, mes, bloques)}) TO '{feat.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    n_feat = con.execute(f"SELECT count(*) FROM read_parquet('{env.leer(feat)}')").fetchone()[0]
    if n_feat != n or n_k != n:
        raise RuntimeError(f"features con {n_feat} filas para {n} clientes")
    rep["features"] = {"archivo": f"diagnosticos/{mes}/{feat.name}", "filas": int(n_feat), "predictores": len(pred), "bloques": list(bloques),
                       "con_lag1": int(con_l1), "con_lag2": int(con_l2), "clientes_sin_historia": int(n_k - con_l1)}
    if escala != "ninguna":   # sin escala, el reporte de siempre
        rep["features"]["escala"] = escala
    # con una estrategia de reajuste en el catálogo, las variables del mes quedan además en features/<mes>.parquet:
    # de ahí las lee el reajuste de los meses siguientes, sin recalcularlas (reajuste-mensual, decisión 8). Es una
    # copia del archivo del diagnóstico; un reintento del mes la pisa (tmp + replace)
    if getattr(env, "cfg", {}).get("catalogo", {}).get("reajuste"):
        destino = env.raiz / "features" / f"{mes}.parquet"
        destino.parent.mkdir(exist_ok=True)
        tmp = destino.with_name(destino.name + f".tmp-{os.getpid()}")
        shutil.copyfile(feat, tmp)
        os.replace(tmp, destino)
        rep["features"]["guardadas_en"] = f"features/{destino.name}"
    return {"archivo": feat, "predictores": pred, "filas": int(n_feat)}
