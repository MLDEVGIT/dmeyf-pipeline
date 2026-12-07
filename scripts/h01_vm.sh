#!/usr/bin/env bash
# H01 (PLAN_PRUEBAS.md § 41): rondas y búsqueda de hiperparámetros del binario, en VMs n2-highmem-8 nuevas (STANDARD).
# NO CORRER antes de que el código del cambio busqueda-de-hiperparametros esté revisado (tasks.md, grupo 6).
# Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar el log.
#
#   rondas-existentes   etapa 1: curva de 50 a 300 árboles del pool de cf01_m25 (de R02) en 201906 y 201907
#   sigma-fuera         etapa 1: σ de la suma de 201908 y 201909 con el mismo pool y sorteo (r01_pliegues, sin brazos)
#   rondas-largas       etapa 2: la receta de cf01_m25 con 3.000 rondas, 5 semillas; k* (brazo H1)
#   buscar              etapa 3: el estudio de Optuna (60 pruebas o 4 h); retoma el del bucket si ya hay uno
#   rondas-elegida      etapa 3: las rondas de la prueba elegida con el train completo (brazo H2); en la VM de «buscar»
#   brazos <catálogos>  confirmación: scripts/r01_vm.sh brazos con las variables de H01 (abajo)
#   evaluar <catálogos> confirmación: scripts/r01_vm.sh evaluar, las tres condiciones (resultados/h01_busqueda.json)
# Cada acción deja su resultado en resultados/ de la VM y en gs://…/h01/. Las tres primeras etapas no dependen entre
# sí: tres VMs en paralelo (≈ 1 h 15 min, ≈ 1 h 15 min y ≈ 5 h 30 min):
#   bash scripts/vm.sh crear dmeyf-vm-h01-e1 agustina/busqueda-de-hiperparametros
#   bash scripts/vm.sh entrar dmeyf-vm-h01-e1 "nohup sh -c 'bash scripts/h01_vm.sh rondas-existentes && \
#     bash scripts/h01_vm.sh sigma-fuera' > /srv/h01.log 2>&1 &"
#   bash scripts/vm.sh crear dmeyf-vm-h01-e2 agustina/busqueda-de-hiperparametros
#   bash scripts/vm.sh entrar dmeyf-vm-h01-e2 "nohup bash scripts/h01_vm.sh rondas-largas > /srv/h01.log 2>&1 &"
#   bash scripts/vm.sh crear dmeyf-vm-h01-e3 agustina/busqueda-de-hiperparametros
#   bash scripts/vm.sh entrar dmeyf-vm-h01-e3 "nohup sh -c 'bash scripts/h01_vm.sh buscar && \
#     bash scripts/h01_vm.sh rondas-elegida' > /srv/h01.log 2>&1 &"
# Se traen los JSON del bucket a resultados/, se escriben σ_fuera, k* y la elegida en el § 41/§ 42, se derivan los
# catálogos (python -m pipeline_competencia02.catalogo derivar --catalogo cf01_m25_hr / cf01_m25_hb), se commitea y se
# pushea ANTES de fabricar ningún brazo. Si «buscar» se corta, en una VM nueva se relanza igual: retoma el estudio
# del bucket sin repetir las pruebas terminadas.
# Confirmación (una VM por brazo; ≈ 41 min cada 300 rondas) y «evaluar» en una de ellas (≈ 1 h):
#   bash scripts/vm.sh entrar dmeyf-vm-h01-hr "nohup bash scripts/h01_vm.sh brazos cf01_m25_hr > /srv/h01.log 2>&1 &"
#   bash scripts/vm.sh entrar dmeyf-vm-h01-hr "nohup bash scripts/h01_vm.sh evaluar cf01_m25_hr cf01_m25_hb \
#     > /srv/h01_evaluar.log 2>&1 &"
#
# Avance: bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/h01.log" (última línea «== … fin» o «== … FALLO …»).
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY="${DMEYF_PYTHON:-.venv/bin/python}"
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"       # <mes>/<catálogo>/: una carpeta por pliegue y catálogo
H01="${DMEYF_H01:-/srv/datos/h01}"                # el archivo del estudio y la marca de datos preparados
REF=cf01_m25                                       # la referencia de H01 (§ 41, punto 0)
DE_R02=r02/pliegues                                # su pool y la fila 0b, ya fabricados por R02 (no se tocan)
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

