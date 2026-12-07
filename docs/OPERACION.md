# Manual de operación

Qué hacer cuando algo falla, solo con este documento. La corrida la inicia una persona que la está mirando: el código de
salida, el mensaje y el tablero son el aviso. `E` es la carpeta de ejecución y `X` su esquema (`entorno.json`).

## Códigos de salida de `mensual`

| Código | Significa | Estado en el tablero |
| --- | --- | --- |
| 0 | completado (o recuperado sin recalcular) | corrida verde, mes completado |
| 2 | fallido: una etapa falló | corrida roja, etapa roja con su error |
| 3 | el proceso murió (prueba de reintentos, `PIPELINE_C02_FALLA`) | corrida en curso → interrumpida |
| 4 | rechazado: no se procesó nada | corrida gris con el motivo |
| 5 | la base del registro no responde | sin corrida nueva (o la última queda fallida) |
| 6 | corrida reemplazada: alguien la liberó o la dio por interrumpida | corrida gris «reemplazada» |

## Síntoma → causa → comando

| Síntoma, código y estado | Causa | Comando |
| --- | --- | --- |
| 0 · aviso `reajuste_no_disponible` (solo con un catálogo con reajuste, `cf01_rj`) | el reentrenamiento del mes no terminó dentro de su plazo, falló o no se intentó; el motivo está en el aviso, en el reporte y en `E/modelos_reajuste/<mes>/reajuste.json` | nada: el mes está completado y la salida es la de la recomendada; esa alternativa no tiene puntajes ese mes y no se rehace. Si el motivo es «faltan las variables guardadas» (carpeta restaurada, o un archivo de `E/features/` borrado): `python -m pipeline_competencia02.reajuste variables --ejecucion E` antes del mes siguiente. **Sin tope de meses (`cf01_m25_t10_rj`) el mes que falta está en la ventana de todos los meses siguientes**: hasta correr ese comando, el reajuste queda no disponible (y la salida es la de la sustituta) en cada mes; la corrida no lo rehace sola porque no entra en el tiempo. Si es «hay otro entrenamiento … todavía en curso»: el intento anterior murió y su hijo corta solo antes de un minuto; no hace falta nada |
| el mes con `cf01_rj` tarda más de 900 s, o la máquina es más lenta que la VM (notebook) | el plazo del reajuste está calculado con los tiempos de la VM (`min(plazo_s, 900 − etapas siguientes − 120)`, medido en la carpeta desde el segundo mes) | correr con `DMEYF_REAJUSTE_PLAZO_S=0`: el reajuste no se intenta y el mes tarda lo que con `cf01`; es la única forma de garantizar el límite fuera de la VM |
| 0 · `salida_de` «sustituta» (catálogo con el reajuste recomendado, `cf01_m25_t10_rj`) | el reentrenamiento del mes no estuvo disponible (mismo motivo que el aviso `reajuste_no_disponible`) | nada: el mes está completado y la salida es la del binario estático (la sustituta), con el motivo en el reporte; no se rehace. En una notebook es lo esperado (memoria y plazo); para que no dependa de la máquina, `DMEYF_REAJUSTE_PLAZO_S=0` |
| 4 · «es parte de la historia inicial» | se pidió un mes que la carpeta ya tiene como historia | pedir el mes siguiente al último de `historia/` |
| 4 · «meses previos procesados sin estado completado» | un mes anterior quedó publicado pero sin completar (murió después de publicar, o falló una etapa posterior) | reintentar ese mes: `python -m pipeline_competencia02.mensual --ejecucion E --mes <ese mes>`; se recupera sin recalcular |
| 4 · «completado por la ejecución …» o «completado por la corrida … (según la base)» | el mes ya está procesado | nada: cada archivo se procesa una sola vez |
| 4 · «el esquema X tiene las migraciones …; el código espera …» | el esquema no tiene las migraciones de este código (nuevo, o el código es más nuevo que el esquema) | en la VM: `python -m pipeline_competencia02.registro migrar --entorno X`; **nunca en `produccion` con la versión de la clase** (§ Versión de la clase) |
| `migrar` · «permission denied for database dmeyf» | la cuenta de la VM no crea esquemas: el entorno no existe | la administradora, desde su notebook: `python -m pipeline_competencia02.acceso entorno X`; después `migrar` en la VM |
| 4 · «ya tiene una corrida en curso con señales recientes» | otra corrida del mismo mes está viva (otra terminal u otra VM) | esperar; si está colgada: `python -m pipeline_competencia02.registro estado --entorno X` y, con motivo, `… registro liberar --entorno X --mes M --motivo "…"`; después reintentar |
| 4 · «no son del mismo entorno» | la carpeta y el esquema no corresponden (otra carpeta, otra base, o falta restaurar una) | revisar `entorno.json`; si es una VM nueva, restaurar (abajo) |
| 4 · «no coinciden con el sha256 registrado» | un archivo publicado de la carpeta se alteró | restaurar la carpeta desde el bucket (abajo) |
| 2 · etapa `recepcion`: «no existe input/…» o «ya existe con otro contenido» | falta el archivo, o ya había otro con ese nombre | copiar el archivo correcto y reintentar con `--copiar-desde` |
| 2 · etapa `validacion` con regla (`columnas_faltantes`, `columnas_adicionales`, `orden_de_columnas_distinto`, `entrada_vacia`, `claves_duplicadas`, `mes_distinto_del_pedido`, `valores_no_tipables`, `claves_nulas`) | el archivo no es el esperado; el mensaje nombra columnas, filas o mes | pedir el archivo correcto y reintentar el mes (no se publicó nada) |
| 2 · `mes_fuera_de_secuencia` | la historia no termina en el mes anterior | procesar antes el mes que falta, o restaurar la carpeta |
| 2 · etapa `inferencia`: «sha256 distinto del catálogo» o «el catálogo de la ejecución cambió» | un modelo o el manifiesto de la carpeta cambió | `python -m pipeline_competencia02.catalogo bajar --catalogo <nombre> --destino <ruta>` y preparar una carpeta nueva |
| 2 · etapa `verificar_features`: «no coinciden con las del entrenamiento» | variables con otro nombre, orden o tipo que el catálogo | revisar el catálogo de la carpeta; no seguir con otro catálogo sin repetir el ensayo |
| 2 · etapa posterior a publicar (`respaldo_datos`, `agregados_y_reporte`, `respaldo`) | bucket o base con problemas después de publicar | reintentar el mes: retoma desde esa etapa, sin volver a puntuar; la salida no cambia |
| 5 · «Base del registro inalcanzable» | Cloud SQL o la red no responden | `python -m pipeline_competencia02.registro ping`; si sigue, plan B (abajo) |
| 5 en medio de la corrida | la base se cortó durante la corrida | si fue antes de publicar, reintentar el mes entero; si fue después, reintentar y se reconcilia con los sha256 |
| 6 | la corrida dejó de ser la vigente (liberada, o sin latido por más de 120 s) | ver `registro estado`; reintentar el mes |
| la corrida no avanza (latido al día, etapa quieta) | proceso colgado | `registro liberar --entorno X --mes M --motivo "colgada en <etapa>"` y reintentar |
| el tablero dice «actualizando cada 2 s» | el canal de eventos se cortó | nada: la página sigue con consultas y vuelve sola al empuje |
| el tablero no abre | Cloud Run o la base caídos | la corrida no se entera; `registro estado` muestra lo mismo |
| el tablero se rompió después de un merge (la prueba de humo pasó, pero algo no anda) | la revisión nueva | volver a la anterior: `gcloud run revisions list --service dmeyf-tablero --region northamerica-northeast2` y `gcloud run services update-traffic dmeyf-tablero --region northamerica-northeast2 --to-revisions=<anterior>=100`; el próximo despliegue de `main` la reemplaza |
| el workflow del tablero quedó en rojo en la prueba de humo | la candidata (sin tráfico) | el enlace sigue en la revisión anterior: no hay que hacer nada para el público. Arreglar en un PR; el próximo despliegue la reemplaza. Si se quiere borrar ya: Cloud Run no deja borrar la última revisión creada, así que primero otra sin tráfico con la imagen de la que sirve (`gcloud run revisions describe <la que sirve> --format='value(spec.containers[0].image)'` y `gcloud run deploy dmeyf-tablero --image=<esa> --no-traffic`), después `gcloud run revisions delete <la rota>`. No correr `update-traffic --to-latest` a mano mientras la rota sea la última |
| el tablero dice «reporte no disponible» en un entorno | no hay `<esquema>/index.html` en el bucket (sin `--reporte-publico`) o el bucket no respondió | la vista dice el motivo; Corridas y Avisos siguen en vivo |
| aviso `mes_degradado` | más variables rotas que el límite (calidad) | nada en el momento: la corrida sigue con la misma estrategia; anotarlo para el reporte |

