#!/usr/bin/env bash
# I01 (PLAN_PRUEBAS.md § 31): los dos pasos del relleno de faltantes en una VM n2-highmem-8 nueva. Cadena desde el
# crudo, cf01 del bucket, fábrica de cf01_i1 y cf01_i2 (los dos se miden siempre: I2 va contra el ganador del paso 1),
# paso 1 (cf01_i1 contra cf01), paso 2 (cf01_i2 contra el ganador), tiempo del cálculo de variables con relleno y
# resultados a gs://<bucket>/i01/. La regla es mecánica: el encadenado no decide nada que no esté escrito.
#
#   bash scripts/vm.sh crear dmeyf-vm-i01 agustina/imputacion-de-faltantes
#   bash scripts/vm.sh entrar dmeyf-vm-i01 "nohup bash scripts/i01_vm.sh > /srv/i01.log 2>&1 &"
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
paso "cf01 del bucket";                  $PY -m pipeline_competencia02.catalogo bajar --catalogo cf01
for c in cf01_i1 cf01_i2; do
  paso "fábrica de $c";                  $PY -m entrenamiento.fabrica --catalogo "$c" --hilos "$HILOS" --subir
done
paso "paso 1: cf01_i1 contra cf01";      $PY -m experimentos.i01_relleno --paso 1 --hilos "$HILOS" --actualizar
paso "paso 2: cf01_i2 contra $($PY -m experimentos.i01_relleno --siguiente)"
                                         $PY -m experimentos.i01_relleno --paso 2 --hilos "$HILOS" --actualizar
paso "tiempo del cálculo de variables";  $PY -m experimentos.i01_relleno --tiempo
paso "resultados al bucket"
gcloud storage cp resultados/i01_relleno.json catalogo/estrategias_cf01_i1.json catalogo/estrategias_cf01_i2.json \
  "$BUCKET/i01/"
paso "fin"
