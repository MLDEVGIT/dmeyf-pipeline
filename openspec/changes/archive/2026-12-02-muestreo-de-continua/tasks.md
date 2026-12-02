# Tasks

Rama `agustina/muestreo-de-continua`, PR a `main` al cerrar. Las corridas pesadas (fábrica de los brazos, medición de
tiempo) van en una `n2-highmem-8` (`bash scripts/vm.sh crear`), que se borra al terminar y se anota en
`docs/nube.md`. Solo 2019: desarrollo en 201908 y 201909, 201910 bloqueado, nada de 2020.

## 1. Protocolo M01 (antes de fabricar)

- [x] 1.1 Escribir `docs/PLAN_PRUEBAS.md` § 25 «M01 — muestreo de CONTINUA (protocolo, escrito antes de entrenar)»
  con lo del design, decisión 5: qué es idéntico al vigente, los brazos (f = 0,5 y 0,25), δ_m por estrategia y mes
  calculado de `resultados/cf01_cortes.json` (τ · ganancia máxima suavizada), el corte de cada brazo por el
  procedimiento de `cf01`, la medición de tiempo, la regla de tres condiciones, la reutilización de f = 1 con sus tres
  comprobaciones y f = 0,1 como exploratorio. Verificar: la sección tiene los cuatro δ en millones y está commiteada
  antes del primer commit que fabrique un brazo

## 2. Fábrica con muestreo

- [x] 2.1 Agregar a `entrenamiento/fabrica.py` la regla de la muestra (design, decisión 2) como una función que, con la
  clase, la fracción y la semilla, devuelve las filas y los pesos; y usarla en `entrenar` con `Dataset.subset` del
  `Dataset` completo cuando la estrategia declara `muestreo_continua`, y el camino actual cuando no. Verificar:
  pruebas en `pruebas/test_fabrica.py`: conserva todas las BAJA+1 y BAJA+2; elige `round(f · n)` CONTINUA; la suma de
  pesos de CONTINUA difiere de `n_continua` en menos de 1/f; misma semilla da las mismas filas y semillas distintas,
  otras; f = 1 o sin campo no llama a `subset`
- [x] 2.2 Comprobar con la muestra chica (`DMEYF_CONFIG=<muestra>/config.toml`, `--muestra`) que un modelo con
  muestreo se entrena sobre el subconjunto con los bins del completo y sus pesos, y que un catálogo sin el campo da los
  mismos sha256 que antes del cambio. Verificar: prueba en `pruebas/test_fabrica.py` (filas y suma de pesos del
  `Dataset` entrenado; sha256 igual al de la rama `main` para un modelo sin muestreo)
  - 2-dic, tras la primera corrida de la VM: la prueba leía `Dataset.get_weight()` (el atributo de Python) y no el peso
    que usó LightGBM. `set_weight` antes de `construct()` en un subset se descarta (LightGBM 4.7), así que los brazos se
    entrenaron sin el 1/f. Arreglado (peso después de `construct`); las pruebas leen ahora `get_field("weight")` tras
    entrenar y comprueban que el peso cambia el modelo (fallan con el código anterior)
- [x] 2.3 Llevar `muestreo_continua` al manifiesto (`manifiesto` en `fabrica.py` y la construcción en
  `pipeline_competencia02/catalogo.py`) y agregar los catálogos `cf01_m50` y `cf01_m25`: los de `cf01` con el campo y
  su propia carpeta de modelos; versionar sus manifiestos en `catalogo/`. Verificar: `python -m
  pipeline_competencia02.catalogo` los construye, `estrategias_cf01.json` no cambia (diff vacío) y la corrida mensual
  no lee el campo (prueba: una corrida de la muestra con un catálogo con el campo da la misma salida que sin él)
- [x] 2.4 Documentar el muestreo en `docs/fabrica.md` (qué declara el catálogo, la regla de la muestra, por qué
  `subset`, la limitación de `min_data_in_leaf`). Verificar: cada función y campo que nombra existe

## 3. Brazos en la VM

- [x] 3.1 Comprobar que `cf01` sirve como brazo f = 1 sin reentrenar: filas, clases y clientes de 201908 y 201909
  iguales, sus predicciones reproducen envíos, ganancia y AUC de `resultados/cf01_cortes.json`, y los sha256 son los
  del manifiesto. Verificar: las tres comprobaciones en `resultados/m01_muestreo.json` (si alguna falla, se reentrena
  `cf01` y queda escrito)
- [x] 3.2 Fabricar `cf01_m50` y `cf01_m25` en la VM (`python -m entrenamiento.fabrica --catalogo <nombre> --hilos 8
  --subir`) y medir, en la misma sesión y sin otro proceso, f = 1 con 3 semillas por objetivo. Verificar: 40 modelos
  por brazo en el bucket con su sha256 en el manifiesto, y las medianas por objetivo de los tres f en
  `resultados/m01_muestreo.json`
  - Primera corrida (2-dic) sin el peso 1/f (ver 2.2): queda en `resultados/m01_muestreo_sin_peso.json`; se rehace
    con `scripts/m01_vm_rehacer.sh`
  - Segunda corrida (2-dic, con el peso): 40 + 40 modelos en el bucket, sha256 en los manifiestos, medianas en
    `resultados/m01_muestreo.json` (PLAN_PRUEBAS § 26)

