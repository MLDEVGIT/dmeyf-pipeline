# Tasks

Rama `agustina/cierres-de-la-v7`. Sin VM. Nada se escribe en `produccion`, en Cloud SQL ni en el bucket: solo
lecturas. Las pruebas pasan antes de cada commit (`python -m unittest discover -s pruebas -t .`).

## 1. Resumen de los cierres (tiempo del tablero y Jaccard)

- [ ] 1.1 `scripts/leer_cierres_v7.py` (design, decisión 3): lee de `gs://agustinarazanov_buckito2026/` los registros
  `registro/log_<mes>_*.txt` de `archivo/produccion-v6` y `entornos/produccion` (el principal de cada mes, no el
  `_reajuste`) y los `diagnosticos/<mes>/reporte.json` de `entornos/produccion`, y escribe
  `resultados/cierres_v7.json`: por mes 202001–202006, `agregados_y_reporte` `v6` y `v7` (s), su diferencia, el
  Jaccard con la sustituta de la `v7`, la cifra del § 48 y si coinciden (tolerancia: el redondeo del § 48), y la
  fuente (ruta y sha256) de cada número. Solo lectura. Verificar: prueba en `pruebas/` con textos de registro y
  reportes de ejemplo sin red (un mes sin registro da «sin registro», no cero; un mes con dos registros principales
  es error)
- [ ] 1.2 Correrlo en la notebook y commitear `resultados/cierres_v7.json`. Verificar: doce duraciones y seis Jaccard
  presentes, o los faltantes nombrados en el JSON
- [ ] 1.3 `docs/tiempos.md`: sección del tiempo del tablero con la tabla por mes (`v6`, `v7`, diferencia, lo que
  sobra de 900 s con la pared de la `v7` de `docs/OPERACION.md`) y la salvedad de que también cambió el catálogo
  (cota, no costo aislado). Tarea 3.3 de `openspec/changes/archive/2026-12-07-graficos-de-calidad/tasks.md`: tildada
  con una nota que remite a esta sección. Verificar: las cifras del documento son las del JSON (las comprueba la
  tarea 1.5)
- [ ] 1.4 `docs/PLAN_PRUEBAS.md` § 48, párrafo «Fuente no versionada» del ensayo: se agrega (sin borrar lo escrito)
  la confirmación con `resultados/cierres_v7.json`, o la diferencia como hallazgo si algún valor no coincide (design,
  decisión 2). Verificar: el texto cita el archivo y las seis cifras
- [ ] 1.5 Las cifras de 1.3 y 1.4 las comprueba un script contra el JSON (extender uno de los `scripts/verificar_*`
  existentes o uno nuevo chico) y entra en las pruebas. Verificar: el script pasa y falla si se cambia una cifra del
  documento

## 2. README sobre la muestra chica

- [ ] 2.1 Acceso al bucket (design, decisión 5): con `gcloud` y solo lectura, qué rol del proyecto o del bucket le da
  lectura a cada integrante. El resultado se le dice a Agustina en el chat, **sin escribir correos en el repo**; si a
  alguno le falta, ella decide. Verificar: la respuesta nombra, por integrante, el rol que le da lectura o que no tiene
- [ ] 2.2 Mensaje sin acceso (design, decisión 6): leer qué muestra hoy `catalogo bajar` cuando `gcloud` falla. Si no
  dice qué pedir, agregar el mensaje (falta acceso de lectura al bucket, ver README) sin cambiar nada más, con una
  prueba que simula el fallo de `gcloud` y comprueba que no se escribió ningún modelo. Verificar: la prueba pasa (o la
  nota de por qué no hizo falta)
- [ ] 2.3 README: el acceso que hace falta para `catalogo bajar` y quién lo da, por rol y sin nombres. Verificar:
  lectura del texto contra el resultado de 2.1
- [ ] 2.4 Sobre la muestra (`DMEYF_CONFIG=~/datos/dmeyf-muestra/config.toml`), copiando del README: `catalogo bajar`
  del catálogo activo, `preparar_ejecucion` de una carpeta nueva y los meses del ensayo de la muestra (202001–202003)
  con el reentrenamiento encendido (design, decisión 4). Salidas largas a archivo. Verificar: cada mes completado; de
  cada uno, `salida_de` (origen, motivo, semillas, tiempo) del `reporte.json`; el tiempo de la bajada
- [ ] 2.5 Lo mismo en otra carpeta nueva con `DMEYF_REAJUSTE_PLAZO_S=0`. Verificar: cada mes completado con la salida
  de la sustituta y el motivo «no se intentó» en el reporte; la salida de cada mes, igual en sha256 a la de una
  carpeta con `cf01_m25_t10` si el README lo afirma
- [ ] 2.6 Cada comando que no corrió tal cual: arreglo en el README (o en el código, si es chico y no cambia la salida
  de un mes; si no, se escribe y va a otro cambio). Después, 2.4 y 2.5 otra vez desde carpetas nuevas con el README
  corregido. Tarea 6.6 de `openspec/changes/archive/2026-12-07-todos-los-meses/tasks.md`: tildada con una nota de lo
  hecho y lo corregido. Verificar: las dos corridas del final sin ningún paso fuera del README

## 3. Decisiones de la exploración del 7-dic

- [ ] 3.1 `docs/MEJORAS.md` § Orden planeado, paso 12, con fecha (design, decisión 7): `modelos-mas-baratos` siguiente
  (CONTINUA al 10 % con N fijado por el tiempo; techo esperado ≈ +0,9 M por mes de 8 a 14 semillas; con la regla de
  cinco pliegues tendría ≈ 8 % de potencia, por eso su protocolo escribe antes una regla de «no pierde» justificada
  por el tiempo, como M01); `cf01_m25_b305` postergado y, si se mide, encima de ese; Valdez y Franco descartados con
  sus razones. Verificar: cada cifra citada coincide con el § 48 o el § 26 (las del § 48 ya las comprueba
  `scripts/verificar_tm01_resultados.py`; las nuevas, a mano en la revisión del PR)

## 4. Cierre

- [ ] 4.1 `openspec validate cierres-de-la-v7 --strict` y la suite completa en verde. Verificar: las dos salidas
- [ ] 4.2 Revisión del código y de los documentos antes del PR (`/code-review`), correcciones, PR a `main` con las
  pruebas de GitHub Actions en verde. Verificar: PR mergeado; la etiqueta `clase-cf01-m25-v7` no se mueve (este
  cambio no cambia la salida de ningún mes)

## Workflow follow-up

- Archivar el cambio (`/opsx:archive`) con la delta de `ensayo-y-meses-reservados` sincronizada.
- Borrar el worktree y la rama, local y remota, después del merge.
- Empezar `modelos-mas-baratos` con `/opsx:propose`: su protocolo se commitea antes de cualquier código o VM.
