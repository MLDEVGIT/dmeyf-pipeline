# Proposal

## Why

Los montos están en pesos corrientes y el modelo se entrena con 2019 para puntuar hasta 202009: la misma cifra no
significa lo mismo veinte meses después. Las láminas de la cátedra lo plantean como pregunta («¿qué hago con el drift
en pesos?») y mencionan datos externos (IPC). Quedó afuera de `esqueleto-del-pipeline` desde la primera versión.

**Evidencia en contra (experimentos del lunes, nov-2026).** Tres grupos lo probaron por separado y ninguno ganó plata
(Inflación_1 e inflacion2 en test 201910; autoresearch en validación 201908):

- Inflación_1: un deflactor por grupo de variables contra IPC único y contra no deflactar: no mejora la ganancia, solo
  estabiliza los resultados entre semillas; el mes base del índice no cambia nada.
- inflacion2: IPC fue lo peor (unos 8 M menos que no corregir); dividir por la mediana del mes o pasar a ranking no le
  ganó a no corregir, aunque baja mucho el corrimiento (PSI).
- autoresearch: reemplazar los montos por su percentil dentro del mes empeoró en las cuatro corridas que lo hicieron
  (−3,10 a −12,20 M); dividir límites por la mediana, −2,05 M. Como **complemento** sí sumó: agregar el percentil sin
  sacar el nominal, +0,37 M; promediar 50/50 los rangos del modelo vigente y uno igual con percentiles, +3,94 M.

Por eso este cambio depende de `estrategias-del-podio`, donde se elige entre él y los rangos de cero fijo (su lugar en
la cola está en `docs/MEJORAS.md` § «Orden planeado»), y tiene el alcance reducido: no se reemplazan montos; a lo sumo se
agregan versiones por mes junto al nominal, o se ensambla un modelo con montos por mes. Si no hay tiempo, se descarta
citando esta evidencia.

## What Changes

- Medir primero cuánto hay: el PSI de los montos contra 2019, que el reporte de `esqueleto-del-pipeline` ya guarda.
- El protocolo ya existe en parte: E03 de `docs/PLAN_PRUEBAS.md` (pendiente) compara crudo, rango con cero fijo y
  división por la mediana mensual. Este cambio parte de esa prueba, no escribe otra.
- Alternativas a comparar con 2019 (entrenar en los primeros meses, evaluar en los últimos):
  - **deflactar** con un índice externo (IPC), que en producción tiene que estar disponible para el mes que llega;
  - **escala por mes** sin datos externos: rangos de cero fijo o percentil con signo (ver `estrategias-del-podio`);
  - **razones** entre montos del mismo mes.
- La transformación entra en la única definición de variables y se aplica igual en entrenamiento y en producción.
- Si usa un dato externo, el pipeline no puede caerse cuando el dato del mes falta: regla de qué se usa entonces.
- **Registro de la mejora**: cada alternativa medida es una fila del registro común de mejoras (`docs/MEJORAS.md`,
  definido en la tarea 7.9 de `esqueleto-del-pipeline`), se adopte o no; un «no mejora» bien medido también queda.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `historia-y-features`: los montos pasan por una transformación de escala antes de las variables derivadas.

La capacidad está en `openspec/specs/historia-y-features/`; los deltas se escriben al encarar el cambio.

## Impact

- **Código**: `features.py`; todos los modelos se reentrenan.
- **Datos**: eventualmente una tabla de IPC versionada en el repo.

## Decisiones pendientes

- **Regla de meses: decidido (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Se mantiene la consigna escrita:
  este cambio se define y se mide solo con 2019 (desarrollo 201908 y 201909; 201910 bloqueado). 2020 sirve solo
  para ensayar y testear el resultado (el ensayo 202001–202006 y, desde 202007, mediciones eventuales con tope de
  3), sin elegir ni ajustar nada con eso.- **Elección con los rangos de cero fijo: decidido (6-dic, `estrategias-del-podio`, `design.md` decisión 5 y
  `docs/PLAN_PRUEBAS.md` § 45).** El rango de cero fijo se mide en `estrategias-del-podio` (EP01: como segundo modelo
  de un ensamble por rangos y, descriptivo, reemplazando los montos). IPC y la división por la mediana del mes se
  descartan con la evidencia de arriba. Este cambio se archiva sin implementar después de EP01, con su resultado como
  cierre; medir IPC igual sería otra medición declarada.
- **Cerrado (7-dic, EP01, `docs/PLAN_PRUEBAS.md` § 46):** el rango de cero fijo no mejora en 2019, ni reemplazando
  los montos (+1,10 M contra la referencia) ni como segundo modelo de un ensamble (+7,15 M contra un umbral de
  9,85 M: no demostrado). Con eso y la evidencia de arriba contra IPC y la mediana, este cambio se archiva sin
  implementar.
