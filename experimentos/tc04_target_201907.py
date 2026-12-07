"""TC04 — clase de 201907 con la regla versión 2, para los pliegues (PLAN_PRUEBAS.md § 35).

201907 no está en el target versión 2 (experimentos/tc01_target_2019): era el «hueco» entre el train y el desarrollo.
Con pliegues es train del que valida 201909 y validación del suyo, así que necesita clase. Va en un archivo aparte
(RUTAS.target_2019_jul) para no cambiar el target versionado, cuyo sha256 está escrito en los catálogos.

La clase sale de la presencia de clientes en 201908 y 201909 (evaluacion/target.py). Comprobaciones (si alguna falla
no se publica nada):
  1. las dos implementaciones de la regla coinciden fila a fila: SQL (sql_etiquetas) y numpy (etiquetar);
  2. las mismas claves que la historia en 201907, sin clase nula.
Salida (no se sobrescribe): RUTAS.target_2019_jul (numero_de_cliente, foto_mes, clase_ternaria) y un .json de
procedencia al lado, con el conteo por clase.

La clase de 201910 (quinto pliegue, PLAN_PRUEBAS.md § 47) se escribe igual, con `escribir_clase`, desde
experimentos/tc05_target_201910.

Uso: python -m experimentos.tc04_target_201907
"""
from __future__ import annotations

import json
import os
import sys

import duckdb
import numpy as np

from evaluacion import particiones as P
from evaluacion import target as T
from pipeline_competencia02.config import RUTAS, mostrar

MES = P.MES_APARTE


def main() -> int:
    return escribir_clase(MES, RUTAS.target_2019_jul, RUTAS.historico_2019,
                          "TC04: clase de 201907 (regla versión 2), para los pliegues", "PLAN_PRUEBAS.md § 35")


def escribir_clase(mes: int, destino, historia, experimento: str, protocolo: str) -> int:
    """La clase versión 2 de mes desde la presencia en `historia` (mes+1 y mes+2), en `destino` (no se sobrescribe),
    con las dos comprobaciones del encabezado y el .json de procedencia al lado."""
    if destino.exists():
        raise SystemExit(f"{destino} ya existe; no se sobrescribe")
    con = duckdb.connect()
    con.execute(f"CREATE TEMP TABLE pres AS SELECT DISTINCT numero_de_cliente, foto_mes "
                f"FROM read_parquet('{historia.as_posix()}')")
    meses_fuente = {m for (m,) in con.execute("SELECT DISTINCT foto_mes FROM pres").fetchall()}
    falta = [P.mes_mas(mes, k) for k in (0, 1, 2) if P.mes_mas(mes, k) not in meses_fuente]
    if falta:
        raise SystemExit(f"{mes}: faltan {falta} en la fuente; la clase no sería definitiva")
    con.execute("CREATE TEMP TABLE nuevo AS SELECT * FROM (" + T.sql_etiquetas("pres", [mes]) + ")")
    r = con.execute("SELECT numero_de_cliente, clase_ternaria FROM nuevo ORDER BY numero_de_cliente").fetchnumpy()
    cli, clase = np.asarray(r["numero_de_cliente"]), np.asarray(r["clase_ternaria"]).astype(str)

    def presentes(k):
        return con.execute(f"SELECT numero_de_cliente FROM pres WHERE foto_mes = {P.mes_mas(mes, k)}"
                           ).fetchnumpy()["numero_de_cliente"]

    alt = T.etiquetar(np.isin(cli, presentes(1)), np.isin(cli, presentes(2)))
    checks = {"sql_igual_numpy": bool(np.array_equal(clase, alt.astype(str))),
              "mismas_claves_que_la_historia_y_sin_nulos": bool(
                  np.array_equal(cli, np.sort(presentes(0))) and not (clase == "None").any())}
    conteo = {c: int((clase == c).sum()) for c in T.CLASES}
    if not all(checks.values()) or sum(conteo.values()) != len(cli):
        raise SystemExit(f"comprobaciones fallidas: {checks}, conteo {conteo} de {len(cli)}")
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + f".tmp-{os.getpid()}")
    con.execute(f"COPY (SELECT numero_de_cliente, foto_mes, clase_ternaria FROM nuevo ORDER BY numero_de_cliente) "
                f"TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    con.close()
    os.rename(tmp, destino)
    rep = {"experimento": experimento, "protocolo": protocolo,
           "regla": T.REGLA, "mes": mes, "fuente_presencia": mostrar(historia), "conteo": conteo,
           "checks": checks, "salida": {"archivo": mostrar(destino), "filas": int(len(cli))}}
    destino.with_suffix(".json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("conteo", "checks", "salida")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
