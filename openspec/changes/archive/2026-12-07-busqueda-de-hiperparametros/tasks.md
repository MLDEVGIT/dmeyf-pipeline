# Tasks

Rama `agustina/busqueda-de-hiperparametros`, PR a `main` al cerrar. Solo 2019: búsqueda con los pliegues de 201906 y
201907, confirmación con los cuatro y la condición de 201908 y 201909; 201910 bloqueado; 2020 solo para medir el
tiempo de la corrida. Las corridas pesadas van en `n2-highmem-8` (`bash scripts/vm.sh crear`), que se borran al
terminar y se anotan en `docs/nube.md`. Orden obligatorio: **protocolo commiteado → código revisado → VM**, y la
configuración de cada brazo commiteada antes de fabricarlo. Paso 6 de `docs/MEJORAS.md` § Orden planeado.

## 1. Antes de empezar

- [x] 1.1 Comprobar que `regla-de-mejora-con-pliegues` está en `main` (la capacidad `medicion-de-mejoras` existe en
  `openspec/specs/`) y que `docs/PLAN_PRUEBAS.md` § 36 tiene σ_d, σ_S, R_d y la fila 0 dentro de ±2σ_S. Verificar: si
  la fila 0 queda afuera, este cambio se detiene acá y se anota por qué. **Hecho (6-dic):** está en `main`; fila 0 de
  R01 dentro del ruido (S = +0,07 M contra ± 11,45 M); con la referencia de R02 (tarea 1.2), filas 0 y 0b dentro de
  ±2·σ_S (+5,41 M y +0,50 M contra ± 9,85 M, § 40)
- [x] 1.2 Leer el resultado de `variables-de-tendencia-y-evento` y de la etapa 2 de R01: fijar cuál es el catálogo
  vigente (referencia, pool y σ) y, si no es `cf01`, corregir los nombres de los brazos y las columnas en el
  `design.md` antes de seguir. Verificar: la referencia vigente queda escrita en esta tarea. **Referencia vigente
  (6-dic): `cf01_m25`** (V01 no adoptó variables, § 38; R02 no adoptó pesos y dejó `cf01_m25` de referencia, § 40;
  activo y de la clase desde el 6-dic). Pool: 60 semillas 20261144–20261203 en `gs://…/r02/pliegues/<mes>/cf01_m25/`;
  σ_d = 3,13, 2,60, 1,94 y 3,21 M, σ_S = 4,93 M, R_d de `resultados/r02_pliegues_etapa1.json`. Brazos:
  `cf01_m25_hr` y `cf01_m25_hb`, con las 20 semillas nuevas de R02 (20261224–20261243) y la fila 0b `cf01_m25_s2`
  (ya fabricada). design.md, proposal.md y estas tareas corregidos

## 2. Protocolo H01 (antes de escribir el código que mide)

- [x] 2.1 Escribir en `docs/PLAN_PRUEBAS.md` la sección «H01 — rondas y búsqueda de hiperparámetros (protocolo, escrito
  antes de buscar)»: pliegues de búsqueda y de confirmación; etapas 1 a 3 con grilla, espacio, muestra, semillas,
  valor de una prueba y regla de elección; presupuesto (60 pruebas o 4 h; 30 VM-hora en total); las tres condiciones;
  una configuración por brazo; qué pasa si pasan los dos; la relación con las variables; el optimismo que queda
  (design, decisión 7); la familia (2 brazos, ≤ 1,4 %; ≤ 3,6 % con V01); qué se espera (que pase, a lo sumo, H1).
  Verificar: la sección está commiteada antes del primer commit de `experimentos/h01_*.py`
- [x] 2.2 Escribir en esa sección el efecto detectable con `evaluacion.pliegues.potencia`: condición 1 con σ_S
  (0,50·σ_S y 0,67·σ_S por mes para 50 % y 80 %; potencia para +5 M y +10 M) y la fórmula de la condición 3
  (1,00·σ_fuera y 1,34·σ_fuera), con σ_fuera marcado «pendiente de la tarea 7.1». Verificar: un test recalcula los
  números de la condición 1 desde `resultados/r01_pliegues.json` (con la referencia `cf01_m25`: desde
  `resultados/r02_pliegues_etapa1.json`; § 41, punto 9)

