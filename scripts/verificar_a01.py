"""Comprueba lo escrito a mano sobre A01 (reajuste mensual contra estático) contra el código y, cuando existan, contra
los resultados. Arma cada cifra con el formato del texto (el de scripts/verificar_p01) y la busca en el § 37 de
docs/PLAN_PRUEBAS.md. Sale con 1 si falta alguna.

  1. Siempre: las constantes del protocolo son las de experimentos/a01_reajuste.py y evaluacion/pliegues.py: los seis
     pares y la lectura principal, la banda, K, los tamaños, s₀, los sorteos y su semilla, el pool, el efecto plausible
     y los factores del efecto detectable.
  2. Si existe resultados/a01_reajuste_ruido.json: se calculó con esas constantes y sin ninguna media, y ee(S) y los
     tres efectos detectables de s₀ están escritos.
  3. Si existe resultados/a01_reajuste.json: se calculó con esas constantes, el control de la diagonal pasó, y S, V_S
     y cada D de s₀ (con su ± 2·ee) están escritos.

Uso: python scripts/verificar_a01.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluacion import pliegues as PL  # noqa: E402
from experimentos import a01_reajuste as A  # noqa: E402
from verificar_p01 import env, mill, num, seccion  # noqa: E402

TITULO = "## 37. A01"


def del_protocolo() -> list[str]:
    """Lo que el § 37 tiene que decir, armado desde las constantes del código."""
    out = []
    for d in A.MESES:   # la tabla de pares: el reajuste de cada mes y sus estáticos, los de un mes de atraso en negrita
        out.append(f"| {d} | F_{A.reajuste_de(d)} |")
    for p, (t, _) in A.PARES.items():
        out.append(f"**{p}:** F_{t}" if p in A.PRINCIPAL else f"{p}: F_{t}")
    out.append("S = " + " + ".join(f"D({p})" for p in A.PRINCIPAL))
    out += [num(100 * f, 1) + " %" for f in PL.BANDA]
    out += [f"K = {PL.K:g}", "s ∈ {" + ", ".join(map(str, A.TAMS)) + "}", f"s₀ = {A.S0}",
            f"las {PL.POOL} semillas del pool", f"{env(A.SORTEOS)} sorteos", f"semilla {A.SEMILLA_SORTEO}",
            f"Efecto plausible: {A.EFECTO_PLAUSIBLE / 1e6:g} M por mes",
            f"·{PL.TAM}/{PL.POOL}", f"·s/{PL.POOL}"]
    n = len(A.PRINCIPAL)
    out += [f"δ₅₀ = {num((PL.K + A.Z['50']) / n, 2)}·ee(S)", f"δ₈₀ = {num((PL.K + A.Z['80']) / n, 2)}·ee(S)",
            f"δ₉₀ = {num((PL.K + A.Z['90']) / n, 2)}·ee(S)", f"δ₈₀ = {num(PL.K + A.Z['80'], 2)}·ee(D(f))"]
    out += [str(d) for d in A.MESES] + ["201910 sigue bloqueado"]
    return out


def constantes_del_json(r: dict) -> bool:
    return (r["banda"] == list(PL.BANDA) and r["k"] == PL.K and r["sorteos"] == A.SORTEOS
            and r["semilla_sorteo"] == A.SEMILLA_SORTEO and r["s0"] == A.S0 and r["principal"] == list(A.PRINCIPAL)
            and r["tamanos"] == sorted({A.S0, *A.TAMS}))


def main() -> int:
    plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
    texto = seccion(plan, TITULO)
    esperadas = del_protocolo()
    faltan = [f"§ 37: {x}" for x in esperadas if x not in texto]
    if not (PL.VALIDACION_PAR == A.MESES and set(A.celdas()) >= set(A.PARES.values()) and len(A.celdas()) == 9):
        faltan.append("los pares del código no son los nueve del candado")
    if A.SALIDA_RUIDO.exists():
        r = json.loads(A.SALIDA_RUIDO.read_text(encoding="utf-8"))
        if not constantes_del_json(r) or "medicion" in r or "estimacion" in json.dumps(r):
            faltan.append("a01_reajuste_ruido.json: otras constantes que las del código, o trae medias")
        lr = r["lectura_del_ruido"]
        cifras = [mill(lr["ee_S"]), mill(lr["delta_50"]), mill(lr["delta_80"]), mill(lr["delta_90"])]
        faltan += [f"§ 37 (ruido): {x}" for x in cifras if x not in texto]
        esperadas = esperadas + cifras
    else:
        print("todavía no hay resultados/a01_reajuste_ruido.json: solo se comprueba el protocolo")
    if A.SALIDA.exists():
        r = json.loads(A.SALIDA.read_text(encoding="utf-8"))
        if not constantes_del_json(r) or not r["control_diagonal"]["ok"]:
            faltan.append("a01_reajuste.json: otras constantes que las del código, o la diagonal no reproduce R01")
        m = r["medicion"][str(A.S0)]
        cifras = []
        for x in (m["S"], m["V_S"], *m["D"].values()):
            cifras += [mill(x["estimacion"], signo=True), mill(PL.K * x["ee"])]
        resto = plan[plan.index(TITULO):]   # los resultados van en el § 37 o en la sección que le siga
        faltan += [f"resultados de A01: {x}" for x in cifras if x not in resto]
        esperadas = esperadas + cifras
    for f in faltan:
        print("falta", f)
    print(f"{len(esperadas)} cifras, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
