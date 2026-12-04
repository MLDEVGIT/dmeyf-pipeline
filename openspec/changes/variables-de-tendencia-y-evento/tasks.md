# Tasks

Rama `agustina/variables-de-tendencia-y-evento`, PR a `main` al cerrar. Solo 2019: pliegues con validación 201906,
201907, 201908 y 201909; 201910 bloqueado; 2020 solo para medir el tiempo de la corrida. Las corridas pesadas van en
`n2-highmem-8` (`bash scripts/vm.sh crear`), que se borran al terminar y se anotan en `docs/nube.md`. Orden
obligatorio: **protocolo commiteado → código revisado → VM**. Paso 5 de `docs/MEJORAS.md` § Orden planeado.

## 1. Antes de empezar

- [x] 1.1 Comprobar que `regla-de-mejora-con-pliegues` está en `main` y que `docs/PLAN_PRUEBAS.md` § 36 tiene σ_d, σ_S,
  R_d y la fila 0 (`resultados/r01_pliegues.json`). Verificar: la fila 0 queda dentro de ±2σ_S; si no, este cambio se
  detiene acá y se anota por qué
  - Hecho (4-dic): PR #37 en `main` (fc5ac84); § 36: σ_S = 5,72 M, fila 0 con S = +0,07 M, dentro de ±11,45 M.
- [x] 1.2 Leer el resultado de la etapa 2 de R01: si adoptó algún brazo, la referencia de este cambio es ese catálogo
  y no `cf01` (corregir los nombres de los brazos y el `design.md` antes de seguir). Verificar: la referencia vigente
  queda escrita en esta tarea
  - Referencia vigente: `cf01` (4-dic). La etapa 2 de R01 está corriendo; si adopta un brazo, el § 37 se enmienda
    antes de fabricar (lo dice el § 37).

## 2. Protocolo V01 (antes de escribir el código que mide)

- [x] 2.1 Escribir en `docs/PLAN_PRUEBAS.md` la sección «V01 — variables de tendencia, razones y evento (protocolo,
  escrito antes de fabricar)» con los ocho puntos del design (decisión 8): brazos, listas y fórmulas, regla del § 35,
  efecto detectable, familia, qué se espera, qué pasa si pasa más de uno, controles y limitaciones. Verificar: la
  sección está commiteada antes del primer commit que toque `features.py`
  - Es el § 37 (el § 36 queda para la etapa 2 de R01).
- [ ] 2.2 Completar en esa sección el efecto detectable en pesos con `evaluacion.pliegues.potencia`: potencia para +5 M
  y +10 M por mes, y los efectos con 50 % y 80 % de potencia (0,50·σ_S y 0,67·σ_S). Verificar: un test o
  `scripts/verificar_v01.py` recalcula esos números desde `resultados/r01_pliegues.json` y coinciden con el texto

## 3. Bloques en la definición única

- [ ] 3.1 En `pipeline_competencia02/features.py`: `BLOQUES`, `VENTANA = 4`, `meses_ventana(mes)` (aritmética de
  meses, cruza el año) y `sql_ventana(src, cols, mes)` (x₀…x₃ por unión de mes exacto). Verificar: prueba con una
  historia armada a mano: 202002 da 201911–202002, y un cliente sin M−1 queda con ese punto faltante
- [ ] 3.2 Bloque tendencia: expresión de la pendiente en orden fijo, faltante con menos de 3 puntos (design, decisión
  3). Verificar: pruebas en `pruebas/test_bloques.py` con valores hechos a mano (10, 20, 30, 40 → 10; tres puntos →
  (x₀ − x₂)/2; dos puntos → faltante) y contra `numpy.polyfit` en casos al azar
- [ ] 3.3 Bloque razones: `sql_razones(src)` con las 14 columnas (design, decisión 4), aplicado después del relleno y
  antes de lags y deltas. Verificar: pruebas con una sola tarjeta, todo faltante, denominador 0 y negativo; el lag 1 de
  una razón es su valor en la observación anterior
- [ ] 3.4 Bloque evento: `_ceros4`, `_desde4` para las 8 variables y `meses_presentes4` (design, decisión 5).
  Verificar: pruebas con actividad en M (0), solo en M−3 (3), sin actividad en la ventana pero sí antes (4), cliente
  nuevo (presentes = 1)
- [ ] 3.5 `nombres(cols, bloques)` y `sql_mes(src, cols, mes, bloques)` con el orden del design (decisión 6); bloque
  desconocido → error. Verificar: sin bloques, `nombres` da la lista de `catalogo/predictores.json` (mismo sha256) y
  `sql_mes` devuelve el mismo texto SQL que antes; con cada bloque, las columnas de la consulta son las de `nombres`
- [ ] 3.6 Prueba de fuga por bloque: las variables de un mes son idénticas con la historia cortada en ese mes y con
  meses posteriores agregados. Verificar: la prueba pasa con los tres bloques y falla si se cambia a propósito una
  unión para que mire M+1
- [ ] 3.7 Prueba de variables rotas en la ventana: con una variable rota en M, la tendencia de M+3 usa el valor
  tratado (`ultimo_valor`) o deja el punto afuera (`faltante`). Verificar: la prueba compara contra la cuenta hecha a
  mano

## 4. Catálogo, fábrica, evaluación y corrida

- [ ] 4.1 Campo `variables.bloques` en el catálogo y brazos `cf01_vt`, `cf01_vr` y `cf01_ve` con `catalogo.derivar`
  (`features.n` y `sha256_nombres` de cada lista). Verificar: `catalogo/estrategias_cf01.json` y los brazos existentes
  no cambian (diff vacío); los tres nuevos declaran 912, 830 y 777 variables
