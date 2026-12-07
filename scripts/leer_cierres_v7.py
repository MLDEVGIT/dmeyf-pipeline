"""Lee del bucket, sin escribir nada, lo que cierra la v7 (cambio cierres-de-la-v7, tareas 1.1 y 1.2):

- la duración de la etapa `agregados_y_reporte` de cada mes 202001–202006 en `produccion` con la v6 (archivada en
  `archivo/produccion-v6/`) y con la v7 (`entornos/produccion/`), del registro principal del mes
  (`registro/log_<mes>_<marca>_<pid>.txt`; el `_reajuste.txt` es el del proceso hijo y no tiene esa etapa);
- el Jaccard de la salida con la sustituta de la v7 (`diagnosticos/<mes>/reporte.json` →
  `salida_de.coincidencia_con_la_sustituta.jaccard`) y si coincide con la cifra que escribe el § 48 de
  docs/PLAN_PRUEBAS.md (tolerancia: media unidad del último decimal escrito).

Escribe resultados/cierres_v7.json con la fuente de cada número (ruta y sha256 del objeto leído). Un mes sin registro
queda «sin registro» (no cero); dos registros principales de un mes son un error. Solo usa `gcloud storage ls` y
`gcloud storage cat`, con la cuenta activa.

Uso: python scripts/leer_cierres_v7.py [--salida resultados/cierres_v7.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BUCKET = "gs://agustinarazanov_buckito2026"
CARPETAS = {"v6": "archivo/produccion-v6", "v7": "entornos/produccion"}
MESES = (202001, 202002, 202003, 202004, 202005, 202006)
ETAPA = "agregados_y_reporte"
LIMITE_S = 900
SIN_REGISTRO = "sin registro"

# La cifra más precisa que escribe el § 48 por mes: la serie tiene tres decimales y 202002–202004 también van con seis.
JACCARD_PLAN_48 = {202001: "0,860", 202002: "0,811351", 202003: "0,808126", 202004: "0,786784",
                   202005: "0,758", 202006: "0,708"}
# Pared de `correr_meses` de cada mes de la v7, copiada de docs/OPERACION.md (paso 4 de la v7). La de 202002 no se
# anotó: para lo que sobra se usa la duración de la corrida según el registro (450,3 s), y se dice.
PARED_V7_S = {202001: 433.3, 202002: None, 202003: 486.7, 202004: 526.8, 202005: 548.7, 202006: 596.0}
CORRIDA_REGISTRO_V7_S = {202002: 450.3}


# ------------------------------------------------------------------ funciones puras (las prueba pruebas/)
def log_principal(nombres: list[str], mes: int) -> str | None:
    """De una lista de rutas, la del registro principal del mes; None si no hay; error si hay dos."""
    patron = re.compile(rf"(^|/)log_{mes}_[^/]+_\d+\.txt$")
    hallados = [n for n in nombres if patron.search(n) and not n.endswith("_reajuste.txt")]
    if len(hallados) > 1:
        raise ValueError(f"{mes}: dos registros principales: {hallados}")
    return hallados[0] if hallados else None


def duracion_etapa(texto: str, etapa: str = ETAPA) -> float | None:
    """Los segundos de la línea «[<etapa>] completada en <s> s» del registro; None si no está; error si está dos veces."""
    hallados = re.findall(rf"\[{etapa}\] completada en ([0-9.]+) s", texto)
    if len(hallados) > 1:
        raise ValueError(f"la etapa {etapa} aparece {len(hallados)} veces en el registro")
    return float(hallados[0]) if hallados else None


def jaccard(reporte: dict) -> float | None:
    return (((reporte.get("salida_de") or {}).get("coincidencia_con_la_sustituta")) or {}).get("jaccard")


def coincide(valor: float, cifra: str) -> bool:
    """¿`valor` redondeado como `cifra` («0,860») da esa cifra? Tolerancia: media unidad del último decimal."""
    decimales = len(cifra.partition(",")[2])
    return abs(valor - float(cifra.replace(",", "."))) <= 0.5 * 10 ** -decimales + 1e-12


def sha256(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


def resumen(listar, leer) -> dict:
    """Arma el resumen con dos funciones: `listar(patron) -> list[str]` y `leer(ruta) -> bytes` (gcloud, o falsas)."""
    registros = {v: listar(f"{BUCKET}/{c}/registro/log_*.txt") for v, c in CARPETAS.items()}
    reportes = set(listar(f"{BUCKET}/{CARPETAS['v7']}/diagnosticos/*/reporte.json"))
    meses, faltantes = {}, []
    for mes in MESES:
        m: dict = {"agregados_y_reporte_s": {}, "fuentes": {}}
        for v in CARPETAS:
            ruta = log_principal(registros[v], mes)
            s = None
            if ruta is not None:
                contenido = leer(ruta)
                s = duracion_etapa(contenido.decode("utf-8"))
                m["fuentes"][v] = {"ruta": ruta, "sha256": sha256(contenido)}
            if s is None:
                faltantes.append(f"{mes} {v}: {'sin registro' if ruta is None else f'el registro no tiene {ETAPA}'}")
            m["agregados_y_reporte_s"][v] = SIN_REGISTRO if s is None else s
        d6, d7 = m["agregados_y_reporte_s"]["v6"], m["agregados_y_reporte_s"]["v7"]
        m["diferencia_s"] = SIN_REGISTRO if SIN_REGISTRO in (d6, d7) else round(d7 - d6, 3)
        pared = PARED_V7_S[mes]
        m["pared_v7_s"] = pared
        if pared is None:
            m["corrida_registro_v7_s"] = CORRIDA_REGISTRO_V7_S[mes]
        m["sobra_s"] = round(LIMITE_S - (pared if pared is not None else CORRIDA_REGISTRO_V7_S[mes]), 1)

        ruta = f"{BUCKET}/{CARPETAS['v7']}/diagnosticos/{mes}/reporte.json"
        j = None
        if ruta in reportes:
            contenido = leer(ruta)
            j = jaccard(json.loads(contenido))
            m["fuentes"]["jaccard_v7"] = {"ruta": ruta, "sha256": sha256(contenido)}
        if j is None:
            faltantes.append(f"{mes} jaccard_v7: {'sin reporte' if ruta not in reportes else 'el reporte no lo tiene'}")
        m["jaccard_v7"] = SIN_REGISTRO if j is None else j
        m["jaccard_plan_48"] = JACCARD_PLAN_48[mes]
        m["coincide"] = None if j is None else coincide(j, JACCARD_PLAN_48[mes])
        meses[str(mes)] = m
    return {
        "descripcion": ("Duración de agregados_y_reporte en produccion v6 y v7 (de los registros de cada mes) y "
                        "Jaccard con la sustituta de la v7 (de diagnosticos/<mes>/reporte.json) contra el § 48. "
                        "Entre la v6 (cf01_m25) y la v7 (cf01_m25_t10_rj) cambió también el catálogo: la diferencia "
                        "es una cota del costo del tablero, no su costo aislado."),
        "generado_por": "scripts/leer_cierres_v7.py",
        "pared_v7": "docs/OPERACION.md, paso 4 de la v7 (pared de correr_meses); 202002 sin anotar: registro",
        "limite_s": LIMITE_S,
        "meses": meses,
        "faltantes": faltantes,
        "todos_coinciden": all(m["coincide"] for m in meses.values()),
    }


# ------------------------------------------------------------------ capa fina: gcloud, solo lectura
def gcloud_listar(patron: str) -> list[str]:
    r = subprocess.run(["gcloud", "storage", "ls", patron], capture_output=True, text=True)
    if r.returncode != 0:
        if "matched no objects" in r.stderr:
            return []
        raise RuntimeError(f"gcloud storage ls {patron}: {r.stderr.strip()}")
    return [x for x in r.stdout.splitlines() if x.strip()]


def gcloud_leer(ruta: str) -> bytes:
    return subprocess.run(["gcloud", "storage", "cat", ruta], capture_output=True, check=True).stdout


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=RAIZ / "resultados" / "cierres_v7.json")
    a = ap.parse_args()
    r = resumen(gcloud_listar, gcloud_leer)
    a.salida.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for mes, m in r["meses"].items():
        d = m["agregados_y_reporte_s"]
        print(f"{mes}: v6 {d['v6']}  v7 {d['v7']}  dif {m['diferencia_s']}  sobra {m['sobra_s']}  "
              f"jaccard {m['jaccard_v7']} (§ 48: {m['jaccard_plan_48']}, coincide: {m['coincide']})")
    print(f"faltantes: {r['faltantes'] or 'ninguno'}; todos coinciden: {r['todos_coinciden']}; escrito {a.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
