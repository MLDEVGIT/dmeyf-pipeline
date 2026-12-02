"""Comprueba que las cifras de M01 escritas a mano (docs/PLAN_PRUEBAS.md § 26 y la fila de docs/MEJORAS.md) son las
de resultados/m01_muestreo.json, resultados/m01_fidelidad.json y resultados/m01_fidelidad_c02.json: arma cada cifra desde el JSON, con el formato del
texto (millones con dos decimales y coma), y la busca en la sección o en la fila. Sale con 1 si falta alguna.

Uso: python scripts/verificar_m01.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def mill(x: float, signo: bool = False) -> str:
    s = f"{x / 1e6:+.2f}" if signo else f"{x / 1e6:.2f}"
    return s.replace("-", "−").replace(".", ",") + " M"


def num(x: float, dec: int) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def pct(f: float) -> str:
    s = f"{f * 100:.3f}"          # 2,325 %; 2,40 %; 3,30 %: dos decimales como mínimo
    return (s[:-1] if s.endswith("0") else s).replace(".", ",") + " %"


def esperadas(r: dict, fi: dict | None, c02: dict | None = None) -> tuple[list[str], list[str]]:
    sec, fila = [], []
    for n, c in r["catalogos"].items():
        t = c["tiempo"]
        sec += [num(t["mediana_binario_s"], 1) + " s", num(t["mediana_multiclase_s"], 1) + " s",
                num(t["por_semilla_s"], 1) + " s"]
        for b, e in c["estrategias"].items():
            sec.append(pct(e["corte_recomendado"]))
            sec.append(num(e["transferencia_peor_caso"], 4))
            for m, v in e["por_mes"].items():
                sec += [mill(v["ganancia"]), num(v["auc_baja2"], 4), f"{v['envios']:,}".replace(",", ".")]
    for n, g in r["regla"].items():
        sec.append(num(g["3_tiempo"]["aceleracion"], 2) + "×")
        for b, x in g["estrategias"].items():
            for m, d in x["1_ganancia_no_cae_mas_que_delta"]["diferencia"].items():
                sec.append(mill(d, signo=True))
            sec.append(num(x["2_transferencia"]["tope"], 4))
    for b, v in r["delta"].items():
        sec += [mill(x) for x in v.values()]
    ad = r["decision"]["adopta"]
    if ad:
        ref, e = r["catalogos"]["cf01"]["estrategias"]["binario"], r["catalogos"][ad]["estrategias"]["binario"]
        for m in ("201908", "201909"):
            fila += [mill(e["por_mes"][m]["ganancia"]),
                     mill(e["por_mes"][m]["ganancia"] - ref["por_mes"][m]["ganancia"], signo=True),
                     f"{e['por_mes'][m]['envios']:,}".replace(",", "."),
                     f"{r['regla'][ad]['pareadas_descriptivo'][f'binario {m}']['positivas']} de 20"]
        fila += [pct(e["corte_recomendado"]), num(r["regla"][ad]["3_tiempo"]["aceleracion"], 2) + "×"]
    if fi:
        for reg, v in fi["regimenes"].items():
            sec += [mill(d, signo=True) for d in v["diferencia_ensamble"].values()]
    if c02:
        for v in c02["regimenes"].values():
            for x in v.values():
                sec += [mill(d, signo=True) for d in x["diferencia_ensamble"].values()]
                sec += [f"{p['positivas']} de {len(p['diferencias'])}" for p in x["pareadas"].values()]
    return sec, fila


def main() -> int:
    r = json.loads((RAIZ / "resultados" / "m01_muestreo.json").read_text(encoding="utf-8"))
    p = RAIZ / "resultados" / "m01_fidelidad.json"
    fi = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    p = RAIZ / "resultados" / "m01_fidelidad_c02.json"
    c02 = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
    sec = plan[plan.index("## 26. Resultados de M01"):]
    fila = next(l for l in (RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("| 1 |") and "muestreo-de-continua" in l)
    e_sec, e_fila = esperadas(r, fi, c02)
    faltan = [f"§ 26: {x}" for x in dict.fromkeys(e_sec) if x not in sec]
    faltan += [f"MEJORAS fila 1: {x}" for x in dict.fromkeys(e_fila) if x not in fila]
    for f in faltan:
        print("falta", f)
    print(f"{len(set(e_sec)) + len(set(e_fila)) - len(faltan)} cifras encontradas, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
