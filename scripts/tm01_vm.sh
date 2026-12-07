#!/usr/bin/env bash
# TM01 y W01 (PLAN_PRUEBAS.md § 47, cambio todos-los-meses): la nueva juzgada en cinco pliegues y el largo de la
# ventana, en VMs n2-highmem-8 nuevas (STANDARD, a lo sumo 4 a la vez; tope del cambio: 16 VM-hora).
# NO CORRER antes de que el código del cambio todos-los-meses esté revisado (tasks.md, grupo 3) y la rama pusheada (las
# VMs la clonan). Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar el log.
#
# Solo se fabrica el pliegue de 201910 (train 201903–201908), en gs://…/tm01/pliegues/201910/<catálogo>/, y las dos
# ventanas cortas de W01, en gs://…/tm01/ventanas/<inicio>-<fin>/cf01_m25_s2/. Los cuatro pliegues viejos se bajan,
# solo para leer, de las carpetas de R02 (gs://…/r02/pliegues/: cf01_m25, cf01_m25_s2, cf01_m25_b305), H01
# (gs://…/h01/pliegues/: cf01_m25_hr, cf01_m25_hb) y EP01 (gs://…/ep01/pliegues/: cf01_m25_z).
#
#   referencia-201910     etapa 1: clase de 201910 y cf01_m25 en el pliegue de 201910 (sus 20 y el pool de 60)
#   nulo                  etapa 1: ruido de cinco pliegues, umbrales y fila 0 (resultados/tm01_etapa1.json); se trae,
#                         se escribe en el § 48 y se commitea ANTES de puntuar ningún brazo en 201910
#   brazos <catálogos>    etapa 2: fabrica esos catálogos en el pliegue de 201910 (binario, 20 semillas nuevas):
#                         cf01_m25_s2 (fila 0b y B de rango_bz), cf01_m25_hr, cf01_m25_hb, cf01_m25_b305, cf01_m25_z
#   ventanas              W01: cf01_m25_s2 con 201907–201908 y con 201905–201908
#   evaluar               etapa 2: baja todo, aplica la regla de cinco pliegues a los cuatro brazos
#                         (resultados/tm01_pliegues.json) y mide W01 (resultados/w01_ventanas.json)
#   rodante [N]           RE01 (§ 47): ensamble rodante con los pools de cf01_m25 de 201906 a 201910, sin fabricar
#                         nada; después de «referencia-201910» (resultados/re01_rodante.json; con N, descriptivo)
#
# Etapa 1, una VM (≈ 1 h 30 min):
#   bash scripts/vm.sh crear dmeyf-vm-tm01-e1 agustina/todos-los-meses
#   bash scripts/vm.sh entrar dmeyf-vm-tm01-e1 "nohup sh -c 'bash scripts/tm01_vm.sh referencia-201910 && \
#     bash scripts/tm01_vm.sh nulo' > /srv/tm01.log 2>&1 &"
# Etapa 2 y W01, tres VMs (≈ 140 modelos de M25) y «evaluar» en la última que termine (≈ 30 min):
#   … dmeyf-vm-tm01-a "nohup bash scripts/tm01_vm.sh brazos cf01_m25_s2 cf01_m25_z > /srv/tm01.log 2>&1 &"
#   … dmeyf-vm-tm01-b "nohup bash scripts/tm01_vm.sh brazos cf01_m25_hr cf01_m25_hb cf01_m25_b305 > /srv/tm01.log 2>&1 &"
#   … dmeyf-vm-tm01-c "nohup bash scripts/tm01_vm.sh ventanas > /srv/tm01.log 2>&1 &"
#   … "nohup bash scripts/tm01_vm.sh evaluar > /srv/tm01_evaluar.log 2>&1 &"
# Si una fábrica se corta, se rehace en una VM nueva y con la carpeta del bucket vacía (muestras_distintas y
# mismas_filas fallan con modelos reanudados).
#
# Avance: bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/tm01.log" (última línea «== … fin» o «== … FALLO …»).
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY="${DMEYF_PYTHON:-.venv/bin/python}"
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"        # <mes>/<catálogo>/: una carpeta por pliegue y catálogo
VE="${DMEYF_VENTANAS:-/srv/datos/ventanas}"        # <inicio>-<fin>/cf01_m25_s2/: las ventanas cortas de W01
REF=cf01_m25
NUEVO=201910
VIEJOS="201906 201907 201908 201909"
POOL=60
BRAZOS_DE_TM01="cf01_m25_s2 cf01_m25_hr cf01_m25_hb cf01_m25_b305 cf01_m25_z"   # lo que se fabrica en 201910
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

preparar() {   # la cadena desde el crudo, más la clase de 201907 y la de 201910; una vez por VM
  if [ -f "$PL/preparado" ]; then paso "datos ya preparados en esta VM"; return; fi
  paso "historia de 2019 desde el crudo";  $PY entrenamiento/legado/02_convertir_parquet.py
  paso "target versión 1";                 $PY entrenamiento/legado/03_construir_target.py
  paso "features de 2019";                 $PY entrenamiento/legado/04_generar_features.py
  paso "target versión 2";                 $PY -m experimentos.tc01_target_2019
  paso "etiqueta BAJA+3";                  $PY -m experimentos.tc03_target_b3
  paso "clase de 201907";                  $PY -m experimentos.tc04_target_201907
  paso "clase de 201910";                  $PY -m experimentos.tc05_target_201910
  mkdir -p "$PL" && touch "$PL/preparado"
}

