#!/usr/bin/env bash
# M01, segunda corrida (PLAN_PRUEBAS.md § 26): rehace los brazos cf01_m50 y cf01_m25 y el control de fidelidad con el
# peso 1/f aplicado de verdad. En la primera corrida (scripts/m01_vm.sh) la fábrica llamaba a set_weight antes de
# construir el subconjunto y LightGBM 4.7 descartaba el peso: los brazos quedaron muestreados SIN repesar. Esos
# resultados se guardan con el sufijo _sin_peso y se rehace todo lo que pasó por Dataset.subset. Sobre la misma VM de
# la primera corrida: la historia, las features, cf01 (f = 1) y el tiempo de f = 1 ya están y no cambian.
#
#   bash scripts/vm.sh entrar <vm> "nohup bash scripts/m01_vm_rehacer.sh > /srv/m01_rehacer.log 2>&1 &"
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
TIEMPO=/srv/m01_tiempo_f1
MODELOS="$($PY -c 'from pipeline_competencia02.config import RUTAS; print(RUTAS.modelos)')"
paso() { echo "== $(date -u +%FT%TZ) $*"; }

test -f "$TIEMPO/fabrica_cf01_primeros3.json"
paso "resultados de la primera corrida -> _sin_peso"
for r in m01_muestreo m01_fidelidad; do
  test -f "resultados/${r}_sin_peso.json" || cp "resultados/$r.json" "resultados/${r}_sin_peso.json"
done
for c in cf01_m50 cf01_m25; do
  paso "fábrica de $c (de cero)"
  rm -rf "$MODELOS"/*_"${c}"_20s
  $PY -m pipeline_competencia02.catalogo derivar --catalogo "$c"
  $PY -m entrenamiento.fabrica --catalogo "$c" --hilos "$HILOS" --subir
done
paso "evaluación y regla"
$PY -m experimentos.m01_muestreo --tiempo-ref "$TIEMPO/fabrica_cf01_primeros3.json" --hilos "$HILOS" --actualizar
paso "control de fidelidad (de cero)"
rm -rf "$MODELOS/m01_fidelidad"
$PY -m experimentos.m01_fidelidad --hilos "$HILOS"
paso "resultados al bucket"
gcloud storage cp resultados/m01_muestreo.json resultados/m01_fidelidad.json resultados/m01_muestreo_sin_peso.json \
  resultados/m01_fidelidad_sin_peso.json catalogo/estrategias_cf01_m50.json catalogo/estrategias_cf01_m25.json \
  "$BUCKET/m01/"
paso "fin"
