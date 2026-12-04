"""Respaldo y restauración de un entorno (diseño, decisión 5): con la carpeta de ejecución y la exportación de su
esquema, el bucket alcanza para reconstruir todo, aunque se borren la VM y la base.

  - respaldo_datos (etapa, apenas se publica): la salida, la historia y el diagnóstico del mes al bucket;
  - respaldo (etapa, al final): COPY de cada tabla del esquema a CSV en la carpeta (exportaciones/ultima/), y la
    carpeta entera sincronizada con gs://<bucket>/entornos/<nombre>/; el reporte guardado
    (registro/reporte_seguimiento.html), además, al bucket público como <esquema>/index.html (subir_reporte);
  - al completar el mes, `mensual` vuelve a subir el reporte (subir_reporte), ya con el mes completado y su tiempo
    total, antes de cerrar la corrida: la copia pública no queda un paso atrás;
  - restaurar (comando): baja la carpeta, carga la exportación en un esquema (Cloud SQL o el Postgres local, plan B)
    y comprueba que carpeta y base coincidan en meses y sha256.

Solo se activa si entorno.json tiene `respaldo.bucket` (preparar_ejecucion --respaldo gs://…).

  python -m pipeline_competencia02.respaldo restaurar --bucket gs://… --nombre ensayo --destino <carpeta> [--esquema X]
"""
from __future__ import annotations

import argparse
import csv
import io
import subprocess
import sys
import time
from pathlib import Path

from .config import gcloud
from .registro import conectar, exportar, migrar, tablas, usar_esquema, validar_esquema
from .reporte_html import ARCHIVO as ARCHIVO_REPORTE
from .registro_corrida import comprobar_carpeta_y_base

# lo que no hace falta para reconstruir. features/ (las variables guardadas para el reajuste) se rehace con la
# historia: python -m pipeline_competencia02.reajuste variables --ejecucion <carpeta>; subirla costaría tiempo del mes
EXCLUIR = r"(^|/)(tmp|input|features|exportaciones/antes_de_.*)(/|$)"


def gs(*args: str, tiempo_max_s: float | None = None) -> None:
    subprocess.run([gcloud(), "storage", *args], check=True, capture_output=True, text=True, timeout=tiempo_max_s)


def destino(cfg: dict) -> str:
    return f"{cfg['respaldo']['bucket'].rstrip('/')}/entornos/{cfg['nombre']}"


def respaldar_mes(raiz: Path, cfg: dict, mes: int) -> dict:
    t = time.perf_counter()
    d = destino(cfg)
    gs("cp", str(raiz / "output" / f"churn_{mes}.csv"), f"{d}/output/")
    gs("cp", str(raiz / "historia" / f"foto_mes={mes}.parquet"), f"{d}/historia/")
    gs("rsync", "--recursive", str(raiz / "diagnosticos" / str(mes)), f"{d}/diagnosticos/{mes}")
    return {"destino": d, "segundos": round(time.perf_counter() - t, 1)}


def respaldar_todo(raiz: Path, cfg: dict) -> dict:
    t = time.perf_counter()
    con = conectar()
    try:
        exportar(con, cfg["registro"]["esquema"], raiz / "exportaciones" / "ultima")
    finally:
        con.close()
    d = destino(cfg)
    gs("rsync", "--recursive", "--delete-unmatched-destination-objects", f"--exclude={EXCLUIR}", str(raiz), d)
    subir_reporte(raiz, cfg)
    return {"destino": d, "segundos": round(time.perf_counter() - t, 1)}


def subir_reporte(raiz: Path, cfg: dict) -> str | None:
    """El reporte guardado (registro/reporte_seguimiento.html, el mismo que se abre local) al bucket público como
    <esquema>/index.html, que es lo que lee el tablero en vivo (sin registro, el nombre de la carpeta). Con
    Cache-Control: no-store, así quien lo abre ve la versión nueva y no una guardada en una caché intermedia
    (docs/nube.md § Caché del bucket público del reporte). Devuelve el destino, o None si no hay copia pública."""
    publico = (cfg.get("respaldo") or {}).get("reporte_publico")
    reporte = raiz / "registro" / ARCHIVO_REPORTE
    if not publico or not reporte.exists():
        return None
    nombre = (cfg.get("registro") or {}).get("esquema") or cfg["nombre"]
    destino = f"{publico.rstrip('/')}/{nombre}/index.html"
    # con tiempo máximo: si gcloud se cuelga al completar el mes, la corrida no puede quedar sin cerrar
    gs("cp", "--cache-control=no-store", str(reporte), destino, tiempo_max_s=120)
    return destino


