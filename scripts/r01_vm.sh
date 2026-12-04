#!/usr/bin/env bash
# R01 (PLAN_PRUEBAS.md § 35): la regla de mejora con pliegues, en VMs n2-highmem-8 nuevas. Solo el binario.
# NO CORRER antes de que el código del cambio regla-de-mejora-con-pliegues esté revisado (tasks.md, grupo 6).
#
#   referencia            etapa 1: cf01 con 60 semillas en los cuatro pliegues, ruido nulo y potencia (1 VM, ≈ 3 h)
#   brazos <catálogos>    etapa 2: fabrica esos brazos en los cuatro pliegues y los sube (4 VMs en paralelo, ≈ 2 h)
#   evaluar <catálogos>   etapa 2: baja todos los pliegues del bucket y aplica la regla a esos brazos (1 VM, ≈ 1 h)
#
# Etapa 1:
#   bash scripts/vm.sh crear dmeyf-vm-r01 agustina/regla-de-mejora-con-pliegues
#   bash scripts/vm.sh entrar dmeyf-vm-r01 "nohup bash scripts/r01_vm.sh referencia > /srv/r01.log 2>&1 &"
# Etapa 2 (después de escribir σ y la potencia en el § 36), una VM por renglón:
#   … dmeyf-vm-r01a  "nohup bash scripts/r01_vm.sh brazos cf01_m25 cf01_p05 cf01_p03 > /srv/r01.log 2>&1 &"
#   … dmeyf-vm-r01b  "nohup bash scripts/r01_vm.sh brazos cf01_lt cf01_ld > /srv/r01.log 2>&1 &"
#   … dmeyf-vm-r01c  "nohup bash scripts/r01_vm.sh brazos cf01_i1 cf01_i2 > /srv/r01.log 2>&1 &"
#   … dmeyf-vm-r01d  "nohup bash scripts/r01_vm.sh brazos cf01_b3025 cf01_b305 > /srv/r01.log 2>&1 &"
#   y, cuando las cuatro dicen «fin», en cualquiera de ellas:
#   … "nohup bash scripts/r01_vm.sh evaluar cf01_m25 cf01_p05 cf01_p03 cf01_lt cf01_ld cf01_i1 cf01_i2 cf01_b3025 \
#      cf01_b305 > /srv/r01_evaluar.log 2>&1 &"
# Avance (cada 10 minutos o menos): bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/r01.log"
# Cada línea «== hora paso» es un paso; la fábrica escribe una línea por modelo. Termina con «== … fin».
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"       # una carpeta por mes de validación
PUBLICADO=201908                                   # el pliegue con el train del catálogo publicado (201903–201906)
paso() { echo "== $(date -u +%FT%TZ) $*"; }

train_de() {   # los meses de train del pliegue: los dice el código, no este script
  $PY -c "import sys; from evaluacion.pliegues import train_de; print(*train_de(int(sys.argv[1])))" "$1"
}

preparar() {   # la cadena desde el crudo, como scripts/p03_vm.sh, más la clase de 201907
  paso "historia de 2019 desde el crudo";  $PY entrenamiento/legado/02_convertir_parquet.py
  paso "target versión 1";                 $PY entrenamiento/legado/03_construir_target.py
  paso "features de 2019";                 $PY entrenamiento/legado/04_generar_features.py
  paso "target versión 2";                 $PY -m experimentos.tc01_target_2019
  paso "etiqueta BAJA+3";                  $PY -m experimentos.tc03_target_b3
  paso "clase de 201907";                  $PY -m experimentos.tc04_target_201907
}

fabricar() {   # fabricar <catálogo> <semillas extra>: el binario en los cuatro pliegues, subido al bucket
  local c="$1" extra="$2" d
  for d in 201906 201907 201908 201909; do
    mkdir -p "$PL/$d"
    if [ "$d" = "$PUBLICADO" ]; then   # los modelos publicados: la fábrica los reanuda (y entrena lo que falte)
      paso "$c $d: modelos del bucket"
      $PY -m pipeline_competencia02.catalogo bajar --catalogo "$c" --destino "$PL/$d" \
        || echo "aviso: $c no está completo en el bucket; la fábrica entrena lo que falte"
    fi
    paso "$c $d: fábrica (train $(train_de "$d"), $extra semillas extra)"
    # shellcheck disable=SC2046
    $PY -m entrenamiento.fabrica --catalogo "$c" --objetivo binary --semillas-extra "$extra" \
      --meses $(train_de "$d") --modelos "$PL/$d" --hilos "$HILOS"
    paso "$c $d: al bucket"
    gcloud storage rsync --recursive "$PL/$d" "$BUCKET/pliegues/$d/"
  done
}

ACCION="${1:?referencia | brazos <catálogos> | evaluar <catálogos>}"; shift
case "$ACCION" in
  referencia)
    preparar
    fabricar cf01 40
    paso "ruido nulo y potencia"
    $PY -m experimentos.r01_pliegues --modelos "$PL" --hilos "$HILOS"
    gcloud storage cp resultados/r01_pliegues.json "$BUCKET/r01/r01_pliegues_etapa1.json"
    ;;
  brazos)
    [ $# -ge 1 ] || { echo "faltan los catálogos" >&2; exit 2; }
    preparar
    for c in "$@"; do fabricar "$c" 0; done
    ;;
  evaluar)
    [ $# -ge 1 ] || { echo "faltan los catálogos" >&2; exit 2; }
    paso "pliegues del bucket"
    mkdir -p "$PL"
    gcloud storage rsync --recursive "$BUCKET/pliegues/" "$PL"
    paso "regla"
    $PY -m experimentos.r01_pliegues --modelos "$PL" --hilos "$HILOS" --brazos "$@"
    gcloud storage cp resultados/r01_pliegues.json "$BUCKET/r01/r01_pliegues.json"
    ;;
  *) echo "acción desconocida: $ACCION" >&2; exit 2 ;;
esac
paso "fin"
