# Tasks

Rama `agustina/imputacion-de-faltantes`, PR a `main` al cerrar. Las corridas pesadas van en una `n2-highmem-8`
(`bash scripts/vm.sh crear`), que se borra al terminar y se anota en `docs/nube.md`. Solo 2019: desarrollo en 201908 y
201909, 201910 bloqueado, nada de 2020. Se mide contra `cf01`: L01 no adoptó limpieza (design, decisión 7).

## 1. Protocolo I01 (antes de fabricar)

- [x] 1.1 Escribir `docs/PLAN_PRUEBAS.md` § 31 «I01 — relleno de faltantes (protocolo, escrito antes de entrenar)»
  con lo del design, decisiones 3 a 7: pregunta, qué cambia y qué es idéntico a `cf01`, qué variables se rellenan y
  cuáles no, la interacción con rotas y limpieza, los brazos I1 e I2, la reutilización de `cf01`, el corte, la regla
  de mejora con el tope de transferencia en cifras, las dos comparaciones declaradas, lo que se informa sin entrar en
  la regla, la condición de I3 y las limitaciones. Verificar: la sección está commiteada antes del primer commit que
  fabrique un brazo

## 2. Relleno en la definición de variables

- [x] 2.1 Agregar `sql_rellena` a `pipeline_competencia02/features.py` (design, decisiones 1 a 4). Verificar:
  `pruebas/test_relleno.py` con una historia sintética: sin relleno devuelve `src` tal cual; último valor salteando
  meses faltantes (tres o más meses atrás); sin valor anterior queda faltante (I1) o toma el reemplazo (I2); el
  relleno de M no cambia si se agregan meses posteriores; las celdas de un mes roto o tocadas por la limpieza no se
  tocan ni sirven de fuente; las variables fuera de la lista no se tocan; los tipos de salida son los de entrada; un
  método desconocido falla
- [x] 2.2 Llevar el relleno a la fábrica: `vista_features` y `cargar_entrenamiento` lo aplican después de
  `sql_limpieza`, `cf01_cortes.datos` también, y el manifiesto y el informe de la fábrica suman `relleno`. Verificar:
  en `pruebas/test_fabrica.py`, un catálogo sin `relleno` da las mismas variables y el mismo sha256 que antes, y uno
  con relleno entrena con las variables rellenadas y lo dice en el manifiesto
- [x] 2.3 Llevar el relleno a la corrida: `preparar_ejecucion` copia `relleno` del catálogo a `entorno.json`, la etapa
  `features` lo aplica después de `sql_limpieza` y anota en la calidad del mes el método y las celdas rellenadas del
  mes. Verificar: prueba con la muestra chica: las variables de un mes de 2019 calculadas por la fábrica y por la
  corrida con un catálogo con relleno son iguales valor por valor, y el registro dice el relleno; las pruebas de punta
  a punta con `cf01` siguen en verde
- [x] 2.4 Agregar `cf01_i1` y `cf01_i2` a `CATALOGOS` y generalizar `catalogo derivar` para el relleno: las variables
  rellenables y excluidas (con su proporción) y, en I2, el reemplazo `quantile_disc(0,5)` de 201903–201906 sin celdas
  tocadas, todo desde la historia de 2019; las dos estrategias con carpeta propia y sha256 vacíos; la definición de
  variables del catálogo dice el relleno. Verificar: `python -m pipeline_competencia02.catalogo derivar --catalogo
  cf01_i2` los construye con 148 rellenables y las 4 excluidas de la propuesta; `catalogo/estrategias_cf01.json` y los
  de M01, P01 y L01 no cambian (diff vacío); una prueba comprueba que ningún mes posterior a 201906 cambia el
  reemplazo
- [x] 2.5 Documentar el relleno en `docs/fabrica.md` (qué declara el catálogo, de dónde sale el reemplazo) y en
  `docs/calidad.md` (rotas, limpieza y después faltantes; qué queda afuera). Verificar: cada función y campo que
  nombran existe

## 3. Brazos en la VM y evaluación

- [x] 3.1 Escribir `experimentos/i01_relleno.py` como `l01_limpieza` (`--paso 1`, `--paso 2`, `--siguiente`, con su
  `evaluar_catalogo`): comprobaciones de `cf01`, datos de cada brazo con su relleno, corte, ganancia del ensamble y por
  semilla, transferencia, AUC, celdas rellenadas por mes, tiempo por semilla, las dos comparaciones declaradas y la
  decisión (design, decisión 6). Verificar: `pruebas/test_i01.py` corre el script sobre la muestra chica y aplica la
  decisión a casos armados a mano (no mejora ninguno, mejora I1 y no I2, mejora I1 e I2 sobre I1, I1 no mejora e I2
  sí sobre I0)
- [x] 3.2 Escribir `scripts/i01_vm.sh` (cadena desde el crudo, `cf01` del bucket, fábrica de los dos brazos con
  `--subir`, los dos pasos con `--actualizar`, tiempo de la etapa `features` con relleno sobre 201912, resultados al
  bucket), pushear la rama, crear la VM y correrlo. Verificar: 20 + 20 modelos por brazo en el bucket con su sha256 en
  el manifiesto y `resultados/i01_relleno.json` con cada condición de la regla por paso; VM borrada y anotada en
  `docs/nube.md`
  - Hecho (3-dic, `dmeyf-vm-i01`, 17:57–20:26 UTC): 20 + 20 modelos por brazo en el bucket, sha256 y cortes en
    `catalogo/estrategias_cf01_i{1,2}.json`; las tres comprobaciones de `cf01` pasan en los dos pasos; VM borrada y
    anotada

## 4. Decisión y registro

- [x] 4.1 Escribir `docs/PLAN_PRUEBAS.md` § 32 «Resultados de I01» y las filas 5 y 6 de `docs/MEJORAS.md` (I1 e I2, se
  adopten o no). Verificar: `python scripts/verificar_i01.py` comprueba que las cifras de la sección y de las filas
  coinciden con `resultados/i01_relleno.json`
  - Hecho: `python scripts/verificar_i01.py`: 158 cifras, 0 faltan
- [x] 4.2 I3 (design, decisión 6): si el ganador no es I0, escribir su protocolo en el § 31, su delta de spec y sus
  tareas antes de entrenarlo; si el ganador es I0, marcar la tarea con esa razón. Verificar: la decisión y su motivo
  quedan en esta tarea
  - No corresponde: el ganador es `cf01` (ni I1 ni I2 mejoran, § 32), así que I3 no se corre
- [x] 4.3 Anotar en `docs/MEJORAS.md` § Orden planeado, paso 3, el resultado de I01; si se adopta un relleno, decidir
  con el equipo si entra a la versión de la clase (design, decisión 8). Verificar: la nota existe y cita el § 32
  - Hecho: nota en el paso 3 del Orden planeado. No se adoptó ningún relleno, así que no hay nada que llevar a la
    versión de la clase y `cf01` sigue

## Workflow follow-up

- PR de `agustina/imputacion-de-faltantes` a `main` con las pruebas en verde; archivar el cambio después; borrar el
  worktree y la rama (local y remota) tras el merge.
