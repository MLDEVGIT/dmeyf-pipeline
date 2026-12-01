"""Registro de una corrida en la base (diseño, decisión 5): una fila de `corrida` por intento, una de `etapa` por etapa
y los eventos en el momento en que ocurren.

    reg = RegistroCorrida.abrir(con, "ensayo", tipo="mensual", mes=202001, huella_catalogo=..., huella_entrada=...)
    res = ejecutar(etapas, ctx, oyentes=[reg])       # escribe cada etapa al empezar y al terminar
    reg.cerrar("completada", codigo=0)

Es un oyente del ejecutor (ejecutor.Oyente) y además un manejador de logging: cada registro de log del pipeline pasa
a `evento` con la etapa en curso. La conexión es propia y en autocommit, así que cada fila se ve enseguida desde
otra conexión (la consulta en vivo), y lo único que se actualiza es el estado y el fin de corridas y etapas.
"""
from __future__ import annotations

import getpass
import hashlib
import json
import logging
import os
import platform
import socket
import subprocess
import threading
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import psutil

from .registro import comprobar_version, insertar_lote, usar_esquema

RAIZ = Path(__file__).resolve().parents[1]
LATIDO_S = float(os.environ.get("DMEYF_LATIDO_S", "10"))              # cada cuánto escribe el latido
UMBRAL_LATIDO_S = float(os.environ.get("DMEYF_UMBRAL_LATIDO_S", "120"))  # sin latido por más que esto = interrumpida


class CorridaEnCurso(RuntimeError):
    """Ya hay una corrida en curso del mismo mes y entorno, viva (su proceso existe o su latido es reciente)."""


class CorridaReemplazada(RuntimeError):
    """La corrida dejó de ser la vigente (dada por interrumpida o liberada) y no puede publicar."""
PAQUETES = ("lightgbm", "duckdb", "numpy", "pandas", "pyarrow", "pg8000", "cloud-sql-python-connector")
NIVEL = {logging.ERROR: "error", logging.WARNING: "aviso"}


def estado_git(raiz: Path = RAIZ) -> tuple[str | None, bool | None]:
    """(commit, hay cambios sin commitear en archivos versionados); (None, None) si no hay git."""
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=raiz, capture_output=True, text=True,
                                check=True).stdout.strip()
        cambios = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=raiz,
                                 capture_output=True, text=True, check=True).stdout.strip()
        return commit, bool(cambios)
    except (OSError, subprocess.CalledProcessError):
        return None, None


def etiqueta_git(raiz: Path = RAIZ) -> str | None:
    """La etiqueta que apunta exactamente al commit actual, o None."""
    try:
        return subprocess.run(["git", "describe", "--exact-match", "--tags", "HEAD"], cwd=raiz, capture_output=True,
                              text=True, check=True).stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def version_congelada(esquema: str, git=estado_git, etiqueta=etiqueta_git) -> str | None:
    """None si se puede correr; si no, el motivo. En `produccion` solo se corre la versión etiquetada para la clase y
    sin cambios sin commitear (decisión 13): así la clase corre exactamente lo que se ensayó."""
    if esquema != "produccion":
        return None
    commit, cambios = git()
    if commit is None:
        return "produccion exige un repositorio git (para atar la corrida a un commit etiquetado)"
    if cambios:
        return "produccion no corre con cambios sin commitear"
    if not etiqueta():
        return f"produccion solo corre desde un commit etiquetado (HEAD {commit[:12]} no tiene etiqueta)"
    return None


