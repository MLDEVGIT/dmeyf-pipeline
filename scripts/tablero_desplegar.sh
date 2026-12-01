#!/usr/bin/env bash
# Despliega el tablero público en Cloud Run (diseño, decisión 11). Idempotente.
#
#   bash scripts/tablero_desplegar.sh
#   DMEYF_TABLERO_MIN=1 bash scripts/tablero_desplegar.sh   # el día de la clase: una instancia siempre encendida
#
# Los entornos no se listan: el tablero muestra los que su rol `tablero` puede leer, y ese permiso lo da
# `registro migrar` en cada entorno compartido. Acá la cuenta del tablero solo pasa a ser miembro del rol, una vez.
#
# Cloud Run arma la imagen desde el repo (`--source .`, Procfile); el servicio corre con la cuenta dmeyf-tablero, que
# solo puede conectarse a la base, y su usuario de base tiene el rol `tablero` (lee solo lo que muestra). Una
# instancia como máximo (cada una ocupa una conexión que escucha), pedidos de hasta una hora (la conexión de eventos),
# acceso público y modo --publico (lista cerrada de campos). DMEYF_REPORTES: el bucket del reporte publicado, que el
# servicio lee por generación y sin permisos (es público; docs/nube.md § Caché del bucket público del reporte).
set -euo pipefail
PROYECTO="${DMEYF_PROYECTO:-proj-uba-261012163242176}"
REGION="${DMEYF_REGION:-northamerica-northeast2}"
INSTANCIA="${DMEYF_INSTANCIA:-dmeyf-registro}"
MIN="${DMEYF_TABLERO_MIN:-0}"
CUENTA="dmeyf-tablero@${PROYECTO}.iam.gserviceaccount.com"
cd "$(dirname "$0")/.."
gc() { gcloud --project="$PROYECTO" --quiet "$@"; }

echo "== APIs"
gc services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

echo "== permiso para armar la imagen (Cloud Build usa la cuenta de Compute por defecto)"
NUMERO="$(gc projects describe "$PROYECTO" --format='value(projectNumber)')"
gc projects add-iam-policy-binding "$PROYECTO" --member="serviceAccount:${NUMERO}-compute@developer.gserviceaccount.com" \
  --role=roles/run.builder --condition=None >/dev/null

echo "== cuenta de servicio del tablero"
gc iam service-accounts describe "$CUENTA" >/dev/null 2>&1 || \
  gc iam service-accounts create dmeyf-tablero --display-name="Tablero público de dmeyf-pipeline"
for ROL in roles/cloudsql.client roles/cloudsql.instanceUser; do
  for i in 1 2 3 4 5 6; do
    gc projects add-iam-policy-binding "$PROYECTO" --member="serviceAccount:$CUENTA" --role="$ROL" \
      --condition=None >/dev/null && break || sleep 10
  done
done
USUARIO="${CUENTA%.gserviceaccount.com}"
gc sql users list --instance="$INSTANCIA" --format="value(name)" | grep -qx "$USUARIO" || \
  gc sql users create "$USUARIO" --instance="$INSTANCIA" --type=cloud_iam_service_account
.venv/bin/python -m pipeline_competencia02.acceso tablero "$USUARIO"

echo "== Cloud Run"
gc run deploy dmeyf-tablero --source . --region="$REGION" --service-account="$CUENTA" \
  --allow-unauthenticated --max-instances=1 --min-instances="$MIN" --timeout=3600 --cpu=1 --memory=512Mi \
  --set-env-vars="DMEYF_TABLERO_PUBLICO=1,DMEYF_PG_USUARIO=${USUARIO},DMEYF_REPORTES=gs://dmeyf-reporte-${PROYECTO}"
gc run services describe dmeyf-tablero --region="$REGION" --format="value(status.url)"
