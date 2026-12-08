#!/usr/bin/env python3
"""
Experimento 2019 (5 pliegues oficiales: 201906-201910) comparando propuestas
de mejora directamente contra la receta v7 (cf01_m25_t10_rj).

Reglas respetadas:
- Solo datos 201901-201912 (clase BAJA+2 madura hasta 201910; cero datos de 2020).
- Pliegues oficiales: valida d in [201906..201910] entrenando hasta d-2.
- Formula oficial: +1.100.000 * TP - 27.500 * k; banda 2.0%-3.5% y corte 2.325%.
- Criterio de adopcion del equipo: S > +11.03 M, ningun pliegue < -20 M y arrepentimiento <= 3.50%.
- Guarda solo metricas agregadas en resultados/luis_5pliegues_sobre_v7.json.
"""

from __future__ import annotations

import argparse
import datetime
import gc
import json
import math
import os
import time
import warnings
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
from sklearn.metrics import roc_auc_score

try:
    import xgboost as xgb
    TIENE_XGB = True
except ImportError:
    TIENE_XGB = False

warnings.filterwarnings("ignore")

# ==========================================
# CONSTANTES OFICIALES DEL PROYECTO
# ==========================================
PREMIO_BRUTO = 1_100_000
COSTO_ENVIO = 27_500
BANDA = (0.020, 0.035)
CORTE_V7 = 0.02325
UMBRAL_5P_M = 11.03
VETO_M = -20.0
TOPE_ARREPENTIMIENTO_PCT = 3.50

PLIEGUES_5 = [201906, 201907, 201908, 201909, 201910]
SEMILLAS_20 = [20261124 + i for i in range(20)]

PARAMS_V7 = {
    "objective": "binary",
    "learning_rate": 0.05,
    "num_leaves": 63,
    "min_data_in_leaf": 200,
    "feature_fraction": 0.5,
    "bagging_fraction": 1.0,
    "bagging_freq": 0,
    "lambda_l2": 0.0,
    "max_bin": 255,
    "data_random_seed": 1,
    "deterministic": True,
    "force_col_wise": True,
    "verbosity": -1,
}

PARAMS_CONS_A = {
    **PARAMS_V7,
    "learning_rate": 0.035,
    "num_leaves": 80,
    "min_data_in_leaf": 200,
    "feature_fraction": 0.45,
    "lambda_l2": 3.0,
}


