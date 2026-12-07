# Tasks

Rama `agustina/modelo-de-respaldo`, PR a `main`. Solo 2019 (pliegues 201906–201909); 201910 bloqueado; 2020 solo para
medir el tiempo y ensayar, nunca para elegir. Paso 7 de `docs/MEJORAS.md` § Orden planeado. Orden obligatorio:
**protocolo commiteado → código revisado → VM**. Los grupos 1 a 4 se hacen sin VM, con datos sintéticos y la muestra
chica; no se calcula ninguna ganancia de un brazo antes del grupo 6.

## 1. Protocolo (antes del código que mide)

- [x] 1.1 Escribir `docs/PLAN_PRUEBAS.md` § 43 «S01 — respaldo sin historia (protocolo, escrito antes de calcular)»:
  pregunta, brazos y su lista, qué es igual a `cf01_m25_s2`, meses sanos, escenarios rotos, regla de entrada, elección
  entre brazos, familia, potencia, qué se espera, controles, etapas y limitaciones. Verificar: la sección está en un
  commit anterior al primero que toca `experimentos/` o `entrenamiento/`
- [x] 1.2 `design.md` con la decisión (b) y su porqué; deltas de `calidad-de-datos`, `fabrica-de-modelos`,
  `corrida-mensual`, `reporte-de-seguimiento` y `medicion-de-mejoras`. Verificar: `openspec validate
  modelo-de-respaldo --strict`

## 2. Variables por estrategia

- [x] 2.1 `catalogo.predictores_de` (solo_mes, excluidas, huella) y `catalogo.rotas_hasta`. Verificar:
  `pruebas/test_respaldo.py` (`TestVariablesDeLaEstrategia`): sin el campo da la lista entera; solo_mes da las 152;
  una excluida saca la variable y sus derivadas; clave desconocida, excluida inexistente, otra huella y bloques con
  solo_mes son errores
- [x] 2.2 Brazos `cf01_m25_sh` y `cf01_m25_shr` en `CATALOGOS`, derivados de `cf01_m25_s2` (`derivar --catalogo …`).
  Verificar: `TestBrazosS01`: 152 y 142 variables con su huella, las 10 excluidas son las de 201901–201905, semillas de
  la fila 0b, multiclase igual al de `cf01_m25_s2`, sin sha256 en el binario; los catálogos versionados validan
- [x] 2.3 `entrenamiento/fabrica.py`: un `Dataset` por lista de variables, el modelo con esos nombres y
  `variables_por_estrategia` en el manifiesto. Verificar: `TestFabricaConVariables` con datos sintéticos, y
  `v01_humo` con `cf01_m25_sh` sobre la muestra chica
- [x] 2.4 `etapas/inferencia.py`: verifica los nombres contra la lista de la estrategia y predice con sus columnas.
  Verificar: `TestCorridaConRespaldo`: tres estrategias con un respaldo de menos variables corren sin tocar otra etapa;
  un modelo con otras variables corta la corrida; las pruebas de `n-estrategias` siguen igual

## 3. Respaldo en la corrida y el reporte

- [x] 3.1 `catalogo.derivar_respaldo` y `catalogo.con_respaldo` (la entrada de `cf01_m25_rs`, que se registra en el
  grupo 8);
  `validar`: a lo sumo un respaldo, alternativa y estático. Verificar: `TestCatalogoConRespaldo` (deriva a una carpeta
  temporal: `cf01_m25` sin cambios más el respaldo con el corte de la recomendada; rechaza respaldo recomendado y dos
  respaldos)
- [x] 3.2 `etapas/estrategias.py`: `respaldo` en `reporte.json` (degradado, envíos, coincidencia, salida) y
  `variables` en la estrategia. Verificar: `TestCorridaConRespaldo`: mes degradado y mes sano, la salida es la de la
  recomendada byte a byte
- [x] 3.3 `reporte_html.mes_datos` y `tablero/interfaz.js`: la nota del mes degradado con el respaldo. Verificar:
  `TestCorridaConRespaldo` (datos del reporte) y `node --check`

## 4. Medición S01

- [x] 4.1 `fabrica.vista_features` y `cf01_cortes.datos` con `inyectar`; `r01_pliegues.puntajes` con `inyectar`,
  `clave_datos` y las columnas de la estrategia. Verificar: `TestInyeccion` sobre una historia sintética: la detección
  marca las inyectadas y el tratamiento las reemplaza; sin inyección, lo de siempre; variable o mes inválido, error
- [x] 4.2 `experimentos/s01_respaldo.py` (escenarios, ruido por escenario, regla, decisión y controles). Verificar:
  `TestS01` (patrones de C02, nueve escenarios, mes inyectado d o d − 1 y nunca de train, decisión con números
  sintéticos y de punta a punta con puntajes sintéticos), y la fábrica y el puntaje de los dos brazos con y sin
  inyección sobre la muestra chica (una semilla en el pliegue de 201906; sin mirar ganancias)
- [x] 4.3 `scripts/s01_vm.sh` y `scripts/verificar_s01.py` (constantes del § 43 contra el código). Verificar:
  `bash -n`, `python scripts/verificar_s01.py` sale con 0, y `python -m unittest discover -s pruebas -t .` en verde

Notas de los grupos 2 a 4 (6-dic):
- 2.2 y 4.1: sobre la muestra chica, una semilla de cada brazo en el pliegue de 201906 (`fabrica --muestra
  --primeros 1`) y su puntaje con `r01_pliegues.puntajes`: 152 y 142 variables con su huella; con `n40_d` la detección
  marca 37 rotas en 201906 (las 36 inyectadas que ve y `Visa_Finiciomora`) y con `n20_d-1`, 26 en 201905. No se miró
  ninguna ganancia. La corrida de los cuatro pliegues enteros sobre la muestra se cortó por tiempo (la notebook
  compartida tardaba ≈ 4 s por modelo): el recorrido completo de `s01_respaldo.main` lo prueba
  `TestS01.test_punta_a_punta_con_puntajes_sinteticos`.
