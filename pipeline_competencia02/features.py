"""Lógica de features compartida entre experimento_sampling/04 y el pipeline mensual.

Definición (ver experimento_sampling/README.md, sección 04):
  - lag_k: k-ésima observación previa del cliente,
    lag(x, k) OVER (PARTITION BY numero_de_cliente ORDER BY foto_mes), como z402.
  - delta_k = x - lag_k (NULL si alguno es NULL).
  - Se aplican a las 152 variables originales, que también se conservan.
  - Sin indicadores, imputaciones ni correcciones; sólo observaciones previas. Las correcciones que declara el
    catálogo van antes, sobre la fuente: sql_tratada (rotas), sql_limpieza y sql_rellena (faltantes comunes).

Este código se movió sin cambios desde 04_generar_features.py; las
features publicadas por 04 se generaron con él.

Escala de los montos (cambio estrategias-del-podio, PLAN_PRUEBAS.md § 45): `variables.escala` del catálogo; con
«rango_cero_fijo», los montos pasan a su rango en el mes con el cero fijo antes de lags y deltas (`escalar`).

Bloques de variables (cambio variables-de-tendencia-y-evento, PLAN_PRUEBAS.md § 38): los declara el catálogo
(`variables.bloques`) y se suman a las 760 de siempre. Sin bloques, `nombres` y `sql_mes` dan exactamente lo de antes.
  - razones:   14 sumas y cocientes de columnas del mismo mes (RAZONES); `sql_razones` las agrega a la fuente y de ahí
               en más son una columna más: reciben lag1, delta1, lag2 y delta2.
  - tendencia: `<v>_tend4`, pendiente de mínimos cuadrados de cada variable original en los meses de calendario
               t−3 … t (`pendiente`).
  - evento:    `<v>_ceros4` y `<v>_desde4` de las variables de EVENTO, y `meses_presentes4`.
Tendencia y evento miran la ventana por calendario (`meses_ventana`), no las últimas filas del cliente, y solo meses
≤ t.
"""
from __future__ import annotations

KEYS = ["numero_de_cliente", "foto_mes"]
SUFIJOS = ["lag1", "delta1", "lag2", "delta2"]


def q(c: str) -> str:
    return '"' + c.replace('"', '""') + '"'


# --------------------------------------------------------------------------
# Bloques (PLAN_PRUEBAS.md § 38). Las listas son las del protocolo: no se tocan después de fabricar un brazo.
BLOQUES = ("razones", "tendencia", "evento", "fe_pdf")
VENTANA = 4   # meses de calendario: t−3, t−2, t−1 y t
TARJETAS = ("msaldototal", "mconsumototal", "mlimitecompra", "mpagado", "mpagominimo", "cconsumos")
SUMAS = {**{f"tc_{x}": [f"Visa_{x}", f"Master_{x}"] for x in TARJETAS},
         "m_ahorro_total": ["mcaja_ahorro", "mcaja_ahorro_adicional", "mcaja_ahorro_dolares"],
         "m_inversiones_total": ["mplazo_fijo_pesos", "mplazo_fijo_dolares", "minversion1_pesos",
                                 "minversion1_dolares", "minversion2"],
         "m_prestamos_total": ["mprestamos_personales", "mprestamos_prendarios", "mprestamos_hipotecarios"],
         "c_seguros_total": ["cseguro_vida", "cseguro_auto", "cseguro_vivienda", "cseguro_accidentes_personales"]}
COCIENTES = {"tc_saldo_sobre_limite": ("tc_msaldototal", "tc_mlimitecompra"),       # numerador, denominador (sumas)
             "tc_consumo_sobre_limite": ("tc_mconsumototal", "tc_mlimitecompra"),
             "tc_pagado_sobre_saldo": ("tc_mpagado", "tc_msaldototal"),
             "tc_pagado_sobre_minimo": ("tc_mpagado", "tc_mpagominimo")}
RAZONES = [*[f"tc_{x}" for x in TARJETAS], *COCIENTES, "m_ahorro_total", "m_inversiones_total", "m_prestamos_total",
           "c_seguros_total"]   # 14, en el orden del protocolo
EVENTO = ["mpayroll", "cpayroll_trx", "ctrx_quarter", "ctarjeta_visa_transacciones", "ctarjeta_master_transacciones",
          "ctarjeta_debito_transacciones", "chomebanking_transacciones", "mtransferencias_recibidas"]
