"""Lógica de features compartida entre experimento_sampling/04 y el pipeline mensual.

Definición (ver experimento_sampling/README.md, sección 04):
  - lag_k: k-ésima observación previa del cliente,
    lag(x, k) OVER (PARTITION BY numero_de_cliente ORDER BY foto_mes), como z402.
  - delta_k = x - lag_k (NULL si alguno es NULL).
  - Se aplican a las 152 variables originales, que también se conservan.
  - Sin indicadores, imputaciones ni correcciones; sólo observaciones previas.

Este código se movió sin cambios desde 04_generar_features.py; las
features publicadas por 04 se generaron con él.
"""
from __future__ import annotations

KEYS = ["numero_de_cliente", "foto_mes"]
SUFIJOS = ["lag1", "delta1", "lag2", "delta2"]


def q(c: str) -> str:
    return '"' + c.replace('"', '""') + '"'


def nombres(cols: list[str]) -> list[str]:
    return cols + [f"{c}_{s}" for s in SUFIJOS for c in cols]


def crear_prev(con, src: str):
    """Mes de la 1ª y 2ª observación previa de cada fila (sólo claves)."""
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE prev AS
        SELECT numero_de_cliente, foto_mes,
               lag(foto_mes, 1) OVER w AS m1,
               lag(foto_mes, 2) OVER w AS m2
        FROM {src}
        WINDOW w AS (PARTITION BY numero_de_cliente ORDER BY foto_mes)""")


def sql_mes(src: str, cols: list[str], mes: int) -> str:
    derived = []
    for s, alias in (("lag1", "p1"), ("delta1", "p1"), ("lag2", "p2"), ("delta2", "p2")):
        for c in cols:
            if s.startswith("lag"):
                derived.append(f"{alias}.{q(c)} AS {q(c + '_' + s)}")
            else:
                derived.append(f"(c.{q(c)} - {alias}.{q(c)}) AS {q(c + '_' + s)}")
    orig = ", ".join(f"c.{q(c)}" for c in cols)
    return f"""
        WITH k AS (SELECT * FROM prev WHERE foto_mes = {mes}),
        p1 AS (SELECT s.* FROM {src} s
               SEMI JOIN (SELECT numero_de_cliente, m1 AS foto_mes FROM k WHERE m1 IS NOT NULL) x
               USING (numero_de_cliente, foto_mes)),
        p2 AS (SELECT s.* FROM {src} s
               SEMI JOIN (SELECT numero_de_cliente, m2 AS foto_mes FROM k WHERE m2 IS NOT NULL) x
               USING (numero_de_cliente, foto_mes))
        SELECT c.numero_de_cliente, c.foto_mes, {orig}, {', '.join(derived)}
        FROM {src} c
        JOIN k USING (numero_de_cliente, foto_mes)
        LEFT JOIN p1 ON p1.numero_de_cliente = c.numero_de_cliente AND p1.foto_mes = k.m1
        LEFT JOIN p2 ON p2.numero_de_cliente = c.numero_de_cliente AND p2.foto_mes = k.m2
        WHERE c.foto_mes = {mes}
        ORDER BY c.numero_de_cliente"""


# --------------------------------------------------------------------------
# Tratamiento de variables rotas (diseño, decisión 8): se aplica a la fuente ANTES de lags y deltas, con la máscara
# mes -> variables rotas; la historia en disco guarda siempre el valor crudo.
TRATAMIENTOS = ("ninguno", "faltante", "ultimo_valor")
VENTANA_ULTIMO_VALOR = 2   # observaciones previas del cliente (las de los lags): al tercer mes roto seguido, faltante


def sql_tratada(src: str, rotas: dict[int, list[str]], tratamiento: str) -> str:
    """SELECT de `src` con cada variable rota reemplazada en los meses en que está rota.

    - ninguno: sin cambios (el cero que llegó);
    - faltante: NULL en el mes roto;
    - ultimo_valor: el último valor del cliente en un mes en que la variable no estaba rota, entre sus
      VENTANA_ULTIMO_VALOR observaciones previas; si no hay, NULL. Nunca toma el valor de un mes roto, y con tres
      meses seguidos rotos (cambio de régimen) deja de arrastrar y queda NULL.
    """
    if tratamiento not in TRATAMIENTOS:
        raise ValueError(f"tratamiento desconocido: {tratamiento}")
    por_variable: dict[str, list[int]] = {}
    for mes, variables in rotas.items():
        for v in variables:
            por_variable.setdefault(v, []).append(int(mes))
    if tratamiento == "ninguno" or not por_variable:
        return f"SELECT * FROM {src}"
    reemplazos = []
    for v, meses in sorted(por_variable.items()):
        rota = f"foto_mes IN ({', '.join(str(m) for m in sorted(meses))})"
        sana = f"CASE WHEN {rota} THEN NULL ELSE {q(v)} END"
        if tratamiento == "faltante":
            reemplazos.append(f"{sana} AS {q(v)}")
        else:
            previo = (f"last_value({sana} IGNORE NULLS) OVER (PARTITION BY numero_de_cliente ORDER BY foto_mes "
                      f"ROWS BETWEEN {VENTANA_ULTIMO_VALOR} PRECEDING AND 1 PRECEDING)")
            reemplazos.append(f"CASE WHEN {rota} THEN {previo} ELSE {q(v)} END AS {q(v)}")
    return f"SELECT * REPLACE ({', '.join(reemplazos)}) FROM {src}"


# --------------------------------------------------------------------------
# Limpieza de datos rotos (cambio limpieza-de-datos-rotos, PLAN_PRUEBAS.md § 29): dos tratamientos más que declara el
# catálogo (`limpieza`), aplicados sobre la salida de sql_tratada y antes de lags y deltas. La historia sigue cruda.
MESES_CIERRE = (3, 6, 9, 12)


def salto_cierre(con, crudo: str, tratada: str, mes: int, limpieza: dict | None) -> dict:
    """Evidencia del salto en un mes de cierre (spec «Evidencia del salto en cada cierre»): por columna de la lista de
    cierre, la media que llegó en `mes`, la tratada y la que llegó el mes anterior. Vacío si `mes` no es de cierre o
    el catálogo no declara la lista."""
    cols = list((limpieza or {}).get("cierre_trimestre") or [])
    if not cols or mes % 100 not in MESES_CIERRE:
        return {}
    out = {}
    for c in cols:
        llego, anterior = con.execute(f"SELECT avg({q(c)}) FILTER (WHERE foto_mes = {mes}), "
                                      f"avg({q(c)}) FILTER (WHERE foto_mes = {mes - 1}) FROM {crudo}").fetchone()
        tratado = con.execute(f"SELECT avg({q(c)}) FROM {tratada} WHERE foto_mes = {mes}").fetchone()[0]
        out[c] = {"media_llego": llego, "media_tratada": tratado, "media_mes_anterior": anterior}
    return out


def sql_limpieza(src: str, limpieza: dict | None) -> str:
    """SELECT de `src` con la limpieza del catálogo aplicada; sin limpieza, `SELECT * FROM src`.

    - cierre_trimestre [columnas]: en los meses 03, 06, 09 y 12 cada columna toma el valor del cliente en el mes
      calendario anterior (de `src`, ya tratado si estaba roto); si el cliente no estaba en ese mes, NULL. Por
      calendario: no mira meses posteriores.
    - cambio_definicion {columna: mes}: la columna es NULL en los meses anteriores a `mes`.
    """
    lim = limpieza or {}
    cierre = set(lim.get("cierre_trimestre") or [])
    definicion = {c: int(m) for c, m in (lim.get("cambio_definicion") or {}).items()}
    if not cierre and not definicion:
        return f"SELECT * FROM {src}"
    reemplazos = []
    for c in sorted(cierre | set(definicion)):
        expr = q(c)
        if c in cierre:   # en un mes de cierre (nunca enero) el mes calendario anterior es foto_mes − 1
            anterior = f"CASE WHEN lag(foto_mes) OVER w = foto_mes - 1 THEN lag({q(c)}) OVER w END"
            expr = (f"CASE WHEN foto_mes % 100 IN ({', '.join(map(str, MESES_CIERRE))}) THEN {anterior} "
                    f"ELSE {expr} END")
        if c in definicion:
            expr = f"CASE WHEN foto_mes < {definicion[c]} THEN NULL ELSE {expr} END"
        reemplazos.append(f"{expr} AS {q(c)}")
    return (f"SELECT * REPLACE ({', '.join(reemplazos)}) FROM {src} "
            f"WINDOW w AS (PARTITION BY numero_de_cliente ORDER BY foto_mes)")
