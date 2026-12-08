# Ensayo de la versión de la clase en un proyecto propio (Martín)

Práctica de operación de la **versión de la clase** (`clase-cf01-m25-v7`, catálogo `cf01_m25_t10_rj`) en el proyecto
personal `project-c671957c-74f1-4cbf-901`, sin tocar recursos del equipo ni de Agustina. Documento preparado el
7-dic-2026 y **ejecutado la noche del 7 al 8-dic** (00:36–02:26 UTC): resultados y tiempos reales en § 10.

Qué no es: no es un experimento. No se entrena ningún catálogo, no se buscan hiperparámetros ni se ajusta nada (§ 3).

## 0. Decisiones

| Tema | Decisión |
| --- | --- |
| Código | etiqueta `clase-cf01-m25-v7` → commit `c354f596b4fbc8090a1cee5679e9ece4443eeda8`, comprobado **antes de instalar** (el script de arranque aborta si `HEAD` no es ese commit) y antes de ejecutar |
| Catálogo | `cf01_m25_t10_rj`: recomendación = binario reentrenado en cada corrida; sustituta = binario estático `cf01_m25_t10` |
| Proyecto | `project-c671957c-74f1-4cbf-901` (propio) |
| Máquina | una `n2-highmem-8` (8 vCPU, 64 GB), STANDARD, `northamerica-northeast2-c`, disco pd-ssd de 100 GB, **sin IP pública** |
| Acceso | SSH por IAP (regla de firewall solo desde `35.235.240.0/20`) |
| Salida a Internet | Cloud Router + Cloud NAT en `northamerica-northeast2` (GitHub, PyPI, uv, crudo público, imagen de Postgres) |
| Apagado automático | `--max-run-duration=6h --instance-termination-action=STOP` |
| Datos y respaldo | bucket privado propio `gs://dmeyf-ensayo-c671957c` (nombre libre al 7-dic), acceso uniforme, sin acceso público |
| Registro | Postgres 17 local en la VM (el `docker-compose.yml` del repo), `DMEYF_PG_URL` |
| Fuera | Cloud SQL, Cloud Run (tablero), bucket público del reporte y bucket de Agustina: **no se usan ni se escriben** |
| Cierre | respaldo de archivos y base, restauración comprobada y reporte descargado **antes** de borrar VM, disco y NAT |

## 1. Verificado el 7-dic (desde la notebook, solo lectura)

- **Etiqueta.** `clase-cf01-m25-v7` es anotada (objeto `376082f…`, Agustina, 7-dic 17:31) y apunta a `c354f59` en el
  clon local y en `origin` (`git ls-remote`, también sin credenciales: el repo es público, que es como clona la VM). Un
  clon con `--branch clase-cf01-m25-v7` queda en `c354f59` y `git describe --exact-match` da la etiqueta.
- **Catálogo activo en la etiqueta:** `catalogo.ACTIVO = "cf01_m25_t10_rj"` (`pipeline_competencia02/catalogo.py:369`),
  igual que en `origin/main` (`f4cea38`). Los manifiestos de `cf01_m25`, `cf01_m25_t10` y `cf01_m25_t10_rj` son
  iguales en la etiqueta y en `origin/main`.
- **Modelos estáticos `cf01_m25_t10`** bajados con la cuenta personal desde `gs://agustinarazanov_buckito2026/catalogo/cf01_m25_t10/`
  (solo lectura) a `C:\dev\catalogos_equipo333\cf01_m25_t10` (164 MB): 40 modelos (20 binarios + 20 multiclase) y el
  manifiesto publicado.
  - 40/40 sha256 coinciden con `catalogo/estrategias_cf01_m25_t10.json` y con `catalogo/estrategias_cf01_m25_t10_rj.json`
    de la etiqueta; ninguno falta, ningún archivo extra salvo el manifiesto.
  - El manifiesto publicado es idéntico byte a byte al versionado (sha256 `c717e7a6…258eee`), que es el que
    `estrategias_cf01_m25_t10_rj.json` declara en `deriva_de.sha256`.
  - El verificador del propio pipeline (`catalogo.verificar`, código de la etiqueta) no encuentra ningún problema para
    `cf01_m25_t10_rj` ni para `cf01_m25_t10`.
- **`cf01_m25`** (bajado antes, 40/40 verificados contra su manifiesto) queda aparte en `C:\dev\catalogos_equipo333\cf01_m25`,
  sin cambios (vuelto a verificar: 40/40). No lo usa este ensayo.
- **Proyecto propio:** facturación activa; APIs `compute`, `iap`, `oslogin` y `storage` habilitadas; red `default`
  (auto); sin VMs, routers ni buckets; cuota N2 de 100 vCPU en la región; `n2-highmem-8` disponible en
  `northamerica-northeast2-c`; imagen `ubuntu-2404-lts-amd64` vigente (`v20261205`). Ya existe `default-allow-ssh`
  abierta a `0.0.0.0/0`: sin IP pública no expone la VM, pero conviene saberlo.