NECESITA = {"razones": sorted({c for cs in SUMAS.values() for c in cs}), "tendencia": [], "evento": EVENTO, "fe_pdf": []}


def comprobar_bloques(bloques) -> tuple[str, ...]:
    """Los bloques pedidos, en el orden de BLOQUES. Un bloque desconocido o repetido es un error."""
    bloques = list(bloques or ())
    malos = [b for b in bloques if b not in BLOQUES]
    if malos or len(set(bloques)) != len(bloques):
        raise ValueError(f"bloques de variables desconocidos o repetidos: {malos or bloques}; existen {BLOQUES}")
    return tuple(b for b in BLOQUES if b in bloques)


def meses_ventana(mes: int) -> list[int]:
    """Los VENTANA meses de calendario que terminan en `mes`, del más nuevo al más viejo: [t, t−1, t−2, t−3].
    Con aritmética de meses: de 202001 se va a 201912 (restarle 1 a foto_mes daría 202000)."""
    out = [int(mes)]
    while len(out) < VENTANA:
        a, m = divmod(out[-1], 100)
        out.append(a * 100 + m - 1 if m > 1 else (a - 1) * 100 + 12)
    return out


def con_razones(cols: list[str], bloques=()) -> list[str]:
    """Las columnas del mes: las originales y, con el bloque razones, las 14 de RAZONES."""
    return cols + (RAZONES if "razones" in comprobar_bloques(bloques) else [])


def nombres(cols: list[str], bloques=()) -> list[str]:
    """Lista ordenada de variables: las columnas del mes (con las razones, si están), sus lags y deltas, y al final
    las de tendencia y las de evento. Sin bloques: las 760 de siempre."""
    bloques = comprobar_bloques(bloques)
    base = con_razones(cols, bloques)
    out = base + [f"{c}_{s}" for s in SUFIJOS for c in base]
    if "tendencia" in bloques:
        out += [f"{c}_tend4" for c in cols]
    if "evento" in bloques:
        out += [f"{c}_{s}" for c in EVENTO for s in ("ceros4", "desde4")] + ["meses_presentes4"]
    if "fe_pdf" in bloques:
        out += _nombres_fe_pdf(cols)
    return out


def tipos_nuevos(cols: list[str], bloques=()) -> dict[str, str]:
    """Tipo de cada variable que agregan los bloques (las de siempre conservan el suyo): las razones, sus lags y
    deltas y las tendencias son DOUBLE; los conteos de evento, INTEGER."""
    viejos = set(nombres(cols))
    return {n: "INTEGER" if n.endswith(("_ceros4", "_desde4")) or n == "meses_presentes4" else "DOUBLE"
            for n in nombres(cols, bloques) if n not in viejos}


def _suma(columnas: list[str]) -> str:
    """Suma de columnas del mes como DOUBLE: un sumando faltante cuenta 0; si faltan todos, NULL."""
    todos_null = " AND ".join(f"{q(c)} IS NULL" for c in columnas)
    total = " + ".join(f"COALESCE({q(c)}, 0)" for c in columnas)
    return f"CASE WHEN {todos_null} THEN NULL ELSE CAST({total} AS DOUBLE) END"


def sql_razones(src: str, bloques=()) -> str:
    """SELECT de `src` (ya tratada, limpia y rellenada) con las RAZONES como columnas nuevas del mes. Sin el bloque
    razones, `SELECT * FROM src`. Un cociente es NULL si falta el numerador o el denominador, o si el denominador es
    ≤ 0 (una comparación con NULL no es verdadera)."""
    if "razones" not in comprobar_bloques(bloques):
        return f"SELECT * FROM {src}"
    expr = {n: _suma(cs) for n, cs in SUMAS.items()}
    for n, (num, den) in COCIENTES.items():
        expr[n] = f"CASE WHEN {expr[den]} > 0 THEN {expr[num]} / {expr[den]} END"
    return f"SELECT *, {', '.join(f'{expr[n]} AS {q(n)}' for n in RAZONES)} FROM {src}"


