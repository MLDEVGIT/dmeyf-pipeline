#!/usr/bin/env bash
# M01, tras la segunda corrida (scripts/m01_vm_rehacer.sh), que adoptó f = 0,25 (PLAN_PRUEBAS.md § 26):
#  - el control de fidelidad con el brazo adoptado (la segunda corrida lo hizo con cf01_m50, el default viejo; queda
#    como resultados/m01_fidelidad_m50.json). Los modelos del régimen completo se reanudan;
#  - f = 0,1 como exploratorio (§ 25: se fabrica si f = 0,25 cumple, se informa y no entra en la regla).
# Sobre la misma VM; la historia, las features, cf01 y el tiempo de f = 1 ya están.
#
#   bash scripts/vm.sh entrar <vm> "nohup bash scripts/m01_vm_exploratorio.sh > /srv/m01_exploratorio.log 2>&1 &"
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
TIEMPO=/srv/m01_tiempo_f1
paso() { echo "== $(date -u +%FT%TZ) $*"; }

test -f "$TIEMPO/fabrica_cf01_primeros3.json"
test -f resultados/m01_fidelidad_m50.json || cp resultados/m01_fidelidad.json resultados/m01_fidelidad_m50.json
paso "control de fidelidad con el brazo adoptado"
$PY -m experimentos.m01_fidelidad --hilos "$HILOS"
paso "fábrica de cf01_m10 (exploratorio)"
$PY -m pipeline_competencia02.catalogo derivar --catalogo cf01_m10
$PY -m entrenamiento.fabrica --catalogo cf01_m10 --hilos "$HILOS" --subir
paso "evaluación de cf01_m10 (exploratorio, fuera de la regla)"
$PY -m experimentos.m01_muestreo --brazos cf01_m10 --tiempo-ref "$TIEMPO/fabrica_cf01_primeros3.json" --hilos "$HILOS" \
  --salida resultados/m01_exploratorio_f010.json --actualizar
paso "resultados al bucket"
gcloud storage cp resultados/m01_fidelidad.json resultados/m01_fidelidad_m50.json resultados/m01_exploratorio_f010.json \
  catalogo/estrategias_cf01_m10.json "$BUCKET/m01/"
paso "fin"
