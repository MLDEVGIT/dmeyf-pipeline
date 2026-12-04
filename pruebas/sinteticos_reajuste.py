"""Datos sintéticos para probar el reajuste mensual de punta a punta, sin el dataset (cambio reajuste-mensual).

`datos(base)` escribe una carpeta de datos chica con la forma de la real:
  historia de 2019 en un parquet (201901–201912, 3 variables: a BIGINT, b y c DOUBLE), con clientes que entran, se
  van, y algunos que faltan un mes y vuelven; `c` baja antes de irse (hay algo que aprender) y llega toda en 0 en
  201910 (variable rota: el tratamiento `ultimo_valor` del catálogo tiene trabajo), y `b` toda en 0 en 202002, un
  mes que procesa la corrida;
  insumos/<mes>.csv de 202001–202003; referencia de filas por mes;
  modelos/: un binario y un multiclase de 2 semillas (chicos, entrenados con datos al azar: alcanza para puntuar),
  y dos catálogos: estrategias_base.json (los dos estáticos) y estrategias_rj.json (los mismos más el reajuste).
`preparar(d, nombre, catalogo)` crea la carpeta de ejecución con preparar_ejecucion.crear, el código real, con las
rutas apuntadas a esos datos. `correr_mes(env, mes)` corre el comando real de un mes en otro proceso.
"""
import csv
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import duckdb
import lightgbm as lgb
import numpy as np

from pipeline_competencia02 import catalogo as K
from pipeline_competencia02 import preparar_ejecucion as PE
from pipeline_competencia02.comun import ROL_ALTERNATIVA, ROL_OFICIAL, sha256
from pipeline_competencia02.features import nombres

RAIZ = Path(__file__).resolve().parents[1]
MESES = PE.meses_entre(201901, 202003)
COLS = ["a", "b", "c"]
TIPOS = {"a": "BIGINT", "b": "DOUBLE", "c": "DOUBLE"}
PREDICTORES = nombres(COLS)
CLIENTES = 400
MES_ROTO = 201910   # `c` llega toda en 0 (en la historia inicial)
MES_ROTO_PROCESADO = 202002   # `b` llega toda en 0 en un mes que procesa la corrida
PARAMS = {"learning_rate": 0.1, "num_leaves": 7, "min_data_in_leaf": 20, "max_bin": 31, "data_random_seed": 1,
          "deterministic": True, "force_col_wise": True, "verbosity": -1}
RONDAS = 10
SEMILLAS = [11, 12]
REAJUSTE = "reajuste_s"


def presencia() -> dict[int, tuple[int, int, int | None]]:
    """cliente -> (primer índice de mes, último, índice del mes que falta o None). Fija (semilla 7)."""
    rng = np.random.default_rng(7)
    out = {}
    for c in range(1, CLIENTES + 1):
        inicio = int(rng.integers(1, 12)) if rng.random() < 0.15 else 0
        fin = int(rng.integers(max(inicio + 1, 3), len(MESES))) if rng.random() < 0.35 else len(MESES) + 5
        hueco = int(rng.integers(inicio + 1, fin)) if rng.random() < 0.08 and fin - inicio > 2 else None
        out[c] = (inicio, fin, hueco)
    return out


def filas(i: int) -> list[tuple]:
    """Filas del mes de índice `i`: (cliente, mes, a, b, c). `c` baja en los dos últimos meses del cliente."""
    rng = np.random.default_rng(1000 + i)
    out = []
    for c, (inicio, fin, hueco) in presencia().items():
        a, b, x = int(rng.poisson(3)), round(float(rng.normal(100 + c % 7, 20)), 2), round(float(rng.normal(5, 1)), 3)
        if not inicio <= i <= fin or i == hueco:
            continue
        if fin - i <= 1:
            x = round(x - 2.5, 3)
        b = None if rng.random() < 0.02 else 0.0 if MESES[i] == MES_ROTO_PROCESADO else b
        out.append((c, MESES[i], a, b, 0.0 if MESES[i] == MES_ROTO else x))
    return out


def modelo(destino: Path, objetivo: str, semilla: int) -> dict:
    rng = np.random.default_rng(semilla)
    X = rng.normal(size=(600, len(PREDICTORES))) * 3 + 3
    y3 = np.digitize(-X[:, 2] + rng.normal(scale=2, size=600), [-1.5, 0.5])
    params = {**PARAMS, "objective": objetivo, "seed": semilla, "num_threads": 1,
              **({"num_class": 3} if objetivo == "multiclass" else {})}
    b = lgb.train(params, lgb.Dataset(X, y3 if objetivo == "multiclass" else (y3 > 0).astype(int),
                                      feature_name=PREDICTORES), RONDAS)
    destino.parent.mkdir(parents=True, exist_ok=True)
    b.save_model(str(destino))
    return {"semilla": semilla, "sha256": sha256(destino), "rondas": RONDAS, "arboles": b.num_trees()}


