# Tasks

Rama `agustina/peso-de-baja3`, PR a `main` al cerrar. Las corridas pesadas van en una `n2-highmem-8`
(`bash scripts/vm.sh crear`), que se borra al terminar y se anota en `docs/nube.md`. Solo 2019: desarrollo en 201908 y
201909, 201910 bloqueado, nada de 2020. Paso 4 de `docs/MEJORAS.md` § Orden planeado: referencia `cf01`, w1 = 1.

## 1. Protocolo P03 (antes de fabricar)

- [x] 1.1 Escribir `docs/PLAN_PRUEBAS.md` § 33 «P03 — BAJA+3 como positiva en el binario (protocolo, escrito antes de
  entrenar)» con lo del design, decisión 5: la definición de BAJA+3 y sus meses (201903–201905, por qué no 201906), qué
  es idéntico a `cf01`, los brazos 0,25 y 0,5, la reutilización de `cf01` con sus tres comprobaciones, el corte, la
  regla de mejora con el tope 0,0286, la elección entre dos pesos, lo que se informa sin entrar en la regla y las
  limitaciones. Verificar: la sección está commiteada antes del primer commit que fabrique un brazo

## 2. Etiqueta BAJA+3

- [x] 2.1 Agregar a `evaluacion/target.py` `etiquetar_b3` (numpy, presencia en t+1, t+2 y t+3) y `sql_etiquetas_b3`
  (DuckDB), sin tocar `VERSION`, `REGLA`, `etiquetar` ni `sql_etiquetas`, y `MESES_BAJA3` con su comprobación de
  horizonte en `evaluacion/particiones.py` (design, decisiones 1 y 2). Verificar: pruebas en `pruebas/test_target.py`
  con presencias armadas a mano (se va al tercer mes → BAJA+3; falta en t+1, vuelve en t+2, falta en t+3 → no; BAJA+1
  y BAJA+2 → no), las dos implementaciones coinciden, y pedir 201906 da error que nombra 201909
- [x] 2.2 Escribir `experimentos/tc03_target_b3.py` y la ruta `RUTAS.target_2019_b3` (`DMEYF_TARGET_2019_B3`) en
  `pipeline_competencia02/config.py`: genera la etiqueta de 201903–201905 con las cuatro comprobaciones del design
  (decisión 1) y escribe `resultados/tc03_target_b3.json` (sha256, conteos por mes) solo con `--actualizar-resumen`.
  Verificar: corre sobre la muestra chica en `pruebas/test_tc03.py` (comprobaciones en verde, una que falla a propósito
  no publica nada) y sobre el crudo local, con los conteos por mes anotados en la tarea
  - Hecho (3-dic, crudo local): BAJA+3 = 573 de 125.622 filas en 201903, 656 de 126.116 en 201904 y 585 de 126.763
    en 201905 (0,39, 0,49 y 0,47 por cada BAJA+1 o BAJA+2 del mes); cuatro comprobaciones en verde; sha256
    `f14900f2…0625a` (`resultados/tc03_target_b3.json`). Muestra chica: 20, 28 y 34.
- [x] 2.3 Documentar la etiqueta en `docs/` donde se describe el target (la regla, por qué solo para entrenar, los
  meses y cómo se rehace). Verificar: `grep -rn "BAJA+3" docs/` la encuentra y cada función y ruta que nombra existe

## 3. Fábrica y catálogo con BAJA+3

- [x] 3.1 En `entrenamiento/fabrica.py`: `CLASES` con `"BAJA+3": 3`; lectura de la etiqueta y comprobación de su sha256
  solo si el catálogo declara `baja3`; `clase_r`, `filas_y_pesos` y `subset(filas).construct()` con `set_label` y
  `set_weight` después; errores en `plan` para `baja3` en el multiclase, en un mes fuera de `MESES_BAJA3` o
  incoherente con `pesos_clase`; `baja3` en el manifiesto (design, decisión 4). Verificar: pruebas en
  `pruebas/test_fabrica.py`: `get_label()` y `get_field("weight")` del `Dataset` entrenado son los esperados (BAJA+3
  positivas a w3, 201906 sin BAJA+3); el modelo con w3 = 0,25 difiere del de w3 = 0; con muestreo se conservan todas
  las BAJA+3; sin `baja3` no se lee el archivo y el sha256 es el de antes; los tres errores salen antes de entrenar
