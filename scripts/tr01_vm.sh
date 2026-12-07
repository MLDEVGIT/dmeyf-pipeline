#!/usr/bin/env bash
# TR01 (PLAN_PRUEBAS.md § 47, cambio todos-los-meses): el reentrenamiento en la corrida, en UNA VM n2-highmem-8 nueva
# (STANDARD; tope del cambio: 16 VM-hora). En este orden, cada paso escrito en el § 48 y commiteado antes del siguiente:
#   equivalencia   (c) el reajuste de 201910 y de 201909 contra sus pliegues (TM01 y R01), el de 201912 contra el
#                  catálogo estático cf01_m25_t10, y en 201912 las N semillas dos veces y las 3 primeras solas
#                  -> resultados/tr01_equivalencia_<mes>.json                                          (≈ 1 h)
#   tiempo         (a) f₁₇, t₁₇ y el pico de memoria con la ventana sintética de 17 meses, y N
#                  -> resultados/tr01_tiempo.json; se escribe N, se deriva cf01_m25_t10_rj con N y se commitea
#                  ANTES de «control» y «ensayo»                                                        (≈ 45 min)
#   control        control_de_tiempo.py --catalogo cf01_m25_t10_rj --limite 900 en 202001 y 202006
#                  -> resultados/tr01_control_<mes>.json                                                 (≈ 30 min)
#   ensayo         (b) 202001–202006 con cf01_m25_t10_rj y, para la comparación descriptiva, con cf01_m25
#                  -> resultados/tr01_ensayo.json                                                     (≈ 1 h 30 min)
# NO CORRER antes de la revisión del código de los grupos 5 y 6 (tasks.md, tarea 7.1), con el catálogo estático
# cf01_m25_t10 fabricado y subido (tarea 5.3). «control» y «ensayo», después de commitear N (git pull en la VM).
# Este script no borra ni apaga la VM: eso lo hace quien la creó, después de mirar el log.
#
#   bash scripts/vm.sh crear dmeyf-vm-tr01 agustina/todos-los-meses
#   bash scripts/vm.sh entrar dmeyf-vm-tr01 "nohup bash scripts/tr01_vm.sh equivalencia > /srv/tr01.log 2>&1 &"
#   … tiempo, y después de commitear N: git pull; control; ensayo (de a uno: los cuatro usan los 8 hilos).
# Avance: bash scripts/vm.sh entrar dmeyf-vm-tr01 "tail -n 4 /srv/tr01.log" (última línea «== … fin» o «== … FALLO …»).
set -Eeuo pipefail
cd "$(dirname "$0")/.."
PY="${DMEYF_PYTHON:-.venv/bin/python}"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
PL="${DMEYF_PLIEGUES:-/srv/datos/pliegues}"
CATALOGO=cf01_m25_t10_rj
ESTATICO=cf01_m25_t10
MARCA="$(date -u +%Y%m%dT%H%M%S)"
paso() { echo "== $(date -u +%FT%TZ) $*"; }
trap 'c=$?; echo "== $(date -u +%FT%TZ) FALLO en la línea $LINENO (código $c)"' ERR

historia() {   # lo que necesita preparar_ejecucion en una VM nueva: la historia de 2019
  if ! $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if R.historico_2019.exists() else 1)"; then
    paso "historia de 2019 desde el crudo"
    $PY entrenamiento/legado/02_convertir_parquet.py
  fi
}

insumos() {   # un CSV por mes de 202001 a 202006, si faltan
  if ! $PY -c "import sys; from pipeline_competencia02.config import RUTAS as R; sys.exit(0 if all((R.insumos / f'competencia_02_{m}_crudo.csv').exists() for m in range(202001, 202007)) else 1)"; then
    paso "insumos 202001–202006"
    $PY -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006
  fi
}

bajar() {   # bajar <carpeta del bucket> <carpeta local>
  mkdir -p "$2"
  gcloud storage rsync --recursive "$BUCKET/$1/" "$2"
}

