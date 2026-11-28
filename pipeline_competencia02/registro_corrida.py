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
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import psutil

from .registro import comprobar_version, usar_esquema

RAIZ = Path(__file__).resolve().parents[1]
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


def marcar_interrumpidas(con, tipo: str, mes: int | None) -> list[int]:
    """Corridas en curso del mes iniciadas en esta máquina cuyo proceso ya no existe: pasan a `interrumpida` y el mes
    se puede reintentar enseguida. (Las de otra máquina se reconocen por el latido, tarea 5.5.)"""
    cur = con.cursor()
    cur.execute("SELECT id, pid, proceso_creado FROM corrida WHERE tipo = %s AND mes = %s AND estado = 'en_curso' "
                "AND maquina = %s", (tipo, mes, socket.gethostname()))
    muertas = [i for i, pid, creado in cur.fetchall() if not proceso_vivo(pid, creado)]
    for i in muertas:
        cur.execute("UPDATE corrida SET estado = 'interrumpida', fin = now(), motivo = 'proceso terminado sin cerrar "
                    "la corrida' WHERE id = %s AND estado = 'en_curso'", (i,))
    cur.close()
    return muertas


class RegistroCorrida(logging.Handler):
    def __init__(self, con, corrida_id: int):
        super().__init__(level=logging.INFO)
        self.con, self.id = con, corrida_id
        self.etapa: str | None = None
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
        cur.execute(
            "INSERT INTO corrida (tipo, mes, estado, quien, maquina, pid, proceso_creado, commit_git, "
            "cambios_sin_commit, huella_catalogo, huella_config, huella_entrada, version_python, paquetes, motivo, "
            "fin) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
            "CASE WHEN %s = 'en_curso' THEN NULL ELSE now() END) RETURNING id",
            (tipo, mes, estado, os.environ.get("DMEYF_QUIEN") or getpass.getuser(), socket.gethostname(), os.getpid(),
             datetime.fromtimestamp(proc.create_time(), timezone.utc), commit, cambios, huella_catalogo, huella_config,
             huella_entrada, platform.python_version(), json.dumps(versiones()), motivo, estado))
        corrida_id = cur.fetchone()[0]
        cur.close()
        return cls(con, corrida_id)

    def cerrar(self, estado: str, codigo: int | None = None, motivo: str | None = None) -> None:
        cur = self.con.cursor()
        cur.execute("UPDATE corrida SET estado = %s, fin = now(), codigo_salida = %s, motivo = %s WHERE id = %s",
                    (estado, codigo, motivo, self.id))
        cur.close()

    # ------------------------------------------------------------------ eventos
    def evento(self, nivel: str, mensaje: str, regla: str | None = None, datos=None, etapa: str | None = None) -> None:
        cur = self.con.cursor()
        cur.execute("INSERT INTO evento (corrida_id, etapa, nivel, regla, mensaje, datos) VALUES (%s, %s, %s, %s, %s, %s)",
                    (self.id, etapa or self.etapa, nivel, regla, mensaje,
                     None if datos is None else json.dumps(datos, default=str)))
        cur.close()

    def emit(self, record: logging.LogRecord) -> None:  # logging.Handler
        try:
            self.evento(NIVEL.get(record.levelno, "info"), record.getMessage()[:4000])
        except Exception:  # noqa: BLE001 — un log que no se escribe no corta la corrida; el archivo de log lo tiene
            self.handleError(record)

    # ------------------------------------------------------------------ oyente del ejecutor
    def al_empezar(self, etapa: str, ctx) -> None:
        self.orden += 1
        self.etapa = etapa
        cur = self.con.cursor()
        cur.execute("INSERT INTO etapa (corrida_id, orden, nombre, estado, inicio) VALUES (%s, %s, %s, 'en_curso', now())",
                    (self.id, self.orden, etapa))
        cur.close()

    def al_terminar(self, r, ctx) -> None:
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
                self.evento("error", f"{r.nombre}: {r.error}", etapa=r.nombre)
        cur.close()
        self.etapa = None
