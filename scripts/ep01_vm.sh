#!/usr/bin/env bash
# EP01 (PLAN_PRUEBAS.md § 45): dos modelos combinados por rangos, contra la referencia de R02 (cf01_m25, su pool y su
# fila 0b cf01_m25_s2), que no se reentrena: sus carpetas (gs://…/r02/pliegues/) solo se leen. Los segundos modelos
# van a gs://…/ep01/pliegues/<mes>/<catálogo>/.
# NO CORRER antes de que el código del cambio estrategias-del-podio esté revisado y la rama esté actualizada con main y
# pusheada (las VMs la clonan). Este script no borra ni apaga la VM.
#
#   brazo <catálogo>   fabrica en los cuatro pliegues el segundo modelo de un brazo, con scripts/r01_vm.sh brazos
#                      (prepara los datos desde el crudo: una VM NUEVA por catálogo):
#                        cf01_m25_s2mc   el multiclase (rango_bm), 80 modelos, ≈ 1 h 15 min
#                        cf01_m25_z      el binario con los montos en rango de cero fijo (rango_bz), 80, ≈ 40 min
#   evaluar            baja las carpetas de R02 y de EP01 y mide (en una VM que ya preparó: la de cf01_m25_z, ≈ 20 min)
#
# Dos VMs en paralelo y, cuando las dos dicen «fin», «evaluar» en la de cf01_m25_z:
#   for c in cf01_m25_s2mc cf01_m25_z; do
#     bash scripts/vm.sh crear dmeyf-vm-ep01-${c#cf01_m25_} agustina/estrategias-del-podio
#     bash scripts/vm.sh entrar dmeyf-vm-ep01-${c#cf01_m25_} "nohup bash scripts/ep01_vm.sh brazo $c > /srv/ep01.log 2>&1 &"
#   done
#   bash scripts/vm.sh entrar dmeyf-vm-ep01-z "nohup bash scripts/ep01_vm.sh evaluar > /srv/ep01_evaluar.log 2>&1 &"
# Deja resultados/ep01_podio.json en la VM y gs://…/ep01/ep01_podio.json. Se trae, se escribe el § 46 y la Sección 4
# de docs/MEJORAS.md, se commitea y se pushea. Si una fábrica se corta, NO relanzarla sobre la misma VM: los modelos
# reanudados no dejan la huella de sus filas y «evaluar» falla (mismas_filas). VM nueva y carpeta del bucket vacía.
#
# Avance: bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/ep01.log" (última línea «== … fin» o «== … FALLO …»).
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY="${DMEYF_PYTHON:-.venv/bin/python}"
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"
NOMBRE=ep01_podio
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

ACCION="${1:?brazo <catálogo> | evaluar}"
case "$ACCION" in
  brazo)
    case "${2:-}" in
      cf01_m25_s2mc) objetivo=multiclass ;;
      cf01_m25_z) objetivo=binary ;;
      *) echo "brazo: cf01_m25_s2mc o cf01_m25_z" >&2; exit 2 ;;
    esac
    R01_REFERENCIA=cf01_m25 R01_NOMBRE="$NOMBRE" R01_PROTOCOLO="PLAN_PRUEBAS.md § 45" R01_PLIEGUES=ep01/pliegues \
      R01_OBJETIVO="$objetivo" exec bash scripts/r01_vm.sh brazos "$2"
    ;;
  evaluar)
    paso "pliegues de R02 (referencia y fila 0b) y de EP01 (segundos modelos)"
    for d in 201906 201907 201908 201909; do
      for c in cf01_m25 cf01_m25_s2; do
        mkdir -p "$PL/$d/$c"
        gcloud storage rsync --recursive "$BUCKET/r02/pliegues/$d/$c/" "$PL/$d/$c"
      done
      for c in cf01_m25_s2mc cf01_m25_z; do
        mkdir -p "$PL/$d/$c"
        gcloud storage rsync --recursive "$BUCKET/ep01/pliegues/$d/$c/" "$PL/$d/$c"
      done
    done
    paso "medición ($NOMBRE, PLAN_PRUEBAS.md § 45)"
    $PY -m experimentos.ep01_podio --modelos "$PL" --hilos "$HILOS" --salida "resultados/$NOMBRE.json"
    gcloud storage cp "resultados/$NOMBRE.json" "$BUCKET/ep01/$NOMBRE.json"
    ;;
  *) echo "acción desconocida: $ACCION" >&2; exit 2 ;;
esac
paso "fin"
