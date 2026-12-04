# Spec Delta

## MODIFIED Requirements

### Requirement: Varias estrategias, una recomendación
El sistema SHALL puntuar cada mes con al menos dos estrategias y publicar en la salida la de una sola, la estrategia
recomendada, guardando los puntajes y los envíos de todas para compararlas en el reporte. El catálogo SHALL tener
exactamente una estrategia recomendada; las demás son alternativas, y su cantidad no SHALL requerir cambios en
ninguna etapa de la corrida.

#### Scenario: Estrategias alternativas guardadas
- **WHEN** termina la corrida de un mes
- **THEN** están guardados los puntajes y la marca de envío de cada estrategia para ese mes, y la salida coincide con
  los de la recomendada

#### Scenario: Misma recomendada todos los meses
- **WHEN** un mes llega con muchas variables rotas
- **THEN** la salida sigue siendo la de la estrategia recomendada y `probabilidad` significa lo mismo que en los demás
  meses

#### Scenario: Catálogo con tres estrategias
- **WHEN** se procesa un mes con un catálogo de una recomendada y dos alternativas
- **THEN** la corrida termina sin modificar ninguna etapa, la salida tiene una fila por cliente con los puntajes y
  envíos de la recomendada, y quedan guardados los puntajes, envíos y la coincidencia con la recomendada de cada
  alternativa

#### Scenario: Catálogo de dos estrategias como antes
- **WHEN** se procesa un mes con un catálogo de una recomendada y una alternativa
- **THEN** la salida y las decisiones son idénticas byte a byte a las que daba la corrida antes de admitir N
  estrategias

#### Scenario: Catálogo mal formado
- **WHEN** se prepara una ejecución o se corre un mes con un catálogo con menos de dos estrategias, sin recomendada,
  con más de una recomendada, con un rol que no es recomendada ni alternativa o con dos estrategias del mismo nombre
- **THEN** se rechaza antes de puntuar y el mensaje dice cuál de esas condiciones no se cumple
