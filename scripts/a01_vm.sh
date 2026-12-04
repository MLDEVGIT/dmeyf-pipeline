#!/usr/bin/env bash
# A01 (PLAN_PRUEBAS.md § 37): reajuste mensual contra estático con los modelos de los pliegues de cf01, en una VM
# n2-highmem-8 nueva. No entrena nada: baja gs://<bucket>/pliegues/<mes>/cf01/ (los 80 modelos de cada pliegue que
# dejó la etapa 1 de R01) y los puntúa en 201907, 201908 y 201909.
# NO CORRER antes de que el código de A01 esté revisado (tasks.md de reajuste-mensual, tarea 3.4).
# Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar el log.
#
#   ruido    etapa 1: puntúa las nueve celdas (guarda los puntajes en la VM) y calcula solo σ₁, ee y el efecto
#            detectable: ninguna media ni diferencia. Sube a01_reajuste_ruido.json y los tiempos de la fábrica.
#   medir    etapa 2, después de escribir y commitear los números del ruido en el § 37: las diferencias, V, C, S, la
#            réplica, los controles y los dos veredictos. En la misma VM reusa los puntajes; en otra, los rehace.
#
#   bash scripts/vm.sh crear dmeyf-vm-a01 agustina/reajuste-mensual
#   bash scripts/vm.sh entrar dmeyf-vm-a01 "nohup bash scripts/a01_vm.sh ruido > /srv/a01_ruido.log 2>&1 &"     # ≈ 40 min
#   bash scripts/vm.sh entrar dmeyf-vm-a01 "nohup bash scripts/a01_vm.sh medir > /srv/a01_medir.log 2>&1 &"     # ≈ 15 min
#                                                              (≈ 40 min si es otra VM: prepara y puntúa otra vez)
# Avance (cada 10 minutos o menos): bash scripts/vm.sh entrar dmeyf-vm-a01 "tail -n 4 /srv/a01_ruido.log"
# Cada línea «== hora paso» es un paso. La última línea es «== … fin» si terminó bien y «== … FALLO en la línea N
# (código C)» si no.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"          # <mes>/cf01/: una carpeta por pliegue
PUNTAJES="${DMEYF_A01_PUNTAJES:-/srv/datos/a01_puntajes}"
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

preparar() {   # la cadena desde el crudo, como scripts/r01_vm.sh (historia de 2019, clases y la clase de 201907)
  if $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if R.historico_2019.exists() and R.target_2019_v2.exists() and R.target_2019_jul.exists() else 1)"; then
    paso "historia y clases de 2019: ya están"
    return
  fi
  paso "historia de 2019 desde el crudo";  $PY entrenamiento/legado/02_convertir_parquet.py
  paso "target versión 1";                 $PY entrenamiento/legado/03_construir_target.py
  paso "features de 2019";                 $PY entrenamiento/legado/04_generar_features.py
  paso "target versión 2";                 $PY -m experimentos.tc01_target_2019
  paso "etiqueta BAJA+3";                  $PY -m experimentos.tc03_target_b3
  paso "clase de 201907";                  $PY -m experimentos.tc04_target_201907
}

bajar_pliegues() {   # los cuatro pliegues de cf01 del bucket, cada uno a su carpeta
  local d
  for d in 201906 201907 201908 201909; do
    mkdir -p "$PL/$d/cf01"
    gcloud storage rsync --recursive "$BUCKET/pliegues/$d/cf01/" "$PL/$d/cf01"
  done
}

tiempos_fabrica() {   # segundos por semilla y lo fijo (carga) de la fábrica en cada pliegue: para docs/tiempos.md
  $PY - "$PL" <<'PYEOF'
import json, statistics, sys
from pathlib import Path
out = {}
for d in (201906, 201907, 201908, 201909):
    for p in sorted((Path(sys.argv[1]) / str(d) / "cf01").glob("fabrica_*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        s = [x["entrenar_s"] for x in r.get("resultado", []) if x.get("entrenar_s") is not None]
        out[f"{d}/{p.name}"] = {"meses": r.get("meses"), "modelos_entrenados": len(s), "carga_s": r.get("carga_s"),
                                "entrenar_s_mediana": statistics.median(s) if s else None,
                                "entrenar_s_min_max": [min(s), max(s)] if s else None}
Path("resultados/a01_tiempos_fabrica.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
print(json.dumps(out, indent=1))
PYEOF
}

ACCION="${1:?ruido | medir}"
case "$ACCION" in ruido|medir) ;; *) echo "acción desconocida: $ACCION (ruido | medir)" >&2; exit 2 ;; esac
preparar
paso "pliegues de cf01 del bucket"
bajar_pliegues
case "$ACCION" in
  ruido)
    paso "tiempos de la fábrica (manifiestos de los pliegues)"
    tiempos_fabrica
    gcloud storage cp resultados/a01_tiempos_fabrica.json "$BUCKET/a01/a01_tiempos_fabrica.json"
    paso "ruido: σ₁, ee y efecto detectable (ninguna media ni diferencia)"
    $PY -m experimentos.a01_reajuste --modelos "$PL" --puntajes "$PUNTAJES" --hilos "$HILOS" --solo-ruido
    gcloud storage cp resultados/a01_reajuste_ruido.json "$BUCKET/a01/a01_reajuste_ruido.json"
    ;;
  medir)
    paso "medición: diferencias, V, C, S, réplica, controles y veredictos"
    $PY -m experimentos.a01_reajuste --modelos "$PL" --puntajes "$PUNTAJES" --hilos "$HILOS"
    gcloud storage cp resultados/a01_reajuste.json "$BUCKET/a01/a01_reajuste.json"
    ;;
esac
paso "fin"
