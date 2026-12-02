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
- **N estrategias**: el catálogo y la corrida dejan de suponer exactamente una recomendación y una alternativa. El
  respaldo es la tercera estrategia, y `estrategias-del-podio` y `reajuste-mensual` usan el mismo cambio. Incluye la
  prueba que antes pedía la tarea 6.10 de `esqueleto-del-pipeline`: un catálogo con tres estrategias corre sin
  modificar ninguna etapa y el reporte las muestra a las tres.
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
  estáticas» supone dos roles («la recomendada o la alternativa»): con N estrategias hay que modificarlo.
- `corrida-mensual`: la corrida admite N estrategias, no exactamente dos. El requisito «Varias estrategias, una
  recomendación» ya dice «al menos dos»; el supuesto de dos está en el código.
- `reporte-de-seguimiento`: en los meses degradados, el reporte muestra qué habría recomendado la estrategia normal.

Las capacidades están en `openspec/specs/<nombre>/`; los deltas se escriben al encarar el cambio.

## Impact

- **Código**: una tercera entrada en el catálogo y su conjunto de variables. Hoy el catálogo y la corrida suponen
  exactamente una recomendación y una alternativa (`catalogo.py`, `correr_meses.py`, `estado_mes.py`). Este cambio
  hace el cambio para que el catálogo y la corrida admitan N estrategias (antes era parte de la tarea 6.10 de
  `esqueleto-del-pipeline`); `estrategias-del-podio` y `reajuste-mensual` dependen de él.
- **Tiempo**: un modelo más para puntuar, salvo que se puntúe solo cuando hay degradación.

## Decisiones pendientes

- **Qué hace el respaldo en un mes degradado.** Que la salida pase al respaldo choca con dos requisitos vigentes:
  «La corrida no se detiene por datos rotos» (`openspec/specs/calidad-de-datos/spec.md`, escenario «Muchas variables
  rotas»: la corrida termina con la recomendada) y «Misma recomendada todos los meses»
  (`openspec/specs/corrida-mensual/spec.md`: `probabilidad` significa lo mismo todos los meses). Opciones: (a) la
  salida pasa al respaldo, con MODIFIED de los dos requisitos y el cambio de significado de `probabilidad` declarado;
  (b) el respaldo se puntúa y se muestra en el reporte, sin reemplazar la salida; (c) otra regla.
- **Regla de meses: decidido (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Se mantiene la consigna escrita:
  este cambio se define y se mide solo con 2019 (desarrollo 201908 y 201909; 201910 bloqueado). 2020 sirve solo
  para ensayar y testear el resultado (el ensayo 202001–202006 y, desde 202007, mediciones eventuales con tope de
  3), sin elegir ni ajustar nada con eso.