- **Externos:** el crudo público responde (`competencia_02_crudo.csv.gz`, 711.222.839 bytes, md5 `a7KeIg6OZuoHVcSCbx/KKA==`).
- **Comandos:** flags de `gcloud` 594 comprobados con `--help` (`--no-address`, `--max-run-duration`,
  `--instance-termination-action`, NAT y bucket); opciones de `correr_meses`, `preparar_*`, `registro`, `respaldo` y
  `catalogo bajar` leídas del código de la etiqueta; el parche del script de arranque (§ 4.1) probado con `bash -n` y
  con un clon real de la etiqueta.
- **Nada del código apunta a recursos del equipo** si se fijan dos variables: el bucket del catálogo es
  `DMEYF_BUCKET` (por defecto el de Agustina) y la base es `DMEYF_PG_URL` (si falta, intenta el Cloud SQL del equipo
  vía `DMEYF_PG_INSTANCIA`). Las dos se fijan en la VM (§ 4.3), y además se apunta `DMEYF_PG_INSTANCIA` a algo
  inexistente del proyecto propio para que un olvido falle en vez de ir al equipo.

## 2. Cómo funciona el reajuste (leído en el código de la etiqueta)

Fuentes: `pipeline_competencia02/reajuste.py`, `etapas/reajuste.py`, `etapas/inferencia.py`, `etapas/estrategias.py`,
`catalogo/estrategias_cf01_m25_t10_rj.json`, README § «Reentrenamiento como recomendación», `docs/OPERACION.md`.

- **Estrategias del catálogo.** `reajuste_cf01_m25_t10` (rol `recomendacion_provisional`, tipo `reajuste`, sin modelos
  propios, `sustituta: binario_cf01_m25_t10_20s`); `binario_cf01_m25_t10_20s` (20 modelos, alternativa y sustituta) y
  `multiclase_p1_cf01_m25_t10_20s` (20 modelos, alternativa). `catalogo bajar --catalogo cf01_m25_t10_rj` baja los de
  `cf01_m25_t10` (`modelos_de`).
- **Receta fija** (no la elige la corrida): parámetros y 300 rondas de la sustituta, muestreo de CONTINUA f = 0,25
  con peso 4, **8 semillas** (20261124…20261131, las primeras 8 de la sustituta), corte heredado (fracción 0,02325).
- **Ventana:** de 201903 a M−2, **sin tope** (`max_meses: null`): 202001 entrena con 201903–201911 (9 meses), 202006
  con 201903–202004 (14). `comprobar_ventana` impide meses posteriores a M−2 o una ventana distinta de la de la receta.
  Las variables de cada mes salen de `features/<mes>.parquet` (las de 201903–201912 las calcula `preparar_ejecucion`).
- **Proceso hijo con plazo.** La etapa `reajuste` (entre `verificar_features` e `inferencia`) lanza
  `python -m pipeline_competencia02.reajuste entrenar` con una hora límite; entre semilla y semilla el hijo corta si
  venció o si murió el padre, y `subprocess.run(timeout=…)` lo mata si no cortó. **Todo o nada:** solo con las 8
  semillas queda `modelos_reajuste/<M>/` y su `reajuste.json`.
- **Plazo.** Declarado `plazo_s = 780` s desde el inicio del comando (o `DMEYF_REAJUSTE_PLAZO_S`, entre 0 y 900 sin
  llegar; `0` = no intentar). Se aplica `min(declarado, 900 − T_después − 120)`, con `T_después` medido en la propia
  carpeta (mayor valor entre los meses ya completados; 100 s en el primer mes → **680 s en 202001**). No se lanza si lo
  que queda es menor que lo fijo más una semilla (69,6 + 60,1 ≈ 130 s), ni si sigue vivo el hijo de un intento anterior.
- **Alternativa estática.** Si el reajuste del mes no está (plazo, fallo, memoria, faltan variables, plazo en 0),
  `inferencia.con_sustituta` hace recomendada a `binario_cf01_m25_t10_20s` con `sustituye_a`: la salida es la del
  estático, **idéntica byte a byte a la de una carpeta con `--catalogo cf01_m25_t10`**. El mes queda completado
  (código 0) con el aviso `reajuste_no_disponible` y el motivo.
- **Dónde se ve:** `diagnosticos/<M>/reporte.json` → `salida_de` (`origen` `reajuste` o `sustituta`, `motivo`,
  `ventana`, `semillas`, `segundos`, `coincidencia_con_la_sustituta`); columna `salida_de` de
  `registro/reporte_acumulado.csv`; `modelos_reajuste/<M>/reajuste.json`.
- **Reintento:** usa el `reajuste.json` guardado y no vuelve a entrenar. `features/` no va al respaldo: en una carpeta
  restaurada se rehace con `python -m pipeline_competencia02.reajuste variables --ejecucion <carpeta>`; si falta, el
  reajuste queda no disponible en todos los meses siguientes.
- **Referencias de la VM del equipo** (§ 48 de `PLAN_PRUEBAS`, `OPERACION.md`): 433–596 s por mes; el proceso que
  reentrena usa 11,4 GB en 202001 y 17,5 GB en 202006. Con 16 GB sale la sustituta: por eso la `n2-highmem-8`.

