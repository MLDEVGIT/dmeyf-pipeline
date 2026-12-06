# Tasks

Orden obligatorio: protocolo commiteado → tiempo por semilla y s₀ → ruido y efecto detectable → diferencias (A01) →
veredicto de 2019 commiteado → implementación revisada → VM (equivalencia, tiempo, ensayo). Las tareas marcadas
**[VM]** corren sobre datos reales en una `n2-highmem-8`: las lanza quien orquesta, nunca antes de la revisión del
código que usan. Las pruebas (`python -m unittest discover -s pruebas -t .`) pasan antes de cada commit.

## 1. Protocolo, antes de medir

- [x] 1.1 Con `regla-de-mejora-con-pliegues` (PR #37) en `main`, copiar «Protocolo A01» de `design.md` a una sección
  nueva de `docs/PLAN_PRUEBAS.md` («A01 — reajuste mensual contra estático (protocolo, escrito antes de calcular)», la
  siguiente libre) y agregar en `docs/MEJORAS.md`, Sección 2, la fila de A01 con todo «por medir». Verificación: el
  commit de esta tarea es anterior a cualquier commit de `experimentos/a01_reajuste.py` (`git log --oneline`).

## 2. Tiempo por semilla y cantidad de semillas (sin ninguna ganancia)

- [x] 2.1 Leer el tiempo por modelo de la etapa 1 de R01 (manifiestos o logs de `pliegues/<d>/cf01/` en el bucket) y
  escribir en `docs/tiempos.md` la tabla de segundos por semilla con 2, 3, 4 y 5 meses y lo fijo de la fábrica
  (lectura y Dataset). Calcular s₀ con la fórmula de la decisión 3 y escribirlo en el protocolo de `PLAN_PRUEBAS.md`.
  Si esos tiempos no quedaron guardados, se miden con la fábrica (`--meses 201903 … 201907`, 3 semillas) **[VM]**.
  Verificación: `docs/tiempos.md` y el protocolo traen t₅, f y s₀, con el archivo del bucket del que salió cada número.
- [x] 2.2 Decidir la viabilidad: si s₀ ≥ 5 se sigue; si no, el cambio se detiene acá y se anota en `docs/MEJORAS.md`
  por qué (sin tocar la receta: nada de muestreo sin otra decisión). Verificación: la decisión está escrita y
  commiteada antes de la tarea 3.6.

Nota de 1.1–2.2 (4-dic): el protocolo es el § 37 de `PLAN_PRUEBAS.md`; la tabla de tiempos y s₀ = 7 están en
`docs/tiempos.md` con los segundos por semilla del § 36. Quedan provisorios: lo fijo (`carga_s` de la fábrica, que
imprime `scripts/a01_vm.sh`) y todo lo que mide la tarea 8.2.

## 3. Medición A01 en 2019

- [x] 3.1 En `evaluacion/pliegues.py`, el candado de un par: `comprobar_par(train, d)` acepta solo un train
  201903…t con t + 2 ≤ d y d ∈ {201907, 201908, 201909}, y falla antes de leer la clase. Pruebas: los seis pares y la
  diagonal pasan; train con d−1, d = 201906, d = 201910 y manifiesto sin meses fallan.
- [x] 3.2 `experimentos/a01_reajuste.py`: puntúa las nueve celdas (t, d) con las 80 semillas de cada F_t, comprueba el
  sha256 de cada modelo, y calcula σ₁, ee, E, R_s, D, V, C, S, la réplica con las semillas del catálogo y los dos
  veredictos, para s₀ y la grilla {3, 5, 7, 10, 15, 20}; modo `--solo-ruido` que no calcula ninguna media; salida en
  `resultados/a01_reajuste.json`, cada número con su ± 2·ee. Pruebas con puntajes sintéticos: un efecto conocido se
  recupera dentro de 2·ee; sin efecto, S queda dentro de ±2·ee; `--solo-ruido` no escribe medias ni diferencias; el
  sorteo es reproducible; medición sin potencia → no declara evidencia.
- [x] 3.3 `scripts/a01_vm.sh` (baja `pliegues/<d>/cf01/`, arma la historia y las clases de 2019 como `r01_vm.sh`,
  acciones `ruido` y `medir`, encabezado «no correr antes de la revisión») y `scripts/verificar_a01.py`, que comprueba
  que la banda, K, los tamaños, la semilla del sorteo, los pares y el efecto plausible del protocolo escrito son los
  del código. Verificación: `python scripts/verificar_a01.py` termina en 0 y entra en las pruebas.
Nota de 3.1–3.3 (4-dic): probado con datos sintéticos (`pruebas/test_a01.py`); nada corrió sobre datos reales. La
salida de `--solo-ruido` es `resultados/a01_reajuste_ruido.json` (aparte de `a01_reajuste.json`, para que el commit
del ruido sea anterior al de las diferencias). Comandos de la VM en el encabezado de `scripts/a01_vm.sh`.

- [x] 3.4 Revisión del código de 3.1–3.3 (`/code-review`) y correcciones. Verificación: los hallazgos están resueltos
  o anotados, y las pruebas pasan.
- [x] 3.5 **[VM]** `scripts/a01_vm.sh ruido`: escribir en `PLAN_PRUEBAS.md` el ee de cada par y de S, y δ₅₀, δ₈₀ y δ₉₀
  en millones, y decir si la medición tiene potencia para 5 M por mes (si no, queda escrito que el resultado será
  descriptivo, o se decide ahí agrandar el pool). Verificación: commit con esos números, anterior al de la tarea 3.6.
- [x] 3.6 **[VM]** `scripts/a01_vm.sh medir`: sección de resultados en `PLAN_PRUEBAS.md` (los seis pares, V, C, S, la
  réplica, los controles, los dos veredictos, las salvedades del protocolo) y la fila de `docs/MEJORAS.md` con
  estimación ± 2·ee y `sumable = no`. Verificación: `resultados/a01_reajuste.json` commiteado; la diagonal reproduce
  la referencia de `r01_pliegues.json`; el commit es anterior a cualquier corrida del ensayo con `cf01_rj`.

Nota de 3.5–3.6 (4-dic): ruido y resultados en `PLAN_PRUEBAS.md` § 37 («Ruido de A01», commiteado antes, y
«Resultados de A01»). S = −2,01 M ± 6,54 M con s₀ = 7: sin evidencia de ganancia; entra como alternativa (falta el
tiempo, 8.2); sin evidencia para recomendada. `scripts/verificar_a01.py`: 0 faltan.

## 4. Receta en el catálogo

- [x] 4.1 `catalogo.py`: estrategia `tipo: "reajuste"` con `receta` y corte heredado; `validar` rechaza la receta
  incompleta (nombra el campo) y el reajuste como recomendada; comando que arma `cf01_rj` desde `cf01` con s₀ y el
  plazo provisorio. Pruebas: `cf01_rj` valida; las estrategias estáticas tienen los archivos, huellas y cortes de
  `cf01`; los catálogos versionados siguen validando.
- [x] 4.2 `docs/fabrica.md`: qué es la receta, de dónde sale cada campo y por qué no hay muestreo. Verificación: cada
  campo de `cf01_rj` tiene su fuente escrita.

## 5. Variables y etiqueta de la ventana

- [x] 5.1 La etapa `features` deja las variables del mes en `features/<mes>.parquet` de la carpeta, y
  `preparar_ejecucion` calcula las de los seis meses anteriores al primero por el camino de la fábrica. Pruebas con la
  muestra chica: las guardadas son iguales, valor por valor, a las recalculadas con historia posterior; una carpeta
  preparada con primer mes 202001 tiene 201907–201912.
- [x] 5.2 Etiqueta binaria desde la presencia en la historia (positivo = ausente en t+2). Pruebas: coincide con el
  target versión 2 en un mes de 2019 de la muestra; el cliente que vuelve en t+2 es negativo; un mes sin t+2 falla.

## 6. Etapa de reajuste

- [x] 6.1 `pipeline_competencia02/reajuste.py`: `ventana(M, receta)`, el candado (decisión 5), y el entrenamiento con
  la misma función de Dataset y parámetros que la fábrica; escribe modelos y `reajuste.json` solo al terminar todas las
  semillas. Pruebas: ventanas de 201908, 201909, 202001 y 202003; un mes posterior a M−2 falla antes de entrenar; dos
  corridas dan los mismos sha256; la fábrica sigue fabricando `cf01` con las huellas de siempre y sigue rechazando 2020.
- [x] 6.2 `etapas/reajuste.py` entre `verificar_features` e `inferencia`: proceso hijo con plazo, resultado guardado,
  incidente `reajuste_no_disponible` (política versión 9). Pruebas: plazo 0 → no se intenta y la corrida se completa;
  plazo que vence a mitad → no disponible y sin modelos a medias; hijo que falla → no disponible con el motivo; falta
  un mes de variables → el motivo lo nombra; un reintento no vuelve a entrenar.
- [x] 6.3 Inferencia, estrategias, escritura, estado del mes, agregados, retrospectiva, reporte y tablero con una
  estrategia de reajuste, disponible o no (decisión 10). Pruebas: con `cf01_rj` en la muestra chica la salida es
  idéntica byte a byte a la de `cf01`, con el reajuste disponible y con plazo 0; el reporte guardado muestra «no
  disponible» con el motivo, y la ventana, las semillas y el tiempo cuando lo estuvo (abrirlo en el navegador).
- [x] 6.4 Documentación: `README.md` (qué es el reajuste, `DMEYF_REAJUSTE_PLAZO_S`, qué pasa en una notebook),
  `docs/INTEGRACION.md` (la etapa y el plazo) y el mapa de `CLAUDE.md`. Verificación: los comandos escritos corren
  tal cual sobre la muestra chica.
  - Hecho: `README.md` (§ 4 y § 5 «Reajuste mensual»), `docs/INTEGRACION.md` § Reajuste mensual, `docs/OPERACION.md`
    (fila del aviso) y `docs/fabrica.md` § Receta de reajuste.
  - Falta: el mapa de `CLAUDE.md` (lo edita Agustina: `reajuste.py`, `etapas/reajuste.py`, `cf01_rj`) y correr los
    comandos del README sobre la muestra chica (acá solo corrieron con datos sintéticos).
  - Marcada el 6-dic al archivar: `cf01_rj` está en el mapa de `CLAUDE.md`, y los comandos del README («Reajuste mensual») corrieron tal cual sobre la muestra chica (sin `--registro`, que necesita Postgres): `catalogo bajar --catalogo cf01_rj`, `preparar_ejecucion --catalogo cf01_rj`, 202001 completado con el reajuste disponible (7 semillas, 69,6 s) y 202002 con `DMEYF_REAJUSTE_PLAZO_S=0` completado con la estrategia «no disponible» y su motivo.

Nota de los grupos 5 y 6: las pruebas son con datos sintéticos (`pruebas/sinteticos_reajuste.py`, design I10). La
prueba con la muestra chica (`pruebas.test_reajuste.TestMuestraConReajuste`) está escrita y no corrió.

## 7. Revisión antes de la VM

- [x] 7.1 Revisión del código de los grupos 4 a 6 (`/code-review`), correcciones, rama pusheada y PR abierto.
  Verificación: pruebas en verde en GitHub Actions; ninguna tarea del grupo 8 se lanzó antes.

## 8. VM: equivalencia, tiempo y ensayo

Antes de 8.1, en la VM (notas de la revisión de los grupos 4 a 6):
- Correr primero `preparar_ejecucion --catalogo cf01_rj` anotando el tiempo y el **pico de memoria** de
  `guardar_variables` (materializa la historia tratada con `memory_limit = 4GB`), y el pico de memoria del proceso
  hijo del reajuste en el primer mes (X de cinco meses más el Dataset). Van a `docs/tiempos.md`.
- Volver a correr `scripts/matriz_de_fallas.py` y regenerar `resultados/p01_matriz_de_fallas_muestra.json`: la lista
  de etapas tiene una más (`reajuste`) y el archivo versionado es anterior. No se pudo rehacer sin datos.

Preparado y sin correr (4-dic): `scripts/reajuste_vm.sh` hace el grupo 8 en una sola VM nueva, una acción por vez:
`equivalencia` (8.1, con `scripts/equivalencia_reajuste.py`), `tiempo` (8.2: `scripts/medir_pico.py` alrededor de
`preparar_ejecucion` y de `control_de_tiempo.py` en 202001 y 202006; el pico de memoria del hijo queda en
`reajuste.json` y en el reporte del mes) y `ensayo` (8.3: la secuencia con `cf01_rj` y con `cf01`, y el sha256 de las
seis salidas). Los resultados van a `gs://<bucket>/reajuste/`. Comandos en el encabezado del script.

- [x] 8.1 **[VM]** Equivalencia con el pliegue: reajustar 201909 con la historia de 2019 y comparar con las primeras
  s₀ semillas de `pliegues/201909/cf01/`. Verificación: mismos sha256, o la diferencia máxima de puntaje escrita en
  `docs/INTEGRACION.md`.
- [x] 8.2 **[VM]** `scripts/control_de_tiempo.py --catalogo cf01_rj --limite 900` en 202001 y 202006: tiempo de la
  etapa, del mes y `sobra_s` en `docs/tiempos.md`; fijar `plazo_s` definitivo (900 − T_después − 120) en `cf01_rj`. Si
  el tiempo obliga a bajar s₀, la lectura principal de A01 pasa a la fila de ese s y se anota. Verificación: el mes
  más largo tarda menos de 900 s con el reajuste disponible.
- [x] 8.3 **[VM]** Ensayo 202001–202006 con `cf01_rj` en un entorno de ensayo. Verificación: seis corridas
  completadas; las seis salidas tienen el sha256 de las de `cf01`; el reajuste estuvo disponible los seis meses (o
  queda escrito cuál no y por qué); el reporte muestra las tres estrategias.
Resultado del grupo 8 (4-dic, `dmeyf-vm-rj`, rama en a13622f; `resultados/reajuste_*.json`, `docs/tiempos.md`):
8.1 los siete modelos del reajuste de 201909 tienen el sha256 de los del pliegue; 8.2 el mes tarda 564,2 s (202001) y
608,4 s (202006) con el reajuste disponible, 7 semillas se sostienen en el borde de la regla del 75 % y el plazo
queda en 680 s (el catálogo no se regeneró: es el que se midió); 8.3 seis meses completados, seis salidas idénticas a
las de `cf01`, reajuste disponible los seis, mes más largo 609,5 s. Quedó sin hacer: rehacer la matriz de fallas con
la muestra, y la medición de 3.4/7.1 quedó registrada en el PR #39 (revisión y enmiendas, design I11–I14).

8.4 queda abierta **para el equipo**: si `cf01_rj` pasa a ser el catálogo de la clase. Los documentos ya están
cerrados (fila de A01 en `docs/MEJORAS.md` con el tiempo y el veredicto, y el resumen «Para el equipo» debajo): 2019
no muestra ganancia (A01), en la VM entra en el tiempo, y la salida de la recomendada no se toca. La promoción a
recomendada es otro cambio.

- [x] 8.4 Cerrar los documentos: fila de `docs/MEJORAS.md` con el tiempo medido y el veredicto de alternativa; en
  `docs/TAREAS.md` o `MEJORAS.md`, la pregunta al equipo de si `cf01_rj` pasa a ser el catálogo de la clase, y que la
  promoción a recomendada es otro cambio. Verificación: `openspec validate reajuste-mensual --strict` pasa.
  - Marcada el 6-dic al archivar: `docs/MEJORAS.md` tiene la fila de A01 con el tiempo medido y el veredicto de alternativa, y la pregunta al equipo de si `cf01_rj` va a la clase (sin decidir; la clase va con `cf01_m25`, cambio `clase-con-cf01-m25`).

## Workflow follow-up

- Mergear el PR a `main` cuando esté revisado y archivar el cambio (`/opsx:archive`).
- Borrar el worktree y la rama, local y remota, después del merge; borrar las VMs que se hayan creado.
