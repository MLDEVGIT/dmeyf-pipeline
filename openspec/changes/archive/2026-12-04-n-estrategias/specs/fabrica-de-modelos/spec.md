# Spec Delta

## MODIFIED Requirements

### Requirement: Estrategias estáticas
La fábrica SHALL producir al menos dos estrategias estáticas con objetivos distintos, cada una un ensamble de modelos
con distintas semillas, entrenado con meses de 2019 que tienen clase, que la corrida mensual aplica sin modificar; el
catálogo SHALL indicar cuál es la recomendada y qué significa el puntaje de cada una.

#### Scenario: Ensamble por semillas
- **WHEN** se entrena una estrategia con N semillas
- **THEN** el catálogo contiene N modelos y el puntaje de la estrategia es el promedio de los N

#### Scenario: Significado del puntaje
- **WHEN** se consulta una estrategia del catálogo
- **THEN** el catálogo dice qué es su puntaje (la probabilidad de irse en uno o dos meses, la de irse en dos meses, o
  el puntaje de un objetivo con pesos por clase, nombrando los pesos) y si es la recomendada o una de las alternativas

#### Scenario: Puntaje de un objetivo con pesos
- **WHEN** una estrategia se entrena con pesos por clase distintos de 1
- **THEN** el catálogo no describe su puntaje como una probabilidad de irse, sino como un puntaje para ordenar
  clientes, con los pesos con que se entrenó

#### Scenario: Puntaje de un objetivo con BAJA+3
- **WHEN** una estrategia se entrena con BAJA+3 como positiva
- **THEN** el catálogo describe su puntaje como un puntaje para ordenar clientes que incluye las bajas al tercer mes,
  con el peso de BAJA+3, los meses que la llevan y el peso de las demás clases
