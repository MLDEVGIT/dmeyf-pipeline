"""Particiones temporales y disponibilidad del target (docs/PLAN_PRUEBAS.md § Particiones).

clase_ternaria del mes t en el target de 2019 que lee este módulo (experimento_sampling/03, "versión 1"):
  ausente en t+1                 -> BAJA+1   (necesita la lista de clientes de t+1)
  presente en t+1, ausente en t+2 -> BAJA+2   (necesita t+1 y t+2)
  presente en t+1 y en t+2       -> CONTINUA (necesita t+1 y t+2)
Con datos de 201901–201912: 201901–201910 completos; 201911 solo BAJA+1; 201912 sin etiqueta.

La regla vigente es la "versión 2" (evaluacion/target.py), que reproduce las etiquetas oficiales de competencia 01:
presente en t+2 -> CONTINUA aunque falte en t+1. El target de 2019 con esa regla es RUTAS.target_2019_v2
(experimentos/tc01_target_2019.py; sólo 201903–201906 y 201908–201909) y lo usan TC01 y el catálogo activo.
RUTAS.target_2019 (versión 1) se conserva para reproducir E01/E02. Difieren sólo en los clientes que vuelven en t+2
(5 filas de 201903–201906 y 12 de 201908); BAJA+2 es idéntico. leer_target recibe la ruta: el control de meses es
el mismo para las dos versiones. Con la versión 2, 201911 no tendría ninguna clase definitiva.

Las etiquetas se leen sólo para los meses que permite cada experimento: `leer_target`
rechaza cualquier otro mes. Hasta el 7-dic, octubre (201910) quedaba reservado para una evaluación final; desde la
decisión del 7-dic (PLAN_PRUEBAS.md § 47, todos-los-meses) es el quinto pliegue y un mes de train: ningún mes de 2019
queda reservado. 201911 (solo BAJA+1) y 201912 (sin clase) siguen sin poder pedirse.

Pliegues (PLAN_PRUEBAS.md § 35 y § 47, evaluacion/pliegues.py): 201907 y 201910 también tienen clase permitida. Cada
una está en su archivo (RUTAS.target_2019_jul, experimentos/tc04_target_201907; RUTAS.target_2019_oct,
experimentos/tc05_target_201910), para no cambiar el target versión 2, cuyo sha256 está en los catálogos;
`rutas_target` dice qué archivos leer. ENTRENAMIENTO y DESARROLLO siguen siendo los del catálogo cf01_m25.
"""
from __future__ import annotations

ENTRENAMIENTO = (201903, 201904, 201905, 201906)
DESARROLLO = (201908, 201909)             # desarrollo y elección de cortes
SIN_ETIQUETA_COMPLETA = (201911, 201912)  # 201911 solo tiene BAJA+1 y 201912 ninguna clase con datos de 2019
# Lo que los experimentos anteriores al 7-dic dejaron sin leer (lo escriben en sus resúmenes como `no_leido`): era la
# evaluación final, que la decisión del 7-dic dejó sin efecto (PLAN_PRUEBAS.md § 47).
NO_LEIDO_ANTES_DEL_7DIC = (201910,)

MES_APARTE = 201907                       # su clase va en RUTAS.target_2019_jul (pliegues, § 35)
MES_OCTUBRE = 201910                      # su clase va en RUTAS.target_2019_oct (quinto pliegue, § 47)
# Meses cuya clase vive en su propio archivo, con el nombre de la ruta (config.RUTAS) de cada uno
MESES_APARTE = {MES_APARTE: "target_2019_jul", MES_OCTUBRE: "target_2019_oct"}

PERMITIDOS_DESARROLLO = frozenset(ENTRENAMIENTO + DESARROLLO + tuple(MESES_APARTE))

# BAJA+3 (peso-de-baja3, evaluacion/target.etiquetar_b3): la etiqueta de M necesita M+3, que no puede pasar del
# horizonte que ya alcanza la clase del último mes de train (201906 + 2 = 201908). 201906 queda con la clase vigente.
MESES_BAJA3 = (201903, 201904, 201905)


def mes_mas(mes: int, k: int) -> int:
    """El mes `k` meses después de `mes` (aaaamm)."""
    per = mes // 100 * 12 + mes % 100 - 1 + k
    return per // 12 * 100 + per % 12 + 1


