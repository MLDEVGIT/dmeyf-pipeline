"""Comprueba que el protocolo H01 escrito a mano (docs/PLAN_PRUEBAS.md § 41) dice lo mismo que el código: meses,
grillas, semillas, espacio, topes, muestra, rondas, brazos y el σ de la referencia. Arma cada texto desde las
constantes del código con el formato del protocolo y lo busca en la sección; la tabla del espacio se compara número a
número. Si existe resultados/h01_busqueda.json (tarea 9.1), comprueba además las cifras de la confirmación en el § 42
(σ_S, σ_fuera, filas 0 y 0b y, por brazo, Δ_d, S, los dos intervalos, S_fuera, las tres condiciones y la pareada) y
en las filas H1 y H2 de la Sección 3 de docs/MEJORAS.md. Sale con 1 si algo no coincide.

Uso: python scripts/verificar_h01.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))
from evaluacion import pliegues as PL  # noqa: E402
from experimentos import h01_busqueda as HB  # noqa: E402
from experimentos import h01_rondas as HR  # noqa: E402
from experimentos import r01_pliegues as R  # noqa: E402
from pipeline_competencia02 import catalogo as K  # noqa: E402
from verificar_p01 import mill, seccion  # noqa: E402

TITULO = "## 41. H01 — rondas y búsqueda de hiperparámetros"
RESULTADOS = "## 42. Resultados de H01"
SALIDA = RAIZ / "resultados" / "h01_busqueda.json"
FILAS = {"cf01_m25_hr": "| H1 |", "cf01_m25_hb": "| H2 |"}   # filas de la Sección 3 de MEJORAS


def entero(n: int) -> str:
    """1000 -> «1.000», como en el protocolo."""
    return f"{n:,}".replace(",", ".")


def decimal(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def numero(texto: str) -> float:
    """«1.855» -> 1855; «0,042» -> 0,042."""
    return float(texto.strip().replace(".", "").replace(",", "."))


def rango(r: tuple[int, int]) -> str:
    return f"{r[0]}–{r[1]}"


def esperados() -> list[str]:
    _, ref = HR.binario_de(HR.REFERENCIA)
    nulo = json.loads((RAIZ / "resultados" / "r02_pliegues_etapa1.json").read_text(encoding="utf-8"))["nulo"]
    roles = {d: "**búsqueda**" for d in PL.BUSQUEDA} | {d: "**confirmación**" for d in PL.CONFIRMACION}
    curva, prueba = HR.SEMILLAS_CURVA, HB.SEMILLAS_PRUEBA
    return [
        f"la referencia de H01 es `{HR.REFERENCIA}` sola",
        f"`MESES_BUSQUEDA = {tuple(HR.MESES_BUSQUEDA)}`",
        *[f"| {d} | {rango((PL.train_de(d)[0], PL.train_de(d)[-1]))} | {roles[d]}" for d in PL.CUATRO_PLIEGUES],
        f"**{rango((curva[0], curva[-1]))}** ({len(curva)})",
        f"**{rango((prueba[0], prueba[-1]))}** ({len(prueba)}, las primeras de esas {len(curva)})",
        f"`TPESampler`: **{HB.SEMILLA}**",
        f"las 20 semillas nuevas de R02, {rango(PL.SEMILLAS_NUEVAS)}",
        f"pool de 60 semillas ({rango(PL.SEMILLAS_POOL)}",
        "k = " + ", ".join(entero(k) for k in HR.GRILLA_EXISTENTES) + "**",
        "Grilla K = (" + ", ".join(entero(k) for k in HR.GRILLA_LARGA) + ").**",
        f"**{entero(HR.GRILLA_LARGA[-1])} rondas**",
        f"R = min({entero(HB.MAX_RONDAS)}, 60 / `learning_rate`)",
        "(" + "; ".join(f"{lr:.2f} → {entero(HB.rondas_de(lr))}".replace(".", ",", 1) for lr in (0.05, 0.02, 0.10))
        + ")",
        f"cada {HB.PASO} rondas ({HB.PASO}, {2 * HB.PASO}, …, R)",
        f"el {decimal(HB.FRACCION * 100)} % de las filas del train",
        f"`numpy.random.default_rng({HB.SEMILLA})`",
        f"max({HB.MIN_HOJA}, round(m · n_muestra / n_receta))",
        f"round({decimal(ref['muestreo_continua']['fraccion'])} · n_CONTINUA)",
        f"{HB.MAX_PRUEBAS} pruebas terminadas o {HB.MAX_SEGUNDOS // 3600} horas de estudio",
        f"las {len(prueba)} semillas de prueba",
        f"**{ref['rondas']} rondas**",
        *[f"`{b}`" for b in R.DE_BUSQUEDA],
        f"σ_S = {mill(nulo['sigma_suma'])}",
        "σ_d = " + ", ".join(mill(nulo["sigma"][str(d)])[:-2] for d in PL.CUATRO_PLIEGUES[:3])
        + f" y {mill(nulo['sigma'][str(PL.CUATRO_PLIEGUES[3])])}",
    ]


def tabla_del_espacio(sec: str, ref: dict) -> list[str]:
    """Cada fila de la tabla del espacio: rango, escala, valor de la referencia y de Abregú, número a número."""
    errores = []
    for nombre, (lo, hi, log, ent) in HB.ESPACIO.items():
        filas = [l for l in sec.splitlines() if l.startswith(f"| `{nombre}`")]
        if len(filas) != 1:
            errores.append(f"tabla del espacio: {len(filas)} filas de {nombre}")
            continue
        _, _, r, escala, v_ref, v_ab, _ = filas[0].split("|")
        a, b = r.split("–")
        quiere = "log" if log else "lineal"
        if (numero(a), numero(b)) != (lo, hi) or escala.strip() != (f"{quiere}, entero" if ent else quiere) \
                or numero(v_ref) != ref["params"][nombre] or numero(v_ab) != HB.ABREGU[nombre]:
            errores.append(f"tabla del espacio, {nombre}: «{filas[0]}»")
    return errores


def si_no(x: bool) -> str:
    return "sí" if x else "no"


def de_los_resultados(r: dict) -> tuple[list[str], dict[str, list[str]]]:
    """Las cifras que el § 42 tiene que decir (sobre el texto sin cortes de línea) y, por brazo, las de su fila de
    MEJORAS. La fila de cada brazo en la tabla del § 42 se busca entera: Δ_d, S, intervalo, S_fuera, condiciones y
    pareada, en ese orden."""
    n = r["nulo"]
    sec = [f"σ_S = {mill(n['sigma_suma'])}", f"2·σ_fuera = {mill(PL.K * n['sigma_confirmacion'])}",
           f"`sigma_confirmacion_igual_a_h01`: {mill(n['sigma_confirmacion'])}",
           f"Fila 0 (`{r['referencia']}`): {mill(r['vigente_como_brazo']['suma'], signo=True)}",
           f"fila 0b (`{r['nulo_de_los_brazos']['catalogo']}`): {mill(r['nulo_de_los_brazos']['suma'], signo=True)}"]
    filas = {}
    for b, x in r["brazos"].items():
        conds = " / ".join(si_no(x[c]) for c in ("1_suma_mayor_que_k_sigma", "2_ningun_pliegue_pierde_mas_que_k_sigma",
                                                 "3_confirmacion_mayor_que_k_sigma"))
        mejora = x["mejora"] and x["3_confirmacion_mayor_que_k_sigma"]
        delta = [mill(v, signo=True) for v in x["diferencia"].values()]
        s, fuera = mill(x["suma"], signo=True), mill(x["suma_confirmacion"], signo=True)
        pareada = mill(x["contra_vigente_mismas_semillas"]["suma"], signo=True)
        intervalo = f"{mill(x['intervalo'][0], signo=True)} a {mill(x['intervalo'][1], signo=True)}"
        i_fuera = [mill(v, signo=True) for v in x["intervalo_confirmacion"]]
        sec += [" | ".join([*delta, s, intervalo, fuera, conds, pareada, "**mejora**" if mejora else "**no mejora**"]),
                f"{i_fuera[0]} a {i_fuera[1]} (`{b}`)"]
        filas[b] = [" | ".join([*delta, s, fuera]), f"0b: {pareada}", "**mejora**" if mejora else "**no mejora**"]
    return sec, filas


def main() -> int:
    sec = seccion((RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8"), TITULO)
    _, ref = HR.binario_de(HR.REFERENCIA)
    corrido = " ".join(sec.split())   # el texto sin los cortes de línea del markdown
    faltan = [f"§ 41: {x}" for x in esperados() if x not in corrido] + tabla_del_espacio(sec, ref)
    if HB.iniciales(ref["params"])[0][0] != {k: ref["params"][k] for k in HB.ESPACIO}:
        faltan.append("la primera prueba encolada no es la de la referencia")
    if K.CATALOGOS["cf01_m25_hr"]["semillas"] != PL.SEMILLAS_NUEVAS or K.CATALOGOS["cf01_m25_hb"]["deriva_de"] != HR.REFERENCIA:
        faltan.append("los brazos del catálogo no son la referencia con las semillas nuevas de R02")
    total = len(esperados()) + len(HB.ESPACIO) + 2
    if not SALIDA.exists():
        print("todavía no hay resultados/h01_busqueda.json: solo se comprueba el protocolo")
    else:
        r = json.loads(SALIDA.read_text(encoding="utf-8"))
        if r["banda"] != list(PL.BANDA) or r["k"] != PL.K or set(r["brazos"]) != set(R.DE_BUSQUEDA):
            faltan.append("el JSON se calculó con otras constantes o brazos que los del código")
        sec, filas = de_los_resultados(r)
        plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
        resultados = " ".join(seccion(plan, RESULTADOS).split())
        mejoras = (RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8").splitlines()
        faltan += [f"§ 42: {x}" for x in sec if x not in resultados]
        for b, cifras in filas.items():
            fila = next((l for l in mejoras if l.startswith(FILAS[b]) and f"`{b}`" in l), "")
            faltan += [f"MEJORAS, fila {FILAS[b]} {b}: {x}" for x in cifras if x not in fila]
        total += 1 + len(sec) + sum(map(len, filas.values()))
    for x in faltan:
        print(f"NO COINCIDE: {x}")
    print(f"{total - len(faltan)} comprobaciones bien, {len(faltan)} mal")
    return 1 if faltan else 0


if __name__ == "__main__":
    raise SystemExit(main())
