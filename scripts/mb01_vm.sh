#!/usr/bin/env bash
# MB01 (PLAN_PRUEBAS.md § 49, cambio modelos-mas-baratos): cf01_m25_c10, la receta de cf01_m25 con el 10 % de CONTINUA
# (peso 10), en VMs n2-highmem-8 nuevas (STANDARD, a lo sumo 4 a la vez; tope del cambio: 6 VM-hora para medir y 12
# en total). En este orden, cada paso escrito en el § 50 y commiteado antes del siguiente:
#   tiempo         paso 1: t₁₇ de M25 y de la receta nueva (--fraccion 0.10) con la ventana sintética de 17 meses
#                  -> resultados/mb01_tiempo_m25.json y resultados/mb01_tiempo_c10.json; se escribe N′ en el § 50
#                  y se commitea ANTES de fabricar ningún pool
#   nulo           paso 2: σ_d, σ_S5 y R_d(8) solo con los pools de cf01_m25 (bajados, solo para leer, de
#                  gs://…/r02/pliegues/ y gs://…/tm01/pliegues/201910/) -> resultados/mb01_nulo.json; se escribe en
#                  el § 50 y se commitea ANTES de puntuar ningún modelo de cf01_m25_c10
#   pool <meses…>  paso 2: fabrica cf01_m25_c10 (binario, 60 semillas) en esos pliegues, a gs://…/mb01/pliegues/<d>/;
#                  se niega sin N′ commiteado (> 8) o si la carpeta del bucket de un pliegue no está vacía
#   evaluar        paso 2: la regla de no pierde (resultados/mb01_baratos.json); se niega sin resultados/mb01_nulo.json
#                  y resultados/mb01_tiempo_c10.json commiteados
# NO CORRER antes de la revisión del código de los grupos 2 y 3 (tasks.md, tarea 4.1) con GitHub Actions en verde y la
# rama pusheada (las VMs la clonan). Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar
# el log. Solo copia al bucket en gs://…/mb01/ (nunca en entornos/produccion ni en catalogo/) y no lee ni escribe
# ningún mes de 202007 en adelante.
#
#   bash scripts/vm.sh crear dmeyf-vm-mb01-tiempo agustina/modelos-mas-baratos
#   bash scripts/vm.sh entrar dmeyf-vm-mb01-tiempo "nohup bash scripts/mb01_vm.sh tiempo > /srv/mb01.log 2>&1 &"
# Paso 2 (después de commitear N′): «nulo» en una VM; con el nulo commiteado y pusheado, dos VMs nuevas para los pools
# (201906 201907 201908 en una, 201909 201910 en la otra) y «evaluar» en la que termine última:
#   … dmeyf-vm-mb01-nulo "nohup bash scripts/mb01_vm.sh nulo > /srv/mb01.log 2>&1 &"
#   … dmeyf-vm-mb01-a "nohup bash scripts/mb01_vm.sh pool 201906 201907 201908 > /srv/mb01.log 2>&1 &"
#   … dmeyf-vm-mb01-b "nohup bash scripts/mb01_vm.sh pool 201909 201910 > /srv/mb01.log 2>&1 &"
#   … "nohup bash scripts/mb01_vm.sh evaluar > /srv/mb01_evaluar.log 2>&1 &"
# Avance: bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/mb01.log" (última línea «== … fin» o «== … FALLO …»).
# Al salir, bien o con error, el log (el archivo al que nohup manda la salida) se copia a
# gs://…/mb01/logs/<acción>_<marca>.log: queda la evidencia aunque la VM se borre.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY="${DMEYF_PYTHON:-.venv/bin/python}"
HILOS="$(nproc)"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
DESTINO="$BUCKET/mb01"                             # lo único que este script escribe en el bucket
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"        # <mes>/<catálogo>/: una carpeta por pliegue y catálogo
REF=cf01_m25
NUEVO=cf01_m25_c10
MARCA="$(date -u +%Y%m%dT%H%M%S)"
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR
# el log es el archivo al que apunta la salida estándar (la redirección del nohup); /proc es el de Linux (la VM)
LOG="$(readlink -f /proc/$$/fd/1 2> /dev/null || true)"
copiar_log() {   # nunca cambia el código de salida: si no hay log o falla la copia, lo dice y sigue
  local c=$?
  if [ -f "$LOG" ]; then
    gcloud storage cp "$LOG" "$DESTINO/logs/${ACCION:-sin_accion}_$MARCA.log" > /dev/null 2>&1 \
      || echo "== no se pudo copiar $LOG al bucket" >&2
  fi
  exit "$c"
}
trap copiar_log EXIT

