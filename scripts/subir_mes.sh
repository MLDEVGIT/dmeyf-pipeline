#!/usr/bin/env bash
# Sube el CSV de un mes a la VM y lo procesa con `mensual`, en un solo comando desde la notebook.
#   bash scripts/subir_mes.sh <archivo.csv|.csv.gz> [mes] [entorno]
#   mes: yyyymm; si no se da, sale del nombre del archivo (el primer yyyymm: 202007.csv, competencia_202007.csv.gz…)
#   entorno: medicion_1 (por defecto, VM dmeyf-medicion) o produccion (VM dmeyf-clase, la de la clase)
# Si la VM está apagada, la prende. Al terminar muestra el código de salida y de dónde salió la predicción
# (salida_de.origen: `reajuste` es lo esperado; `sustituta` lleva el motivo al lado).
# Antes del primer mes de una carpeta restaurada hace falta `reajuste variables` (docs/OPERACION.md § Día de la clase).
set -euo pipefail

PROYECTO="${DMEYF_PROYECTO:-proj-uba-261012163242176}"
ZONA="${DMEYF_ZONA:-northamerica-northeast2-c}"
BASE=/srv/datos/pipeline_competencia02/entornos

[ $# -ge 1 ] || { sed -n '2,8p' "$0"; exit 2; }
ARCHIVO="$1"; shift
MES=""
if [ $# -ge 1 ] && [[ "$1" =~ ^20[0-9]{2}(0[1-9]|1[0-2])$ ]]; then MES="$1"; shift; fi
ENTORNO="${1:-medicion_1}"
case "$ENTORNO" in
  produccion)   VM=dmeyf-clase ;;
  medicion_*)   VM=dmeyf-medicion ;;
  *) echo "Entorno desconocido: $ENTORNO (produccion o medicion_<n>)"; exit 2 ;;
esac
[ -f "$ARCHIVO" ] || { echo "No existe: $ARCHIVO"; exit 2; }
[ -n "$MES" ] || MES=$(basename "$ARCHIVO" | grep -oE '20[0-9]{2}(0[1-9]|1[0-2])' | head -1 || true)
[ -n "$MES" ] || { echo "No encuentro el mes (yyyymm) en el nombre: $ARCHIVO; pasalo como segundo argumento"; exit 2; }

gc() { gcloud --project="$PROYECTO" "$@"; }

echo "== $MES → entorno $ENTORNO en la VM $VM"
ESTADO=$(gc compute instances describe "$VM" --zone="$ZONA" --format='value(status)')
if [ "$ESTADO" != RUNNING ]; then
  echo "== $VM está $ESTADO: la prendo"
  gc compute instances start "$VM" --zone="$ZONA"
  until gc compute ssh "$VM" --zone="$ZONA" --tunnel-through-iap -- true 2>/dev/null; do sleep 10; done
fi

# mensual lee CSV: si viene comprimido, se descomprime acá antes de subirlo
LOCAL="$ARCHIVO"
if [[ "$ARCHIVO" == *.gz ]]; then
  LOCAL=$(mktemp -d)/"$MES.csv"; echo "== Descomprimo en $LOCAL"; gunzip -c "$ARCHIVO" > "$LOCAL"
fi

echo "== Subo $LOCAL a $VM:/tmp/$MES.csv"
gc compute scp --zone="$ZONA" --tunnel-through-iap "$LOCAL" "$VM:/tmp/$MES.csv"

echo "== Proceso $MES (el reloj arranca antes de copiar a input/)"
set +e
bash "$(dirname "$0")/vm.sh" entrar "$VM" "python -m pipeline_competencia02.mensual \
    --ejecucion $BASE/$ENTORNO --mes $MES --copiar-desde /tmp/$MES.csv"
CODIGO=$?
set -e

case $CODIGO in
  0) echo "== Código 0: completado" ;;
  2) echo "== Código 2: falló" ;;
  4) echo "== Código 4: rechazado (archivo inválido)" ;;
  *) echo "== Código $CODIGO" ;;
esac
bash "$(dirname "$0")/vm.sh" entrar "$VM" "python -c \"import json; r = json.load(open('$BASE/$ENTORNO/diagnosticos/$MES/reporte.json')); s = r.get('salida_de') or {}; print('== origen:', s.get('origen'), '· motivo:', s.get('motivo'))\"" || true
exit $CODIGO