ACCION="${1:?equivalencia | tiempo | control | ensayo}"
historia
case "$ACCION" in
  equivalencia)
    paso "modelos de $ESTATICO (los de $CATALOGO), verificados contra el catálogo versionado"
    $PY -m pipeline_competencia02.catalogo bajar --catalogo "$ESTATICO"
    # N todavía no está (lo fija «tiempo»): las equivalencias se miden con 10 semillas; este archivo no se commitea
    paso "$CATALOGO con 10 semillas, solo para las equivalencias"
    $PY -m pipeline_competencia02.catalogo derivar --catalogo "$CATALOGO" --semillas 10
    bajar tm01/pliegues/201910/cf01_m25 "$PL/201910/cf01_m25"
    bajar pliegues/201909/cf01_m25 "$PL/201909/cf01_m25"
    bajar "catalogo/$ESTATICO" "$PL/catalogo/$ESTATICO"
    for x in "201910 $PL/201910/cf01_m25 cf01_m25" "201909 $PL/201909/cf01_m25 cf01_m25" \
             "201912 $PL/catalogo/$ESTATICO $ESTATICO --determinismo"; do
      set -- $x
      paso "reajuste de $1 contra $2"
      $PY scripts/equivalencia_reajuste.py --mes "$1" --pliegue "$2" --catalogo "$CATALOGO" --catalogo-pliegue "$3" \
        ${4:-} --salida "resultados/tr01_equivalencia_$1.json" || paso "$1: NO coincide la ventana (ver el JSON)"
      gcloud storage cp "resultados/tr01_equivalencia_$1.json" "$BUCKET/tr01/tr01_equivalencia_$1.json"
    done
    ;;
  tiempo)
    insumos
    $PY -m pipeline_competencia02.catalogo bajar --catalogo "$ESTATICO"
    paso "$CATALOGO con 10 semillas, solo para medir (este archivo no se commitea)"
    $PY -m pipeline_competencia02.catalogo derivar --catalogo "$CATALOGO" --semillas 10
    paso "T_antes y T_después: 202001 con el reajuste en plazo 0"
    $PY -m pipeline_competencia02.preparar_ejecucion --nombre "tr01_antes_$MARCA" --hasta 201912 --catalogo "$CATALOGO"
    ENTORNOS="$($PY -c "from pipeline_competencia02.config import RUTAS; print(RUTAS.entornos)")"
    DMEYF_REAJUSTE_PLAZO_S=0 $PY -m pipeline_competencia02.mensual --ejecucion "$ENTORNOS/tr01_antes_$MARCA" \
      --mes 202001 --copiar-desde "$($PY -c "from pipeline_competencia02.correr_meses import insumo; print(insumo(202001))")"
    paso "carpeta hasta 202006 (variables de 201903–202006) y ventana sintética de 17 meses"
    $PY -m pipeline_competencia02.preparar_ejecucion --nombre "tr01_tiempo_$MARCA" --hasta 202006 --catalogo "$CATALOGO"
    $PY -m experimentos.tr01_tiempo --ejecucion "$ENTORNOS/tr01_tiempo_$MARCA" --medido-en "$ENTORNOS/tr01_antes_$MARCA"
    rm -f "catalogo/estrategias_$CATALOGO.json"   # el de 10 semillas: N se deriva y se commitea con el resultado
    gcloud storage cp resultados/tr01_tiempo.json "$BUCKET/tr01/tr01_tiempo.json"
    ;;
  control)
    insumos
    [ -f "catalogo/estrategias_$CATALOGO.json" ] || { echo "falta el catálogo derivado con N (commit y git pull)" >&2; exit 2; }
    $PY -m pipeline_competencia02.catalogo bajar --catalogo "$CATALOGO"
    for mes in 202001 202006; do
      paso "control de tiempo de $mes con $CATALOGO (límite 900 s)"
      $PY scripts/control_de_tiempo.py --catalogo "$CATALOGO" --mes "$mes" --limite 900 > "resultados/tr01_control_$mes.json" \
        || paso "control de tiempo de $mes: NO pasó (ver tr01_control_$mes.json)"
      cat "resultados/tr01_control_$mes.json"
      gcloud storage cp "resultados/tr01_control_$mes.json" "$BUCKET/tr01/tr01_control_$mes.json"
    done
    ;;
  ensayo)
    insumos
    [ -f "catalogo/estrategias_$CATALOGO.json" ] || { echo "falta el catálogo derivado con N (commit y git pull)" >&2; exit 2; }
    $PY -m pipeline_competencia02.catalogo bajar --catalogo "$CATALOGO"
    $PY -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25
    paso "ensayo 202001–202006 con $CATALOGO"
    $PY -m pipeline_competencia02.correr_meses --nueva "tr01_ensayo_$MARCA" --desde 202001 --hasta 202006 \
      --catalogo "$CATALOGO" --resumen resultados/tr01_ensayo_secuencia.json
    paso "202001–202006 con cf01_m25 (la v6), para la comparación descriptiva"
    $PY -m pipeline_competencia02.correr_meses --nueva "tr01_v6_$MARCA" --desde 202001 --hasta 202006 \
      --catalogo cf01_m25 --resumen resultados/tr01_ensayo_secuencia_v6.json
    paso "de qué estrategia salió cada mes y la comparación de 202001–202004 (descriptiva, no decide nada)"
    $PY -m experimentos.tr01_ensayo --ensayo "tr01_ensayo_$MARCA" --v6 "tr01_v6_$MARCA"
    gcloud storage cp resultados/tr01_ensayo.json "$BUCKET/tr01/tr01_ensayo.json"
    ;;
  *) echo "acción desconocida: $ACCION (equivalencia | tiempo | control | ensayo)" >&2; exit 2 ;;
esac
paso "fin"
