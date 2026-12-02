"""M01 — muestreo de CONTINUA (PLAN_PRUEBAS.md § 25): evalúa los brazos f = 0,5 y 0,25 contra el catálogo vigente
(cf01, f = 1) y aplica la regla de adopción escrita antes de entrenar.

Para cada catálogo (el vigente y cada brazo), con sus 20 + 20 modelos en 201908 y 201909 (desarrollo; octubre
bloqueado; nada de 2020) y las variables tratadas igual que en la corrida:
  - el corte con el procedimiento de cf01 (experimentos/cf01_cortes.cortar: minimax, τ, MVE, prueba con ρ = 0,33);
  - la ganancia del ensamble en ese corte por mes y estrategia, la ganancia máxima suavizada y el AUC de BAJA+2;
  - la ganancia de cada semilla en ese corte (diferencia pareada contra el vigente, descriptiva);
  - el peor caso de transferencia del corte (evaluacion/comparacion.evaluar_brazo, grilla de E01);
  - el tiempo por semilla: mediana de `entrenar_s` por objetivo en los informes de la fábrica, sumadas.
Antes, las tres comprobaciones para reutilizar cf01 como f = 1 (§ 25) y δ_m = τ · máximo suavizado de cf01.

Entradas, en --modelos (RUTAS.modelos): los modelos y el manifiesto fabricado de cada catálogo
(estrategias_<nombre>.json) y sus informes (fabrica_<nombre>.json); el de f = 1 es --tiempo-ref (la fábrica de cf01
con --primeros 3 en la misma sesión). Salida: resultados/m01_muestreo.json. Con --actualizar, escribe en
catalogo/estrategias_<brazo>.json los sha256 fabricados y el corte del brazo.

Uso: python -m experimentos.m01_muestreo --tiempo-ref <dir>/fabrica_cf01_primeros3.json [--hilos 8] [--actualizar]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np

from evaluacion import comparacion as C
from evaluacion import ganancia as G
from experimentos import cf01_cortes as CF
from experimentos.e01_binario_vs_multiclase import FRACCIONES
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

MESES = CF.MESES
REFERENCIA = "cf01"
BRAZOS = ("cf01_m50", "cf01_m25")
SALIDA = RAIZ / "resultados" / "m01_muestreo.json"
CORTES_REF = RAIZ / "resultados" / "cf01_cortes.json"
CONTEO_TARGET = RAIZ / "resultados" / "tc01_target_2019_v2.json"
UMBRAL_TIEMPO = 1.5
# δ escritos en el protocolo (§ 25), en millones: la función comprueba que salen de cf01_cortes.json
DELTA_PROTOCOLO = {"binario": {"201908": 1.72, "201909": 2.09}, "multiclase_p1": {"201908": 1.78, "201909": 2.07}}


def brazo_de(e: dict) -> str:
    return "binario" if e["objetivo"] == "binary" else "multiclase_p1"


def deltas(cortes_ref: dict) -> dict:
    """δ_m = τ · ganancia máxima suavizada del ensamble del vigente, por estrategia y mes (§ 25)."""
    out = {}
    for b, r in cortes_ref["estrategias"].items():
        out[b] = {m: r["tau"] * v["max_suavizada"] for m, v in r["por_mes"].items()}
    return out


def predecir(man: dict, modelos: Path, d: dict, hilos: int) -> dict:
    """{estrategia: {mes: matriz semillas × clientes}} con el score de cada estrategia."""
    out = {}
    for e in man["estrategias"]:
        P_ = {}
        for m in MESES:
            ps = []
            for mod in e["modelos"]:
                p = lgb.Booster(model_file=str(modelos / mod["archivo"])).predict(d[m][0], num_threads=hilos)
                ps.append(p if e["columna_score"] is None else p[:, e["columna_score"]])
            P_[m] = np.vstack(ps)
        out[brazo_de(e)] = P_
    return out


def evaluar(P_: dict, meta: dict) -> dict:
    """Corte del brazo (procedimiento de cf01), ganancia por semilla en ese corte y transferencia."""
    r = CF.cortar(P_, meta)
    c = r.pop("curvas")
    for m in MESES:
        k = r["por_mes"][str(m)]["envios"]
        r["por_mes"][str(m)]["por_semilla"] = [float(g[k - 1]) for g in c[m]["g_sem"]]
    ev = C.evaluar_brazo({m: list(P_[m]) for m in MESES}, meta, FRACCIONES)
    r["transferencia"] = ev["transferencia"]
    r["transferencia_peor_caso"] = ev["transferencia_peor_caso"]
    r["_curvas"] = c
    return r


def tiempo_por_semilla(informe: dict) -> dict:
    """Mediana de entrenar_s por objetivo (solo los modelos entrenados en esa corrida) y su suma."""
    por = {}
    for h in informe["resultado"]:
        if h.get("origen") == "fabrica":
            por.setdefault(h["objetivo"], []).append(h["entrenar_s"])
    med = {o: float(np.median(v)) for o, v in por.items()}
    if set(med) != {"binary", "multiclass"}:
        raise ValueError(f"el informe {informe.get('catalogo')} no tiene modelos entrenados de los dos objetivos")
    return {"mediana_binario_s": med["binary"], "mediana_multiclase_s": med["multiclass"],
            "por_semilla_s": med["binary"] + med["multiclass"], "modelos": {o: len(v) for o, v in por.items()},
            "maquina": informe.get("maquina"), "hilos": informe.get("hilos")}


def comprobar_referencia(d: dict, modelos: Path, man_ref: dict, cat_ref: dict, ev_ref: dict, cortes_ref: dict | None) -> dict:
    """Las tres comprobaciones para reutilizar cf01 como f = 1 (§ 25)."""
    conteo = json.loads(CONTEO_TARGET.read_text(encoding="utf-8"))["conteo_v2"]
    nombres = {0: "CONTINUA", 1: "BAJA+1", 2: "BAJA+2"}
    datos_ = {}
    ok1 = True
    for m in MESES:
        clase, cli = d[m][1], d[m][2]
        clases = {nombres[k]: int((clase == k).sum()) for k in nombres}
        datos_[str(m)] = {"filas": int(len(cli)), "clases": clases,
                          "clientes_sha256": hashlib.sha256(np.asarray(cli, dtype="int64").tobytes()).hexdigest()}
        ok1 &= clases == conteo[str(m)] and len(np.unique(cli)) == len(cli)
    c1 = {"ok": bool(ok1), "por_mes": datos_, "referencia": mostrar(CONTEO_TARGET) + " → conteo_v2"}
    if cortes_ref is None:
        c2 = {"ok": None, "nota": "sin resultados/cf01_cortes.json de referencia (muestra chica)"}
    else:
        dif = {}
        for b, r in cortes_ref["estrategias"].items():
            for m, v in r["por_mes"].items():
                o = ev_ref[b]["por_mes"][m]
                dif[f"{b} {m}"] = {k: [v[k], o[k]] for k in ("envios", "ganancia", "auc_baja2") if v[k] != o[k]}
        c2 = {"ok": not any(dif.values()), "diferencias": {k: v for k, v in dif.items() if v}}
    sha_cat = {m["archivo"]: m["sha256"] for e in cat_ref["estrategias"] for m in e["modelos"]}
    malos = [m["archivo"] for e in man_ref["estrategias"] for m in e["modelos"]
             if K.sha256(modelos / m["archivo"]) != sha_cat.get(m["archivo"])]
    c3 = {"ok": not malos, "distintos": malos}
    return {"1_filas_clases_clientes": c1, "2_reproduce_cf01_cortes": c2, "3_sha256_del_manifiesto": c3,
            "reutiliza": bool(c1["ok"] and c2["ok"] is not False and c3["ok"])}


def regla(ev: dict, ev_ref: dict, delta: dict, t: dict, t_ref: dict) -> dict:
    """Regla del § 25: condiciones 1 y 2 en las dos estrategias, 3 sobre el tiempo por semilla."""
    out = {"estrategias": {}}
    for b in ev_ref:
        g = {m: ev[b]["por_mes"][m]["ganancia"] - ev_ref[b]["por_mes"][m]["ganancia"] for m in ev_ref[b]["por_mes"]}
        c1 = all(g[m] >= -delta[b][m] for m in g)
        tope = ev_ref[b]["transferencia_peor_caso"] + ev_ref[b]["tau"]
        c2 = ev[b]["transferencia_peor_caso"] <= tope
        out["estrategias"][b] = {
            "1_ganancia_no_cae_mas_que_delta": {"cumple": bool(c1), "diferencia": g, "delta": delta[b]},
            "2_transferencia": {"cumple": bool(c2), "brazo": ev[b]["transferencia_peor_caso"],
                                "vigente": ev_ref[b]["transferencia_peor_caso"], "tau_vigente": ev_ref[b]["tau"],
                                "tope": tope}}
    acel = t_ref["por_semilla_s"] / t["por_semilla_s"]
    out["3_tiempo"] = {"cumple": bool(acel >= UMBRAL_TIEMPO), "aceleracion": acel, "umbral": UMBRAL_TIEMPO,
                       "brazo_s": t["por_semilla_s"], "vigente_s": t_ref["por_semilla_s"]}
    out["cumple"] = bool(out["3_tiempo"]["cumple"] and all(
        x["1_ganancia_no_cae_mas_que_delta"]["cumple"] and x["2_transferencia"]["cumple"]
        for x in out["estrategias"].values()))
    return out


def pareadas(ev: dict, ev_ref: dict) -> dict:
    """Descriptivo: semilla i del brazo contra semilla i del vigente, cada una en el corte de su catálogo."""
    out = {}
    for b in ev_ref:
        for m in ev_ref[b]["por_mes"]:
            dd = np.array(ev[b]["por_mes"][m]["por_semilla"]) - np.array(ev_ref[b]["por_mes"][m]["por_semilla"])
            out[f"{b} {m}"] = {"positivas": int((dd > 0).sum()), "media": float(dd.mean())}
    return out


def en_corte_de(P_: dict, meta: dict, fraccion: float) -> dict:
    """Ganancia del ensamble en una fracción dada (la del vigente), por mes."""
    out = {}
    for m in MESES:
        g = G.curva(P_[m].mean(axis=0), meta[m][0] == 2, meta[m][1])
        out[str(m)] = float(g[G.envios(fraccion, len(meta[m][1])) - 1])
    return out



def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos)
    ap.add_argument("--referencia", default=REFERENCIA, help="catálogo vigente (f = 1)")
    ap.add_argument("--brazos", nargs="+", default=list(BRAZOS))
    ap.add_argument("--tiempo-ref", type=Path, required=True, help="fabrica_cf01_primeros3.json de la misma sesión")
    ap.add_argument("--cortes-ref", type=Path, default=CORTES_REF,
                    help="resultados de cf01_cortes para la comprobación 2 y δ ('-' = no hay, muestra chica)")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--actualizar", action="store_true", help="sha256 y corte de cada brazo en su catálogo versionado")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    cat_ref = K.cargar(K.archivo(a.referencia))
    man = {n: json.loads((a.modelos / f"estrategias_{n}.json").read_text(encoding="utf-8"))
           for n in [a.referencia, *a.brazos]}
    for n in a.brazos:
        if man[n].get("tratamiento") != cat_ref.get("tratamiento"):
            raise SystemExit(f"{n}: otro tratamiento que {a.referencia}")
    d, rotas = CF.datos(pred, cat_ref["tratamiento"])
    meta = {m: (d[m][1], d[m][2]) for m in MESES}
    cortes_ref = None if str(a.cortes_ref) == "-" else json.loads(a.cortes_ref.read_text(encoding="utf-8"))

    ev, ens = {}, {}
    for n in man:
        ens[n] = predecir(man[n], a.modelos, d, a.hilos)
        ev[n] = {b: evaluar(P_, meta) for b, P_ in ens[n].items()}
        for b, r in ev[n].items():
            print(f"{n} {b}: corte {r['corte_recomendado']:.5f} ({r['procedimiento']}), ganancia "
                  + ", ".join(f"{m} {v['ganancia'] / 1e6:.2f} M" for m, v in r["por_mes"].items())
                  + f", transferencia {r['transferencia_peor_caso']:.4f}", flush=True)
    ev_ref = ev[a.referencia]
    if cortes_ref is not None:
        delta = deltas(cortes_ref)
        for b, v in DELTA_PROTOCOLO.items():
            for m, x in v.items():
                if round(delta[b][m] / 1e6, 2) != x:
                    raise SystemExit(f"δ {b} {m} = {delta[b][m] / 1e6:.4f} M no es el del protocolo ({x} M)")
    else:   # muestra chica: δ con el τ y el máximo del vigente recalculados
        delta = {b: {m: r["tau"] * v["max_suavizada"] for m, v in r["por_mes"].items()} for b, r in ev_ref.items()}

    t_ref = tiempo_por_semilla(json.loads(a.tiempo_ref.read_text(encoding="utf-8")))
    res = {"experimento": "m01_muestreo", "protocolo": "PLAN_PRUEBAS.md § 25", "inicio_utc": time.strftime(
        "%Y-%m-%dT%H:%M:%S", time.gmtime()), "tratamiento": cat_ref["tratamiento"],
        "mascara": {str(k): v for k, v in rotas.items()}, "meses": [str(m) for m in MESES],
        "delta": delta, "reutilizacion_f1": comprobar_referencia(d, a.modelos, man[a.referencia], cat_ref, ev_ref, cortes_ref),
        "catalogos": {}, "regla": {}}
    for n in man:
        f = (man[n]["estrategias"][0].get("muestreo_continua") or {}).get("fraccion", 1.0)
        t = t_ref if n == a.referencia else tiempo_por_semilla(
            json.loads((a.modelos / f"fabrica_{n}.json").read_text(encoding="utf-8")))
        res["catalogos"][n] = {"fraccion": f, "tiempo": t, "estrategias": {
            b: {**{k: v for k, v in r.items() if k != "_curvas"},
                "ganancia_en_corte_del_vigente": en_corte_de(ens[n][b], meta, ev_ref[b]["corte_recomendado"])}
            for b, r in ev[n].items()}}
    for n in a.brazos:
        res["regla"][n] = regla(ev[n], ev_ref, delta, res["catalogos"][n]["tiempo"], t_ref)
        res["regla"][n]["pareadas_descriptivo"] = pareadas(ev[n], ev_ref)
    cumplen = [n for n in a.brazos if res["regla"][n]["cumple"]]
    elegido = min(cumplen, key=lambda n: res["catalogos"][n]["fraccion"]) if cumplen else None
    res["decision"] = {"cumplen": cumplen, "adopta": elegido,
                       "fraccion": res["catalogos"][elegido]["fraccion"] if elegido else 1.0,
                       "exploratorio_f_0_1": ("se fabrica e informa aparte (f = 0,25 cumple)"
                                              if "cf01_m25" in cumplen else "no corresponde (f = 0,25 no cumple)")}
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for n in a.brazos:
        print(f"{n}: {'CUMPLE' if res['regla'][n]['cumple'] else 'no cumple'} "
              f"(aceleración {res['regla'][n]['3_tiempo']['aceleracion']:.2f})")
    print(f"decisión: {elegido or 'queda f = 1'}; resumen en {mostrar(a.salida)}")
    if a.actualizar:
        for n in a.brazos:
            cat = K.cargar(K.archivo(n))
            sha = {m["archivo"]: m["sha256"] for e in man[n]["estrategias"] for m in e["modelos"]}
            for e in cat["estrategias"]:
                b = brazo_de(e)
                r = ev[n][b]
                for m in e["modelos"]:
                    m["sha256"] = sha[m["archivo"]]
                e["corte"] = {"tipo": "fraccion_clientes", "fraccion": r["corte_recomendado"],
                              "redondeo": "techo(fraccion · n) (evaluacion.ganancia.envios)",
                              "procedimiento": (f"{r['procedimiento']} del ensamble de 20 (PLAN_PRUEBAS.md § 13–14 y "
                                                f"§ 25) con los modelos de {n} y las variables tratadas"),
                              "minimax": r["corte_minimax"], "mve": r["corte_mve"], "tau": r["tau"],
                              "fuente": f"resultados/m01_muestreo.json → catalogos.{n}.estrategias.{b}.corte_recomendado",
                              "elegido_con": "201908 y 201909 (desarrollo; octubre bloqueado; nada de 2020)"}
            K.archivo(n).write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"{mostrar(K.archivo(n))} actualizado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
