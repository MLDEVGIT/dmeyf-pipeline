# Tasks

## 1. Referencia y catálogo

- [x] 1.1 Con el código de `main` sin tocar, capturar en `pruebas/referencia_dos_estrategias.json` lo que el reporte
  deriva de las ejecuciones sintéticas de dos estrategias (`pruebas/referencia_dos_estrategias.py`: `datos()`,
  `filas_del_mes`, `fila_reporte`); verificar que dos capturas seguidas son idénticas.
- [x] 1.2 `catalogo.validar` (design, decisión 2) y sus llamadas desde `construir`, `preparar_ejecucion.copiar_catalogo`
  y `etapas/inferencia.cargar_estrategias`; pruebas de cada rechazo y de que todos los `catalogo/estrategias*.json`
  validan sin cambios.

## 2. La corrida

- [x] 2.1 `comun.por_clave` (decisión 3).
- [x] 2.2 `etapas/estrategias.py`: coincidencia de la recomendada contra la primera alternativa como hoy y
  `coincidencias_extra` contra las demás (decisión 4); docstrings de `inferencia`, `escritura` y `mensual` sin «dos».
- [x] 2.3 `estado_mes.fila_reporte`, `agregados.filas_del_mes`, `retrospectiva` y `correr_meses.comprobar` por clave
  (decisiones 3, 4 y 7).

## 3. El reporte y el tablero

- [x] 3.1 `reporte_html.py`: `estr` por clave, estrategias extra en `catalogo.estrategias`, etapas `inf_<id>`, deriva
  de todas (decisión 5).
- [x] 3.2 `tablero/logica.js` y `tablero/interfaz.js` (decisión 6).

## 4. Pruebas

- [x] 4.1 Prueba de dos estrategias como antes: la captura actual es idéntica a `pruebas/referencia_dos_estrategias.json`;
  con la muestra chica, `test_punta_a_punta` (sha256 de la línea de base) y `test_etapas_solas` siguen pasando.
- [x] 4.2 Prueba de tres estrategias con modelos sintéticos: las etapas reales de inferencia, estrategias y escritura
  corren sin cambios; la salida es la de la recomendada; `decisiones` tiene las tres; el reporte, las filas del
  registro y el reporte acumulado las tienen.
- [x] 4.3 Tablero dibujado (Chrome) con tres estrategias: filtro con las tres, Negocio y Modelo las listan, Operación
  con las tres inferencias; con dos, las vistas de siempre (las pruebas existentes).
- [x] 4.4 Con la muestra chica: un mes con un catálogo de tres (el tc01 de la muestra más una alternativa) por el
  comando real; la salida es idéntica a la de la línea de base de dos.
- [x] 4.5 Suite completa y la de la muestra chica pasan.

## 5. Propuestas y cierre

- [x] 5.1 `modelo-de-respaldo`, `reajuste-mensual` y `estrategias-del-podio`: solo las líneas que dicen quién hace el
  cambio a N estrategias pasan a nombrar `n-estrategias`.
- [x] 5.2 Commit, `but pull`, suite de nuevo, PR a `main` (mergear redespliega el tablero en vivo).