def catalogos(modelos: Path, plazo_s: int = 600) -> None:
    estr = []
    for id_, rol, objetivo, col, fraccion in (("binario_s", ROL_OFICIAL, "binary", None, 0.05),
                                              ("multiclase_s", ROL_ALTERNATIVA, "multiclass", 2, 0.06)):
        ms = []
        for s in SEMILLAS:
            archivo = f"{id_}/semilla_{s}.txt"
            ms.append({**modelo(modelos / archivo, objetivo, s), "archivo": archivo})
        estr.append({"id": id_, "rol": rol, "objetivo": objetivo, "columna_score": col,
                     "num_class": 3 if col else None, "params": PARAMS, "rondas": RONDAS,
                     "score": "P(BAJA+1 ∪ BAJA+2)" if col is None else "P(BAJA+2)", "candidato": "sintético",
                     "corte": {"tipo": "fraccion_clientes", "fraccion": fraccion, "redondeo": "techo",
                               "fuente": "prueba"}, "modelos": ms})
    base = {"nombre": "base", "version": 1, "estado": "prueba", "target_version": 2, "tratamiento": "ultimo_valor",
            "estrategias": estr}
    reajuste = {"id": REAJUSTE, "rol": ROL_ALTERNATIVA, "tipo": K.REAJUSTE_TIPO, "objetivo": "binary",
                "columna_score": None, "num_class": None, "score": "P(BAJA+1 ∪ BAJA+2), reajustado",
                "score_corto": "P(BAJA+1∪BAJA+2), reajustado", "candidato": "reajuste sintético",
                "receta": {"params": PARAMS, "rondas": RONDAS, "semillas": SEMILLAS,
                           "ventana": {"primer_mes": 201903, "max_meses": 5, "ultimo": "M-2"},
                           "muestreo_continua": None, "plazo_s": plazo_s, "medido_en": "prueba"},
                "corte": {"tipo": "fraccion_clientes", "fraccion": 0.05, "redondeo": "techo",
                          "heredado_de": "binario_s", "fuente": "heredado de binario_s (prueba)"},
                "modelos": []}
    (modelos / "estrategias_base.json").write_text(json.dumps(base), encoding="utf-8")
    (modelos / "estrategias_rj.json").write_text(json.dumps({**base, "nombre": "rj",
                                                             "estrategias": estr + [reajuste]}), encoding="utf-8")
    (modelos / "predictores.json").write_text(json.dumps(
        {"definicion": "sintética", "predictores": [[p, TIPOS[p.split("_")[0]]] for p in PREDICTORES]}),
        encoding="utf-8")


def datos(base: Path) -> SimpleNamespace:
    base = Path(base)
    for d in ("insumos", "modelos", "entornos"):
        (base / d).mkdir(parents=True)
    con = duckdb.connect()
    con.execute("CREATE TABLE h (numero_de_cliente BIGINT, foto_mes BIGINT, a BIGINT, b DOUBLE, c DOUBLE)")
    por_mes = {}
    for i, m in enumerate(MESES):
        fs = filas(i)
        por_mes[m] = len(fs)
        if m <= 201912:
            con.executemany("INSERT INTO h VALUES (?, ?, ?, ?, ?)", fs)
        else:
            with open(base / "insumos" / f"{m}.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(["numero_de_cliente", "foto_mes", *COLS])
                w.writerows([["" if v is None else v for v in fila] for fila in fs])
    historia = base / "historia_2019.parquet"
    con.execute(f"COPY (SELECT * FROM h ORDER BY foto_mes, numero_de_cliente) TO '{historia.as_posix()}' "
                f"(FORMAT parquet)")
    con.close()
    auditoria = base / "filas_por_mes.csv"
    auditoria.write_text("foto_mes,filas\n" + "".join(f"{m},{n}\n" for m, n in por_mes.items() if m <= 201912),
                         encoding="utf-8")
    catalogos(base / "modelos")
    return SimpleNamespace(base=base, historico_2019=historia, auditoria_2019=auditoria, modelos=base / "modelos",
                           entornos=base / "entornos", insumos=base / "insumos", filas=por_mes)


def preparar(d: SimpleNamespace, nombre: str, catalogo: str, hasta: int = 201912) -> Path:
    """La carpeta de ejecución, con preparar_ejecucion.crear y las rutas apuntadas a los datos sintéticos."""
    with mock.patch.object(PE, "RUTAS", d), mock.patch.object(K, "PREDICTORES", d.modelos / "predictores.json"):
        return PE.crear(nombre, hasta, str(d.modelos / f"estrategias_{catalogo}.json"))


def correr_mes(d: SimpleNamespace, env: Path, mes: int, **variables) -> subprocess.CompletedProcess:
    """El comando real de un mes, en otro proceso (sin base de registro), con 2 hilos."""
    entorno = {k: v for k, v in os.environ.items() if k not in ("DMEYF_PG_URL", "PIPELINE_C02_FALLA")}
    entorno.update({"DMEYF_HILOS": "2", **{k: str(v) for k, v in variables.items()}})
    return subprocess.run([sys.executable, "-m", "pipeline_competencia02.mensual", "--ejecucion", str(env), "--mes",
                           str(mes), "--copiar-desde", str(d.insumos / f"{mes}.csv")], cwd=RAIZ, env=entorno,
                          capture_output=True, text=True, encoding="utf-8")