preparar() {   # la cadena desde el crudo, como scripts/r01_vm.sh; una vez por VM (la segunda acción la salta)
  if [ -f "$H01/preparado" ]; then paso "datos ya preparados en esta VM"; return; fi
  paso "historia de 2019 desde el crudo";  $PY entrenamiento/legado/02_convertir_parquet.py
  paso "target versión 1";                 $PY entrenamiento/legado/03_construir_target.py
  paso "features de 2019";                 $PY entrenamiento/legado/04_generar_features.py
  paso "target versión 2";                 $PY -m experimentos.tc01_target_2019
  paso "etiqueta BAJA+3";                  $PY -m experimentos.tc03_target_b3
  paso "clase de 201907";                  $PY -m experimentos.tc04_target_201907
  mkdir -p "$H01" && touch "$H01/preparado"
}

bajar() {   # bajar <meses>: las carpetas de la referencia de R02 en esos pliegues
  local d
  for d in "$@"; do
    mkdir -p "$PL/$d/$REF"
    gcloud storage rsync --recursive "$BUCKET/$DE_R02/$d/$REF/" "$PL/$d/$REF"
  done
}

subir() { gcloud storage cp "resultados/$1" "$BUCKET/h01/$1"; }

r01() {   # las acciones de scripts/r01_vm.sh con la referencia, la fila 0b y las carpetas de H01
  R01_REFERENCIA="$REF" R01_NOMBRE=h01_busqueda R01_PROTOCOLO="PLAN_PRUEBAS.md § 41" R01_NULO_BRAZOS=cf01_m25_s2 \
    R01_PLIEGUES=h01/pliegues R01_REF_EN="$DE_R02" R01_DESCRIPTIVOS="" R01_REUSAR="" \
    exec bash scripts/r01_vm.sh "$@"
}

ACCION="${1:?rondas-existentes | sigma-fuera | rondas-largas | buscar | rondas-elegida | brazos | evaluar}"; shift
case "$ACCION" in
  rondas-existentes)
    preparar
    paso "pool de $REF en 201906 y 201907 (de $DE_R02)"
    bajar 201906 201907
    paso "curva de 50 a 300 árboles"
    $PY -m experimentos.h01_rondas existentes --modelos "$PL" --hilos "$HILOS"
    subir h01_rondas_existentes.json
    ;;
  sigma-fuera)
    preparar
    paso "pool de $REF en los cuatro pliegues (de $DE_R02)"
    bajar 201906 201907 201908 201909
    paso "ruido nulo con σ de la suma de 201908 y 201909, sin brazos"
    $PY -m experimentos.r01_pliegues --modelos "$PL" --hilos "$HILOS" --referencia "$REF" \
      --salida resultados/h01_nulo.json --experimento h01_nulo --protocolo "PLAN_PRUEBAS.md § 41"
    subir h01_nulo.json
    ;;
  rondas-largas)
    preparar
    paso "curva larga: receta de $REF, 3.000 rondas, 5 semillas"
    $PY -m experimentos.h01_rondas largas --hilos "$HILOS"
    subir h01_rondas_largas.json
    ;;
  buscar)
    preparar
    if gcloud storage ls "$BUCKET/h01/h01_estudio.db" > /dev/null 2>&1; then
      paso "estudio del bucket: se retoma"
      gcloud storage cp "$BUCKET/h01/h01_estudio.db" "$H01/h01_estudio.db"
    fi
    paso "estudio (60 pruebas o 4 h)"
    $PY -m experimentos.h01_busqueda --estudio "$H01/h01_estudio.db" --copiar-a "$BUCKET/h01/h01_estudio.db" \
      --hilos "$HILOS"
    subir h01_busqueda_estudio.json
    ;;
  rondas-elegida)
    preparar
    [ -f resultados/h01_busqueda_estudio.json ] || { echo "falta resultados/h01_busqueda_estudio.json" >&2; exit 2; }
    paso "rondas de la prueba elegida con el train completo"
    $PY -m experimentos.h01_rondas elegida --hilos "$HILOS"
    subir h01_rondas_elegida.json
    ;;
  brazos|evaluar)
    r01 "$ACCION" "$@"
    ;;
  *) echo "acción desconocida: $ACCION" >&2; exit 2 ;;
esac
paso "fin"