def mes_mas(mes: int, k: int) -> int:
    per = (mes // 100) * 12 + (mes % 100) - 1 + k
    return (per // 12) * 100 + (per % 12) + 1


def rango_meses(desde: int, hasta: int) -> list[int]:
    out, m = [], desde
    while m <= hasta:
        out.append(m)
        m = mes_mas(m, 1)
    return out


def detectar_crudo(ruta_cli: str | None) -> str:
    if ruta_cli and Path(ruta_cli).exists():
        return ruta_cli
    candidatos = [
        "/srv/datos/competencia_02/competencia_02_crudo.csv.gz",
        "/srv/datos/competencia_02_crudo.csv.gz",
        "/srv/datos/pipeline_competencia02/competencia_02_crudo.csv.gz",
        "/content/drive/MyDrive/DMEyF/2026/competencia_02_crudo.csv.gz",
    ]
    try:
        from pipeline_competencia02 import config as cfg
        objs = []
        if hasattr(cfg, "RUTAS"):
            objs.append(cfg.RUTAS)
        if hasattr(cfg, "cargar"):
            objs.append(cfg.cargar())
        for rutas in objs:
            for attr in ("crudo", "datos"):
                p = getattr(rutas, attr, None)
                if p:
                    p = Path(p)
                    if p.is_file():
                        candidatos.insert(0, str(p))
                    elif p.is_dir():
                        candidatos.insert(0, str(p / "competencia_02" / "competencia_02_crudo.csv.gz"))
                        candidatos.insert(0, str(p / "competencia_02_crudo.csv.gz"))
    except Exception:
        pass

    for c in candidatos:
        if Path(c).exists():
            return c
    raise FileNotFoundError(
        "No se encontro competencia_02_crudo.csv.gz. Pasalo con --crudo /ruta/al/archivo.csv.gz"
    )


# ==========================================
# 1. METRICAS Y AUTOPRUEBAS INTERNAS
# ==========================================
def evaluar(score: np.ndarray, data_m: dict) -> dict:
    cli = data_m["cli"]
    es_b2 = data_m["clase"] == "BAJA+2"
    n = len(cli)
    orden = np.lexsort((cli, -score.astype(np.float64)))
    tp_acum = np.cumsum(es_b2[orden].astype(np.int64))
    g = PREMIO_BRUTO * tp_acum - COSTO_ENVIO * np.arange(1, n + 1, dtype=np.int64)

    k0, k1 = math.ceil(BANDA[0] * n), math.ceil(BANDA[1] * n)
    kc = math.ceil(CORTE_V7 * n)
    tp = int(tp_acum[kc - 1])
    tn = n - kc - (int(es_b2.sum()) - tp)
    g_corte = float(g[kc - 1])
    g_pico = float(g.max())
    arrep_pct = (100.0 * (g_pico - g_corte) / g_pico) if g_pico > 0 else 0.0
    return {
        "banda_M": float(g[k0 - 1 : k1].mean()) / 1e6,
        "corte_2325_M": g_corte / 1e6,
        "arrepentimiento_2325_pct": round(arrep_pct, 2),
        "accuracy": (tp + tn) / n,
        "auc": float(roc_auc_score(es_b2, score)),
        "recall": tp / max(1, int(es_b2.sum())),
        "tp_baja2": tp,
    }


def logit_z(a: np.ndarray) -> np.ndarray:
    p = np.clip(a.astype(np.float64), 1e-6, 1.0 - 1e-6)
    z = np.log(p / (1.0 - p))
    return (z - z.mean()) / (z.std() + 1e-12)


def zscore(a: np.ndarray) -> np.ndarray:
    x = a.astype(np.float64)
    return (x - x.mean()) / (x.std() + 1e-12)


def verificar_reglas_internas() -> None:
    """Pruebas rapidas de sanidad (formula, sin fuga temporal y muestreo)."""
    # 1) Regla de meses: solo 2019, hueco de 2 meses en todos los pliegues
    assert max(PLIEGUES_5) == 201910 and min(PLIEGUES_5) == 201906
    for d in PLIEGUES_5:
        u_tr = mes_mas(d, -2)
        assert u_tr < mes_mas(d, -1) < d <= 201910

    # 2) Formula oficial de ganancia: 1000 clientes, 10 BAJA+2 en top 10
    n = 1000
    clases = np.array(["BAJA+2"] * 10 + ["CONTINUA"] * (n - 10))
    scores = np.linspace(1.0, 0.0, n)
    ev = evaluar(scores, {"cli": np.arange(n, dtype=np.int64), "clase": clases})
    kc = math.ceil(CORTE_V7 * n)  # 24 envios
    esperado_M = (10 * PREMIO_BRUTO - kc * COSTO_ENVIO) / 1e6
    assert abs(ev["corte_2325_M"] - esperado_M) < 1e-9, f"Formula invalida: {ev}"
    assert ev["tp_baja2"] == 10 and abs(ev["auc"] - 1.0) < 1e-9

    # 3) Verificacion de muestreo escalonado B4 (conserva 100% bajas y repesa 1/f)
    es_cont = np.array([False] * 10 + [True] * 200)
    rec = np.array([0] * 10 + [0] * 100 + [1] * 100, dtype=np.int8)
    w_base = np.ones(len(es_cont), dtype=np.float32)
    filas, w_sub = muestrear(es_cont, rec, w_base, {0: 0.40, 1: 0.20}, seed=42)
    assert int((~es_cont[filas]).sum()) == 10
    assert abs(float(w_sub[es_cont[filas]].sum()) - 200.0) < 1e-3

    print("[TEST OK] Autopruebas internas superadas (ganancia, pliegues sin fuga y muestreo B4).", flush=True)


# ==========================================
# 2. CONSTRUCCION DE FEATURES 2019 EN DUCKDB (BASE 760 + FE_PDF + RANK_CERO)
# ==========================================
def preparar_datos_2019(ruta_crudo: str, hilos: int) -> tuple[dict, dict, dict, list[str], list[str], list[str]]:
    t0 = time.time()
    con = duckdb.connect()
    con.execute(f"PRAGMA threads={hilos}")

    print(f"[1/4] Leyendo 201901-201912 desde {ruta_crudo} ...", flush=True)
    con.execute(f"""
        CREATE TEMP TABLE crudo AS
        SELECT * FROM read_csv_auto('{ruta_crudo}', header=true)
        WHERE foto_mes BETWEEN 201901 AND 201912
    """)

    cols_info = con.execute("DESCRIBE crudo").fetchall()
    excluir = {"numero_de_cliente", "foto_mes", "clase_ternaria"}
    num_types = {"BIGINT", "INTEGER", "DOUBLE", "FLOAT", "HUGEINT", "SMALLINT", "TINYINT", "DECIMAL"}
    num_cols = [
        c[0] for c in cols_info
        if c[0] not in excluir and any(c[1].upper().startswith(t) for t in num_types)
    ]

    # Etiquetas oficiales BAJA+1 / BAJA+2 / BAJA+3 por presencia en t+1, t+2, t+3 (solo 2019)
    con.execute("""
        CREATE TEMP TABLE pres AS
        SELECT numero_de_cliente, foto_mes,
               CAST(FLOOR(foto_mes / 100) AS INTEGER) * 12 + (foto_mes % 100) AS ym
        FROM crudo
    """)
    con.execute("""
        CREATE TEMP TABLE targets AS
        SELECT
            p0.numero_de_cliente,
            p0.foto_mes,
            CASE
                WHEN p1.numero_de_cliente IS NULL THEN 'BAJA+1'
                WHEN p2.numero_de_cliente IS NULL THEN 'BAJA+2'
                ELSE 'CONTINUA'
            END AS clase_ternaria,
            (p0.foto_mes <= 201909
             AND p1.numero_de_cliente IS NOT NULL
             AND p2.numero_de_cliente IS NOT NULL
             AND p3.numero_de_cliente IS NULL) AS es_baja3
        FROM pres p0
        LEFT JOIN pres p1 ON p0.numero_de_cliente = p1.numero_de_cliente AND p1.ym = p0.ym + 1
        LEFT JOIN pres p2 ON p0.numero_de_cliente = p2.numero_de_cliente AND p2.ym = p0.ym + 2
        LEFT JOIN pres p3 ON p0.numero_de_cliente = p3.numero_de_cliente AND p3.ym = p0.ym + 3
        WHERE p0.foto_mes BETWEEN 201901 AND 201910
    """)

    # Deteccion de variables rotas (>99.9% ceros/nulos en un mes vs mediana historica <95%)
    print("[2/4] Detectando variables rotas y aplicando tratamiento ultimo_valor (C02) ...", flush=True)
    rotas_por_col: dict[str, list[int]] = {}
    exprs_pct = [f"AVG(CASE WHEN \"{c}\" IS NULL OR \"{c}\" = 0 THEN 1.0 ELSE 0.0 END) AS \"{c}\"" for c in num_cols]
    df_pct = con.execute(
        f"SELECT foto_mes, {', '.join(exprs_pct)} FROM crudo WHERE foto_mes <= 201910 GROUP BY foto_mes ORDER BY foto_mes"
    ).df().set_index("foto_mes")
    for c in num_cols:
        s = df_pct[c]
        if float(s.median()) < 0.95:
            bad_m = [int(m) for m, v in s.items() if v > 0.999]
            if bad_m:
                rotas_por_col[c] = bad_m
    print(f"      Variables rotas detectadas en 201901-201910: {len(rotas_por_col)}", flush=True)

    # Paso A: marcar meses rotos como NULL; Paso B: ultimo valor sano previo del cliente
    sel_nulos = ["numero_de_cliente", "foto_mes"]
    sel_tratada = ["numero_de_cliente", "foto_mes"]
    for c in num_cols:
        if c in rotas_por_col:
            ms = ",".join(map(str, rotas_por_col[c]))
            sel_nulos.append(f"CASE WHEN foto_mes IN ({ms}) THEN NULL ELSE \"{c}\" END AS \"{c}\"")
            sel_tratada.append(
                f"CASE WHEN foto_mes IN ({ms}) THEN LAST_VALUE(\"{c}\" IGNORE NULLS) OVER w_prev ELSE \"{c}\" END AS \"{c}\""
            )
        else:
            sel_nulos.append(f"\"{c}\"")
            sel_tratada.append(f"\"{c}\"")

    con.execute(f"""
        CREATE TEMP TABLE crudo_nulos AS
        SELECT {', '.join(sel_nulos)}
        FROM crudo
        WHERE foto_mes BETWEEN 201901 AND 201910
    """)
    con.execute(f"""
        CREATE TEMP TABLE tratada AS
        SELECT {', '.join(sel_tratada)}
        FROM crudo_nulos
        WINDOW w_prev AS (PARTITION BY numero_de_cliente ORDER BY foto_mes ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
    """)

    # Columnas monetarias para fe_pdf y rank_cero
    mon_cols = [
        c for c in num_cols
        if c.startswith("m") or "_m" in c or c.startswith("Visa_m") or c.startswith("Master_m")
    ]

    # Ratios de negocio (solo si existen en el esquema)
    num_set = set(num_cols)
    ratios_sql = []
    def add_ratio(nombre: str, req: list[str], expr: str):
        if all(r in num_set for r in req):
            ratios_sql.append(f"CAST(({expr}) AS FLOAT) AS {nombre}")

    add_ratio("pdf_visa_master_saldo",   ["Visa_msaldototal", "Master_msaldototal"], "COALESCE(Visa_msaldototal,0) + COALESCE(Master_msaldototal,0)")
    add_ratio("pdf_visa_master_limite",  ["Visa_mlimitecompra", "Master_mlimitecompra"], "COALESCE(Visa_mlimitecompra,0) + COALESCE(Master_mlimitecompra,0)")
    add_ratio("pdf_visa_master_consumo", ["Visa_mconsumototal", "Master_mconsumototal"], "COALESCE(Visa_mconsumototal,0) + COALESCE(Master_mconsumototal,0)")
    add_ratio("pdf_uso_limite_visa",     ["Visa_msaldototal", "Visa_mlimitecompra"], "Visa_msaldototal / (ABS(Visa_mlimitecompra) + 1.0)")
    add_ratio("pdf_uso_limite_master",   ["Master_msaldototal", "Master_mlimitecompra"], "Master_msaldototal / (ABS(Master_mlimitecompra) + 1.0)")
    add_ratio("pdf_pago_vs_min_visa",    ["Visa_mpagado", "Visa_mpagominimo"], "Visa_mpagado / (ABS(Visa_mpagominimo) + 1.0)")
    add_ratio("pdf_pago_vs_min_master",  ["Master_mpagado", "Master_mpagominimo"], "Master_mpagado / (ABS(Master_mpagominimo) + 1.0)")
    add_ratio("pdf_liquidez_neta",       ["mcaja_ahorro", "mcuenta_corriente"], "COALESCE(mcaja_ahorro,0) + COALESCE(mcuenta_corriente,0)")
    add_ratio("pdf_inversion_total",     ["mplazo_fijo_pesos", "mplazo_fijo_dolares", "minversion1_pesos", "minversion1_dolares", "minversion2"],
              "COALESCE(mplazo_fijo_pesos,0)+COALESCE(mplazo_fijo_dolares,0)+COALESCE(minversion1_pesos,0)+COALESCE(minversion1_dolares,0)+COALESCE(minversion2,0)")
    add_ratio("pdf_prestamos_total",     ["mprestamos_personales", "mprestamos_prendarios", "mprestamos_hipotecarios"],
              "COALESCE(mprestamos_personales,0)+COALESCE(mprestamos_prendarios,0)+COALESCE(mprestamos_hipotecarios,0)")
    add_ratio("pdf_payroll_total",       ["mpayroll", "mpayroll2"], "COALESCE(mpayroll,0) + COALESCE(mpayroll2,0)")
    add_ratio("pdf_payroll_por_edad",    ["mpayroll", "cliente_edad"], "mpayroll / (ABS(cliente_edad) + 1.0)")
    add_ratio("pdf_saldo_por_antig",     ["mcuentas_saldo", "cliente_antiguedad"], "mcuentas_saldo / (ABS(cliente_antiguedad) + 1.0)")
    add_ratio("pdf_margen_neto",         ["mactivos_margen", "mpasivos_margen"], "COALESCE(mactivos_margen,0) + COALESCE(mpasivos_margen,0)")
    add_ratio("pdf_saldo_vs_payroll",    ["mcuentas_saldo", "mpayroll"], "mcuentas_saldo / (ABS(mpayroll) + 1.0)")

    # Base 760 + fe_pdf
    print("[3/4] Calculando Base 760 + bloque fe_pdf en DuckDB ...", flush=True)
    sel_base = ["t.numero_de_cliente", "t.foto_mes", "tg.clase_ternaria", "tg.es_baja3"]
    base_feats = []
    for c in num_cols:
        sel_base.append(f"CAST(t.\"{c}\" AS FLOAT) AS \"{c}\"")
        sel_base.append(f"CAST(LAG(t.\"{c}\", 1) OVER w AS FLOAT) AS \"{c}_lag1\"")
        sel_base.append(f"CAST(LAG(t.\"{c}\", 2) OVER w AS FLOAT) AS \"{c}_lag2\"")
        sel_base.append(f"CAST(t.\"{c}\" - LAG(t.\"{c}\", 1) OVER w AS FLOAT) AS \"{c}_delta1\"")
        sel_base.append(f"CAST(t.\"{c}\" - LAG(t.\"{c}\", 2) OVER w AS FLOAT) AS \"{c}_delta2\"")
        base_feats.extend([c, f"{c}_lag1", f"{c}_lag2", f"{c}_delta1", f"{c}_delta2"])

    pdf_extra_sql = list(ratios_sql)
    pdf_extra_feats = [s.split(" AS ")[-1].strip() for s in ratios_sql]

    for c in mon_cols:
        pdf_extra_sql.append(
            f"CAST((t.\"{c}\" - LAG(t.\"{c}\", 1) OVER w) / (ABS(LAG(t.\"{c}\", 1) OVER w) + 1.0) AS FLOAT) AS \"{c}_rel1\""
        )
        pdf_extra_sql.append(
            f"CAST((t.\"{c}\" - LAG(t.\"{c}\", 2) OVER w) / (ABS(LAG(t.\"{c}\", 2) OVER w) + 1.0) AS FLOAT) AS \"{c}_rel2\""
        )
        pdf_extra_sql.append(
            f"CAST(STDDEV_SAMP(t.\"{c}\") OVER w3 AS FLOAT) AS \"{c}_std3\""
        )
        pdf_extra_sql.append(
            f"CAST(STDDEV_SAMP(t.\"{c}\") OVER w3 / (ABS(AVG(t.\"{c}\") OVER w3) + 1.0) AS FLOAT) AS \"{c}_cv3\""
        )
        pdf_extra_feats.extend([f"{c}_rel1", f"{c}_rel2", f"{c}_std3", f"{c}_cv3"])

    subas1 = " + ".join([f"CASE WHEN t.\"{c}\" > LAG(t.\"{c}\", 1) OVER w THEN 1 ELSE 0 END" for c in mon_cols])
    subas2 = " + ".join([f"CASE WHEN t.\"{c}\" > LAG(t.\"{c}\", 2) OVER w THEN 1 ELSE 0 END" for c in mon_cols])
    pdf_extra_sql.append(f"CAST(({subas1}) AS FLOAT) AS pdf_n_subas_1m")
    pdf_extra_sql.append(f"CAST(({subas2}) AS FLOAT) AS pdf_n_subas_2m")
    pdf_extra_feats.extend(["pdf_n_subas_1m", "pdf_n_subas_2m"])

    con.execute(f"""
        CREATE TEMP TABLE feat_full AS
        SELECT {', '.join(sel_base + pdf_extra_sql)}
        FROM tratada t
        JOIN targets tg USING (numero_de_cliente, foto_mes)
        WINDOW
            w  AS (PARTITION BY t.numero_de_cliente ORDER BY t.foto_mes),
            w3 AS (PARTITION BY t.numero_de_cliente ORDER BY t.foto_mes ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
    """)

    # Vista rank_cero (percentil mensual con cero fijo en monetarias + lags/deltas)
    print("[4/4] Calculando bloque rank_cero (anti-inflacion) y cargando 201903-201910 en RAM ...", flush=True)
    mon_set = set(mon_cols)
    sel_rk0 = ["numero_de_cliente", "foto_mes"]
    for c in num_cols:
        if c in mon_set:
            sel_rk0.append(
                f"CASE "
                f"WHEN \"{c}\" IS NULL THEN NULL "
                f"WHEN \"{c}\" > 0 THEN CUME_DIST() OVER (PARTITION BY foto_mes, (\"{c}\" > 0) ORDER BY \"{c}\") "
                f"WHEN \"{c}\" < 0 THEN -CUME_DIST() OVER (PARTITION BY foto_mes, (\"{c}\" < 0) ORDER BY -\"{c}\") "
                f"ELSE 0.0 END AS \"{c}\""
            )
        else:
            sel_rk0.append(f"\"{c}\"")

    con.execute(f"CREATE TEMP TABLE rk_base AS SELECT {', '.join(sel_rk0)} FROM tratada")
    sel_rk_full = ["r.numero_de_cliente", "r.foto_mes"]
    for c in num_cols:
        sel_rk_full.append(f"CAST(r.\"{c}\" AS FLOAT) AS \"{c}\"")
        sel_rk_full.append(f"CAST(LAG(r.\"{c}\", 1) OVER w AS FLOAT) AS \"{c}_lag1\"")
        sel_rk_full.append(f"CAST(LAG(r.\"{c}\", 2) OVER w AS FLOAT) AS \"{c}_lag2\"")
        sel_rk_full.append(f"CAST(r.\"{c}\" - LAG(r.\"{c}\", 1) OVER w AS FLOAT) AS \"{c}_delta1\"")
        sel_rk_full.append(f"CAST(r.\"{c}\" - LAG(r.\"{c}\", 2) OVER w AS FLOAT) AS \"{c}_delta2\"")

    con.execute(f"""
        CREATE TEMP TABLE feat_rank AS
        SELECT {', '.join(sel_rk_full)}
        FROM rk_base r
        WINDOW w AS (PARTITION BY r.numero_de_cliente ORDER BY r.foto_mes)
    """)

    meses_ram = rango_meses(201903, 201910)
    feats_pdf = base_feats + pdf_extra_feats
    DATA_BASE, DATA_PDF, DATA_RANK = {}, {}, {}

    for m in meses_ram:
        df_f = con.execute(f"SELECT * FROM feat_full WHERE foto_mes = {m} ORDER BY numero_de_cliente").df()
        df_r = con.execute(f"SELECT * FROM feat_rank WHERE foto_mes = {m} ORDER BY numero_de_cliente").df()
        meta = {
            "cli": df_f["numero_de_cliente"].to_numpy(dtype=np.int64),
            "clase": df_f["clase_ternaria"].to_numpy(),
            "b3": df_f["es_baja3"].to_numpy(dtype=bool),
        }
        DATA_BASE[m] = {"X": df_f[base_feats].to_numpy(dtype=np.float32, copy=True), **meta}
        DATA_PDF[m]  = {"X": df_f[feats_pdf].to_numpy(dtype=np.float32, copy=True), **meta}
        DATA_RANK[m] = {"X": df_r[base_feats].to_numpy(dtype=np.float32, copy=True), **meta}
        del df_f, df_r
        gc.collect()

    con.close()
    ram_gb = (
        sum(d["X"].nbytes for d in DATA_BASE.values())
        + sum(d["X"].nbytes for d in DATA_PDF.values())
        + sum(d["X"].nbytes for d in DATA_RANK.values())
    ) / 1e9
    print(
        f"[OK] Datos listos en {time.time()-t0:.1f}s | Base:{len(base_feats)} | fe_pdf:{len(feats_pdf)} | "
        f"Rank:{len(base_feats)} | RAM total:{ram_gb:.2f} GB",
        flush=True,
    )
    return DATA_BASE, DATA_PDF, DATA_RANK, base_feats, feats_pdf, base_feats


# ==========================================
# 3. MOTOR DE ENTRENAMIENTO (LGBM PRE-BINADO + XGBOOST)
# ==========================================
def preparar_ventana(DATA, tr_meses, col_idx=None, w_baja1=1.0, w_baja3=0.0, pesos_mes="igual"):
    meses_ord = sorted(tr_meses)
    horizonte = mes_mas(meses_ord[-1], 2)
    n_m = len(meses_ord)
    Xs, ys, ws, ecs, recs = [], [], [], [], []
    for pos, m in enumerate(meses_ord):
        rec = (n_m - 1) - pos
        dm = DATA[m]
        cl, b3 = dm["clase"], dm["b3"]
        usar_b3 = (w_baja3 > 0) and (mes_mas(m, 3) <= horizonte)
        es_cont = (cl == "CONTINUA") & (~b3 if usar_b3 else True)
        y = np.isin(cl, ["BAJA+1", "BAJA+2"]).astype(np.int8)
        w = np.ones(len(cl), dtype=np.float32)
        w[cl == "BAJA+1"] *= w_baja1
        if usar_b3:
            mb3 = (cl == "CONTINUA") & b3
            y[mb3] = 1
            w[mb3] = w_baja3
        if pesos_mes == "flor_lineal" and n_m > 1:
            w *= 0.5 + 0.5 * (pos / (n_m - 1))
        Xm = dm["X"] if col_idx is None else dm["X"][:, col_idx]
        Xs.append(Xm); ys.append(y); ws.append(w)
        ecs.append(es_cont); recs.append(np.full(len(cl), rec, dtype=np.int8))
    return np.vstack(Xs), np.concatenate(ys), np.concatenate(ws), np.concatenate(ecs), np.concatenate(recs)


def muestrear(es_cont, rec_all, w_base, fraccion, seed):
    rng = np.random.default_rng(seed)
    idx_b = np.flatnonzero(~es_cont)
    if isinstance(fraccion, dict):
        partes = [idx_b]
        mult = np.ones(len(w_base), dtype=np.float32)
        for rv in np.unique(rec_all):
            f_m = float(fraccion.get(int(rv), min(fraccion.values())))
            idx_c = np.flatnonzero(es_cont & (rec_all == rv))
            eleg = rng.choice(idx_c, size=max(1, round(f_m * len(idx_c))), replace=False) if f_m < 1.0 else idx_c
            partes.append(eleg)
            if f_m < 1.0:
                mult[eleg] = 1.0 / f_m
        filas = np.sort(np.concatenate(partes))
        return filas, w_base[filas] * mult[filas]
    f = float(fraccion)
    if f < 1.0:
        idx_c = np.flatnonzero(es_cont)
        eleg = rng.choice(idx_c, size=max(1, round(f * len(idx_c))), replace=False)
        filas = np.sort(np.concatenate([idx_b, eleg]))
        w_sub = w_base[filas].copy()
        w_sub[es_cont[filas]] *= 1.0 / f
        return filas, w_sub
    return np.arange(len(w_base)), w_base.copy()


def fit_lgb(DATA, tr_meses, val_meses, params, rondas, n_sem, hilos, col_idx=None,
            fraccion=0.25, w_baja1=1.0, w_baja3=0.0, pesos_mes="igual"):
    t0 = time.perf_counter()
    X_all, y_all, w_base, es_cont, rec_all = preparar_ventana(DATA, tr_meses, col_idx, w_baja1, w_baja3, pesos_mes)
    base_ds = lgb.Dataset(
        X_all, label=y_all, free_raw_data=False,
        params={"max_bin": 255, "data_random_seed": 1, "verbosity": -1},
    ).construct()

    X_vals = {m: (DATA[m]["X"] if col_idx is None else DATA[m]["X"][:, col_idx]) for m in val_meses}
    acc = {m: np.zeros(len(X_vals[m]), dtype=np.float64) for m in val_meses}

    for s in SEMILLAS_20[:n_sem]:
        filas, w_sub = muestrear(es_cont, rec_all, w_base, fraccion, s)
        # En LightGBM 4.7 construct() debe ir ANTES de set_label() y set_weight()
        ds = base_ds.subset(filas).construct()
        ds.set_label(y_all[filas])
        ds.set_weight(w_sub)
        m_lgb = lgb.train({**params, "seed": s, "num_threads": hilos}, ds, num_boost_round=rondas)
        for m in val_meses:
            acc[m] += m_lgb.predict(X_vals[m], num_threads=hilos)
        del ds, m_lgb

    del X_all, base_ds
    gc.collect()
    return {m: acc[m] / n_sem for m in val_meses}, round(time.perf_counter() - t0, 1)


def fit_xgb(DATA, tr_meses, val_meses, n_sem, hilos, col_idx=None, fraccion=0.25, w_baja1=0.40, w_baja3=0.50):
    t0 = time.perf_counter()
    X_all, y_all, w_base, es_cont, rec_all = preparar_ventana(DATA, tr_meses, col_idx, w_baja1, w_baja3, "igual")
    dvals = {m: xgb.DMatrix(DATA[m]["X"] if col_idx is None else DATA[m]["X"][:, col_idx]) for m in val_meses}
    acc = {m: np.zeros(len(DATA[m]["cli"]), dtype=np.float64) for m in val_meses}

    for s in SEMILLAS_20[:n_sem]:
        filas, w_sub = muestrear(es_cont, rec_all, w_base, fraccion, s)
        dtr = xgb.DMatrix(X_all[filas], label=y_all[filas], weight=w_sub)
        p_xgb = {
            "objective": "binary:logistic", "tree_method": "hist", "max_bin": 255,
            "learning_rate": 0.035, "max_depth": 6, "min_child_weight": 60,
            "colsample_bytree": 0.45, "subsample": 0.85, "reg_lambda": 6.0,
            "seed": s, "nthread": hilos, "verbosity": 0,
        }
        bst = xgb.train(p_xgb, dtr, num_boost_round=400)
        for m in val_meses:
            acc[m] += bst.predict(dvals[m])
        del dtr, bst

    del X_all, dvals
    gc.collect()
    return {m: acc[m] / n_sem for m in val_meses}, round(time.perf_counter() - t0, 1)


def calcular_poda95(DATA, tr_meses, hilos, umbral=0.95):
    X_all, y_all, w_base, es_cont, rec_all = preparar_ventana(DATA, tr_meses, w_baja1=0.40, w_baja3=0.50)
    base_ds = lgb.Dataset(
        X_all, label=y_all, free_raw_data=False,
        params={"max_bin": 255, "data_random_seed": 1, "verbosity": -1},
    ).construct()
    gains = np.zeros(X_all.shape[1], dtype=np.float64)
    for s in SEMILLAS_20[:3]:
        filas, w_sub = muestrear(es_cont, rec_all, w_base, 0.25, s)
        ds = base_ds.subset(filas).construct()
        ds.set_label(y_all[filas])
        ds.set_weight(w_sub)
        m = lgb.train({**PARAMS_V7, "seed": s, "num_threads": hilos}, ds, num_boost_round=250)
        gains += m.feature_importance(importance_type="gain")
        del ds, m
    del X_all, base_ds
    orden = np.argsort(-gains)
    acum = np.cumsum(gains[orden]) / (gains.sum() + 1e-12)
    return np.sort(orden[:max(220, int(np.searchsorted(acum, umbral) + 1))])


# ==========================================
# 4. CORRIDA DE LOS 5 PLIEGUES OFICIALES (201906-201910)
# ==========================================
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--crudo", default=None, help="Ruta a competencia_02_crudo.csv.gz")
    parser.add_argument("--semillas", type=int, default=8, help="8 (como reajuste v7) o 20 (regla oficial completa)")
    parser.add_argument("--hilos", type=int, default=os.cpu_count() or 8)
    parser.add_argument("--salida", default="resultados/luis_5pliegues_sobre_v7.json")
    parser.add_argument("--solo-verificar", action="store_true", help="Corre solo las autopruebas sin leer datos")
    args = parser.parse_args()

    verificar_reglas_internas()
    if args.solo_verificar:
        return

    ruta_crudo = detectar_crudo(args.crudo)
    DATA_BASE, DATA_PDF, DATA_RANK, feats_b, feats_p, feats_r = preparar_datos_2019(ruta_crudo, args.hilos)

    # Podas y estaticos congelados en 201903-201904 (0% fuga hacia ninguno de los 5 pliegues)
    print("\n[INFO] Calculando podas al 95% y modelos estaticos congelados (201903-201904)...", flush=True)
    tr_est = [201903, 201904]
    idx_base95 = calcular_poda95(DATA_BASE, tr_est, args.hilos)
    idx_pdf95  = calcular_poda95(DATA_PDF,  tr_est, args.hilos)
    idx_rnk95  = calcular_poda95(DATA_RANK, tr_est, args.hilos)
    print(f"       Poda 95%: Base {len(idx_base95)}/{len(feats_b)} | fe_pdf {len(idx_pdf95)}/{len(feats_p)} | Rank {len(idx_rnk95)}/{len(feats_r)}")

    # Estatico V7 (congelado en 201903-201904, 20 semillas)
    est_v7, _ = fit_lgb(DATA_BASE, tr_est, PLIEGUES_5, PARAMS_V7, 300, 20, args.hilos, fraccion=0.25)

    # Estatico PL06 (congelado en 201903-201904, 6+6+4 semillas)
    est_p05, _ = fit_lgb(DATA_PDF,  tr_est, PLIEGUES_5, PARAMS_CONS_A, 450, 6, args.hilos, col_idx=idx_pdf95, w_baja1=0.40, w_baja3=0.50)
    est_p08, _ = fit_lgb(DATA_RANK, tr_est, PLIEGUES_5, PARAMS_CONS_A, 450, 6, args.hilos, col_idx=idx_rnk95, w_baja1=0.40, w_baja3=0.50)
    if TIENE_XGB:
        est_p10, _ = fit_xgb(DATA_PDF, tr_est, PLIEGUES_5, 4, args.hilos, col_idx=idx_pdf95)
        est_pl06 = {m: 0.40 * logit_z(est_p05[m]) + 0.35 * logit_z(est_p08[m]) + 0.25 * logit_z(est_p10[m]) for m in PLIEGUES_5}
    else:
        print("[WARN] xgboost no esta instalado; E5_PL06 corre con LGBM fe_pdf + LGBM rank_cero (pip install xgboost).")
        est_pl06 = {m: 0.55 * logit_z(est_p05[m]) + 0.45 * logit_z(est_p08[m]) for m in PLIEGUES_5}

    b4_frac = {0: 0.40, 1: 0.30, 2: 0.20, 3: 0.15}
    resultados_pliegues = {str(d): {} for d in PLIEGUES_5}

    for d in PLIEGUES_5:
        u_tr = mes_mas(d, -2)
        tr_all = rango_meses(201903, u_tr)
        tr_4m  = rango_meses(max(201903, mes_mas(u_tr, -3)), u_tr)
        print(f"\n==================== PLIEGUE {d} (train {tr_all[0]}-{tr_all[-1]}) ====================", flush=True)

        # 0) Control exacto v7
        p_v7, t_v7 = fit_lgb(DATA_BASE, tr_all, [d], PARAMS_V7, 300, args.semillas, args.hilos, fraccion=0.25)

        # 1) Hibrido Logit Z-Score sobre v7 (costo 0s extra)
        sc_e1 = 0.50 * logit_z(p_v7[d]) + 0.50 * logit_z(est_v7[d])

        # 2) V7 podado al 95% del gain
        p_e2, t_e2 = fit_lgb(DATA_BASE, tr_all, [d], PARAMS_V7, 300, args.semillas, args.hilos, col_idx=idx_base95, fraccion=0.25)

        # 3) V7 con ventana 4m + muestreo escalonado B4
        p_e3, t_e3 = fit_lgb(DATA_BASE, tr_4m, [d], PARAMS_V7, 300, args.semillas, args.hilos, fraccion=b4_frac)

        # 4) fe_pdf podado 95% sobre m25
        p_e4, t_e4 = fit_lgb(DATA_PDF, tr_all, [d], PARAMS_CONS_A, 450, args.semillas, args.hilos,
                             col_idx=idx_pdf95, fraccion=0.25, w_baja1=0.40, w_baja3=0.50)

        # 5) PL06 Hibrido completo (Est + Rj4 B4 con fe_pdf + rank_cero + XGB)
        n_lgb = max(4, args.semillas // 2)
        n_xgb = max(3, args.semillas // 3)
        r_p05, tr1 = fit_lgb(DATA_PDF,  tr_4m, [d], PARAMS_CONS_A, 450, n_lgb, args.hilos, col_idx=idx_pdf95, fraccion=b4_frac, w_baja1=0.40, w_baja3=0.50)
        r_p08, tr2 = fit_lgb(DATA_RANK, tr_4m, [d], PARAMS_CONS_A, 450, n_lgb, args.hilos, col_idx=idx_rnk95, fraccion=b4_frac, w_baja1=0.40, w_baja3=0.50)
        if TIENE_XGB:
            r_p10, tr3 = fit_xgb(DATA_PDF, tr_4m, [d], n_xgb, args.hilos, col_idx=idx_pdf95, fraccion=b4_frac)
            rj_pl06 = 0.40 * logit_z(r_p05[d]) + 0.35 * logit_z(r_p08[d]) + 0.25 * logit_z(r_p10[d])
            t_e5 = round(tr1 + tr2 + tr3, 1)
        else:
            rj_pl06 = 0.55 * logit_z(r_p05[d]) + 0.45 * logit_z(r_p08[d])
            t_e5 = round(tr1 + tr2, 1)
        sc_e5 = 0.50 * zscore(est_pl06[d]) + 0.50 * zscore(rj_pl06)

        brazos = [
            ("V7_base_m25",          p_v7[d], t_v7),
            ("E1_V7_Hibrido_LogitZ", sc_e1,   t_v7),
            ("E2_V7_Poda95",         p_e2[d], t_e2),
            ("E3_V7_Ventana4m_B4",   p_e3[d], t_e3),
            ("E4_fe_pdf_poda95",     p_e4[d], t_e4),
            ("E5_PL06_Hibrido_Full", sc_e5,   t_e5),
        ]

        ref_banda = None
        for nombre, sc, tt in brazos:
            ev = evaluar(sc, DATA_BASE[d])
            if nombre == "V7_base_m25":
                ref_banda = ev["banda_M"]
            delta = round(ev["banda_M"] - ref_banda, 2)
            resultados_pliegues[str(d)][nombre] = {**ev, "delta_v7_M": delta, "tiempo_s": tt}
            print(
                f"  {nombre:22s} | Banda:{ev['banda_M']:6.2f}M (Δ{delta:+6.2f}M) | "
                f"@2.325%:{ev['corte_2325_M']:6.2f}M (arrep {ev['arrepentimiento_2325_pct']:4.2f}%) | "
                f"AUC:{ev['auc']:.4f} | B2:{ev['tp_baja2']:3d} | {tt:5.1f}s",
                flush=True,
            )

    # Consolidado oficial S (5 pliegues) vs umbral +11.03 M, veto -20 M y arrepentimiento <= 3.50%
    resumen = {}
    print("\n==================== RESUMEN OFICIAL 5 PLIEGUES (201906-201910) ====================")
    print(f"Regla del equipo: S > +{UMBRAL_5P_M:.2f}M | min >= {VETO_M:.1f}M | arrep <= {TOPE_ARREPENTIMIENTO_PCT:.2f}%\n")
    nombres = list(resultados_pliegues[str(PLIEGUES_5[0])].keys())
    for nombre in nombres:
        diffs = [resultados_pliegues[str(d)][nombre]["delta_v7_M"] for d in PLIEGUES_5]
        arreps = [resultados_pliegues[str(d)][nombre]["arrepentimiento_2325_pct"] for d in PLIEGUES_5]
        s_total = round(sum(diffs), 2)
        min_d = round(min(diffs), 2)
        arrep_med = round(sum(arreps) / len(arreps), 2)
        banda_tot = round(sum(resultados_pliegues[str(d)][nombre]["banda_M"] for d in PLIEGUES_5), 2)
        corte_tot = round(sum(resultados_pliegues[str(d)][nombre]["corte_2325_M"] for d in PLIEGUES_5), 2)
        acc_med = round(sum(resultados_pliegues[str(d)][nombre]["accuracy"] for d in PLIEGUES_5) / 5, 5)
        auc_med = round(sum(resultados_pliegues[str(d)][nombre]["auc"] for d in PLIEGUES_5) / 5, 5)
        tp_tot = sum(resultados_pliegues[str(d)][nombre]["tp_baja2"] for d in PLIEGUES_5)
        t_max = max(resultados_pliegues[str(d)][nombre]["tiempo_s"] for d in PLIEGUES_5)

        if nombre == "V7_base_m25":
            veredicto = "REFERENCIA"
        elif min_d < VETO_M:
            veredicto = "VETO"
        elif s_total > UMBRAL_5P_M and arrep_med <= TOPE_ARREPENTIMIENTO_PCT:
            veredicto = "PASA_REGLA"
        elif s_total > UMBRAL_5P_M:
            veredicto = "PASA_S_REVISAR_CORTE"
        else:
            veredicto = "NO_PASA"

        resumen[nombre] = {
            "S_delta_v7_M": s_total,
            "min_pliegue_M": min_d,
            "arrep_medio_2325_pct": arrep_med,
            "veredicto": veredicto,
            "suma_banda_M": banda_tot,
            "suma_corte_2325_M": corte_tot,
            "acc_media": acc_med,
            "auc_media": auc_med,
            "tp_baja2_total": tp_tot,
            "tiempo_max_s": t_max,
            "deltas_por_mes": {str(d): resultados_pliegues[str(d)][nombre]["delta_v7_M"] for d in PLIEGUES_5},
        }
        print(
            f"  {nombre:22s} | S={s_total:+7.2f}M (min {min_d:+6.2f}M) | arrep:{arrep_med:4.2f}% -> {veredicto:20s} | "
            f"@2.325%:{corte_tot:7.2f}M | AUC:{auc_med:.4f} | B2:{tp_tot:4d} | max:{t_max:5.1f}s"
        )

    out_path = Path(args.salida)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "experimento": "luis_5pliegues_sobre_v7",
        "fecha_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pliegues": PLIEGUES_5,
        "semillas_por_brazo": args.semillas,
        "xgboost_activo": TIENE_XGB,
        "umbral_oficial_M": UMBRAL_5P_M,
        "veto_M": VETO_M,
        "tope_arrepentimiento_pct": TOPE_ARREPENTIMIENTO_PCT,
        "resumen": resumen,
        "por_pliegue": resultados_pliegues,
    }
    texto = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    assert "numero_de_cliente" not in texto, "Bloqueado: no se permiten IDs de clientes en resultados/"
    out_path.write_text(texto, encoding="utf-8")
    print(f"\n[OK] Resumen guardado en {out_path} (verificado sin datos por cliente).")


if __name__ == "__main__":
    main()