## 3. Curva de rondas

- [x] 3.1 `experimentos/h01_rondas.py`: `curva` (puntajes crudos acumulados de a 100 árboles → M por k) y `elegir_k`
  (máximo de la suma de los pliegues; empate, el menor). Verificar: pruebas en `pruebas/test_h01.py` sobre datos
  sintéticos: la métrica con los primeros k árboles es la de un modelo entrenado con k rondas y la misma semilla;
  `elegir_k` con curvas hechas a mano (máximo interior, empate, máximo en 300)
- [x] 3.2 Candado de meses: `MESES_BUSQUEDA = (201906, 201907)` y error antes de leer datos si se pide otro mes de
  validación, 201910 o 2020; semillas de búsqueda 20261204–20261208 comprobadas contra las de los brazos y el pool.
  Verificar: pruebas que piden 201908, 201910 y 202001 y esperan `PermissionError` que nombra el mes
- [x] 3.3 Modos del script: etapa 1 (modelos existentes del pool, k = 50…300) y etapa 2 (hiperparámetros dados, 5
  semillas, R rondas, train completo de los pliegues de búsqueda), con salida `resultados/h01_rondas_<etapa>.json`. Verificar:
  corre sobre la muestra chica con pocas rondas y escribe la curva y el k elegido. **Hecho (6-dic), muestra chica (1/20 de
  los clientes):** pool de 60 fabricado en una carpeta descartable; `existentes` (10 s), `largas` (3.000 rondas, 2 min
  30 s, k\* = 400) y `elegida` (2 min) escriben su curva y su k fuera de `resultados/`

## 4. Búsqueda

- [x] 4.1 Agregar Optuna a `requirements.txt` (versión fijada, «solo para la búsqueda») y comprobar que la corrida
  mensual no lo importa. Verificar: `python -c "import pipeline_competencia02.mensual"` funciona en un entorno sin
  Optuna, o una prueba revisa que ningún módulo de `pipeline_competencia02/` lo importa
- [x] 4.2 `experimentos/h01_busqueda.py`: `muestra` (10 % uniforme, semilla fija), `objetivo` (4 hiperparámetros,
  `min_data_in_leaf` × 0,10 en la muestra, R = min(3.000, 60/lr), 3 semillas, curva, valor) y `main` (estudio en
  SQLite con `load_if_exists`, pruebas encoladas de `cf01_m25` y Abregú, tope de 60 pruebas y de 4 h, copia del estudio al
  bucket tras cada prueba, `resultados/h01_busqueda_estudio.json` con todas las pruebas y el sha256 del estudio).
  Verificar: pruebas sobre la muestra chica: dos pruebas usan las mismas filas; un estudio cortado en la prueba 2 y
  relanzado sigue en la 3 sin repetir; con tope de tiempo 0 no empieza ninguna prueba; la primera prueba es la de
  `cf01_m25`
- [x] 4.3 Elección: la mejor prueba, y sus rondas con el train completo usando la etapa 2 de `h01_rondas.py`; sin brazo
  si la mejor es la de `cf01_m25`. Verificar: prueba con un estudio armado a mano (gana una prueba; gana la de `cf01_m25`)

## 5. Catálogo y regla

- [x] 5.1 Campo `hiperparametros_de` por estrategia y brazos `cf01_m25_hr` y `cf01_m25_hb` en `catalogo.derivar` (toman k\* y
  la configuración de los resultados versionados; el multiclase conserva archivos y sha256). Verificar:
  `catalogo/estrategias_cf01.json` y los brazos existentes no cambian (diff vacío); la fábrica entrena un catálogo de
  prueba con `hiperparametros_de` y lo copia al manifiesto
