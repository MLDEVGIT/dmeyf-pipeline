#!/usr/bin/env bash
# M01 (muestreo de CONTINUA, PLAN_PRUEBAS.md § 25) en una VM n2-highmem-8, de corrido y sin otro proceso:
# historia, targets y features desde el crudo; cf01 del bucket (f = 1, sin reentrenar); el tiempo de f = 1 con las
# 3 primeras semillas por objetivo; la fábrica de cf01_m50 y cf01_m25 (subidas al bucket); la evaluación y la regla.
# Los resultados quedan en gs://<bucket>/m01/ para bajarlos al repo.
#
#   bash scripts/vm.sh entrar <vm> "nohup bash scripts/m01_vm.sh > /srv/m01.log 2>&1 &"
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
TIEMPO=/srv/m01_tiempo_f1
paso() { echo "== $(date -u +%FT%TZ) $*"; }

paso "historia de 2019 desde el crudo";  $PY entrenamiento/legado/02_convertir_parquet.py
paso "target versión 1";                 $PY entrenamiento/legado/03_construir_target.py
paso "features de 2019";                 $PY entrenamiento/legado/04_generar_features.py
paso "target versión 2";                 $PY -m experimentos.tc01_target_2019
paso "cf01 del bucket (f = 1)";          $PY -m pipeline_competencia02.catalogo bajar --catalogo cf01
paso "tiempo de f = 1 (3 + 3 semillas)"; rm -rf "$TIEMPO"
$PY -m entrenamiento.fabrica --catalogo cf01 --primeros 3 --hilos "$HILOS" --modelos "$TIEMPO"
for c in cf01_m50 cf01_m25; do
  paso "fábrica de $c";                  $PY -m entrenamiento.fabrica --catalogo "$c" --hilos "$HILOS" --subir
done
paso "evaluación y regla"
$PY -m experimentos.m01_muestreo --tiempo-ref "$TIEMPO/fabrica_cf01_primeros3.json" --hilos "$HILOS" --actualizar
paso "resultados al bucket"
gcloud storage cp resultados/m01_muestreo.json catalogo/estrategias_cf01_m50.json catalogo/estrategias_cf01_m25.json \
  "$TIEMPO/fabrica_cf01_primeros3.json" "$BUCKET/m01/"
paso "fin"
