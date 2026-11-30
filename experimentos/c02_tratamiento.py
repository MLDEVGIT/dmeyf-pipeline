"""C02 — tratamiento de variables rotas (docs/PLAN_PRUEBAS.md § 23, protocolo escrito antes de correr; era el § 19 antes de
integrar la rama con main, y así lo cita resultados/c02_tratamiento.json).

Inyecta variables en cero en 201908 y 201909, calcula las features con cada tratamiento (features.sql_tratada antes
de lags y deltas), entrena las 5 primeras semillas de ce02 con el tratamiento aplicado al entrenamiento y compara la
ganancia del binario en el corte de ce02 contra lo de hoy (modelos actuales, sin tratamiento). Solo 2019; 201910
bloqueado por evaluacion/particiones.leer_target. La regla de decisión del § 23 se aplica al final.

Uso: python -m experimentos.c02_tratamiento [--hilos 8] [--salida resultados/c02_tratamiento.json]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
from sklearn.metrics import roc_auc_score

from entrenamiento.fabrica import parametros
from evaluacion import ganancia as G
from evaluacion import particiones as P
from pipeline_competencia02 import calidad
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS
from pipeline_competencia02.features import crear_prev, nombres, q, sql_mes, sql_tratada

TRAIN, DESARROLLO = list(P.ENTRENAMIENTO), list(P.DESARROLLO)
SEMILLAS = 5
SEMILLA_AZAR = 20261128
TAMANIOS = (9, 20, 40)
CASOS = [(201908, 201908), (201908, 201909), (201909, 201909)]   # (mes inyectado, mes medido)
TRATAMIENTOS = ("ninguno", "faltante", "ultimo_valor")
CLASES = {"CONTINUA": 0, "BAJA+1": 1, "BAJA+2": 2}


def cargar_crudo(con) -> list[str]:
    con.execute(f"CREATE TABLE crudo AS SELECT * FROM read_parquet('{RUTAS.historico_2019.as_posix()}') "
                f"WHERE foto_mes <= 201909")
    return [c for c, *_ in con.execute("DESCRIBE crudo").fetchall() if c not in ("numero_de_cliente", "foto_mes")]


def inyectar(con, mes: int | None, variables: list[str]) -> str:
    """Vista con las variables en 0 para todos los clientes de `mes`."""
    if not mes or not variables:
        return "crudo"
    rep = ", ".join(f"CASE WHEN foto_mes = {mes} THEN 0 ELSE {q(v)} END AS {q(v)}" for v in variables)
    con.execute(f"CREATE OR REPLACE VIEW inyectado AS SELECT * REPLACE ({rep}) FROM crudo")
    return "inyectado"


def features(con, base: str, rotas: dict, tratamiento: str, meses: list[int], cols: list[str], pred: list[str]):
    """{mes: (X, clientes)} con el tratamiento aplicado a la fuente antes de lags y deltas."""
    con.execute(f"CREATE OR REPLACE TEMP TABLE src AS {sql_tratada(base, rotas, tratamiento)}")
    crear_prev(con, "src")
    out = {}
    sel = ", ".join(f"CAST({q(c)} AS DOUBLE)" for c in pred)
    for m in meses:
        con.execute(f"CREATE OR REPLACE TEMP TABLE f AS {sql_mes('src', cols, m)}")
        clientes = con.execute("SELECT numero_de_cliente FROM f ORDER BY numero_de_cliente").fetchnumpy()
        X = con.execute(f"SELECT {sel} FROM f ORDER BY numero_de_cliente").fetchnumpy()
        out[m] = (np.column_stack([np.asarray(X[k], dtype="float64") for k in X]),
                  np.asarray(clientes["numero_de_cliente"]))
    return out


def igual_a_versionadas(con, cols: list[str], meses: list[int]) -> bool:
    """Control: las features sin tratamiento armadas acá son las de RUTAS.features_2019."""
    con.execute("CREATE OR REPLACE TEMP TABLE src AS SELECT * FROM crudo")
    crear_prev(con, "src")
    for m in meses:
        v = f"read_parquet('{(RUTAS.features_2019 / f'features_{m}.parquet').as_posix()}')"
        nuestra = sql_mes("src", cols, m)
        lista = "numero_de_cliente, foto_mes, " + ", ".join(q(c) for c in nombres(cols))
        n = con.execute(f"SELECT (SELECT count(*) FROM (SELECT {lista} FROM ({nuestra}) EXCEPT SELECT {lista} FROM {v})) + "
                        f"(SELECT count(*) FROM (SELECT {lista} FROM {v} EXCEPT SELECT {lista} FROM ({nuestra})))").fetchone()[0]
        if n:
            print(f"control: {m} difiere en {n} filas", flush=True)
            return False
    return True


def clases(con, meses, clientes_por_mes) -> dict:
    tgt = P.leer_target(con, RUTAS.target_2019_v2.as_posix(), meses).fetchall()
    d = {(c, m): CLASES[k] for c, m, k in tgt}
    return {m: np.array([d[(c, m)] for c in clientes_por_mes[m]], dtype="int8") for m in meses}


def ganancia_en_corte(score, clase, clientes, fraccion) -> float:
    k = G.envios(fraccion, len(score))
    return float(G.curva(score, clase == 2, clientes)[k - 1])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--catalogo", default="ce02", help="el del protocolo es ce02; tc01 solo para probar con la muestra")
    ap.add_argument("--salida", type=Path, default=RAIZ / "resultados" / "c02_tratamiento.json")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    cat = K.cargar(K.archivo(a.catalogo))
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    est = {e["objetivo"]: e for e in cat["estrategias"]}
    con = duckdb.connect()
    con.execute(f"SET threads = {a.hilos}")
    cols = cargar_crudo(con)

    # máscara de la detección (umbrales de la política) y patrones a inyectar
    props = calidad.proporciones_por_mes(con, "crudo", cols)
    u = calidad.umbrales()
    rotas_hist = {m: v for m, v in calidad.detectar_historia(props, u).items() if v}
    casi_cero = {v for v in cols if all((props[m][v]["ceros"] or 0) > u["casi_todo"] - 0.05 for m in props)}
    candidatas = sorted(v for v in cols if v not in casi_cero)
    orden = list(np.random.default_rng(SEMILLA_AZAR).permutation(candidatas))
    patrones = {"real": sorted(rotas_hist[201905]), **{f"n{t}": sorted(orden[:t]) for t in TAMANIOS}}
    rep = {"experimento": "c02_tratamiento", "protocolo": "docs/PLAN_PRUEBAS.md § 23", "catalogo": a.catalogo,
           "semillas": [m["semilla"] for m in est["binary"]["modelos"][:SEMILLAS]],
           "fraccion": {o: est[o]["corte"]["fraccion"] for o in est}, "mascara_historia": rotas_hist,
           "patrones": patrones}
    rep["control_features_iguales_a_versionadas"] = igual_a_versionadas(con, cols, [201903, 201908])
    print("control:", rep["control_features_iguales_a_versionadas"], flush=True)

    # la detección marca lo inyectado
    detecta = {}
    for nombre, vs in patrones.items():
        for mes in (201908, 201909):
            base = inyectar(con, mes, vs)
            p = calidad.proporciones_por_mes(con, base, cols)
            marcadas = set(calidad.rotas(calidad.detectar(p[mes], [p[x] for x in p if x < mes], u)))
            detecta[f"{nombre}_{mes}"] = sorted(set(vs) - marcadas)
    rep["inyectadas_no_detectadas"] = detecta

    # modelos: actuales (ce02, 5 semillas) y reentrenados con cada tratamiento
    modelos = {"actuales": {o: [lgb.Booster(model_file=str(RUTAS.modelos / m["archivo"]))
                                for m in est[o]["modelos"][:SEMILLAS]] for o in est}}
    for T in ("faltante", "ultimo_valor"):
        ft = features(con, "crudo", rotas_hist, T, TRAIN, cols, pred)
        cl = clases(con, TRAIN, {m: ft[m][1] for m in TRAIN})
        X = np.vstack([ft[m][0] for m in TRAIN])
        y = np.concatenate([cl[m] for m in TRAIN])
        del ft
        modelos[f"reentrenados_{T}"] = {}
        for o, e in est.items():
            ds = lgb.Dataset(X, label=(y > 0).astype("int8") if o == "binary" else y, feature_name=pred,
                             free_raw_data=False, params={"max_bin": e["params"].get("max_bin"),
                                                          "data_random_seed": e["params"].get("data_random_seed"),
                                                          "verbosity": -1}).construct()
            modelos[f"reentrenados_{T}"][o] = []
            for m in e["modelos"][:SEMILLAS]:
                t = time.perf_counter()
                modelos[f"reentrenados_{T}"][o].append(lgb.train(
                    parametros(e["params"], m["semilla"], o, e.get("num_class"), a.hilos), ds,
                    num_boost_round=e["rondas"]))
                print(f"{T} {o} {m['semilla']}: {time.perf_counter() - t:.0f} s", flush=True)
        del X, y

    # medición: casos limpios e inyectados, cada tratamiento con cada conjunto de modelos
    escenarios = [("limpio", None, [], m) for m in DESARROLLO]
    escenarios += [(n, mi, vs, mm) for n, vs in patrones.items() for mi, mm in CASOS]
    filas = []
    for nombre, mes_iny, vs, mes in escenarios:
        base = inyectar(con, mes_iny, vs)
        rotas = {**rotas_hist}
        if mes_iny:
            rotas[mes_iny] = sorted(set(rotas.get(mes_iny, [])) | set(vs))
        for T in TRATAMIENTOS:
            (X, clientes), = features(con, base, rotas, T, [mes], cols, pred).values()
            clase = clases(con, [mes], {mes: clientes})[mes]
            for conjunto, mods in modelos.items():
                fila = {"patron": nombre, "inyectado": mes_iny, "medido": mes, "tratamiento": T, "modelos": conjunto}
                for o, bs in mods.items():
                    ps = [b.predict(X, num_threads=a.hilos) for b in bs]
                    ps = [p if est[o]["columna_score"] is None else p[:, est[o]["columna_score"]] for p in ps]
                    ens = np.mean(ps, axis=0)
                    f = rep["fraccion"][o]
                    fila[o] = {"ensamble": ganancia_en_corte(ens, clase, clientes, f),
                               "semillas": [ganancia_en_corte(p, clase, clientes, f) for p in ps],
                               "auc_baja2": float(roc_auc_score(clase == 2, ens))}
                filas.append(fila)
            print(nombre, mes_iny, mes, T, {c: round(x["binary"]["ensamble"] / 1e6, 1) for c, x in
                                           ((f["modelos"], f) for f in filas[-len(modelos):])}, flush=True)
    rep["filas"] = filas
    rep["decision"] = decidir(filas)
    rep["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(rep["decision"], indent=1, ensure_ascii=False))
    return 0


def decidir(filas: list[dict]) -> dict:
    """Regla del § 23 (el umbral de 4 de 5 semillas se conserva; su justificación está corregida en la nota del § 23)."""
    def g(patron_filtro, T, conjunto):
        sel = [f for f in filas if patron_filtro(f) and f["tratamiento"] == T and f["modelos"] == conjunto]
        ens = sum(f["binary"]["ensamble"] for f in sel)
        sem = np.sum([f["binary"]["semillas"] for f in sel], axis=0)
        return ens, sem

    def inyectados(f):
        return f["patron"] != "limpio"

    def limpios(f):
        return f["patron"] == "limpio"

    hoy_iny, hoy_iny_s = g(inyectados, "ninguno", "actuales")
    hoy_lim, _ = g(limpios, "ninguno", "actuales")
    out = {"hoy": {"inyectados": hoy_iny, "limpios": hoy_lim}, "tratamientos": {}}
    for T in ("faltante", "ultimo_valor"):
        e, s = g(inyectados, T, f"reentrenados_{T}")
        el, _ = g(limpios, T, f"reentrenados_{T}")
        delta, delta_s = e - hoy_iny, s - hoy_iny_s
        out["tratamientos"][T] = {
            "delta_inyectados_ensamble": delta, "delta_inyectados_semillas": delta_s.tolist(),
            "semillas_a_favor": int((delta_s > 0).sum()), "delta_limpios_ensamble": el - hoy_lim,
            "mejora": bool(delta > 0 and (delta_s > 0).sum() >= 4),
            "no_empeora_limpios": bool(el - hoy_lim > -0.02 * hoy_lim), "_semillas": s}
    ok = [T for T, r in out["tratamientos"].items() if r["mejora"] and r["no_empeora_limpios"]]
    if not ok:
        eleccion, motivo = "ninguno", "ningún tratamiento cumple las condiciones 1 y 2 del § 23"
    elif len(ok) == 1:
        eleccion, motivo = ok[0], "único que cumple las condiciones 1 y 2"
    else:
        a_favor_uv = int((out["tratamientos"]["ultimo_valor"]["_semillas"] -
                          out["tratamientos"]["faltante"]["_semillas"] > 0).sum())
        mayor = max(ok, key=lambda T: out["tratamientos"][T]["delta_inyectados_ensamble"])
        if mayor == "ultimo_valor" and a_favor_uv >= 4:
            eleccion, motivo = "ultimo_valor", f"cumplen los dos; último valor gana en {a_favor_uv} de 5 semillas"
        elif mayor == "faltante" and 5 - a_favor_uv >= 4:
            eleccion, motivo = "faltante", f"cumplen los dos; faltante gana en {5 - a_favor_uv} de 5 semillas"
        else:
            eleccion, motivo = "faltante", "cumplen los dos sin diferencia pareada clara: el más simple"
    for r in out["tratamientos"].values():
        r.pop("_semillas")
    out.update({"eleccion": eleccion, "motivo": motivo})
    return out


if __name__ == "__main__":
    raise SystemExit(main())
