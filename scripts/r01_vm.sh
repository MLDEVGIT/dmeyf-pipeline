#!/usr/bin/env bash
# R01 (PLAN_PRUEBAS.md § 35): la regla de mejora con pliegues, en VMs n2-highmem-8 nuevas. Solo el binario.
# NO CORRER antes de que el código del cambio regla-de-mejora-con-pliegues esté revisado (tasks.md, grupo 7).
# Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar el log.
#
#   referencia-pliegue <mes>   etapa 1: la referencia en ese pliegue, sus 20 semillas y las 60 del pool (una VM por pliegue)
#   nulo                       etapa 1: baja los cuatro pliegues de la referencia y calcula σ, referencia, potencia y fila 0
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
# Otra medición con las mismas acciones (R02, PLAN_PRUEBAS.md § 39: scripts/r02_vm.sh fija estas variables). Sin
# ninguna, el script hace lo de R01, con sus rutas de siempre:
#   R01_REFERENCIA     catálogo de referencia: sus 20 semillas y las 60 del pool (cf01)
#   R01_NOMBRE         experimento: resultados/<nombre>.json y gs://…/<prefijo del nombre>/ (r01_pliegues)
#   R01_PROTOCOLO      sección del protocolo que queda escrita en el resumen (PLAN_PRUEBAS.md § 35)
#   R01_DESCRIPTIVOS   catálogos que «evaluar» puntúa fuera de la regla, con sus 20 semillas; se bajan de la carpeta
#                      de R01, gs://…/pliegues/ (ninguno)
#   R01_PLIEGUES       carpeta del bucket con los modelos por pliegue de la referencia y los brazos (pliegues)
#   R01_NULO_BRAZOS    fila 0b: la referencia con las semillas de los brazos; «evaluar» la baja y la puntúa (ninguna)
#   R01_REUSAR         carpeta del bucket de la que «referencia-pliegue» copia las 20 semillas del catálogo de la
#                      referencia, ya fabricadas por otra medición y comprobadas contra su manifiesto; solo se entrenan
#                      las 60 del pool (vacío: se fabrican o, en 201908, se copian del catálogo publicado)
#   R01_OBJETIVO       objetivo que fabrica «brazos» y del que se buscan modelos publicados (binary; EP01 fabrica
#                      también el multiclase: scripts/ep01_vm.sh)
#   R01_REF_EN         carpeta del bucket de la que «nulo» y «evaluar» bajan la referencia y la fila 0b, si no es
#                      R01_PLIEGUES (H01, PLAN_PRUEBAS.md § 41: r02/pliegues, sin volver a fabricarlas; vacío: R01_PLIEGUES)
#   R01_FORZAR=1       «brazos» fabrica un brazo condicionado aunque el resumen de la etapa 2 no diga que sus dos
#                      componentes mejoran (sin esto se niega; usarlo es apartarse del protocolo y hay que escribirlo)
# Con otra referencia que cf01, el script se niega a correr con el nombre o la carpeta de R01.
# Un brazo sin modelos publicados (catálogo versionado sin sha256) se entrena también en el pliegue de 201908.
#
# Avance (cada 10 minutos o menos): bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/r01.log"
# Cada línea «== hora paso» es un paso; la fábrica escribe una línea por modelo. La última línea es «== … fin» si
# terminó bien y «== … FALLO en la línea N (código C)» si no.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY="${DMEYF_PYTHON:-.venv/bin/python}"
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"       # <mes>/<catálogo>/: una carpeta por pliegue y catálogo
PUBLICADO=201908                                   # el pliegue con el train del catálogo publicado (201903–201906)
POOL=60                                            # semillas extra de la referencia: el pool del ruido nulo (§ 35)
REF="${R01_REFERENCIA:-cf01}"                      # el catálogo de referencia
NOMBRE="${R01_NOMBRE:-r01_pliegues}"               # experimento: resultados/<nombre>.json (V01: v01_variables; R02: r02_pliegues)
PROTOCOLO="${R01_PROTOCOLO:-PLAN_PRUEBAS.md § 35}"  # sección del protocolo que queda escrita en el resumen
DESCRIPTIVOS="${R01_DESCRIPTIVOS:-}"               # catálogos puntuados fuera de la regla (R02: cf01)
EN_BUCKET="${R01_PLIEGUES:-pliegues}"              # carpeta del bucket de la referencia y los brazos (R02: r02/pliegues)
NULO_BRAZOS="${R01_NULO_BRAZOS:-}"                 # fila 0b (R02: cf01_m25_s2)
REUSAR="${R01_REUSAR:-}"                           # de dónde se copian las 20 del catálogo de la referencia (R02: pliegues)
OBJ="${R01_OBJETIVO:-binary}"                      # objetivo que fabrica «brazos» (EP01: multiclass para cf01_m25_s2mc)
REF_EN="${R01_REF_EN:-$EN_BUCKET}"                 # de dónde se bajan la referencia y la fila 0b (H01: r02/pliegues)
if [ "$REF" != cf01 ] && { [ "$EN_BUCKET" = pliegues ] || [ "$NOMBRE" = r01_pliegues ]; }; then
  echo "con la referencia $REF hacen falta R01_NOMBRE y R01_PLIEGUES propios: r01_pliegues y pliegues/ son de R01" >&2
  exit 2
fi
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

