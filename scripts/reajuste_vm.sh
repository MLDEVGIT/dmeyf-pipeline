#!/usr/bin/env bash
# Grupo 8 de reajuste-mensual, en UNA VM n2-highmem-8 nueva clonada de agustina/reajuste-mensual. Datos reales.
# NO CORRER antes de la revisión del código de los grupos 4 a 6 (tasks.md, tarea 7.1).
# Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar el log.
#
#   equivalencia   8.1: reajusta 201909 con el código de la corrida y compara el sha256 de sus 7 modelos con los del
#                  pliegue de 201909 de cf01 (gs://<bucket>/pliegues/201909/cf01/); si difieren, la diferencia máxima
#                  de puntaje. -> reajuste/reajuste_equivalencia.json                                    (≈ 25 min)
#   tiempo         8.2: preparar_ejecucion con cf01_rj midiendo tiempo y pico de memoria (guardar_variables), y
#                  control_de_tiempo.py --catalogo cf01_rj --limite 900 en 202001 y 202006, con el pico de memoria
#                  del proceso hijo del reajuste. -> reajuste/reajuste_tiempo.json                        (≈ 45 min)
#   ensayo         8.3: 202001–202006 con cf01_rj y con cf01 en carpetas nuevas (sin base de registro) y comparación
#                  del sha256 de las seis salidas. -> reajuste/reajuste_ensayo.json                    (≈ 1 h 45 min)
# Las duraciones son estimaciones; el ensayo va después de escribir el tiempo medido (tarea 8.2) en docs/tiempos.md.
#
#   bash scripts/vm.sh crear dmeyf-vm-rj agustina/reajuste-mensual
#   bash scripts/vm.sh entrar dmeyf-vm-rj "nohup bash scripts/reajuste_vm.sh equivalencia > /srv/rj_equivalencia.log 2>&1 &"
#   bash scripts/vm.sh entrar dmeyf-vm-rj "nohup bash scripts/reajuste_vm.sh tiempo > /srv/rj_tiempo.log 2>&1 &"
#   bash scripts/vm.sh entrar dmeyf-vm-rj "nohup bash scripts/reajuste_vm.sh ensayo > /srv/rj_ensayo.log 2>&1 &"
# De a una por vez (las tres usan los 8 hilos). Avance: bash scripts/vm.sh entrar dmeyf-vm-rj "tail -n 4 /srv/rj_tiempo.log"
# Cada línea «== hora paso» es un paso. La última línea es «== … fin» si terminó bien y «== … FALLO en la línea N
# (código C)» si no.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"
CATALOGO=cf01_rj
MARCA="$(date -u +%Y%m%dT%H%M%S)"
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

preparar() {   # lo que necesita preparar_ejecucion en una VM nueva: la historia de 2019 y los modelos del catálogo
  if ! $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if R.historico_2019.exists() else 1)"; then
    paso "historia de 2019 desde el crudo"
    $PY entrenamiento/legado/02_convertir_parquet.py
  fi
  paso "modelos de $CATALOGO (los de cf01), verificados contra el catálogo versionado"
  $PY -m pipeline_competencia02.catalogo bajar --catalogo "$CATALOGO"
}

insumos() {   # un CSV por mes de 202001 a 202006, si faltan
  if ! $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if all((R.insumos / f'competencia_02_{m}_crudo.csv').exists() for m in range(202001, 202007)) else 1)"; then
    paso "insumos 202001–202006"
    $PY -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006
  fi
}

ACCION="${1:?equivalencia | tiempo | ensayo}"
case "$ACCION" in equivalencia|tiempo|ensayo) ;; *) echo "acción desconocida: $ACCION (equivalencia | tiempo | ensayo)" >&2; exit 2 ;; esac
preparar
case "$ACCION" in
  equivalencia)
    paso "pliegue de 201909 de cf01 del bucket"
    mkdir -p "$PL/201909/cf01"
    gcloud storage rsync --recursive "$BUCKET/pliegues/201909/cf01/" "$PL/201909/cf01"
    paso "reajuste de 201909 contra el pliegue"
    $PY scripts/equivalencia_reajuste.py --pliegue "$PL/201909/cf01" --mes 201909 --catalogo "$CATALOGO"
    gcloud storage cp resultados/reajuste_equivalencia.json "$BUCKET/reajuste/reajuste_equivalencia.json"
    ;;
  tiempo)
    insumos
    paso "preparar_ejecucion con $CATALOGO: tiempo y pico de memoria (guardar_variables)"
    $PY scripts/medir_pico.py --salida "resultados/reajuste_preparar.json" --nombre "preparar_ejecucion $CATALOGO hasta 201912" -- \
      $PY -m pipeline_competencia02.preparar_ejecucion --nombre "rj_preparar_$MARCA" --hasta 201912 --catalogo "$CATALOGO"
    for mes in 202001 202006; do
      paso "control de tiempo de $mes con $CATALOGO (límite 900 s)"
      # si el mes se pasa del límite, control_de_tiempo sale con 1: es un resultado, se anota y se sigue
      $PY scripts/medir_pico.py --salida "resultados/reajuste_pico_$mes.json" --nombre "control_de_tiempo $mes" -- \
        bash -c "$PY scripts/control_de_tiempo.py --catalogo $CATALOGO --mes $mes --limite 900 > resultados/reajuste_control_$mes.json" \
        || paso "control de tiempo de $mes: NO pasó (ver reajuste_control_$mes.json)"
      cat "resultados/reajuste_control_$mes.json"
    done
    paso "resumen"
    $PY - "rj_preparar_$MARCA" <<'PYEOF'