## 3. Entrenamiento previsto por el catálogo y entrenamiento experimental

| | Entrenamiento mensual del catálogo | Entrenamiento experimental |
| --- | --- | --- |
| Qué es | el reajuste: la etapa `reajuste` de `mensual`, con la receta, la ventana, las semillas y el plazo de `cf01_m25_t10_rj` | fábrica de catálogos, búsquedas, curvas, pliegues, equivalencias, mediciones de tiempo |
| Quién decide algo | nadie: aplica la receta a los meses que llegan; no acepta hiperparámetros, semillas, meses ni corte | elige o mide recetas |
| En este ensayo | **sí**, dentro de `correr_meses`/`mensual`, **solo cuando Martín autorice ejecutar el ensayo** | **no** |

No se corren: `entrenamiento.fabrica`, `scripts/cadena_desde_crudo.sh`, `scripts/*_vm.sh` de experimentos (`h01`,
`tm01`, `tr01`, `r01`, `r02`, `s01`, `ep01`, …), `experimentos/*`, `scripts/equivalencia_reajuste.py`,
`scripts/control_de_tiempo.py`, ni `reajuste entrenar` a mano. Tampoco se cambia el catálogo, la receta ni
`DMEYF_REAJUSTE_PLAZO_S` salvo en la prueba controlada del § 6 (valor 0, que **apaga** el reajuste).

## 4. Pasos

Desde la notebook se trabaja en **Git Bash** con `gcloud` autenticado con la cuenta personal dueña del proyecto.
Lo que dice «en la VM» se escribe en la sesión SSH. Cada bloque de creación necesita autorización explícita antes de
correrlo.

```bash
# notebook (Git Bash): variables de todo el documento
export P=project-c671957c-74f1-4cbf-901 REGION=northamerica-northeast2 ZONA=northamerica-northeast2-c
export VM=dmeyf-ensayo-v7 BUCKET=gs://dmeyf-ensayo-c671957c CUENTA="$(gcloud config get-value account)"
export SA=dmeyf-vm-ensayo@$P.iam.gserviceaccount.com
export ETIQUETA=clase-cf01-m25-v7 COMMIT=c354f596b4fbc8090a1cee5679e9ece4443eeda8
export REPO=https://github.com/MLDEVGIT/dmeyf-pipeline.git
export LOCAL=/c/dev/ensayo_gcp_martin              # carpeta propia: script de arranque y respaldo local
gc() { gcloud --project="$P" --account="$CUENTA" --quiet "$@"; }
entrar() { gc compute ssh "$VM" --zone="$ZONA" --tunnel-through-iap "$@"; }
```

### 4.1 Comprobaciones previas (notebook, sin crear nada)

```bash
cd /c/dev/dmeyf-pipeline-equipo333 && git fetch origin --tags
test "$(git rev-parse "$ETIQUETA^{commit}")" = "$COMMIT" && echo "etiqueta ok"
git ls-remote "$REPO" "refs/tags/$ETIQUETA^{}"                    # tiene que decir $COMMIT
mkdir -p "$LOCAL"
# script de arranque de la etiqueta + comprobación del commit justo después de clonar, antes de instalar nada
git show "$ETIQUETA:scripts/vm_inicio.sh" > "$LOCAL/vm_inicio_fijado.sh"
sed -i 's|^cd "\$DIR"$|cd "$DIR"\nREAL="$(git rev-parse HEAD)"; [ "$REAL" = "c354f596b4fbc8090a1cee5679e9ece4443eeda8" ] \|\| { echo "HEAD $REAL no es c354f59: no se instala nada" >\&2; exit 1; }|' "$LOCAL/vm_inicio_fijado.sh"
diff <(git show "$ETIQUETA:scripts/vm_inicio.sh") "$LOCAL/vm_inicio_fijado.sh"   # una sola línea agregada
bash -n "$LOCAL/vm_inicio_fijado.sh"
```

No se usa `scripts/vm.sh crear`: le da IP pública a la VM y exige la cuenta de servicio `dmeyf-vm@<proyecto>`. El
script de arranque sí es el de la etiqueta (Python 3.12.13 con uv 0.13.8, `requirements.lock` con huellas, crudo,
Postgres local), con la línea de control agregada.

### 4.2 Recursos (notebook) — requiere autorización

