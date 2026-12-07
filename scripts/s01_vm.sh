#!/usr/bin/env bash
# S01 (PLAN_PRUEBAS.md § 43): el respaldo sin historia, en meses sanos y con variables rotas inyectadas. Referencia
# cf01_m25 con su pool de 60 semillas y la fila 0b (cf01_m25_s2), que R02 ya dejó en gs://…/r02/pliegues/<mes>/: acá
# no se fabrica ninguna referencia. Los brazos se suben a esa misma carpeta, cada uno a la suya
# (gs://…/r02/pliegues/<mes>/cf01_m25_sh/ y …/cf01_m25_shr/); las de R02 no se tocan.
# NO CORRER antes de que el código del cambio modelo-de-respaldo esté revisado y el § 43 commiteado (tasks.md, grupo 5).
# Este script no borra ni apaga la VM.
#
#   brazos <catálogo>   fabrica ese brazo en los cuatro pliegues (una VM NUEVA por brazo: prepara los datos)
#   evaluar             meses sanos: la regla del § 35 para los dos brazos (experimentos/r01_pliegues) -> s01_sanos
#   inyectar            meses rotos: los 9 escenarios (experimentos/s01_respaldo) -> s01_rotos; después de «evaluar»,
#                       en la misma VM (usa sus pliegues bajados y resultados/s01_sanos.json)
#   humo <catálogo>     una semilla del brazo en el pliegue de 201906, fábrica y puntaje (experimentos/v01_humo)
#
# Etapa 1, dos VMs (≈ 20 min cada una; GCE no acepta «_» en el nombre de una VM: sh y shr):
#   for b in sh shr; do
#     bash scripts/vm.sh crear dmeyf-vm-s01-$b agustina/modelo-de-respaldo
#     bash scripts/vm.sh entrar dmeyf-vm-s01-$b "nohup bash scripts/s01_vm.sh brazos cf01_m25_$b > /srv/s01.log 2>&1 &"
#   done
# Etapa 2, cuando las dos dicen «fin», en una de ellas (≈ 10 min + ≈ 1 h 20 min, medido el 7-dic); la otra se borra:
#   bash scripts/vm.sh entrar dmeyf-vm-s01-shr \
#     "nohup bash -c 'bash scripts/s01_vm.sh evaluar && bash scripts/s01_vm.sh inyectar' > /srv/s01_medir.log 2>&1 &"
#   Deja resultados/s01_sanos.json y resultados/s01_rotos.json en la VM y en gs://…/s01/.
#
# Avance (cada 10 minutos o menos): bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/s01.log" (o s01_medir.log). La
# última línea es «== … fin» si terminó bien y «== … FALLO en la línea N (código C)» si no.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
export R01_REFERENCIA=cf01_m25
export R01_NOMBRE=s01_sanos
export R01_PROTOCOLO="PLAN_PRUEBAS.md § 43"
export R01_NULO_BRAZOS=cf01_m25_s2
export R01_PLIEGUES=r02/pliegues
BRAZOS="cf01_m25_sh cf01_m25_shr"
PY="${DMEYF_PYTHON:-.venv/bin/python}"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

ACCION="${1:?brazos <catálogo> | evaluar | inyectar | humo <catálogo>}"; shift
case "$ACCION" in
  brazos|humo)
    [ $# -eq 1 ] && [[ " $BRAZOS " == *" $1 "* ]] || { echo "un brazo de S01: $BRAZOS" >&2; exit 2; }
    exec bash scripts/r01_vm.sh "$ACCION" "$1"
    ;;
  evaluar)
    [ $# -eq 0 ] || { echo "evaluar no lleva argumentos: mide $BRAZOS" >&2; exit 2; }
    # shellcheck disable=SC2086
    exec bash scripts/r01_vm.sh evaluar $BRAZOS
    ;;
  inyectar)
    [ -f resultados/s01_sanos.json ] || { echo "falta resultados/s01_sanos.json: primero «evaluar»" >&2; exit 2; }
    paso "meses rotos: los nueve escenarios (PLAN_PRUEBAS.md § 43)"
    $PY -m experimentos.s01_respaldo --modelos "$PL" --hilos "$(nproc)" --salida resultados/s01_rotos.json
    gcloud storage cp resultados/s01_rotos.json "$BUCKET/s01/s01_rotos.json"
    ;;
  *) echo "acción desconocida: $ACCION" >&2; exit 2 ;;
esac
paso "fin"
