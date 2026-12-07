# Proposal

## Why

`esqueleto-del-pipeline` marca el mes como **degradado** cuando las variables rotas que usa la estrategia recomendada
superan un límite (10, calibrado con 2019), pero **no cambia de estrategia**: la salida sigue siendo la de la
recomendada (decisión 8 y tarea 7.6). La primera versión pasaba la recomendación a la otra estrategia; se descartó
porque las dos usan las mismas 760 variables y se rompen igual. Sin tratamiento, con un catálogo anterior, la
coincidencia entre las dos cayó en 202006 de 0,72 a 0,46 (`docs/INTEGRACION.md`); con `cf01` y el tratamiento «último
valor» se mantiene en 0,73 (`docs/calidad.md` § 202006). Hoy no hay a qué degradar: un respaldo de verdad no puede
depender de lo que se rompió.

## What Changes

- Un modelo **sin variables históricas** (sin lags ni deltas): un mes roto no le contamina M+1 ni M+2.
- Evaluar con 2019, inyectando el patrón de variables rotas, si conviene además un modelo entrenado **sin las variables
  que alguna vez llegaron rotas** (rentabilidad, comisiones, márgenes, contadores de transacciones).
- Qué hace la corrida con este modelo en un mes degradado (reemplazar la salida o solo informarlo) queda en
  «Decisiones pendientes»; el límite que lo dispara se calibra con 2019.
- **N estrategias**: el respaldo es la tercera estrategia. Que el catálogo y la corrida dejen de suponer exactamente
  una recomendación y una alternativa lo hace `n-estrategias` (con la prueba que antes pedía la tarea 6.10 de
  `esqueleto-del-pipeline`); este cambio depende de él, igual que `estrategias-del-podio` y `reajuste-mensual`.
- El reporte muestra, en los meses degradados, qué habría recomendado la estrategia normal.
- **Registro de la mejora**: el respaldo se mide en dos situaciones, meses sanos y meses con variables rotas inyectadas,
  y cada una es una fila del registro común de mejoras (`docs/MEJORAS.md`, definido en la tarea 7.9 de
  `esqueleto-del-pipeline`): lo que pierde en meses sanos y lo que salva en los rotos. La de meses rotos queda con `sumable = no`.
- Relacionado: «un modelo por profundidad de historia» (`estrategias-del-podio`) resuelve el caso del cliente sin
  historia con la misma idea; conviene decidir los dos juntos.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `calidad-de-datos`: la estrategia de respaldo deja de compartir variables con la recomendada.
- `fabrica-de-modelos`: el catálogo gana el modelo de respaldo. El escenario «Significado del puntaje» de «Estrategias
  estáticas» suponía dos roles; lo modifica `n-estrategias`.
- `corrida-mensual`: que la corrida admita N estrategias, no exactamente dos, lo hace `n-estrategias`.
- `reporte-de-seguimiento`: en los meses degradados, el reporte muestra qué habría recomendado la estrategia normal
  (con la decisión (b), al revés: qué habría enviado el respaldo, con la salida que fue la normal).
- `medicion-de-mejoras`: la medición con variables rotas inyectadas (agregado al escribir el design, 6-dic).

Las capacidades están en `openspec/specs/<nombre>/`; los deltas se escriben al encarar el cambio.

## Impact

- **Código**: una tercera entrada en el catálogo y su conjunto de variables. Hoy el catálogo y la corrida suponen
  exactamente una recomendación y una alternativa (`catalogo.py`, `correr_meses.py`, `estado_mes.py`). El cambio
  para que el catálogo y la corrida admitan N estrategias lo hace `n-estrategias` (antes era parte de la tarea 6.10 de
  `esqueleto-del-pipeline`); este cambio, `estrategias-del-podio` y `reajuste-mensual` dependen de él.
- **Tiempo**: un modelo más para puntuar, salvo que se puntúe solo cuando hay degradación.

## Decisiones pendientes

- **Qué hace el respaldo en un mes degradado. Decidido (6-dic, `design.md` decisión 1): (b)**, se puntúa y se
  muestra sin reemplazar la salida. Que la salida pase al respaldo choca con dos requisitos vigentes:
  «La corrida no se detiene por datos rotos» (`openspec/specs/calidad-de-datos/spec.md`, escenario «Muchas variables
  rotas»: la corrida termina con la recomendada) y «Misma recomendada todos los meses»
  (`openspec/specs/corrida-mensual/spec.md`: `probabilidad` significa lo mismo todos los meses). Opciones: (a) la
  salida pasa al respaldo, con MODIFIED de los dos requisitos y el cambio de significado de `probabilidad` declarado;
  (b) el respaldo se puntúa y se muestra en el reporte, sin reemplazar la salida; (c) otra regla.
- **Regla de meses: decidido (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Se mantiene la consigna escrita:
  este cambio se define y se mide solo con 2019 (desarrollo 201908 y 201909; 201910 bloqueado; desde el 3-dic, los
  cuatro pliegues del § 35 de `docs/PLAN_PRUEBAS.md`). 2020 sirve solo
  para ensayar y testear el resultado (el ensayo 202001–202006 y, desde 202007, mediciones eventuales con tope de
  3), sin elegir ni ajustar nada con eso.