def versiones() -> dict:
    out = {}
    for p in PAQUETES:
        try:
            out[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            pass
    return out


def pico_memoria_mb() -> int:
    """Pico de memoria residente del proceso hasta ahora (Linux da KB y macOS bytes); el RSS actual sin `resource`."""
    try:
        import resource
        pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(pico / 2**20) if platform.system() == "Darwin" else round(pico / 2**10)
    except ImportError:  # Windows
        return round(psutil.Process().memory_info().rss / 2**20)


def huella(p: Path | None) -> str | None:
    if p is None or not Path(p).exists():
        return None
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def proceso_vivo(pid: int, creado: datetime | None) -> bool:
    """El pid puede reutilizarse: se exige además la misma hora de creación del proceso."""
    try:
        return creado is not None and abs(psutil.Process(pid).create_time() - creado.timestamp()) < 1e-3
    except psutil.NoSuchProcess:
        return False


def marcar_interrumpidas(con, tipo: str, mes: int | None, umbral_s: float | None = None) -> list[int]:
    """Corridas en curso del mes que ya no corren, que pasan a `interrumpida` para poder reintentar el mes:
    - de esta máquina, cuyo proceso ya no existe (se toman de inmediato, sin esperar el latido);
    - de cualquier máquina, cuyo latido es más viejo que el umbral (comparado con el reloj de la base)."""
    umbral_s = UMBRAL_LATIDO_S if umbral_s is None else umbral_s
    cur = con.cursor()
    cur.execute("SELECT id, maquina, pid, proceso_creado, latido < now() - make_interval(secs => %s) FROM corrida "
                "WHERE tipo = %s AND mes = %s AND estado = 'en_curso'", (umbral_s, tipo, mes))
    muertas = {}
    for i, maquina, pid, creado, viejo in cur.fetchall():
        if maquina == socket.gethostname() and not proceso_vivo(pid, creado):
            muertas[i] = "proceso terminado sin cerrar la corrida"
        elif viejo:
            muertas[i] = f"sin latido hace más de {umbral_s:g} s"
    for i, motivo in muertas.items():
        cur.execute("UPDATE corrida SET estado = 'interrumpida', fin = now(), motivo = %s "
                    "WHERE id = %s AND estado = 'en_curso'", (motivo, i))
    cur.close()
    return sorted(muertas)


class RegistroCorrida(logging.Handler):
    def __init__(self, con, corrida_id: int):
        super().__init__(level=logging.INFO)
        self.con, self.id = con, corrida_id
        self.etapa: str | None = None
        self.candado = threading.Lock()   # la conexión la usan el hilo de la corrida y el que escribe los eventos
        self.orden = 0

    # ------------------------------------------------------------------ corrida
    @classmethod
    def abrir(cls, con, esquema: str, tipo: str, mes: int | None, estado: str = "en_curso", motivo: str | None = None,
              huella_catalogo: str | None = None, huella_config: str | None = None,
              huella_entrada: str | None = None, raiz_git: Path = RAIZ) -> "RegistroCorrida":
        """Inserta la corrida. Antes comprueba que el esquema tenga las migraciones del código (si no, se niega)."""
        con.commit()            # si la conexión ya tenía una transacción abierta, el autocommit no la confirmaría
        con.autocommit = True
        comprobar_version(con, esquema)
        usar_esquema(con, esquema)
        if estado == "en_curso":
            marcar_interrumpidas(con, tipo, mes)
        commit, cambios = estado_git(raiz_git)
        proc = psutil.Process()
        cur = con.cursor()
        try:
            cur.execute(
                "INSERT INTO corrida (tipo, mes, estado, quien, maquina, pid, proceso_creado, commit_git, "
                "cambios_sin_commit, huella_catalogo, huella_config, huella_entrada, version_python, paquetes, motivo, "
                "fin) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
                "CASE WHEN %s = 'en_curso' THEN NULL ELSE now() END) RETURNING id",
                (tipo, mes, estado, os.environ.get("DMEYF_QUIEN") or getpass.getuser(), socket.gethostname(),
                 os.getpid(), datetime.fromtimestamp(proc.create_time(), timezone.utc), commit, cambios,
                 huella_catalogo, huella_config, huella_entrada, platform.python_version(), json.dumps(versiones()),
                 motivo, estado))
        except Exception as e:
            cur.close()
            if "23505" in str(e):   # índice único: ya hay una corrida en curso del mes
                raise CorridaEnCurso(f"el mes {mes} ya tiene una corrida en curso con señales recientes") from e
            raise
        corrida_id = cur.fetchone()[0]
        cur.close()
        return cls(con, corrida_id)

    def cerrar(self, estado: str, codigo: int | None = None, motivo: str | None = None) -> None:
        with self.candado:
            self._cerrar(estado, codigo, motivo)

    def _cerrar(self, estado, codigo, motivo) -> None:
        cur = self.con.cursor()
        # si otro la dio por interrumpida o la liberó mientras corría, ese estado se conserva
        cur.execute("UPDATE corrida SET estado = CASE WHEN estado = 'en_curso' THEN %s ELSE estado END, "
                    "fin = coalesce(fin, now()), codigo_salida = %s, motivo = coalesce(motivo, %s) WHERE id = %s",
                    (estado, codigo, motivo, self.id))
        cur.close()

    def iniciar_latido(self, intervalo_s: float = LATIDO_S) -> None:
        """Un hilo aparte actualiza el latido mientras la corrida sigue en curso (la inferencia ocupa el hilo principal
        durante minutos). Se detiene con detener_latido o cuando la corrida deja de estar en curso."""
        self._parar = threading.Event()

        def latir():
            while not self._parar.wait(intervalo_s):
                try:
                    with self.candado:
                        cur = self.con.cursor()
                        cur.execute("UPDATE corrida SET latido = now() WHERE id = %s AND estado = 'en_curso'",
                                    (self.id,))
                        sigue = cur.rowcount == 1
                        cur.close()
                except Exception as e:  # noqa: BLE001 — un corte de red no mata el hilo: se reintenta en el próximo
                    logging.getLogger("pipeline_competencia02.registro_corrida").warning(
                        "latido de la corrida %s: la base no respondió (%r); se reintenta", self.id, e)
                    continue
                if not sigue:
                    return
        self._hilo = threading.Thread(target=latir, name=f"latido-{self.id}", daemon=True)
        self._hilo.start()

    def detener_latido(self) -> None:
        if getattr(self, "_parar", None):
            self._parar.set()
            self._hilo.join()

    def confirmar_vigente(self) -> None:
        """Antes de publicar: la corrida sigue siendo la vigente del mes. Si fue dada por interrumpida o liberada
        mientras corría, no publica (CorridaReemplazada)."""
        with self.candado:
            cur = self.con.cursor()
            cur.execute("UPDATE corrida SET latido = now() WHERE id = %s AND estado = 'en_curso'", (self.id,))
            vigente = cur.rowcount == 1
            cur.close()
        if not vigente:
            raise CorridaReemplazada(f"la corrida {self.id} ya no es la vigente del mes: no publica")

    # ------------------------------------------------------------------ publicación en dos pasos (decisión 5)
    def publicando(self, mes: int, sha_salida: str, sha_historia: str, sha_decisiones: str) -> None:
        """Paso 1, antes de mover los archivos: anota sus sha256 con estado `publicando`. Es una sola sentencia que
        además confirma que la corrida sigue vigente; si no lo es, no publica (CorridaReemplazada)."""
        with self.candado:
            cur = self.con.cursor()
            cur.execute("INSERT INTO publicacion (corrida_id, mes, estado, sha256_salida, sha256_historia, "
                        "sha256_decisiones) SELECT %s, %s, 'publicando', %s, %s, %s WHERE EXISTS "
                        "(SELECT 1 FROM corrida WHERE id = %s AND estado = 'en_curso')",
                        (self.id, mes, sha_salida, sha_historia, sha_decisiones, self.id))
            vigente = cur.rowcount == 1
            cur.close()
        if not vigente:
            raise CorridaReemplazada(f"la corrida {self.id} ya no es la vigente del mes: no publica")

    def publicado(self, corrida_id: int | None = None) -> None:
        """Paso 2, con los archivos ya en su lugar (o, en un reintento, verificados contra sus sha256)."""
        with self.candado:
            cur = self.con.cursor()
            cur.execute("UPDATE publicacion SET estado = 'publicado', publicada = coalesce(publicada, now()) "
                        "WHERE corrida_id = %s", (corrida_id or self.id,))
            cur.close()

    def huellas_publicadas(self, mes: int) -> dict | None:
        """La última publicación registrada del mes: {corrida_id, estado, salida, historia, decisiones}."""
        with self.candado:
            cur = self.con.cursor()
            cur.execute("SELECT corrida_id, estado, sha256_salida, sha256_historia, sha256_decisiones FROM publicacion "
                        "WHERE mes = %s ORDER BY creada DESC, corrida_id DESC LIMIT 1", (mes,))
            fila = cur.fetchone()
            cur.close()
        if not fila:
            return None
        return dict(zip(("corrida_id", "estado", "salida", "historia", "decisiones"), fila))

    def control_calidad(self, filas: list[tuple]) -> None:
        """Una fila por variable del mes: (corrida_id, mes, variable, prop_ceros, prop_faltantes, psi, decision).
        Todas en una sentencia (registro.insertar_lote, sin ON CONFLICT: la tabla solo agrega): la misma cantidad de
        idas y vueltas con 10 que con 152 variables, y todas las filas o ninguna (la conexión está en autocommit)."""
        with self.candado:
            cur = self.con.cursor()
            insertar_lote(cur, "control_calidad", ["corrida_id", "mes", "variable", "prop_ceros", "prop_faltantes",
                                                   "psi", "decision"], filas)
            cur.close()

    # ------------------------------------------------------------------ eventos
    def evento(self, nivel: str, mensaje: str, regla: str | None = None, datos=None, etapa: str | None = None) -> None:
        with self.candado:
            self._evento(nivel, mensaje, regla, datos, etapa)

    def _evento(self, nivel, mensaje, regla, datos, etapa) -> None:
        cur = self.con.cursor()
        cur.execute("INSERT INTO evento (corrida_id, etapa, nivel, regla, mensaje, datos) VALUES (%s, %s, %s, %s, %s, %s)",
                    (self.id, etapa or self.etapa, nivel, regla, mensaje,
                     None if datos is None else json.dumps(datos, default=str)))
        cur.close()

    def emit(self, record: logging.LogRecord) -> None:  # logging.Handler
        try:
            self.evento(NIVEL.get(record.levelno, "info"), record.getMessage()[:4000],
                        regla=getattr(record, "regla", None), etapa=getattr(record, "etapa", None))
        except Exception:  # noqa: BLE001 — un log que no se escribe no corta la corrida; el archivo de log lo tiene
            self.handleError(record)

    # ------------------------------------------------------------------ oyente del ejecutor
    def al_empezar(self, etapa: str, ctx) -> None:
        with self.candado:
            self._al_empezar(etapa)

    def _al_empezar(self, etapa: str) -> None:
        self.orden += 1
        self.etapa = etapa
        cur = self.con.cursor()
        cur.execute("INSERT INTO etapa (corrida_id, orden, nombre, estado, inicio) VALUES (%s, %s, %s, 'en_curso', now())",
                    (self.id, self.orden, etapa))
        cur.close()

    def al_terminar(self, r, ctx) -> None:
        with self.candado:
            self._al_terminar(r)

    def _al_terminar(self, r) -> None:
        cur = self.con.cursor()
        if r.estado == "omitida":
            self.orden += 1
            cur.execute("INSERT INTO etapa (corrida_id, orden, nombre, estado) VALUES (%s, %s, %s, 'omitida')",
                        (self.id, self.orden, r.nombre))
        else:
            pico = pico_memoria_mb()
            cur.execute("UPDATE etapa SET estado = %s, fin = now(), filas = %s, pico_memoria_mb = %s, error = %s, "
                        "traza = %s WHERE corrida_id = %s AND nombre = %s",
                        (r.estado, r.filas, pico, r.error, r.traza, self.id, r.nombre))
            if r.estado == "fallida":
                self._evento("error", f"{r.nombre}: {r.error}", None, None, r.nombre)
        cur.close()
        self.etapa = None


def cola_de_eventos(reg: RegistroCorrida, logger: logging.Logger):
    """Manda los registros de `logger` a la base desde otro hilo: el que loguea (la inferencia, por bloque) no espera a
    la base. La etapa se fija al encolar. Devuelve una función que vacía la cola y la cierra."""
    import queue
    from logging.handlers import QueueHandler, QueueListener
    cola: queue.Queue = queue.Queue()
    manejador = QueueHandler(cola)
    manejador.setLevel(logging.INFO)

    def con_etapa(record: logging.LogRecord) -> bool:
        record.etapa = reg.etapa
        return True
    manejador.addFilter(con_etapa)
    oyente = QueueListener(cola, reg)
    oyente.start()
    logger.addHandler(manejador)

    def cerrar() -> None:
        logger.removeHandler(manejador)
        oyente.stop()   # escribe lo que quedaba en la cola
    return cerrar


# --------------------------------------------------------------------------
# Operación (decisión 13): estado sin el tablero, toma forzada de un mes y carpeta contra base

def ultima_publicacion(con) -> dict | None:
    """El último mes publicado según la base, con sus sha256."""
    cur = con.cursor()
    cur.execute("SELECT mes, sha256_salida, sha256_historia, sha256_decisiones FROM publicacion "
                "WHERE estado = 'publicado' ORDER BY mes DESC, publicada DESC LIMIT 1")
    fila = cur.fetchone()
    cur.close()
    con.commit()
    return dict(zip(("mes", "salida", "historia", "decisiones"), fila)) if fila else None


def comprobar_carpeta_y_base(con, raiz: Path) -> str | None:
    """None si la carpeta de ejecución y la base son del mismo entorno; si no, el motivo del rechazo.
    Compara el último mes publicado en la base con el último de la carpeta (output/), y sus sha256."""
    salidas = sorted(raiz.glob("output/churn_*.csv"))
    mes_carpeta = int(salidas[-1].stem.split("_")[1]) if salidas else None
    ultima = ultima_publicacion(con)
    mes_base = ultima["mes"] if ultima else None
    if mes_carpeta != mes_base:
        # la carpeta puede ir un mes adelante si ese mes quedó publicándose (murió tras mover los archivos): el
        # reintento lo reconcilia con los sha256 de `publicacion`
        cur = con.cursor()
        cur.execute("SELECT 1 FROM publicacion WHERE mes = %s AND estado = 'publicando'", (mes_carpeta,))
        a_medias = cur.fetchone() is not None
        cur.close()
        if a_medias:
            return None
        return (f"la carpeta tiene publicado hasta {mes_carpeta} y la base hasta {mes_base}: no son del mismo entorno "
                f"(o falta restaurar una de las dos)")
    if ultima is None:
        return None
    archivos = {"salida": raiz / "output" / f"churn_{mes_base}.csv",
                "historia": raiz / "historia" / f"foto_mes={mes_base}.parquet",
                "decisiones": raiz / "diagnosticos" / str(mes_base) / f"decisiones_{mes_base}.csv"}
    distintos = [k for k, p in archivos.items() if huella(p) != ultima[k]]
    if distintos:
        return f"{mes_base}: {', '.join(distintos)} de la carpeta no coinciden con el sha256 registrado en la base"
    return None


def estado(con, esquema: str) -> list[dict]:
    """La última corrida de cada mes y, si está en curso, su etapa actual y su último latido."""
    usar_esquema(con, esquema)
    cur = con.cursor()
    cur.execute("SELECT DISTINCT ON (c.mes) c.mes, c.id, c.estado, c.inicio, c.fin, c.latido, c.quien, c.maquina, "
                "c.codigo_salida, c.motivo, (SELECT e.nombre FROM etapa e WHERE e.corrida_id = c.id "
                "AND e.estado = 'en_curso' ORDER BY e.orden DESC LIMIT 1), "
                "(SELECT p.estado FROM publicacion p WHERE p.mes = c.mes ORDER BY p.creada DESC LIMIT 1), "
                "EXISTS (SELECT 1 FROM corrida x WHERE x.mes = c.mes AND x.tipo = 'mensual' AND x.estado = 'completada') "
                "FROM corrida c WHERE c.tipo = 'mensual' ORDER BY c.mes, c.id DESC")
    claves = ("mes", "corrida", "estado", "inicio", "fin", "latido", "quien", "maquina", "codigo", "motivo",
              "etapa_en_curso", "publicacion", "completado")
    out = [dict(zip(claves, f)) for f in cur.fetchall()]
    cur.close()
    con.commit()   # cierra la transacción de lectura: no retiene bloqueos mientras otros escriben
    return out


def meses_completados(con) -> dict[int, int]:
    """Estado del mes según la base (tarea 5.8: con registro, la base es la fuente de verdad, no registro/meses/):
    mes -> la última corrida mensual completada de ese mes. Usa el esquema ya fijado en la conexión."""
    cur = con.cursor()
    cur.execute("SELECT mes, max(id) FROM corrida WHERE tipo = 'mensual' AND estado = 'completada' GROUP BY mes")
    out = {int(m): int(c) for m, c in cur.fetchall()}
    cur.close()
    con.commit()
    return out


def meses_con_intentos(con) -> set[int]:
    """Meses con algún intento admitido (cualquier corrida mensual que no fue rechazada en la admisión): el equivalente
    de los registro/meses/<mes>.json, que solo se crean al tomar el candado."""
    cur = con.cursor()
    cur.execute("SELECT DISTINCT mes FROM corrida WHERE tipo = 'mensual' AND mes IS NOT NULL AND estado <> 'rechazada'")
    out = {int(m) for (m,) in cur.fetchall()}
    cur.close()
    con.commit()
    return out


def liberar(con, esquema: str, mes: int, motivo: str, quien: str | None = None) -> list[int]:
    """Toma forzada: la corrida en curso del mes pasa a `reemplazada` y no podrá publicar (su `publicando` exige estar
    en curso). El latido prueba que el proceso vive, no que avanza: una corrida colgada se libera a mano, con motivo."""
    if not motivo.strip():
        raise ValueError("liberar un mes exige un motivo")
    usar_esquema(con, esquema)
    quien = quien or os.environ.get("DMEYF_QUIEN") or getpass.getuser()
    cur = con.cursor()
    cur.execute("UPDATE corrida SET estado = 'reemplazada', fin = now(), motivo = %s "
                "WHERE tipo = 'mensual' AND mes = %s AND estado = 'en_curso' RETURNING id",
                (f"liberada por {quien}: {motivo}", mes))
    ids = [r[0] for r in cur.fetchall()]
    for i in ids:
        cur.execute("INSERT INTO evento (corrida_id, nivel, regla, mensaje, datos) VALUES (%s, 'aviso', 'liberada', "
                    "%s, %s)", (i, f"mes {mes} liberado por {quien}: {motivo}", json.dumps({"quien": quien})))
    cur.close()
    con.commit()
    return ids
