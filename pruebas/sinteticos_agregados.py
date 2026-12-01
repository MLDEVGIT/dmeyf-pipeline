"""Datos sintéticos para probar `agregados.actualizar` contra el Postgres local, sin el dataset ni la muestra.

Una carpeta de ejecución con tres meses publicados (202001, 202002, 202003): `reporte.json`, decisiones, historia en
Parquet (solo `numero_de_cliente`) y un catálogo de dos estrategias con modelos LightGBM chicos (para h_importancia).
202003 madura la clase de 202001: los clientes que faltan en 202002 son BAJA+1 y los que están en 202002 pero no en
202003, BAJA+2. 21.000 clientes, para que la curva de ganancia llegue a los 20.000 envíos (80 puntos por estrategia).

La calidad tiene 152 variables, como el dataset. `calidad_historia` trae `meses_historia` meses anteriores a 202001
más los meses ya publicados, como la etapa de calidad real (la historia crece mes a mes), con algunas proporciones
`None`. `registrar_corridas` agrega las filas de `corrida`, `publicacion`, `control_calidad` y `etapa` de cada mes, para
que corra también el bloque `INSERT … SELECT` de `actualizar`.

Todo sale de una semilla fija: dos carpetas armadas con los mismos argumentos son iguales.

Por qué no la muestra chica (DMEYF_MUESTRA_CONFIG, la de test_importancia.py y test_punta_a_punta.py): sin esa variable
la prueba se omite (en GitHub Actions no está), procesar tres meses lleva minutos, y para que madure uno hacen falta
tres meses procesados con inferencia. Lo sintético corre siempre y en segundos.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

from pipeline_competencia02 import agregados as A
from pipeline_competencia02.comun import anterior, sha256

MESES = (202001, 202002, 202003)
VARIABLES = [f"v{i:03d}" for i in range(152)]
ESTRATEGIAS = (("rec", "recomendacion"), ("alt", "alternativa"))
CLIENTES = 21_000
ETAPAS = ("recepcion", "calidad", "inferencia", "publicar", "agregados_y_reporte", "respaldo")


def _meses_antes(mes: int, n: int) -> list[int]:
    out = []
    for _ in range(n):
        mes = anterior(mes)
        out.append(mes)
    return sorted(out)


def _proporciones(rng, n_var: int) -> list[list[float | None]]:
    p = [[float(rng.uniform(0, 0.3)), float(rng.uniform(0, 0.05))] for _ in range(n_var)]
    for i in rng.choice(n_var, size=3, replace=False):   # alguna proporción sin dato
        p[i][int(rng.integers(0, 2))] = None
    return p


def _catalogo(raiz: Path, rng) -> str:
    (raiz / "modelos").mkdir(parents=True)
    X = rng.normal(size=(600, 25))
    y = (X[:, 3] + 0.5 * X[:, 7] + rng.normal(scale=0.5, size=600) > 0).astype(int)
    nombres = VARIABLES[:25]
    estrategias = []
    for id_, _ in ESTRATEGIAS:
        modelos = []
        for s in (1, 2):
            b = lgb.train({"objective": "binary", "seed": s, "verbose": -1, "num_leaves": 7, "num_threads": 1,
                           "feature_fraction": 0.7, "deterministic": True}, lgb.Dataset(X, y, feature_name=nombres), 15)
            archivo = f"{id_}_s{s}.txt"
            b.save_model(str(raiz / "modelos" / archivo))
            modelos.append({"archivo": archivo})
        estrategias.append({"id": id_, "modelos": modelos})
    (raiz / "modelos" / "estrategias.json").write_text(json.dumps({"nombre": "sintetico", "estrategias": estrategias}),
                                                       encoding="utf-8")
    return sha256(raiz / "modelos" / "estrategias.json")


def armar(raiz: Path, meses_historia: int = 2, semilla: int = 0) -> Path:
    """Escribe la carpeta en `raiz` (que no tiene que existir) y la devuelve."""
    rng = np.random.default_rng(semilla)
    raiz.mkdir(parents=True)
    huella = _catalogo(raiz, rng)
    (raiz / "entorno.json").write_text(json.dumps({"catalogo": {"nombre": "sintetico", "sha256": huella}}),
                                       encoding="utf-8")
    clientes = np.arange(1, CLIENTES + 1, dtype=np.int64)
    baja1 = rng.random(CLIENTES) < 0.05                 # faltan en 202002 y en 202003
    baja2 = ~baja1 & (rng.random(CLIENTES) < 0.04)      # están en 202002, faltan en 202003
    presentes = {202001: clientes, 202002: clientes[~baja1], 202003: clientes[~baja1 & ~baja2]}
    (raiz / "historia").mkdir()
    con = duckdb.connect()
    try:
        for m, cli in presentes.items():
            df = pd.DataFrame({"numero_de_cliente": cli})   # noqa: F841 — duckdb la lee por nombre
            con.execute(f"COPY (SELECT * FROM df) TO '{(raiz / 'historia' / f'foto_mes={m}.parquet').as_posix()}' "
                        "(FORMAT parquet)")
    finally:
        con.close()
    hist = {m: _proporciones(rng, len(VARIABLES)) for m in _meses_antes(MESES[0], meses_historia)}
    for i, mes in enumerate(MESES):
        cli = presentes[mes]
        d = raiz / "diagnosticos" / str(mes)
        d.mkdir(parents=True)
        dec = {"numero_de_cliente": cli}
        estrategias = []
        for id_, rol in ESTRATEGIAS:
            extra = np.isin(cli, clientes[baja2]) * rng.uniform(0.2, 0.6)
            p = np.clip(rng.beta(1, 30, size=len(cli)) + extra * rng.random(len(cli)), 0, 1)
            fraccion = 0.03 + 0.01 * len(estrategias)
            env = p >= np.quantile(p, 1 - fraccion)
            dec[f"probabilidad_{id_}"], dec[f"enviar_{id_}"] = p, env.astype(int)
            estrategias.append({
                "id": id_, "rol": rol, "objetivo": "binaria", "score_corto": "lgbm", "semillas": [1, 2],
                "fraccion": fraccion, "corte": {"fuente": "validacion 201910"}, "envios": int(env.sum()),
                "probabilidad_minima_enviada": float(p[env].min()),
                "distribucion": {"cuantiles": {"0.5": float(np.quantile(p, 0.5)), "0.99": float(np.quantile(p, 0.99))},
                                 "media": float(p.mean()), "exactamente_0": int((p == 0).sum()),
                                 "exactamente_1": int((p == 1).sum())}})
        pd.DataFrame(dec).to_csv(d / f"decisiones_{mes}.csv", index=False)
        rotas = {str(m): [VARIABLES[j] for j in range(10 + k, 13 + k)] for k, m in enumerate(sorted(hist))}
        reporte = {
            "validacion": {"clientes": int(len(cli))},
            "catalogo": {"nombre": "sintetico", "sha256": huella},
            "estrategias": estrategias,
            "coincidencia": {"interseccion": int(rng.integers(100, 600)), "jaccard": float(rng.random()),
                             "correlacion_de_rangos": float(rng.random())},
            "incidentes": [
                {"regla": "variable_rota", "accion": "avisar", "tipo": "calidad_datos",
                 "variables": VARIABLES[5 + i:8 + i]},
                {"regla": "columna_nueva", "accion": "ignorar", "tipo": "esquema", "variables": []},
                {"regla": f"regla_del_mes_{i}", "accion": "rechazar" if i == 1 else "avisar", "tipo": "otro",
                 "variables": [VARIABLES[0]]}],
            "calidad": {"degradado": i == 2, "meses_con_rotas_en_la_historia": rotas},
            "calidad_historia": {str(m): dict(zip(VARIABLES, pm)) for m, pm in sorted(hist.items())},
        }
        (d / "reporte.json").write_text(json.dumps(reporte), encoding="utf-8")
        hist[mes] = _proporciones(rng, len(VARIABLES))   # el mes publicado entra en la historia del siguiente
    return raiz


def registrar_corridas(con, raiz: Path) -> dict[int, int]:
    """Por mes de la carpeta: una corrida completada y publicada, su control de calidad (una fila por variable) y sus
    etapas, con horas fijas. Devuelve {mes: corrida_id}. Escribe en el esquema que `con` tenga en uso."""
    rng = np.random.default_rng(1)
    cur = con.cursor()
    out = {}
    hora = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    for mes in MESES:
        cur.execute("INSERT INTO corrida (tipo, mes, estado, quien, maquina, pid) "
                    "VALUES ('mensual', %s, 'completada', 'prueba', 'local', 1) RETURNING id", (mes,))
        cid = cur.fetchone()[0]
        cur.execute("INSERT INTO publicacion (corrida_id, mes, estado, sha256_salida, sha256_historia, "
                    "sha256_decisiones, publicada) VALUES (%s, %s, 'publicado', 'a', 'b', 'c', %s)", (cid, mes, hora))
        for v, (ceros, nulos) in zip(VARIABLES, _proporciones(rng, len(VARIABLES))):
            psi = None if v == VARIABLES[1] else float(rng.random())
            cur.execute("INSERT INTO control_calidad (corrida_id, mes, variable, prop_ceros, prop_faltantes, psi, "
                        "decision) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        (cid, mes, v, ceros, nulos, psi, "rota" if v in VARIABLES[5:8] else "sana"))
        for orden, nombre in enumerate(ETAPAS, 1):
            inicio = hora + timedelta(seconds=10 * orden)
            cur.execute("INSERT INTO etapa (corrida_id, orden, nombre, estado, inicio, fin, filas, pico_memoria_mb) "
                        "VALUES (%s, %s, %s, 'completada', %s, %s, %s, %s)",
                        (cid, orden, nombre, inicio, inicio + timedelta(seconds=orden + 0.25), 1000 * orden, 100 + orden))
        out[mes] = cid
    con.commit()
    cur.close()
    return out


def volcar(con, esquema: str) -> dict[str, list[tuple]]:
    """Las tablas de lectura (`agregados.TABLAS` y h_importancia) del esquema, sin la columna `actualizado` (la hora
    de escritura), con las filas ordenadas: dos esquemas con las mismas filas dan el mismo volcado."""
    cur = con.cursor()
    out = {}
    for t in sorted((*A.TABLAS, "h_importancia")):
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s "
                    "AND column_name <> 'actualizado' ORDER BY ordinal_position", (esquema, t))
        cols = [r[0] for r in cur.fetchall()]
        cur.execute(f"SELECT {', '.join(cols)} FROM {esquema}.{t}")
        out[t] = [tuple(cols)] + sorted((tuple(r) for r in cur.fetchall()), key=repr)
    con.commit()
    cur.close()
    return out


def guardar(volcado: dict[str, list[tuple]], destino: Path) -> None:
    """Un CSV por tabla (valores con repr, para que un float que cambia en el último dígito se vea en un diff)."""
    destino.mkdir(parents=True, exist_ok=True)
    for t, filas in volcado.items():
        with open(destino / f"{t}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(filas[0])
            w.writerows([repr(x) for x in fila] for fila in filas[1:])