publicados() {   # publicados <catálogo>: «si» o «no» (¿el catálogo versionado tiene el sha256 de sus modelos de $OBJ?)
  local r
  r="$($PY -c "import sys; from pipeline_competencia02 import catalogo as K; \
print('si' if K.tiene_publicados(sys.argv[1], sys.argv[2]) else 'no')" "$1" "$OBJ")"   # si Python falla, termina acá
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

fabricar() {   # fabricar <catálogo> <semillas extra> <mes>: el objetivo $OBJ en ese pliegue, en su carpeta, y al bucket
  local c="$1" extra="$2" d="$3" meses tmp pub
  local carpeta="$PL/$d/$c"
  meses="$($PY -c "import sys; from evaluacion.pliegues import train_de; print(*train_de(int(sys.argv[1])))" "$d")"
  mkdir -p "$carpeta"
  # los modelos publicados: a una carpeta temporal, y de ahí solo los propios. Un brazo sin modelos publicados (su
  # catálogo versionado no tiene sha256: los de V01) se entrena también en este pliegue
  pub="$(publicados "$c")"
  if [ "$c" = "$REF" ] && [ -n "$REUSAR" ]; then   # las 20 del catálogo, de la otra medición; se entrena solo el pool
    paso "$c $d: sus 20 modelos de $REUSAR/, comprobados contra el manifiesto de ese pliegue"
    tmp="$(mktemp -d)"
    gcloud storage rsync --recursive "$BUCKET/$REUSAR/$d/$c/" "$tmp"
    # shellcheck disable=SC2086
    $PY -m pipeline_competencia02.catalogo copiar-de-pliegue --catalogo "$c" --origen "$tmp" --destino "$carpeta" \
      --meses $meses
    rm -rf "$tmp"
  elif [ "$d" = "$PUBLICADO" ] && [ "$pub" = si ]; then
    paso "$c $d: modelos publicados, comprobados contra el catálogo versionado"
    tmp="$(mktemp -d)"
    gcloud storage rsync --recursive "$BUCKET/catalogo/$c/" "$tmp"
    $PY -m pipeline_competencia02.catalogo copiar-publicados --catalogo "$c" --origen "$tmp" --destino "$carpeta"
    rm -rf "$tmp"
  fi
  paso "$c $d: fábrica (train $meses, $extra semillas extra)"
  # shellcheck disable=SC2086
  $PY -m entrenamiento.fabrica --catalogo "$c" --objetivo "$OBJ" --semillas-extra "$extra" \
    --meses $meses --modelos "$carpeta" --hilos "$HILOS"
  paso "$c $d: al bucket"
  gcloud storage rsync --recursive "$carpeta" "$BUCKET/$EN_BUCKET/$d/$c/"
}

bajar_pliegues() {   # bajar_pliegues <carpeta del bucket> <catálogos>: sus cuatro carpetas, cada una a la suya
  local de="$1" c d
  shift
  for d in 201906 201907 201908 201909; do
    for c in "$@"; do
      mkdir -p "$PL/$d/$c"
      gcloud storage rsync --recursive "$BUCKET/$de/$d/$c/" "$PL/$d/$c"
    done
  done
}

ACCION="${1:?referencia-pliegue <mes> | nulo | brazos <catálogos> | evaluar <catálogos> | humo <catálogo>}"; shift
case "$ACCION" in
  referencia-pliegue)
    [ $# -eq 1 ] || { echo "falta el mes de validación" >&2; exit 2; }
    preparar
    fabricar "$REF" "$POOL" "$1"
    ;;
  nulo)
    paso "entradas: el resumen de la medición anterior, si la referencia tiene una"
    $PY -m experimentos.r01_pliegues --referencia "$REF" --comprobar-anterior --salida "resultados/$NOMBRE.json"
    paso "pliegues de $REF del bucket"
    bajar_pliegues "$REF_EN" "$REF"
    paso "ruido nulo, referencia, potencia y fila 0 ($NOMBRE, $PROTOCOLO)"
    $PY -m experimentos.r01_pliegues --modelos "$PL" --hilos "$HILOS" --referencia "$REF" \
      --salida "resultados/$NOMBRE.json" --experimento "$NOMBRE" --protocolo "$PROTOCOLO"
    gcloud storage cp "resultados/$NOMBRE.json" "$BUCKET/${NOMBRE%%_*}/${NOMBRE}_etapa1.json"   # r01/… o r02/…
    ;;
  brazos)
    [ $# -ge 1 ] || { echo "faltan los catálogos" >&2; exit 2; }
    if [ "${R01_FORZAR:-}" != 1 ]; then   # un brazo condicionado: solo si la etapa 2 escrita dice que corresponde
      for c in "$@"; do
        $PY -m experimentos.r01_pliegues --puede-fabricarse "$c" --salida "resultados/$NOMBRE.json"
      done
    fi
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
    if [ "$REF_EN" = "$EN_BUCKET" ]; then
      # shellcheck disable=SC2086
      bajar_pliegues "$EN_BUCKET" "$REF" $NULO_BRAZOS "$@"
    else   # H01: la referencia y la fila 0b de otra medición; los brazos, de la carpeta propia
      # shellcheck disable=SC2086
      bajar_pliegues "$REF_EN" "$REF" $NULO_BRAZOS
      bajar_pliegues "$EN_BUCKET" "$@"
    fi
    # shellcheck disable=SC2086
    [ -z "$DESCRIPTIVOS" ] || bajar_pliegues pliegues $DESCRIPTIVOS
    paso "regla ($NOMBRE, $PROTOCOLO)"
    # shellcheck disable=SC2086
    $PY -m experimentos.r01_pliegues --modelos "$PL" --hilos "$HILOS" --referencia "$REF" --brazos "$@" \
      ${NULO_BRAZOS:+--nulo-brazos "$NULO_BRAZOS"} --descriptivos $DESCRIPTIVOS --salida "resultados/$NOMBRE.json" --experimento "$NOMBRE" --protocolo "$PROTOCOLO"
    gcloud storage cp "resultados/$NOMBRE.json" "$BUCKET/${NOMBRE%%_*}/$NOMBRE.json"   # r01/…, v01/… o r02/…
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