## Plan B: base local en la VM

Si Cloud SQL no responde el día de la clase:

```bash
docker compose up -d                                         # Postgres 17 local en la VM
export DMEYF_PG_URL=postgresql://dmeyf:dmeyf@localhost:5433/dmeyf
python -m pipeline_competencia02.respaldo restaurar --bucket gs://agustinarazanov_buckito2026 --nombre <carpeta> --destino E
python -m pipeline_competencia02.mensual --ejecucion E --mes M --copiar-desde <archivo>
python -m pipeline_competencia02.tablero --puerto 8080 --reportes gs://dmeyf-reporte-proj-uba-261012163242176   # tablero local (gcloud compute ssh … -- -L 8080:localhost:8080)
```

Mientras dura, el tablero público queda atrasado. Al volver Cloud SQL, la vuelta: la etapa `respaldo` de la corrida
local ya subió la carpeta y la exportación de la base local al bucket; se cargan en Cloud SQL reemplazando lo que había
(la exportación local es la más nueva e incluye todo lo anterior) y recién entonces se sigue con el mes siguiente:

```bash
unset DMEYF_PG_URL
python -m pipeline_competencia02.respaldo restaurar --bucket gs://agustinarazanov_buckito2026 --nombre <carpeta> \
    --destino <carpeta nueva> --esquema <esquema> --reemplazar          # termina con «carpeta y base coinciden»
python -m pipeline_competencia02.mensual --ejecucion <carpeta nueva> --mes <siguiente> --copiar-desde <archivo>
```

