"""Regla de mejora con pliegues (docs/PLAN_PRUEBAS.md § 35): los pliegues, la métrica, el ruido nulo y la regla.

Pliegues (origen móvil dentro de 2019). Un mes de train t sirve para evaluar d solo si t + 2 ≤ d, porque la clase de
t usa la presencia en t+1 y t+2. Cada pliegue entrena desde 201903 hasta d − 2 y valida en d:
    201903–201904 -> 201906      201903–201905 -> 201907      201903–201906 -> 201908      201903–201907 -> 201909
    201903–201908 -> 201910      (quinto pliegue, desde la decisión del 7-dic: PLAN_PRUEBAS.md § 47)
Hasta el 7-dic, 201910 estaba reservado y las mediciones (R01, R02, V01, H01, EP01, S01) usaron los cuatro primeros
(CUATRO_PLIEGUES): sus scripts los siguen usando, para que se puedan reproducir como se hicieron. Nada después de 201910
valida: 201911 solo tiene BAJA+1 y 201912 ninguna clase.

Métrica de un ensamble en un mes (sin corte por brazo):
    M = promedio de G(k) para k = ⌈0,020·n⌉ … ⌈0,035·n⌉        (G: evaluacion/ganancia.curva)
o sea, la ganancia promedio si el corte cayera en cualquier envío entre el 2,0 % y el 3,5 % de los clientes.

Semillas: los brazos (y el catálogo vigente cuando se puntúa como un brazo) usan las 20 del catálogo; la referencia
del ruido nulo usa otras 60 que ningún brazo usa (el «pool»), para que el ruido de un brazo no esté dentro de la
referencia contra la que se mide.

Ruido nulo: con las 60 semillas del pool, se sortean muchas veces dos ensambles disjuntos de 20 (A y B, los
mismos en todos los pliegues) y se mira M(A) − M(B). Su desvío es σ: por pliegue y para la suma de los pliegues. La
referencia de cada pliegue es la media de M sobre todos esos ensambles de 20. Es solo ruido de semillas, no de meses.

Regla, con Δ_d = M_d(brazo) − referencia_d y S = Σ Δ_d: el brazo mejora si
    1. S > K·σ_suma          y          2. Δ_d ≥ −K·σ_d en todos los pliegues          (K = 2)
Se informa siempre S y el intervalo S ± K·σ_suma.

H01 (PLAN_PRUEBAS.md § 41): la búsqueda de hiperparámetros elige con los pliegues de BUSQUEDA (201906 y 201907) y no
lee la clase de los de CONFIRMACION (201908 y 201909). Un brazo elegido así mejora solo si además
    3. S_fuera = Σ Δ_d (d de CONFIRMACION) > K·σ_fuera
con σ_fuera el desvío nulo de esa suma: los mismos sorteos del pool que dan σ_suma, restringidos a esos pliegues.
"""
from __future__ import annotations

import math

import numpy as np

from . import ganancia as G
from .particiones import mes_mas

PRIMER_MES_TRAIN = 201903
CUATRO_PLIEGUES = (201906, 201907, 201908, 201909)   # el protocolo hasta el 7-dic (§ 35 a § 46)
VALIDACION = CUATRO_PLIEGUES + (201910,)               # cinco pliegues desde el 7-dic (§ 47)
BANDA = (0.020, 0.035)      # fracción de clientes: elegida después de ver los cortes de los brazos (2,325 %–3,30 %)
TAM = 20                    # semillas por ensamble (las de cada brazo)
POOL = 60                   # semillas de la referencia para el ruido nulo, distintas de las de los brazos
SEMILLAS_BRAZO = (20261124, 20261143)   # primera y última: las del catálogo, que usan todos los brazos
SEMILLAS_POOL = (20261144, 20261203)    # las 60 siguientes (fabrica --semillas-extra 60)
# R02 (PLAN_PRUEBAS § 39): los brazos y la fila 0b usan 20 semillas que nada usó antes, para no heredar la suerte de
# las 20 del catálogo de la referencia (elegida por su S en R01). 20261204–20261208 quedan para H01 y A01.
SEMILLAS_NUEVAS = (20261224, 20261243)
BUSQUEDA = (201906, 201907)       # H01: los pliegues con los que se elige (§ 41)
CONFIRMACION = (201908, 201909)   # H01: los que la búsqueda no lee y deciden la condición 3
FUERA_TM01 = (201908, 201909, 201910)   # TM01 (§ 47, punto 5): la condición 3 de los brazos de H01 con cinco pliegues
SORTEOS = 1000
SEMILLA_SORTEO = 20261203
K = 2.0


