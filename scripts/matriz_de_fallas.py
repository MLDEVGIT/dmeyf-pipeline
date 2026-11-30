"""Matriz de fallas (tarea 6.2): para cada etapa de la corrida, una que muere durante la etapa y otra que lanza un
error; después se reintenta. En cada caso se comprueba que lo publicado es todo o nada, que el registro tiene los dos
intentos con sus estados y que la salida final tiene el sha256 de una corrida sin fallas.

Con la muestra chica y el Postgres local (un esquema por caso):
  DMEYF_CONFIG=<muestra>/config.toml DMEYF_PG_URL=postgresql://dmeyf:dmeyf@localhost:5433/dmeyf \\
      python scripts/matriz_de_fallas.py --catalogo <modelos>/estrategias_tc01.json [--salida resultados/…json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from pipeline_competencia02 import registro as R  # noqa: E402
from pipeline_competencia02.config import RUTAS  # noqa: E402
from pipeline_competencia02.correr_meses import insumo  # noqa: E402
from pipeline_competencia02.mensual import ETAPAS  # noqa: E402

MES = 202001


def sha(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def publicado(env: Path) -> dict:
    return {"salida": (env / "output" / f"churn_{MES}.csv").exists(),
            "historia": (env / "historia" / f"foto_mes={MES}.parquet").exists(),
            "diagnostico": (env / "diagnosticos" / str(MES)).exists()}


def correr(env: Path, origen: Path, falla: str | None) -> int:
    entorno = {k: v for k, v in os.environ.items() if k != "PIPELINE_C02_FALLA"}
    if falla:
        entorno["PIPELINE_C02_FALLA"] = falla
    return subprocess.run([sys.executable, "-m", "pipeline_competencia02.mensual", "--ejecucion", str(env), "--mes",
                           str(MES), "--copiar-desde", str(origen)], cwd=RAIZ, env=entorno,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


def caso(catalogo: str, etapa: str, modo: str, origen: Path, referencia: str | None) -> dict:
    nombre = f"matriz_{modo}_{etapa}"
    esquema = f"pruebas_{nombre}"
    con = R.conectar()
    cur = con.cursor()
    cur.execute(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
    con.commit()
    R.migrar(con, esquema)
    env = RUTAS.entornos / nombre
    if env.exists():
        import shutil
        shutil.rmtree(env)
    subprocess.run([sys.executable, "-m", "pipeline_competencia02.preparar_ejecucion", "--nombre", nombre, "--hasta",
                    "201912", "--catalogo", catalogo, "--registro", esquema], cwd=RAIZ, check=True,
                   stdout=subprocess.DEVNULL)
    rc1 = correr(env, origen, f"{modo}_en_{etapa}")
    pub1 = publicado(env)
    rc2 = correr(env, origen, None)
    R.usar_esquema(con, esquema)
    cur.execute("SELECT estado, codigo_salida FROM corrida WHERE mes = %s ORDER BY id", (MES,))
    intentos = [list(f) for f in cur.fetchall()]
    con.close()
    todo_o_nada = len(set(pub1.values())) == 1
    salida = sha(env / "output" / f"churn_{MES}.csv")
    return {"etapa": etapa, "modo": modo, "codigo_falla": rc1, "publicado_tras_la_falla": pub1,
            "todo_o_nada": todo_o_nada, "codigo_reintento": rc2, "intentos": intentos,
            "salida_igual_a_sin_fallas": salida == referencia,
            "ok": todo_o_nada and rc1 in (2, 3) and rc2 == 0 and len(intentos) == 2
                  and intentos[0][0] in ("fallida", "interrumpida") and intentos[1][0] == "completada"
                  and salida == referencia}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--catalogo", required=True)
    ap.add_argument("--referencia", default=str(RAIZ / "resultados" / "l01_linea_de_base_muestra_tc01.json"))
    ap.add_argument("--salida", type=Path)
    a = ap.parse_args(argv)
    referencia = json.loads(Path(a.referencia).read_text())["sha256"][f"output/churn_{MES}.csv"]
    origen = insumo(MES)
    filas = []
    for e in ETAPAS:
        for modo in ("error", "muerte"):
            r = caso(a.catalogo, e.nombre, modo, origen, referencia)
            filas.append(r)
            print(f"{e.nombre:22s} {modo:7s} falla={r['codigo_falla']} publicado={r['publicado_tras_la_falla']} "
                  f"reintento={r['codigo_reintento']} intentos={r['intentos']} -> {'OK' if r['ok'] else 'MAL'}",
                  flush=True)
    res = {"mes": MES, "casos": filas, "ok": all(f["ok"] for f in filas)}
    if a.salida:
        a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("resultado:", "OK" if res["ok"] else "MAL")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