def pendiente(x: list[str]) -> str:
    """Pendiente de mínimos cuadrados, en SQL, de los valores x[k] (el de t−k; x[0] es el mes t) contra la posición
    p_k = −k, usando solo los no NULL; NULL con menos de 3 puntos.

        pendiente = Σ_k (n·p_k − Σp) · (x_k − a)  /  (n·Σpp − Σp²)

    n, Σp y Σpp se cuentan sobre los puntos presentes y son enteros; a es el primer valor no NULL (restar una
    constante a todos los puntos no cambia la pendiente). Con los cuatro puntos los pesos son 6, 2, −2 y −6 sobre 20:
    (3·x0 + x1 − x2 − 3·x3) / 10. Por qué así: una serie plana da cada diferencia exactamente 0 y la pendiente
    exactamente 0, falte o no un mes; y la suma va término a término en el orden k = 0, 1, 2, 3, así que el resultado
    no depende de cómo agregue el motor ni de los hilos."""
    esta = [f"({v} IS NOT NULL)::INTEGER" for v in x]
    ancla = f"COALESCE({', '.join(x)})"
    n = " + ".join(esta)
    sp = " + ".join(f"{-k} * {esta[k]}" for k in range(1, len(x)))
    spp = " + ".join(f"{k * k} * {esta[k]}" for k in range(1, len(x)))
    # un punto ausente aporta 0: COALESCE(x_k, a) − a
    suma = " + ".join(f"(({n}) * {-k} - ({sp})) * (COALESCE({v}, {ancla}) - {ancla})" for k, v in enumerate(x))
    return f"CASE WHEN {n} >= 3 THEN ({suma}) / (({n}) * ({spp}) - ({sp}) * ({sp})) END"


def sql_ventana(cols: list[str], bloques=()) -> list[str]:
    """Expresiones de tendencia y evento del mes t, sobre los alias c (mes t) y v1, v2, v3 (t−1, t−2, t−3) de
    sql_mes. `cols` son las columnas originales."""
    bloques = comprobar_bloques(bloques)
    alias = ["c"] + [f"v{k}" for k in range(1, VENTANA)]
    out = []
    if "tendencia" in bloques:
        for c in cols:
            x = [f"CAST({a}.{q(c)} AS DOUBLE)" for a in alias]
            out.append(f"{pendiente(x)} AS {q(c + '_tend4')}")
    if "evento" in bloques:
        for c in EVENTO:
            x = [f"{a}.{q(c)}" for a in alias]
            ceros = " + ".join(f"COALESCE(({v} = 0)::INTEGER, 0)" for v in x)   # un NULL no cuenta como cero
            desde = " ".join(f"WHEN {v} > 0 THEN {k}" for k, v in enumerate(x))
            out.append(f"CAST({ceros} AS INTEGER) AS {q(c + '_ceros4')}")
            out.append(f"CAST(CASE {desde} ELSE {VENTANA} END AS INTEGER) AS {q(c + '_desde4')}")
        presentes = " + ".join(f"({a}.numero_de_cliente IS NOT NULL)::INTEGER" for a in alias[1:])
        out.append(f"CAST(1 + {presentes} AS INTEGER) AS meses_presentes4")
    if "fe_pdf" in bloques:
        out.extend(_sql_fe_pdf(cols))
    return out