def train_de(d: int) -> tuple[int, ...]:
    """Meses de train del pliegue que valida en d: de 201903 a d − 2."""
    ultimo, meses, m = mes_mas(d, -2), [], PRIMER_MES_TRAIN
    while m <= ultimo:
        meses.append(m)
        m = mes_mas(m, 1)
    return tuple(meses)


def comprobar_ventana(train, d: int) -> tuple[int, ...]:
    """El train, si d es un mes de validación y el train es exactamente el del pliegue. Si no, PermissionError que
    nombra los meses. Corre antes de leer la clase."""
    if d not in VALIDACION:
        raise PermissionError(f"{d} no es un mes de validación de los pliegues {VALIDACION} (nada después de 201910: "
                              "201911 solo tiene BAJA+1 y 201912 ninguna clase)")
    if train is None:
        raise PermissionError(f"pliegue {d}: el manifiesto no dice con qué meses se entrenó")
    train = tuple(int(m) for m in train)
    if train != train_de(d):
        raise PermissionError(f"pliegue {d}: train {train}, y tiene que ser {train_de(d)} (t + 2 ≤ {d})")
    return train


def comprobar_busqueda(d: int) -> int:
    """Candado de H01 (§ 41): d, si es un pliegue de búsqueda. Si no (201908 y 201909 son de confirmación; 201910, del
    quinto pliegue; 2020, reservado), PermissionError que nombra el mes. Corre antes de leer ningún dato."""
    if int(d) not in BUSQUEDA:
        raise PermissionError(f"{d}: la búsqueda solo lee los pliegues {BUSQUEDA}; {CONFIRMACION} son de "
                              "confirmación, 201910 es del quinto pliegue y 2020 está reservado")
    return int(d)


VALIDACION_PAR = (201907, 201908, 201909)   # meses en que A01 puntúa un modelo de un pliegue anterior (§ 37)


def comprobar_par(train, d: int) -> tuple[int, ...]:
    """Candado de A01 (PLAN_PRUEBAS § 37): un modelo de un pliegue puntuado en un mes posterior al suyo. Devuelve el
    train si d es 201907, 201908 o 201909 y el train es el de un pliegue (201903…t) con t + 2 ≤ d: el del pliegue de d
    (la diagonal) o el de uno anterior. Si no, PermissionError. Corre antes de leer la clase; 201910 no entra nunca (A01
    se midió antes del 7-dic, con los cuatro pliegues)."""
    if d not in VALIDACION_PAR:
        raise PermissionError(f"{d} no es un mes de A01 {VALIDACION_PAR} (201906 no tiene un modelo más viejo que el "
                              "de su pliegue; 201910 no es de A01, que se midió antes del 7-dic)")
    if train is None:
        raise PermissionError(f"mes {d}: el manifiesto no dice con qué meses se entrenó")
    train = tuple(int(m) for m in train)
    validos = [train_de(x) for x in CUATRO_PLIEGUES if x <= d]   # train_de(x) termina en x − 2: t + 2 = x ≤ d
    if train not in validos:
        raise PermissionError(f"mes {d}: train {train}; tiene que ser 201903…t de un pliegue con t + 2 ≤ {d}: "
                              f"{validos}")
    return train


def ganancia_banda(score, es_baja2, clientes, banda=BANDA) -> float:
    """Promedio de la curva de ganancia entre el primer y el último envío de la banda, los dos incluidos."""
    g = G.curva(score, es_baja2, clientes)
    k0, k1 = G.envios(banda[0], len(g)), G.envios(banda[1], len(g))
    return float(g[k0 - 1:k1].mean())