historia() {   # lo que necesita preparar_ejecucion en una VM nueva: la historia de 2019
  if ! $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if R.historico_2019.exists() else 1)"; then
    paso "historia de 2019 desde el crudo"
    $PY entrenamiento/legado/02_convertir_parquet.py
  fi
}

insumos() {   # un CSV por mes de 202001 a 202006, si faltan (nunca de 202007 en adelante)
  if ! $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if all((R.insumos / f'competencia_02_{m}_crudo.csv').exists() for m in range(202001, 202007)) else 1)"; then
    paso "insumos 202001–202006"
    $PY -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006
  fi
}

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

bajar() {   # bajar <carpeta del bucket> <mes> <catálogos…>: cada uno a $PL/<mes>/<catálogo>/, solo para leer
  local de="$1" d="$2" c
  shift 2
  for c in "$@"; do
    mkdir -p "$PL/$d/$c"
    gcloud storage rsync --recursive "$BUCKET/$de/$d/$c/" "$PL/$d/$c"
  done
}

subir() {   # subir <archivo local>: a gs://…/mb01/, con el mismo nombre
  gcloud storage cp "$1" "$DESTINO/$(basename "$1")"
}

train_de() { $PY -c "import sys; from evaluacion.pliegues import train_de; print(*train_de(int(sys.argv[1])))" "$1"; }

