"""Comprueba que el protocolo de MB01 escrito a mano (docs/PLAN_PRUEBAS.md § 49) dice lo mismo que el código: las
semillas de los dos pools, los sorteos, los brazos de cada sorteo, la fórmula de N′ y su mínimo, τ, el corte heredado,
la ventana de suavizado y la grilla del control del corte, los pliegues, los nombres, la regla y las anclas de los
controles (RE01 con N = 8 y la regla de mejora de TM01) y la guía del punto 15 (EFECTOS_GUIA y sus probabilidades con
el desvío de 3 M del texto). Arma cada texto desde las constantes del código con el formato
del protocolo y lo busca en la sección (sin los cortes de línea); además compara el código con el catálogo
(cf01_m25_c10 y el corte de cf01_m25) y con lo que fabrica y lee scripts/mb01_vm.sh. Sale con 1 si algo no coincide.

Además, las cifras de los resultados (§ 50 y la fila de la Sección 6 de docs/MEJORAS.md) contra los JSON de
resultados/ (mb01_tiempo_*, mb01_nulo y mb01_baratos), si existen.

Uso: python scripts/verificar_mb01.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))
from evaluacion import ganancia as G  # noqa: E402
from evaluacion import pliegues as PL  # noqa: E402
from experimentos import mb01_baratos as MB  # noqa: E402
from experimentos import r01_pliegues as R  # noqa: E402
from experimentos import tr01_tiempo as TR  # noqa: E402
from experimentos.e01_binario_vs_multiclase import FRACCIONES  # noqa: E402
from pipeline_competencia02 import catalogo as K  # noqa: E402
from pipeline_competencia02 import reajuste as RJ  # noqa: E402
from verificar_p01 import mill, num, pct, seccion  # noqa: E402

TITULO = "## 49. MB01 — modelos más baratos (protocolo, escrito antes de medir)"
USADAS = ((20261124, 20261208), (20261224, 20261243))   # las semillas que ya usó algo (§ 49, punto 3)
DESVIO_GUIA = 3e6   # «ese desvío ≈ 3 M» del punto 15: el desvío de S̄5 con que el texto calcula las probabilidades


def rango(r) -> str:
    return f"{r[0]}–{r[-1]}"


def guia_15() -> list[str]:
    """«≈ P % con ±δ M» (o «50 % sin efecto») de cada efecto de EFECTOS_GUIA, con MB.guia y el desvío del texto."""
    p = MB.guia(DESVIO_GUIA / math.sqrt(MB.N_M25 / PL.POOL))["p_adoptar_si_el_efecto_por_mes_es"]
    textos = []
    for e in MB.EFECTOS_GUIA:
        pct_ = round(100 * p[f"{e / 1e6:+.1f} M"])
        efecto = "sin efecto" if e == 0 else f"con {'+' if e > 0 else '−'}{abs(e) / 1e6:g} M".replace(".", ",")
        textos.append(f"{pct_} % {efecto}")
    return textos


def esperados() -> list[str]:
    re = json.loads((MB.RESULTADOS / MB.RE01_N8).read_text(encoding="utf-8"))["por_mes"]
    tm = json.loads((MB.RESULTADOS / MB.TM01_E1).read_text(encoding="utf-8"))["nulo"]
    sig = [num(re[d]["sigma"] / 1e6, 2) for d in sorted(re)]
    return [
        # nombres, palanca y semillas (puntos 1 a 3)
        f"| `{MB.NUEVO}` | `{MB.REFERENCIA}` con el binario a f = 0,10",
        f"**{PL.POOL} semillas {rango(MB.SEMILLAS_NUEVO)}**",
        f"son **{rango(PL.SEMILLAS_POOL)}** (`pliegues.SEMILLAS_POOL`)",
        f"({rango(PL.SEMILLAS_BRAZO)} y {rango(PL.SEMILLAS_POOL)})",
        f"las usadas hasta hoy son {rango(USADAS[0])} y {rango(USADAS[1])}",
        # sorteos y brazos (puntos 4 y 9)
        f"**{MB.SORTEOS:,} sorteos con semilla {MB.SEMILLA}**".replace(",", "."),
        f"`numpy.random.default_rng({MB.SEMILLA}).permutation({PL.POOL})`",
        "`orden[:N′]`", f"`orden[:{MB.N_M25}]`", f"`orden[{MB.N_M25}:{2 * MB.N_M25}]`",
        f"con **N = {MB.N_M25}**",
        # paso 1: N′ (puntos 6 y 7)
        f"**{TR.MAX_SEMILLAS} semillas cada una** ({PL.SEMILLAS_BRAZO[0]}–{PL.SEMILLAS_BRAZO[0] + TR.MAX_SEMILLAS - 1})",
        f"plazo = min({TR.PLAZO_TOPE}, {RJ.LIMITE_S} − T_después − {RJ.RESERVA_S})",
        f"N′ = min({TR.MAXIMO}, ⌊({num(TR.FRACCION, 2)}·(plazo − T_antes) − f₁₇′) / t₁₇′⌋)",
        f"**Mínimo {TR.MIN_SEMILLAS}.**",
        # pliegues, regla y controles (puntos 8 a 12)
        f"validación {PL.VALIDACION[0]}–{PL.VALIDACION[-1]}, train {PL.PRIMER_MES_TRAIN}…d−2",
        "**S̄5 ≥ 0**", f"Δ̄_d ≥ −{PL.K:g}·σ_d",
        f"tolerancia relativa {R.TOLERANCIA:.0e}".replace("e-0", "e-"),
        "(" + ", ".join(sig[:-1]) + f" y {sig[-1]} M",
        # control del corte (punto 13)
        f"**se hereda: {pct(MB.CORTE)}**",
        f"**τ = {num(MB.TAU * 100, 3)} %** ({num(MB.TAU, 6)}",
        f"ventana {MB.VENTANA}",
        f"{pct(FRACCIONES[0])} a {num(FRACCIONES[-1] * 100, 0)} % de a {pct(FRACCIONES[1] - FRACCIONES[0])}",
        # descriptivos (punto 14)
        f"**nuevo({MB.N_DESCRIPTIVO}) − R_d({MB.N_DESCRIPTIVO})**",
        f"(S5 > {mill(PL.K * tm['sigma_suma'])}".replace(" M", ""),
        # la guía (punto 15)
        *guia_15(),
        # carpetas del bucket (punto 8)
        f"mb01/pliegues/<d>/{MB.NUEVO}/", f"r02/pliegues/<d>/{MB.REFERENCIA}/",
        f"tm01/pliegues/{PL.VALIDACION[-1]}/{MB.REFERENCIA}/",
    ]


def del_codigo() -> list[str]:
    """Lo que no es texto del § 49: el código contra el catálogo, los pliegues y el script de la VM."""
    errores = []
    spec = K.CATALOGOS.get(MB.NUEVO) or {}
    if (spec.get("deriva_de"), spec.get("fraccion"), tuple(spec.get("objetivos", ())), spec.get("semillas")) != \
            (MB.REFERENCIA, 0.1, ("binary",), MB.SEMILLAS_NUEVO):
        errores.append(f"CATALOGOS[{MB.NUEVO!r}] no es {MB.REFERENCIA} con f = 0,1, solo binario y las semillas "
                       f"{rango(MB.SEMILLAS_NUEVO)}")
    nuevas = set(R.de(MB.SEMILLAS_NUEVO))
    if len(nuevas) != PL.POOL or any(nuevas & set(R.de(u)) for u in USADAS):
        errores.append(f"las semillas de {MB.NUEVO} no son {PL.POOL} que nada usó")
    corte = R.binario(K.cargar(K.archivo(MB.REFERENCIA)))["corte"]["fraccion"]
    if MB.CORTE != corte:
        errores.append(f"el corte heredado del código ({MB.CORTE}) no es el del binario de {MB.REFERENCIA} ({corte})")
    if PL.VALIDACION != (201906, 201907, 201908, 201909, 201910) or MB.VENTANA != G.VENTANA_SUAVIZADO:
        errores.append("los pliegues o la ventana de suavizado del código no son los del § 49")
    script = (RAIZ / "scripts" / "mb01_vm.sh").read_text(encoding="utf-8")
    for x in (f"NUEVO={MB.NUEVO}", f"REF={MB.REFERENCIA}", "bajar r02/pliegues", "bajar tm01/pliegues",
              '"$DESTINO/pliegues/$d/$NUEVO"', "experimentos.mb01_baratos nulo", "experimentos.mb01_baratos evaluar"):
        if x not in script:
            errores.append(f"scripts/mb01_vm.sh no tiene {x}")
    return errores


TITULO_50 = "## 50. Resultados de MB01"


def m(x: float, signo: bool = True) -> str:
    """Millones con dos decimales y coma, como los escribe el § 50 (con signo y «−» si signo)."""
    return (f"{x / 1e6:+.2f}" if signo else f"{x / 1e6:.2f}").replace(".", ",").replace("-", "−")


def p(x: float) -> str:
    return f"{x * 100:.2f}".replace(".", ",")


def de_resultados() -> list[str]:
    """Las cifras del § 50 armadas desde los JSON (vacío si todavía no están)."""
    r = RAIZ / "resultados"
    if not (r / "mb01_baratos.json").exists():
        return []
    t = {k: json.loads((r / f"mb01_tiempo_{k}.json").read_text()) for k in ("m25", "c10")}
    nu = json.loads((r / "mb01_nulo.json").read_text())["nulo"]
    b = json.loads((r / "mb01_baratos.json").read_text())
    c1, c2 = b["control_del_corte"]["C1"], b["control_del_corte"]["C2"]
    out = [f"N′ = {t['c10']['N']}", *(f"| {t[k]['s_por_semilla']:.1f} s |".replace(".", ",") for k in ("m25", "c10")),
           f"σ_S5 = {m(nu['sigma_S5'], False)} M", f"S̄5 = **{m(b['S5'])} M**",
           f"{p(c2['cf01_m25_c10'])} % contra {p(c2['cf01_m25'])} % de M25, tope {p(c2['tope'])} %",
           f"{p(c1['cf01_m25_c10'])} % contra {p(c1['cf01_m25'])} % de M25, tope {p(c1['tope'])} %",
           "**Decisión: no se adopta**" if not b["se_adopta"] else "**Decisión: se adopta**"]
    for d, v in b["por_pliegue"].items():
        out.append(f"| {d} | {m(v['nuevo_n_prima'], False)} M | {m(v['M25_8'], False)} M | **{m(v['delta'])} M** | "
                   f"{m(v['sigma'], False)} M | {m(-2 * v['sigma'])} M |")
    return out


def main() -> int:
    sec = " ".join(seccion((RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8"), TITULO).split())
    textos = esperados()
    faltan = [f"§ 49: {x}" for x in textos if x not in sec] + del_codigo()
    total = len(textos) + 4 + 7   # las de del_codigo: catálogo, semillas, corte, pliegues y 7 del script
    res = de_resultados()
    if res:
        plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
        s50 = " ".join(seccion(plan, TITULO_50).split())
        mej = " ".join((RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8").split())
        b = json.loads((RAIZ / "resultados" / "mb01_baratos.json").read_text())
        fila = f"| {b['n_prima']} contra 8 | {m(b['S5'])} M | ±{m(2 * b['sigma_S5'], False)} M |"
        faltan += [f"§ 50: {x}" for x in res if x not in s50] + ([] if fila in mej else [f"MEJORAS: {fila}"])
        total += len(res) + 1
    for x in faltan:
        print(f"NO COINCIDE: {x}")
    print(f"{total - len(faltan)} comprobaciones bien, {len(faltan)} mal")
    return 1 if faltan else 0


if __name__ == "__main__":
    raise SystemExit(main())
