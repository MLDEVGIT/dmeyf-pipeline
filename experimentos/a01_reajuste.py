"""A01 — reajuste mensual contra estático en 2019 (PLAN_PRUEBAS.md § 37), sin entrenar nada: puntúa los modelos de
los pliegues de cf01 (los de R01, § 35) en meses posteriores al suyo. Solo el binario.

F_t = modelos entrenados con 201903…t; están en <modelos>/<t+2>/cf01/ (20 semillas del catálogo y 60 del pool). Para
un mes d, «reajuste» = F_{d−2} (el modelo de su pliegue) y «estático» = F_t con t < d−2. Nueve celdas (t, d), seis pares:

    d = 201907: a = F_201904 contra F_201905
    d = 201908: b = F_201904, c = F_201905 contra F_201906
    d = 201909: d = F_201904, e = F_201905, f = F_201906 (el cf01 publicado) contra F_201907

Con las 60 semillas del pool y SORTEOS sorteos (una permutación por sorteo, la misma para todas las celdas):
    estático y diagonal de tamaño 20: posiciones 1–20 y 21–40;   reajuste de tamaño s: posiciones 41…40+s y 21…20+s
    E(t, d)   = media de M_d sobre los ensambles de 20 de F_t          (M_d: pliegues.ganancia_banda)
    R_s(d)    = media de M_d sobre los ensambles de s de F_{d−2}
    D(t, d)   = R_s(d) − E(t, d)        V(t, d) = E(d−2, d) − E(t, d)        C(d) = R_s(d) − E(d−2, d)       D = V + C
    σ₁²(n; t, d) = var(M de un ensamble − M del otro) / 2
    ee(D)²    = σ₁²(20; t, d)·20/60 + σ₁²(s; d−2, d)·s/60       (para una suma: con las sumas hechas sorteo por sorteo)
    S = D(a) + D(c) + D(f)    δ₅₀, δ₈₀, δ₉₀ = (2 + z)·ee(S)/3 con z = 0, 0,8416 y 1,2816
Solo ruido de semillas. La regla y sus salvedades están en el § 37.

Orden obligatorio: primero --solo-ruido (σ₁, ee y δ; ninguna media ni diferencia), se escriben esos números en el
§ 37, y recién después la medición completa. Candados antes de leer la clase de cada mes: pliegues.comprobar_par con
los meses del manifiesto de cada carpeta, y el sha256 de cada modelo contra su manifiesto.

Uso: python -m experimentos.a01_reajuste --modelos <dir>/pliegues --puntajes <dir> --solo-ruido
     python -m experimentos.a01_reajuste --modelos <dir>/pliegues --puntajes <dir>
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np

from evaluacion import pliegues as PL
from evaluacion.particiones import mes_mas
from experimentos import cf01_cortes as CF
from experimentos import r01_pliegues as R1
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

CATALOGO = "cf01"
SALIDA = RAIZ / "resultados" / "a01_reajuste.json"
SALIDA_RUIDO = RAIZ / "resultados" / "a01_reajuste_ruido.json"
ETAPA1_R01 = RAIZ / "resultados" / "r01_pliegues_etapa1.json"
MESES = PL.VALIDACION_PAR
PARES = {"a": (201904, 201907), "b": (201904, 201908), "c": (201905, 201908),
         "d": (201904, 201909), "e": (201905, 201909), "f": (201906, 201909)}   # (t del estático, d)
PRINCIPAL = ("a", "c", "f")          # la lectura principal: los tres pares de un mes de atraso
S0 = 7                               # semillas del reajuste: las fija el tiempo (docs/tiempos.md), nunca la ganancia
TAMS = (3, 5, 7, 10, 15, 20)         # grilla declarada en el protocolo
SORTEOS = 1000
SEMILLA_SORTEO = 20261204
EFECTO_PLAUSIBLE = 5e6               # por mes
Z = {"50": 0.0, "80": 0.8416, "90": 1.2816}
MIN_SEMILLAS = 5


def reajuste_de(d: int) -> int:
    """El último mes de train del modelo del pliegue de d (el «reajuste» de d)."""
    return mes_mas(d, -2)


def celdas() -> list[tuple[int, int]]:
    """Las nueve (t, d): cada mes de A01 con el modelo de su pliegue y los de los pliegues anteriores."""
    return [(PL.train_de(x)[-1], d) for d in MESES for x in PL.CUATRO_PLIEGUES if x <= d]


def sortear(pool: dict, meta: dict, tams=TAMS, sorteos: int = SORTEOS, semilla: int = SEMILLA_SORTEO) -> dict:
    """pool[(t, d)] = matriz semillas × clientes de F_t en el mes d (las 60 del pool); meta[d] = (es_baja2, clientes).
    Devuelve M[(t, d, n)] = matriz sorteos × 2: la métrica de los dos ensambles disjuntos de tamaño n de cada sorteo.
    Tamaño 20 en todas las celdas; los demás tamaños (y el 20 «de reajuste», clave (t, d, "r20")) solo en la diagonal."""
    n = {len(p) for p in pool.values()}
    if n != {PL.POOL}:
        raise ValueError(f"cada celda necesita las {PL.POOL} semillas del pool: {sorted(n)}")
    rng = np.random.default_rng(semilla)
    M: dict = {}
    for _ in range(sorteos):
        orden = rng.permutation(PL.POOL)
        for (t, d), P_ in pool.items():
            def m(pos):
                return PL.ganancia_banda(P_[pos].mean(axis=0), *meta[d])
            M.setdefault((t, d, PL.TAM), []).append((m(orden[:PL.TAM]), m(orden[PL.TAM:2 * PL.TAM])))
            if t == reajuste_de(d):
                for s in tams:
                    M.setdefault((t, d, clave_r(s)), []).append((m(orden[40:40 + s]), m(orden[20:20 + s])))
    return {k: np.array(v) for k, v in M.items()}


def clave_r(s: int):
    """Clave de los ensambles «de reajuste» de tamaño s en la diagonal (el 20 de reajuste no es el 20 estático)."""
    return "r20" if s == PL.TAM else s


def dif(M: dict, t: int, d: int, n) -> np.ndarray:
    return M[(t, d, n)][:, 0] - M[(t, d, n)][:, 1]


def var_media(difs: list[np.ndarray], n: int) -> float:
    """Varianza de la media sobre todos los ensambles de n sacados de 60: σ₁²·n/60, con σ₁² = var(suma de las
    diferencias, sorteo por sorteo)/2."""
    return float(np.sum(difs, axis=0).var(ddof=1)) / 2 * n / PL.POOL


def ruido(M: dict, s: int) -> dict:
    """ee de cada par, de S, de V y de C para un reajuste de s semillas, y el efecto detectable. Sin ninguna media."""
    def ee_d(pares):   # reajuste de s contra estático de 20
        return math.sqrt(var_media([dif(M, *PARES[p], PL.TAM) for p in pares], PL.TAM)
                         + var_media([dif(M, reajuste_de(PARES[p][1]), PARES[p][1], clave_r(s)) for p in pares], s))

    def ee_v(pares):   # diagonal de 20 contra estático de 20
        return math.sqrt(var_media([dif(M, *PARES[p], PL.TAM) for p in pares], PL.TAM)
                         + var_media([dif(M, reajuste_de(PARES[p][1]), PARES[p][1], PL.TAM) for p in pares], PL.TAM))

    ee_s = ee_d(PRINCIPAL)
    return {"s": s,
            "sigma1": {f"{t}->{d} n={n}": math.sqrt(float(dif(M, t, d, n).var(ddof=1)) / 2) for t, d, n in M
                       if n in (PL.TAM, clave_r(s))},
            "ee_D": {p: ee_d([p]) for p in PARES}, "ee_S": ee_s,
            "ee_V": {p: ee_v([p]) for p in PARES}, "ee_V_S": ee_v(PRINCIPAL),
            "ee_C": {str(d): math.sqrt(var_media([dif(M, reajuste_de(d), d, clave_r(s))], s)
                                       + var_media([dif(M, reajuste_de(d), d, PL.TAM)], PL.TAM)) for d in MESES},
            "efecto_detectable_por_mes": {f"delta_{k}": (PL.K + z) * ee_s / len(PRINCIPAL) for k, z in Z.items()},
            "efecto_detectable_par_f_80": (PL.K + Z["80"]) * ee_d(["f"]),
            "con_potencia": bool((PL.K + Z["80"]) * ee_s / len(PRINCIPAL) <= EFECTO_PLAUSIBLE)}


def con_ee(x: float, ee: float) -> dict:
    return {"estimacion": x, "ee": ee, "intervalo": [x - PL.K * ee, x + PL.K * ee]}


def medir(M: dict, s: int, r: dict) -> dict:
    """E, R_s, D, V, C y S para un reajuste de s semillas, cada uno con su ± K·ee (r = ruido(M, s)), y los dos
    veredictos del protocolo."""
    E = {(t, d): float(M[(t, d, PL.TAM)].mean()) for t, d in celdas()}
    R_ = {d: float(M[(reajuste_de(d), d, clave_r(s))].mean()) for d in MESES}
    D = {p: R_[d] - E[(t, d)] for p, (t, d) in PARES.items()}
    V = {p: E[(reajuste_de(d), d)] - E[(t, d)] for p, (t, d) in PARES.items()}
    C = {d: R_[d] - E[(reajuste_de(d), d)] for d in MESES}
    S, V_S = sum(D[p] for p in PRINCIPAL), sum(V[p] for p in PRINCIPAL)
    pierden = [p for p in PARES if D[p] < -PL.K * r["ee_D"][p]]
    alternativa = bool(s >= MIN_SEMILLAS and V_S > -PL.K * r["ee_V_S"])
    evidencia = bool(r["con_potencia"] and S > PL.K * r["ee_S"] and D["f"] > 0 and not pierden)
    return {"s": s, "E": {f"{t}->{d}": v for (t, d), v in E.items()}, "R_s": {str(d): v for d, v in R_.items()},
            "D": {p: con_ee(D[p], r["ee_D"][p]) for p in PARES},
            "V": {p: con_ee(V[p], r["ee_V"][p]) for p in PARES},
            "C": {str(d): con_ee(C[d], r["ee_C"][str(d)]) for d in MESES},
            "S": con_ee(S, r["ee_S"]), "V_S": con_ee(V_S, r["ee_V_S"]),
            "pares_por_atraso": {str(k): [p for p, (t, d) in PARES.items() if d - t - 2 == k] for k in (1, 2, 3)},
            "veredictos": {
                "entra_como_alternativa": {
                    "valor": alternativa, "s_al_menos_5": s >= MIN_SEMILLAS,
                    "V_S_mayor_que_menos_k_ee": bool(V_S > -PL.K * r["ee_V_S"]),
                    "falta": "el tiempo: el mes más largo medido en la VM termina antes de 900 s (tarea 8.2)"},
                "evidencia_para_recomendada": {
                    "valor": evidencia, "con_potencia": r["con_potencia"],
                    "S_mayor_que_k_ee": bool(S > PL.K * r["ee_S"]), "D_f_positivo": bool(D["f"] > 0),
                    "pares_que_pierden_mas_que_k_ee": pierden,
                    "nota": "no promueve nada en este cambio; sin potencia, el resultado es descriptivo"}}}


def replica(cat: dict, meta: dict, s: int) -> dict:
    """Descriptivo: lo que haría la corrida. cat[(t, d)] = las 20 semillas del catálogo de F_t en d; estático = las
    20, reajuste = las primeras s."""
    def m(t, d, n):
        return PL.ganancia_banda(cat[(t, d)][:n].mean(axis=0), *meta[d])
    D = {p: m(reajuste_de(d), d, s) - m(t, d, PL.TAM) for p, (t, d) in PARES.items()}
    return {"s": s, "D": D, "S": sum(D[p] for p in PRINCIPAL),
            "nota": "una sola realización con las semillas del catálogo: sin error propio, no entra en la regla"}


def control_diagonal(pool: dict, meta: dict, M: dict) -> dict:
    """La diagonal reproduce R01: con el sorteo de R01, la referencia y el σ_d de r01_pliegues_etapa1.json; con el de
    A01, E de la diagonal a menos de un ee de esa referencia."""
    if not ETAPA1_R01.exists():
        return {"ok": False, "motivo": f"falta {mostrar(ETAPA1_R01)}"}
    r01 = json.loads(ETAPA1_R01.read_text(encoding="utf-8"))["nulo"]
    nulo = PL.ruido_nulo({d: pool[(reajuste_de(d), d)] for d in MESES}, {d: meta[d] for d in MESES})
    out = {"por_mes": {}}
    for d in MESES:
        ref, sig = r01["referencia"][str(d)], r01["sigma"][str(d)]
        e = float(M[(reajuste_de(d), d, PL.TAM)].mean())
        ee = math.sqrt(var_media([dif(M, reajuste_de(d), d, PL.TAM)], PL.TAM))   # el ee de E de esa celda
        out["por_mes"][str(d)] = {
            "referencia": [nulo["referencia"][d], ref], "sigma": [nulo["sigma"][d], sig], "E_a01": e, "ee_E": ee,
            "ok": bool(math.isclose(nulo["referencia"][d], ref, rel_tol=1e-9)
                       and math.isclose(nulo["sigma"][d], sig, rel_tol=1e-9) and abs(e - ref) < ee)}
    out["ok"] = all(x["ok"] for x in out["por_mes"].values())
    return out


def puntuar(modelos: Path, pred: list[str], hilos: int, puntajes: Path | None) -> tuple[dict, dict, dict, dict]:
    """(pool, cat, meta, info): los puntajes de las nueve celdas (las 60 semillas del pool y las 20 del catálogo),
    la clase y los clientes de cada mes. Primero los candados de todas las celdas (meses del manifiesto y sha256 de
    cada modelo), después los datos. Con `puntajes`, cada celda se guarda y se vuelve a usar si los sha256 de sus
    modelos son los mismos (la medición reusa lo que puntuó --solo-ruido)."""
    mans = {}
    for t, d in celdas():   # candado: antes de leer ninguna clase
        carpeta = modelos / str(mes_mas(t, 2)) / CATALOGO
        man = json.loads((carpeta / f"estrategias_{CATALOGO}.json").read_text(encoding="utf-8"))
        train = PL.comprobar_par((man.get("fabrica") or {}).get("meses"), d)
        if train[-1] != t:
            raise SystemExit(f"{carpeta}: train {train}, y la celda pide 201903…{t}")
        mods = R1.verificar_modelos(CATALOGO, carpeta, man, d)
        if len(mods) != PL.TAM + PL.POOL:
            raise SystemExit(f"{carpeta}: {len(mods)} modelos; tienen que ser {PL.TAM} + {PL.POOL} del pool")
        mans[(t, d)] = (carpeta, man, mods)
    pool, cat, meta, info = {}, {}, {}, {"celdas": {}, "meses": {}}
    for d in MESES:
        man = mans[(reajuste_de(d), d)][1]
        datos, _ = CF.datos(pred, man.get("tratamiento", "ninguno"), man.get("limpieza"), man.get("relleno"),
                            meses=(d,))
        X, clase, cli = datos[d]
        meta[d] = (clase == 2, cli)
        info["meses"][str(d)] = {"clientes": int(len(cli)), "baja2": int((clase == 2).sum())}
        for t, d2 in celdas():
            if d2 != d:
                continue
            carpeta, _, mods = mans[(t, d)]
            huellas = [m["sha256"] for m in mods]
            guardado = puntajes / f"{t}_{d}.npz" if puntajes else None
            P_ = None
            if guardado and guardado.exists():
                z = np.load(guardado)
                if z["huellas"].tolist() == huellas and z["P"].shape == (len(mods), len(cli)):
                    P_ = z["P"]
            if P_ is None:
                P_ = np.vstack([lgb.Booster(model_file=str(carpeta / m["archivo"])).predict(X, num_threads=hilos)
                                for m in mods])
                if guardado:
                    puntajes.mkdir(parents=True, exist_ok=True)
                    np.savez(guardado, P=P_, huellas=np.array(huellas))
            cat[(t, d)], pool[(t, d)] = P_[:PL.TAM], P_[PL.TAM:]
            info["celdas"][f"{t}->{d}"] = {"train": [201903, t], "carpeta": f"{mes_mas(t, 2)}/{CATALOGO}",
                                           "semillas": [m["semilla"] for m in mods]}
            print(f"{d}: F_{t} puntuado ({len(mods)} modelos)", flush=True)
    return pool, cat, meta, info


def semillas_del_protocolo(info: dict) -> bool:
    esperadas = [*range(PL.SEMILLAS_BRAZO[0], PL.SEMILLAS_BRAZO[1] + 1),
                 *range(PL.SEMILLAS_POOL[0], PL.SEMILLAS_POOL[1] + 1)]
    return all(c["semillas"] == esperadas for c in info["celdas"].values())


def resultado(pool: dict, cat: dict, meta: dict, solo_ruido: bool, sorteos: int = SORTEOS) -> dict:
    """El bloque de números: siempre el ruido (para S0 y la grilla); las medias y diferencias solo sin `solo_ruido`."""
    M = sortear(pool, meta, sorteos=sorteos)
    tams = sorted({S0, *TAMS})
    out = {"s0": S0, "ruido": {str(s): ruido(M, s) for s in tams}}
    r0 = out["ruido"][str(S0)]
    out["lectura_del_ruido"] = {
        "ee_S": r0["ee_S"], **r0["efecto_detectable_por_mes"], "efecto_plausible_por_mes": EFECTO_PLAUSIBLE,
        "con_potencia": r0["con_potencia"],
        "que_mide": "solo el ruido de las semillas; tres meses de validación que comparten modelos, no independientes"}
    if solo_ruido:
        return out
    out["medicion"] = {str(s): medir(M, s, out["ruido"][str(s)]) for s in tams}
    out["replica_con_las_semillas_del_catalogo"] = replica(cat, meta, S0)
    out["control_diagonal"] = control_diagonal(pool, meta, M)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues", help="carpeta con <mes>/cf01/ por pliegue")
    ap.add_argument("--puntajes", type=Path, help="carpeta donde guardar y reusar los puntajes de cada celda")
    ap.add_argument("--solo-ruido", action="store_true", help="σ₁, ee y efecto detectable; ninguna media ni diferencia")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path)
    ap.add_argument("--sin-controles", action="store_true", help="datos de prueba: sin las semillas ni la diagonal de R01")
    ap.add_argument("--sorteos", type=int, default=SORTEOS, help="solo para pruebas; el protocolo son 1.000")
    a = ap.parse_args(argv)
    if a.sorteos != SORTEOS and not a.sin_controles:
        ap.error("--sorteos distinto del protocolo solo con --sin-controles (datos de prueba)")
    t0 = time.perf_counter()
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    pool, cat, meta, info = puntuar(a.modelos, pred, a.hilos, a.puntajes)
    if not a.sin_controles and not semillas_del_protocolo(info):
        raise SystemExit("las semillas de los pliegues no son las del protocolo (20 del catálogo y 60 del pool)")
    res = {"experimento": "a01_reajuste", "protocolo": "PLAN_PRUEBAS.md § 37", "solo_ruido": a.solo_ruido,
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
           "banda": list(PL.BANDA), "k": PL.K, "sorteos": a.sorteos, "semilla_sorteo": SEMILLA_SORTEO,
           "tamanos": sorted({S0, *TAMS}), "pares": {p: {"estatico": t, "reajuste": reajuste_de(d), "mes": d}
                                                     for p, (t, d) in PARES.items()},
           "principal": list(PRINCIPAL), **info, **resultado(pool, cat, meta, a.solo_ruido, a.sorteos)}
    if not a.solo_ruido and not a.sin_controles and not res["control_diagonal"]["ok"]:
        raise SystemExit(f"la diagonal no reproduce la referencia de R01: {json.dumps(res['control_diagonal'])}")
    res["segundos"] = round(time.perf_counter() - t0, 1)
    salida = a.salida or (SALIDA_RUIDO if a.solo_ruido else SALIDA)
    salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    lr = res["lectura_del_ruido"]
    print(f"s₀ = {S0}: ee(S) = {lr['ee_S'] / 1e6:.2f} M; efecto detectable por mes: δ₅₀ {lr['delta_50'] / 1e6:.2f}, "
          f"δ₈₀ {lr['delta_80'] / 1e6:.2f}, δ₉₀ {lr['delta_90'] / 1e6:.2f} M; "
          f"{'con' if lr['con_potencia'] else 'SIN'} potencia para {EFECTO_PLAUSIBLE / 1e6:g} M")
    if not a.solo_ruido:
        m = res["medicion"][str(S0)]
        v = m["veredictos"]
        print(f"S = {m['S']['estimacion'] / 1e6:+.2f} M ± {PL.K * m['S']['ee'] / 1e6:.2f}; V_S = "
              f"{m['V_S']['estimacion'] / 1e6:+.2f} M ± {PL.K * m['V_S']['ee'] / 1e6:.2f}; alternativa: "
              f"{v['entra_como_alternativa']['valor']}; evidencia para recomendada: "
              f"{v['evidencia_para_recomendada']['valor']}")
    print(f"resumen en {mostrar(salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
