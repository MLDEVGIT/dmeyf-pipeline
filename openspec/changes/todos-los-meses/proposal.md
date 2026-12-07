# Proposal

## Why

El catálogo de la corrida y de la clase, `cf01_m25` (`catalogo.ACTIVO`, etiqueta `clase-cf01-m25-v6`), entrena sus
modelos con **201903–201906**: cuatro meses de los ocho de 2019 que tienen clase completa. En la clase se procesan
202007–202009, trece a quince meses después de su último mes de train. Desde el 24-nov 201910 está reservado para una
evaluación final que nunca se hizo (`docs/PLAN_PRUEBAS.md` § 1 y § 2), y el reentrenamiento dentro de la corrida
existe solo como alternativa (`cf01_rj`, cambio `reajuste-mensual`): ventana de cinco meses, receta de `cf01` sin
muestreo y 7 semillas, con la salida siempre la del modelo estático.

**Decisión de Agustina del 7-dic: usar todos los datos posibles.** La consigna (F1, Zulip 208498; `docs/CONSIGNA.md`
R1 y R6) define estrategias y modelos con 201901–201912 y permite reentrenar dentro del pipeline mes a mes si entra en
los 900 s. Dentro de esas dos reglas, el equipo deja de guardar meses que no va a usar: 201910 pasa a medir y a
entrenar, el catálogo estático entrena con toda la clase de 2019 y la corrida reentrena con todos los meses que ya
tienen clase cuando llega cada mes.

## What Changes

- **201910 deja de estar reservado y es el quinto pliegue** (validación 201910, train 201903–201908). Desde ahora no
  queda ningún mes de 2019 sin mirar: la única prueba fuera de muestra es el ensayo 202001–202006, que compara y nunca
  elige. Se escribe en `docs/CONSIGNA.md`, `CLAUDE.md` y `docs/PLAN_PRUEBAS.md` § 1 (con nota fechada, sin reescribir
  las secciones viejas).
- **Nueva juzgada en cinco pliegues (TM01) de los brazos cuyo veredicto de cuatro pliegues podría depender del largo
  del train:** `cf01_m25_hr` (400 rondas) y `cf01_m25_hb` (hiperparámetros buscados) de H01 (§ 41–42), `rango_bz` de
  EP01 (§ 45–46) y `cf01_m25_b305` de R02 (§ 39–40). No se vuelven a juzgar el respaldo de S01, la combinación con el
  multiclase ni el promedio de rangos por semilla (§ 44 y § 46: pierden con claridad, el respaldo de 14 a 27 veces
  σ_S, por mecanismos que no dependen del largo de la ventana). Se reusan los modelos de los cuatro pliegues que ya están en el bucket; solo se
  fabrica el pliegue de 201910. Protocolo en `docs/PLAN_PRUEBAS.md` § 47, escrito antes de calcular.
- **Catálogo estático con toda la clase de 2019: `cf01_m25_t10`** = la receta de `cf01_m25` (o la del brazo que pase
  TM01, decidido antes de fabricar) entrenada con **201903–201910**. Pasa a ser `catalogo.ACTIVO` y el de la clase.
  No se puede validar en 2019 (no queda ningún mes con clase después de su train): su justificación es la decisión del
  7-dic más evidencia descriptiva sobre el largo de la ventana en el pliegue de 201910.
- **Reentrenamiento en la corrida como recomendación: `cf01_m25_t10_rj`.** Cuando llega M, la corrida reentrena el
  binario con la receta del catálogo (todas las bajas, 25 % de CONTINUA con peso 4, mismos parámetros y rondas) sobre
  **201903…M−2**, todos los meses con clase madura (para 202009: 201903–202007, 17 meses), con tantas semillas como
  entren en el tiempo. Si termina, su puntaje es la **recomendación** del mes; si no (tiempo, falla, faltan variables),
  la recomendación es el binario estático de `cf01_m25_t10` y el reporte dice por qué. Cambia el diseño de
  `reajuste-mensual` (alternativa, cinco meses, receta de `cf01`, 7 semillas). La decisión es a priori (espíritu de la
  consigna y principio de usar los datos), no elegida con 2020.
- **Mediciones declaradas antes de correr:** (a) tiempo en la VM de N semillas con la ventana más larga de la clase
  (17 meses) y N = la mayor que deja el mes debajo de 900 s con los márgenes vigentes; (b) ensayo 202001–202006 con el
  reentrenamiento contra la `v6`, solo descriptivo; (c) equivalencias: el reentrenamiento con la ventana de un pliegue
  reproduce los modelos del pliegue, el de M = 201912 reproduce el catálogo estático, y las semillas son deterministas.
- **Tope de costo declarado:** 16 VM-hora, a lo sumo 4 VMs a la vez (`n2-highmem-8`, STANDARD, borradas al terminar,
  anotadas en `docs/nube.md`).
- **Versión de la clase `clase-cf01-m25-v7`**: la prevé `graficos-de-calidad` (tarea 4.1); la `v7` lleva los dos
  cambios, y `produccion` se rehace una sola vez con el catálogo nuevo.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `medicion-de-mejoras`: cinco pliegues; 201910 deja de estar reservado y ningún mes posterior valida; la nueva
  juzgada de brazos con cuatro pliegues ya vistos; la evidencia descriptiva sobre el largo de la ventana.
- `fabrica-de-modelos`: un catálogo estático puede entrenar con 201903–201910 y la fábrica no reserva ningún mes de
  2019; la receta de reajuste puede ser la del binario estático (con su muestreo) y sin tope de meses; el reajuste
  puede ser la recomendación con una sustituta estática.
- `corrida-mensual`: la recomendación puede ser un reajuste con sustituta estática (cambia «Varias estrategias, una
  recomendación», «La salida no depende del reajuste», «Resultados reproducibles», «Reajuste dentro del límite de
  tiempo», «Reajuste mensual con receta fija» y «Catálogo predeterminado respaldado»).
- `historia-y-features`: las variables guardadas al preparar la carpeta llegan hasta el primer mes de la receta.
- `ensayo-y-meses-reservados`: el ensayo no decide si el reajuste es la recomendación (la decisión es anterior).
- `reporte-de-seguimiento`: cada mes muestra de qué estrategia salió la salida y, si fue la sustituta, por qué.

## Impact

- **Código** (después del protocolo y de TM01): `evaluacion/particiones.py` y `pliegues.py` (quinto pliegue, sin mes
  reservado), la clase de 201910 en un archivo aparte (como la de 201907), `experimentos/r01_pliegues.py` con cinco
  pliegues y la condición 3 sobre tres, un experimento de ventanas, `catalogo.py` (`cf01_m25_t10`, `cf01_m25_t10_rj`,
  reajuste recomendado con sustituta), `reajuste.py` (ventana sin tope, muestreo de la receta), `etapas/estrategias.py`
  (origen de la salida), reporte y tablero, `preparar_ejecucion` (variables desde 201903), scripts de VM y sus
  verificaciones.
- **Tiempo**: el reentrenamiento ocupa la mayor parte del mes; el plazo y la sustituta garantizan que nunca le cueste
  la salida a la corrida. Memoria: la ventana de 17 meses es ≈ 3 veces la de `cf01_rj` (≈ 7 GB del proceso hijo en
  202006): en la VM entra (64 GB); en una notebook de 16 GB la corrida sale con la sustituta.
- **Clase**: `cf01_m25_t10_rj` reemplaza a `cf01_m25` en `vm_clase.sh`, la `v7` y `produccion`.
- **Datos**: la carpeta guarda las variables de 201903 en adelante (≈ 10 meses más que hoy al preparar); nada entra
  al repo.