- [x] 5.2 Condición 3 en `evaluacion/pliegues.py` (`regla` con los pliegues de confirmación y σ_fuera de `ruido_nulo`
  restringido) y `DE_BUSQUEDA` en `experimentos/r01_pliegues.py` (error si un catálogo dice «búsqueda» y no está
  declarado). Verificar: pruebas con casos a mano (pasa las tres; pasa 1 y 2 y falla la 3; brazo sin declarar → error)
  y que para un brazo común el resultado es el de antes
- [x] 5.3 `scripts/h01_vm.sh` con una acción por etapa (`rondas-existentes`, `rondas-largas`, `buscar`,
  `rondas-elegida`) que deja cada resultado en el bucket; la fabricación y la evaluación de los brazos reutilizan
  `scripts/r01_vm.sh`. Verificar: `bash -n` y `shellcheck` sin errores; cada acción corre sobre la muestra chica. **Hecho
  (6-dic):** `bash -n` sin errores (shellcheck no está instalado en la Mac: queda para GitHub o la revisión); las
  acciones se prueban con comandos falsos (`pruebas/test_h01.py`, `TestComandosDeH01`) y los módulos que llaman
  corrieron sobre la muestra chica (`buscar` con 4 pruebas y relanzado a 5: retomó sin repetir)
- [x] 5.4 Documentar en `docs/` (junto a la fábrica) la búsqueda: meses, espacio, muestra, curva, presupuesto, cómo se
  retoma y qué dice `hiperparametros_de`. Verificar: cada función y campo que nombra existe, y
  `python -m unittest discover -s pruebas -t .` pasa

## 6. Revisión (antes de cualquier VM)

- [x] 6.1 Pushear la rama, abrir el PR en borrador y pedir revisión del código de los grupos 3 a 5 (`/code-review` y
  un integrante). Verificar: hallazgos resueltos o respondidos en el PR; GitHub Actions en verde en el commit que va
  a correr. **Hecho (6/7-dic):** rama pusheada y PR #50 en borrador; el orquestador revisó el código antes de crear
  ninguna VM
- [x] 6.2 Comprobar que el protocolo H01 coincide con el código (grilla, espacio, semillas, topes, meses). Verificar:
  `scripts/verificar_h01.py` compara las constantes del protocolo con las del código

## 7. Etapas 1 a 3 en la VM

- [x] 7.1 Etapa 1: curva sobre los modelos existentes y, en la misma VM, σ_fuera con las predicciones del pool
  (ningún brazo interviene); escribir σ_fuera y la potencia de la condición 3 en el protocolo. Verificar:
  `resultados/h01_rondas_existentes.json` tiene la curva de 50 a 300 en 201906 y 201907 y el protocolo anota si sigue subiendo;
  σ_fuera está commiteado antes de la tarea 8.1
- [x] 7.2 Etapa 2: curva larga de la configuración vigente y k\*. **Escribir H1 en el protocolo (o «no hay brazo H1»)
  y commitearlo.** Verificar: el commit con k\* es anterior a cualquier fabricación de `cf01_m25_hr`
- [x] 7.3 Etapa 3: estudio hasta el tope, elección y rondas de la elegida. **Escribir H2 en el protocolo (o «no hay
  brazo H2»), con el estudio completo versionado, y commitearlo.** Verificar: `resultados/h01_busqueda_estudio.json`
  tiene todas las pruebas, el motivo del final (60 pruebas o 4 h) y el sha256 del estudio; el commit es anterior a
  cualquier fabricación de `cf01_m25_hb`

## 8. Confirmación