def ruido_nulo(P_: dict, meta: dict, tam: int = TAM, sorteos: int = SORTEOS, semilla: int = SEMILLA_SORTEO, *,
               confirmacion: tuple = CONFIRMACION) -> dict:
    """P_[d] = matriz semillas × clientes de la referencia en el pliegue d; meta[d] = (es_baja2, clientes).
    Devuelve referencia[d], sigma[d] y sigma_suma (ver el encabezado). Mismo sorteo con la misma semilla. Si están
    los pliegues de `confirmacion`, también sigma_confirmacion: el desvío de la suma de sus diferencias en los mismos
    sorteos (σ_fuera de H01 con CONFIRMACION; σ_fuera3 de TM01 con FUERA_TM01)."""
    semillas = {len(p) for p in P_.values()}
    if len(semillas) != 1 or min(semillas) < 2 * tam:
        raise ValueError(f"la referencia necesita las mismas semillas en todos los pliegues y al menos {2 * tam}: "
                         f"{sorted(semillas)}")
    n = semillas.pop()
    rng = np.random.default_rng(semilla)
    a, b = {d: [] for d in P_}, {d: [] for d in P_}
    for _ in range(sorteos):
        orden = rng.permutation(n)
        for d in P_:
            a[d].append(ganancia_banda(P_[d][orden[:tam]].mean(axis=0), *meta[d]))
            b[d].append(ganancia_banda(P_[d][orden[tam:2 * tam]].mean(axis=0), *meta[d]))
    dif = {d: np.array(a[d]) - np.array(b[d]) for d in P_}
    out = {"semillas": n, "tam": tam, "sorteos": sorteos, "semilla_sorteo": semilla,
           "referencia": {d: float(np.mean(a[d] + b[d])) for d in P_},
           "sigma": {d: float(dif[d].std(ddof=1)) for d in P_},
           "sigma_suma": float(sum(dif.values()).std(ddof=1))}
    if set(confirmacion) <= set(P_):
        out["sigma_confirmacion"] = float(sum(dif[d] for d in confirmacion).std(ddof=1))
    return out


def regla(brazo: dict, nulo: dict, k: float = K, de_busqueda: bool = False,
          confirmacion: tuple = CONFIRMACION) -> dict:
    """brazo[d] = métrica del ensamble del brazo en el pliegue d; nulo = lo que devuelve ruido_nulo.
    `de_busqueda`: un brazo de H01, elegido con los pliegues de BUSQUEDA: se agrega la condición 3 (encabezado) sobre
    los pliegues de `confirmacion` (H01: CONFIRMACION; TM01: FUERA_TM01), que necesita su sigma_confirmacion en
    `nulo` (calculado con los mismos pliegues)."""
    if set(brazo) != set(nulo["referencia"]):
        raise ValueError(f"pliegues distintos: {sorted(brazo)} contra {sorted(nulo['referencia'])}")
    dif = {d: brazo[d] - nulo["referencia"][d] for d in sorted(brazo)}
    suma, margen = sum(dif.values()), k * nulo["sigma_suma"]
    vetan = [d for d in dif if dif[d] < -k * nulo["sigma"][d]]
    d_ = np.array(list(dif.values()))
    out = {"diferencia": dif, "suma": suma, "intervalo": [suma - margen, suma + margen], "k": k,
           "1_suma_mayor_que_k_sigma": bool(suma > margen),
           "2_ningun_pliegue_pierde_mas_que_k_sigma": not vetan, "pliegues_que_vetan": vetan,
           "descriptivo": {"pliegues_a_favor": int((d_ > 0).sum()), "media": float(d_.mean()),
                           "desvio_entre_pliegues": float(d_.std(ddof=1)) if len(d_) > 1 else None},
           "mejora": bool(suma > margen and not vetan)}
    if de_busqueda:
        if not set(confirmacion) <= set(dif) or "sigma_confirmacion" not in nulo:
            raise ValueError(f"un brazo de búsqueda se mide con los pliegues {confirmacion} y su σ (sigma_confirmacion)")
        fuera, margen3 = sum(dif[d] for d in confirmacion), k * nulo["sigma_confirmacion"]
        out.update({"suma_confirmacion": fuera, "intervalo_confirmacion": [fuera - margen3, fuera + margen3],
                    "3_confirmacion_mayor_que_k_sigma": bool(fuera > margen3),
                    "usados_en_la_busqueda": [d for d in BUSQUEDA if d in dif],
                    "advertencia": ("los Δ de los pliegues de búsqueda están sesgados hacia arriba por la selección; "
                                    "S los suma y la condición 3 no")})
        out["mejora"] = bool(out["mejora"] and fuera > margen3)
    return out


def potencia(efecto: float, sigma_suma: float, pliegues: int = len(CUATRO_PLIEGUES), k: float = K, tam: int = TAM,
             pool: int = POOL) -> float:
    """P(S > k·σ_suma) si el efecto verdadero es `efecto` por pliegue, solo con ruido de semillas y sin el veto.

    S = pliegues·efecto + ruido, y el desvío del ruido es σ_suma·√((1 + tam/pool)/2): σ_suma² son dos ensambles de
    20 (2·σ₁²) y brazo − referencia tiene σ₁² (el brazo) + σ₁²·tam/pool (la media de la referencia)."""
    if sigma_suma <= 0:
        raise ValueError("σ de la suma = 0: las semillas no cambian la métrica y no hay ruido que medir")
    desvio = sigma_suma * math.sqrt((1 + tam / pool) / 2)
    z = (pliegues * efecto - k * sigma_suma) / desvio
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))
