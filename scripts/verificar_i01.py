"""Comprueba que las cifras de I01 escritas a mano son las del resumen: el § 32 de docs/PLAN_PRUEBAS.md y las filas 5
y 6 de docs/MEJORAS.md contra resultados/i01_relleno.json. Arma cada cifra desde el JSON con el formato del texto y la
busca. Sale con 1 si falta alguna.

Uso: python scripts/verificar_i01.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def mill(x: float, signo: bool = False) -> str:
    s = f"{x / 1e6:+.2f}" if signo else f"{x / 1e6:.2f}"
    return s.replace("-", "−").replace(".", ",") + " M"


def num(x: float, dec: int, miles: bool = False) -> str:
    s = f"{x:,.{dec}f}" if miles else f"{x:.{dec}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def pct(f: float) -> str:
    s = f"{f * 100:.3f}"
    return (s[:-1] if s.endswith("0") else s).replace(".", ",") + " %"


def pct1(x: float) -> str:
    return f"{x * 100:+.1f}".replace("-", "−").replace(".", ",") + " %"


def env(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def esperadas_i01(r: dict) -> tuple[list[str], dict[str, list[str]]]:
    """(cifras del § 32, cifras de cada fila de MEJORAS por brazo)."""
    sec, filas = [], {}
    for k, p in r["pasos"].items():
        ref, brazo = p["referencia"], p["brazo"]
        fila = filas.setdefault(brazo, [])
        sec.append(num(p["tau"], 5))
        for n, c in p["catalogos"].items():
            for b, e in c.items():
                if b == "tiempo":
                    sec += [num(e["mediana_binario_s"], 1), num(e["mediana_multiclase_s"], 1)]
                    fila += [num(e["mediana_binario_s"], 1), num(e["mediana_multiclase_s"], 1)]
                    continue
                sec += [pct(e["corte_recomendado"]), num(e["transferencia_peor_caso"], 4)]
                for m, v in e["por_mes"].items():
                    sec += [mill(v["ganancia"]), num(v["auc_baja2"], 4), env(v["envios"])]
                    if n != ref:
                        d = v["ganancia"] - p["catalogos"][ref][b]["por_mes"][m]["ganancia"]
                        sec.append(mill(d, signo=True))
                        if b == "binario":
                            a = v["auc_baja2"] - p["catalogos"][ref][b]["por_mes"][m]["auc_baja2"]
                            fila += [mill(v["ganancia"]), mill(d, signo=True), env(v["envios"]),
                                     f"{a:+.4f}".replace("-", "−").replace(".", ",")]
        for nom in ("regla_binario", "multiclase_informado"):
            g = p[nom]
            par = g["2_semillas_a_favor_en_cada_mes"]["por_mes"]
            sec += [f"{par['201908']['positivas']} y {par['201909']['positivas']} de 20",
                    num(g["3_transferencia"]["brazo"], 4), num(g["3_transferencia"]["tope"], 4)]
            sec += [mill(x["media"], signo=True) for x in par.values()]
            if nom == "regla_binario":
                fila.append(f"{par['201908']['positivas']} de 20 / {par['201909']['positivas']} de 20")
        fila.append(pct(p["catalogos"][brazo]["binario"]["corte_recomendado"]))
        for m, c in p["celdas_rellenadas"].items():
            sec += [env(c["faltantes"]), env(c["ultimo_valor"])]
            if c["reemplazo"]:
                sec.append(env(c["reemplazo"]))
    for n, t in (r.get("tiempo_features") or {}).items():
        sec += [num(t["segundos"], 1), num(t["extrapolado_202108_s"], 1)]
    return sec, filas


def seccion(texto: str, titulo: str, fin: str = "\n## ") -> str:
    i = texto.index(titulo)
    j = texto.find(fin, i + len(titulo))
    return texto[i:] if j < 0 else texto[i:j]


FILAS = {"cf01_i1": "| 5 | `imputacion-de-faltantes`", "cf01_i2": "| 6 | `imputacion-de-faltantes`"}


def main() -> int:
    plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
    r = json.loads((RAIZ / "resultados" / "i01_relleno.json").read_text(encoding="utf-8"))
    s32 = seccion(plan, "## 32. Resultados de I01")
    mejoras = (RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8").splitlines()
    esec, efilas = esperadas_i01(r)
    faltan = [f"§ 32: {x}" for x in esec if x not in s32]
    for brazo, cifras in efilas.items():
        fila = "\n".join(l for l in mejoras if l.startswith(FILAS[brazo]))
        if not fila:
            faltan.append(f"la fila de {brazo}")
        faltan += [f"fila de {brazo}: {x}" for x in cifras if x not in fila]
    if r["decision"]["adopta"] and f"`{r['decision']['adopta']}`" not in s32:
        faltan.append(f"§ 32: la decisión ({r['decision']['adopta']})")
    for f in faltan:
        print("falta", f)
    print(f"{len(esec) + sum(map(len, efilas.values()))} cifras, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