def crear_prev(con, src: str):
    """Mes de la 1ª y 2ª observación previa de cada fila (sólo claves)."""
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE prev AS
        SELECT numero_de_cliente, foto_mes,
               lag(foto_mes, 1) OVER w AS m1,
               lag(foto_mes, 2) OVER w AS m2
        FROM {src}
        WINDOW w AS (PARTITION BY numero_de_cliente ORDER BY foto_mes)""")


def sql_mes(src: str, cols: list[str], mes: int, bloques=()) -> str:
    """Las variables del mes, en el orden de `nombres(cols, bloques)`. `cols` son las columnas originales; con el
    bloque razones, `src` tiene que ser la salida de `sql_razones`. Con tendencia o evento se unen además los meses
    de calendario t−1, t−2 y t−3 del cliente (LEFT JOIN por mes exacto: si no estuvo, el punto es NULL). Sin bloques,
    el texto de la consulta es el de siempre."""
    bloques = comprobar_bloques(bloques)
    faltan = sorted({c for b in bloques for c in NECESITA[b]} - set(cols))
    if faltan:
        raise ValueError(f"los bloques {bloques} necesitan columnas que no están: {faltan}")
    ventana = sql_ventana(cols, bloques)
    cols = con_razones(cols, bloques)
    previos = meses_ventana(mes)[1:]
    cte_ventana = "" if not ventana else f""",
        w AS MATERIALIZED (SELECT * FROM {src} WHERE foto_mes IN ({', '.join(map(str, previos))}))"""
    join_ventana = "" if not ventana else "".join(f"""
        LEFT JOIN w v{k} ON v{k}.numero_de_cliente = c.numero_de_cliente AND v{k}.foto_mes = {m}"""
                                                  for k, m in enumerate(previos, 1))
    extra = "" if not ventana else ", " + ", ".join(ventana)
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
               USING (numero_de_cliente, foto_mes)){cte_ventana}
        SELECT c.numero_de_cliente, c.foto_mes, {orig}, {', '.join(derived)}{extra}
        FROM {src} c
        JOIN k USING (numero_de_cliente, foto_mes)
        LEFT JOIN p1 ON p1.numero_de_cliente = c.numero_de_cliente AND p1.foto_mes = k.m1
        LEFT JOIN p2 ON p2.numero_de_cliente = c.numero_de_cliente AND p2.foto_mes = k.m2{join_ventana}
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


# --------------------------------------------------------------------------
# Relleno de faltantes comunes (cambio imputacion-de-faltantes, PLAN_PRUEBAS.md § 31): lo declara el catálogo en su raíz
# (`relleno`) y se aplica sobre la salida de sql_limpieza, antes de lags y deltas. La historia sigue cruda.
RELLENOS = ("ninguno", "ultimo_valor", "ultimo_valor_mediana")
UMBRAL_EXCLUIR = 0.95   # más faltantes que esto en train: el faltante dice «no aplica» y la variable no se rellena


def metodo_relleno(relleno: dict | None) -> str:
    m = (relleno or {}).get("metodo", "ninguno")
    if m not in RELLENOS:
        raise ValueError(f"relleno desconocido: {m}")
    return m


def _por_variable(rotas: dict | None) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for mes, variables in (rotas or {}).items():
        for v in variables:
            out.setdefault(v, []).append(int(mes))
    return out


def celda_tocada(v: str, rotas_v: list[int], limpieza: dict | None) -> str | None:
    """Condición SQL de las filas en que el tratamiento de rotas o la limpieza reemplazó la columna `v` (None: nunca).
    Esas celdas no se rellenan ni sirven como valor conocido (spec «Faltantes comunes separados de variables rotas»)."""
    lim = limpieza or {}
    conds = []
    if rotas_v:
        conds.append(f"foto_mes IN ({', '.join(str(m) for m in sorted(rotas_v))})")
    if v in set(lim.get("cierre_trimestre") or []):
        conds.append(f"foto_mes % 100 IN ({', '.join(map(str, MESES_CIERRE))})")
    if v in (lim.get("cambio_definicion") or {}):
        conds.append(f"foto_mes < {int(lim['cambio_definicion'][v])}")
    return " OR ".join(f"({c})" for c in conds) or None


def literal(x) -> str:
    """Valor de reemplazo como literal SQL del tipo de la columna: int para BIGINT, float para DOUBLE."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValueError(f"reemplazo no numérico: {x!r}")
    return str(int(x)) if isinstance(x, int) else f"CAST({float(x)!r} AS DOUBLE)"


def _expresiones(v: str, rotas_v: list[int], limpieza: dict | None, reemplazo) -> tuple[str, str, str | None]:
    """(previo, valor rellenado, celda tocada) de la columna `v`."""
    tocada = celda_tocada(v, rotas_v, limpieza)
    fuente = q(v) if tocada is None else f"CASE WHEN {tocada} THEN NULL ELSE {q(v)} END"
    previo = (f"last_value({fuente} IGNORE NULLS) OVER (PARTITION BY numero_de_cliente ORDER BY foto_mes "
              f"ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)")
    partes = [q(v), previo] + ([] if reemplazo is None else [literal(reemplazo)])
    rellenado = f"COALESCE({', '.join(partes)})"
    return previo, rellenado, tocada