```bash
# bucket privado propio
gc storage buckets create "$BUCKET" --location="$REGION" --uniform-bucket-level-access --public-access-prevention
# cuenta de servicio de la VM, solo con acceso a ese bucket
gc iam service-accounts create dmeyf-vm-ensayo --display-name="VM del ensayo de la v7"
gc storage buckets add-iam-policy-binding "$BUCKET" --member="serviceAccount:$SA" --role=roles/storage.objectAdmin
# modelos estáticos ya verificados, a la ruta que espera `catalogo bajar` (DMEYF_BUCKET/catalogo/cf01_m25_t10/)
gc storage rsync --recursive /c/dev/catalogos_equipo333/cf01_m25_t10 "$BUCKET/catalogo/cf01_m25_t10"
gc storage ls -r "$BUCKET/catalogo/cf01_m25_t10/**" | wc -l        # 41 objetos
# SSH solo por IAP
gc compute firewall-rules create dmeyf-permitir-iap-ssh --network=default --direction=INGRESS \
    --allow=tcp:22 --source-ranges=35.235.240.0/20 --target-tags=dmeyf-iap
# salida a Internet sin IP pública
gc compute routers create dmeyf-router --network=default --region="$REGION"
gc compute routers nats create dmeyf-nat --router=dmeyf-router --region="$REGION" \
    --auto-allocate-nat-external-ips --nat-all-subnet-ip-ranges
# la VM (apagado automático a las 6 h de cada arranque: STOP, no borra)
gc compute instances create "$VM" --zone="$ZONA" --machine-type=n2-highmem-8 --provisioning-model=STANDARD \
    --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
    --boot-disk-size=100GB --boot-disk-type=pd-ssd --no-address --shielded-secure-boot --shielded-vtpm \
    --service-account="$SA" --scopes=cloud-platform --tags=dmeyf-iap --labels=proposito=dmeyf-ensayo \
    --max-run-duration=6h --instance-termination-action=STOP \
    --metadata="repo=$REPO,rama=$ETIQUETA" --metadata-from-file=startup-script="$LOCAL/vm_inicio_fijado.sh"
gc compute instances describe "$VM" --zone="$ZONA" --format="value(scheduling.terminationTime)"   # hora del apagado
# esperar la instalación (≈ 10–20 min); si falla, el motivo está en el journal
until entrar --command="test -f /srv/listo" 2>/dev/null; do sleep 30; done
entrar --command="sudo journalctl -u google-startup-scripts --no-pager | tail -20"
```

### 4.3 Puesta a punto en la VM — requiere autorización

```bash
entrar                                              # notebook → VM; queda en /srv/dmeyf-pipeline con el .venv
# --- en la VM ---
git describe --exact-match --tags HEAD              # clase-cf01-m25-v7
test "$(git rev-parse HEAD)" = c354f596b4fbc8090a1cee5679e9ece4443eeda8 && test -z "$(git status --porcelain)" && echo "código fijado y limpio"
sudo tee /etc/profile.d/dmeyf_ensayo.sh >/dev/null <<'EOF'
export DMEYF_PG_URL=postgresql://dmeyf:dmeyf@localhost:5433/dmeyf   # valor público del docker-compose.yml, solo 127.0.0.1
export DMEYF_BUCKET=gs://dmeyf-ensayo-c671957c
export DMEYF_PG_INSTANCIA=project-c671957c-74f1-4cbf-901:northamerica-northeast2:no-existe
EOF
exit                                                # volver a entrar para tomar las variables
entrar
# --- en la VM ---
env | grep DMEYF_
sudo docker update --restart unless-stopped $(sudo docker ps -q) >/dev/null   # Postgres vuelve tras un STOP
python -m pipeline_competencia02.registro ping
curl -s --max-time 10 -o /dev/null -w "pypi %{http_code}\n" https://pypi.org/simple/   # NAT
python -m unittest discover -s pruebas -t .         # la suite de la etiqueta, en verde
python entrenamiento/legado/02_convertir_parquet.py # historia de 2019 (≈ 5 min)
python -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006
python -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25_t10_rj      # desde DMEYF_BUCKET; verifica los 40 sha256
python -m pipeline_competencia02.registro migrar --entorno ensayo_martin
```

### 4.4 Ensayo 202001–202006 con recuperación ante fallo — requiere autorización (incluye el reentrenamiento mensual)

Con `tmux` para que un corte del túnel IAP no mate la corrida (`tmux attach -t ensayo` para volver).

```bash
# --- en la VM ---
tmux new -s ensayo
python -m pipeline_competencia02.correr_meses --nueva ensayo_martin --desde 202001 --hasta 202006 \
    --reintento-en 202003 --catalogo cf01_m25_t10_rj --registro ensayo_martin --respaldo "$DMEYF_BUCKET" \
    2>&1 | tee ~/ensayo_martin.log
```

- `--reintento-en 202003` es la prueba de recuperación del procedimiento (README § 5): 202003 muere después de
  publicar (código 3), 202004 se rechaza (código 4), el reintento de 202003 reconcilia sin recalcular (código 0) y un
  intento más se rechaza. El tiempo de 202003 es la suma de los intentos; el reajuste se entrena una sola vez.
- Duración esperada: ≈ 50 min los seis meses más la preparación (incluye `features/` de 201903–201912).
- `correr_meses` se detiene en el primer mes que no pase sus comprobaciones; resumen en
  `entornos/ensayo_martin/pruebas/`.

**Si la VM se apaga o la corrida se corta a mitad** (apagado automático, túnel, error):