El ida y vuelta completo está ensayado en `scripts/ensayo_plan_b.sh` (tarea 5.10): las salidas son idénticas a las de
los mismos meses procesados solo contra Cloud SQL.

## Restaurar en una VM nueva

```bash
bash scripts/vm.sh crear dmeyf-vm-2
bash scripts/vm.sh entrar dmeyf-vm-2
python -m pipeline_competencia02.respaldo restaurar --bucket gs://agustinarazanov_buckito2026 --nombre <carpeta> \
    --destino /srv/datos/pipeline_competencia02/entornos/<carpeta>
```

Termina con «carpeta y base coinciden» (código 0) o dice qué no coincide (código 1).

## Versión de la clase

La etiqueta `clase-cf01-m25-v6` (6-dic, `main` después del PR del cambio `clase-con-cf01-m25`) es la versión de la
clase, con el catálogo `cf01_m25`; la `clase-cf01-v5` (2-dic, `cf01`) se borró al etiquetarla. **Por qué:** `cf01_m25`
le ganó a `cf01` por +36,34 M en los cuatro pliegues de validación de 2019 (201906–201909; `PLAN_PRUEBAS.md` § 36 y
§ 40) y es el predeterminado desde el 6-dic (`activar-cf01-m25`); Agustina decidió llevarlo a la clase (tarea 4.3 de
ese cambio). La etiqueta va sobre `main` y no sobre la `v5` más un arreglo porque el código de la `v5` no puede correr
`cf01_m25` (la inferencia pedía `arboles` en cada modelo; decisión 8 de `activar-cf01-m25`) y `main` es lo que corrió
el ensayo 202001–202006 de ese cambio. Trae también lo mergeado desde la `v5` (reajuste, n estrategias, sin techo
propio, bloques de variables, pesos por clase), que solo actúa si el catálogo lo pide; `cf01_m25` no lo pide. Las
migraciones son las mismas (0001–0005), pero `produccion` **se rehízo** igual: una carpeta no cambia de catálogo y un
mes completado no se reprocesa (procedimiento de abajo, pasos 2 a 4; lo hecho, con fechas, en «Rehecho de `produccion`
con la `v6`»). Fuera de eso, `produccion` **no se toca**: ni correr meses de ensayo, ni migrar. `mensual` corre en
`produccion` solo desde un commit con etiqueta y sin cambios sin commitear (`registro_corrida`, tarea 10.8).