def comprobar_meses_baja3(meses, entrenamiento=ENTRENAMIENTO) -> tuple[int, ...]:
    """Los meses con BAJA+3, si todos están en MESES_BAJA3 y en el train, y su M+3 no pasa de (último de train) + 2.
    Si no, ValueError que nombra el mes y el mes que necesitaría."""
    meses = tuple(int(m) for m in meses)
    horizonte = mes_mas(max(entrenamiento), 2)
    for m in meses:
        if m not in entrenamiento:
            raise ValueError(f"BAJA+3 en {m}: no es un mes de entrenamiento {tuple(entrenamiento)}")
        if mes_mas(m, 3) > horizonte or m not in MESES_BAJA3:
            raise ValueError(f"BAJA+3 en {m}: su etiqueta necesita {mes_mas(m, 3)}, después de {horizonte} "
                             f"(último mes de train + 2); solo {MESES_BAJA3}")
    return meses


def meses_baja3_de(entrenamiento, declarados=MESES_BAJA3) -> tuple[int, ...]:
    """Los meses de `declarados` que pueden llevar BAJA+3 con ese train: están en el train y su M+3 no pasa de
    (último de train) + 2. Con train 201903–201904, solo 201903."""
    horizonte = mes_mas(max(entrenamiento), 2)
    return tuple(int(m) for m in declarados if int(m) in entrenamiento and int(m) in MESES_BAJA3
                 and mes_mas(int(m), 3) <= horizonte)


def rutas_target(rutas, meses) -> list[str]:
    """Archivos con la clase versión 2 de `meses`: el de siempre y, por cada mes aparte que se pida (201907, 201910),
    el suyo."""
    pedidos = [int(m) for m in meses]
    return [rutas.target_2019_v2.as_posix()] + [getattr(rutas, ruta).as_posix()
                                                for mes, ruta in MESES_APARTE.items() if mes in pedidos]


def leer_target(con, ruta, meses, permitidos=PERMITIDOS_DESARROLLO):
    """(numero_de_cliente, foto_mes, clase_ternaria) de `meses`, sólo si todos están permitidos. `ruta`: un archivo
    o una lista (rutas_target).

    Con 201907 o 201910, que viven en su archivo: pedirlos sin un archivo más por cada uno es un error (devolvería cero
    filas, o las de un target versión 2 rehecho con ese mes adentro); también lo es que un mes pedido salga de más de
    un archivo, que haya (cliente, mes) repetidos o que un mes aparte pedido no tenga ninguna fila."""
    meses = tuple(int(m) for m in meses)
    fuera = sorted(set(meses) - set(permitidos))
    if fuera:
        raise PermissionError(f"meses de target no permitidos en esta etapa: {fuera}")
    lista = ", ".join(str(m) for m in meses)
    rutas = [ruta] if isinstance(ruta, str) else list(ruta)
    archivos = "[" + ", ".join(f"'{r}'" for r in rutas) + "]"
    aparte = [m for m in MESES_APARTE if m in meses]
    if len(rutas) < 1 + len(aparte):
        raise ValueError(f"la clase de {aparte} está en su propio archivo: pasar particiones.rutas_target(...)")
    if len(rutas) > 1:
        en_dos = con.execute(f"SELECT foto_mes FROM read_parquet({archivos}, filename = true) WHERE foto_mes IN "
                             f"({lista}) GROUP BY foto_mes HAVING count(DISTINCT filename) > 1").fetchall()
        repetidas = con.execute(f"SELECT count(*) - count(DISTINCT (numero_de_cliente, foto_mes)) FROM read_parquet("
                                f"{archivos}) WHERE foto_mes IN ({lista})").fetchone()[0]
        if en_dos or repetidas:
            raise ValueError(f"clase repetida entre {rutas}: meses en más de un archivo {sorted(m for m, in en_dos)}, "
                             f"{repetidas} filas (cliente, mes) repetidas")
    if aparte:   # un archivo de más que no es el del mes aparte daría cero filas de ese mes
        con_filas = {m for m, in con.execute(f"SELECT DISTINCT foto_mes FROM read_parquet({archivos}) "
                                             f"WHERE foto_mes IN ({lista})").fetchall()}
        sin = [m for m in aparte if m not in con_filas]
        if sin:
            raise ValueError(f"la clase de {sin} no está en {rutas}: pasar particiones.rutas_target(...)")
    return con.execute(
        f"SELECT numero_de_cliente, foto_mes, clase_ternaria FROM read_parquet({archivos}) "
        f"WHERE foto_mes IN ({lista})")
