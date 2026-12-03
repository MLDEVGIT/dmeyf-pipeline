# Spec Delta

## ADDED Requirements

### Requirement: Peso por clase declarado en el catálogo
La fábrica SHALL poder entrenar una estrategia con un peso por clase (CONTINUA, BAJA+1, BAJA+2) en las filas del
entrenamiento cuando el catálogo lo declara para esa estrategia, y SHALL indicarlo en el catálogo. Una estrategia que
no lo declara, o que lo declara con todos los pesos en 1, SHALL entrenarse igual que antes de este requisito.

#### Scenario: Estrategia con peso de BAJA+1
- **WHEN** la fábrica entrena una estrategia cuyo catálogo declara BAJA+1 con peso 0,3 y las otras clases con peso 1
- **THEN** cada modelo se entrena con todas las filas del entrenamiento, las BAJA+1 pesan 0,3 y las demás 1, y el peso
  que usa el entrenamiento es ese (no solo el declarado)

#### Scenario: Catálogo sin pesos por clase
- **WHEN** la fábrica entrena un catálogo que no declara pesos por clase (por ejemplo, el de la clase)
- **THEN** obtiene los mismos modelos, con la misma huella, que antes de que existiera el peso por clase

#### Scenario: Peso por clase con muestreo de CONTINUA
- **WHEN** una estrategia declara a la vez un peso por clase y muestreo de CONTINUA con fracción f
- **THEN** el peso de cada fila es el de su clase, multiplicado por 1/f si es una CONTINUA conservada

#### Scenario: Peso visible en el catálogo
- **WHEN** se consulta una estrategia del catálogo
- **THEN** el catálogo dice qué peso tiene cada clase en su entrenamiento, o que todas pesan 1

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
  el puntaje de un objetivo con pesos por clase, nombrando los pesos) y si es la recomendada o la alternativa

#### Scenario: Puntaje de un objetivo con pesos
- **WHEN** una estrategia se entrena con pesos por clase distintos de 1
- **THEN** el catálogo no describe su puntaje como una probabilidad de irse, sino como un puntaje para ordenar
  clientes, con los pesos con que se entrenó
