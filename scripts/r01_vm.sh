#!/usr/bin/env bash
# R01 (PLAN_PRUEBAS.md § 35): la regla de mejora con pliegues, en VMs n2-highmem-8 nuevas. Solo el binario.
# NO CORRER antes de que el código del cambio regla-de-mejora-con-pliegues esté revisado (tasks.md, grupo 7).
# Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar el log.
#
#   referencia-pliegue <mes>   etapa 1: cf01 en ese pliegue, sus 20 semillas y las 60 del pool (una VM por pliegue)
#   nulo                       etapa 1: baja los cuatro pliegues de cf01 y calcula σ, referencia, potencia y fila 0
#   brazos <catálogos>         etapa 2: fabrica esos brazos en los cuatro pliegues (4 VMs en paralelo)
#   evaluar <catálogos>        etapa 2: baja todos los pliegues y aplica la regla a esos brazos (1 VM)
#
# Etapa 1, cuatro VMs (≈ 45, 60, 60 y 95 min) y después «nulo» en cualquiera de ellas (≈ 30 min):
#   for d in 201906 201907 201908 201909; do
#     bash scripts/vm.sh crear dmeyf-vm-r01-$d agustina/regla-de-mejora-con-pliegues
#     bash scripts/vm.sh entrar dmeyf-vm-r01-$d "nohup bash scripts/r01_vm.sh referencia-pliegue $d > /srv/r01.log 2>&1 &"
#   done
#   bash scripts/vm.sh entrar dmeyf-vm-r01-201909 "nohup bash scripts/r01_vm.sh nulo > /srv/r01_nulo.log 2>&1 &"
# Etapa 2 (después de escribir σ y la potencia en el § 36), una VM por renglón (≈ 2 h cada una):
#   … dmeyf-vm-r01a  "nohup bash scripts/r01_vm.sh brazos cf01_m25 cf01_p05 cf01_p03 > /srv/r01.log 2>&1 &"
#   … dmeyf-vm-r01b  "nohup bash scripts/r01_vm.sh brazos cf01_lt cf01_ld > /srv/r01.log 2>&1 &"
#   … dmeyf-vm-r01c  "nohup bash scripts/r01_vm.sh brazos cf01_i1 cf01_i2 > /srv/r01.log 2>&1 &"
#   … dmeyf-vm-r01d  "nohup bash scripts/r01_vm.sh brazos cf01_b3025 cf01_b305 > /srv/r01.log 2>&1 &"
#   y, cuando las cuatro dicen «fin», en cualquiera de ellas (≈ 1 h):
#   … "nohup bash scripts/r01_vm.sh evaluar cf01_m25 cf01_p05 cf01_p03 cf01_lt cf01_ld cf01_i1 cf01_i2 cf01_b3025 \
#      cf01_b305 > /srv/r01_evaluar.log 2>&1 &"
#
#   humo <catálogo>            V01: una semilla del brazo en el pliegue de 201906, fábrica y puntaje, en una carpeta
#                              descartable (no toca la carpeta de pliegues ni el bucket; no calcula ganancia)
#
# V01 (PLAN_PRUEBAS.md § 38): los brazos de variables se fabrican y se evalúan con las mismas acciones. No tienen
# modelos publicados, así que su pliegue de 201908 también se entrena. Una VM NUEVA por brazo («preparar» no se puede
# correr dos veces en la misma VM). Primero el humo, en una VM aparte que después se borra (≈ 25 min):
#   bash scripts/vm.sh crear dmeyf-vm-v01-humo agustina/variables-de-tendencia-y-evento
#   bash scripts/vm.sh entrar dmeyf-vm-v01-humo "nohup bash scripts/r01_vm.sh humo cf01_vt > /srv/r01.log 2>&1 &"
# Si termina en «fin», los tres brazos (≈ 1 h 15 min cada VM):
#   for b in cf01_vt cf01_vr cf01_ve; do
#     bash scripts/vm.sh crear dmeyf-vm-v01-$b agustina/variables-de-tendencia-y-evento
#     bash scripts/vm.sh entrar dmeyf-vm-v01-$b "nohup bash scripts/r01_vm.sh brazos $b > /srv/r01.log 2>&1 &"
#   done
#   y, cuando las tres dicen «fin», en cualquiera de ellas (≈ 45 min). «evaluar» se niega a escribir el resumen de
#   R01 con un brazo sin modelos publicados: hay que nombrar el experimento.
#   bash scripts/vm.sh entrar dmeyf-vm-v01-cf01_vt "R01_NOMBRE=v01_variables R01_PROTOCOLO='PLAN_PRUEBAS.md § 38' \
#     nohup bash scripts/r01_vm.sh evaluar cf01_vt cf01_vr cf01_ve > /srv/r01_evaluar.log 2>&1 &"
#   Deja resultados/v01_variables.json y gs://…/v01/v01_variables.json.
#
# Avance (cada 10 minutos o menos): bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/r01.log"
# Cada línea «== hora paso» es un paso; la fábrica escribe una línea por modelo. La última línea es «== … fin» si
# terminó bien y «== … FALLO en la línea N (código C)» si no.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"       # <mes>/<catálogo>/: una carpeta por pliegue y catálogo
PUBLICADO=201908                                   # el pliegue con el train del catálogo publicado (201903–201906)
POOL=60                                            # semillas extra de cf01: el pool del ruido nulo (§ 35)
NOMBRE="${R01_NOMBRE:-r01_pliegues}"               # experimento de «evaluar»: resultados/<nombre>.json (V01: v01_variables)
PROTOCOLO="${R01_PROTOCOLO:-PLAN_PRUEBAS.md § 35}"  # sección del protocolo que queda escrita en el resumen
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

