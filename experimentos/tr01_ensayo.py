"""TR01 (b) — el ensayo 202001–202006 con el reentrenamiento como recomendación (PLAN_PRUEBAS.md § 47, cambio
todos-los-meses). Lee dos carpetas que ya corrieron los seis meses (scripts/tr01_vm.sh ensayo) y no entrena nada.

Verificación (decide si el catálogo puede ser el activo): los seis meses completados, cada uno dentro de 900 s, con las
comprobaciones de correr_meses en verde, y de qué estrategia salió la salida (el reajuste o, si no estuvo, la
sustituta con el motivo: `salida_de` del reporte del mes).

Comparación (solo descriptiva, NO decide nada: la receta, N, el corte, la ventana y cuál es la recomendación están
escritos antes): para 202001–202004, los meses cuya clase completa el ensayo, la ganancia en el corte del reajuste (los
meses en que estuvo), de la sustituta (el binario estático de cf01_m25_t10, puntuado todos los meses) y del binario de
cf01_m25 (la v6, de la otra carpeta), de la retrospectiva de cada carpeta. Son cuatro meses, un ensamble por estrategia
y sin σ propio; ±5 M son menos de cinco clientes.

Uso: python -m experimentos.tr01_ensayo --ensayo <carpeta> --v6 <carpeta>   (nombres dentro de RUTAS.entornos)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

MESES = (202001, 202002, 202003, 202004, 202005, 202006)
CON_CLASE = (202001, 202002, 202003, 202004)
LIMITE_S = 900
SALIDA = RAIZ / "resultados" / "tr01_ensayo.json"


def leer(p: Path) -> dict | None:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def ganancias(raiz: Path, mes: int) -> dict:
    """id -> ganancia en su corte, de la retrospectiva del mes (vacío si la clase no está completa)."""
    r = leer(raiz / "registro" / "retrospectiva" / f"{mes}.json") or {}
    return {e["id"]: e["ganancia"] for e in r.get("estrategias", []) if "ganancia" in e}


def resumen(ensayo: Path, v6: Path, secuencia: dict | None = None) -> dict:
    """La verificación de los seis meses y la comparación descriptiva de 202001–202004."""
    meses, comparacion = {}, {}
    for m in MESES:
        rep = leer(ensayo / "diagnosticos" / str(m) / "reporte.json") or {}
        est = leer(ensayo / "registro" / "meses" / f"{m}.json") or {}
        s = rep.get("salida_de") or {}
        meses[str(m)] = {"completado": est.get("estado") == "completado",
                         "total_desde_entrada_s": est.get("total_desde_entrada_s"),
                         "salida_de": s.get("origen"), "estrategia": s.get("estrategia"), "motivo": s.get("motivo"),
                         "jaccard_con_la_sustituta": (s.get("coincidencia_con_la_sustituta") or {}).get("jaccard"),
                         "reajuste": rep.get("reajuste")}
        if m in CON_CLASE:
            g, g6 = ganancias(ensayo, m), ganancias(v6, m)
            comparacion[str(m)] = {"reajuste": g.get(s.get("reajuste")), "sustituta": g.get(s.get("sustituta")),
                                   "v6_cf01_m25": next((v for k, v in g6.items() if k.startswith("binario_")), None),
                                   "salida_de": s.get("origen")}
    verificaciones = {(secuencia or {}).get(str(m), {}).get("ok") for m in MESES} if secuencia else None
    ok = (all(x["completado"] and (x["total_desde_entrada_s"] or LIMITE_S + 1) <= LIMITE_S and x["salida_de"]
              for x in meses.values()) and (verificaciones is None or verificaciones == {True}))
    return {"experimento": "tr01_ensayo", "protocolo": "PLAN_PRUEBAS.md § 47, TR01 (b)",
            "carpetas": {"ensayo": mostrar(ensayo), "v6": mostrar(v6)}, "meses": meses,
            "verificacion_ok": ok, "mes_mas_largo_s": max((x["total_desde_entrada_s"] or 0) for x in meses.values()),
            "meses_con_la_sustituta": [m for m, x in meses.items() if x["salida_de"] == "sustituta"],
            "comparacion_descriptiva": comparacion,
            "salvedad": ("cuatro meses, un solo ensamble por estrategia, sin σ propio; ±5 M son menos de cinco "
                         "clientes. No cambia la receta, N, el corte, la ventana ni cuál es la recomendación.")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ensayo", required=True, help="carpeta (en RUTAS.entornos) del ensayo con cf01_m25_t10_rj")
    ap.add_argument("--v6", required=True, help="carpeta (en RUTAS.entornos) de los mismos meses con cf01_m25")
    ap.add_argument("--secuencia", type=Path, default=RAIZ / "resultados" / "tr01_ensayo_secuencia.json",
                    help="el resumen de correr_meses del ensayo (las comprobaciones de cada mes)")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    sec = leer(a.secuencia)
    por_mes = {str(x["mes"]): x for x in (sec or {}).get("meses", [])} if sec else None
    res = resumen(RUTAS.entornos / a.ensayo, RUTAS.entornos / a.v6, por_mes)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("verificacion_ok", "mes_mas_largo_s", "meses_con_la_sustituta")},
                     ensure_ascii=False))
    print(f"resumen en {mostrar(a.salida)}")
    return 0 if res["verificacion_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