- 3.1: `cf01_m25_rs` no se registra en `CATALOGOS` hasta saber qué brazo entra: `con_respaldo(brazo)` arma su entrada
  (así ningún catálogo sin manifiesto queda en el registro, que las pruebas recorren).

## 5. Revisión (antes de cualquier VM)

- [x] 5.1 Pushear la rama, abrir el PR en borrador y pedir revisión del código de los grupos 2 a 4 (`/code-review` y
  un integrante). Verificar: los hallazgos resueltos o respondidos en el PR; GitHub Actions en verde en el commit que
  va a correr la VM

## 6. Brazos y medición en la VM

- [x] 6.1 2 VMs `n2-highmem-8`: `scripts/s01_vm.sh brazos cf01_m25_sh` y `… cf01_m25_shr`. Verificar: 20 binarios por
  brazo y pliegue en `gs://…/r02/pliegues/<mes>/<brazo>/` con manifiesto (meses del pliegue, `variables_por_estrategia`)
  e informe con la huella de filas; logs terminan en «fin»; la VM de `shr` se borra
- [x] 6.2 En la VM de `cf01_m25_sh`: `s01_vm.sh evaluar` y después `s01_vm.sh inyectar`. Verificar:
  `resultados/s01_sanos.json` con `nulo_igual_a_la_etapa_1` y `igual_a_la_medicion_anterior`, y
  `resultados/s01_rotos.json` con los nueve escenarios, los controles cumplidos y la decisión
- [x] 6.3 Borrar las VMs y anotar horarios y gasto en `docs/nube.md`. Verificar: `gcloud compute instances list` no las
  muestra

## 7. Resultados

- [x] 7.1 `docs/PLAN_PRUEBAS.md` § 44 «Resultados de S01» y, en `docs/MEJORAS.md` Sección 3, las filas S01-sanos y
  S01-rotos (sumable = no). Verificar: `python scripts/verificar_s01.py` encuentra las cifras de los dos resúmenes
- [x] 7.2 Anotar el resultado en el paso 7 del Orden planeado y en la propuesta de `estrategias-del-podio` (un modelo
  por profundidad de historia). Verificar: las notas citan el § 44

## 8. Solo si un brazo entra

- [x] 8.1 Registrar `CATALOGOS["cf01_m25_rs"] = con_respaldo("<brazo que entró>")`, derivar y fabricar `cf01_m25_rs` (los
  40 de `cf01_m25` se reanudan; se entrenan 20) y subirlo. Verificar: `catalogo verificar --catalogo cf01_m25_rs` sin
  diferencias; los binarios del respaldo tienen la huella de los del pliegue de 201908 del brazo
- [x] 8.2 `scripts/control_de_tiempo.py --catalogo cf01_m25_rs --mes 202006 --limite 900` en una `n2-highmem-8`.
  Verificar: `sobra_s` en `docs/tiempos.md`
- [x] 8.3 Decidir con el equipo si `cf01_m25_rs` pasa a ser el predeterminado (ensayo 202001–202006 antes) y si va a la
  clase. Verificar: la decisión y su motivo en esta tarea; si ninguno entra, el grupo se marca con esa razón

Notas de los grupos 5 a 8 (7-dic; las VMs las corrió el orquestador):
- 5.1: los dos commits (protocolo primero, código después) pusheados y PR #51 en borrador, revisado antes de las VMs.
- 6.1 y 6.2: VMs `dmeyf-vm-s01-sh` (≈ 20 min) y `dmeyf-vm-s01-shr` (≈ 2 h, con las dos mediciones): GCE no acepta «_»
  en el nombre de una VM, así que los ejemplos de `s01_vm.sh` pasaron a `sh` y `shr`. Las mediciones corrieron en la
  de `shr`, no en la de `sh` como decía el § 43; no cambia nada (mismos datos y modelos del bucket). Controles
  cumplidos (`s01_sanos.json` y `s01_rotos.json`).
- 6.3: VMs borradas; fila del 7-dic en `docs/nube.md` (≈ 2,5 h de VM).
- 7.1: § 44 y filas S01-sanos y S01-rotos de la Sección 3 de `docs/MEJORAS.md`; `scripts/verificar_s01.py` comprueba
  162 cifras contra los dos resúmenes.
- 7.2: nota en el paso 7 del Orden planeado. La propuesta de `estrategias-del-podio` la está reescribiendo otra rama:
  la nota («un modelo sin historia pierde −70,39 M en meses sanos y no salva en meses rotos, § 44») se agrega allá.
- 8.1 a 8.3: **no corresponden**. Ningún brazo entra (§ 44): `cf01_m25_rs` no se registra ni se fabrica, no se mide
  su tiempo y no hay nada que decidir sobre el predeterminado ni la clase.
- **Qué queda en el código** (decidido al cerrar, 7-dic): el campo `variables` por estrategia, el bloque `respaldo`
  del reporte y la nota del tablero, `con_respaldo` y `derivar_respaldo`, y `inyectar` en `vista_features`. Sin el
  campo ningún catálogo cambia (mismas huellas y salidas, probado), están probados, y sirven a
  `estrategias-del-podio` (un modelo por profundidad de historia) y a otra medición de roturas; sacarlos sería borrar
  código probado para volver a escribirlo. Igual que los bloques de V01.

## Workflow follow-up

- PR de `agustina/modelo-de-respaldo` a `main` con las pruebas en verde; archivar el cambio; borrar el worktree y la
  rama (local y remota) tras el merge.
