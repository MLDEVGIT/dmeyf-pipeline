"""Comprueba que las cifras de P03 escritas a mano (docs/PLAN_PRUEBAS.md § 34 y la fila 7 de docs/MEJORAS.md) son las
de resultados/p03_peso_baja3.json: arma cada cifra desde el JSON con el formato del texto (el de scripts/verificar_p01)
y la busca en la sección o en la fila. Sale con 1 si falta alguna.

Uso: python scripts/verificar_p03.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verificar_p01 import env, mill, num, pct, seccion  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
BRAZOS = ("cf01_b3025", "cf01_b305")


def esperadas(r: dict) -> tuple[list[str], list[str]]:
    sec, fila = [num(r["tau"], 5)], []
    ref = r["catalogos"]["cf01"]["binario"]
    for n, c in r["catalogos"].items():
        b = c["binario"]
        sec += [pct(b["corte_recomendado"]), num(b["transferencia_peor_caso"], 4)]
        sec += [mill(x) for x in b["ganancia_en_corte_del_vigente"].values()]
        t = b["tercer_mes_201908"]
        sec += [f"{t['se_van_al_tercer_mes']} de ellos" if n == "cf01" else f"{t['se_van_al_tercer_mes']} en",
                env(t["enviados"]), f"son {t['en_el_mes']}"]
        for m, v in b["por_mes"].items():
            sec += [mill(v["ganancia"]), num(v["auc_baja2"], 4), env(v["envios"]), mill(v["max_suavizada"])]
            if n != "cf01":
                d = v["ganancia"] - ref["por_mes"][m]["ganancia"]
                a = v["auc_baja2"] - ref["por_mes"][m]["auc_baja2"]
                fila += [mill(v["ganancia"]), mill(d, signo=True), env(v["envios"]),
                         f"{a:+.4f}".replace("-", "−").replace(".", ",")]
        if n != "cf01":
            sec.append(num(c["tiempo"]["mediana_binario_s"], 1) + " s")
            fila += [pct(b["corte_recomendado"]), num(c["tiempo"]["mediana_binario_s"], 1) + " s"]
            sec += [str(v["baja3"]) for v in c["baja3"]["por_mes"].values()]
            sec += [num(v["baja3_sobre_positivas"], 2) for v in c["baja3"]["por_mes"].values()]
            sec.append(c["baja3"]["leido_por_la_fabrica"]["sha256_leido"][:8])
            if c["baja3"]["leido_por_la_fabrica"]["sha256_leido"] != c["baja3"]["sha256_tc03"]:
                sec.append("(la fábrica leyó otra etiqueta que la de tc03)")
    for n in BRAZOS:
        g = r["regla"][n]
        sec += [mill(d, signo=True) for d in g["1_ensamble_mayor_en_cada_mes"]["diferencia"].values()]
        par = g["2_semillas_a_favor_en_cada_mes"]["por_mes"]
        sec += [f"{par['201908']['positivas']} y {par['201909']['positivas']} de 20"]
        sec += [mill(x["media"], signo=True) for x in par.values()]
        sec += [num(g["3_transferencia"]["brazo"], 4), num(g["3_transferencia"]["tope"], 4)]
        fila += [f"{par['201908']['positivas']} de 20 / {par['201909']['positivas']} de 20"]
    return sec, fila


def main() -> int:
    r = json.loads((RAIZ / "resultados" / "p03_peso_baja3.json").read_text(encoding="utf-8"))
    sec = seccion((RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8"), "## 34. Resultados de P03")
    fila = next(l for l in (RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("| 7 | `peso-de-baja3`"))
    e_sec, e_fila = esperadas(r)
    faltan = [f"§ 34: {x}" for x in e_sec if x not in sec] + [f"fila 7: {x}" for x in e_fila if x not in fila]
    if r["decision"]["adopta"] is None and "Ningún peso mejora" not in sec:
        faltan.append("§ 34: la decisión (ningún peso mejora)")
    for f in faltan:
        print("falta", f)
    print(f"{len(e_sec) + len(e_fila)} cifras, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
