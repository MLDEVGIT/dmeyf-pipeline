#!/usr/bin/env bash
# Da acceso a un integrante: permisos mínimos del proyecto, su usuario de base y sus permisos sobre los esquemas.
# Lo corre la administradora (dueña del proyecto y de la base), con `gcloud auth application-default login` hecho.
# Idempotente: correrlo dos veces no falla ni cambia nada.
#
#   bash scripts/acceso.sh <email> <usuario>      p. ej.  bash scripts/acceso.sh martin@gmail.com martin
#
# Proyecto (diseño, decisión 12): crear y usar VMs que corren con la cuenta dmeyf-vm, entrar por IAP, leer y
# escribir el bucket de datos y conectarse a Cloud SQL con su identidad. Base: rol `lector` sobre los entornos
# compartidos (produccion, ensayo) y su esquema pruebas_<usuario>, donde escribe (pipeline_competencia02/acceso.py).
set -euo pipefail
[ $# -eq 2 ] || { sed -n '5,6p' "$0"; exit 2; }
EMAIL="$1"; USUARIO="$2"

PROYECTO="${DMEYF_PROYECTO:-proj-uba-261012163242176}"
INSTANCIA="${DMEYF_INSTANCIA:-dmeyf-registro}"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
CUENTA_VM="dmeyf-vm@${PROYECTO}.iam.gserviceaccount.com"
cd "$(dirname "$0")/.."

gc() { gcloud --project="$PROYECTO" --quiet "$@"; }

echo "== Permisos del proyecto para $EMAIL"
for ROL in roles/compute.instanceAdmin.v1 roles/iap.tunnelResourceAccessor \
           roles/cloudsql.client roles/cloudsql.instanceUser; do
  gc projects add-iam-policy-binding "$PROYECTO" --member="user:$EMAIL" --role="$ROL" --condition=None >/dev/null
done
# crear VMs que corren con la cuenta de servicio dmeyf-vm (y con ninguna otra)
gc iam service-accounts add-iam-policy-binding "$CUENTA_VM" --member="user:$EMAIL" \
  --role=roles/iam.serviceAccountUser >/dev/null
gc storage buckets add-iam-policy-binding "$BUCKET" --member="user:$EMAIL" --role=roles/storage.objectAdmin >/dev/null

echo "== Usuario de base"
if ! gc sql users list --instance="$INSTANCIA" --format="value(name)" | grep -qx "$EMAIL"; then
  gc sql users create "$EMAIL" --instance="$INSTANCIA" --type=cloud_iam_user
fi

echo "== Permisos en la base"
.venv/bin/python -m pipeline_competencia02.acceso integrante "$EMAIL" --usuario "$USUARIO"
echo "== Listo. $EMAIL entra con: gcloud auth login && gcloud auth application-default login"