import json, sys
from pathlib import Path
from pipeline_competencia02.config import RUTAS
leer = lambda p: json.loads(Path(p).read_text(encoding="utf-8")) if Path(p).exists() and Path(p).stat().st_size else None
cfg = leer(RUTAS.entornos / sys.argv[1] / "entorno.json")
out = {"preparar": {**(leer("resultados/reajuste_preparar.json") or {}), "preparacion_s": cfg["preparacion_s"],
                    "guardar_variables": cfg["catalogo"]["reajuste"]["variables"]},
       "meses": {m: {"control": leer(f"resultados/reajuste_control_{m}.json"),
                     "pico_del_arbol_de_procesos": leer(f"resultados/reajuste_pico_{m}.json")}
                 for m in ("202001", "202006")}}
Path("resultados/reajuste_tiempo.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(out, indent=1, ensure_ascii=False))
PYEOF
    gcloud storage cp resultados/reajuste_tiempo.json "$BUCKET/reajuste/reajuste_tiempo.json"
    ;;
  ensayo)
    insumos
    paso "modelos de cf01, para la secuencia de comparación"
    $PY -m pipeline_competencia02.catalogo bajar --catalogo cf01
    paso "secuencia 202001–202006 con $CATALOGO"
    $PY -m pipeline_competencia02.correr_meses --nueva "rj_ensayo_$MARCA" --desde 202001 --hasta 202006 \
      --catalogo "$CATALOGO" --resumen resultados/reajuste_ensayo_secuencia_rj.json
    paso "secuencia 202001–202006 con cf01"
    $PY -m pipeline_competencia02.correr_meses --nueva "cf01_ensayo_$MARCA" --desde 202001 --hasta 202006 \
      --catalogo cf01 --resumen resultados/reajuste_ensayo_secuencia_cf01.json
    paso "comparación de las seis salidas"
    $PY - "rj_ensayo_$MARCA" "cf01_ensayo_$MARCA" <<'PYEOF'
import hashlib, json, sys
from pathlib import Path
from pipeline_competencia02.config import RUTAS
rj, base = (RUTAS.entornos / n for n in sys.argv[1:3])
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
out = {"carpetas": [rj.name, base.name], "meses": {}}
for m in range(202001, 202007):
    rep = json.loads((rj / "diagnosticos" / str(m) / "reporte.json").read_text(encoding="utf-8"))
    est = json.loads((rj / "registro" / "meses" / f"{m}.json").read_text(encoding="utf-8"))
    a, b = sha(rj / "output" / f"churn_{m}.csv"), sha(base / "output" / f"churn_{m}.csv")
    out["meses"][str(m)] = {"sha256_cf01_rj": a, "sha256_cf01": b, "salida_identica": a == b,
                            "total_desde_entrada_s": est.get("total_desde_entrada_s"),
                            "reajuste_s": rep["tiempos"].get("reajuste_s"), "reajuste": rep.get("reajuste"),
                            "estrategias": [e["id"] for e in rep["estrategias"]]}
out["las_seis_identicas"] = all(x["salida_identica"] for x in out["meses"].values())
out["reajuste_disponible_los_seis"] = all((x["reajuste"] or {}).get("disponible") for x in out["meses"].values())
out["mes_mas_largo_s"] = max(x["total_desde_entrada_s"] or 0 for x in out["meses"].values())
Path("resultados/reajuste_ensayo.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k != "meses"}, ensure_ascii=False))
sys.exit(0 if out["las_seis_identicas"] else 1)
PYEOF
    gcloud storage cp resultados/reajuste_ensayo.json "$BUCKET/reajuste/reajuste_ensayo.json"
    ;;
esac
paso "fin"
