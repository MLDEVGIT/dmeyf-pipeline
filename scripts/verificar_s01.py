"""Comprueba lo escrito a mano sobre S01 (el respaldo sin historia) contra el código y, cuando existan, contra los
resultados. Arma cada cifra con el formato del texto (el de scripts/verificar_p01) y la busca. Sale con 1 si falta
alguna.

  1. Siempre: el § 43 de docs/PLAN_PRUEBAS.md nombra los brazos, la fila 0b, la referencia y el catálogo con respaldo
     del código; las variables excluidas de cf01_m25_shr y cuántas variables tiene cada brazo; los patrones y los
     escenarios decisivos de experimentos/s01_respaldo; las semillas, el límite de degradación y el error de la familia.
  2. Si existen resultados/s01_rotos.json y s01_sanos.json: la decisión, y la suma S, las diferencias por pliegue,
     σ_S y el costo de la rotura de cada escenario están en el § 44; las de meses sanos son las de s01_sanos.json; y
     las sumas de meses sanos, `n20_d` y `n40_d` de cada brazo están en su fila S01 de docs/MEJORAS.md.

Uso: python scripts/verificar_s01.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluacion import pliegues as PL  # noqa: E402
from experimentos import s01_respaldo as S  # noqa: E402
from pipeline_competencia02 import calidad  # noqa: E402
from pipeline_competencia02 import catalogo as K  # noqa: E402
from verificar_p01 import mill, num, seccion  # noqa: E402

RESULTADO = RAIZ / "resultados" / "s01_rotos.json"


def del_protocolo() -> list[str]:
    """Lo que el § 43 tiene que decir, armado desde el código."""
    out = [f"`{n}`" for n in (S.REFERENCIA, S.FILA_0B, *S.BRAZOS, "cf01_m25_rs")]
    pred = [c for c, _ in K.predictores()["predictores"]]
    for n in S.BRAZOS:
        (b,) = [e for e in K.cargar(K.archivo(n))["estrategias"] if e["objetivo"] == "binary"]
        out.append(f"{len(K.predictores_de(b, pred))} variables")
        out += [f"`{v}`" for v in (b["variables"].get("excluidas") or [])]
    out += [f"`{p}`" for p in S.PATRONES] + [f"`{e}`" for e in S.DECISIVOS]
    out += ["–".join(map(str, PL.SEMILLAS_NUEVAS)), "–".join(map(str, PL.SEMILLAS_POOL)), str(K.ROTAS_HASTA_S01),
            f"más de {calidad.umbrales()['limite_degradado']} rotas"]
    una = PL.potencia(0.0, 1.0)
    out += [num(100 * una, 2) + " %", num(100 * len(S.BRAZOS) * len(S.DECISIVOS) * una, 1) + " %"]
    return out


SANOS = RAIZ / "resultados" / "s01_sanos.json"


def de_los_resultados(r: dict, sanos: dict) -> tuple[list[str], dict[str, list[str]]]:
    """Las cifras del § 44 y, por brazo, las de sus filas de MEJORAS."""
    out = [r["decision"]["entra"] or "no entra ningún respaldo"]
    for e, x in r["escenarios"].items():
        out += [mill(x["nulo"]["sigma_suma"]), mill(x["fila_0b"]["suma"], signo=True)]
        out += [mill(x["costo_de_la_rotura"], signo=True)] if e != "limpio" else []
        for b in x["brazos"].values():
            out += [mill(b["suma"], signo=True)] + [mill(v, signo=True) for v in b["diferencia"].values()]
    filas = {}
    for n, b in sanos["brazos"].items():
        out += [mill(b["suma"], signo=True)] + [mill(v, signo=True) for v in b["diferencia"].values()]
        filas[n] = [mill(b["suma"], signo=True)] + [mill(r["escenarios"][e]["brazos"][n]["suma"], signo=True)
                                                     for e in S.DECISIVOS]
    return out, filas


def main() -> int:
    plan = (RAIZ / "docs" / "PLAN_PRUEBAS.md").read_text(encoding="utf-8")
    faltan = [f"§ 43: {x}" for x in del_protocolo() if x not in seccion(plan, "## 43. S01")]
    esperadas = len(del_protocolo())
    if RESULTADO.exists() and SANOS.exists():
        r = json.loads(RESULTADO.read_text(encoding="utf-8"))
        resultados = seccion(plan, "## 44.") if "## 44." in plan else ""
        cifras, filas = de_los_resultados(r, json.loads(SANOS.read_text(encoding="utf-8")))
        esperadas += len(cifras) + sum(map(len, filas.values()))
        faltan += [f"§ 44: {x}" for x in cifras if x not in resultados]
        mejoras = (RAIZ / "docs" / "MEJORAS.md").read_text(encoding="utf-8")
        for n, fila in filas.items():
            texto = " ".join(l for l in mejoras.splitlines() if l.startswith("| S01-") and f"`{n}`" in l)
            faltan += [f"MEJORAS, filas S01 de {n}: {x}" for x in fila if x not in texto]
    else:
        print("todavía no hay resultados/s01_rotos.json: solo se comprueba el protocolo")
    for f in faltan:
        print("falta", f)
    print(f"{esperadas} cifras, {len(faltan)} faltan")
    return 1 if faltan else 0


if __name__ == "__main__":
    sys.exit(main())
