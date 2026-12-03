"""TC03 — etiqueta BAJA+3 de 201903–201905, solo para entrenar (cambio peso-de-baja3, PLAN_PRUEBAS.md § 33).

BAJA+3 de un cliente del mes t: está en t+1 y en t+2 y falta en t+3 (evaluacion/target.etiquetar_b3). Es CONTINUA en
el target versión 2 y es BAJA+2 de t+1. No es una cuarta clase: la clase ternaria, la evaluación y la corrida no
cambian; la fábrica lee este archivo solo si el catálogo declara `baja3`.

Meses: evaluacion.particiones.MESES_BAJA3 (201903–201905), comprobados contra el horizonte (la etiqueta de M necesita
M+3, que no pasa de último mes de train + 2 = 201908). 201906 no lleva BAJA+3. La presencia sale de las claves
(numero_de_cliente, foto_mes) de la historia de 2019 (RUTAS.historico_2019); el target versión 2 (RUTAS.target_2019_v2,
de experimentos/tc01_target_2019) se lee con particiones.leer_target para las comprobaciones.

Comprobaciones (todas deben dar verdadero; si no, no se publica nada):
  1. las dos implementaciones coinciden fila a fila: SQL (sql_etiquetas_b3) y numpy (etiquetar_b3);
  2. mismas claves que el target versión 2 en cada mes, sin nulos;
  3. toda BAJA+3 es CONTINUA en el target versión 2;
  4. la regla vista desde el mes siguiente: cada BAJA+3 de t es BAJA+2 de t+1 en la versión 2 y, al revés, todo
     BAJA+2 de t+1 que estaba en t y era CONTINUA es BAJA+3 de t.
Si la población es la del resumen versionado (mismas filas por mes), además los conteos por mes son iguales.

Salida (no se sobrescribe): RUTAS.target_2019_b3 (numero_de_cliente, foto_mes, baja3 booleano, todas las filas de
201903–201905) y un .json de procedencia al lado. resultados/tc03_target_b3.json (sha256 y conteos por mes, lo que el
catálogo copia en `baja3`) se reescribe solo con --actualizar-resumen.

Uso: python -m experimentos.tc03_target_b3 [--actualizar-resumen]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import duckdb
import numpy as np

from evaluacion import particiones as P
from evaluacion import target as T
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

MESES = list(P.comprobar_meses_baja3(P.MESES_BAJA3))
RESUMEN = RAIZ / "resultados" / "tc03_target_b3.json"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Etiqueta BAJA+3 de 201903–201905 (solo para entrenar).")
    ap.add_argument("--actualizar-resumen", action="store_true", help=f"reescribir {mostrar(RESUMEN)}")
    a = ap.parse_args(argv)
    destino = RUTAS.target_2019_b3
    if destino.exists():
        raise SystemExit(f"{destino} ya existe; no se sobrescribe")
    t0 = time.perf_counter()
    con = duckdb.connect()
    con.execute(f"CREATE TEMP TABLE pres AS SELECT DISTINCT numero_de_cliente, foto_mes "
                f"FROM read_parquet('{RUTAS.historico_2019.as_posix()}')")
    meses_fuente = [m for (m,) in con.execute("SELECT DISTINCT foto_mes FROM pres ORDER BY 1").fetchall()]
    for m in MESES:
        falta = [P.mes_mas(m, k) for k in (1, 2, 3) if P.mes_mas(m, k) not in meses_fuente]
        if falta:
            raise SystemExit(f"{m}: faltan {falta} en la fuente; la etiqueta BAJA+3 no sería definitiva")

    # 1. dos implementaciones
    con.execute("CREATE TEMP TABLE b3 AS " + T.sql_etiquetas_b3("pres", MESES))
    r = con.execute("SELECT numero_de_cliente, foto_mes, baja3 FROM b3 ORDER BY foto_mes, numero_de_cliente"
                    ).fetchnumpy()
    cli, mes, sql = np.asarray(r["numero_de_cliente"]), np.asarray(r["foto_mes"]), np.asarray(r["baja3"], bool)
    presentes = {m: np.sort(con.execute(f"SELECT numero_de_cliente FROM pres WHERE foto_mes = {m}").fetchnumpy()[
        "numero_de_cliente"]) for m in meses_fuente}
    alt = np.zeros(len(cli), bool)
    for m in MESES:
        i = mes == m
        alt[i] = T.etiquetar_b3(*(np.isin(cli[i], presentes[P.mes_mas(m, k)]) for k in (1, 2, 3)))
    checks = {"sql_igual_numpy": bool(np.array_equal(sql, alt))}

    # 2–4. contra el target versión 2 (lectura controlada por particiones)
    meses_v2 = sorted({*MESES, *(P.mes_mas(m, 1) for m in MESES)})
    con.register("v2", P.leer_target(con, RUTAS.target_2019_v2.as_posix(), meses_v2).df())
    lista = ", ".join(map(str, MESES))
    sin_par = con.execute(f"""
        SELECT (SELECT count(*) FROM (SELECT * FROM v2 WHERE foto_mes IN ({lista})) v
                ANTI JOIN b3 USING (numero_de_cliente, foto_mes)),
               (SELECT count(*) FROM b3 ANTI JOIN v2 USING (numero_de_cliente, foto_mes)),
               (SELECT count(*) FROM b3 WHERE baja3 IS NULL)""").fetchone()
    checks["mismas_claves_que_el_target_v2_sin_nulos"] = sin_par == (0, 0, 0)
    no_continua = con.execute("SELECT count(*) FROM b3 JOIN v2 USING (numero_de_cliente, foto_mes) "
                              "WHERE b3.baja3 AND v2.clase_ternaria <> 'CONTINUA'").fetchone()[0]
    checks["toda_baja3_es_continua_en_v2"] = no_continua == 0
    # t+1 de cada fila de b3, como período (foto_mes // 100 · 12 + foto_mes % 100)
    con.execute("""CREATE TEMP VIEW sig AS SELECT numero_de_cliente, foto_mes AS mes_sig, clase_ternaria AS clase_sig,
                   (foto_mes // 100) * 12 + foto_mes % 100 AS per FROM v2""")
    b3_no_baja2_sig, baja2_sig_no_b3 = con.execute(f"""
        WITH b AS (SELECT b3.*, v2.clase_ternaria AS clase, (b3.foto_mes // 100) * 12 + b3.foto_mes % 100 AS per
                   FROM b3 JOIN v2 USING (numero_de_cliente, foto_mes))
        SELECT count(*) FILTER (WHERE b.baja3 AND coalesce(s.clase_sig, '') <> 'BAJA+2'),
               count(*) FILTER (WHERE NOT b.baja3 AND b.clase = 'CONTINUA' AND s.clase_sig = 'BAJA+2')
        FROM b LEFT JOIN sig s ON s.numero_de_cliente = b.numero_de_cliente AND s.per = b.per + 1""").fetchone()
    checks["baja3_de_t_es_baja2_de_t_mas_1_y_al_reves"] = (b3_no_baja2_sig, baja2_sig_no_b3) == (0, 0)

    conteo = {str(m): {"filas": int((mes == m).sum()), "baja3": int(sql[mes == m].sum())} for m in MESES}
    positivas = dict(con.execute(f"SELECT foto_mes, count(*) FROM v2 WHERE foto_mes IN ({lista}) "
                                 "AND clase_ternaria <> 'CONTINUA' GROUP BY 1").fetchall())
    for m in MESES:
        conteo[str(m)]["baja1_y_baja2"] = int(positivas.get(m, 0))
        conteo[str(m)]["baja3_sobre_positivas"] = (round(conteo[str(m)]["baja3"] / positivas[m], 4)
                                                   if positivas.get(m) else None)
    rep = {"experimento": "TC03: etiqueta BAJA+3 (solo para entrenar)", "protocolo": "PLAN_PRUEBAS.md § 33",
           "inicio": time.strftime("%Y-%m-%dT%H:%M:%S"), "regla": T.REGLA_B3, "meses": MESES,
           "meses_no": {"201906": "su etiqueta necesita 201909, después de 201908 (último mes de train + 2)"},
           "fuente_presencia": {"archivo": mostrar(RUTAS.historico_2019), "sha256": sha256(RUTAS.historico_2019)},
           "target_v2": {"archivo": mostrar(RUTAS.target_2019_v2), "sha256": sha256(RUTAS.target_2019_v2)},
           "codigo": {"evaluacion/target.py": sha256(RAIZ / "evaluacion" / "target.py"),
                      "experimentos/tc03_target_b3.py": sha256(Path(__file__))},
           "conteo": conteo, "checks": checks}
    if RESUMEN.exists():   # solo si es la misma población; con la muestra chica los conteos son otros
        versionado = json.loads(RESUMEN.read_text(encoding="utf-8"))
        if {m: v["filas"] for m, v in versionado["conteo"].items()} == {m: v["filas"] for m, v in conteo.items()}:
            checks["conteo_igual_al_resumen_versionado"] = versionado["conteo"] == conteo
    if not all(checks.values()):
        print(json.dumps(rep, indent=1, ensure_ascii=False))
        raise SystemExit(f"comprobaciones fallidas: {[k for k, v in checks.items() if not v]}")

    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + f".tmp-{os.getpid()}")
    con.execute(f"COPY (SELECT numero_de_cliente, foto_mes, baja3 FROM b3 ORDER BY foto_mes, numero_de_cliente) "
                f"TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    con.close()
    os.rename(tmp, destino)
    rep["salida"] = {"archivo": mostrar(destino), "sha256": sha256(destino), "filas": int(len(cli))}
    rep["segundos"] = round(time.perf_counter() - t0, 1)
    texto = json.dumps(rep, indent=2, ensure_ascii=False) + "\n"
    destino.with_suffix(".json").write_text(texto, encoding="utf-8", newline="\n")
    if a.actualizar_resumen:
        RESUMEN.write_text(texto, encoding="utf-8", newline="\n")
    print(json.dumps({k: rep[k] for k in ("conteo", "checks", "salida", "segundos")}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