**Volver a `cf01`** (si la clase tuviera que correr la versión anterior): etiquetar de nuevo el commit de la `v5`
(`bdd3c0c`) y borrar la `v6`; vaciar `produccion` (paso 3); devolver la carpeta archivada a su lugar (`gcloud storage
rsync --recursive --exclude='^reporte_publico/' gs://agustinarazanov_buckito2026/archivo/produccion-v5
gs://agustinarazanov_buckito2026/entornos/produccion`) y el reporte (`archivo/produccion-v5/reporte_publico/index.html` a
`gs://dmeyf-reporte-…/produccion/index.html`), y cargar la base con `respaldo restaurar --bucket
gs://agustinarazanov_buckito2026 --nombre produccion --destino <carpeta>` (lee `exportaciones/ultima/` de la carpeta; la
exportación hecha antes de vaciar está además en `~/datos/archivo/produccion-v5-2026-12-06/`). `vm_clase.sh` de ese
commit baja `cf01`.

El registro exige exactamente las migraciones del código (`registro.comprobar_version`): con una migración nueva en
`main`, la etiqueta vieja se niega a correr sobre un esquema migrado. **Cada migración nueva obliga a decidir, en su PR,
si entra a la versión de la clase.** Si no entra, `produccion` no la tiene (así pasó con la 0005: se notó al ver vacía
la vista Modelos). Para que entre:

1. mergear y etiquetar la versión siguiente (`clase-cf01-m25-v6`); borrar la etiqueta vieja (`produccion` acepta
   cualquier etiqueta, así que no conviene dejar viejas);
2. exportar `produccion` (`python -m pipeline_competencia02.registro exportar --entorno produccion --destino …`) y copiar
   su respaldo a `gs://agustinarazanov_buckito2026/archivo/`;
3. vaciarlo: el esquema (`DROP SCHEMA produccion CASCADE` como `operador`, `acceso entorno produccion`, `registro
   migrar`), `gs://agustinarazanov_buckito2026/entornos/produccion/` y `gs://dmeyf-reporte-…/produccion/index.html`;
4. rehacerlo en una VM desde la etiqueta (`correr_meses --nueva produccion --desde 202001 --hasta 202006 …`, como en
   la tarea 10.4 del cambio archivado `2026-12-02-esqueleto-del-pipeline`) y comprobar la restauración.

### Rehecho de `produccion` con la `v7` (procedimiento; cambio `todos-los-meses`, tarea 10.1)

La `v7` (`clase-cf01-m25-v7`, una sola, sobre el commit de `main` con `todos-los-meses` y `graficos-de-calidad`) lleva
el catálogo `cf01_m25_t10_rj`: la recomendación es el binario reentrenado en cada corrida (201903…M−2, 8 semillas) y su
sustituta, el binario estático `cf01_m25_t10` (201903–201910). Pasos 1 a 3 como arriba (exportar y archivar
`produccion-v6`, vaciar); después, en una VM nueva desde la etiqueta:

```bash
python entrenamiento/legado/02_convertir_parquet.py
python -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006
python -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25_t10_rj        # los modelos de cf01_m25_t10
python -m pipeline_competencia02.correr_meses --nueva produccion --desde 202001 --hasta 202006 \
    --catalogo cf01_m25_t10_rj --registro produccion --respaldo gs://agustinarazanov_buckito2026 \
    --reporte-publico gs://dmeyf-reporte-proj-uba-261012163242176
```

- **Duración: ≈ 50 min** para los seis meses (el ensayo de TR01 tardó 433 a 592 s por mes; `docs/tiempos.md`), más la
  preparación, que ahora calcula también las variables de 201903–201912.
- **Hace falta la `n2-highmem-8` de 64 GB.** El proceso que reentrena llega a ≈ 11 GB en 202001 y a ≈ 17,5 GB en 202006
  (11,4; 12,3; 13,4; 14,8; 16,1 y 17,5 GB, de 202001 a 202006). **En una máquina de 16 GB el reentrenamiento falla (o
  no entra en el plazo) y la salida de cada mes es la de la sustituta**, con el motivo en el reporte: la corrida se
  completa, pero no es la de la clase. Para que no dependa de la máquina, `DMEYF_REAJUSTE_PLAZO_S=0` (sale siempre la
  sustituta).