def sql_rellena(src: str, rotas: dict | None, relleno: dict | None, limpieza: dict | None = None) -> str:
    """SELECT de `src` (la salida de sql_limpieza) con el relleno del catálogo; sin relleno, `SELECT * FROM src`.

    - ultimo_valor: cada faltante de una variable de `relleno["variables"]` toma el último valor observado del mismo
      cliente en un mes anterior, sin límite de antigüedad; si no hay, sigue faltante. Solo mira meses anteriores.
    - ultimo_valor_mediana: además, lo que quede faltante toma `relleno["reemplazo"][v]` (la mediana de train escrita
      en el catálogo; una variable sin reemplazo queda faltante).
    Las celdas tocadas por el tratamiento de rotas o la limpieza (`celda_tocada`) quedan como están y no sirven de
    fuente. Las variables fuera de la lista no cambian. Los tipos no cambian (`literal`).
    """
    metodo = metodo_relleno(relleno)
    variables = list((relleno or {}).get("variables") or [])
    if metodo == "ninguno" or not variables:
        return f"SELECT * FROM {src}"
    reemplazo = relleno.get("reemplazo") or {} if metodo == "ultimo_valor_mediana" else {}
    rv = _por_variable(rotas)
    reemplazos = []
    for v in variables:
        _, rellenado, tocada = _expresiones(v, rv.get(v, []), limpieza, reemplazo.get(v))
        expr = rellenado if tocada is None else f"CASE WHEN {tocada} THEN {q(v)} ELSE {rellenado} END"
        reemplazos.append(f"{expr} AS {q(v)}")
    return f"SELECT * REPLACE ({', '.join(reemplazos)}) FROM {src}"


def conteo_relleno(con, src: str, rotas: dict | None, relleno: dict | None, limpieza: dict | None,
                   meses: list[int]) -> dict:
    """Por mes de `meses`: celdas faltantes de las variables rellenables (sin las tocadas), cuántas toma el último
    valor, cuántas el reemplazo y cuántas quedan faltantes. `src` es la entrada de sql_rellena. Vacío sin relleno."""
    metodo = metodo_relleno(relleno)
    variables = list((relleno or {}).get("variables") or [])
    if metodo == "ninguno" or not variables or not meses:
        return {}
    reemplazo = relleno.get("reemplazo") or {} if metodo == "ultimo_valor_mediana" else {}
    rv = _por_variable(rotas)
    faltan, ultimo, repl = [], [], []
    for v in variables:
        previo, _, tocada = _expresiones(v, rv.get(v, []), limpieza, reemplazo.get(v))
        base = f"{q(v)} IS NULL" + ("" if tocada is None else f" AND NOT ({tocada})")
        faltan.append(f"({base})::BIGINT")
        ultimo.append(f"({base} AND {previo} IS NOT NULL)::BIGINT")
        repl.append(f"({base} AND {previo} IS NULL)::BIGINT" if v in reemplazo else "0")
    lista = ", ".join(str(int(m)) for m in meses)
    filas = con.execute(
        f"SELECT foto_mes, sum(f), sum(u), sum(r) FROM ("
        f"SELECT foto_mes, {' + '.join(faltan)} AS f, {' + '.join(ultimo)} AS u, {' + '.join(repl)} AS r "
        f"FROM {src}) WHERE foto_mes IN ({lista}) GROUP BY foto_mes ORDER BY foto_mes").fetchall()
    out = {}
    for m, f, u, r in filas:
        f, u, r = int(f or 0), int(u or 0), int(r or 0)
        out[str(m)] = {"faltantes": f, "ultimo_valor": u, "reemplazo": r, "quedan": f - u - r}
    return out


def crear_src(con, crudo: str, rotas: dict | None, tratamiento: str, limpieza: dict | None = None,
              relleno: dict | None = None, bloques=(), escala: str | None = None) -> None:
    """De la historia cruda (`crudo`: tabla o vista con todos los meses hasta el último que se pide) a lo que leen
    lags y deltas: las vistas `src_tratada` (variables rotas, sql_tratada), `src_limpia` (sql_limpieza) y
    `src_rellena` (sql_rellena), `src_escalada` (escalar: los montos en la escala del catálogo; sin escala, una vista
    igual), la tabla `src` (sql_razones: con el bloque «razones» agrega sus columnas; sin él es una copia) y la tabla
    `prev` (crear_prev). Después, sql_mes('src', cols, mes, bloques) da las variables de un mes.
    Es el camino de la fábrica (entrenamiento.fabrica.vista_features) y el de las variables que la preparación de la
    carpeta guarda para el reajuste (reajuste.guardar_variables); la etapa `features` de la corrida ejecuta las mismas
    sentencias, con sus mediciones en el medio. Las variables de un mes solo miran hacia atrás: dan lo mismo con la
    historia hasta ese mes que con meses posteriores."""
    con.execute(f"CREATE TEMP VIEW src_tratada AS {sql_tratada(crudo, rotas or {}, tratamiento)}")
    con.execute(f"CREATE TEMP VIEW src_limpia AS {sql_limpieza('src_tratada', limpieza)}")
    con.execute(f"CREATE TEMP VIEW src_rellena AS {sql_rellena('src_limpia', rotas, relleno, limpieza)}")
    escalar(con, "src_rellena", "src_escalada", escala)
    con.execute(f"CREATE TEMP TABLE src AS {sql_razones('src_escalada', bloques)}")
    crear_prev(con, "src")


