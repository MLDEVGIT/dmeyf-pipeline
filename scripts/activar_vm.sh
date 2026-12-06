#!/usr/bin/env bash
# Grupo 2 de activar-cf01-m25, en UNA VM n2-highmem-8 nueva clonada de agustina/activar-cf01-m25. Datos reales.
# NO CORRER antes de la revisión de este script y de su prueba (tasks.md, tarea 1.3).
# Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar el log.
# Copiado de las acciones tiempo y ensayo de scripts/reajuste_vm.sh con el catálogo como diferencia (design.md,
# decisión 4); sin el pico de memoria (cf01_m25 no tiene reajuste) y sin la secuencia de cf01 (no se compara nada).
#
#   tiempo   2.1: control_de_tiempo.py --catalogo cf01_m25 --limite 900 en 202001 y 202006, cada uno en una carpeta
#            nueva. -> resultados/activar_tiempo.json y gs://<bucket>/activar/                        (≈ 15 min)
#   ensayo   2.2: 202001–202006 con cf01_m25 en una carpeta nueva, sin base de registro. El resumen lleva
#            verificaciones, segundos, clientes y envíos por mes, SIN GANANCIAS (decisión 5: 2020 no se usa para
#            elegir; scripts/resumen_activar.py). -> resultados/activar_ensayo.json y gs://<bucket>/activar/  (≈ 25 min)
# El ensayo va después de escribir el tiempo medido en docs/tiempos.md. Si una acción no pasa, escribe el resumen,
# lo sube y termina en «FALLO».
#
#   bash scripts/vm.sh crear dmeyf-vm-activar agustina/activar-cf01-m25
#   bash scripts/vm.sh entrar dmeyf-vm-activar "nohup bash scripts/activar_vm.sh tiempo > /srv/activar_tiempo.log 2>&1 < /dev/null &"
#   bash scripts/vm.sh entrar dmeyf-vm-activar "nohup bash scripts/activar_vm.sh ensayo > /srv/activar_ensayo.log 2>&1 < /dev/null &"
# De a una por vez (las dos usan los 8 hilos). Cada línea «== hora paso» es un paso. La última línea es «== … fin»
# si terminó bien y «== … FALLO en la línea N (código C)» si no.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY="${DMEYF_PYTHON:-.venv/bin/python}"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
CATALOGO=cf01_m25
RES="${DMEYF_RESULTADOS:-resultados}"   # las pruebas lo apuntan a una carpeta temporal
MARCA="$(date -u +%Y%m%dT%H%M%S)"
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

preparar() {   # lo que necesita preparar_ejecucion en una VM nueva: la historia de 2019 y los modelos del catálogo
  if ! $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if R.historico_2019.exists() else 1)"; then
    paso "historia de 2019 desde el crudo"
    $PY entrenamiento/legado/02_convertir_parquet.py
  fi
  paso "modelos de $CATALOGO, verificados contra el catálogo versionado"
  $PY -m pipeline_competencia02.catalogo bajar --catalogo "$CATALOGO"
}

insumos() {   # un CSV por mes de 202001 a 202006, si faltan
  if ! $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if all((R.insumos / f'competencia_02_{m}_crudo.csv').exists() for m in range(202001, 202007)) else 1)"; then
    paso "insumos 202001–202006"
    $PY -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006
  fi
}

ACCION="${1:?tiempo | ensayo}"
case "$ACCION" in tiempo|ensayo) ;; *) echo "acción desconocida: $ACCION (tiempo | ensayo)" >&2; exit 2 ;; esac
preparar
insumos
mkdir -p "$RES"
NO_PASA=""
case "$ACCION" in
  tiempo)
    for mes in 202001 202006; do
      paso "control de tiempo de $mes con $CATALOGO (límite 900 s)"
      # si el mes se pasa del límite, control_de_tiempo sale con 1: es un resultado, se anota y se sigue
      $PY scripts/control_de_tiempo.py --catalogo "$CATALOGO" --mes "$mes" --limite 900 > "$RES/activar_control_$mes.json" \
        || paso "control de tiempo de $mes: NO pasó (ver $RES/activar_control_$mes.json)"
      cat "$RES/activar_control_$mes.json"
    done
    paso "resumen"
    $PY scripts/resumen_activar.py tiempo --catalogo "$CATALOGO" \
      --controles "$RES/activar_control_202001.json" "$RES/activar_control_202006.json" \
      --salida "$RES/activar_tiempo.json" || NO_PASA="tiempo"
    [ ! -s "$RES/activar_tiempo.json" ] || rm -f "$RES/activar_control_202001.json" "$RES/activar_control_202006.json"   # ya están en el resumen
    gcloud storage cp "$RES/activar_tiempo.json" "$BUCKET/activar/activar_tiempo.json"
    ;;
  ensayo)
    paso "secuencia 202001–202006 con $CATALOGO"
    # sin --resumen: la copia completa trae la retrospectiva con ganancias y queda solo en la carpeta de la VM
    $PY -m pipeline_competencia02.correr_meses --nueva "m25_ensayo_$MARCA" --desde 202001 --hasta 202006 \
      --catalogo "$CATALOGO" || paso "la secuencia no terminó bien (el resumen dice en qué mes; si no llegó a escribirla, el log)"
    paso "resumen sin ganancias"
    $PY scripts/resumen_activar.py ensayo \
      --ejecucion "$($PY -c "from pipeline_competencia02.config import RUTAS; print(RUTAS.entornos / 'm25_ensayo_$MARCA')")" \
      --salida "$RES/activar_ensayo.json" || NO_PASA="ensayo"
    gcloud storage cp "$RES/activar_ensayo.json" "$BUCKET/activar/activar_ensayo.json"
    ;;
esac
[ -z "$NO_PASA" ] || { paso "$NO_PASA: NO pasa (ver el resumen)"; false; }
paso "fin"
