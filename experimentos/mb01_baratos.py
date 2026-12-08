"""MB01 — modelos más baratos (docs/PLAN_PRUEBAS.md § 49, cambio modelos-mas-baratos). Solo 2019, sin fabricar nada.

Pregunta: a igual tiempo de la corrida, ¿un ensamble de N′ modelos de cf01_m25_c10 (la receta de cf01_m25 con el 10 %
de CONTINUA y peso 10) no le pierde al reentrenamiento vigente de cf01_m25 con N = 8? N′ lo fijó el tiempo (paso 1,
resultados/mb01_tiempo_c10.json); acá se puntúan los pools de los cinco pliegues (validación 201906–201910, train
201903…d−2, evaluacion/pliegues.py).

Sorteos (§ 49, puntos 4 y 9): SORTEOS permutaciones de las 60 posiciones con SEMILLA, una por sorteo y la misma en los
cinco pliegues (la de RE01: el lado de M25 es el de resultados/re01_rodante_n8.json):
    nuevo(N′)  orden[:N′]  del pool de cf01_m25_c10 (sus 60 semillas, 20261244–20261303)
    M25(8)     orden[:8]   del pool de 60 de cf01_m25 (20261144–20261203; las 20 del catálogo no entran)
    nula(8)    orden[8:16] del mismo pool de M25 (disjunta de M25(8))
Métrica: pliegues.ganancia_banda del promedio de probabilidades (la de la banda, § 47).

Modo `nulo` (solo los pools de cf01_m25; no abre ninguna carpeta de cf01_m25_c10): σ_d = desvío sobre los sorteos de
M_d(M25(8)) − M_d(nula(8)), σ_S5 = desvío de su suma en los cinco pliegues, R_d(8) = media de M_d(M25(8)); la guía del
punto 15 recalculada con ese σ_S5; los controles m25_igual_a_re01_n8 y fila0_igual. Escribe resultados/mb01_nulo.json,
que se commitea ANTES de puntuar ningún modelo de cf01_m25_c10.

Modo `evaluar` (se niega sin resultados/mb01_nulo.json y resultados/mb01_tiempo_c10.json commiteados): por sorteo y
pliegue, Δ_d = M_d(nuevo(N′)) − M_d(M25(8)); Δ̄_d es su media sobre los sorteos y S̄5 = Σ_d Δ̄_d. Regla (punto 11): se
adopta solo si
    1. S̄5 ≥ 0;   2. ningún pliegue veta: Δ̄_d ≥ −2·σ_d en los cinco;   3. pasa el control del corte (C1 y C2).
Control del corte (punto 13), con el ensamble de las 60 semillas de cada pool y la curva suavizada (ventana 501):
    C1  T = el peor de los 20 pares (e, m), e ≠ m: la fracción minimax de la curva de e (grilla de E01) aplicada en m,
        arrepentimiento 1 − G̃_m(⌈f·n_m⌉) / máx G̃_m.  Pasa si T(cf01_m25_c10) ≤ T(cf01_m25) + τ
    C2  a_d = 1 − G̃_d(⌈0,02325·n_d⌉) / máx G̃_d (el corte heredado).  Pasa si media(a_d) de c10 ≤ la de M25 + τ
    τ = 0,008582 (el τ del binario de cf01, § 13 y § 25).
Además, los descriptivos del punto 14 (no entran en la regla) y los controles del punto 12 (si uno falla, termina con
error). Escribe resultados/mb01_baratos.json.

Modo `n-prima`: imprime N′ de resultados/mb01_tiempo_c10.json; sale con error si no está commiteado, si N′ ≤ 8 (el
cambio termina sin fabricar ningún pool) o si el control de la sesión no da: resultados/mb01_tiempo_m25.json
commiteado, con N = 8 y medido en la misma sesión (misma carpeta, T_antes, T_después e hilos; § 49, punto 7). Lo usa
scripts/mb01_vm.sh antes de fabricar.

Uso: python -m experimentos.mb01_baratos nulo --modelos <dir>/pliegues [--hilos 8]
     python -m experimentos.mb01_baratos evaluar --modelos <dir>/pliegues [--hilos 8]
     python -m experimentos.mb01_baratos n-prima
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np

from evaluacion import ganancia as G
from evaluacion import pliegues as PL
from experimentos import ce01_estabilidad_corte as CE
from experimentos import r01_pliegues as R
from experimentos import re01_rodante as RE
from experimentos.e01_binario_vs_multiclase import FRACCIONES
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

REFERENCIA = "cf01_m25"
NUEVO = "cf01_m25_c10"
SEMILLAS_NUEVO = (20261244, 20261303)   # primera y última: las 60 de cf01_m25_c10, que nada usó (§ 49, punto 3)
N_M25 = 8                               # el ensamble que hoy produce la salida (TR01 (a), § 48)
SORTEOS = 1000
SEMILLA = 20261207                      # la de RE01: M25(8) y nula(8) son las de re01_rodante_n8.json
CORTE = 0.02325                         # el del binario de cf01_m25, heredado (§ 49, punto 13)
TAU = 0.008582                          # el τ del binario de cf01 (§ 13 y § 25): el margen de C1 y C2
VENTANA = G.VENTANA_SUAVIZADO           # 501
N_DESCRIPTIVO = 20                      # nuevo(20) − R_d(20), con la regla de mejora (punto 14)
EFECTOS_GUIA = (0.9e6, 0.0, -0.5e6, -1e6)   # efecto verdadero por mes de la guía del punto 15
RESULTADOS = RAIZ / "resultados"
NULO = "mb01_nulo.json"
TIEMPO_C10 = "mb01_tiempo_c10.json"
TIEMPO_M25 = "mb01_tiempo_m25.json"
MISMA_SESION = ("carpeta", "antes_s", "despues_s", "hilos")   # lo que comparten las dos mediciones de la sesión
CLAVES_RECETA = ("objetivo", "params", "rondas", "muestreo_continua", "variables")   # la receta del binario
SALIDA = "mb01_baratos.json"
RE01_N8 = "re01_rodante_n8.json"
TM01_E1 = "tm01_etapa1.json"


def texto(m: dict) -> dict:
    """Las claves de pliegue como texto, para el JSON."""
    return {str(d): v for d, v in m.items()}


# ---------------------------------------------------------------- sorteos, ruido y regla (sin leer archivos)
def sortear(pools: dict, meta: dict, brazos: dict, sorteos: int | None = None, semilla: int = SEMILLA) -> dict:
    """pools[nombre][d] = matriz 60 × clientes; meta[d] = (es_baja2, clientes); brazos[clave] = (nombre del pool,
    desde, hasta): las posiciones orden[desde:hasta] de cada permutación. Una permutación por sorteo, la misma en
    todos los pliegues y para todos los brazos (como re01_rodante.medir). Devuelve {clave: {d: M_d por sorteo}}."""
    tam = {len(p) for x in pools.values() for p in x.values()}
    if tam != {PL.POOL}:
        raise ValueError(f"cada pool tiene que tener {PL.POOL} semillas en cada pliegue: {sorted(tam)}")
    rng = np.random.default_rng(semilla)
    out = {b: {d: [] for d in meta} for b in brazos}
    for _ in range(SORTEOS if sorteos is None else sorteos):
        orden = rng.permutation(PL.POOL)
        for d in meta:
            for b, (nombre, i, j) in brazos.items():
                out[b][d].append(PL.ganancia_banda(pools[nombre][d][orden[i:j]].mean(axis=0), *meta[d]))
    return {b: {d: np.array(v) for d, v in x.items()} for b, x in out.items()}


def nulo_de(s: dict) -> dict:
    """σ_d, σ_S5 y R_d(8) de los sorteos de M25(8) y nula(8) (§ 49, punto 10)."""
    dif = {d: s["m25"][d] - s["nula"][d] for d in s["m25"]}
    return {"n": N_M25, "R_d": {d: float(s["m25"][d].mean()) for d in dif},
            "sigma": {d: float(x.std(ddof=1)) for d, x in dif.items()},
            "sigma_S5": float(sum(dif.values()).std(ddof=1))}


BRAZOS_NULO = {"m25": (REFERENCIA, 0, N_M25), "nula": (REFERENCIA, N_M25, 2 * N_M25)}


def medir_nulo(pool_m25: dict, meta: dict, sorteos: int | None = None) -> dict:
    """Modo `nulo`: solo el pool de M25."""
    return nulo_de(sortear({REFERENCIA: pool_m25}, meta, BRAZOS_NULO, sorteos))


def guia(sigma_s5: float, pliegues: int = len(PL.VALIDACION)) -> dict:
    """§ 49, punto 15: desvío de S̄5 ≈ σ_S5(8)·√(8/60) y P(S̄5 ≥ 0) ≈ Φ(5·δ / desvío) para cada efecto δ por mes."""
    desvio = sigma_s5 * math.sqrt(N_M25 / PL.POOL)
    phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))  # noqa: E731
    return {"desvio_de_S5": desvio, "factor": math.sqrt(N_M25 / PL.POOL),
            "p_adoptar_si_el_efecto_por_mes_es": {f"{e / 1e6:+.1f} M": phi(pliegues * e / desvio)
                                                  for e in EFECTOS_GUIA},
            "supuestos": "varianza del ensamble como 1/N y un modelo de f = 0,10 varía como uno de f = 0,25"}


def medir(pool_m25: dict, pool_c10: dict, meta: dict, n_prima: int, sorteos: int | None = None) -> dict:
    """Modo `evaluar`: los dos pools con las mismas permutaciones. Devuelve el nulo (recalculado) y, por pliegue, Δ̄_d
    y los descriptivos de igual cantidad de modelos y de 20 semillas."""
    if not N_M25 < n_prima <= PL.POOL:
        raise ValueError(f"N′ = {n_prima}: tiene que ser mayor que {N_M25} y caber en el pool de {PL.POOL}")
    brazos = {**BRAZOS_NULO, "nuevo": (NUEVO, 0, n_prima), "nuevo_8": (NUEVO, 0, N_M25),
              "nuevo_20": (NUEVO, 0, N_DESCRIPTIVO)}
    s = sortear({REFERENCIA: pool_m25, NUEVO: pool_c10}, meta, brazos, sorteos)
    nulo = nulo_de(s)
    delta = {d: s["nuevo"][d] - s["m25"][d] for d in meta}
    s5 = sum(delta.values())
    por_pliegue = {d: {"delta": float(delta[d].mean()), "sigma": nulo["sigma"][d],
                       "desvio_de_delta": float(delta[d].std(ddof=1)), "nuevo_n_prima": float(s["nuevo"][d].mean()),
                       "M25_8": nulo["R_d"][d], "nuevo_8_menos_M25_8": float((s["nuevo_8"][d] - s["m25"][d]).mean())}
                   for d in meta}
    return {"n_prima": n_prima, "nulo": nulo, "por_pliegue": por_pliegue,
            "S5": sum(x["delta"] for x in por_pliegue.values()),
            "proporcion_S5_mayor_o_igual_a_0": float((s5 >= 0).mean()),
            "nuevo_20": {d: float(s["nuevo_20"][d].mean()) for d in meta}}


def regla(med: dict, corte: dict, k: float = PL.K) -> dict:
    """§ 49, punto 11: se adopta solo si S̄5 ≥ 0, ningún Δ̄_d < −k·σ_d y pasa el control del corte."""
    s5, sigma_s5 = med["S5"], med["nulo"]["sigma_S5"]
    vetan = [d for d, x in med["por_pliegue"].items() if x["delta"] < -k * x["sigma"]]
    falla = ([] if s5 >= 0 else ["1_S5_negativa"]) + ([f"2_veta_{d}" for d in vetan])
    falla += [c for c in ("C1", "C2") if not corte[c]["pasa"]]
    return {"1_S5_mayor_o_igual_a_0": bool(s5 >= 0), "2_ningun_pliegue_veta": not vetan, "pliegues_que_vetan": vetan,
            "3_control_del_corte": bool(corte["pasa"]), "intervalo_S5": [s5 - k * sigma_s5, s5 + k * sigma_s5],
            "k": k, "falla": falla, "se_adopta": not falla}


# ---------------------------------------------------------------- control del corte (punto 13) y el MVE descriptivo
def curva_suave(P_: np.ndarray, meta_d: tuple) -> np.ndarray:
    """G̃: la curva del ensamble (promedio de las semillas de P_) suavizada con VENTANA."""
    return G.suavizar(G.curva(P_.mean(axis=0), *meta_d), VENTANA)


def corte_de(pool: dict, meta: dict) -> dict:
    """C1 (transferencia, peor de los pares) y C2 (arrepentimiento medio en CORTE) de un pool de 60 semillas."""
    gs = {d: curva_suave(pool[d], meta[d]) for d in meta}
    n = {d: len(meta[d][1]) for d in meta}
    minimax = {e: G.corte_minimax({e: gs[e]}, {e: n[e]}, FRACCIONES)[0] for e in gs}
    pares = {f"{e}->{m}": {"fraccion": minimax[e],
                           "arrepentimiento": float(G.arrepentimiento({m: gs[m]}, {m: n[m]}, [minimax[e]])[m][0])}
             for e in gs for m in gs if e != m}
    a = {d: float(G.arrepentimiento({d: gs[d]}, {d: n[d]}, [CORTE])[d][0]) for d in gs}
    return {"T": max(p["arrepentimiento"] for p in pares.values()), "pares": pares, "fraccion_minimax": texto(minimax),
            "media_a_d": float(np.mean(list(a.values()))), "a_d": texto(a)}


def control_del_corte(pool_m25: dict, pool_c10: dict, meta: dict, tau: float = TAU) -> dict:
    """C1: T(c10) ≤ T(M25) + τ.  C2: media de a_d de c10 ≤ la de M25 + τ.  Pasa si pasan las dos."""
    m, c = corte_de(pool_m25, meta), corte_de(pool_c10, meta)
    c1 = {"pasa": bool(c["T"] <= m["T"] + tau), REFERENCIA: m["T"], NUEVO: c["T"], "tope": m["T"] + tau}
    c2 = {"pasa": bool(c["media_a_d"] <= m["media_a_d"] + tau), REFERENCIA: m["media_a_d"], NUEVO: c["media_a_d"],
          "tope": m["media_a_d"] + tau}
    return {"tau": tau, "corte": CORTE, "ventana": VENTANA, "semillas": PL.POOL, "C1": c1, "C2": c2,
            "pasa": c1["pasa"] and c2["pasa"], "detalle": {REFERENCIA: m, NUEVO: c}}


def corte_mve(P_: np.ndarray, meta_d: tuple) -> dict:
    """Descriptivo (punto 14): minimax, τ entre semillas y MVE de un pool en un pliegue (el procedimiento del § 13–14
    con un solo mes: experimentos/ce01_estabilidad_corte)."""
    gs = curva_suave(P_, meta_d)
    p = G.arrepentimiento({0: gs}, {0: len(gs)}, FRACCIONES)[0]
    f_mm = CE.elegir(p, 0.0)
    tau = CE.tau_ruido({0: {"gs": gs, "gs_sem": [curva_suave(x[None], meta_d) for x in P_], "n": len(gs)}}, f_mm)
    return {"minimax": f_mm, "tau": tau, "mve": CE.elegir(p, tau)}


# ---------------------------------------------------------------- lo escrito antes y los controles del punto 12
def comprometido(archivo: Path) -> bool:
    """¿El archivo existe, está en git y no cambió desde el último commit?"""
    if not archivo.exists():
        return False
    git = lambda *a: subprocess.run(["git", *a, "--", archivo.name], cwd=archivo.parent,  # noqa: E731
                                    capture_output=True).returncode == 0
    return git("ls-files", "--error-unmatch") and git("diff", "--quiet", "HEAD")


def control_m25(resultados: Path, t: dict) -> None:
    """§ 49, punto 7: el N de M25 de la sesión tiene que ser 8. resultados/mb01_tiempo_m25.json commiteado, medido
    sin --fraccion y en la misma sesión que el de f = 0,10 `t` (MISMA_SESION iguales). Si no, termina con error."""
    archivo = resultados / TIEMPO_M25
    if not comprometido(archivo):
        raise SystemExit(f"falta {mostrar(archivo)} commiteado: el N de M25 de la sesión es el control de N′ "
                         "(§ 49, punto 7)")
    m = json.loads(archivo.read_text(encoding="utf-8"))
    if "receta_medida" in m:
        raise SystemExit(f"{mostrar(archivo)} se midió con --fraccion: no es la receta de M25")
    distintas = [k for k in MISMA_SESION if m.get(k) != t.get(k)]
    if distintas:
        raise SystemExit(f"{mostrar(archivo)} y {TIEMPO_C10} no son de la misma sesión (distintos {distintas})")
    if m.get("N") != N_M25:
        raise SystemExit(f"el N de M25 de la sesión es {m.get('N')}, no {N_M25}: se para y se informa a Agustina "
                         "antes del paso 2 (§ 49, punto 7)")


def leer_n_prima(resultados: Path) -> int:
    """N′ de resultados/mb01_tiempo_c10.json commiteado (control n_prima_escrito). Termina con error si falta, si no
    es el de f = 0,10, si el control de M25 de la sesión no da (control_m25) o si N′ ≤ 8: entonces el cambio termina
    sin fabricar ni puntuar ningún pool (§ 49, punto 7)."""
    archivo = resultados / TIEMPO_C10
    if not comprometido(archivo):
        raise SystemExit(f"falta {mostrar(archivo)} commiteado: N′ se escribe y se commitea antes de puntuar ningún "
                         "pliegue (§ 49, punto 7)")
    t = json.loads(archivo.read_text(encoding="utf-8"))
    fraccion = ((t.get("receta_medida") or {}).get("muestreo_continua") or {}).get("fraccion")   # tr01_tiempo --fraccion
    if fraccion is None or abs(float(fraccion) - 0.1) > 1e-9:
        raise SystemExit(f"{mostrar(archivo)} midió f = {fraccion}, no la receta nueva (f = 0,10)")
    control_m25(resultados, t)
    n = int(t["N"])
    if n <= N_M25:
        raise SystemExit(f"N′ = {n} ≤ {N_M25}: la receta no deja entrar más modelos; «no se adopta» y el cambio "
                         "termina sin fabricar ni puntuar ningún pool (§ 49, punto 7)")
    if n > PL.POOL:
        raise SystemExit(f"N′ = {n}: no entra en el pool de {PL.POOL}")
    return n


def m25_igual_a_re01_n8(nulo: dict, resultados: Path) -> dict:
    """R_d(8) y σ_d de 201908–201910 iguales a los de resultados/re01_rodante_n8.json (mismos pools, mismo sorteo)."""
    re = json.loads((resultados / RE01_N8).read_text(encoding="utf-8"))
    mismo = re["n"] == N_M25 and re["semilla"] == SEMILLA and re["sorteos"] == SORTEOS
    pares = [(nulo[k][d], re["por_mes"][str(d)][c]) for d in RE.MESES for k, c in (("R_d", "R_d"), ("sigma", "sigma"))]
    return {"archivo": RE01_N8, "pliegues": list(RE.MESES), "ok": bool(mismo and all(R.casi_igual(x, y) for x, y in pares))}


def fila0_igual(fila0: dict, resultados: Path) -> dict:
    """La métrica de las 20 semillas del catálogo de cf01_m25 en cada pliegue, igual a la de tm01_etapa1.json."""
    tm = json.loads((resultados / TM01_E1).read_text(encoding="utf-8"))["filas_0"]["fila_0"]["metrica"]
    return {"archivo": TM01_E1, "ok": all(R.casi_igual(fila0[d], tm[str(d)]) for d in PL.VALIDACION)}


def nulo_escrito(nulo: dict, resultados: Path) -> dict:
    """σ_d, σ_S5 y R_d(8) recalculados al evaluar, iguales a los de resultados/mb01_nulo.json commiteado."""
    e = json.loads((resultados / NULO).read_text(encoding="utf-8"))["nulo"]
    pares = [(nulo["sigma_S5"], e["sigma_S5"])] + [(nulo[k][d], e[k][str(d)]) for k in ("sigma", "R_d")
                                                   for d in PL.VALIDACION]
    return {"archivo": NULO, "ok": all(R.casi_igual(x, y) for x, y in pares)}


def leer(nombre: str, modelos: Path, d: int, cache: dict, hilos: int) -> tuple:
    """(matriz, (es_baja2, clientes), manifiesto) de un catálogo en el pliegue d: sha256 de cada modelo contra el
    manifiesto y candado de la ventana (r01_pliegues.puntajes), y el train del pliegue."""
    P_, b2, cli, man = R.puntajes(nombre, modelos / str(d) / nombre, d, cache, hilos)
    if tuple(man["fabrica"]["meses"]) != PL.train_de(d):
        raise SystemExit(f"{d}/{nombre}: entrenado con {man['fabrica']['meses']}, no con el train del pliegue")
    return P_, (b2, cli), man


def leer_m25(modelos: Path, hilos: int, caches: dict) -> tuple:
    """Los pools de 60 de cf01_m25 en los cinco pliegues, la métrica de sus 20 del catálogo (fila 0) y la clase."""
    pool, fila0, meta, pliegues = {}, {}, {}, {}
    protocolo = R.de(PL.SEMILLAS_BRAZO) + R.de(PL.SEMILLAS_POOL)
    for d in PL.VALIDACION:
        P_, meta[d], man = leer(REFERENCIA, modelos, d, caches.setdefault(d, {}), hilos)
        if R.semillas(man) != protocolo:
            raise SystemExit(f"{d}/{REFERENCIA}: las semillas no son las del protocolo (semillas_del_protocolo)")
        pool[d], fila0[d] = P_[PL.TAM:], PL.ganancia_banda(P_[:PL.TAM].mean(axis=0), *meta[d])
        pliegues[str(d)] = {"train": list(PL.train_de(d)), "clientes": int(len(meta[d][1])),
                            "baja2": int(meta[d][0].sum())}
        print(f"{d}: {REFERENCIA}, {len(P_)} modelos", flush=True)
    return pool, fila0, meta, pliegues


def receta(e: dict) -> dict:
    """Lo que define cómo se entrenó el binario (sin `modelos`): CLAVES_RECETA."""
    return {k: e.get(k) for k in CLAVES_RECETA}


def leer_c10(modelos: Path, hilos: int, caches: dict, meta: dict) -> tuple:
    """Los pools de cf01_m25_c10: la receta del binario igual a la de catalogo/estrategias_cf01_m25_c10.json
    commiteado, semillas sin cruce con las 80 de M25 y en el orden del protocolo, 60 muestras de CONTINUA distintas y
    los mismos clientes con la misma clase que M25."""
    pool, distintas = {}, {}
    m25 = set(R.de(PL.SEMILLAS_BRAZO) + R.de(PL.SEMILLAS_POOL))
    versionada = receta(R.binario(K.cargar(K.archivo(NUEVO))))
    for d in PL.VALIDACION:
        P_, (b2, cli), man = leer(NUEVO, modelos, d, caches.setdefault(d, {}), hilos)
        if receta(R.binario(man)) != versionada:
            raise SystemExit(f"{d}/{NUEVO}: la receta del binario no es la de {mostrar(K.archivo(NUEVO))} (receta)")
        sem = R.semillas(man)
        if m25 & set(sem):
            raise SystemExit(f"{d}/{NUEVO}: semillas de cf01_m25 en la receta nueva: {sorted(m25 & set(sem))[:5]}…")
        if sem != R.de(SEMILLAS_NUEVO):
            raise SystemExit(f"{d}/{NUEVO}: las semillas no son {SEMILLAS_NUEVO[0]}–{SEMILLAS_NUEVO[1]} en su orden")
        if not (np.array_equal(cli, meta[d][1]) and np.array_equal(b2, meta[d][0])):
            raise SystemExit(f"{d}/{NUEVO}: otros clientes u otra clase que {REFERENCIA} (mismos_clientes)")
        distintas[str(d)] = R.muestras_distintas(NUEVO, modelos / str(d) / NUEVO, man, desde=0)
        pool[d] = P_
        print(f"{d}: {NUEVO}, {len(P_)} modelos", flush=True)
    return pool, distintas


def cortar_si_fallan(controles: dict) -> None:
    fallan = [k for k, v in controles.items() if isinstance(v, dict) and v.get("ok") is False]
    fallan += [f"muestras_distintas {d}" for d, v in (controles.get("muestras_distintas") or {}).items()
               if not (v or {}).get("ok")]
    if fallan:
        raise SystemExit(f"controles fallidos: {fallan}: {json.dumps(controles, ensure_ascii=False)}")


# ---------------------------------------------------------------- los modos
def modo_nulo(a) -> dict:
    pool, fila0, meta, pliegues = leer_m25(a.modelos, a.hilos, {})
    nulo = medir_nulo(pool, meta)
    # {"ok": True}: si fallara, leer_m25 ya habría terminado con error antes de llegar acá
    controles = {"semillas_del_protocolo": {"ok": True}, "m25_igual_a_re01_n8": m25_igual_a_re01_n8(nulo, a.resultados),
                 "fila0_igual": fila0_igual(fila0, a.resultados)}
    cortar_si_fallan(controles)
    return {"experimento": "mb01_nulo", "pliegues": pliegues, "controles": controles,
            "nulo": {**nulo, "R_d": texto(nulo["R_d"]), "sigma": texto(nulo["sigma"])},
            "fila_0": texto(fila0), "guia_punto_15": guia(nulo["sigma_S5"])}


def modo_evaluar(a) -> dict:
    if not comprometido(a.resultados / NULO):   # antes de abrir ningún modelo
        raise SystemExit(f"falta {mostrar(a.resultados / NULO)} commiteado: σ_d, σ_S5 y R_d(8) se escriben y se "
                         "commitean antes de puntuar ningún modelo de cf01_m25_c10 (§ 49, punto 10)")
    n_prima = leer_n_prima(a.resultados)
    caches: dict = {}   # las variables de cada mes, una vez para los dos catálogos
    pool_m25, fila0, meta, pliegues = leer_m25(a.modelos, a.hilos, caches)
    pool_c10, distintas = leer_c10(a.modelos, a.hilos, caches, meta)
    med = medir(pool_m25, pool_c10, meta, n_prima)
    nulo = med["nulo"]
    # los {"ok": True}: si fallaran, leer_m25 o leer_c10 ya habrían terminado con error antes de llegar acá
    controles = {"semillas_del_protocolo": {"ok": True}, "mismos_clientes": {"ok": True},
                 "semillas_sin_cruce": {"ok": True}, "receta": {"ok": True}, "muestras_distintas": distintas,
                 "m25_igual_a_re01_n8": m25_igual_a_re01_n8(nulo, a.resultados),
                 "fila0_igual": fila0_igual(fila0, a.resultados), "nulo_escrito": nulo_escrito(nulo, a.resultados),
                 "n_prima_escrito": {"archivo": TIEMPO_C10, "n_prima": n_prima, "ok": True}}
    cortar_si_fallan(controles)
    corte = control_del_corte(pool_m25, pool_c10, meta)
    decision = regla(med, corte)
    ref20 = PL.ruido_nulo(pool_m25, meta)   # R_d(20) y σ de la regla de mejora (§ 47), sorteo 20261203
    mejora = PL.regla(med["nuevo_20"], ref20)
    descriptivos = {
        "nuevo_8_menos_M25_8": {"por_pliegue": {str(d): x["nuevo_8_menos_M25_8"] for d, x in med["por_pliegue"].items()},
                                "suma": sum(x["nuevo_8_menos_M25_8"] for x in med["por_pliegue"].values())},
        "nuevo_20_contra_R_d_20": {"metrica": texto(med["nuevo_20"]), "diferencia": texto(mejora["diferencia"]),
                                   "suma": mejora["suma"], "umbral": PL.K * ref20["sigma_suma"],
                                   "mejora": mejora["mejora"], "pliegues_que_vetan": mejora["pliegues_que_vetan"],
                                   "nota": "nuevo(20): media sobre los mismos sorteos de orden[:20]; R_d(20) y σ_S5 "
                                           "de pliegues.ruido_nulo con el pool de M25 (semilla 20261203, § 47)"},
        "corte_mve": {c: {str(d): corte_mve(p[d], meta[d]) for d in meta}
                      for c, p in ((REFERENCIA, pool_m25), (NUEVO, pool_c10))},
        "proporcion_S5_mayor_o_igual_a_0": med["proporcion_S5_mayor_o_igual_a_0"]}
    return {"experimento": "mb01_baratos", "n_prima": n_prima, "pliegues": pliegues, "controles": controles,
            "nulo": {**nulo, "R_d": texto(nulo["R_d"]), "sigma": texto(nulo["sigma"])},
            "por_pliegue": texto(med["por_pliegue"]), "S5": med["S5"], "sigma_S5": nulo["sigma_S5"],
            "regla": decision, "control_del_corte": corte, "se_adopta": decision["se_adopta"],
            "descriptivos_no_entran_en_la_regla": descriptivos, "fila_0": texto(fila0)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("modo", choices=("nulo", "evaluar", "n-prima"))
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues", help="carpeta con <mes>/<catálogo>/")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--resultados", type=Path, default=RESULTADOS,
                    help="de dónde se leen lo escrito antes y las anclas, y dónde se escribe (pruebas: otra carpeta)")
    a = ap.parse_args(argv)
    if a.modo == "n-prima":
        print(leer_n_prima(a.resultados))
        return 0
    t0 = time.perf_counter()
    res = modo_nulo(a) if a.modo == "nulo" else modo_evaluar(a)
    res = {"experimento": res.pop("experimento"), "protocolo": "PLAN_PRUEBAS.md § 49, MB01", "referencia": REFERENCIA,
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "banda": list(PL.BANDA),
           "sorteos": SORTEOS, "semilla": SEMILLA, "n_m25": N_M25, **res, "segundos": round(time.perf_counter() - t0, 1)}
    salida = a.resultados / (NULO if a.modo == "nulo" else SALIDA)
    salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if a.modo == "nulo":
        print(f"σ_S5 {res['nulo']['sigma_S5'] / 1e6:.2f} M; resumen en {mostrar(salida)}")
    else:
        print(f"S̄5 {res['S5'] / 1e6:+.2f} M, σ_S5 {res['sigma_S5'] / 1e6:.2f} M, C1 "
              f"{'pasa' if res['control_del_corte']['C1']['pasa'] else 'falla'}, C2 "
              f"{'pasa' if res['control_del_corte']['C2']['pasa'] else 'falla'}: "
              f"{'SE ADOPTA' if res['se_adopta'] else 'no se adopta ' + str(res['regla']['falla'])}; "
              f"resumen en {mostrar(salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
