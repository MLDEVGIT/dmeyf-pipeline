#!/usr/bin/env bash
# P01 (PLAN_PRUEBAS.md § 27): fabrica los brazos cf01_p03 y cf01_p05 (solo el binario: el multiclase es el de cf01) y
# los evalúa contra cf01, en una VM n2-highmem-8 nueva: cadena desde el crudo, cf01 del bucket, fábrica de los dos
# brazos (subidos al bucket), evaluación con --actualizar y resultados a gs://<bucket>/p01/.
#
#   bash scripts/vm.sh crear dmeyf-vm-p01 agustina/peso-de-baja1
#   bash scripts/vm.sh entrar dmeyf-vm-p01 "nohup bash scripts/p01_vm.sh > /srv/p01.log 2>&1 &"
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
for c in cf01_p03 cf01_p05; do
  paso "fábrica de $c";                  $PY -m entrenamiento.fabrica --catalogo "$c" --hilos "$HILOS" --subir
done
paso "evaluación y regla";               $PY -m experimentos.p01_peso_baja1 --hilos "$HILOS" --actualizar
paso "resultados al bucket"
gcloud storage cp resultados/p01_peso_baja1.json catalogo/estrategias_cf01_p03.json catalogo/estrategias_cf01_p05.json \
  "$BUCKET/p01/"
paso "fin"
