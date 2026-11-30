#!/usr/bin/env bash
# Prueba de humo del camino real (tarea 6.12), después de cada despliegue. En una VM (identidad de la cuenta dmeyf-vm):
#   1. ping a Cloud SQL con identidad de Google;
#   2. un mes completo con el catálogo indicado contra Cloud SQL, en el esquema `humo`;
#   3. el tablero público responde, muestra la corrida y su canal de eventos recibe los avisos de la corrida.
# Devuelve 0 si todo anduvo.
#
#   bash scripts/humo.sh <estrategias_<catálogo>.json> [mes]
set -euo pipefail
cd "$(dirname "$0")/.."
CATALOGO="$1"; MES="${2:-202001}"
TABLERO="${DMEYF_TABLERO_URL:-https://dmeyf-tablero-411419693023.northamerica-northeast2.run.app}"
PY=.venv/bin/python
NOMBRE="humo_$(date +%Y%m%dT%H%M%S)"
echo "== 1. ping"
$PY -m pipeline_competencia02.registro ping
echo "== 2. un mes contra Cloud SQL (esquema humo)"
$PY -m pipeline_competencia02.registro migrar --entorno humo
$PY -m pipeline_competencia02.preparar_insumos --desde "$MES" --hasta "$MES" >/dev/null
$PY -m pipeline_competencia02.preparar_ejecucion --nombre "$NOMBRE" --hasta "$($PY -c "from pipeline_competencia02.comun import anterior; print(anterior($MES))")" \
  --catalogo "$CATALOGO" --registro humo >/dev/null
EVENTOS=$(mktemp)
curl -sN --max-time 300 "$TABLERO/api/eventos?entorno=humo" > "$EVENTOS" &
sleep 2
CARPETA=$($PY -c "from pipeline_competencia02.config import RUTAS; print(RUTAS.entornos / '$NOMBRE')")
INSUMO=$($PY -c "from pipeline_competencia02.correr_meses import insumo; print(insumo($MES))")
$PY -m pipeline_competencia02.mensual --ejecucion "$CARPETA" --mes "$MES" --copiar-desde "$INSUMO" >/dev/null
sleep 3
kill %1 2>/dev/null || true
echo "== 3. tablero"
curl -sf "$TABLERO/api/estado?entorno=humo" | $PY -c "
import json, sys
d = json.load(sys.stdin)
c = d['corridas'][0]
assert c['mes'] == $MES and c['estado'] == 'completada', c
print('corrida', c['id'], c['estado'], round(c['duracion_s'], 1), 's')"
N=$(grep -c '^event: cambio' "$EVENTOS" || true)
echo "avisos recibidos por el tablero durante la corrida: $N"
[ "$N" -gt 0 ]
echo "== humo OK"
