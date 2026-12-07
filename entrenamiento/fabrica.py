"""Fábrica de modelos: entrena un catálogo completo desde la historia de 2019 y el target versión 2, sin reutilizar nada.

Entrada (la arman, en este orden, entrenamiento/legado/02, 03, 04 y experimentos/tc01_target_2019 desde el dataset del
curso): las features de 2019 (RUTAS.features_2019) y el target versión 2 (RUTAS.target_2019_v2). De cada catálogo
versionado (catalogo/estrategias_<nombre>.json) se toman las estrategias, las semillas, los hiperparámetros, las
rondas y los cortes del equipo: la fábrica no decide nada, solo rehace los modelos (diseño, decisión 10).

Entrenamiento igual al de TC01/CE02 (experimentos/ce02_entrenar.py): train 201903–201906, un Dataset binado por
objetivo (max_bin y data_random_seed del catálogo), `deterministic=True`, una semilla por modelo. El modelo se guarda
con los nombres de las 760 features. Como es determinista, el sha256 de cada modelo se compara con el del catálogo
del equipo: si coincide, es el mismo modelo; si no, queda anotado (tarea 3.4 compara las métricas).

Muestreo de CONTINUA (cambio muestreo-de-continua): una estrategia que declara `muestreo_continua` en el catálogo
entrena cada modelo con todas las BAJA+1 y BAJA+2 y una fracción f de las CONTINUA, con peso 1/f, elegidas por
`muestra_continua` a partir de la semilla del modelo. El subconjunto sale de `Dataset.subset` del Dataset completo
(hereda sus bins). Sin el campo, o con f = 1, el camino es el de siempre y los modelos son los mismos.

Peso por clase (cambio peso-de-baja1): una estrategia que declara `pesos_clase` ({"CONTINUA": 1, "BAJA+1": w,
"BAJA+2": 1}) entrena con todas las filas (o la muestra, si además declara muestreo) en un `Dataset.subset` del
completo, con el peso de cada fila = peso de su clase (× 1/f si es una CONTINUA conservada). Sin el campo, o con todos
los pesos en 1, el camino es el de siempre.

BAJA+3 (cambio peso-de-baja3): un binario que declara `baja3` ({"meses": [201903, 201904, 201905], "sha256": <de
experimentos/tc03_target_b3>, "filas": {mes: n}}) y "BAJA+3": w3 en `pesos_clase` entrena con las BAJA+3 de esos meses
como positivas a peso w3. La etiqueta se lee de RUTAS.target_2019_b3 (`cargar_baja3`, solo si alguna estrategia la
declara, con su sha256 comprobado antes de entrenar). El `Dataset` compartido no cambia (etiqueta `clase > 0`): el
renglón entrena sobre `Dataset.subset(filas).construct()` con `set_label` y `set_weight` después, y su clase lleva un 3
en las filas BAJA+3 (`CLASES`), así que el muestreo las conserva como a las bajas. `plan` rechaza, antes de cargar
datos, `baja3` en un objetivo que no es binario, en un mes fuera de particiones.MESES_BAJA3 o sin su peso (y al revés).

Relleno de faltantes (cambio imputacion-de-faltantes): un catálogo que declara `relleno` en su raíz entrena con las
variables rellenadas por features.sql_rellena, después del tratamiento de rotas y la limpieza, con las variables y el
reemplazo escritos en el catálogo (los mismos que usa la corrida). Sin el campo, las variables son las de siempre.

Variables por estrategia (cambio modelo-de-respaldo): una estrategia que declara `variables` (solo_mes, excluidas)
entrena con esa parte de las columnas de X (catalogo.predictores_de), en un Dataset binado propio, y el modelo se
guarda con esos nombres; el manifiesto dice cuántas son y su huella (`fabrica.variables_por_estrategia`). Sin el
campo, el camino es el de siempre.

Variante para los pliegues (cambio regla-de-mejora-con-pliegues, PLAN_PRUEBAS.md § 35): con --meses distintos de
201903–201906, --objetivo (solo las estrategias de ese objetivo) o --semillas-extra N (N modelos más por estrategia, con
las semillas siguientes a la última), la fábrica entrena en --modelos una variante del catálogo: `adaptar_a_meses`
recorta los meses con BAJA+3 al horizonte de la ventana y vuelve a aprender el relleno con sus meses, y el manifiesto
dice los meses en `fabrica.meses`. Cada variante va en su carpeta, con una marca (`comprobar_carpeta`: meses, catálogo
y sha256 del catálogo). Una variante no se sube con --subir (pisaría el catálogo publicado). La clase de
201907 se lee de RUTAS.target_2019_jul y la de 201910, de RUTAS.target_2019_oct (particiones.rutas_target).

Ventana publicada (cambio todos-los-meses): un catálogo que declara `meses_train` (cf01_m25_t10: 201903–201910) se
entrena y se sube con esa ventana sin --meses (catalogo.meses_train); para él, la variante es cualquier otra.

Reanudable por modelo: cada modelo se escribe aparte y se renombra al terminar; al relanzar, los modelos que ya
están no se reentrenan. Un modelo compartido por dos catálogos (ce02 y ce02_b20m10) se entrena una sola vez.

Salida, en RUTAS.modelos (o --modelos):
  <archivo de cada modelo, como en el catálogo>   p. ej. binario_ce02_20s/semilla_20261124.txt
  estrategias_<nombre>.json                       el catálogo con el sha256 de los modelos fabricados; es el que se
                                                  usa con `preparar_ejecucion --catalogo <esta ruta>`
  fabrica_<nombre>.json                           modelo por modelo: sha256 obtenido y del equipo, tiempo, versiones
Con --subir, la carpeta se copia a gs://<bucket>/catalogo/<nombre>/ (gcloud storage rsync).

Con la muestra chica (DMEYF_CONFIG=<muestra>/config.toml), --muestra: el target es otro y los modelos también.

Uso: python -m entrenamiento.fabrica --catalogo ce02 [--hilos 8] [--modelos DIR] [--subir] [--muestra] [--primeros N]
     python -m entrenamiento.fabrica --catalogo cf01 --meses 201903 201904 --objetivo binary --semillas-extra 60 \
            --modelos DIR/pliegues/201906/cf01
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

import duckdb
import lightgbm as lgb
import numpy as np

from evaluacion import particiones as P
from pipeline_competencia02 import calidad
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.features import KEYS, comprobar_bloques, comprobar_escala, crear_src, metodo_relleno, sql_mes
from pipeline_competencia02.config import RUTAS, gcloud, mostrar

CLASES = {"CONTINUA": 0, "BAJA+1": 1, "BAJA+2": 2, "BAJA+3": 3}   # BAJA+3: solo en la clase de un renglón con baja3
BUCKET = K.BUCKET
LOTE = 100
ULTIMO_MES_PERMITIDO = 201912   # CONSIGNA R1: estrategias y modelos solo con 201901–201912


class MesNoPermitido(ValueError):
    pass


def comprobar_meses(meses) -> tuple[int, ...]:
    """Candado de la fábrica: ningún mes posterior a 201912 entra al entrenamiento. Corre antes de leer nada."""
    meses = tuple(int(m) for m in meses)
    fuera = [m for m in meses if m > ULTIMO_MES_PERMITIDO]
    if fuera:
        raise MesNoPermitido(f"meses posteriores a {ULTIMO_MES_PERMITIDO} en la configuración: {fuera}")
    return meses


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def vista_features(con, meses: list[int], tratamiento: str, historia: Path | None = None,
                   limpieza: dict | None = None, relleno: dict | None = None, bloques=(), escala=None,
                   inyectar: dict | None = None) -> dict:
    """Crea la vista `f` con las features de `meses`. Sin tratamiento, las versionadas (RUTAS.features_2019). Con un
    tratamiento, las calcula desde la historia cruda igual que la corrida mensual: máscara de calidad.py (cada mes
    contra los anteriores, umbrales de la política), features.sql_tratada, features.sql_limpieza (la limpieza del
    catálogo) y features.sql_rellena (el relleno de faltantes del catálogo) antes de lags y deltas, y sql_mes.
    `bloques`: los bloques de variables del catálogo (features.BLOQUES), calculados con las mismas funciones que la
    corrida; la historia se corta en el último de `meses`, así que ninguna ventana ve meses posteriores. `escala`: la de
    los montos del catálogo (features.escalar, estrategias-del-podio), también sobre la historia cruda.
    `inyectar` (S01, PLAN_PRUEBAS.md § 43; solo para medir, nunca para entrenar): {mes: variables} que llegan en 0
    para todos los clientes de ese mes, como en C02; la detección y el tratamiento las ven como a una rotura real.
    Devuelve la máscara usada (mes -> variables rotas)."""
    bloques = comprobar_bloques(bloques)   # un bloque desconocido falla antes de leer datos
    if comprobar_escala(escala) != "ninguna" and tratamiento == "ninguno":
        raise ValueError("la escala se aplica sobre la historia cruda: no con las features versionadas sin tratar")
    if bloques and tratamiento == "ninguno":
        raise ValueError("los bloques se calculan sobre la historia cruda: no con las features versionadas sin tratar")
    if tratamiento == "ninguno" and limpieza:
        raise ValueError("la limpieza se aplica sobre la historia cruda: no con las features versionadas sin tratar")
    if metodo_relleno(relleno) != "ninguno" and tratamiento == "ninguno":
        raise ValueError("el relleno se aplica sobre la historia cruda: no con las features versionadas sin tratar")
    if tratamiento == "ninguno":
        feats = ", ".join(f"'{(RUTAS.features_2019 / f'features_{m}.parquet').as_posix()}'" for m in meses)
        con.execute(f"CREATE TEMP VIEW f AS SELECT * FROM read_parquet([{feats}])")
        return {}
    historia = historia or RUTAS.historico_2019
    con.execute(f"CREATE TEMP VIEW crudo AS SELECT * FROM read_parquet('{Path(historia).as_posix()}') "
                f"WHERE foto_mes <= {max(meses)}")
    cols = [c for c, *_ in con.execute("DESCRIBE crudo").fetchall() if c not in KEYS]
    if inyectar:
        inyectar_ceros(con, inyectar, cols, max(meses))
    props = calidad.proporciones_por_mes(con, "crudo", cols)
    rotas = {m: v for m, v in calidad.detectar_historia(props, calidad.umbrales()).items() if v}
    crear_src(con, "crudo", rotas, tratamiento, limpieza, relleno, bloques, escala)
    con.execute("CREATE TEMP TABLE f AS " + " UNION ALL ".join(f"SELECT * FROM ({sql_mes('src', cols, m, bloques)})"
                                                                for m in meses))
    return rotas


def inyectar_ceros(con, inyectar: dict, cols: list[str], ultimo: int) -> None:
    """Reemplaza la vista `crudo` por una con las variables de `inyectar` ({mes: variables}) en 0 para todos los
    clientes de cada mes. Una variable que no existe o un mes posterior a `ultimo` (el último que se lee) son errores."""
    por_variable: dict[str, list[int]] = {}
    for mes, vs in inyectar.items():
        if int(mes) > ultimo:
            raise ValueError(f"inyección en {mes}, posterior al último mes leído ({ultimo})")
        for v in vs:
            por_variable.setdefault(v, []).append(int(mes))
    faltan = sorted(set(por_variable) - set(cols))
    if faltan:
        raise ValueError(f"variables a inyectar que no están en la historia: {faltan}")
    rep = ", ".join(f'CASE WHEN foto_mes IN ({", ".join(map(str, sorted(ms)))}) THEN 0 ELSE "{v}" END AS "{v}"'
                    for v, ms in sorted(por_variable.items()))
    con.execute("ALTER VIEW crudo RENAME TO crudo_sin_inyectar")
    con.execute(f"CREATE TEMP VIEW crudo AS SELECT * REPLACE ({rep}) FROM crudo_sin_inyectar")


def resumen_relleno(relleno: dict | None) -> dict:
    """Lo que el manifiesto dice del relleno del catálogo: método, cuántas variables y cuáles quedaron fuera."""
    metodo = metodo_relleno(relleno)   # un método desconocido falla antes de leer datos
    if metodo == "ninguno":
        return {"metodo": "ninguno"}
    return {"metodo": metodo, "variables": len(relleno.get("variables") or []),
            "excluidas": sorted(relleno.get("excluidas") or {}),
            "con_reemplazo": len(relleno.get("reemplazo") or {}) if metodo == "ultimo_valor_mediana" else 0}


def cargar_entrenamiento(predictores: list[str], meses=P.ENTRENAMIENTO,
                         tratamiento: str = "ninguno", limpieza: dict | None = None,
                         relleno: dict | None = None, bloques=(), escala=None) -> tuple[np.ndarray, np.ndarray]:
    """X (float64, NULL -> NaN) y clase (0, 1, 2) de los meses (201903–201906), ordenados por mes y cliente."""
    meses = comprobar_meses(meses)
    con = duckdb.connect()
    try:
        tgt = P.leer_target(con, P.rutas_target(RUTAS, meses), meses).df()  # control de meses: antes de leer
        vista_features(con, list(meses), tratamiento, limpieza=limpieza, relleno=relleno, bloques=bloques,
                       escala=escala)
        con.register("tgt_df", tgt)
        con.execute("CREATE TEMP TABLE j AS SELECT f.numero_de_cliente, f.foto_mes, tgt_df.clase_ternaria, "
                    "row_number() OVER (ORDER BY f.foto_mes, f.numero_de_cliente) - 1 AS fila "
                    "FROM f JOIN tgt_df USING (numero_de_cliente, foto_mes)")
        n_f = con.execute("SELECT count(*) FROM f").fetchone()[0]
        n, nulos = con.execute("SELECT count(*), count(*) FILTER (WHERE clase_ternaria IS NULL) FROM j").fetchone()
        if n != n_f or nulos:
            raise RuntimeError(f"features {n_f} filas, con target {n}, target nulo {nulos}")
        clase = np.array([CLASES[c] for c in con.execute("SELECT clase_ternaria FROM j ORDER BY fila")
                          .fetchnumpy()["clase_ternaria"]], dtype="int8")
        return matriz(con, predictores, n), clase
    finally:
        con.close()


def matriz(con, predictores: list[str], n: int) -> np.ndarray:
    """X (float64, NULL -> NaN) de las `n` filas de la tabla `j` (numero_de_cliente, foto_mes, fila), con las
    variables de la vista o tabla `f`, en el orden de `fila` y de `predictores`. De a LOTE columnas, para no duplicar
    la matriz en memoria. La usan la fábrica y el reajuste de la corrida (pipeline_competencia02/reajuste.py)."""
    X = np.empty((n, len(predictores)), dtype="float64")
    for i in range(0, len(predictores), LOTE):
        cols = predictores[i:i + LOTE]
        sel = ", ".join(f'CAST(f."{c}" AS DOUBLE) AS "{c}"' for c in cols)
        df = con.execute(f"SELECT {sel} FROM f JOIN j USING (numero_de_cliente, foto_mes) ORDER BY j.fila").df()
        X[:, i:i + len(cols)] = df.to_numpy(dtype="float64", na_value=np.nan)
    return X


def dataset_binado(X: np.ndarray, etiqueta: np.ndarray, predictores: list[str], params: dict) -> lgb.Dataset:
    """El Dataset de LightGBM con que se entrena un objetivo: binado una vez (max_bin y data_random_seed de los
    hiperparámetros) y compartido por todas sus semillas. Una sola función para la fábrica y para el reajuste de la
    corrida: con las mismas filas, la misma etiqueta y los mismos hiperparámetros dan el mismo modelo."""
    return lgb.Dataset(X, label=etiqueta, feature_name=predictores, free_raw_data=False,
                       params={"max_bin": params.get("max_bin"), "data_random_seed": params.get("data_random_seed"),
                               "verbosity": -1}).construct()


def necesita_baja3(cat: dict) -> dict | None:
    """El `baja3` que declaran las estrategias del catálogo (el mismo en todas las que lo declaran), o None."""
    declarados = {json.dumps(e["baja3"], sort_keys=True) for e in cat["estrategias"] if e.get("baja3")}
    if len(declarados) > 1:
        raise ValueError("las estrategias del catálogo declaran etiquetas BAJA+3 distintas")
    return json.loads(declarados.pop()) if declarados else None


def cargar_baja3(meses, baja3: dict, clase: np.ndarray, ruta: Path | None = None,
                 comprobar_sha: bool = True) -> tuple[np.ndarray, dict]:
    """Vector booleano BAJA+3 alineado con las filas de cargar_entrenamiento (mes, cliente), falso fuera de
    baja3["meses"] (201906). Comprueba, antes de devolver nada: el sha256 del archivo contra el catálogo (salvo
    `comprobar_sha=False`, la muestra chica), que cubre todas las filas de sus meses, que la clase leída es la misma
    que `clase` (mismo orden) y que toda BAJA+3 es CONTINUA."""
    meses = comprobar_meses(meses)
    meses_b3 = P.comprobar_meses_baja3(baja3["meses"], meses)
    ruta = Path(ruta or RUTAS.target_2019_b3)
    leido = sha256(ruta)
    if comprobar_sha and leido != baja3["sha256"]:
        raise ValueError(f"la etiqueta BAJA+3 ({mostrar(ruta)}) no es la del catálogo: sha256 {leido[:12]}… contra "
                         f"{str(baja3['sha256'])[:12]}…; rehacerla con experimentos.tc03_target_b3")
    con = duckdb.connect()
    try:
        tgt = P.leer_target(con, P.rutas_target(RUTAS, meses), meses).df()
        con.register("tgt_df", tgt)
        lista = ", ".join(map(str, meses_b3))
        r = con.execute(f"""
            SELECT t.clase_ternaria, coalesce(b.baja3, false) AS baja3,
                   t.foto_mes IN ({lista}) AND b.baja3 IS NULL AS falta
            FROM tgt_df t LEFT JOIN (SELECT * FROM read_parquet('{ruta.as_posix()}') WHERE foto_mes IN ({lista})) b
                 USING (numero_de_cliente, foto_mes)
            ORDER BY t.foto_mes, t.numero_de_cliente""").fetchnumpy()
        por_mes = dict(con.execute(f"SELECT foto_mes, count(*) FILTER (WHERE baja3) FROM read_parquet("
                                   f"'{ruta.as_posix()}') WHERE foto_mes IN ({lista}) GROUP BY 1").fetchall())
    finally:
        con.close()
    leida = np.array([CLASES[c] for c in r["clase_ternaria"]], dtype="int8")
    b3 = np.asarray(r["baja3"], bool)
    if len(leida) != len(clase) or not np.array_equal(leida, clase):
        raise RuntimeError("la etiqueta BAJA+3 no se alinea con las filas de entrenamiento")
    if np.asarray(r["falta"], bool).any():
        raise RuntimeError(f"la etiqueta BAJA+3 no cubre todas las filas de {list(meses_b3)}")
    if (b3 & (clase != CLASES["CONTINUA"])).any():
        raise RuntimeError("hay BAJA+3 que no son CONTINUA en el target versión 2")
    return b3, {"meses": list(meses_b3), "filas": {str(m): int(por_mes.get(m, 0)) for m in meses_b3},
                "archivo": mostrar(ruta), "sha256_leido": leido, "sha256_catalogo": baja3.get("sha256")}


def parametros(base: dict, semilla: int, objetivo: str, num_class: int | None, hilos: int) -> dict:
    p = {**base, "seed": semilla, "num_threads": hilos, "objective": objetivo}
    if objetivo == "multiclass":
        p["num_class"] = num_class
    return p


def muestra_continua(clase: np.ndarray, fraccion: float, semilla: int, peso: float | None = None
                     ) -> tuple[np.ndarray, np.ndarray]:
    """Filas y pesos del modelo de semilla `semilla` con muestreo de CONTINUA (design, decisión 2).

    Todas las BAJA+1 y BAJA+2, más round(fraccion · n_continua) CONTINUA elegidas sin reposición con
    numpy.random.default_rng(semilla) entre los índices de las CONTINUA en el orden del entrenamiento (mes, cliente).
    Las filas vuelven en orden creciente; las CONTINUA pesan `peso` (1/fraccion si no se da) y las bajas 1.
    Depende solo de la clase (su orden), la fracción y la semilla: reanudar o fabricar en otra máquina da lo mismo."""
    if not 0 < fraccion <= 1:
        raise ValueError(f"fracción de CONTINUA fuera de (0, 1]: {fraccion}")
    continua = np.flatnonzero(clase == CLASES["CONTINUA"])
    elegidas = np.random.default_rng(semilla).choice(continua, size=round(fraccion * len(continua)), replace=False)
    filas = np.sort(np.concatenate([np.flatnonzero(clase != CLASES["CONTINUA"]), elegidas]))
    pesos = np.where(clase[filas] == CLASES["CONTINUA"], 1 / fraccion if peso is None else peso, 1.0)
    return filas, pesos


def huella_filas(filas: np.ndarray) -> str:
    """sha256 de los índices de las filas con que entrena un modelo (int64, en orden). Va al informe de la fábrica:
    la medición con pliegues comprueba con ella que cada semilla sorteó otra muestra (PLAN_PRUEBAS.md § 39, punto 2)."""
    return hashlib.sha256(np.ascontiguousarray(filas, dtype="<i8").tobytes()).hexdigest()


def con_muestreo(r: dict) -> bool:
    """¿El renglón entrena con muestreo? Sin `muestreo_continua` o con fracción 1, no (camino de siempre)."""
    m = r.get("muestreo")
    return bool(m) and m["fraccion"] < 1


def con_baja3(r: dict) -> bool:
    """¿El renglón entrena con BAJA+3 como positiva? Solo si declara `baja3` (binario, peso-de-baja3)."""
    return bool(r.get("baja3"))


def con_pesos_clase(r: dict) -> bool:
    """¿El renglón declara algún peso por clase distinto de 1? Sin `pesos_clase`, no (camino de siempre)."""
    return any(float(v) != 1 for v in (r.get("pesos_clase") or {}).values())


def filas_y_pesos(r: dict, clase: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """Filas y pesos del modelo del renglón `r`, o None si entrena con todas las filas sin pesos (camino de siempre).

    Con muestreo, la muestra de `muestra_continua` (bajas y una fracción de CONTINUA, CONTINUA con peso 1/f); si no,
    todas las filas con peso 1. Después, cada peso se multiplica por el de la clase de la fila (`pesos_clase`, 1 para
    las clases que no nombra)."""
    if not (con_muestreo(r) or con_pesos_clase(r) or con_baja3(r)):
        return None
    if con_muestreo(r):
        filas, pesos = muestra_continua(clase, r["muestreo"]["fraccion"], r["semilla"], r["muestreo"].get("peso"))
    else:
        filas, pesos = np.arange(len(clase)), np.ones(len(clase))
    pc = r.get("pesos_clase") or {}
    desconocidas = set(pc) - set(CLASES)
    if desconocidas:
        raise ValueError(f"pesos_clase con clases desconocidas: {sorted(desconocidas)}")
    por_clase = np.array([float(pc.get(k, 1)) for k in sorted(CLASES, key=CLASES.get)])
    if np.any(por_clase <= 0):
        raise ValueError(f"pesos_clase tiene que ser positivo: {pc}")
    return filas, pesos * por_clase[clase[filas]]


def validar_baja3(e: dict) -> None:
    """`baja3` solo en un binario, con meses de particiones.MESES_BAJA3 y con "BAJA+3" en `pesos_clase` (y al revés).
    El error nombra la estrategia."""
    b3, tiene_peso = e.get("baja3"), "BAJA+3" in (e.get("pesos_clase") or {})
    if b3 and e["objetivo"] != "binary":
        raise ValueError(f"{e['id']}: BAJA+3 solo en el binario, no en {e['objetivo']}")
    if bool(b3) != tiene_peso:
        raise ValueError(f"{e['id']}: `baja3` y el peso de BAJA+3 en `pesos_clase` van juntos")
    if b3:
        try:
            P.comprobar_meses_baja3(b3["meses"])
        except ValueError as x:
            raise ValueError(f"{e['id']}: {x}") from None


def solo_objetivo(cat: dict, objetivo: str | None) -> dict:
    """El catálogo con solo las estrategias de `objetivo` (None: todas)."""
    if objetivo is None:
        return cat
    estrategias = [e for e in cat["estrategias"] if e["objetivo"] == objetivo]
    if not estrategias:
        raise ValueError(f"el catálogo no tiene estrategias de objetivo {objetivo}")
    return {**cat, "estrategias": estrategias}


def con_semillas_extra(cat: dict, n: int) -> dict:
    """El catálogo con `n` modelos más por estrategia: las semillas siguientes a la última, en la misma carpeta y sin
    sha256 (no están en el catálogo publicado). Sirven para medir el ruido entre semillas (PLAN_PRUEBAS § 35)."""
    if n < 0:
        raise ValueError(f"semillas extra negativas: {n}")
    out = json.loads(json.dumps(cat))
    for e in out["estrategias"] if n else []:
        ultima = max(m["semilla"] for m in e["modelos"])
        carpeta = Path(e["modelos"][0]["archivo"]).parent.as_posix()
        e["modelos"] += [{"semilla": s, "archivo": f"{carpeta}/semilla_{s}.txt", "sha256": None}
                         for s in range(ultima + 1, ultima + 1 + n)]
    return out


def adaptar_a_meses(cat: dict, meses) -> dict:
    """Lo que el catálogo declara en función del train (201903–201906), rehecho para otra ventana de meses, para que
    un pliegue no use nada que su train no ve: los meses con BAJA+3 se recortan a los que caben en el horizonte de la
    ventana (particiones.meses_baja3_de) y el relleno de faltantes se aprende otra vez con esos meses
    (catalogo.relleno_de_train). Con la ventana de siempre devuelve el catálogo sin tocar."""
    meses = tuple(int(m) for m in meses)
    if meses == tuple(P.ENTRENAMIENTO):
        return cat
    out = json.loads(json.dumps(cat))
    for e in out["estrategias"]:
        if e.get("baja3"):
            caben = P.meses_baja3_de(meses, e["baja3"]["meses"])
            if not caben:
                raise ValueError(f"{e['id']}: ningún mes puede llevar BAJA+3 con train {meses}")
            e["baja3"] = {**e["baja3"], "meses": list(caben),
                          "filas": {str(m): e["baja3"]["filas"][str(m)] for m in caben}}
    if metodo_relleno(out.get("relleno")) != "ninguno":
        out["relleno"] = K.relleno_de_train(out["relleno"]["metodo"], out.get("tratamiento", "ninguno"),
                                            out.get("limpieza"), meses=meses)
    return out


MARCA_VENTANA = "meses_de_train.json"


def comprobar_carpeta(destino: Path, marca: dict, archivos: list[str], variante: bool,
                      base=P.ENTRENAMIENTO) -> None:
    """Una carpeta de modelos, un catálogo y una ventana de meses. La fábrica reanuda los modelos que encuentra sin
    saber con qué se entrenaron, así que una carpeta con modelos de otra ventana, de otro catálogo o de otra versión
    del catálogo daría modelos mal rotulados (y, en un pliegue, una fuga).

    `marca` = {"meses", "catalogo", "catalogo_sha256"} de esta corrida. Si la carpeta ya tiene marca y no es esa,
    error. Si no la tiene y la corrida es una variante (otra ventana, --objetivo o --semillas-extra), se escribe;
    pero con una ventana distinta de la publicada del catálogo (`base`: 201903–201906, o su `meses_train`) antes se
    exige que no haya ya ninguno de estos modelos (serían de la ventana publicada). Un catálogo fabricado sin variantes
    no deja marca, como siempre."""
    archivo = Path(destino) / MARCA_VENTANA
    if archivo.exists():
        de_la_carpeta = json.loads(archivo.read_text(encoding="utf-8"))
        if de_la_carpeta != marca:
            raise MesNoPermitido(f"{destino} es la carpeta de {de_la_carpeta} y se pide {marca}: una carpeta por "
                                 f"catálogo y ventana (o el catálogo cambió)")
    elif variante:
        if tuple(marca["meses"]) != tuple(base) and any((Path(destino) / x).exists() for x in archivos):
            raise MesNoPermitido(f"{destino} ya tiene modelos sin marca (serían de {tuple(base)}) y se pide "
                                 f"{marca['meses']}: usar otra carpeta")
        archivo.write_text(json.dumps(marca) + "\n", encoding="utf-8")


def plan(cat: dict) -> list[dict]:
    """Un renglón por modelo distinto del catálogo, en el orden del catálogo. Rechaza un `baja3` mal declarado antes de
    cargar ningún dato (validar_baja3)."""
    out, vistos = [], set()
    for e in cat["estrategias"]:
        validar_baja3(e)
        for m in e["modelos"]:
            if m["archivo"] in vistos:
                continue
            vistos.add(m["archivo"])
            out.append({"estrategia": e["id"], "objetivo": e["objetivo"], "num_class": e.get("num_class"),
                        "params": e["params"], "rondas": e["rondas"], "semilla": m["semilla"],
                        "muestreo": e.get("muestreo_continua"), "pesos_clase": e.get("pesos_clase"),
                        "baja3": e.get("baja3"), "variables": e.get("variables"),
                        "archivo": m["archivo"], "sha256_versionado": m["sha256"],
                        "sha256_equipo": m.get("sha256_equipo", m["sha256"])})
    return out


def clave_dataset(r: dict) -> tuple:
    """Los renglones con la misma clave comparten el Dataset binado: mismo objetivo, binado y variables."""
    return (r["objetivo"], r["params"].get("max_bin"), r["params"].get("data_random_seed"),
            json.dumps(r.get("variables"), sort_keys=True))


def entrenar(renglones: list[dict], X: np.ndarray, clase: np.ndarray, predictores: list[str], destino: Path,
             hilos: int, al_terminar: Callable[[dict], None] | None = None,
             al_empezar: Callable[[dict], None] | None = None, b3: np.ndarray | None = None) -> list[dict]:
    """Entrena los modelos que faltan en `destino`; los que ya están se dejan como están (reanudar). `b3`: el vector
    de cargar_baja3, necesario solo si algún renglón que falta declara `baja3`. Un renglón que declara `variables`
    (modelo-de-respaldo) entrena con esas columnas de X (catalogo.predictores_de), en un Dataset propio."""
    faltan = [r for r in renglones if not (destino / r["archivo"]).exists()]
    if any(con_baja3(r) for r in faltan):
        if b3 is None or len(b3) != len(clase):
            raise ValueError("hay renglones con BAJA+3 y falta su etiqueta (cargar_baja3)")
        if (b3 & (clase != CLASES["CONTINUA"])).any():
            raise ValueError("hay BAJA+3 que no son CONTINUA")
    datasets: dict = {}
    for r in faltan:  # un Dataset binado por objetivo y lista de variables, solo si hace falta entrenar alguno
        clave = clave_dataset(r)
        if clave not in datasets:
            etiqueta = (clase > 0).astype("int8") if r["objetivo"] == "binary" else clase
            pred_r = K.predictores_de(r, predictores)
            X_r = X if pred_r == predictores else X[:, [predictores.index(c) for c in pred_r]]
            datasets[clave] = dataset_binado(X_r, etiqueta, pred_r, r["params"])
    hechos = []
    for r in renglones:
        if al_empezar:
            al_empezar(r)
        ruta = destino / r["archivo"]
        info = {**r}
        if ruta.exists():
            info["origen"] = "reanudado"
        else:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            clave = clave_dataset(r)
            t = time.perf_counter()   # con muestreo, el tiempo incluye armar el subconjunto
            ds = datasets[clave]
            clase_r = np.where(b3, CLASES["BAJA+3"], clase).astype("int8") if con_baja3(r) else clase
            fp = filas_y_pesos(r, clase_r)
            if fp is not None:   # muestreo, peso por clase o BAJA+3: un subset del Dataset compartido, que no cambia
                filas, pesos = fp
                ds = ds.subset(filas).construct()   # hereda los bins del Dataset completo
                if con_baja3(r):   # BAJA+3 positiva; también después de construct, como el peso
                    ds.set_label((clase_r[filas] > 0).astype("int8"))
                ds.set_weight(pesos)   # después de construct: antes, LightGBM 4.7 lo descarta al construir el subset
                info["muestra"] = {"filas": int(len(filas)), "continua": int((clase_r[filas] == 0).sum()),
                                    "suma_pesos": float(pesos.sum()), "sha256_filas": huella_filas(filas)}
                if con_baja3(r):
                    info["muestra"]["baja3"] = int((clase_r[filas] == CLASES["BAJA+3"]).sum())
            b = lgb.train(parametros(r["params"], r["semilla"], r["objetivo"], r["num_class"], hilos),
                          ds, num_boost_round=r["rondas"])
            tmp = ruta.with_name(ruta.name + f".tmp-{os.getpid()}")
            b.save_model(str(tmp))
            os.replace(tmp, ruta)
            info.update({"origen": "fabrica", "entrenar_s": round(time.perf_counter() - t, 1)})
        info["sha256"] = sha256(ruta)
        info["igual_al_versionado"] = info["sha256"] == r["sha256_versionado"]   # reproducible
        info["igual_al_equipo"] = info["sha256"] == r["sha256_equipo"]           # los de la notebook de Martín
        hechos.append(info)
        if al_terminar:
            al_terminar(info)
    return hechos


def manifiesto(cat: dict, hechos: list[dict], nombre: str, baja3_leida: dict | None = None,
               meses=P.ENTRENAMIENTO) -> dict:
    """El catálogo versionado con el sha256 de los modelos fabricados; el del equipo (notebook de Martín) se conserva.
    `baja3_leida`: lo que devolvió cargar_baja3 (meses, filas por mes y sha256 leído), si se leyó. `meses`: los de
    train, que la evaluación con pliegues compara con los de su pliegue."""
    sha = {h["archivo"]: h["sha256"] for h in hechos}
    out = json.loads(json.dumps(cat))
    for e in out["estrategias"]:
        for m in e["modelos"]:
            m["sha256_equipo"] = m.get("sha256_equipo", m["sha256"])
            m["sha256"] = sha[m["archivo"]]
            m["entrenado_en"] = "fábrica (entrenamiento.fabrica)"
    out["fabrica"] = {"catalogo_versionado": mostrar(K.archivo(nombre)),
                      "meses": [int(m) for m in meses],
                      "tratamiento": cat.get("tratamiento", "ninguno"),
                      "limpieza": cat.get("limpieza"),
                      "relleno": resumen_relleno(cat.get("relleno")),
                      "variables": {"bloques": list(K.bloques(cat)), "n": len(K.predictores(cat)["predictores"]),
                                    "sha256_nombres": K.predictores(cat)["sha256_nombres"]},
                      "variables_por_estrategia": {e["id"]: variables_de(e, cat) for e in cat["estrategias"]
                                                   if e.get("variables")},
                      "muestreo_continua": {e["id"]: (e.get("muestreo_continua") or {}).get("fraccion", 1)
                                            for e in cat["estrategias"]},
                      "pesos_clase": {e["id"]: e.get("pesos_clase") for e in cat["estrategias"]},
                      "baja3": {e["id"]: {"peso": e["pesos_clase"]["BAJA+3"], "meses": e["baja3"]["meses"],
                                          "filas": (baja3_leida or {}).get("filas", e["baja3"].get("filas")),
                                          "sha256_catalogo": e["baja3"].get("sha256"),
                                          "sha256_leido": (baja3_leida or {}).get("sha256_leido")}
                                for e in cat["estrategias"] if e.get("baja3")},
                      "todos_iguales_al_versionado": all(h["igual_al_versionado"] for h in hechos),
                      "todos_iguales_al_equipo": all(h["igual_al_equipo"] for h in hechos),
                      "fabricado": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if K.escala(cat) != "ninguna":   # estrategias-del-podio; sin escala, el manifiesto de siempre
        out["fabrica"]["variables"]["escala"] = K.escala(cat)
    return out


def variables_de(e: dict, cat: dict) -> dict:
    """Cuántas variables usa una estrategia que declara `variables`, con la huella de su lista (modelo-de-respaldo)."""
    pr = K.predictores_de(e, [c for c, _ in K.predictores(cat)["predictores"]])
    return {"n": len(pr), "sha256_nombres": K.sha_lista(pr)}


def subir(destino: Path, nombre: str) -> str:
    url = f"{BUCKET}/catalogo/{nombre}/"
    subprocess.run([gcloud(), "storage", "rsync", "--recursive", str(destino), url], check=True)
    return url


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Entrena un catálogo completo desde la historia de 2019 (fábrica).")
    ap.add_argument("--catalogo", choices=sorted(K.CATALOGOS), required=True)
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos, help="carpeta de los modelos (RUTAS.modelos)")
    ap.add_argument("--meses", type=int, nargs="+",
                    help="meses de entrenamiento (por defecto los del catálogo: `meses_train` o 201903–201906; nunca "
                         "posteriores a 201912)")
    ap.add_argument("--registro", help="esquema de la base donde registrar la corrida (tipo fabrica, una etapa por modelo)")
    ap.add_argument("--muestra", action="store_true",
                    help="datos de prueba (scripts/muestra_chica.py): no se exige el target del catálogo")
    ap.add_argument("--subir", action="store_true", help=f"copiar la carpeta a {BUCKET}/catalogo/<nombre>/")
    ap.add_argument("--primeros", type=int,
                    help="solo los N primeros modelos de cada estrategia, para medir tiempo (M01): no escribe el "
                         "manifiesto ni sube; el informe es fabrica_<nombre>_primeros<N>.json")
    ap.add_argument("--objetivo", choices=("binary", "multiclass"),
                    help="solo las estrategias de ese objetivo (pliegues, PLAN_PRUEBAS § 35)")
    ap.add_argument("--semillas-extra", type=int, default=0,
                    help="N modelos más por estrategia, con las semillas siguientes a la última (ruido nulo, § 35)")
    a = ap.parse_args(argv)
    if a.primeros is not None and a.subir:
        ap.error("--primeros mide tiempo: no se sube un catálogo incompleto")
    K.comprobar_meses_train(K.cargar(K.archivo(a.catalogo)))     # con meses_train, ni relleno ni BAJA+3
    publicada = K.meses_train(K.cargar(K.archivo(a.catalogo)))   # la ventana publicada del catálogo
    meses = comprobar_meses(a.meses or publicada)  # antes de leer ningún dato
    variante = tuple(meses) != publicada or a.objetivo is not None or a.semillas_extra != 0
    if variante and a.subir:
        ap.error("otra ventana de meses, --objetivo o --semillas-extra son una variante: no se sube al lugar del "
                 "catálogo publicado")
    cat = adaptar_a_meses(con_semillas_extra(solo_objetivo(K.cargar(K.archivo(a.catalogo)), a.objetivo),
                                             a.semillas_extra), meses)
    if cat.get("target_version") != 2:
        raise SystemExit(f"{a.catalogo}: la fábrica entrena con el target versión 2")
    # tc01 no guarda el target en su catálogo: es el del resumen versionado de experimentos/tc01_target_2019
    sha_target = (cat.get("target") or {}).get("sha256") or json.loads(
        (K.RAIZ / "resultados" / "tc01_target_2019_v2.json").read_text(encoding="utf-8"))["salida"]["sha256"]
    predictores = [c for c, _ in K.predictores(cat)["predictores"]]   # con los bloques del catálogo, si declara
    destino = a.modelos.resolve()
    destino.mkdir(parents=True, exist_ok=True)
    renglones = plan(cat)
    comprobar_carpeta(destino, {"meses": [int(m) for m in meses], "catalogo": a.catalogo,
                                "catalogo_sha256": sha256(K.archivo(a.catalogo))},
                      [r["archivo"] for r in renglones], variante, publicada)   # antes de reanudar nada
    if a.primeros is not None:
        renglones = [r for e in cat["estrategias"] for r in renglones
                     if r["estrategia"] == e["id"] and r["semilla"] in [m["semilla"] for m in e["modelos"][:a.primeros]]]
    t0 = time.perf_counter()
    rep = {"catalogo": a.catalogo, "inicio": time.strftime("%Y-%m-%dT%H:%M:%S"), "modelos": len(renglones),
           "destino": mostrar(destino), "hilos": a.hilos, "meses": list(meses),
           "entradas": {"features_2019": mostrar(RUTAS.features_2019),
                        "target_2019_v2": {"archivo": mostrar(RUTAS.target_2019_v2),
                                           "sha256": sha256(RUTAS.target_2019_v2),
                                           "sha256_equipo": sha_target},
                        **{ruta: {"archivo": mostrar(getattr(RUTAS, ruta)),   # la clase de 201907 y la de 201910
                                  "sha256": sha256(getattr(RUTAS, ruta)) if getattr(RUTAS, ruta).exists() else None}
                           for mes, ruta in P.MESES_APARTE.items() if mes in meses}},
           "maquina": {"plataforma": platform.platform(), "python": platform.python_version(),
                       "lightgbm": lgb.__version__, "duckdb": duckdb.__version__, "numpy": np.__version__,
                       "cpu": os.cpu_count()}}
    rep["muestra"] = a.muestra
    rep["tratamiento"] = cat.get("tratamiento", "ninguno")   # el del catálogo: el mismo que aplicará la corrida
    rep["limpieza"] = cat.get("limpieza")                    # ídem (limpieza-de-datos-rotos)
    rep["relleno"] = resumen_relleno(cat.get("relleno"))     # ídem (imputacion-de-faltantes); falla si no se conoce
    rep["variables"] = {"bloques": list(K.bloques(cat)), "escala": K.escala(cat), "n": len(predictores),
                        "sha256_nombres": K.sha_lista(predictores)}   # ídem (variables-de-tendencia-y-evento, podio)
    if rep["entradas"]["target_2019_v2"]["sha256"] != sha_target and not a.muestra:
        raise SystemExit("el target versión 2 no es el del catálogo; rehacerlo con experimentos.tc01_target_2019")
    faltan = sum(not (destino / r["archivo"]).exists() for r in renglones)
    print(f"{a.catalogo}: {len(renglones)} modelos, {faltan} por entrenar, en {destino}", flush=True)
    if faltan:
        t = time.perf_counter()
        X, clase = cargar_entrenamiento(predictores, meses, rep["tratamiento"], cat.get("limpieza"), cat.get("relleno"),
                                        bloques=K.bloques(cat), escala=K.escala(cat))
        rep["carga_s"] = round(time.perf_counter() - t, 1)
        rep["clases_train"] = {k: int((clase == v).sum()) for k, v in CLASES.items() if k != "BAJA+3"}
    else:
        X = clase = None
    b3, b3_info = None, None
    spec_b3 = necesita_baja3(cat)   # sin `baja3` en el catálogo, la etiqueta no se lee
    if spec_b3 and faltan:
        b3, b3_info = cargar_baja3(meses, spec_b3, clase, comprobar_sha=not a.muestra)
        rep["entradas"]["target_2019_b3"] = b3_info
        if not a.muestra and b3_info["filas"] != {str(k): v for k, v in (spec_b3.get("filas") or {}).items()}:
            raise SystemExit(f"filas BAJA+3 por mes {b3_info['filas']} distintas de las del catálogo")

    registro = None
    if a.registro:   # la fábrica en el registro: una corrida de tipo fabrica y una etapa por modelo (3.9)
        from types import SimpleNamespace

        from pipeline_competencia02.registro import conectar
        from pipeline_competencia02.registro_corrida import RegistroCorrida
        registro = RegistroCorrida.abrir(conectar(), a.registro, tipo="fabrica", mes=None,
                                         huella_catalogo=sha256(K.archivo(a.catalogo)))
        registro.iniciar_latido()
        registro.evento("info", f"fábrica de {a.catalogo}: {len(renglones)} modelos, {faltan} por entrenar")

    def empezar(r: dict):
        if registro:
            registro.al_empezar(r["archivo"], None)

    def avisar(info: dict):
        print(f"  {info['archivo']}: {info['origen']} {info.get('entrenar_s', '')} "
              f"{'= versionado' if info['igual_al_versionado'] else '≠ versionado'}", flush=True)
        if registro:
            registro.al_terminar(SimpleNamespace(nombre=info["archivo"], estado="completada", filas=None,
                                                 error=None, traza=None), None)

    try:
        hechos = entrenar(renglones, X, clase, predictores, destino, a.hilos, avisar, empezar, b3=b3)
    except Exception as e:
        if registro:
            registro.detener_latido()
            registro.cerrar("fallida", 2, repr(e))
        raise
    rep["resultado"] = hechos
    rep["iguales_al_versionado"] = sum(h["igual_al_versionado"] for h in hechos)
    rep["iguales_al_equipo"] = sum(h["igual_al_equipo"] for h in hechos)
    sufijo = "" if a.primeros is None else f"_primeros{a.primeros}"
    if a.primeros is None:
        man = manifiesto(cat, hechos, a.catalogo, b3_info, meses)
        (destino / f"estrategias_{a.catalogo}.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n",
                                                               encoding="utf-8")
    rep["primeros"] = a.primeros
    rep["segundos"] = round(time.perf_counter() - t0, 1)
    if a.subir:
        rep["bucket"] = subir(destino, a.catalogo)
    (destino / f"fabrica_{a.catalogo}{sufijo}.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n",
                                                       encoding="utf-8")
    if registro:
        registro.detener_latido()
        registro.cerrar("completada", 0)
        registro.con.close()
    print(f"listo en {rep['segundos']} s: {rep['iguales_al_versionado']}/{len(hechos)} iguales al versionado; "
          f"{mostrar(destino / (f'estrategias_{a.catalogo}.json' if a.primeros is None else f'fabrica_{a.catalogo}{sufijo}.json'))}",
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
