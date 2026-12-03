"""Comprueba que las cifras de L01 escritas a mano son las de los resúmenes: las series de docs/PLAN_PRUEBAS.md § 29
(punto 6) contra resultados/l01_series.json, y el § 30 y las filas 3 y 4 de docs/MEJORAS.md contra
resultados/l01_limpieza.json. Arma cada cifra desde el JSON con el formato del texto y la busca. Sale con 1 si falta
alguna.

Uso: python scripts/verificar_l01.py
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


def esperadas_series(s: dict) -> list[str]:
    out = []
    for c, v in s["criterio_cierre"].items():
        out.append(pct1(v["mediana_abs_r_no_cierre"]).lstrip("+"))
        for m, x in v["cierres"].items():
            out.append(pct1(x["r"]) + (f" / {pct1(x['vuelta'])}" if x["vuelta"] is not None else ""))
    for c, v in s["criterio_definicion"].items():
        for medida in ("media", "no_ceros_obs"):
            x = v[medida]
            dec = 3 if medida == "no_ceros_obs" or x["mediana_antes"] < 10 else 1
            out.append(f"{num(x['mediana_antes'], dec, miles=True)} → {num(x['mediana_desde'], dec, miles=True)}")
            out.append(f"({num(x['cociente'], 2 if x['cociente'] < 2 else 1)}×)")
    return out


def esperadas_l01(r: dict) -> tuple[list[str], list[str]]:
    sec, fila = [], []
    for k, p in r["pasos"].items():
        ref = p["referencia"]
        sec.append(num(p["tau"], 5))
        for n, c in p["catalogos"].items():
            for b, e in c.items():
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
        fila.append(pct(p["catalogos"][p["brazo"]]["binario"]["corte_recomendado"]))
        for c, v in p["salto_201909"].items():
            for x in v.values():
                sec.append(num(x, 2 if x > 1 else 4, miles=True))
    return sec, fila


def seccion(texto: str, titulo: str, fin: str = "\n## ") -> str:
    i = texto.index(titulo)
    j = texto.find(fin, i + len(titulo))
    return texto[i:] if j < 0 else texto[i:j]


def main() -> int:
    plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
    series = json.loads((RAIZ / "resultados" / "l01_series.json").read_text(encoding="utf-8"))
    r = json.loads((RAIZ / "resultados" / "l01_limpieza.json").read_text(encoding="utf-8"))
    s6 = seccion(plan, "### 6. Evidencia: series de 2019")
    s30 = seccion(plan, "## 30. Resultados de L01")
    filas = "\n".join(l for l in (RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8").splitlines()
                      if l.startswith(("| 3 | `limpieza-de-datos-rotos`", "| 4 | `limpieza-de-datos-rotos`")))
    e6 = esperadas_series(series)
    e30, ef = esperadas_l01(r)
    faltan = ([f"§ 29.6: {x}" for x in e6 if x not in s6] + [f"§ 30: {x}" for x in e30 if x not in s30]
              + [f"filas 3–4: {x}" for x in ef if x not in filas])
    for c in series["lista_cierre"] + list(series["cambio_definicion"]):
        if f"`{c}`" not in s6:
            faltan.append(f"§ 29.6: la columna {c} en las listas")
    for f in faltan:
        print("falta", f)
    print(f"{len(e6) + len(e30) + len(ef)} cifras, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