```bash
gc compute instances start "$VM" --zone="$ZONA"     # notebook; Postgres vuelve solo
# --- en la VM ---
E=/srv/datos/pipeline_competencia02/entornos/ensayo_martin
python -m pipeline_competencia02.registro estado --entorno ensayo_martin
# si un mes quedó «en curso» sin latido: liberar con motivo y reintentar ese mes; después, los que falten, en orden
python -m pipeline_competencia02.registro liberar --entorno ensayo_martin --mes <M> --motivo "VM apagada en <etapa>"
python -m pipeline_competencia02.mensual --ejecucion $E --mes <M> \
    --copiar-desde /srv/datos/pipeline_competencia02/insumos/competencia_02_<M>_crudo.csv
```

Los códigos de salida y qué hacer con cada uno están en `docs/OPERACION.md` («Códigos de salida» y «Síntoma → causa →
comando»). Si se perdiera el disco, la carpeta y la base se restauran desde el bucket propio (§ 7) y se sigue con el
mes siguiente (antes, `reajuste variables`, porque `features/` no se respalda).

## 5. Medición del reajuste

Para cada mes, en la carpeta del ensayo:

```bash
# --- en la VM ---
E=/srv/datos/pipeline_competencia02/entornos/ensayo_martin
python - "$E" <<'EOF'
import json, sys
from pathlib import Path
E = Path(sys.argv[1])
for m in (202001, 202002, 202003, 202004, 202005, 202006):
    rep = json.loads((E / "diagnosticos" / str(m) / "reporte.json").read_text(encoding="utf-8"))
    s = rep.get("salida_de") or {}
    rj = E / "modelos_reajuste" / str(m) / "reajuste.json"
    r = json.loads(rj.read_text(encoding="utf-8")) if rj.exists() else {}
    v = s.get("ventana") or []
    print(m, s.get("origen"), s.get("motivo") or "", f"ventana {v[0]}–{v[-1]} ({len(v)})" if v else "",
          "semillas", len(s.get("semillas") or []), "s_reajuste", s.get("segundos"),
          "coincidencia", s.get("coincidencia_con_la_sustituta"), "pico_mb", r.get("pico_memoria_mb"))
EOF
column -s, -t < $E/registro/reporte_acumulado.csv | less -S       # una fila por mes: salida_de, tiempos, envíos
ls $E/pruebas/                                                     # resumen de correr_meses: pared por mes
```

Criterios de que salió como en la clase: los seis meses con código 0, `salida_de.origen = reajuste`, ventana
201903…M−2, 8 semillas, cada mes < 900 s de pared, sin checks fallidos. Si algún mes sale de la sustituta, se anota el
motivo: el mes es válido, pero ese mes no es la operación de la clase. Las cifras son descriptivas: **no deciden
nada** (no hay clase de 2020 para evaluar).

## 6. Prueba controlada de la alternativa estática — requiere autorización

Procedimiento vigente (README § «Reentrenamiento como recomendación»; mismo control que el bloque de la muestra de
`cierres-de-la-v7`, que se corrió sobre la muestra chica): con el plazo en 0 la salida tiene que ser la de la
sustituta e igual byte a byte a la del catálogo estático. Dos carpetas nuevas, sin registro ni respaldo (solo
archivos), después del ensayo principal:

```bash
# --- en la VM ---
python -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25_t10           # los mismos 40 modelos, verificados
DMEYF_REAJUSTE_PLAZO_S=0 python -m pipeline_competencia02.correr_meses --nueva ctl_sustituta \
    --desde 202001 --hasta 202006 --catalogo cf01_m25_t10_rj 2>&1 | tee ~/ctl_sustituta.log
python -m pipeline_competencia02.correr_meses --nueva ctl_estatico \
    --desde 202001 --hasta 202006 --catalogo cf01_m25_t10 2>&1 | tee ~/ctl_estatico.log
R=/srv/datos/pipeline_competencia02/entornos
for m in 202001 202002 202003 202004 202005 202006; do
  a=$(sha256sum < $R/ctl_sustituta/output/churn_$m.csv); b=$(sha256sum < $R/ctl_estatico/output/churn_$m.csv)
  o=$(python -c "import json;print(json.load(open('$R/ctl_sustituta/diagnosticos/$m/reporte.json'))['salida_de']['origen'])")
  [ "$a" = "$b" ] && echo "$m $o igual" || echo "$m $o DISTINTO"
done
```

Esperado: los seis meses `sustituta` con el motivo «plazo en 0: el reajuste no se intenta», y las seis salidas
iguales a las de `ctl_estatico`. La comparación entre `ensayo_martin` (reajuste) y `ctl_sustituta` es descriptiva
(`coincidencia_con_la_sustituta` del § 5). Tiempo: unos 2–3 min por mes en cada carpeta más su preparación.

## 7. Respaldo, restauración y descarga — antes de borrar nada