def aprender_relleno(con, src: str, cols: list[str], rotas: dict | None, limpieza: dict | None, meses: list[int],
                     metodo: str, umbral: float = UMBRAL_EXCLUIR) -> dict:
    """El `relleno` de un catálogo, aprendido solo con `meses` (los de train) de `src` (la salida de sql_limpieza).

    Variables: las de `cols` con a lo sumo `umbral` de faltantes en `meses`; las demás van a `excluidas` con su
    proporción. Con ultimo_valor_mediana, `reemplazo[v]` = quantile_disc(v, 0,5) sobre los valores observados de `meses`
    sin las celdas tocadas: un valor que la variable tomó, del mismo tipo. Ningún mes fuera de `meses` interviene."""
    if metodo_relleno({"metodo": metodo}) == "ninguno":
        return {"metodo": "ninguno"}
    lista = ", ".join(str(int(m)) for m in meses)
    props = con.execute(f"SELECT {', '.join(f'avg(({q(c)} IS NULL)::DOUBLE)' for c in cols)} FROM {src} "
                        f"WHERE foto_mes IN ({lista})").fetchone()
    variables = [c for c, p in zip(cols, props) if p <= umbral]
    out = {"metodo": metodo, "meses_train": [int(m) for m in meses], "umbral_excluir": umbral,
           "variables": variables,
           "excluidas": {c: round(float(p), 6) for c, p in zip(cols, props) if p > umbral}}
    if metodo == "ultimo_valor_mediana":
        rv = _por_variable(rotas)
        exprs = []
        for v in variables:
            tocada = celda_tocada(v, rv.get(v, []), limpieza)
            filtro = "" if tocada is None else f" FILTER (WHERE NOT ({tocada}))"
            exprs.append(f"quantile_disc({q(v)}, 0.5){filtro}")
        valores = con.execute(f"SELECT {', '.join(exprs)} FROM {src} WHERE foto_mes IN ({lista})").fetchone()
        out["reemplazo"] = {v: x for v, x in zip(variables, valores) if x is not None}
        out["reemplazo_de"] = "quantile_disc(0,5) de los valores observados en meses_train, sin celdas tocadas"
    return out


# --------------------------------------------------------------------------
# Escala por mes de los montos (cambio estrategias-del-podio, PLAN_PRUEBAS.md § 45): la declara el catálogo
# (`variables.escala`) y se aplica sobre la salida de sql_rellena, antes de lags y deltas. La historia sigue cruda.
ESCALAS = ("ninguna", "rango_cero_fijo")
PREFIJOS_MONTO = ("m", "Visa_m", "Master_m")   # 73 de las 152 columnas


def comprobar_escala(escala) -> str:
    """La escala pedida; sin escala, «ninguna». Una escala desconocida es un error."""
    e = escala or "ninguna"
    if e not in ESCALAS:
        raise ValueError(f"escala de montos desconocida: {e}; existen {ESCALAS}")
    return e


def montos(cols: list[str]) -> list[str]:
    """Las columnas de montos: las que empiezan con m, Visa_m o Master_m."""
    return [c for c in cols if c.startswith(PREFIJOS_MONTO)]


def rango_cero_fijo(c: str) -> str:
    """El rango del monto `c` dentro de su mes, con el cero fijo, en SQL:

        signo(x) · cume_dist() de |x| entre los clientes del mismo mes y del mismo signo

    cume_dist = (cuántos del grupo tienen |x| menor o igual) / (cuántos hay en el grupo). Los positivos quedan en
    (0, 1] (el mayor del mes vale 1), los negativos en [−1, 0) (el más negativo vale −1), el cero en 0 (signo 0) y el
    faltante faltante (signo NULL). Un empate recibe el valor de su posición más alta. Solo mira el mes."""
    return f"sign({q(c)}) * cume_dist() OVER (PARTITION BY foto_mes, sign({q(c)}) ORDER BY abs({q(c)}))"


