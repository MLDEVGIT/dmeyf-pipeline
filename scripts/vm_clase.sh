#!/usr/bin/env bash
# VM de la clase (tarea 10.8; diseño, decisión 13 «Versión congelada»): se arma el día anterior desde la etiqueta de
# la clase, se prueba sin GitHub ni PyPI y se deja apagada, no borrada. A la mañana se prende y ya tiene todo.
#
#   bash scripts/vm_clase.sh <nombre> [etiqueta]      p. ej.  bash scripts/vm_clase.sh dmeyf-clase clase-cf01-m25-v7
#
# Corre desde la notebook de la administradora (gcloud con su cuenta). Pasos:
#   1. la VM con scripts/vm.sh crear, clonada en la etiqueta (sin rama: HEAD es la etiqueta, como exige produccion);
#   2. lo que necesita red, de una vez: la historia de 2019 en parquet y el catálogo cf01_m25_t10_rj verificado (el de
#      la clase desde la v7, cambio todos-los-meses: sus modelos son los de cf01_m25_t10; hasta la v6, cf01_m25);
#   3. la carpeta de `produccion` desde el bucket, comparada con su base (vm_clase_produccion.py: solo lee Cloud SQL);
#   4. GitHub, PyPI y el instalador de uv bloqueados en /etc/hosts (quedan así para la clase), comprobado con curl;
#   5. la prueba: un mes completo (202001) contra el Postgres local de la VM, en un esquema nuevo (repetible; con el
#      reentrenamiento, ≈ 7 min y ≈ 11 GB: la VM es una n2-highmem-8 de 64 GB);
#   6. la VM apagada.
# Para la clase: `gcloud compute instances start <nombre>` y `bash scripts/vm.sh entrar <nombre>`.
set -euo pipefail
[ $# -ge 1 ] || { sed -n '5,6p' "$0"; exit 2; }
AQUI="$(cd "$(dirname "$0")" && pwd)"
NOMBRE="$1"; ETIQUETA="${2:-$(git -C "$AQUI/.." tag --list 'clase-*' --sort=-creatordate | head -1)}"
PROYECTO="${DMEYF_PROYECTO:-proj-uba-261012163242176}"
ZONA="${DMEYF_ZONA:-northamerica-northeast2-c}"
BUCKET="${DMEYF_BUCKET:-gs://agustinarazanov_buckito2026}"
en_vm() { bash "$AQUI/vm.sh" entrar "$NOMBRE" "$@"; }
[ -n "$ETIQUETA" ] || { echo "No hay etiqueta clase-*." >&2; exit 2; }

echo "== 1. VM $NOMBRE desde $ETIQUETA"
bash "$AQUI/vm.sh" crear "$NOMBRE" "$ETIQUETA"
en_vm "git describe --exact-match --tags HEAD"

echo "== 2. historia de 2019 y catálogo cf01_m25_t10_rj"
en_vm "python entrenamiento/legado/02_convertir_parquet.py >/dev/null \
  && python -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25_t10_rj"

echo "== 3. carpeta de produccion desde el bucket, comparada con su base (solo lectura)"
D=/srv/datos/pipeline_competencia02/entornos/produccion
en_vm "mkdir -p $D && gcloud storage rsync --recursive $BUCKET/entornos/produccion $D >/dev/null"
en_vm "python - $D" < "$AQUI/vm_clase_produccion.py"
en_vm "python -m pipeline_competencia02.registro estado --entorno produccion"

echo "== 4. sin GitHub ni PyPI"
en_vm "printf '\n# VM de la clase: sin GitHub ni PyPI (scripts/vm_clase.sh)\n0.0.0.0 github.com codeload.github.com objects.githubusercontent.com raw.githubusercontent.com pypi.org files.pythonhosted.org astral.sh\n' \
  | sudo tee -a /etc/hosts >/dev/null \
  && for u in https://github.com https://pypi.org/simple/ https://files.pythonhosted.org; do \
       if curl -s --max-time 5 -o /dev/null \"\$u\"; then echo \"\$u responde: el bloqueo no anda\"; exit 1; fi; \
       echo \"\$u: sin acceso\"; done"

echo "== 5. un mes (202001) completo, contra el Postgres local de la VM (el camino del plan B)"
# Un esquema nuevo en cada prueba: así se puede repetir y no se escribe nada en Cloud SQL (scripts/humo.sh no sirve
# para esto: su esquema `humo` ya tiene 202001 y una carpeta nueva no coincide con él).
en_vm "export DMEYF_PG_URL=postgresql://dmeyf:dmeyf@localhost:5433/dmeyf && N=prueba_clase_\$(date +%Y%m%d%H%M%S) \
  && python -m pipeline_competencia02.registro migrar --entorno \$N \
  && python -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202001 >/dev/null \
  && python -m pipeline_competencia02.preparar_ejecucion --nombre \$N --hasta 201912 --registro \$N \
       --catalogo cf01_m25_t10_rj >/dev/null \
  && python -m pipeline_competencia02.mensual --ejecucion /srv/datos/pipeline_competencia02/entornos/\$N --mes 202001 \
       --copiar-desde /srv/datos/pipeline_competencia02/insumos/competencia_02_202001_crudo.csv >/dev/null \
  && python -m pipeline_competencia02.registro estado --entorno \$N"
# el Postgres local (plan B) vuelve solo cuando la VM se prende la mañana de la clase
en_vm "sudo docker update --restart unless-stopped \$(sudo docker ps -q) >/dev/null"

echo "== 6. apagar"
gcloud --project="$PROYECTO" --quiet compute instances stop "$NOMBRE" --zone="$ZONA"
echo "== $NOMBRE lista y apagada. Para la clase: gcloud compute instances start $NOMBRE --zone=$ZONA --project=$PROYECTO"
