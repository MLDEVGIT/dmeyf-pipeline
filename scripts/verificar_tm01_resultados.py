"""Comprueba que los resultados de todos-los-meses escritos a mano (docs/PLAN_PRUEBAS.md § 48 y la Sección 5 de
docs/MEJORAS.md) dicen lo mismo que los JSON de resultados/: TM01 (etapa 1 y 2, la pareada y S40_5), RE01, W01 y TR01
(equivalencias, tiempo, control y ensayo). Arma cada cifra con el formato del texto y la busca en la sección (sin los
cortes de línea); la fila de cada brazo en la Sección 5 se busca entera. Sale con 1 si algo no coincide.

Uso: python scripts/verificar_tm01_resultados.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))
from evaluacion import pliegues as PL  # noqa: E402
from verificar_p01 import mill, seccion  # noqa: E402

RES = RAIZ / "resultados"
TITULO = "## 48. Resultados de todos-los-meses"
MEJORAS = "## Sección 5 — cinco pliegues"


def leer(nombre: str) -> dict:
    return json.loads((RES / nombre).read_text(encoding="utf-8"))


def num(x: float, dec: int = 1) -> str:
    """1234,5 con punto de miles: 2357514 -> «2.357.514»; 69.6 -> «69,6»."""
    entero, _, frac = f"{x:,.{dec}f}".partition(".")
    return entero.replace(",", ".") + ("," + frac if frac else "")


def gb(mb: float) -> str:
    return f"{num(mb / 1000)} GB"


def del_plan() -> list[str]:
    e1, t2 = leer("tm01_etapa1.json"), leer("tm01_pliegues.json")
    n = e1["nulo"]
    out = [f"σ_S5 = **{mill(n['sigma_suma'])}**", f"σ_fuera3 = **{mill(n['sigma_confirmacion'])}**",
           f"**{mill(e1['R_201910'])}**", f"**{mill(e1['sigma_201910'])}**",
           f"S5 > **{mill(PL.K * n['sigma_suma'])}**", f"> **{mill(PL.K * n['sigma_confirmacion'])}**"]
    for b, x in t2["brazos"].items():   # la fila de la tabla de la etapa 2: los cinco Δ y S5
        out.append(" | ".join([*(mill(v, signo=True) for v in x["diferencia"].values()), mill(x["suma"], signo=True)]))
        par = mill(x["contra_fila_0b"]["suma"], signo=True)   # la pareada contra la fila 0b (b305, en negrita)
        out.append(f"`{b}` **{par}" if b == "cf01_m25_b305" else f"`{b}` {par}")
    out.append(f"**S40_5 = {mill(t2['brazos']['rango_bz']['contra_40_semillas']['suma'], signo=True)}**")
    for nombre in ("re01_rodante.json", "re01_rodante_n8.json"):   # N = 6 (la regla) y N = 8 (descriptivo)
        re = leer(nombre)
        out.append(f"**S3 = {mill(re['S3'], signo=True)} con σ_S3 = {mill(re['sigma_S3'])}")
        out += [f"| {d} | {mill(x['R_d'])} | {mill(x['rodante'])} | {mill(x['delta'], signo=True)} | "
                f"{mill(x['sigma'])} | {mill(x['contra_fresca_3n'], signo=True)} | "
                f"{mill(x['contra_estatico_20'], signo=True)} |" for d, x in re["por_mes"].items()]
    w = leer("w01_ventanas.json")["ventanas"]
    out += [f"(2 meses) {mill(w['201907-201908']['M_201910'])}", f"(4 meses) {mill(w['201905-201908']['M_201910'])}",
            f"(6 meses) {mill(w['201903-201908']['M_201910'])}"]
    for mes in (201910, 201909, 201912):
        q = leer(f"tr01_equivalencia_{mes}.json")
        out.append(f"| {num(q['filas'], 0)} ({num(q['positivos'], 0)}) | {'sí' if q['todos_iguales'] else 'no'} |")
    t = leer("tr01_tiempo.json")
    out += [f"**{num(t['ventana']['filas'], 0)} filas**", f"| {num(t['fijo_s'])} s | {num(t['s_por_semilla'])} s |",
            f"T_antes = {num(t['antes_s'])} s y T_después = {num(t['despues_s'])} s", f"**N = {t['N']}**"]
    for mes in (202001, 202006):
        c = leer(f"tr01_control_{mes}.json")
        r = c["reajuste"]
        b = "**" if mes == 202006 else ""   # el mes más largo, en negrita
        out.append(f"{b}{num(c['pared_s'])} s{b} | {b}{num(c['sobra_s'])} s{b} | {num(r['segundos'])} s | "
                   f"{gb(r['pico_memoria_mb'])} |")
    en = leer("tr01_ensayo.json")
    out.append(f"mes más largo **{num(en['mes_mas_largo_s'])} s**")
    for mes, x in en["meses"].items():
        out.append(f"| {mes} | {'**' if x['total_desde_entrada_s'] == en['mes_mas_largo_s'] else ''}"
                   f"{num(x['total_desde_entrada_s'])} s{'**' if x['total_desde_entrada_s'] == en['mes_mas_largo_s'] else ''}"
                   f" | {num(x['reajuste']['segundos'])} s | {gb(x['reajuste']['pico_memoria_mb'])} | {x['salida_de']} |")
    totales = {k: 0.0 for k in ("reajuste", "sustituta", "v6_cf01_m25")}
    for mes, x in en["comparacion_descriptiva"].items():
        out.append(f"| {mes} | {mill(x['reajuste'])} | {mill(x['sustituta'])} | {mill(x['v6_cf01_m25'])} |")
        for k in totales:
            totales[k] += x[k]
    out.append(" | ".join(f"**{num(v / 1e6)} M**" for v in totales.values()))
    out.append(en["salvedad"])
    return out


def de_mejoras(lineas: list[str]) -> list[str]:
    """Por brazo, su fila de la Sección 5: «Δ 201910 | S5 | ±2·σ_S5»."""
    t2, e1 = leer("tm01_pliegues.json"), leer("tm01_etapa1.json")
    falta = []
    for b, x in t2["brazos"].items():
        fila = next((l for l in lineas if f"`{b}`" in l and l.startswith("| ")), "")
        cifras = f"{mill(x['delta_201910'], signo=True)} | {mill(x['suma'], signo=True)} | ±{mill(2 * e1['nulo']['sigma_suma'])}"
        if cifras not in fila or "**no mejora**" not in fila:
            falta.append(f"MEJORAS, fila de {b}: «{cifras}» y «no mejora»")
    return falta


def main() -> int:
    plan = " ".join(seccion((RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8"), TITULO).split())
    mejoras = seccion((RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8"), MEJORAS).splitlines()
    esperados = del_plan()
    faltan = [f"§ 48: {x}" for x in esperados if " ".join(x.split()) not in plan] + de_mejoras(mejoras)
    total = len(esperados) + len(leer("tm01_pliegues.json")["brazos"])
    for x in faltan:
        print(f"NO COINCIDE: {x}")
    print(f"{total - len(faltan)} cifras bien, {len(faltan)} mal")
    return 1 if faltan else 0


if __name__ == "__main__":
    raise SystemExit(main())