def escalar(con, src: str, destino: str, escala) -> None:
    """Crea `destino`: `src` con los montos en la escala del catálogo. Sin escala, una vista igual a `src` (la
    consulta de siempre). Con rango_cero_fijo: `src` se guarda una vez en una tabla, se calcula una tabla angosta por
    monto (cliente, mes y su rango) y una sola consulta reemplaza los montos uniéndolas por cliente y mes. Es ≈ 7
    veces más rápido que las 73 ventanas en un solo SELECT, que ordena la fila entera una vez por ventana
    (design.md de estrategias-del-podio, decisión 4)."""
    if comprobar_escala(escala) == "ninguna":
        con.execute(f"CREATE TEMP VIEW {destino} AS SELECT * FROM {src}")
        return
    con.execute(f"CREATE TEMP TABLE {destino}_base AS SELECT * FROM {src}")   # la cadena de vistas, una sola vez
    lista = montos([c for c, *_ in con.execute(f"DESCRIBE {destino}_base").fetchall() if c not in KEYS])
    for i, c in enumerate(lista):
        con.execute(f"CREATE TEMP TABLE {destino}_{i} AS SELECT numero_de_cliente, foto_mes, "
                    f"{rango_cero_fijo(c)} AS {q(c)} FROM {destino}_base")
    nuevos = ", ".join(f"r{i}.{q(c)} AS {q(c)}" for i, c in enumerate(lista))
    uniones = "".join(f" JOIN {destino}_{i} r{i} USING (numero_de_cliente, foto_mes)" for i in range(len(lista)))
    reemplazo = f" REPLACE ({nuevos})" if lista else ""
    con.execute(f"CREATE TEMP TABLE {destino} AS SELECT b.*{reemplazo} FROM {destino}_base b{uniones}")
    for i in range(len(lista)):
        con.execute(f"DROP TABLE {destino}_{i}")
    con.execute(f"DROP TABLE {destino}_base")


# --------------------------------------------------------------------------
# Bloque fe_pdf (E4_fe_pdf_poda95): ratios de negocio + relativos 1m/2m + std/cv 3m + subas
_RATIOS_FE_PDF = [
    ("pdf_visa_master_saldo",   ["Visa_msaldototal", "Master_msaldototal"], "COALESCE(c.\"Visa_msaldototal\",0) + COALESCE(c.\"Master_msaldototal\",0)"),
    ("pdf_visa_master_limite",  ["Visa_mlimitecompra", "Master_mlimitecompra"], "COALESCE(c.\"Visa_mlimitecompra\",0) + COALESCE(c.\"Master_mlimitecompra\",0)"),
    ("pdf_visa_master_consumo", ["Visa_mconsumototal", "Master_mconsumototal"], "COALESCE(c.\"Visa_mconsumototal\",0) + COALESCE(c.\"Master_mconsumototal\",0)"),
    ("pdf_uso_limite_visa",     ["Visa_msaldototal", "Visa_mlimitecompra"], "c.\"Visa_msaldototal\" / (ABS(c.\"Visa_mlimitecompra\") + 1.0)"),
    ("pdf_uso_limite_master",   ["Master_msaldototal", "Master_mlimitecompra"], "c.\"Master_msaldototal\" / (ABS(c.\"Master_mlimitecompra\") + 1.0)"),
    ("pdf_pago_vs_min_visa",    ["Visa_mpagado", "Visa_mpagominimo"], "c.\"Visa_mpagado\" / (ABS(c.\"Visa_mpagominimo\") + 1.0)"),
    ("pdf_pago_vs_min_master",  ["Master_mpagado", "Master_mpagominimo"], "c.\"Master_mpagado\" / (ABS(c.\"Master_mpagominimo\") + 1.0)"),
    ("pdf_liquidez_neta",       ["mcaja_ahorro", "mcuenta_corriente"], "COALESCE(c.\"mcaja_ahorro\",0) + COALESCE(c.\"mcuenta_corriente\",0)"),
    ("pdf_inversion_total",     ["mplazo_fijo_pesos", "mplazo_fijo_dolares", "minversion1_pesos", "minversion1_dolares", "minversion2"],
     "COALESCE(c.\"mplazo_fijo_pesos\",0)+COALESCE(c.\"mplazo_fijo_dolares\",0)+COALESCE(c.\"minversion1_pesos\",0)+COALESCE(c.\"minversion1_dolares\",0)+COALESCE(c.\"minversion2\",0)"),
    ("pdf_prestamos_total",     ["mprestamos_personales", "mprestamos_prendarios", "mprestamos_hipotecarios"],
     "COALESCE(c.\"mprestamos_personales\",0)+COALESCE(c.\"mprestamos_prendarios\",0)+COALESCE(c.\"mprestamos_hipotecarios\",0)"),
    ("pdf_payroll_total",       ["mpayroll", "mpayroll2"], "COALESCE(c.\"mpayroll\",0) + COALESCE(c.\"mpayroll2\",0)"),
    ("pdf_payroll_por_edad",    ["mpayroll", "cliente_edad"], "c.\"mpayroll\" / (ABS(c.\"cliente_edad\") + 1.0)"),
    ("pdf_saldo_por_antig",     ["mcuentas_saldo", "cliente_antiguedad"], "c.\"mcuentas_saldo\" / (ABS(c.\"cliente_antiguedad\") + 1.0)"),
    ("pdf_margen_neto",         ["mactivos_margen", "mpasivos_margen"], "COALESCE(c.\"mactivos_margen\",0) + COALESCE(c.\"mpasivos_margen\",0)"),
    ("pdf_saldo_vs_payroll",    ["mcuentas_saldo", "mpayroll"], "c.\"mcuentas_saldo\" / (ABS(c.\"mpayroll\") + 1.0)"),
]


