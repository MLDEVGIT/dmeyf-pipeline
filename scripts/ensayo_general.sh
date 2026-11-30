#!/usr/bin/env bash
# Tarea 10.5, en la VM y desde la etiqueta de la clase: carpeta ensayo_general hasta 202003 y después 202004-202006
# copiados a mano en input/ y procesados de a uno (mirar el tablero entre meses). Requiere el esquema ensayo_general
# migrado (ya está) y los archivos de preparar_insumos.
#   bash scripts/vm.sh entrar <vm> "nohup bash scripts/ensayo_general.sh > /srv/ensayo_general.log 2>&1 &"
set -u
cd /srv/dmeyf-pipeline
PY=.venv/bin/python
E=$($PY -c 'from pipeline_competencia02.config import RUTAS; print(RUTAS.entornos)')
M=$($PY -c 'from pipeline_competencia02.config import RUTAS; print(RUTAS.modelos)')
echo "== $(date -u +%T) carpeta hasta 202003"
$PY -m pipeline_competencia02.correr_meses --nueva ensayo_general --desde 202001 --hasta 202003 \
  --catalogo "$M/estrategias_cf01.json" --registro ensayo_general --respaldo gs://agustinarazanov_buckito2026 \
  --reporte-publico gs://dmeyf-reporte-proj-uba-261012163242176 --resumen /srv/ensayo_general_base.json > /srv/eg_base.log 2>&1
echo "base rc=$?"
for m in 202004 202005 202006; do
  src=$($PY -c "from pipeline_competencia02.correr_meses import insumo; print(insumo($m))")
  cp "$src" "$E/ensayo_general/input/$m.csv"          # copia a mano en input/, como en la clase
  echo "== $(date -u +%T) $m copiado; procesando"
  t0=$(date +%s)
  $PY -m pipeline_competencia02.mensual --ejecucion "$E/ensayo_general" --mes $m > /srv/eg_$m.log 2>&1
  rc=$?
  echo "$m rc=$rc segundos=$(( $(date +%s) - t0 ))"
  sleep 90   # tiempo para mirar el tablero y el reporte entre meses
done
echo "== $(date -u +%T) fin"