```bash
# --- en la VM ---
# la etapa `respaldo` de cada mes ya sincronizó la carpeta y la exportación de la base (exportaciones/ultima/) al bucket
python -m pipeline_competencia02.registro exportar --entorno ensayo_martin --destino ~/export_ensayo_martin
gcloud storage rsync --recursive ~/export_ensayo_martin "$DMEYF_BUCKET/exportacion_manual/ensayo_martin"
# los controles no tienen respaldo propio: sus salidas, diagnósticos y resúmenes al bucket
for c in ctl_sustituta ctl_estatico; do for d in output diagnosticos registro pruebas; do
  gcloud storage rsync --recursive /srv/datos/pipeline_competencia02/entornos/$c/$d "$DMEYF_BUCKET/controles/$c/$d"; done; done
gcloud storage cp ~/*.log "$DMEYF_BUCKET/logs/"
# restauración comprobada: carpeta y esquema nuevos, desde el bucket propio, en el Postgres local
python -m pipeline_competencia02.respaldo restaurar --bucket "$DMEYF_BUCKET" --nombre ensayo_martin \
    --destino /srv/datos/pipeline_competencia02/entornos/restaurado_martin --esquema restaurado_martin
#   tiene que terminar con «carpeta y base coinciden» (código 0)
python -m pipeline_competencia02.registro estado --entorno restaurado_martin
```

```bash
# notebook: copia local del reporte, del acumulado, de la exportación y de los controles
mkdir -p "$LOCAL/respaldo"
gc storage rsync --recursive "$BUCKET/entornos/ensayo_martin" "$LOCAL/respaldo/ensayo_martin"
gc storage rsync --recursive "$BUCKET/controles" "$LOCAL/respaldo/controles"
gc storage rsync --recursive "$BUCKET/exportacion_manual" "$LOCAL/respaldo/exportacion_manual"
gc storage cp -r "$BUCKET/logs" "$LOCAL/respaldo/"
ls "$LOCAL/respaldo/ensayo_martin/registro/reporte_seguimiento.html" "$LOCAL/respaldo/ensayo_martin/registro/reporte_acumulado.csv"
```

Se abre `reporte_seguimiento.html` en el navegador (copia sin conexión del tablero) antes de seguir.

## 8. Borrado — requiere autorización, y solo con el § 7 completo

```bash
gc compute instances delete "$VM" --zone="$ZONA" --delete-disks=all
gc compute routers nats delete dmeyf-nat --router=dmeyf-router --region="$REGION"
gc compute routers delete dmeyf-router --region="$REGION"
gc compute firewall-rules delete dmeyf-permitir-iap-ssh
gc compute instances list; gc compute disks list; gc compute routers list --regions="$REGION"   # vacíos
```

Quedan el bucket propio (respaldo del ensayo y los modelos) y la cuenta de servicio; borrarlos es una decisión
aparte.

## 9. Lista de cierre

Estado al cierre (8-dic, ver § 10):

- [x] Etiqueta comprobada en la VM antes de instalar (script de arranque) y antes de ejecutar (§ 4.3)
- [x] `catalogo bajar` desde el bucket propio sin errores
- [x] Seis meses con código 0; recuperación de 202003 como se espera
- [x] Medición del reajuste anotada (origen, ventana, semillas, segundos, pico de memoria, pared por mes)
- [x] Control: seis meses `sustituta` e iguales byte a byte a `cf01_m25_t10`
- [x] Respaldo en el bucket propio, restauración «carpeta y base coinciden», reporte HTML descargado
- [ ] VM, disco, NAT, router y regla de firewall borrados: VM, disco, NAT y router sí; la regla de firewall quedó
  (no estaba en la autorización de borrado)
- [x] Ninguna escritura en `gs://agustinarazanov_buckito2026`, Cloud SQL ni Cloud Run del equipo

## 10. Resultados (ejecutado el 8-dic-2026, UTC)

Todo en `project-c671957c-74f1-4cbf-901`. Del bucket de Agustina solo se leyó (los modelos, desde la notebook, antes
del ensayo); la VM no tuvo acceso a ningún recurso del equipo (su cuenta de servicio solo tiene `objectAdmin` en el
bucket propio, y la base fue siempre el Postgres local).

**Versión usada:** etiqueta `clase-cf01-m25-v7` → commit `c354f596b4fbc8090a1cee5679e9ece4443eeda8`. La VM lo
comprobó en el script de arranque antes de instalar y otra vez antes de ejecutar, con el árbol limpio. Catálogo
`cf01_m25_t10_rj`, con los 40 modelos estáticos de `cf01_m25_t10` copiados al bucket propio y verificados por
`catalogo bajar`.

**Línea de tiempo**

| Paso | Inicio | Duración |
| --- | --- | --- |
| VM creada (sin IP pública; salida por NAT) | 00:36:26 | instalación ≈ 1 min (`/srv/listo` 00:37:39) |
| Código comprobado: `git describe` = `clase-cf01-m25-v7`, `HEAD` = `c354f59`, árbol limpio | 00:39 | — |
| Pruebas de la etiqueta (`unittest discover`): 860 ejecutadas, 785 aprobadas, 75 omitidas, 0 fallidas, 0 errores | 00:40:50 | 238 s (233,1 s según `unittest`) |
| Historia de 2019 en parquet | — | 295 s |
| Insumos 202001–202006 (142.929 a 152.712 clientes) | — | 9 s |
| `catalogo bajar --catalogo cf01_m25_t10_rj` desde el bucket propio: 40 modelos verificados | — | 8 s |
| Ensayo `correr_meses` 202001–202006 con `--reintento-en 202003` | 00:51:51 | **3.157 s** (preparación 93,7 s) |
| Controles `ctl_sustituta` y `ctl_estatico` | 01:46:28 | 817 s y 740 s |
| Respaldo, restauración y copia local | ≈ 02:00 | — |
| VM, disco, NAT y router borrados | 02:25:49 | VM viva **1 h 49 min** |