publicados() {   # publicados <catálogo>: «si» o «no» (¿el catálogo versionado tiene el sha256 de sus binarios?)
  local r
  r="$($PY -c "import sys; from pipeline_competencia02 import catalogo as K; \
print('si' if K.tiene_publicados(sys.argv[1]) else 'no')" "$1")"   # si Python falla, el script termina acá
  [ "$r" = si ] || [ "$r" = no ] || { echo "publicados $1: respuesta inesperada «$r»" >&2; return 1; }
  echo "$r"
}

preparar() {   # la cadena desde el crudo, como scripts/p03_vm.sh, más la clase de 201907
  paso "historia de 2019 desde el crudo";  $PY entrenamiento/legado/02_convertir_parquet.py
  paso "target versión 1";                 $PY entrenamiento/legado/03_construir_target.py
  paso "features de 2019";                 $PY entrenamiento/legado/04_generar_features.py
  paso "target versión 2";                 $PY -m experimentos.tc01_target_2019
  paso "etiqueta BAJA+3";                  $PY -m experimentos.tc03_target_b3
  paso "clase de 201907";                  $PY -m experimentos.tc04_target_201907
}

fabricar() {   # fabricar <catálogo> <semillas extra> <mes>: el binario en ese pliegue, en su carpeta, y al bucket
  local c="$1" extra="$2" d="$3" meses tmp pub
  local carpeta="$PL/$d/$c"
  meses="$($PY -c "import sys; from evaluacion.pliegues import train_de; print(*train_de(int(sys.argv[1])))" "$d")"
  mkdir -p "$carpeta"
  # los modelos publicados: a una carpeta temporal, y de ahí solo los propios. Un brazo sin modelos publicados (su
  # catálogo versionado no tiene sha256: los de V01) se entrena también en este pliegue
  pub="$(publicados "$c")"
  if [ "$d" = "$PUBLICADO" ] && [ "$pub" = si ]; then
    paso "$c $d: modelos publicados, comprobados contra el catálogo versionado"
    tmp="$(mktemp -d)"
    gcloud storage rsync --recursive "$BUCKET/catalogo/$c/" "$tmp"
    $PY -m pipeline_competencia02.catalogo copiar-publicados --catalogo "$c" --origen "$tmp" --destino "$carpeta"
    rm -rf "$tmp"
  fi
  paso "$c $d: fábrica (train $meses, $extra semillas extra)"
  # shellcheck disable=SC2086
  $PY -m entrenamiento.fabrica --catalogo "$c" --objetivo binary --semillas-extra "$extra" \
    --meses $meses --modelos "$carpeta" --hilos "$HILOS"
  paso "$c $d: al bucket"
  gcloud storage rsync --recursive "$carpeta" "$BUCKET/pliegues/$d/$c/"
}

bajar_pliegues() {   # bajar_pliegues <catálogos>: sus cuatro carpetas del bucket, cada una a la suya
  local c d
  for d in 201906 201907 201908 201909; do
    for c in "$@"; do
      mkdir -p "$PL/$d/$c"
      gcloud storage rsync --recursive "$BUCKET/pliegues/$d/$c/" "$PL/$d/$c"
    done
  done
}

ACCION="${1:?referencia-pliegue <mes> | nulo | brazos <catálogos> | evaluar <catálogos> | humo <catálogo>}"; shift
case "$ACCION" in
  referencia-pliegue)
    [ $# -eq 1 ] || { echo "falta el mes de validación" >&2; exit 2; }
    preparar
    fabricar cf01 "$POOL" "$1"
    ;;
  nulo)
    paso "pliegues de cf01 del bucket"
    bajar_pliegues cf01
    paso "ruido nulo, referencia, potencia y fila 0"
    $PY -m experimentos.r01_pliegues --modelos "$PL" --hilos "$HILOS"
    gcloud storage cp resultados/r01_pliegues.json "$BUCKET/r01/r01_pliegues_etapa1.json"
    ;;
  brazos)
    [ $# -ge 1 ] || { echo "faltan los catálogos" >&2; exit 2; }
    preparar
    for c in "$@"; do
      for d in 201906 201907 201908 201909; do fabricar "$c" 0 "$d"; done
    done
    ;;
  evaluar)
    [ $# -ge 1 ] || { echo "faltan los catálogos" >&2; exit 2; }
    for c in "$@"; do   # el resumen de R01 es de sus nueve brazos: otro experimento tiene que nombrarse
      pub="$(publicados "$c")"
      if [ "$pub" = no ] && [ "$NOMBRE" = r01_pliegues ]; then
        echo "$c no es un brazo de R01: R01_NOMBRE=<experimento> R01_PROTOCOLO=<sección> (V01: v01_variables)" >&2
        exit 2
      fi
    done
    paso "pliegues del bucket"
    bajar_pliegues cf01 "$@"
    paso "regla ($NOMBRE, $PROTOCOLO)"
    $PY -m experimentos.r01_pliegues --modelos "$PL" --hilos "$HILOS" --brazos "$@" \
      --salida "resultados/$NOMBRE.json" --experimento "$NOMBRE" --protocolo "$PROTOCOLO"
    gcloud storage cp "resultados/$NOMBRE.json" "$BUCKET/${NOMBRE%%_*}/$NOMBRE.json"   # r01/… o v01/…
    ;;
  humo)
    [ $# -eq 1 ] || { echo "falta el catálogo" >&2; exit 2; }
    preparar
    paso "humo de $1: una semilla en 201906, fábrica y puntaje"
    $PY -m experimentos.v01_humo --catalogo "$1" --carpeta "$(mktemp -d)" --hilos "$HILOS"
    ;;
  *) echo "acción desconocida: $ACCION" >&2; exit 2 ;;
esac
paso "fin"
