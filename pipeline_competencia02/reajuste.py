"""Reajuste mensual (cambio reajuste-mensual): el binario del catálogo reentrenado en cada corrida con los últimos
meses que ya tienen clase, aplicando la receta fija del catálogo. En cf01_rj es una ALTERNATIVA: la salida publicada
no depende de ella, y un mes puede no estar disponible. Desde todos-los-meses (PLAN_PRUEBAS.md § 47) puede ser la
RECOMENDADA con una sustituta estática (cf01_m25_t10_rj): si un mes no está disponible, la salida es la de la sustituta
(etapas/inferencia.py); este módulo entrena igual en los dos casos.

Qué hace para el mes M (design.md, decisiones 1 a 5 y 8):
  ventana    los meses con clase madura que la receta define a partir de M: de `primer_mes` a M−2 mientras no pasen de
             `max_meses`; después, los últimos `max_meses` (M−6…M−2 con cinco). Sin tope (`max_meses: null`,
             todos-los-meses), de `primer_mes` a M−2 entera (para 202009: 201903–202007, 17 meses). Termina en M−2
             porque la clase de t necesita t+1 y t+2, y el archivo de M acaba de llegar.
  variables  las guardadas de cada mes de la ventana, features/<mes>.parquet (las deja la etapa `features` de cada
             corrida; las de los meses anteriores al primero, `guardar_variables` al preparar la carpeta). No se
             recalculan acá: si falta un mes, el reajuste no está disponible.
  etiqueta   la regla única de clases (evaluacion/target.py) con la presencia en la historia y en el archivo de M:
             positivo = BAJA+1 o BAJA+2 = el cliente de t no está en t+2.
  modelos    un Dataset binado y un modelo por semilla, con las mismas funciones que la fábrica
             (entrenamiento.fabrica: matriz, dataset_binado, parametros): con las mismas filas dan el mismo modelo.
             Con muestreo de CONTINUA en la receta (la de la sustituta, M25), cada semilla entrena como en la fábrica:
             el Dataset binado con TODAS las filas de la ventana, las filas y pesos de filas_y_pesos (todas las bajas
             y round(f · n_continua) CONTINUA sorteadas con la semilla, con peso 1/f) y Dataset.subset con esos pesos.
  resultado  todo o nada: se entrena en modelos_reajuste/.tmp-<M>-<pid>/ y, solo si terminaron todas las semillas, se
             escribe reajuste.json (ventana, filas, positivos, semillas, sha256 de cada modelo, segundos) y la carpeta
             pasa a modelos_reajuste/<M>/.

Ensamble rodante (RE01, PLAN_PRUEBAS.md § 47; opción `rodante` de la estrategia, apagada si no está): cuando el
reajuste del mes estuvo disponible, la etapa promedia sus modelos con los de los reajustes completos de los `rodante`
meses anteriores que estén en la carpeta (`anteriores`); el reporte dice de qué meses son. Si el del mes no estuvo,
nada cambia (no se usan los viejos solos).

Candado: no entrena si la ventana tiene un mes posterior a M−2 o no es la que da `ventana(M, receta)`, ni si el
catálogo de la carpeta no es el que se verificó al prepararla. El comando no acepta hiperparámetros, rondas, semillas,
meses ni corte: todo sale del catálogo y de M. El candado de la fábrica (201912) no cambia: acá no se elige nada, se
aplica la receta a los meses que llegan (consigna F1).

Lo lanza la etapa `reajuste` de la corrida (etapas/reajuste.py) como proceso hijo con un plazo: si no termina, se lo
corta y la corrida sigue con las demás estrategias.

El hijo no queda huérfano ni pasado de hora: entre semilla y semilla comprueba que su padre siga vivo y que no haya
vencido la hora límite que le pasó la etapa (--limite, hora absoluta); si no, borra lo que tenía a medias y sale.
--limite y --entrada-sha256 (la huella del archivo de entrada que ya calculó la corrida) son de procedencia y de
control, no de la receta.

Uso: python -m pipeline_competencia02.reajuste entrenar --ejecucion <carpeta> --mes 202003 --actual <parquet del mes>
                                                        [--limite <hora unix>] [--entrada-sha256 <huella>]
     python -m pipeline_competencia02.reajuste variables --ejecucion <carpeta>   # rehace las features/ que falten
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
import time
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import psutil

from entrenamiento import fabrica as F
from evaluacion import target as T
from . import calidad
from . import catalogo as K
from .comun import HILOS, Entorno, anterior, escribir_atomico, sha256, siguiente
from .features import KEYS, crear_src, sql_mes

CARPETA = "modelos_reajuste"     # <carpeta>/modelos_reajuste/<M>/: reajuste.json y un modelo por semilla
VARIABLES = "features"           # <carpeta>/features/<mes>.parquet: las variables de cada mes
MANIFIESTO = "reajuste.json"
PLAZO_ENV = "DMEYF_REAJUSTE_PLAZO_S"   # pisa el plazo de la receta (segundos desde el inicio del comando; 0 = no intentar)
SALIDA_NO_DISPONIBLE = 3         # código de salida del comando cuando el reajuste no se puede hacer (motivo en stdout)
SALIDA_PLAZO, SALIDA_SIN_PADRE = 4, 5   # el hijo cortó solo: venció la hora límite, o murió el proceso que lo lanzó
LIMITE_S = K.LIMITE_S            # el límite de la consigna por mes (900 s)
RESERVA_S = 120                  # margen que se le deja a la corrida además de lo que tardan las etapas siguientes
DESPUES_POR_DEFECTO_S = 100      # etapas desde la inferencia hasta el final, si la carpeta todavía no midió ningún mes
ETAPAS_ANTES = ("recepcion_s", "validacion_s", "perfil_s", "calidad_s", "features_s", "verificacion_features_s",
                "reajuste_s")    # claves de `tiempos` del reporte del mes hasta el reajuste inclusive
PREFIJO_MOTIVO = "NO DISPONIBLE: "


class NoDisponible(Exception):
    """El reajuste del mes no se puede hacer. El mensaje es el motivo que muestra el reporte: lo arma este módulo,
    sin rutas de la máquina ni datos de clientes (el reporte se publica)."""


class Interrumpido(Exception):
    """El entrenamiento cortó solo, entre semillas: venció la hora límite o murió el proceso que lo lanzó."""

    def __init__(self, codigo: int, texto: str):
        self.codigo = codigo
        super().__init__(texto)


def seguir(padre: int, limite: float | None) -> None:
    """Entre semillas: lanza Interrumpido si el proceso ya no es hijo de `padre` (la corrida murió: nadie va a usar
    estos modelos) o si pasó la hora límite (`limite`, time.time())."""
    if os.getppid() != padre:
        raise Interrumpido(SALIDA_SIN_PADRE, "el proceso que lanzó el reajuste ya no está: se deja de entrenar")
    if limite is not None and time.time() > limite:
        raise Interrumpido(SALIDA_PLAZO, "venció la hora límite del reajuste: se deja de entrenar")


def pico_memoria_mb() -> int | None:
    """Pico de memoria residente de este proceso (Linux lo da en KB y macOS en bytes); None en Windows."""
    try:
        import resource
    except ImportError:
        return None
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(pico / 2**20) if platform.system() == "Darwin" else round(pico / 2**10)


def estrategia(cat: dict) -> dict | None:
    """La estrategia de reajuste del catálogo, o None (catalogo.validar admite a lo sumo una)."""
    return next((e for e in cat["estrategias"] if K.es_reajuste(e)), None)


def tope(receta: dict) -> float:
    """El máximo de meses de la ventana: `max_meses`, o infinito si la receta no tiene tope (null)."""
    v = receta["ventana"]["max_meses"]
    return float("inf") if v is None else int(v)


def ventana(mes: int, receta: dict) -> list[int]:
    """Meses de entrenamiento del reajuste de `mes`: de `primer_mes` a M−2 y, como mucho, los últimos `max_meses`."""
    v = receta["ventana"]
    meses, m = [], anterior(anterior(mes))
    while m >= int(v["primer_mes"]) and len(meses) < tope(receta):
        meses.append(m)
        m = anterior(m)
    return meses[::-1]


def comprobar_ventana(meses, mes: int, receta: dict) -> None:
    """Candado del reajuste, antes de leer ningún dato: ningún mes posterior a M−2 y exactamente la ventana de la
    receta."""
    meses, ultimo = [int(m) for m in meses], anterior(anterior(mes))
    fuera = [m for m in meses if m > ultimo]
    if fuera:
        raise NoDisponible(f"la ventana tiene meses sin clase madura para {mes} (posteriores a {ultimo}): {fuera}")
    if not meses or meses != ventana(mes, receta):
        raise NoDisponible(f"la ventana {meses} no es la que la receta define para {mes}: {ventana(mes, receta)}")


def meses_a_guardar(hasta: int, receta: dict) -> list[int]:
    """Meses de la historia inicial (termina en `hasta`) cuyas variables puede pedir alguna ventana: los `max_meses`
    + 1 últimos (seis con cinco: el primer mes a procesar pide hasta−5…hasta−1 y el segundo, hasta−4…hasta), sin
    pasar de `primer_mes`. Sin tope, todos desde `primer_mes` (201903–201912 para una carpeta que empieza en 202001)."""
    v = receta["ventana"]
    meses, m = [], hasta
    while m >= int(v["primer_mes"]) and len(meses) < tope(receta) + 1:
        meses.append(m)
        m = anterior(m)
    return meses[::-1]


def ruta_variables(raiz: Path, mes: int) -> Path:
    return Path(raiz) / VARIABLES / f"{mes}.parquet"


def carpeta(raiz: Path, mes: int) -> Path:
    return Path(raiz) / CARPETA / str(mes)


def archivos_historia(raiz: Path) -> dict[int, Path]:
    return {int(p.stem.split("=")[1]): p for p in (Path(raiz) / "historia").glob("foto_mes=*.parquet")}


def guardar_variables(raiz: Path, meses: list[int], hasta: int | None = None, hilos: int = HILOS) -> dict:
    """Calcula y guarda features/<mes>.parquet de `meses` con la historia de la carpeta, por el camino de la fábrica
    (features.crear_src: máscara de variables rotas de calidad.py, tratamiento, limpieza y relleno del catálogo, y
    sql_mes), que da lo mismo que la etapa `features` de la corrida de ese mes. Lee la historia hasta `hasta` (por
    defecto, el último de `meses`): con meses posteriores el resultado es el mismo, porque las variables de un mes solo
    miran hacia atrás. Fuera del límite de tiempo: lo llama preparar_ejecucion."""
    raiz = Path(raiz)
    if not meses:
        return {"meses": [], "segundos": 0.0}
    cfg = json.loads((raiz / "entorno.json").read_text(encoding="utf-8"))["catalogo"]
    t0 = time.perf_counter()
    hist = archivos_historia(raiz)
    falta = [m for m in meses if m not in hist]
    if falta:
        raise FileNotFoundError(f"la historia de la carpeta no tiene {falta}")
    hasta = max(meses) if hasta is None else hasta
    archivos = [hist[m].as_posix() for m in sorted(hist) if m <= hasta]
    (raiz / VARIABLES).mkdir(exist_ok=True)
    temporal = raiz / "tmp" / f"duckdb_variables_{os.getpid()}"
    con = duckdb.connect()
    try:
        con.execute(f"SET threads = {hilos}")
        con.execute("SET memory_limit = '4GB'")
        con.execute(f"SET temp_directory = '{temporal.as_posix()}'")
        con.execute(f"CREATE TEMP VIEW crudo AS SELECT * FROM read_parquet({archivos})")
        cols = [c for c, *_ in con.execute("DESCRIBE crudo").fetchall() if c not in KEYS]
        props = calidad.proporciones_por_mes(con, "crudo", cols)
        rotas = {m: v for m, v in calidad.detectar_historia(props, calidad.umbrales()).items() if v}
        ruta_est = raiz / "modelos" / "estrategias.json"
        bloques_cat = K.bloques(json.loads(ruta_est.read_text(encoding="utf-8"))) if ruta_est.exists() else ()
        crear_src(con, "crudo", rotas, cfg.get("tratamiento") or "ninguno", cfg.get("limpieza"), cfg.get("relleno"),
                  bloques=bloques_cat, escala=(cfg.get("variables") or {}).get("escala"))
        filas = {}
        for m in meses:
            destino = ruta_variables(raiz, m)
            tmp = destino.with_name(destino.name + f".tmp-{os.getpid()}")
            con.execute(f"COPY ({sql_mes('src', cols, m, bloques_cat)}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
            filas[str(m)] = con.execute(f"SELECT count(*) FROM read_parquet('{tmp.as_posix()}')").fetchone()[0]
            os.replace(tmp, destino)
    finally:
        con.close()
        shutil.rmtree(temporal, ignore_errors=True)
    return {"meses": [int(m) for m in meses], "filas": filas, "historia_hasta": hasta,
            "segundos": round(time.perf_counter() - t0, 1)}


def plazo_s(receta: dict) -> float:
    """Plazo declarado del reajuste, en segundos desde el inicio del comando: el de la receta, o
    DMEYF_REAJUSTE_PLAZO_S. Siempre menor que el límite de la corrida (900 s). El que se aplica es plazo_efectivo."""
    v = os.environ.get(PLAZO_ENV)
    plazo = float(receta["plazo_s"] if v in (None, "") else v)
    if not 0 <= plazo < LIMITE_S:
        raise ValueError(f"el plazo del reajuste tiene que estar entre 0 y {LIMITE_S} s, sin llegar: {plazo:g}")
    return plazo


def despues_medido(raiz: Path) -> float | None:
    """Lo que tardó en esta carpeta (en esta máquina) la corrida desde que terminó el reajuste hasta el final: el
    mayor valor entre los meses completados, total del mes menos las etapas hasta el reajuste. None si no hay ninguno."""
    valores = []
    for p in (Path(raiz) / "registro" / "meses").glob("*.json"):
        est = json.loads(p.read_text(encoding="utf-8"))
        rep = Path(raiz) / "diagnosticos" / str(est.get("mes")) / "reporte.json"
        if est.get("estado") != "completado" or est.get("recuperado") or not est.get("total_desde_entrada_s") \
                or not rep.exists():
            continue
        t = json.loads(rep.read_text(encoding="utf-8")).get("tiempos", {})
        valores.append(float(est["total_desde_entrada_s"]) - sum(float(t.get(k) or 0) for k in ETAPAS_ANTES))
    return max(valores) if valores else None


def plazo_efectivo(receta: dict, raiz: Path) -> dict:
    """El plazo que se aplica: min(plazo declarado, 900 − reserva), con reserva = lo que tardan las etapas siguientes
    en esta carpeta (medido en los meses ya completados; si no hay, DESPUES_POR_DEFECTO_S) + RESERVA_S. Así una
    máquina más lenta que la VM acorta sola el plazo a partir del segundo mes. `minimo_s`: lo que hace falta para
    que valga la pena empezar, lo fijo más una semilla según `receta.tiempo` (0 si la receta no lo trae)."""
    declarado, medido = plazo_s(receta), despues_medido(raiz)
    despues = DESPUES_POR_DEFECTO_S if medido is None else medido
    t = receta.get("tiempo") or {}
    return {"declarado_s": declarado, "despues_s": round(despues, 1), "despues_medido": medido is not None,
            "plazo_s": 0.0 if declarado == 0 else max(0.0, min(declarado, LIMITE_S - despues - RESERVA_S)),
            "minimo_s": float(t.get("fijo_s") or 0) + float(t.get("s_por_semilla") or t.get("s_por_semilla_5_meses") or 0)}


def guardado(raiz: Path, mes: int) -> dict | None:
    """El resultado del reajuste de `mes` que quedó en la carpeta (disponible o no), o None si no se intentó."""
    p = carpeta(raiz, mes) / MANIFIESTO
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def anteriores(raiz: Path, mes: int, e: dict, huella: str) -> list[dict]:
    """RE01 (ensamble rodante, PLAN_PRUEBAS.md § 47): los reajustes de los `e["rodante"]` meses anteriores a `mes` que
    sirven para promediar con el de este mes: guardados en la carpeta, disponibles, del mismo catálogo (`huella`), con
    las semillas de la receta y cada modelo con el sha256 de su manifiesto. Un mes que no cumple se saltea (no se
    rehace ni se busca otro más viejo). Del más reciente al más viejo."""
    out, m = [], mes
    for _ in range(int(e.get("rodante") or 0)):
        m = anterior(m)
        res = guardado(raiz, m)
        if not res or not res.get("disponible") or res.get("catalogo_sha256") != huella \
                or [x["semilla"] for x in res["modelos"]] != list(e["receta"]["semillas"]):
            continue
        if all((Path(raiz) / CARPETA / x["archivo"]).exists() and sha256(Path(raiz) / CARPETA / x["archivo"]) == x["sha256"]
               for x in res["modelos"]):
            out.append(res)
    return out


def marcar_fallido(raiz: Path, mes: int, motivo: str) -> None:
    """Un resultado disponible cuyos modelos después no sirvieron (no verifican, o no puntúan) pasa a no disponible,
    con el motivo: un reintento del mes no vuelve a usar esos modelos. Conserva de quién era (catálogo y entrada)."""
    previo = guardado(raiz, mes) or {}
    escribir_atomico(carpeta(raiz, mes) / MANIFIESTO, {
        "disponible": False, "mes": mes, "motivo": motivo, "fallo_despues_de_entrenar": True,
        **{k: previo.get(k) for k in ("estrategia", "ventana", "catalogo_sha256", "entrada_sha256")}})


def entrenamiento_en_curso(raiz: Path, mes: int) -> int | None:
    """El pid de otro proceso de reajuste vivo con una carpeta a medias de `mes` (el hijo de un intento que murió), o
    None. Las carpetas a medias de procesos que ya no existen se borran."""
    en_curso = None
    for d in (Path(raiz) / CARPETA).glob(f".tmp-{mes}-*"):
        pid = int(d.name.rsplit("-", 1)[1])
        try:
            vivo = pid != os.getpid() and "pipeline_competencia02.reajuste" in " ".join(psutil.Process(pid).cmdline())
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            vivo = False
        if vivo:
            en_curso = pid
        else:
            shutil.rmtree(d, ignore_errors=True)
    return en_curso


def guardar_no_disponible(raiz: Path, mes: int, datos: dict) -> dict:
    """Deja escrito que el reajuste de `mes` no estuvo disponible, con el motivo. Si ya hay un resultado guardado, no
    lo pisa: vale el primero (un reintento no cambia de opinión)."""
    if guardado(raiz, mes) is None:
        carpeta(raiz, mes).mkdir(parents=True, exist_ok=True)
        escribir_atomico(carpeta(raiz, mes) / MANIFIESTO, {"disponible": False, "mes": mes, **datos})
    return guardado(raiz, mes)


def cargar(con, env: Entorno, mes: int, meses: list[int], receta: dict, actual: Path,
           predictores: list[str], pred_modelo: list[str] | None = None, con_clases: bool = False):
    """X (float64, NULL -> NaN) y la etiqueta binaria de la ventana, ordenadas por mes y cliente como en la fábrica.
    Primero el candado; después comprueba que estén las variables de cada mes y que cada mes tenga t+1 y t+2 (en la
    historia o en `actual`, el archivo tipado del mes que se procesa)."""
    comprobar_ventana(meses, mes, receta)
    faltan = [m for m in meses if not ruta_variables(env.raiz, m).exists()]
    if faltan:   # el motivo va al reporte: sin rutas de la máquina
        raise NoDisponible(f"faltan las variables guardadas de {faltan} ({VARIABLES}/<mes>.parquet); no se "
                           "recalculan dentro del plazo. Se repite en cada mes siguiente cuya ventana incluya ese mes "
                           "(sin tope de meses, en todos) hasta rehacerlas con `python -m "
                           "pipeline_competencia02.reajuste variables --ejecucion <carpeta>`")
    hist = archivos_historia(env.raiz)
    hist[mes] = Path(actual)   # la lista de clientes de M es la que madura la clase de M−2
    en_actual = con.execute(f"SELECT list(DISTINCT foto_mes ORDER BY foto_mes) FROM "
                            f"read_parquet('{env.leer(actual)}')").fetchone()[0]
    if en_actual != [mes]:
        raise NoDisponible(f"el archivo del mes que se procesa tiene que traer solo {mes}; trae {en_actual}")
    for t in meses:
        for k in (siguiente(t), siguiente(siguiente(t))):
            if k not in hist:
                raise NoDisponible(f"{t} todavía no tiene clase: falta {k} en la historia")
    presencia = [env.leer(hist[m]) for m in sorted(hist) if meses[0] <= m <= mes]
    variables = [env.leer(ruta_variables(env.raiz, m)) for m in meses]
    con.execute(f"CREATE TEMP VIEW presencia AS SELECT numero_de_cliente, foto_mes FROM read_parquet({presencia})")
    con.execute(f"CREATE TEMP VIEW f AS SELECT * FROM read_parquet({variables})")
    columnas = [c for c, *_ in con.execute("DESCRIBE f").fetchall() if c not in KEYS]
    if columnas != predictores:
        raise NoDisponible("las variables guardadas no son las que esperan los modelos del catálogo (nombres u orden)")
    con.execute("CREATE TEMP TABLE j AS SELECT f.numero_de_cliente, f.foto_mes, e.clase_ternaria, "
                "row_number() OVER (ORDER BY f.foto_mes, f.numero_de_cliente) - 1 AS fila "
                f"FROM f JOIN ({T.sql_etiquetas('presencia', meses)}) e USING (numero_de_cliente, foto_mes)")
    lista = ", ".join(str(m) for m in meses)
    n_f, meses_f = con.execute("SELECT count(*), list(DISTINCT foto_mes ORDER BY foto_mes) FROM f").fetchone()
    n_h = con.execute(f"SELECT count(*) FROM presencia WHERE foto_mes IN ({lista})").fetchone()[0]
    n = con.execute("SELECT count(*) FROM j").fetchone()[0]
    if not (n == n_f == n_h) or meses_f != meses:
        raise NoDisponible(f"las variables guardadas no coinciden con la historia de {meses[0]}–{meses[-1]}: "
                           f"{n_f} filas de variables, {n_h} clientes en la historia, {n} con etiqueta")
    r = con.execute("SELECT foto_mes, clase_ternaria, clase_ternaria <> 'CONTINUA' AS positivo FROM j ORDER BY fila").fetchnumpy()
    positivo = np.asarray(r["positivo"], bool)
    por_mes = {str(m): {"filas": int((r["foto_mes"] == m).sum()),
                        "positivos": int(positivo[r["foto_mes"] == m].sum())} for m in meses}
    X_mat = F.matriz(con, pred_modelo or predictores, n)
    if con_clases:
        clase_arr = np.array([F.CLASES[c] for c in r["clase_ternaria"]], dtype="int8")
        return X_mat, positivo.astype("int8"), clase_arr, por_mes
    return X_mat, positivo.astype("int8"), por_mes


def datos_de_la_semilla(datos: lgb.Dataset, etiqueta: np.ndarray, receta: dict, semilla: int, clase: np.ndarray | None = None) -> tuple:
    r_fp = {"muestreo": receta.get("muestreo_continua"), "semilla": semilla}
    if receta.get("pesos_clase"):
        r_fp["pesos_clase"] = receta["pesos_clase"]
    fp = F.filas_y_pesos(r_fp, clase if clase is not None else etiqueta)
    if fp is None:
        return datos, None
    filas, pesos = fp
    ds = datos.subset(filas).construct()
    ds.set_weight(pesos)   # después de construct, como en la fábrica
    return ds, {"filas": int(len(filas)), "continua": int((etiqueta[filas] == 0).sum()),
                "suma_pesos": float(pesos.sum()), "sha256_filas": F.huella_filas(filas)}


def un_modelo(datos: lgb.Dataset, etiqueta: np.ndarray, receta: dict, semilla: int, objetivo: str, hilos: int,
              carpeta_modelos: Path, prefijo: str, clase: np.ndarray | None = None) -> dict:
    t = time.perf_counter()
    ds, muestra = datos_de_la_semilla(datos, etiqueta, receta, semilla, clase=clase)
    b = lgb.train(F.parametros(receta["params"], semilla, objetivo, None, hilos), ds, num_boost_round=receta["rondas"])
    archivo = Path(carpeta_modelos) / f"semilla_{semilla}.txt"
    b.save_model(str(archivo))
    return {"semilla": semilla, "archivo": f"{prefijo}/{archivo.name}", "sha256": sha256(archivo),
            "rondas": b.current_iteration(), "arboles": b.num_trees(), "entrenar_s": round(time.perf_counter() - t, 1),
            **({"muestra": muestra} if muestra else {})}


def entrenar(raiz: Path, mes: int, actual: Path, hilos: int = HILOS, limite: float | None = None,
             entrada_sha256: str | None = None) -> dict:
    """El reajuste de `mes`, completo o nada: devuelve el manifiesto que quedó en modelos_reajuste/<mes>/. Lanza
    NoDisponible (con el motivo) si el candado, el catálogo, las variables o las clases no lo permiten, e
    Interrumpido si entre semillas venció `limite` (hora absoluta) o murió el proceso padre; en cualquier caso no
    queda nada a medias. `entrada_sha256`: la huella del archivo de entrada que calculó la corrida (procedencia)."""
    t0, padre = time.perf_counter(), os.getppid()
    env = Entorno(Path(raiz))
    if entrada_sha256 is None:
        entrada_sha256 = sha256(env.raiz / "input" / f"{mes}.csv")
    ruta_cat = env.raiz / "modelos" / "estrategias.json"
    huella = sha256(ruta_cat)
    if huella != env.cfg["catalogo"]["sha256"]:
        raise NoDisponible("el catálogo de la carpeta cambió desde que se preparó")
    cat = json.loads(Path(env.leer(ruta_cat)).read_text(encoding="utf-8"))
    K.validar(cat)
    e = estrategia(cat)
    if e is None:
        raise NoDisponible("el catálogo de la carpeta no tiene una estrategia de reajuste")
    if guardado(env.raiz, mes) is not None:
        raise NoDisponible(f"el reajuste de {mes} ya tiene un resultado guardado: no se vuelve a entrenar")
    receta = e["receta"]
    meses = ventana(mes, receta)
    if not meses:
        raise NoDisponible(f"{mes} no tiene meses con clase madura desde {receta['ventana']['primer_mes']}")
    predictores = [c for c, _ in json.loads(Path(env.leer(env.raiz / "modelos" / "predictores.json"))
                                            .read_text(encoding="utf-8"))["predictores"]]
    pred_e = K.predictores_de(e, predictores)
    clase = None
    con = duckdb.connect()
    try:
        con.execute(f"SET threads = {hilos}")
        if receta.get("pesos_clase"):
            X, etiqueta, clase, por_mes = cargar(con, env, mes, meses, receta, Path(actual), predictores, pred_modelo=pred_e, con_clases=True)
        else:
            X, etiqueta, por_mes = cargar(con, env, mes, meses, receta, Path(actual), predictores, pred_modelo=pred_e)
    finally:
        con.close()
    if not 0 < int(etiqueta.sum()) < len(etiqueta):
        raise NoDisponible(f"la ventana {meses[0]}–{meses[-1]} no tiene las dos clases")
    carga_s = round(time.perf_counter() - t0, 1)
    print(f"reajuste {mes}: ventana {meses[0]}–{meses[-1]}, {len(etiqueta)} filas, {int(etiqueta.sum())} positivos, "
          f"carga {carga_s} s", flush=True)
    trabajo = env.raiz / CARPETA / f".tmp-{mes}-{os.getpid()}"
    trabajo.mkdir(parents=True)
    try:
        datos = F.dataset_binado(X, etiqueta, pred_e, receta["params"])   # todas las filas de la ventana
        modelos = []
        for s in receta["semillas"]:
            seguir(padre, limite)   # antes de cada semilla: ¿sigue la corrida?, ¿queda tiempo?
            modelos.append(un_modelo(datos, etiqueta, receta, s, e["objetivo"], hilos, trabajo, str(mes), clase=clase))
            print(f"  semilla {s}: {modelos[-1]['entrenar_s']} s", flush=True)
            if os.environ.get("PIPELINE_C02_FALLA") == "demora_en_reajuste":   # solo para pruebas: una semilla
                for _ in range(150):                                             # «lenta», de 30 s como mucho
                    time.sleep(0.2)
                    seguir(padre, limite)
        seguir(padre, limite)
        man = {"disponible": True, "mes": mes, "estrategia": e["id"], "ventana": meses,
               "filas": int(len(etiqueta)), "positivos": int(etiqueta.sum()), "por_mes": por_mes,
               "semillas": list(receta["semillas"]), "rondas": receta["rondas"], "modelos": modelos,
               "catalogo_sha256": huella, "entrada_sha256": entrada_sha256,
               "hilos": hilos, "carga_s": carga_s, "segundos": round(time.perf_counter() - t0, 1),
               "pico_memoria_mb": pico_memoria_mb(),   # del proceso que entrenó (la matriz de la ventana y el Dataset)
               "entorno": {"plataforma": platform.platform(), "python": platform.python_version(),
                           "lightgbm": lgb.__version__, "numpy": np.__version__, "duckdb": duckdb.__version__}}
        escribir_atomico(trabajo / MANIFIESTO, man)
        os.rename(trabajo, carpeta(env.raiz, mes))   # todo o nada: falla si ya hay un resultado guardado
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)   # si no llegó a renombrarse, no queda nada a medias
    return man


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Reajuste mensual: aplica la receta del catálogo de la carpeta.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("entrenar", help="lo lanza la etapa `reajuste` de la corrida, con un plazo")
    p.add_argument("--ejecucion", type=Path, required=True)
    p.add_argument("--mes", type=int, required=True)
    p.add_argument("--actual", type=Path, required=True, help="el archivo tipado del mes que se está procesando")
    p.add_argument("--limite", type=float, help="hora límite absoluta (time.time()): entre semillas, si pasó, sale")
    p.add_argument("--entrada-sha256", help="sha256 del archivo de entrada del mes, ya calculado por la corrida")
    p = sub.add_parser("variables", help="rehace las features/<mes>.parquet que falten (carpeta restaurada)")
    p.add_argument("--ejecucion", type=Path, required=True)
    a = ap.parse_args(argv)
    raiz = a.ejecucion.resolve()
    if a.cmd == "variables":
        cat = json.loads((raiz / "modelos" / "estrategias.json").read_text(encoding="utf-8"))
        e = estrategia(cat)
        if e is None:
            print("el catálogo de la carpeta no tiene una estrategia de reajuste: nada que guardar")
            return 0
        faltan = [m for m in meses_a_guardar(max(archivos_historia(raiz)), e["receta"])
                  if not ruta_variables(raiz, m).exists()]
        print(json.dumps(guardar_variables(raiz, faltan), ensure_ascii=False))
        return 0
    try:
        man = entrenar(raiz, a.mes, a.actual, limite=a.limite, entrada_sha256=a.entrada_sha256)
    except NoDisponible as x:
        print(PREFIJO_MOTIVO + str(x), flush=True)
        return SALIDA_NO_DISPONIBLE
    except Interrumpido as x:
        print(f"reajuste {a.mes}: {x}", flush=True)
        return x.codigo
    print(f"reajuste {a.mes}: {len(man['modelos'])} modelos en {man['segundos']} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
