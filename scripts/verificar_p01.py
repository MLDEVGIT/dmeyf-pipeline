"""Comprueba que las cifras de P01 escritas a mano (docs/PLAN_PRUEBAS.md § 28 y la fila 2 de docs/MEJORAS.md) son las
de resultados/p01_peso_baja1.json: arma cada cifra desde el JSON con el formato del texto (millones con dos decimales y
coma) y la busca en la sección o en la fila. Sale con 1 si falta alguna.

Uso: python scripts/verificar_p01.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BRAZOS = ("cf01_p05", "cf01_p03")


def mill(x: float, signo: bool = False) -> str:
    s = f"{x / 1e6:+.2f}" if signo else f"{x / 1e6:.2f}"
    return s.replace("-", "−").replace(".", ",") + " M"


def num(x: float, dec: int) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def pct(f: float) -> str:
    s = f"{f * 100:.3f}"
    return (s[:-1] if s.endswith("0") else s).replace(".", ",") + " %"


def env(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def esperadas(r: dict) -> tuple[list[str], list[str]]:
    sec, fila = [num(r["tau"], 5)], []
    ref = r["catalogos"]["cf01"]["binario"]
    for n, c in r["catalogos"].items():
        b = c["binario"]
        sec += [pct(b["corte_recomendado"]), num(b["transferencia_peor_caso"], 4)]
        sec += [mill(x) for x in b["ganancia_en_corte_del_vigente"].values()]
        for m, v in b["por_mes"].items():
            sec += [mill(v["ganancia"]), num(v["auc_baja2"], 4), env(v["envios"])]
            if n != "cf01":
                d = v["ganancia"] - ref["por_mes"][m]["ganancia"]
                a = v["auc_baja2"] - ref["por_mes"][m]["auc_baja2"]
                fila += [mill(v["ganancia"]), mill(d, signo=True), env(v["envios"]), f"{a:+.4f}".replace("-", "−").replace(".", ",")]
        if n != "cf01":
            sec.append(num(c["tiempo"]["mediana_binario_s"], 1) + " s")
            fila += [pct(b["corte_recomendado"]), num(c["tiempo"]["mediana_binario_s"], 1) + " s"]
    for n in BRAZOS:
        g = r["regla"][n]
        sec += [mill(d, signo=True) for d in g["1_ensamble_mayor_en_cada_mes"]["diferencia"].values()]
        par = g["2_semillas_a_favor_en_cada_mes"]["por_mes"]
        sec += [f"{par['201908']['positivas']} y {par['201909']['positivas']} de 20"]
        sec += [mill(x["media"], signo=True) for x in par.values()]
        sec += [num(g["3_transferencia"]["brazo"], 4), num(g["3_transferencia"]["tope"], 4)]
        fila += [f"{par['201908']['positivas']} de 20 / {par['201909']['positivas']} de 20"]
    return sec, fila


def seccion(texto: str, titulo: str) -> str:
    i = texto.index(titulo)
    j = texto.find("\n## ", i + len(titulo))
    return texto[i:] if j < 0 else texto[i:j]


def main() -> int:
    r = json.loads((RAIZ / "resultados" / "p01_peso_baja1.json").read_text(encoding="utf-8"))
    sec = seccion((RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8"), "## 28. Resultados de P01")
    fila = next(l for l in (RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("| 2 | `peso-de-baja1`"))
    e_sec, e_fila = esperadas(r)
    faltan = [f"§ 28: {x}" for x in e_sec if x not in sec] + [f"fila 2: {x}" for x in e_fila if x not in fila]
    if r["decision"]["adopta"] is None and "Ningún peso mejora" not in sec:
        faltan.append("§ 28: la decisión (ningún peso mejora)")
    for f in faltan:
        print("falta", f)
    print(f"{len(e_sec) + len(e_fila)} cifras, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
