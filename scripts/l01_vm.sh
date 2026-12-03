#!/usr/bin/env bash
# L01 (PLAN_PRUEBAS.md § 29): los dos pasos de la limpieza de datos rotos en una VM n2-highmem-8 nueva. Cadena desde el
# crudo, cf01 del bucket, paso 1 (fábrica de cf01_lt y evaluación contra cf01) y, según su decisión, paso 2 (fábrica
# de cf01_ltd o cf01_ld y evaluación contra la referencia que dejó el paso 1). Los brazos se suben al bucket y los
# resultados van a gs://<bucket>/l01/. La regla es mecánica: el encadenado no decide nada que no esté escrito.
#
#   bash scripts/vm.sh crear dmeyf-vm-l01 agustina/limpieza-de-datos-rotos
#   bash scripts/vm.sh entrar dmeyf-vm-l01 "nohup bash scripts/l01_vm.sh > /srv/l01.log 2>&1 &"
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
paso "fábrica de cf01_lt";               $PY -m entrenamiento.fabrica --catalogo cf01_lt --hilos "$HILOS" --subir
paso "paso 1: cf01_lt contra cf01";      $PY -m experimentos.l01_limpieza --paso 1 --hilos "$HILOS" --actualizar
SIGUIENTE="$($PY -m experimentos.l01_limpieza --siguiente)"
paso "fábrica de $SIGUIENTE";            $PY -m entrenamiento.fabrica --catalogo "$SIGUIENTE" --hilos "$HILOS" --subir
paso "paso 2: $SIGUIENTE";               $PY -m experimentos.l01_limpieza --paso 2 --hilos "$HILOS" --actualizar
paso "resultados al bucket"
gcloud storage cp resultados/l01_limpieza.json catalogo/estrategias_cf01_lt.json "catalogo/estrategias_$SIGUIENTE.json" \
  "$BUCKET/l01/"
paso "fin"
