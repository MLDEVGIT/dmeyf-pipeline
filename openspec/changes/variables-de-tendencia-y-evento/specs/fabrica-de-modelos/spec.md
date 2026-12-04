# Spec Delta

## ADDED Requirements

### Requirement: Predictores según los bloques del catálogo
La fábrica SHALL entrenar cada modelo con la lista de variables que resulta de los bloques que declara su catálogo, y
SHALL dejar en el catálogo fabricado los bloques, la cantidad de variables y la huella de la lista ordenada de
nombres. Un catálogo con bloques SHALL calcularse desde la historia cruda con los tratamientos del catálogo.

#### Scenario: Brazo con tendencia
- **WHEN** se fabrica un catálogo que declara el bloque de tendencia
- **THEN** sus modelos se entrenan con las 760 variables de la clase más una tendencia por variable original, y el
  manifiesto dice el bloque, 912 variables y la huella de sus nombres

#### Scenario: Catálogo de la clase
- **WHEN** se fabrica el catálogo de la clase, que no declara bloques
- **THEN** los modelos tienen la misma huella que antes de este requisito

#### Scenario: Bloques sin historia cruda
- **WHEN** se pide fabricar un catálogo con bloques a partir de las variables ya calculadas sin tratamiento
- **THEN** la fábrica termina con error antes de entrenar

#### Scenario: Medición de un brazo con bloques
- **WHEN** la medición de mejoras puntúa un brazo cuyo manifiesto declara bloques
- **THEN** calcula las variables del mes validado con esos bloques y con la historia cortada en ese mes