- **Comprobar** que los seis meses salen del reentrenamiento: `diagnosticos/<mes>/reporte.json` → `salida_de.origen`
  = `reajuste` (o el tablero, pestaña Negocio, sin la banda «Salida de la sustituta»); después la restauración, como
  en la `v6` (paso 5 de abajo).
- `scripts/vm_clase.sh dmeyf-clase clase-cf01-m25-v7` baja `cf01_m25_t10_rj` y su mes de prueba (202001) tarda ≈ 7 min.

### Rehecho de `produccion` con la `v6`

Cambio `clase-con-cf01-m25`, 6/7-dic (horas en UTC):

1. **Etiqueta.** PR #47 mergeado en `2c1689d`; `clase-cf01-m25-v6` (anotada, creada con `gh api` sobre ese commit; sin
   firma, a diferencia de la `v5`) y `clase-cf01-v5` borrada en GitHub y en la notebook.
2. **Archivo, antes de vaciar (6-dic, ≈ 23:55).** `registro exportar --entorno produccion` a
   `~/datos/archivo/produccion-v5-2026-12-06/` (21 tablas; `corrida` y `publicacion` con 202001–202006, completadas y
   publicadas, de `dmeyf-vm-6` el 2-dic; migraciones 0001–0005). `gs://…/entornos/produccion/` copiada a
   `gs://agustinarazanov_buckito2026/archivo/produccion-v5/` (132 objetos, 1,47 GB; mismos nombres y tamaños que el
   original, con las seis `output/churn_2020xx.csv`) y el reporte público a `…/archivo/produccion-v5/reporte_publico/index.html`.
3. **Vaciado (≈ 23:58), recién después de comprobar el paso 2.** `DROP SCHEMA produccion CASCADE` como `operador`
   (tenía 6 corridas), `acceso entorno produccion`, `registro migrar` (0001–0005), `registro estado` sin meses; carpeta
   del bucket y `gs://dmeyf-reporte-…/produccion/index.html` borrados.
4. **Seis meses (7-dic, 00:00–00:27, VM `dmeyf-produccion-v6`).** Clonada en la etiqueta (`git describe --exact-match
   --tags HEAD` = `clase-cf01-m25-v6`, árbol limpio, 682 pruebas OK); parquet de 2019, `preparar_insumos` 202001–202006,
   `catalogo bajar --catalogo cf01_m25` y `correr_meses --nueva produccion --desde 202001 --hasta 202006 --catalogo
   cf01_m25 --registro produccion --respaldo gs://agustinarazanov_buckito2026 --reporte-publico
   gs://dmeyf-reporte-proj-uba-261012163242176`: los seis meses `OK` con código 0, sin checks fallidos, en 128,1–140,3 s
   de 900 (124,6–136,7 s según el registro). En Cloud SQL, las seis corridas desde `2c1689d` sin cambios sin commitear y
   con la huella del catálogo de `estrategias_cf01_m25.json`; el tablero muestra los seis meses completados. Las
   ganancias de 2020 no se compararon con las de `cf01` (2020 no se usa para elegir).
5. **Restauración (misma VM, contra su Postgres local; Cloud SQL no se escribió).** `respaldo restaurar --bucket
   gs://agustinarazanov_buckito2026 --nombre produccion --destino …/entornos/produccion_restaurada` → «carpeta y base
   coinciden» (código 0), seis meses completados, y las salidas restauradas iguales en sha256 a las de la corrida.
   Después, `produccion` en Cloud SQL seguía con sus seis corridas. VM borrada.

La VM de la clase se arma el 9-dic desde la etiqueta con `bash scripts/vm_clase.sh` (README § 3).

## Comandos de consulta

```bash
python -m pipeline_competencia02.registro estado --entorno X     # cada mes: completado o no, último intento, etapa en curso
python -m pipeline_competencia02.registro ping
python -m pipeline_competencia02.catalogo verificar --catalogo cf01
```