def cargar_exportacion(con, esquema: str, carpeta: Path, reemplazar: bool = False) -> list[str]:
    """Crea el esquema con las migraciones y carga cada CSV exportado (las tablas de escritura y las de lectura).
    Con `reemplazar`, vacía antes las tablas (la vuelta del plan B: la exportación de la base local es la más nueva y
    ya incluye todo lo que tenía Cloud SQL)."""
    validar_esquema(esquema)
    migrar(con, esquema)
    usar_esquema(con, esquema)
    cur = con.cursor()
    if reemplazar:
        presentes = [t for t in tablas(con, esquema) if t != "migracion_aplicada"]
        cur.execute(f"TRUNCATE {', '.join(f'{esquema}.{t}' for t in presentes)} RESTART IDENTITY CASCADE")
    orden = ["corrida", "etapa", "evento", "control_calidad", "envios", "publicacion", "medicion_eventual"]
    presentes = [t for t in tablas(con, esquema) if t != "migracion_aplicada"]
    cargadas = []
    for t in orden + [t for t in presentes if t not in orden]:
        archivo = carpeta / f"{t}.csv"
        if t not in presentes or not archivo.exists():
            continue
        with open(archivo, encoding="utf-8") as f:
            cabecera = next(csv.reader(f))
        cur.execute(f"ALTER TABLE {esquema}.{t} DISABLE TRIGGER USER")   # sin avisos al cargar
        cur.execute(f"COPY {esquema}.{t} ({', '.join(cabecera)}) FROM STDIN WITH (FORMAT csv, HEADER true)",
                    stream=io.BytesIO(archivo.read_bytes()))
        cur.execute(f"ALTER TABLE {esquema}.{t} ENABLE TRIGGER USER")
        if "id" in cabecera:   # las secuencias siguen desde el último id cargado
            cur.execute(f"SELECT setval(pg_get_serial_sequence('{esquema}.{t}', 'id'), "
                        f"coalesce((SELECT max(id) FROM {esquema}.{t}), 0) + 1, false)")
        cargadas.append(t)
    con.commit()
    cur.close()
    return cargadas


def completar_respaldadas(con, carpeta: Path) -> list[int]:
    """El respaldo corre en la última etapa: la exportación muestra en curso a la corrida que la tomó, y la carpeta
    tiene su mes todavía publicado. Al restaurar, una corrida en curso con su mes publicado pasa a completada, y el
    estado de cada mes de la carpeta se rehace desde la base (la fuente de verdad)."""
    import json
    cur = con.cursor()
    cur.execute("UPDATE corrida c SET estado = 'completada', fin = coalesce(fin, now()), codigo_salida = 0, "
                "motivo = 'completada al restaurar: el respaldo se tomó en su última etapa' WHERE estado = 'en_curso' "
                "AND EXISTS (SELECT 1 FROM publicacion p WHERE p.corrida_id = c.id AND p.estado = 'publicado') "
                "RETURNING id")
    ids = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT mes, max(id) FROM corrida WHERE tipo = 'mensual' AND estado = 'completada' GROUP BY mes")
    for mes, corrida in cur.fetchall():
        archivo = carpeta / "registro" / "meses" / f"{mes}.json"
        archivo.parent.mkdir(parents=True, exist_ok=True)
        est = json.loads(archivo.read_text(encoding="utf-8")) if archivo.exists() else {"mes": mes, "intentos": []}
        est.update({"estado": "completado", "motivo": f"según la base (corrida {corrida}), al restaurar"})
        archivo.write_text(json.dumps(est, indent=2, ensure_ascii=False), encoding="utf-8")
        (archivo.with_suffix(".lock")).unlink(missing_ok=True)
    con.commit()
    cur.close()
    return ids


def restaurar(bucket: str, nombre: str, carpeta: Path, esquema: str | None = None,
              reemplazar: bool = False) -> str | None:
    """Baja la carpeta del bucket, carga la exportación y comprueba carpeta contra base. Devuelve None si coinciden,
    o el motivo si no."""
    carpeta.mkdir(parents=True, exist_ok=True)
    gs("rsync", "--recursive", f"{bucket.rstrip('/')}/entornos/{nombre}", str(carpeta))
    for d in ("input", "output", "historia", "modelos", "diagnosticos", "registro/meses", "tmp"):   # lo excluido
        (carpeta / d).mkdir(parents=True, exist_ok=True)
    import json
    cfg = json.loads((carpeta / "entorno.json").read_text(encoding="utf-8"))
    esquema = esquema or cfg["registro"]["esquema"]
    con = conectar()
    try:
        cargar_exportacion(con, esquema, carpeta / "exportaciones" / "ultima", reemplazar)
        usar_esquema(con, esquema)
        completar_respaldadas(con, carpeta)
        return comprobar_carpeta_y_base(con, carpeta)
    finally:
        con.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Respaldo y restauración de un entorno.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("restaurar")
    p.add_argument("--bucket", required=True)
    p.add_argument("--nombre", required=True, help="nombre de la carpeta de ejecución respaldada")
    p.add_argument("--destino", type=Path, required=True)
    p.add_argument("--esquema", help="esquema donde cargar (por defecto, el de entorno.json)")
    p.add_argument("--reemplazar", action="store_true",
                   help="vaciar las tablas del esquema antes de cargar (la vuelta del plan B a Cloud SQL)")
    a = ap.parse_args(argv)
    motivo = restaurar(a.bucket, a.nombre, a.destino, a.esquema, a.reemplazar)
    print("carpeta y base coinciden" if motivo is None else f"NO coinciden: {motivo}")
    return 0 if motivo is None else 1


if __name__ == "__main__":
    sys.exit(main())