- [x] 3.2 Generalizar `derivar`, `score_con_pesos` y `score_corto` en `pipeline_competencia02/catalogo.py` para
  `baja3` y agregar `cf01_b3025` y `cf01_b305` (design, decisión 3). Verificar: `python -m pipeline_competencia02.catalogo
  derivar --catalogo cf01_b3025` los construye con el sha256 de `resultados/tc03_target_b3.json`;
  `catalogo/estrategias_cf01.json` y los de M01, P01, L01 e I01 no cambian (diff vacío); una prueba comprueba que el
  multiclase del brazo tiene los archivos y sha256 de `cf01` y que el `score` nombra BAJA+3, su peso y sus meses
- [x] 3.3 Documentar BAJA+3 en `docs/fabrica.md` (§ Peso por clase: qué declara el catálogo, `set_label` después de
  `construct`, muestreo, qué dice el `score`, los meses). Verificar: cada función y campo que nombra existe

## 4. Significado del puntaje en la corrida

- [x] 4.1 Comprobar que la corrida y el reporte muestran el `score` de un catálogo con BAJA+3 sin cambios de código (si
  hace falta alguno, hacerlo). Verificar: prueba con la muestra chica y un catálogo de prueba con BAJA+3: el
  diagnóstico del mes y el reporte dicen el texto del catálogo, y la corrida no lee `RUTAS.target_2019_b3` (la prueba
  lo apunta a un archivo inexistente)

## 5. Brazos en la VM y evaluación

- [x] 5.1 Generalizar `elegir` de `experimentos/p01_peso_baja1.py` con el orden de preferencia como argumento y
  escribir `experimentos/p03_peso_baja3.py` (design, decisión 6): comprobaciones de `cf01`, corte, ganancia, pareadas,
  transferencia, AUC, tiempo por semilla, la regla de cada peso, 0,5 contra 0,25, la elección y el diagnóstico de los
  que se van al tercer mes en 201908. Verificar: `pruebas/test_p01.py` sigue pasando; `pruebas/test_p03.py` corre el
  script sobre la muestra chica y aplica la elección a casos armados a mano (gana uno, los dos, ninguno)
- [x] 5.2 Escribir `scripts/p03_vm.sh` (cadena desde el crudo con `tc03`, `cf01` del bucket, `derivar` y fábrica de los
  dos brazos con `--subir`, evaluación con `--actualizar`, resultados al bucket), pushear la rama, crear la VM y
  correrlo. Verificar: 20 binarios por brazo en el bucket con su sha256 en el manifiesto, `baja3` en el manifiesto con
  el sha256 de `tc03`, y `resultados/p03_peso_baja3.json` con cada condición de la regla por peso; VM borrada y
  anotada en `docs/nube.md`

## 6. Decisión y registro

- [x] 6.1 Escribir `docs/PLAN_PRUEBAS.md` § 34 «Resultados de P03» y la fila de `docs/MEJORAS.md` (se adopte o no).
  Verificar: `python scripts/verificar_p03.py` comprueba que las cifras de la sección y de la fila coinciden con
  `resultados/p03_peso_baja3.json`
- [x] 6.2 Anotar el resultado en el paso 4 de `docs/MEJORAS.md` § Orden planeado y, si se adopta un peso, en las
  propuestas de `reajuste-mensual` (último mes con BAJA+3 en M−3) y `busqueda-de-hiperparametros` (w3 en el espacio de
  búsqueda) (design, decisión 7). Verificar: las notas existen y citan el § 34
  - Nota en el paso 4 del Orden planeado. Como no se adoptó ningún peso, las notas en `reajuste-mensual` y
    `busqueda-de-hiperparametros` no corresponden; el § 34 deja a w1 y w3 juntos como candidatos para la búsqueda.
- [x] 6.3 Si se adopta un peso, decidir con el equipo si entra a la versión de la clase (repetir cortes, tiempo y
  ensayo, volver a congelar). Verificar: la decisión y su motivo quedan en esta tarea; si no se adoptó, la tarea se
  marca con esa razón
  - No se adoptó ningún peso (`docs/PLAN_PRUEBAS.md` § 34: 0,25 y 0,5 ganan en 201908 y pierden en 201909, sin 15 de
    20 semillas a favor en 201909): no hay nada que llevar a la versión de la clase y `cf01` sigue congelado.

## Workflow follow-up

- PR de `agustina/peso-de-baja3` a `main` con las pruebas en verde; archivar el cambio después; borrar el worktree y la
  rama (local y remota) tras el merge.