- [ ] 4.2 `entrenamiento/fabrica.py`: `vista_features` y `cargar_entrenamiento` reciben los bloques y la lista de
  predictores del catálogo; error si hay bloques y no hay historia cruda; bloques, n y huella en el manifiesto.
  Verificar: `pruebas/test_fabrica.py` con la muestra chica: un catálogo con cada bloque entrena y el manifiesto lo
  dice; `cf01` da los sha256 de siempre
- [ ] 4.3 `pipeline_competencia02/etapas/features.py`: toma los bloques del catálogo de la ejecución. Verificar: la
  prueba de igualdad fábrica–corrida corre con cada bloque sobre la muestra chica, y una corrida con un catálogo de
  prueba con bloques publica la salida
- [ ] 4.4 `experimentos/cf01_cortes.datos` y `experimentos/r01_pliegues.py`: predictores y bloques por manifiesto (la
  caché de variables incluye los bloques), `--salida`, y `scripts/r01_vm.sh` fabrica el pliegue de 201908 de un brazo
  sin modelos publicados. Verificar: `r01_pliegues` sobre la muestra chica con un brazo con bloques (`--sin-controles`)
  escribe el resumen; las pruebas de R01 siguen pasando
- [ ] 4.5 Documentar los bloques en `docs/` donde se describen las variables (fórmulas, ventana, orden de los
  tratamientos, por qué 4 meses, por qué acotado). Verificar: cada función y campo que nombra existe
  (`grep`), y `python -m unittest discover -s pruebas -t .` pasa

## 5. Revisión (antes de cualquier VM)

- [ ] 5.1 Pushear la rama, abrir el PR en borrador y pedir revisión del código de los grupos 3 y 4 (`/code-review` y
  un integrante). Verificar: los hallazgos están resueltos o respondidos en el PR, y las pruebas de GitHub Actions
  pasan en el commit que va a correr la VM
- [ ] 5.2 Comprobar que el protocolo V01 commiteado coincide con el código (listas de columnas, `VENTANA`, nombres de
  los brazos). Verificar: `scripts/verificar_v01.py` compara las listas del protocolo con las de `features.py`

## 6. Brazos en la VM y evaluación

- [ ] 6.1 Crear 3 VMs (una por brazo) desde el commit revisado y correr `scripts/r01_vm.sh brazos <brazo>`; anotar el
  tiempo de calcular las variables de un mes y el de entrenar por semilla. Verificar: 20 binarios por brazo y pliegue
  en `gs://…/pliegues/<mes>/<brazo>/` con su manifiesto (meses del pliegue, bloques, huella); logs sin «FALLO»
- [ ] 6.2 Correr `scripts/r01_vm.sh evaluar cf01_vt cf01_vr cf01_ve` con salida `resultados/v01_variables.json`.
  Verificar: el σ recalculado es el del § 36; cada brazo tiene Δ_d, S, intervalo, las dos condiciones y la lectura
  pareada contra `cf01`
- [ ] 6.3 Borrar las VMs y anotar el gasto en `docs/nube.md`. Verificar: `gcloud compute instances list` no las
  muestra

## 7. Resultados y decisión

- [ ] 7.1 Escribir en `docs/PLAN_PRUEBAS.md` «Resultados de V01» y una fila por brazo en `docs/MEJORAS.md` (sección
  del protocolo de pliegues), se adopte o no. Verificar: `scripts/verificar_v01.py` comprueba que las cifras del texto
  y de las filas son las de `resultados/v01_variables.json`
- [ ] 7.2 Anotar el resultado en el paso 5 de `docs/MEJORAS.md` § Orden planeado y en la propuesta de
  `busqueda-de-hiperparametros` (cuál es el catálogo vigente sobre el que busca). Verificar: las notas citan la
  sección de resultados

## 8. Solo si algún brazo cumple la regla

- [ ] 8.1 Si cumple más de uno: fabricar la referencia del de mayor S (8.3) y medir encima cada uno de los otros como
  brazo combinado, con el mismo protocolo. Verificar: las filas de `docs/MEJORAS.md` dicen contra qué referencia se
  midió cada una; si cumple uno solo o ninguno, la tarea se marca con esa razón
- [ ] 8.2 Fabricar el catálogo completo del brazo (20 + 20, train 201903–201906) y correr
  `scripts/control_de_tiempo.py --catalogo <brazo> --limite 900` en 202001 y 202006 en una `n2-highmem-8`. Verificar:
  `sobra_s` de los dos meses queda en `docs/tiempos.md`; si no entra en 900 s, el brazo no se adopta
- [ ] 8.3 Fabricar la referencia nueva (pool de 60 semillas en los cuatro pliegues) y recalcular σ, R_d y la fila 0.
  Verificar: una sección de `docs/PLAN_PRUEBAS.md` con los números nuevos y una sección nueva en `docs/MEJORAS.md`
  cuya fila 0 es el catálogo adoptado
- [ ] 8.4 Decidir con el equipo si el catálogo adoptado entra a la versión de la clase (cortes, ensayo y congelado:
  otro cambio). Verificar: la decisión y su motivo quedan en esta tarea

## Workflow follow-up

- PR de `agustina/variables-de-tendencia-y-evento` a `main` con las pruebas en verde; archivar el cambio después;
  borrar el worktree y la rama (local y remota) tras el merge.
