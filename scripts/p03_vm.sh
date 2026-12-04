#!/usr/bin/env bash
# P03 (PLAN_PRUEBAS.md § 33): fabrica los brazos cf01_b3025 y cf01_b305 (solo el binario, con BAJA+3 de 201903–201905
# a peso 0,25 y 0,5; el multiclase es el de cf01) y los evalúa contra cf01, en una VM n2-highmem-8 nueva: cadena desde
# el crudo (con la etiqueta BAJA+3 de tc03, que la fábrica compara con el sha256 del catálogo), cf01 del bucket,
# fábrica de los dos brazos (subidos al bucket), evaluación con --actualizar y resultados a gs://<bucket>/p03/.
#
#   bash scripts/vm.sh crear dmeyf-vm-p03 agustina/peso-de-baja3
#   bash scripts/vm.sh entrar dmeyf-vm-p03 "nohup bash scripts/p03_vm.sh > /srv/p03.log 2>&1 &"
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
paso "etiqueta BAJA+3";                  $PY -m experimentos.tc03_target_b3
paso "cf01 del bucket";                  $PY -m pipeline_competencia02.catalogo bajar --catalogo cf01
for c in cf01_b3025 cf01_b305; do
  paso "fábrica de $c";                  $PY -m entrenamiento.fabrica --catalogo "$c" --hilos "$HILOS" --subir
done
paso "evaluación y regla";               $PY -m experimentos.p03_peso_baja3 --hilos "$HILOS" --actualizar
paso "resultados al bucket"
gcloud storage cp resultados/p03_peso_baja3.json catalogo/estrategias_cf01_b3025.json \
  catalogo/estrategias_cf01_b305.json "$BUCKET/p03/"
paso "fin"
