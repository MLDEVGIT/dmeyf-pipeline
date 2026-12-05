"""Resúmenes de la medición de activar-cf01-m25 (tareas 2.1 y 2.2), los que se versionan en resultados/.

  tiempo   junta las salidas de control_de_tiempo.py (202001 y 202006) -> resultados/activar_tiempo.json
  ensayo   resume la secuencia 202001–202006 de correr_meses           -> resultados/activar_ensayo.json

El ensayo comprueba que el catálogo corre; no compara ni elige (design.md, decisión 5: 2020 no se usa para elegir).
Por eso el resumen se arma con una LISTA BLANCA de campos: verificaciones, segundos, clientes y envíos por mes (los
envíos salen del corte, no de la clase). La secuencia de correr_meses trae además la retrospectiva con la ganancia de
cada mes de 2020; esa queda en la carpeta de ejecución de la VM y no pasa al resumen, ni al repo, ni al bucket.

Sale con 1 si la medición no pasa (algún mes falla o supera el límite), después de escribir el resumen.

Uso: python scripts/resumen_activar.py tiempo --controles a.json b.json --salida resultados/activar_tiempo.json
     python scripts/resumen_activar.py ensayo --ejecucion <carpeta> --salida resultados/activar_ensayo.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LIMITE_S = 900.0   # el de la consigna por mes
MESES_ENSAYO = [202001, 202002, 202003, 202004, 202005, 202006]
CAMPOS_CONTROL = ("mes", "codigo", "pared_s", "limite_s", "sobra_s", "hasta_publicar_s", "ok")
CAMPOS_MES = ("mes", "ok", "checks", "clientes", "envios", "tiempo_total_s", "total_interno_desde_entrada_s")
CAMPOS_CATALOGO = ("nombre", "sha256", "estrategias")


def resumen_tiempo(controles: list[dict], catalogo: str) -> dict:
    meses = {str(c["mes"]): {k: c.get(k) for k in CAMPOS_CONTROL} for c in controles}
    medidos = [m for m in meses.values() if m["pared_s"] is not None]
    pasa = sorted(meses) == ["202001", "202006"] and len(medidos) == len(meses) and all(m["ok"] is True and m["pared_s"] <= LIMITE_S
                                                               for m in medidos)
    return {"catalogo": catalogo, "limite_s": LIMITE_S, "meses": meses,
            "mes_mas_largo_s": max((m["pared_s"] for m in medidos), default=None),
            "sobra_minima_s": min((m["sobra_s"] for m in medidos), default=None), "pasa": pasa}


def resumen_ensayo(secuencia: dict) -> dict:
    meses = [{k: m.get(k) for k in CAMPOS_MES} for m in secuencia.get("meses", [])]
    for m in meses:   # solo los nombres y el valor de cada verificación
        m["checks"] = {k: bool(v) for k, v in (m["checks"] or {}).items()}
    cat = (secuencia.get("preparacion") or {}).get("catalogo") or {}
    seis = [m["mes"] for m in meses] == MESES_ENSAYO
    todos_ok = seis and all(m["ok"] is True and m["checks"] and all(m["checks"].values()) for m in meses)
    tiempos = [m["tiempo_total_s"] for m in meses if m["tiempo_total_s"] is not None]
    bajo_limite = seis and len(tiempos) == len(meses) and all(t <= LIMITE_S for t in tiempos)
    return {"ejecucion": secuencia.get("ejecucion"), "desde": secuencia.get("desde"), "hasta": secuencia.get("hasta"),
            "catalogo": {k: cat.get(k) for k in CAMPOS_CATALOGO},
            "preparacion_s": (secuencia.get("preparacion") or {}).get("pared_s"),
            "reloj": secuencia.get("reloj"), "limite_s": LIMITE_S, "meses": meses,
            "los_seis_meses": seis, "todas_las_verificaciones": todos_ok,
            "mes_mas_largo_s": max(tiempos, default=None), "ningun_mes_sobre_el_limite": bajo_limite,
            "pasa": todos_ok and bajo_limite,
            "nota": "comprueba que corre; sin ganancias: 2020 no se usa para elegir (activar-cf01-m25, decisión 5)"}


def leer(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tiempo")
    t.add_argument("--controles", type=Path, nargs="+", required=True)
    t.add_argument("--catalogo", default="cf01_m25")
    e = sub.add_parser("ensayo")
    e.add_argument("--ejecucion", type=Path, required=True, help="carpeta de la secuencia (lee pruebas/secuencia_*.json)")
    for p in (t, e):
        p.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "tiempo":   # un control que no llegó a escribir su salida cuenta como no pasado
        controles = [leer(p) if p.exists() and p.stat().st_size else {"mes": p.stem.rsplit("_", 1)[-1], "ok": False}
                     for p in a.controles]
        out = resumen_tiempo(controles, a.catalogo)
    else:   # si correr_meses murió antes de escribir la secuencia, igual queda un resumen (que no pasa)
        sec = a.ejecucion / "pruebas" / f"secuencia_{MESES_ENSAYO[0]}_{MESES_ENSAYO[-1]}.json"
        out = resumen_ensayo(leer(sec)) if sec.is_file() else {
            **resumen_ensayo({}), "ejecucion": str(a.ejecucion),
            "motivo": "correr_meses terminó sin escribir la secuencia: la causa está en el log de la VM"}
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "meses"}, ensure_ascii=False))
    return 0 if out["pasa"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
