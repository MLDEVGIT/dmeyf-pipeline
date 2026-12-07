# Spec Delta

## ADDED Requirements

### Requirement: Respaldo puntuado sin reemplazar la salida
Con un catálogo que tiene una estrategia de respaldo, la corrida SHALL puntuarla todos los meses como a una
alternativa, con las variables que declara, y la salida SHALL ser siempre la de la recomendada, también en un mes
degradado. Con un catálogo sin respaldo, la salida y las decisiones SHALL ser las de antes de este requisito.

#### Scenario: Mes degradado
- **WHEN** se procesa un mes degradado con un catálogo con respaldo
- **THEN** `churn_<mes>.csv` tiene los puntajes y envíos de la recomendada, y el reporte del mes guarda los envíos del
  respaldo, su coincidencia con la salida y que la salida fue la recomendada

#### Scenario: Mes sano
- **WHEN** se procesa un mes sin degradar con un catálogo con respaldo
- **THEN** el respaldo se puntúa y se guarda como cualquier alternativa, y la salida es la de la recomendada

#### Scenario: Modelo del respaldo con otras variables
- **WHEN** un modelo del respaldo no tiene exactamente los nombres de las variables que declara su estrategia, en ese
  orden
- **THEN** la corrida termina con error antes de puntuar

#### Scenario: Catálogo sin respaldo
- **WHEN** se procesa un mes con el catálogo vigente, sin respaldo
- **THEN** la salida, las decisiones y el reporte del mes son idénticos a los de antes de este requisito
