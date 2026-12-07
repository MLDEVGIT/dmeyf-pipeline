"""Comprueba que el protocolo de todos-los-meses escrito a mano (docs/PLAN_PRUEBAS.md § 47: TM01, W01, RE01 y TR01)
dice lo mismo que el código: la banda, K, las semillas y los sorteos, el quinto pliegue, los brazos que se vuelven a
juzgar y los que no, su lectura de cuatro pliegues (de los resúmenes de R02, H01 y EP01), la condición 3 sobre tres
pliegues, la constante del umbral condicional, las ventanas de W01, los meses, N, los sorteos y la regla de RE01, la
ventana sintética, la fórmula y el mínimo de N, el plazo, los controles y lo que se fabrica en scripts/tm01_vm.sh. Arma
cada texto desde las constantes del código con el formato del protocolo y lo busca en la sección (sin los cortes de
línea). Sale con 1 si algo no coincide.

Uso: python scripts/verificar_tm01.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))
from evaluacion import pliegues as PL  # noqa: E402
from experimentos import re01_rodante as RE  # noqa: E402
from experimentos import tm01_pliegues as TM  # noqa: E402
from experimentos import tr01_tiempo as TR  # noqa: E402
from experimentos import w01_ventanas as W  # noqa: E402
from pipeline_competencia02 import catalogo as K  # noqa: E402
from pipeline_competencia02 import reajuste as R  # noqa: E402
from verificar_p01 import mill, seccion  # noqa: E402

TITULO = "## 47. Todos los meses (protocolo, escrito antes de calcular)"


def rango(r) -> str:
    return f"{r[0]}–{r[-1]}"


def entero(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def lista(xs) -> str:
    """201908, 201909 y 201910."""
    xs = [str(x) for x in xs]
    return ", ".join(xs[:-1]) + " y " + xs[-1]


def esperados() -> list[str]:
    antes = TM.lectura_de_cuatro()
    s4 = [mill(antes[b]["suma"], signo=True) for b in TM.BRAZOS]
    corto = {"cf01_m25_hr": "hr", "cf01_m25_hb": "hb"}
    fuera = {b: sum(antes[b]["diferencia"][str(d)] for d in PL.FUERA_TM01 if d != TM.NUEVO) for b in TM.DE_BUSQUEDA}
    out = [
        f"⌈{PL.BANDA[0]:.3f}·n⌉ y ⌈{PL.BANDA[1]:.3f}·n⌉".replace(".", ","),
        f"K = {PL.K:g}",
        f"pool de **{PL.POOL} semillas** ({rango(PL.SEMILLAS_POOL)})",
        f"**{entero(PL.SORTEOS)} sorteos** con semilla {PL.SEMILLA_SORTEO}",
        f"semillas nuevas de R02 ({rango(PL.SEMILLAS_NUEVAS)})",
        f"las {PL.TAM} del catálogo ({rango(PL.SEMILLAS_BRAZO)})",
        f"Validación **{TM.NUEVO}**, train **{rango(PL.train_de(TM.NUEVO))}**",
        "(S4: " + ", ".join(x.replace(" M", "") for x in s4[:-1]) + f" y {s4[-1]})",
        f"S0_5 = {mill(antes['fila_0']['suma'], signo=True)} + Δ0_201910",
        f"{mill(antes['fila_0b']['suma'], signo=True)} + Δ0b_201910",
        "S_fuera3 = " + " + ".join(f"Δ_{d}" for d in PL.FUERA_TM01),
        *[f"2·σ_fuera3 − {mill(fuera[b])} (`{corto[b]}`)" for b in TM.DE_BUSQUEDA],
        f"{TM.C_BRAZO:.2f}·σ_201910".replace(".", ","),
        "**S40_5 > 0**",
        "`" + "`, `".join(sorted(b for b in TM.NO_SE_VUELVEN_A_JUZGAR if b.startswith("cf01_"))) + "`",
        *[f"`{c}`" for c in ("nulo_igual_a_la_etapa_1", "cuatro_pliegues_iguales", "semillas_del_protocolo",
                             "muestras_distintas", "mismas_filas")],
        *[f"| {v[0]}–{v[1]} | {len(W.meses_de(*v))} |" for v in W.VENTANAS],
        f"**201903–202007, {TR.MESES_CLASE} meses**",
        f"201903–{TR.REPETIDOS[-1]} ({TR.MESES_CLASE - len(TR.REPETIDOS)} meses",
        lista(TR.REPETIDOS),
        f"{round(TR.EXTRA * 100)} % de filas extra",
        f"hasta {TR.MAX_SEMILLAS} semillas",
        f"**Mínimo {TR.MIN_SEMILLAS}.**",
        f"N = min({TR.MAXIMO}, ⌊({TR.FRACCION:.2f}·(plazo − T_antes) − f₁₇) / t₁₇⌋)".replace(f"{TR.FRACCION:.2f}", f"{TR.FRACCION:.2f}".replace(".", ",")),
        f"`900 − T_después − reajuste.RESERVA_S`, {R.RESERVA_S} s; tope {TR.PLAZO_TOPE} s",
        "**tope declarado: 16 VM-hora**",
        # RE01, ensamble rodante
        f"**d = {lista(RE.MESES)}**",
        f"{entero(RE.SORTEOS)} sorteos (semilla {RE.SEMILLA})",
        f"con N = {RE.N} fijo",
        "las **mismas** N semillas en el pool de d, en el de d−1 y en el de d−2",
        f"**{'dos' if K.REAJUSTE_MAX_RODANTE == 2 else K.REAJUSTE_MAX_RODANTE} meses anteriores**",
        f"S3 = Σ_d Δ_d supera {PL.K:g}·σ_S3",
    ]
    for b, spec in TM.BRAZOS.items():   # la fila de la tabla de brazos: medición de origen y S4
        out.append(f"| {spec['medicion']} | {mill(antes[b]['suma'], signo=True)} |")
    return out


def fabricados_en_el_script() -> list[str]:
    """Lo que tm01_vm.sh fabrica en 201910 tiene que ser la fila 0b y los catálogos de los brazos; y la tabla del § 47
    de lo que se fabrica, los brazos de un solo catálogo y Z."""
    texto = (RAIZ / "scripts" / "tm01_vm.sh").read_text(encoding="utf-8")
    m = re.search(r'^BRAZOS_DE_TM01="([^"]*)"', texto, re.M)
    del_script = set(m.group(1).split()) if m else set()
    quiere = {TM.FILA_0B} | {c for s in TM.BRAZOS.values() for c in s["catalogos"]}
    errores = [] if del_script == quiere else [f"tm01_vm.sh fabrica {sorted(del_script)}; el código pide {sorted(quiere)}"]
    otros = [c for s in TM.BRAZOS.values() for c in s["catalogos"] if c != TM.FILA_0B]   # en el orden de BRAZOS
    fila = "| " + ", ".join(f"`{c}`" for c in otros) + f" | {rango(PL.SEMILLAS_NUEVAS)} |"
    return errores, fila


def main() -> int:
    sec = " ".join(seccion((RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8"), TITULO).split())
    errores, fila = fabricados_en_el_script()
    textos = esperados() + [fila]
    faltan = [f"§ 47: {x}" for x in textos if x not in sec] + errores
    if PL.VALIDACION != (201906, 201907, 201908, 201909, 201910) or PL.FUERA_TM01 != (201908, 201909, 201910):
        faltan.append("los pliegues del código no son los cinco del § 47")
    if K.MESES_T10 != PL.train_de(201912) or K.CATALOGOS["cf01_m25_t10"]["meses_train"] != K.MESES_T10:
        faltan.append("la ventana de cf01_m25_t10 no es 201903–201910")
    if K.CATALOGOS["cf01_m25_t10_rj"]["reajuste"]["ventana"] != {"primer_mes": 201903, "max_meses": None,
                                                                  "ultimo": "M-2"}:
        faltan.append("la ventana del reajuste de cf01_m25_t10_rj no es 201903…M−2 sin tope")
    if TR.MIN_SEMILLAS != K.REAJUSTE_MIN_SEMILLAS:
        faltan.append("el mínimo de semillas de TR01 no es el del catálogo")
    total = len(textos) + len(errores) + 4
    for x in faltan:
        print(f"NO COINCIDE: {x}")
    print(f"{total - len(faltan)} comprobaciones bien, {len(faltan)} mal")
    return 1 if faltan else 0


if __name__ == "__main__":
    raise SystemExit(main())
