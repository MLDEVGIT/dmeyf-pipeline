#!/usr/bin/env bash
# M01, tarea 5.4 (PLAN_PRUEBAS.md § 26): control de fidelidad con la comparación de C02 (tratado contra sin tratar)
# en una VM n2-highmem-8 nueva: cadena desde el crudo, cf01, ce02 y cf01_m25 del bucket, fábrica de ce02_m25 (subida
# al bucket) y la evaluación. Resultados en gs://<bucket>/m01/.
#
#   bash scripts/vm.sh entrar <vm> "nohup bash scripts/m01_vm_fidelidad_c02.sh > /srv/m01_c02.log 2>&1 &"
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
paso() { echo "== $(date -u +%FT%TZ) $*"; }

paso "historia de 2019 desde el crudo";  $PY entrenamiento/legado/02_convertir_parquet.py
paso "target versión 1";                 $PY entrenamiento/legado/03_construir_target.py
paso "features de 2019";                 $PY entrenamiento/legado/04_generar_features.py
paso "target versión 2";                 $PY -m experimentos.tc01_target_2019
for c in cf01 ce02 cf01_m25; do
  paso "$c del bucket";                  $PY -m pipeline_competencia02.catalogo bajar --catalogo "$c"
done
paso "fábrica de ce02_m25";              $PY -m entrenamiento.fabrica --catalogo ce02_m25 --hilos "$HILOS" --subir
paso "evaluación"
$PY -m experimentos.m01_fidelidad_c02 --hilos "$HILOS" --actualizar
paso "resultados al bucket"
gcloud storage cp resultados/m01_fidelidad_c02.json catalogo/estrategias_ce02_m25.json "$BUCKET/m01/"
paso "fin"