**Pruebas (log original `logs\pruebas.log`, no se volvieron a correr).** Cierra con `Ran 860 tests in 233.078s` y
`OK (skipped=75)`: 860 ejecutadas, 785 aprobadas, 75 omitidas, ninguna fallida ni con error (tampoco fallos esperados
ni éxitos inesperados). La corrida no fue verbosa, así que el log no dice el motivo de cada omisión. Según los
`skipIf`/`skipUnless` de la etiqueta, en esa VM solo pueden omitirse las que piden la muestra chica
(`DMEYF_MUESTRA_CONFIG`), Chrome, Node o `psutil`: había Postgres local y bash. El log también trae trazas y avisos
que las propias pruebas provocan y verifican: 150 líneas `[LightGBM] [Fatal] … feature_pre_filter`, base inalcanzable,
archivo de entrada faltante, sha256 distinto y `ResourceWarning`. Ninguno hizo fallar una prueba.

**Ensayo con el reajuste** (seis meses con código 0, 14 de 14 comprobaciones de `correr_meses` en cada uno, ningún
check fallido). Pared = proceso `mensual` completo, medido por `correr_meses`:

| Mes | Pared (s) | Margen sobre 900 s | Salida | Ventana | Semillas | Reajuste (s) | Plazo efectivo (s) | Pico del reajuste (GB) | Jaccard con la sustituta |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 202001 | 428,1 | 471,9 | reajuste | 201903–201911 (9) | 8 | 300,7 | 680,0 | 11,2 | 0,860 |
| 202002 | 450,5 | 449,5 | reajuste | 201903–201912 (10) | 8 | 322,2 | 686,3 | 12,4 | 0,811 |
| 202003 | 484,6 | 415,4 | reajuste | 201903–202001 (11) | 8 | 349,8 | 686,1 | 13,4 | 0,808 |
| 202004 | 525,6 | 374,4 | reajuste | 201903–202002 (12) | 8 | 390,1 | 686,1 | 14,8 | 0,787 |
| 202005 | 545,5 | 354,5 | reajuste | 201903–202003 (13) | 8 | 410,5 | 680,5 | 16,1 | 0,758 |
| 202006 | 592,7 | 307,3 | reajuste | 201903–202004 (14) | 8 | 452,3 | 680,5 | 17,4 | 0,708 |

- **Reajuste disponible en los seis meses:** `salida_de.origen = reajuste` con la ventana 201903…M−2 y 8 semillas en
  todos; ningún mes cayó a la sustituta.
- Coincide con lo medido por el equipo (433–596 s por mes; 11,4 a 17,5 GB): el mes más largo deja ≈ 307 s de margen
  sobre 900 y el reajuste de 202006 termina ≈ 230 s antes de su plazo.
- Plazo efectivo: 680 s en 202001 (sin medición previa, 100 s de reserva) y 680–686 s después, con `T_después` medido
  en la carpeta (93,7–99,5 s).
- Envíos de la recomendación: 3.324, 3.399, 3.449, 3.461, 3.494 y 3.551 (fracción 0,02325). Las cifras son
  descriptivas; no deciden nada.

**Fallo provocado en 202003:** (a) muere después de publicar, código 3, 474,7 s; (b) 202004 rechazado, código 4,
2,2 s; (c) el reintento de 202003 reconcilia sin recalcular, código 0, 9,9 s; (d) otro intento rechazado, código 4,
2,3 s. Las cuatro comprobaciones dieron bien; el reajuste de 202003 se entrenó una sola vez (el reintento usó el
guardado). La pared de 202003 (484,6 s) es la suma de (a) y (c).

**Prueba controlada de la alternativa estática:** en `ctl_sustituta` (`cf01_m25_t10_rj` con `DMEYF_REAJUSTE_PLAZO_S=0`)
los seis meses salieron de la sustituta con el motivo «plazo en 0: el reajuste no se intenta», y sus seis salidas son
**idénticas byte a byte** a las de `ctl_estatico` (`cf01_m25_t10`). Pared por mes: 111,8–123,3 s y 110,9–124,4 s.

**Respaldo y restauración:** exportación de la base (`registro exportar`) y carpeta en `gs://dmeyf-ensayo-c671957c`;
`respaldo restaurar` en carpeta y esquema nuevos (`restaurado_martin`): «carpeta y base coinciden», código 0, y las seis
salidas restauradas iguales a las originales.

