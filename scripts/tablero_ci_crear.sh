#!/usr/bin/env bash
# Permiso para que GitHub Actions despliegue el tablero en Cloud Run (tarea 8.12, .github/workflows/tablero.yml).
# Idempotente; lo corre una vez la administradora del proyecto.
#
#   bash scripts/tablero_ci_crear.sh
#
# Sin claves: Workload Identity Federation. GitHub firma un token por corrida; Google lo acepta solo si viene del repo
# MLDEVGIT/dmeyf-pipeline y de la rama main (condición del proveedor), y lo cambia por la identidad de la cuenta
# dmeyf-despliegue, que solo puede armar la imagen y desplegar una revisión que corre como dmeyf-tablero. Un PR (otra
# ref) o un fork (otro repo) no obtiene credenciales.
set -euo pipefail
PROYECTO="${DMEYF_PROYECTO:-proj-uba-261012163242176}"
REPO="MLDEVGIT/dmeyf-pipeline"
POOL=github
PROVEEDOR=github
CUENTA="dmeyf-despliegue@${PROYECTO}.iam.gserviceaccount.com"
TABLERO="dmeyf-tablero@${PROYECTO}.iam.gserviceaccount.com"
gc() { gcloud --project="$PROYECTO" --quiet "$@"; }
NUMERO="$(gc projects describe "$PROYECTO" --format='value(projectNumber)')"
COMPUTE="${NUMERO}-compute@developer.gserviceaccount.com"     # la cuenta con la que Cloud Build arma la imagen

echo "== APIs"
gc services enable iamcredentials.googleapis.com sts.googleapis.com

echo "== pool y proveedor de identidades de GitHub (solo $REPO, rama main)"
gc iam workload-identity-pools describe "$POOL" --location=global >/dev/null 2>&1 || \
  gc iam workload-identity-pools create "$POOL" --location=global --display-name="GitHub Actions"
CONDICION="assertion.repository == '${REPO}' && assertion.ref == 'refs/heads/main'"
if gc iam workload-identity-pools providers describe "$PROVEEDOR" --location=global \
     --workload-identity-pool="$POOL" >/dev/null 2>&1; then
  gc iam workload-identity-pools providers update-oidc "$PROVEEDOR" --location=global \
    --workload-identity-pool="$POOL" --attribute-condition="$CONDICION" >/dev/null
else
  gc iam workload-identity-pools providers create-oidc "$PROVEEDOR" --location=global \
    --workload-identity-pool="$POOL" --display-name="GitHub $REPO" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
    --attribute-condition="$CONDICION"
fi

echo "== cuenta de despliegue"
gc iam service-accounts describe "$CUENTA" >/dev/null 2>&1 || \
  gc iam service-accounts create dmeyf-despliegue --display-name="Despliegue del tablero desde GitHub Actions"
# Cloud Run Source Developer: subir el código, armar la imagen con Cloud Build y desplegar la revisión;
# serviceUsageConsumer: usar las APIs del proyecto. Nada más en el proyecto.
for ROL in roles/run.sourceDeveloper roles/serviceusage.serviceUsageConsumer; do
  for i in 1 2 3 4 5 6; do
    gc projects add-iam-policy-binding "$PROYECTO" --member="serviceAccount:$CUENTA" --role="$ROL" \
      --condition=None >/dev/null && break || sleep 10
  done
done
# actuar como la cuenta del servicio (dmeyf-tablero) y como la que arma la imagen, solo sobre esas dos
for SA in "$TABLERO" "$COMPUTE"; do
  gc iam service-accounts add-iam-policy-binding "$SA" --member="serviceAccount:$CUENTA" \
    --role=roles/iam.serviceAccountUser >/dev/null
done
# los tokens del repo (ya filtrados por la condición del proveedor) pueden tomar la identidad de la cuenta
gc iam service-accounts add-iam-policy-binding "$CUENTA" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/${NUMERO}/locations/global/workloadIdentityPools/${POOL}/attribute.repository/${REPO}" >/dev/null

echo "== para el workflow (.github/workflows/tablero.yml):"
echo "   workload_identity_provider: projects/${NUMERO}/locations/global/workloadIdentityPools/${POOL}/providers/${PROVEEDOR}"
echo "   service_account: ${CUENTA}"