## 4. Evaluación y decisión

- [x] 4.1 Escribir `experimentos/m01_muestreo.py`: para cada brazo, el corte con el procedimiento de `cf01_cortes`
  (minimax, τ, MVE), la ganancia del ensamble en su corte por mes y estrategia, la transferencia del corte
  (`evaluacion/comparacion.evaluar_brazo`), AUC de BAJA+2, tiempo por semilla y la regla del § 25 aplicada.
  Verificar: corre sobre la muestra chica en las pruebas y, en la VM, escribe `resultados/m01_muestreo.json` con
  cada condición de la regla por brazo
- [x] 4.2 Escribir `docs/PLAN_PRUEBAS.md` § 26 «Resultados de M01» y la fila de `docs/MEJORAS.md` (se adopte o no, con
  la diferencia de tiempo en su columna). Verificar: las cifras de la sección y de la fila coinciden con
  `resultados/m01_muestreo.json` (comprobado por script)
  - Si f = 0,25 cumple la regla, f = 0,1 se fabrica y se informa como exploratorio en el § 26, sin entrar en la regla.
  - Hecho (2-dic): se adopta f = 0,25 (`cf01_m25`); f = 0,5 no cumple. f = 0,1 (`cf01_m10`,
    `resultados/m01_exploratorio_f010.json`) informado en el § 26. `python scripts/verificar_m01.py`: 87 cifras, 0 faltan

## 5. Si se adopta un f

- [x] 5.1 Control de fidelidad (design, decisión 6): `experimentos/m01_fidelidad.py` repite E02 (multiclase, BAJA+1
  0,5 contra 1, 5 semillas, variables tratadas) con el train completo y con el f adoptado. Verificar: el signo de la
  diferencia del ensamble en 201908 y 201909 está en el § 26 para los dos regímenes, con la conclusión (fiel o no). Si
  no se adoptó ningún f, la tarea se marca con esa razón
  - Hecho (2-dic) con `cf01_m25`: **no es fiel** (completo −1,62 M / +13,04 M; f = 0,25 −12,62 M / −5,86 M). El
    script toma ahora por defecto el brazo que adopta `m01_muestreo.json`; la primera pasada con `cf01_m50` queda en
    `resultados/m01_fidelidad_m50.json`
- [x] 5.2 Dejar escrito el régimen para los cambios siguientes: en `docs/MEJORAS.md` § Orden planeado, si los brazos
  de los experimentos siguientes se entrenan con el f adoptado (solo si el control fue fiel), y en
  `estrategias-del-podio`, si la candidata «submuestreo de CONTINUA distinto por semilla» sale del podio. Verificar: las
  dos notas existen y citan el § 26
  - Hecho: en `MEJORAS.md` § Orden planeado, los experimentos siguientes comparan con f = 1 (el control no fue fiel);
    en `estrategias-del-podio`, el submuestreo por semilla sale del podio como estrategia de ganancia
- [x] 5.3 Decidir con el equipo si el f adoptado entra a la versión de la clase (design, decisión 7). Verificar: la
  decisión y su motivo quedan en esta tarea; si entra, el catálogo nuevo, sus cortes, el tiempo y el ensayo
  202001–202006 se rehacen siguiendo `docs/OPERACION.md` § Versión de la clase
  - **Decisión (2-dic, Agustina): se posterga.** `cf01` sigue siendo la versión de la clase; `cf01_m25` queda como
    candidato listo (40 modelos en el bucket, sha256 y cortes en su catálogo). Motivo: lo único que gana es tiempo de
    fabricar el catálogo (≈ 21 min contra ≈ 62 min en la VM), no ganancia ni tiempo de la corrida mensual (la
    inferencia es la misma), y entrar obliga a rehacer cortes, tiempo y ensayo y a volver a congelar. Se vuelve a
    considerar en el próximo congelamiento (cuando se adopte otra mejora y el catálogo se fabrique igual) o con
    `reajuste-mensual`, si el reentrenamiento entra en los 600 s por mes
- [x] 5.4 (propuesta el 2-dic, después de los resultados) Control de fidelidad con una comparación de efecto claro: el
  del § 26 repite E02, que es ruido aun con el train completo (2 de 5 semillas a favor), así que su «no fiel» no decide.
  Repetir con f = 0,25 la comparación de C02 (tratamiento último valor contra sin tratar; +15,4 M en los meses
  limpios, 5 de 5 semillas, § 24). Verificar: el signo de la diferencia del ensamble por mes y las semillas a favor en
  los dos regímenes, en el § 26. Si es fiel, los brazos de los experimentos siguientes pueden entrenarse con f = 0,25
  (≈ 3 veces más rápido) y se corrige la nota de `docs/MEJORAS.md` § Orden planeado; si no, queda f = 1. Costo: ≈ 20
  modelos en una VM, ≈ 1 h
  - Hecho (2-dic, `dmeyf-vm-m01c`): no fiel por la regla, pero sin decidir: la comparación de C02 tampoco tiene efecto
    claro con el train completo y 20 semillas (binario +0,00 / −4,40 M). Sigue f = 1 para comparar brazos (§ 26)

## Workflow follow-up

- PR de `agustina/muestreo-de-continua` a `main` con las pruebas en verde; archivar el cambio después.