**Copia local** en `C:\dev\ensayo_gcp_martin\respaldo\` (3,6 GB):

- `ensayo_martin\`: carpeta respaldada, con `output\`, `diagnosticos\`, el reporte HTML
  `registro\reporte_seguimiento.html` y `registro\reporte_acumulado.csv`.
- `resumen\ensayo_martin\secuencia_202001_202006.json`: el resumen de `correr_meses`, que el respaldo del pipeline no
  incluye.
- `controles\`, `exportacion_manual\`, `reajuste\` (los modelos reentrenados de cada mes) y `logs\` (preparación,
  pruebas, ensayo, controles, restauración y `medicion_ensayo_martin.json`).

Hashes (sha256 recalculados el 8-dic sobre la copia local):

- las 6 salidas de `ensayo_martin\output\` coinciden con `sha256_salida` de la tabla de publicación del registro,
  en las dos exportaciones (`ensayo_martin\exportaciones\ultima\` y `exportacion_manual\ensayo_martin\`);
- las 12 salidas de `controles\` coinciden con los hashes que se anotaron en la VM (`logs\controles_comparacion.txt`),
  y las de `ctl_sustituta` son iguales a las de `ctl_estatico`;
- la comparación de las 6 salidas restauradas con las originales se hizo en la VM (`logs\restaurado_comparacion.txt`).

Los scripts que se corrieron están en `C:\dev\ensayo_gcp_martin\scripts\`.

**Diferencias con lo escrito en § 4–7:**

- Los pasos se corrieron como scripts copiados a la VM (`gcloud compute scp`) y lanzados con `bash -l` dentro de `tmux`.
- En Windows, `pscp` no acepta `~/` como destino: hay que usar `VM:archivo`.
- `gcloud compute ssh --command` no abre un shell de login, así que no ve `/etc/profile.d/dmeyf_ensayo.sh`.
- `salida_de.semillas` es un entero, no una lista.
- La regla de firewall `dmeyf-permitir-iap-ssh` no se borró, porque no estaba en la autorización de borrado.

**Recursos eliminados** a las 02:25:49 (verificado con `instances list`, `disks list` y `routers list`): la VM
`dmeyf-ensayo-v7`, su disco de arranque, el NAT `dmeyf-nat` y el router `dmeyf-router`. La IP del NAT, asignada
automáticamente, se liberó con él.

**Qué quedó en el proyecto:**

- el bucket `gs://dmeyf-ensayo-c671957c` (3,87 GB en Standard, `northamerica-northeast2`), que cuesta poco por mes;
- la cuenta de servicio `dmeyf-vm-ensayo`, sin costo;
- la regla de firewall `dmeyf-permitir-iap-ssh`, sin costo.

No quedaron VMs, discos, IPs, snapshots ni routers.

## 11. Resumen para compartir (Agustina, José)

> **Ensayo de la versión de la clase en un proyecto propio (Martín, 8-dic-2026)**
>
> **Qué se probó.** Todo corrió en mi proyecto personal, con una VM `n2-highmem-8` propia, Postgres local en la VM y
> un bucket privado mío:
>
> - etiqueta `clase-cf01-m25-v7` (`c354f59`) y catálogo `cf01_m25_t10_rj`. Los 40 modelos estáticos de
>   `cf01_m25_t10` se leyeron del bucket del equipo y se verificaron por sha256; no se escribió nada en recursos del
>   equipo;
> - suite de pruebas de la etiqueta: 860 ejecutadas, 785 aprobadas y 75 omitidas, sin fallas ni errores. El log
>   no da el motivo de las omisiones; por el código, serían las que piden la muestra chica, Chrome o Node;
> - `correr_meses` 202001–202006: los seis meses terminaron con código 0 y salida del reajuste (8 semillas, ventana
>   201903…M−2). Cada mes tardó de 428 a 593 s, con un margen mínimo de 307 s sobre 900, y el reajuste usó como
>   máximo de 11,2 a 17,4 GB de memoria. Coincide con lo que midió el equipo;
> - fallo provocado en 202003: código 3 → rechazo 4 → reintento 0 sin recalcular → rechazo 4, como dice el README;
> - con el plazo en 0, la alternativa estática dio en los seis meses salidas idénticas byte a byte a `cf01_m25_t10`;
> - respaldo al bucket, restauración en carpeta y esquema nuevos («carpeta y base coinciden») y reporte HTML
>   descargado.
>
> **No cubierto por este ensayo.** Este ensayo no verificó los siguientes componentes. Eso no significa que el equipo
> no los haya probado:
>
> - el registro en el **Cloud SQL del equipo**: identidad de Google, conexión desde la VM de la clase, y migración y
>   exportación contra esa base;
> - el **tablero en Cloud Run** del equipo y la publicación del reporte en el bucket público;
> - la cuenta de servicio, los permisos y la red de la VM del equipo (`scripts/vm.sh crear`, con IP pública);
> - el respaldo en el bucket del equipo y una restauración desde ahí.
>
> Los tiempos salen de una sola corrida en una zona (`northamerica-northeast2-c`): son descriptivos y no deciden nada
> sobre el catálogo.
