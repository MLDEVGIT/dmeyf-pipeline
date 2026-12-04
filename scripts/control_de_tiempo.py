"""Control de tiempo (tarea 6.11): procesa un mes completo en una carpeta nueva y falla si tarda más que el límite
de la consigna (900 s por mes) e informa cuántos segundos sobran. Pensado para la VM, con el catálogo de la
clase. Para comparar el mes 6 con el mes 1 del ensayo, mirar `tiempos_internos` de la secuencia (docs/tiempos.md).
Con un catálogo con reajuste (cf01_rj) informa además cuánto tardó la etapa de reajuste y si quedó disponible.

Uso: python scripts/control_de_tiempo.py --catalogo <estrategias_cf01.json> [--mes 202001] [--limite 900]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from pipeline_competencia02.comun import anterior  # noqa: E402
from pipeline_competencia02.config import RUTAS  # noqa: E402
from pipeline_competencia02.correr_meses import insumo  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--catalogo", required=True)
    ap.add_argument("--mes", type=int, default=202001)
    ap.add_argument("--limite", type=float, default=900.0, help="límite de la consigna en segundos (900)")
    a = ap.parse_args(argv)
    nombre = f"control_tiempo_{a.mes}_{time.strftime('%Y%m%dT%H%M%S')}"
    subprocess.run([sys.executable, "-m", "pipeline_competencia02.preparar_ejecucion", "--nombre", nombre, "--hasta",
                    str(anterior(a.mes)), "--catalogo", a.catalogo], cwd=RAIZ, check=True, stdout=subprocess.DEVNULL)
    env = RUTAS.entornos / nombre
    t = time.perf_counter()
    rc = subprocess.run([sys.executable, "-m", "pipeline_competencia02.mensual", "--ejecucion", str(env), "--mes",
                         str(a.mes), "--copiar-desde", str(insumo(a.mes))], cwd=RAIZ,
                        stdout=subprocess.DEVNULL).returncode
    pared = round(time.perf_counter() - t, 1)
    rep = json.loads((env / "diagnosticos" / str(a.mes) / "reporte.json").read_text(encoding="utf-8"))
    ok = rc == 0 and pared <= a.limite
    out = {"mes": a.mes, "codigo": rc, "pared_s": pared, "limite_s": a.limite, "sobra_s": round(a.limite - pared, 1),
           "hasta_publicar_s": rep["tiempos"]["total_hasta_publicacion_s"], "ok": ok}
    if rep.get("reajuste"):   # catálogo con reajuste: cuánto tardó la etapa y si la estrategia estuvo disponible
        out["reajuste"] = {**rep["reajuste"], "etapa_s": rep["tiempos"].get("reajuste_s")}
    print(json.dumps(out, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
