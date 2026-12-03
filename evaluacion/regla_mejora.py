"""Regla de mejora de P01 y L01 (PLAN_PRUEBAS.md § 27 y § 29), común a `peso-de-baja1` y `limpieza-de-datos-rotos`.

Compara una estrategia de un brazo con la misma estrategia de su referencia, cada una evaluada con el procedimiento
de cf01 (experimentos/m01_muestreo.evaluar: corte del brazo, ganancia del ensamble en ese corte, ganancia de cada
semilla en ese corte y peor caso de transferencia). El brazo MEJORA si cumple las tres:
  1. ganancia del ensamble en su corte mayor que la de la referencia en su corte, en todos los meses;
  2. diferencia pareada por semilla (semilla i del brazo menos semilla i de la referencia, cada una en el corte de su
     catálogo) positiva en al menos `minimo` semillas (15 de 20) en cada mes; un empate no cuenta;
  3. peor caso de transferencia del corte <= el de la referencia + tau (el τ del binario de cf01, fijo en el
     protocolo).

Este archivo es idéntico en las dos ramas; si uno de los dos cambios necesita modificarlo, se modifica en las dos.
"""
from __future__ import annotations

import numpy as np

MINIMO_SEMILLAS = 15   # de 20: por azar, < 2,1 % por mes (docs/MEJORAS.md § Protocolo)


def regla_mejora(brazo: dict, referencia: dict, tau: float, minimo: int = MINIMO_SEMILLAS) -> dict:
    """La regla de mejora sobre una estrategia. `brazo` y `referencia` tienen la forma de m01_muestreo.evaluar:
    {"por_mes": {mes: {"ganancia", "por_semilla": [...]}}, "transferencia_peor_caso"}."""
    meses = list(referencia["por_mes"])
    if set(brazo["por_mes"]) != set(meses):
        raise ValueError(f"meses distintos: {sorted(brazo['por_mes'])} contra {sorted(meses)}")
    dif = {m: brazo["por_mes"][m]["ganancia"] - referencia["por_mes"][m]["ganancia"] for m in meses}
    c1 = all(dif[m] > 0 for m in meses)
    par = {}
    for m in meses:
        a = np.asarray(brazo["por_mes"][m]["por_semilla"], dtype=float)
        b = np.asarray(referencia["por_mes"][m]["por_semilla"], dtype=float)
        if a.shape != b.shape:
            raise ValueError(f"{m}: {a.size} semillas en el brazo y {b.size} en la referencia")
        dd = a - b
        par[m] = {"positivas": int((dd > 0).sum()), "de": int(dd.size), "media": float(dd.mean())}
    c2 = all(par[m]["positivas"] >= minimo for m in meses)
    tope = referencia["transferencia_peor_caso"] + tau
    c3 = brazo["transferencia_peor_caso"] <= tope
    return {
        "1_ensamble_mayor_en_cada_mes": {"cumple": bool(c1), "diferencia": dif},
        "2_semillas_a_favor_en_cada_mes": {"cumple": bool(c2), "minimo": minimo, "por_mes": par},
        "3_transferencia": {"cumple": bool(c3), "brazo": brazo["transferencia_peor_caso"],
                            "referencia": referencia["transferencia_peor_caso"], "tau": tau, "tope": tope},
        "mejora": bool(c1 and c2 and c3)}