ACCION="${1:?tiempo | pool <meses…> | nulo | evaluar}"; shift
case "$ACCION" in
  tiempo)   # paso 1 (§ 49, puntos 6 y 7): solo reloj, ninguna ganancia; los mismos pasos que «tiempo» de tr01_vm.sh
    CATALOGO=cf01_m25_t10_rj ESTATICO=cf01_m25_t10
    historia
    insumos
    $PY -m pipeline_competencia02.catalogo bajar --catalogo "$ESTATICO"
    # el versionado tiene N = 8; para medir, las 10 primeras semillas de la sustituta (20261124–20261133). Se vuelve
    # al versionado (git checkout) apenas quedan preparadas las dos carpetas: el de 10 nunca se commitea
    paso "$CATALOGO con 10 semillas, solo para medir"
    $PY -m pipeline_competencia02.catalogo derivar --catalogo "$CATALOGO" --semillas 10
    paso "T_antes y T_después: 202001 con el reajuste en plazo 0"
    $PY -m pipeline_competencia02.preparar_ejecucion --nombre "mb01_antes_$MARCA" --hasta 201912 --catalogo "$CATALOGO"
    ENTORNOS="$($PY -c "from pipeline_competencia02.config import RUTAS; print(RUTAS.entornos)")"
    DMEYF_REAJUSTE_PLAZO_S=0 $PY -m pipeline_competencia02.mensual --ejecucion "$ENTORNOS/mb01_antes_$MARCA" \
      --mes 202001 --copiar-desde "$($PY -c "from pipeline_competencia02.correr_meses import insumo; print(insumo(202001))")"
    paso "carpeta hasta 202006 (variables de 201903–202006) para la ventana sintética de 17 meses"
    $PY -m pipeline_competencia02.preparar_ejecucion --nombre "mb01_tiempo_$MARCA" --hasta 202006 --catalogo "$CATALOGO"
    git checkout -- "catalogo/estrategias_$CATALOGO.json"
    # las dos recetas en la misma sesión, una después de la otra: primero M25 (la de la carpeta), después f = 0,10
    paso "t₁₇ de M25, f = 0,25 (10 semillas, solo reloj)"
    $PY -m experimentos.tr01_tiempo --ejecucion "$ENTORNOS/mb01_tiempo_$MARCA" --medido-en "$ENTORNOS/mb01_antes_$MARCA" \
      --salida resultados/mb01_tiempo_m25.json
    subir resultados/mb01_tiempo_m25.json
    paso "t₁₇′ de la receta nueva, f = 0,10 y peso 10 (10 semillas, solo reloj)"
    $PY -m experimentos.tr01_tiempo --ejecucion "$ENTORNOS/mb01_tiempo_$MARCA" --medido-en "$ENTORNOS/mb01_antes_$MARCA" \
      --fraccion 0.10 --salida resultados/mb01_tiempo_c10.json
    subir resultados/mb01_tiempo_c10.json
    # control (§ 49, punto 7): el N de M25 de la sesión tiene que ser 8; con N′ ≤ 8 el cambio termina sin pools
    $PY -c "import json; n = json.load(open('resultados/mb01_tiempo_m25.json'))['N']; \
n2 = json.load(open('resultados/mb01_tiempo_c10.json'))['N']; \
print(f'N de M25 en la sesión: {n}', '' if n == 8 else '(NO es 8: se para y se informa antes del paso 2)'); \
print(f'N′ = {n2}', '(> 8: sigue el paso 2 después de commitearlo)' if n2 > 8 else '(≤ 8: no se adopta, sin pools)')"
    ;;
  # --- acciones del paso 2 (pool, nulo, evaluar): grupo 3 ---
  pool)   # paso 2 (§ 49, punto 8): cf01_m25_c10 en cada pliegue pedido, en gs://…/mb01/pliegues/<d>/cf01_m25_c10/
    [ $# -ge 1 ] || { echo "faltan los meses de validación de los pliegues (201906 … 201910)" >&2; exit 2; }
    # N′ commiteado y > 8 antes de fabricar (punto 7): si no, mb01_baratos termina con el motivo y no se fabrica nada
    $PY -m experimentos.mb01_baratos n-prima > /dev/null
    # acceso al bucket primero: sin esto, un error de credenciales en el ls de abajo pasaría por carpeta vacía
    gcloud storage ls "$BUCKET/r02/pliegues/" > /dev/null \
      || { echo "sin acceso de lectura a $BUCKET (gcloud storage ls falló): no se fabrica nada" >&2; exit 2; }
    for d in "$@"; do   # todo se comprueba antes de fabricar el primero
      case " 201906 201907 201908 201909 201910 " in *" $d "*) ;; *) echo "$d no es un pliegue (201906–201910)" >&2; exit 2 ;; esac
      if gcloud storage ls "$DESTINO/pliegues/$d/$NUEVO/" > /dev/null 2>&1; then
        echo "$DESTINO/pliegues/$d/$NUEVO/ no está vacía: un pool se fabrica en una VM nueva y con la carpeta del" \
          "bucket vacía (muestras_distintas falla con modelos reanudados)" >&2
        exit 2
      fi
      if [ -n "$(ls -A "$PL/$d/$NUEVO" 2> /dev/null)" ]; then echo "$PL/$d/$NUEVO no está vacía" >&2; exit 2; fi
    done
    preparar
    for d in "$@"; do
      paso "$NUEVO: fábrica del pliegue $d (train $(train_de "$d"); las 60 semillas del catálogo, solo el binario)"
      mkdir -p "$PL/$d/$NUEVO"
      # shellcheck disable=SC2046
      $PY -m entrenamiento.fabrica --catalogo "$NUEVO" --objetivo binary --meses $(train_de "$d") \
        --modelos "$PL/$d/$NUEVO" --hilos "$HILOS"
      paso "$NUEVO $d: al bucket"
      gcloud storage rsync --recursive "$PL/$d/$NUEVO" "$DESTINO/pliegues/$d/$NUEVO"
    done
    ;;
  nulo)   # paso 2 (§ 49, punto 10): σ_d, σ_S5 y R_d(8) solo con los pools de cf01_m25; no baja nada de cf01_m25_c10
    preparar
    paso "pools de $REF, solo para leer: 201906–201909 de R02 y 201910 de TM01"
    for d in 201906 201907 201908 201909; do bajar r02/pliegues "$d" "$REF"; done
    bajar tm01/pliegues 201910 "$REF"
    paso "ruido nulo de 8 contra 8 (MB01, modo nulo)"
    $PY -m experimentos.mb01_baratos nulo --modelos "$PL" --hilos "$HILOS"
    subir resultados/mb01_nulo.json
    ;;
  evaluar)   # paso 2 (§ 49, puntos 9 a 14): la regla, con el nulo y N′ ya commiteados (mb01_baratos se niega si no)
    for f in resultados/mb01_nulo.json resultados/mb01_tiempo_c10.json resultados/mb01_tiempo_m25.json; do
      git ls-files --error-unmatch "$f" > /dev/null 2>&1 && git diff --quiet HEAD -- "$f" \
        || { echo "falta $f commiteado (§ 49, punto 12: nulo_escrito y n_prima_escrito)" >&2; exit 2; }
    done
    $PY -m experimentos.mb01_baratos n-prima > /dev/null
    preparar
    paso "pools de $REF, solo para leer: 201906–201909 de R02 y 201910 de TM01"
    for d in 201906 201907 201908 201909; do bajar r02/pliegues "$d" "$REF"; done
    bajar tm01/pliegues 201910 "$REF"
    paso "pools de $NUEVO ($DESTINO/pliegues/)"
    for d in 201906 201907 201908 201909 201910; do bajar mb01/pliegues "$d" "$NUEVO"; done
    paso "regla de no pierde a igual tiempo (MB01, modo evaluar)"
    $PY -m experimentos.mb01_baratos evaluar --modelos "$PL" --hilos "$HILOS"
    subir resultados/mb01_baratos.json
    ;;
  *) echo "acción desconocida: $ACCION (tiempo | pool <meses…> | nulo | evaluar)" >&2; exit 2 ;;
esac
paso "fin"