fabricar() {   # fabricar <catálogo> <semillas extra> <carpeta local> <carpeta del bucket> <meses…>: el binario
  local c="$1" extra="$2" carpeta="$3" destino="$4"
  shift 4
  mkdir -p "$carpeta"
  paso "$c: fábrica (train $*, $extra semillas extra) en $carpeta"
  $PY -m entrenamiento.fabrica --catalogo "$c" --objetivo binary --semillas-extra "$extra" --meses "$@" \
    --modelos "$carpeta" --hilos "$HILOS"
  paso "$c: al bucket ($destino)"
  gcloud storage rsync --recursive "$carpeta" "$BUCKET/$destino/"
}

bajar() {   # bajar <carpeta del bucket> <mes> <catálogos…>: cada uno a $PL/<mes>/<catálogo>/
  local de="$1" d="$2" c
  shift 2
  for c in "$@"; do
    mkdir -p "$PL/$d/$c"
    gcloud storage rsync --recursive "$BUCKET/$de/$d/$c/" "$PL/$d/$c"
  done
}

train_de() { $PY -c "import sys; from evaluacion.pliegues import train_de; print(*train_de(int(sys.argv[1])))" "$1"; }

ACCION="${1:?referencia-201910 | nulo | brazos <catálogos> | ventanas | evaluar | rodante [N]}"; shift
case "$ACCION" in
  referencia-201910)
    preparar
    # shellcheck disable=SC2046
    fabricar "$REF" "$POOL" "$PL/$NUEVO/$REF" "tm01/pliegues/$NUEVO/$REF" $(train_de $NUEVO)
    ;;
  nulo)
    preparar
    paso "$REF en los pliegues viejos (de R02) y en $NUEVO (de TM01)"
    for d in $VIEJOS; do bajar r02/pliegues "$d" "$REF"; done
    bajar tm01/pliegues "$NUEVO" "$REF"
    paso "ruido de cinco pliegues, umbrales y fila 0 (PLAN_PRUEBAS.md § 47)"
    $PY -m experimentos.tm01_pliegues --modelos "$PL" --hilos "$HILOS"
    gcloud storage cp resultados/tm01_etapa1.json "$BUCKET/tm01/tm01_etapa1.json"
    ;;
  brazos)
    [ $# -ge 1 ] || { echo "faltan los catálogos" >&2; exit 2; }
    for c in "$@"; do
      case " $BRAZOS_DE_TM01 " in *" $c "*) ;; *) echo "$c no se fabrica en TM01 ($BRAZOS_DE_TM01)" >&2; exit 2 ;; esac
    done
    [ -f resultados/tm01_etapa1.json ] || { echo "falta resultados/tm01_etapa1.json (etapa 1 commiteada)" >&2; exit 2; }
    preparar
    for c in "$@"; do
      # shellcheck disable=SC2046
      fabricar "$c" 0 "$PL/$NUEVO/$c" "tm01/pliegues/$NUEVO/$c" $(train_de $NUEVO)
    done
    ;;
  ventanas)
    [ -f resultados/tm01_etapa1.json ] || { echo "falta resultados/tm01_etapa1.json (etapa 1 commiteada)" >&2; exit 2; }
    preparar
    fabricar cf01_m25_s2 0 "$VE/201907-201908/cf01_m25_s2" tm01/ventanas/201907-201908/cf01_m25_s2 201907 201908
    fabricar cf01_m25_s2 0 "$VE/201905-201908/cf01_m25_s2" tm01/ventanas/201905-201908/cf01_m25_s2 \
      201905 201906 201907 201908
    ;;
  evaluar)
    [ -f resultados/tm01_etapa1.json ] || { echo "falta resultados/tm01_etapa1.json (etapa 1 commiteada)" >&2; exit 2; }
    preparar
    paso "pliegues viejos (R02, H01, EP01) y el de $NUEVO (TM01)"
    for d in $VIEJOS; do
      bajar r02/pliegues "$d" "$REF" cf01_m25_s2 cf01_m25_b305
      bajar h01/pliegues "$d" cf01_m25_hr cf01_m25_hb
      bajar ep01/pliegues "$d" cf01_m25_z
    done
    # shellcheck disable=SC2086
    bajar tm01/pliegues "$NUEVO" "$REF" $BRAZOS_DE_TM01
    for v in 201907-201908 201905-201908; do
      mkdir -p "$VE/$v/cf01_m25_s2"
      gcloud storage rsync --recursive "$BUCKET/tm01/ventanas/$v/cf01_m25_s2/" "$VE/$v/cf01_m25_s2"
    done
    paso "regla de cinco pliegues (TM01, PLAN_PRUEBAS.md § 47)"
    $PY -m experimentos.tm01_pliegues --modelos "$PL" --hilos "$HILOS" \
      --brazos cf01_m25_hr cf01_m25_hb cf01_m25_b305 rango_bz
    gcloud storage cp resultados/tm01_pliegues.json "$BUCKET/tm01/tm01_pliegues.json"
    paso "largo de la ventana (W01, descriptiva)"
    $PY -m experimentos.w01_ventanas --modelos "$VE" --pliegue "$PL/$NUEVO" --hilos "$HILOS"
    gcloud storage cp resultados/w01_ventanas.json "$BUCKET/tm01/w01_ventanas.json"
    ;;
  rodante)
    preparar
    paso "pools de $REF: los cuatro pliegues de R02 y el de $NUEVO de TM01"
    for d in $VIEJOS; do bajar r02/pliegues "$d" "$REF"; done
    bajar tm01/pliegues "$NUEVO" "$REF"
    paso "ensamble rodante (RE01, PLAN_PRUEBAS.md § 47)"
    $PY -m experimentos.re01_rodante --modelos "$PL" --hilos "$HILOS" ${1:+--n "$1"}
    gcloud storage cp resultados/re01_rodante*.json "$BUCKET/tm01/"
    ;;
  *) echo "acción desconocida: $ACCION" >&2; exit 2 ;;
esac
paso "fin"
