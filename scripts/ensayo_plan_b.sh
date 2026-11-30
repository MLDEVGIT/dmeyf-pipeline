#!/usr/bin/env bash
# Ensayo del plan B de ida y de vuelta (tarea 5.10), en una VM con Docker (Postgres local) y acceso a Cloud SQL.
#   referencia: 202001–202003 solo contra Cloud SQL (esquema solocloud);
#   ida:        202001 contra Cloud SQL (esquema planb, con respaldo) → Cloud SQL «cae» → restaurar en el Postgres
#               local de la VM → 202002 contra la base local;
#   vuelta:     cargar en Cloud SQL la exportación de la base local (--reemplazar) → 202003 contra Cloud SQL.
# Al final compara las tres salidas con las de la referencia.
#
#   bash scripts/ensayo_plan_b.sh <estrategias_<catálogo>.json>
set -euo pipefail
cd "$(dirname "$0")/.."
CAT="$1"; B="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"; PY=.venv/bin/python
ENT=$($PY -c "from pipeline_competencia02.config import RUTAS; print(RUTAS.entornos)")
insumo() { $PY -c "from pipeline_competencia02.correr_meses import insumo; print(insumo($1))"; }
mes() { $PY -m pipeline_competencia02.mensual --ejecucion "$1" --mes "$2" --copiar-desde "$(insumo "$2")" >/dev/null; echo "   $2 en $(basename "$1"): código $?"; }
M=$(date +%H%M%S)

echo "== referencia: solo Cloud SQL"
$PY -m pipeline_competencia02.correr_meses --nueva "solocloud_$M" --desde 202001 --hasta 202003 --catalogo "$CAT" \
  --registro solocloud >/dev/null
echo "== ida: 202001 contra Cloud SQL, con respaldo"
$PY -m pipeline_competencia02.preparar_ejecucion --nombre "planb_$M" --hasta 201912 --catalogo "$CAT" --registro planb \
  --respaldo "$B" >/dev/null
mes "$ENT/planb_$M" 202001
echo "== Cloud SQL no responde: base local de la VM"
sudo docker compose up -d --wait >/dev/null   # los usuarios de ssh usan docker con sudo
export DMEYF_PG_URL=postgresql://dmeyf:dmeyf@localhost:5433/dmeyf
$PY -m pipeline_competencia02.respaldo restaurar --bucket "$B" --nombre "planb_$M" --destino "$ENT/planb_${M}_local" --esquema planb
mes "$ENT/planb_${M}_local" 202002
$PY -m pipeline_competencia02.registro estado --entorno planb
echo "== vuelta: la exportación local a Cloud SQL"
unset DMEYF_PG_URL
$PY -m pipeline_competencia02.respaldo restaurar --bucket "$B" --nombre "planb_$M" --destino "$ENT/planb_${M}_vuelta" \
  --esquema planb --reemplazar
mes "$ENT/planb_${M}_vuelta" 202003
$PY -m pipeline_competencia02.registro estado --entorno planb
echo "== comparación con la referencia"
ok=0
for m in 202001 202002 202003; do
  ref=$(sha256sum "$ENT/solocloud_$M/output/churn_$m.csv" | cut -c1-16)
  pb=$(sha256sum "$ENT/planb_${M}_vuelta/output/churn_$m.csv" | cut -c1-16)
  echo "   $m: referencia $ref, plan B $pb $([ "$ref" = "$pb" ] && echo iguales || { ok=1; echo DISTINTOS; })"
done
exit $ok
