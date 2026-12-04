"""Equivalencia del reajuste con el pliegue (reajuste-mensual, tarea 8.1): el reajuste de 201909, hecho con el código
de la corrida, tiene que dar los modelos del pliegue que valida 201909 (train 201903–201907) que fabricó la fábrica
para R01, con las mismas semillas. Se compara el sha256 de cada modelo; si alguno difiere, la diferencia máxima de
puntaje (por semilla y del ensamble) sobre las variables guardadas del mes anterior.

Pasos (sin correr ningún mes del pipeline y sin leer ninguna clase: la etiqueta sale de la presencia):
  1. carpeta de ejecución nueva con el catálogo con reajuste e historia hasta el mes anterior (preparar_ejecucion,
     que guarda features/ de los meses de la ventana);
  2. el mes tipado («actual») se toma de la historia de 2019 (RUTAS.historico_2019);
  3. reajuste.entrenar(carpeta, mes, actual): ventana, variables, etiqueta y modelos como en la corrida;
  4. comparación con <pliegue>/estrategias_<catálogo del pliegue>.json y sus modelos.

Uso: python scripts/equivalencia_reajuste.py --pliegue /srv/datos/pliegues/201909/cf01 [--mes 201909]
                                             [--catalogo cf01_rj] [--salida resultados/reajuste_equivalencia.json]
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
import duckdb  # noqa: E402
import lightgbm as lgb  # noqa: E402
import numpy as np  # noqa: E402

from pipeline_competencia02 import reajuste as R  # noqa: E402
from pipeline_competencia02.comun import HILOS, anterior, sha256  # noqa: E402
from pipeline_competencia02.config import RUTAS, mostrar  # noqa: E402

SALIDA = RAIZ / "resultados" / "reajuste_equivalencia.json"


def mes_tipado(env: Path, mes: int, historico: Path) -> Path:
    """El mes `mes` de la historia de 2019, como lo deja la validación de la corrida: tmp/equivalencia/foto_mes=…"""
    destino = env / "tmp" / "equivalencia" / f"foto_mes={mes}.parquet"
    destino.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    try:
        con.execute(f"COPY (SELECT * FROM read_parquet('{Path(historico).as_posix()}') WHERE foto_mes = {mes} "
                    f"ORDER BY numero_de_cliente) TO '{destino.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    finally:
        con.close()
    return destino


def comparar(env: Path, mes: int, actual: Path, pliegue: Path, catalogo_pliegue: str = "cf01",
             hilos: int = HILOS) -> dict:
    """Reajusta `mes` en la carpeta `env` y compara con los modelos del binario de `pliegue` de las mismas semillas."""
    man = R.entrenar(env, mes, actual, hilos=hilos, entrada_sha256="equivalencia: sin archivo de entrada")
    fab = json.loads((pliegue / f"estrategias_{catalogo_pliegue}.json").read_text(encoding="utf-8"))
    (binario,) = [e for e in fab["estrategias"] if e["objetivo"] == "binary"]
    del_pliegue = {m["semilla"]: m for m in binario["modelos"]}
    meses_pliegue = (fab.get("fabrica") or {}).get("meses")
    out = {"mes": mes, "ventana_reajuste": man["ventana"], "train_pliegue": meses_pliegue,
           "misma_ventana": meses_pliegue is not None and [int(m) for m in meses_pliegue] == man["ventana"],
           "filas": man["filas"], "positivos": man["positivos"], "hilos": hilos, "entorno": man["entorno"],
           "reajuste_s": man["segundos"], "carga_s": man["carga_s"], "pico_memoria_mb": man.get("pico_memoria_mb"),
           "entrenar_s": [m["entrenar_s"] for m in man["modelos"]], "modelos": []}
    con = duckdb.connect()
    try:   # variables de un mes guardado, para medir la diferencia de puntaje si las huellas no coinciden
        pred = [c for c, *_ in con.execute(
            f"DESCRIBE SELECT * FROM read_parquet('{R.ruta_variables(env, anterior(mes)).as_posix()}')").fetchall()
            if c not in ("numero_de_cliente", "foto_mes")]
        X = con.execute("SELECT " + ", ".join(f'CAST("{c}" AS DOUBLE)' for c in pred) + " FROM read_parquet("
                        f"'{R.ruta_variables(env, anterior(mes)).as_posix()}') ORDER BY numero_de_cliente").fetchnumpy()
        X = np.column_stack([np.asarray(X[k], dtype="float64") for k in X])
    finally:
        con.close()
    p_rj, p_pl = [], []
    for m in man["modelos"]:
        otro = del_pliegue.get(m["semilla"])
        if otro is None:
            raise SystemExit(f"el pliegue no tiene la semilla {m['semilla']}")
        archivo_pl = pliegue / otro["archivo"]
        if sha256(archivo_pl) != otro["sha256"]:
            raise SystemExit(f"{archivo_pl}: no tiene el sha256 de su manifiesto")
        a = lgb.Booster(model_file=str(env / R.CARPETA / m["archivo"])).predict(X, num_threads=hilos)
        b = lgb.Booster(model_file=str(archivo_pl)).predict(X, num_threads=hilos)
        p_rj.append(a)
        p_pl.append(b)
        out["modelos"].append({"semilla": m["semilla"], "sha256_reajuste": m["sha256"],
                               "sha256_pliegue": otro["sha256"], "igual": m["sha256"] == otro["sha256"],
                               "diferencia_maxima_de_puntaje": float(np.abs(a - b).max())})
    out["todos_iguales"] = all(m["igual"] for m in out["modelos"])
    out["diferencia_maxima_de_puntaje"] = max(m["diferencia_maxima_de_puntaje"] for m in out["modelos"])
    out["diferencia_maxima_del_ensamble"] = float(np.abs(np.mean(p_rj, axis=0) - np.mean(p_pl, axis=0)).max())
    out["puntuado_con"] = f"features/{anterior(mes)}.parquet ({len(X)} clientes)"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pliegue", type=Path, required=True, help="carpeta del pliegue: <dir>/201909/cf01")
    ap.add_argument("--mes", type=int, default=201909)
    ap.add_argument("--catalogo", default="cf01_rj", help="catálogo con reajuste para la carpeta de ejecución")
    ap.add_argument("--catalogo-pliegue", default="cf01")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    nombre = f"equivalencia_{a.mes}_{time.strftime('%Y%m%dT%H%M%S')}"
    t = time.perf_counter()
    subprocess.run([sys.executable, "-m", "pipeline_competencia02.preparar_ejecucion", "--nombre", nombre, "--hasta",
                    str(anterior(a.mes)), "--catalogo", a.catalogo], cwd=RAIZ, check=True)
    env = RUTAS.entornos / nombre
    cfg = json.loads((env / "entorno.json").read_text(encoding="utf-8"))
    r = comparar(env, a.mes, mes_tipado(env, a.mes, RUTAS.historico_2019), a.pliegue.resolve(), a.catalogo_pliegue)
    r.update({"carpeta": mostrar(env), "preparar_s": round(time.perf_counter() - t - r["reajuste_s"], 1),
              "guardar_variables": cfg["catalogo"]["reajuste"]["variables"]})
    a.salida.write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: r[k] for k in ("todos_iguales", "misma_ventana", "diferencia_maxima_de_puntaje",
                                        "diferencia_maxima_del_ensamble", "reajuste_s", "pico_memoria_mb")}))
    print(f"resumen en {mostrar(a.salida)}")
    return 0 if r["misma_ventana"] else 1


if __name__ == "__main__":
    sys.exit(main())