- [x] 8.1 Fabricar `cf01_m25_hr` y `cf01_m25_hb` en los cuatro pliegues (20 semillas nuevas de R02, train completo; una VM por pliegue si
  las rondas lo piden) y evaluar con `--brazos cf01_m25_hr cf01_m25_hb --salida resultados/h01_busqueda.json`. Verificar: el
  σ recalculado es el del § 40 (R02); cada brazo tiene Δ_d, S, S_fuera, los intervalos y las tres condiciones.
  **Hecho (7-dic):** `dmeyf-vm-h01-hr` y `dmeyf-vm-h01-hb`, una por brazo (≈ 45 min de fábrica cada una); `evaluar`
  en la de `hr` (573 s). Controles cumplidos: `nulo_igual_a_la_etapa_1` (σ_S = 4,93 M),
  `sigma_confirmacion_igual_a_h01`, `igual_a_la_medicion_anterior`, 60 huellas distintas por pliegue, semillas del
  protocolo; `resultados/h01_busqueda.json` tiene Δ_d, S, S_fuera, los dos intervalos y las tres condiciones
- [x] 8.2 Borrar las VMs y anotar el gasto en `docs/nube.md` contra el tope de 30 VM-hora. Verificar:
  `gcloud compute instances list` no las muestra. **Hecho (7-dic):** las cinco VMs de H01 borradas (`hb` ≈ 11:15,
  `hr` ≈ 11:25 UTC); dos filas del 7-dic en `docs/nube.md`, ≈ 5,5 VM-hora de las 30 del tope

## 9. Resultados y decisión

- [x] 9.1 Escribir en `docs/PLAN_PRUEBAS.md` «Resultados de H01» (curvas, estudio, las tres condiciones por brazo y el
  optimismo que queda) y una fila por brazo en `docs/MEJORAS.md`, se adopte o no. Verificar:
  `scripts/verificar_h01.py` comprueba que las cifras del texto y de las filas son las de los JSON de `resultados/`.
  **Hecho (7-dic):** § 42, «Confirmación», y filas H1 y H2 en la Sección 3 de `docs/MEJORAS.md`. Ningún brazo
  mejora: `cf01_m25_hr` S = −1,09 M, S_fuera = +0,10 M; `cf01_m25_hb` S = +2,63 M, S_fuera = +0,78 M (condición 2
  sí, 1 y 3 no en los dos). `scripts/verificar_h01.py` comprueba además las cifras de `resultados/h01_busqueda.json`
  en el § 42 y en las dos filas
- [x] 9.2 Anotar el resultado en el paso 6 de `docs/MEJORAS.md` § Orden planeado. Verificar: la nota cita la sección
  de resultados. **Hecho (7-dic):** la nota cita el § 42

## 10. Solo si algún brazo cumple las tres condiciones

- [x] 10.1 Si un brazo de variables y uno de este cambio pasaron contra la misma referencia: adoptar primero las
  variables y volver a medir la configuración encima, sin repetir la búsqueda (design, decisión 9). Verificar: la fila
  de `docs/MEJORAS.md` dice contra qué referencia se midió; si no es el caso, la tarea se marca con esa razón
- [x] 10.2 Fabricar el catálogo completo (binario nuevo con sus 20 semillas, train 201903–201906; multiclase de
  siempre) y correr `scripts/control_de_tiempo.py --limite 900` en 202001 y 202006 en una `n2-highmem-8`. Verificar:
  `sobra_s` de los dos meses queda en `docs/tiempos.md`; si no entra en 900 s, el brazo no se adopta
- [x] 10.3 Decidir con el equipo si el catálogo adoptado entra a la versión de la clase (cortes derivados de nuevo,
  ensayo y congelado: otro cambio). Verificar: la decisión y su motivo quedan en esta tarea

Nota del grupo 10 (7-dic): **no corresponde**. Ningún brazo cumple las tres condiciones (§ 42): no hay
configuración que volver a medir encima de variables (V01 tampoco adoptó nada), no se fabrica el catálogo completo ni
se mide su tiempo, y no hay nada que decidir sobre la clase.

## Workflow follow-up

- PR de `agustina/busqueda-de-hiperparametros` a `main` con las pruebas en verde; archivar el cambio después; borrar
  el worktree y la rama (local y remota) tras el merge.