def _nombres_fe_pdf(cols: list[str]) -> list[str]:
    col_set = set(cols)
    out = [n for n, req, _ in _RATIOS_FE_PDF if all(r in col_set for r in req)]
    for col in montos(cols):
        out.extend([f"{col}_rel1", f"{col}_rel2", f"{col}_std3", f"{col}_cv3"])
    out.extend(["pdf_n_subas_1m", "pdf_n_subas_2m"])
    return out


def _sql_fe_pdf(cols: list[str]) -> list[str]:
    col_set = set(cols)
    out = [f"CAST(({expr}) AS DOUBLE) AS {q(n)}" for n, req, expr in _RATIOS_FE_PDF if all(r in col_set for r in req)]
    mon = montos(cols)
    for col in mon:
        qc = q(col)
        c0, p1c, p2c, v1c, v2c = f"CAST(c.{qc} AS DOUBLE)", f"CAST(p1.{qc} AS DOUBLE)", f"CAST(p2.{qc} AS DOUBLE)", f"CAST(v1.{qc} AS DOUBLE)", f"CAST(v2.{qc} AS DOUBLE)"
        out.append(f"CAST((({c0} - {p1c}) / (ABS({p1c}) + 1.0)) AS DOUBLE) AS {q(col + '_rel1')}")
        out.append(f"CAST((({c0} - {p2c}) / (ABS({p2c}) + 1.0)) AS DOUBLE) AS {q(col + '_rel2')}")
        cnt = f"((c.{qc} IS NOT NULL)::INT + (v1.{qc} IS NOT NULL)::INT + (v2.{qc} IS NOT NULL)::INT)"
        sx = f"(COALESCE({c0}, 0.0) + COALESCE({v1c}, 0.0) + COALESCE({v2c}, 0.0))"
        sx2 = f"(COALESCE(POWER({c0}, 2), 0.0) + COALESCE(POWER({v1c}, 2), 0.0) + COALESCE(POWER({v2c}, 2), 0.0))"
        sd = f"SQRT(GREATEST(0.0, ({sx2} - ({sx} * {sx}) / {cnt}) / ({cnt} - 1)))"
        out.append(f"CAST((CASE WHEN {cnt} >= 2 THEN {sd} ELSE NULL END) AS DOUBLE) AS {q(col + '_std3')}")
        out.append(f"CAST((CASE WHEN {cnt} >= 2 THEN {sd} / (ABS({sx} / {cnt}) + 1.0) ELSE NULL END) AS DOUBLE) AS {q(col + '_cv3')}")
    if mon:
        s1 = " + ".join(f"CASE WHEN c.{q(col)} > p1.{q(col)} THEN 1 ELSE 0 END" for col in mon)
        s2 = " + ".join(f"CASE WHEN c.{q(col)} > p2.{q(col)} THEN 1 ELSE 0 END" for col in mon)
    else:
        s1, s2 = "0", "0"
    out.append(f"CAST(({s1}) AS DOUBLE) AS pdf_n_subas_1m")
    out.append(f"CAST(({s2}) AS DOUBLE) AS pdf_n_subas_2m")
    return out
