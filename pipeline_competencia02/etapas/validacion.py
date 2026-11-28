"""Validación: lee el CSV del mes con DuckDB, lo tipa con las reglas de 02 y lo contrasta con el esquema y la historia
de la carpeta de ejecución. Abre la conexión de DuckDB que usan las etapas siguientes (ctx.datos["con"])."""
from __future__ import annotations

import csv
from pathlib import Path

import duckdb

from .. import incidentes as I
from ..comun import HILOS, Entorno, anterior
from ..features import q

INT_RE = r"-?[0-9]+"   # mismas reglas de tipado que experimento_sampling/02
MAX_EXACTO = 2**53
LOTE_COLUMNAS = 50


def agregar(con, tabla: str, exprs: list[str]) -> list:
    out = []
    for i in range(0, len(exprs), LOTE_COLUMNAS):
        out.extend(con.execute(f"SELECT {', '.join(exprs[i:i + LOTE_COLUMNAS])} FROM {tabla}").fetchone())
    return out


def validar_entrada(con, env: Entorno, csv_path: Path, mes: int, trabajo: Path, rep: dict,
                    pol: I.Politica) -> tuple[list[str], dict, Path]:
    esquema = {c: t for c, t in env.cfg["esquema_crudo"]}
    with open(env.leer(csv_path), encoding="utf-8", newline="") as f:
        cab = next(csv.reader(f))

    # Esquema: faltantes, adicionales, repetidas, targets y orden se diagnostican por separado
    diag = I.diagnosticar_esquema(cab, list(esquema))
    rep["esquema"] = diag
    if diag["repetidas"]:
        pol.registrar("columnas_repetidas", diag["repetidas"])
    if diag["targets"]:
        pol.registrar("columnas_de_target", diag["targets"])
    if diag["faltantes"]:
        pol.registrar("columnas_faltantes", diag["faltantes"])
    if [c for c in diag["adicionales"] if c not in diag["targets"]]:
        pol.registrar("columnas_adicionales", [c for c in diag["adicionales"] if c not in diag["targets"]])
    if diag["orden_distinto"]:
        pol.registrar("orden_de_columnas_distinto", diag["columnas_fuera_de_orden"],
                      "las columnas comunes aparecen en otro orden relativo")
    pol.cortar_si_rechazo()
    if not diag["identico"]:
        # Sólo se llega acá si la política advierte en vez de rechazar: no hay normalización de esquema
        raise RuntimeError("el esquema difiere y no hay normalización implementada; configure la regla para rechazar")

    varchar = "{" + ", ".join(f"'{c}': 'VARCHAR'" for c in cab) + "}"
    con.execute(f"CREATE TEMP TABLE crudo AS SELECT * FROM read_csv('{env.leer(csv_path)}', header=true, "
                f"nullstr='', auto_detect=false, columns={varchar})")
    n = con.execute("SELECT count(*) FROM crudo").fetchone()[0]
    if n == 0:
        pol.registrar("entrada_vacia", detalle="0 filas")
        pol.cortar_si_rechazo()

    # Valores tipables con las reglas de 02 (sin redondeos silenciosos)
    def invalido(c: str) -> str:
        dbl = f"try_cast({q(c)} AS DOUBLE)"
        if esquema[c] == "DOUBLE":
            return f"count(*) FILTER (WHERE {q(c)} IS NOT NULL AND {dbl} IS NULL)"
        entero_real = f"coalesce({dbl} = trunc({dbl}) AND abs({dbl}) <= {MAX_EXACTO}, false)"
        literal = f"(regexp_full_match({q(c)}, '{INT_RE}') AND try_cast({q(c)} AS BIGINT) IS NOT NULL)"
        return f"count(*) FILTER (WHERE {q(c)} IS NOT NULL AND NOT {literal} AND NOT {entero_real})"

    inval = dict(zip(cab, agregar(con, "crudo", [invalido(c) for c in cab])))
    inval = {c: int(v) for c, v in inval.items() if v}
    if inval:
        pol.registrar("valores_no_tipables", list(inval), inval)
        pol.cortar_si_rechazo()

    def cast(c: str) -> str:
        if esquema[c] == "DOUBLE":
            return f"CAST({q(c)} AS DOUBLE) AS {q(c)}"
        return (f"CASE WHEN regexp_full_match({q(c)}, '{INT_RE}') THEN CAST({q(c)} AS BIGINT) "
                f"ELSE CAST(CAST({q(c)} AS DOUBLE) AS BIGINT) END AS {q(c)}")

    # El mes tipado va a Parquet, como el histórico que usó 04; así src es un único read_parquet
    actual_pq = trabajo / f"foto_mes={mes}.parquet"
    con.execute(f"COPY (SELECT {', '.join(cast(c) for c in cab)} FROM crudo) TO '{actual_pq.as_posix()}' "
                f"(FORMAT parquet, COMPRESSION zstd)")
    con.execute(f"CREATE VIEW actual AS SELECT * FROM read_parquet('{env.leer(actual_pq)}')")
    no_literales = sum(agregar(con, "crudo", [
        f"count(*) FILTER (WHERE {q(c)} IS NOT NULL AND NOT regexp_full_match({q(c)}, '{INT_RE}'))"
        for c in cab if esquema[c] == "BIGINT"]))
    con.execute("DROP TABLE crudo")

    nulos_k, n_cli, meses = con.execute(
        "SELECT count(*) FILTER (WHERE numero_de_cliente IS NULL OR foto_mes IS NULL), "
        "count(DISTINCT numero_de_cliente), list(DISTINCT foto_mes) FROM actual").fetchone()
    hist_files = sorted((env.raiz / "historia").glob("foto_mes=*.parquet"))
    hist_meses = sorted(int(p.stem.split("=")[1]) for p in hist_files)
    contenido = con.execute(
        f"SELECT list(DISTINCT foto_mes ORDER BY foto_mes) FROM read_parquet({[env.leer(p) for p in hist_files]})"
    ).fetchone()[0]
    tipos_hist = {c: t for c, t, *_ in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet({[env.leer(p) for p in hist_files]})").fetchall()}
    checks = {
        "filas_mayor_a_cero": n > 0,
        "claves_no_nulas": nulos_k == 0,
        "numero_de_cliente_unico": n_cli == n,
        "mes_unico_igual_al_pedido": sorted(meses) == [mes],
        "historia_nombres_igual_contenido": contenido == hist_meses,
        "historia_sin_meses_iguales_o_posteriores": all(m < mes for m in hist_meses),
        "historia_termina_en_mes_anterior": bool(hist_meses) and hist_meses[-1] == anterior(mes),
        "esquema_historia_igual_entrada": tipos_hist == esquema,
    }
    rep["validacion"] = {"filas": int(n), "clientes": int(n_cli), "meses_en_entrada": sorted(meses),
                         "historia_meses": hist_meses, "enteros_no_literales": int(no_literales),
                         "checks": checks}
    if nulos_k:
        pol.registrar("claves_nulas", detalle=f"{nulos_k} filas con clave nula")
    if n_cli != n:
        pol.registrar("claves_duplicadas", ["numero_de_cliente"], f"{n - n_cli} filas repetidas")
    if sorted(meses) != [mes]:
        pol.registrar("mes_distinto_del_pedido", detalle=f"foto_mes en la entrada {sorted(meses)}, pedido {mes}")
    if not (checks["historia_sin_meses_iguales_o_posteriores"] and checks["historia_termina_en_mes_anterior"]):
        pol.registrar("mes_fuera_de_secuencia",
                      detalle=f"historia {hist_meses[:1]}...{hist_meses[-1:]}; se esperaba que terminara en "
                              f"{anterior(mes)} y no tuviera meses >= {mes}")
    if not (checks["historia_nombres_igual_contenido"] and checks["esquema_historia_igual_entrada"]):
        pol.registrar("historia_inconsistente", detalle={k: checks[k] for k in
                                                         ("historia_nombres_igual_contenido",
                                                          "esquema_historia_igual_entrada")})
    pol.cortar_si_rechazo()
    return [env.leer(p) for p in hist_files], esquema, actual_pq



def correr(ctx) -> dict:
    d = ctx.datos
    con = duckdb.connect()
    d["con"] = con
    con.execute(f"SET threads = {HILOS}")
    con.execute("SET memory_limit = '4GB'")
    con.execute("SET preserve_insertion_order = true")
    con.execute(f"SET temp_directory = '{(d['trabajo'] / 'duckdb').as_posix()}'")
    hist, esquema, actual_pq = validar_entrada(con, d["env"], d["entrada"], ctx.mes, d["trabajo"], d["rep"], d["pol"])
    return {"hist": hist, "esquema": esquema, "actual_pq": actual_pq, "filas": d["rep"]["validacion"]["filas"]}
