# Spec Delta

## Purpose

Cómo se decide, solo con meses de 2019, si un cambio mejora al catálogo de referencia. Este delta agrega la medición
de brazos que combinan dos modelos por rangos (EP01, `docs/PLAN_PRUEBAS.md` § 45).

## ADDED Requirements

### Requirement: Brazos que combinan dos modelos por rangos
La medición SHALL poder puntuar un brazo cuyo score es ½·rango del binario del control nulo de los brazos más ½·rango
de un segundo modelo con sus mismas 20 semillas (cada uno, el ensamble de sus 20). El rango SHALL ser la posición en
el mes, de menor a mayor y con empates promediados, sobre la cantidad de clientes. El brazo SHALL juzgarse con la
regla de mejora con pliegues, y su lectura pareada SHALL ser contra el control nulo de los brazos.

#### Scenario: Combinación conocida
- **WHEN** en un mes de cuatro clientes los dos scores son (0,1, 0,4, 0,3, 0,2) y (0,8, 0,2, 0,6, 0,4)
- **THEN** los rangos son (0,25, 1, 0,75, 0,5) y (1, 0,25, 0,75, 0,5), y el score del brazo es
  (0,625, 0,625, 0,75, 0,5)

#### Scenario: Segundo modelo con otras semillas
- **WHEN** el segundo modelo no usa exactamente las semillas del control nulo de los brazos
- **THEN** la medición termina con error y nombra el catálogo y el pliegue

#### Scenario: Otras filas que el control nulo
- **WHEN** para alguna semilla el segundo modelo entrenó con otras filas que el binario del control nulo
- **THEN** la medición termina con error y nombra la semilla y el pliegue

#### Scenario: Otros clientes
- **WHEN** en un pliegue los catálogos de un brazo no puntúan los mismos clientes con la misma clase
- **THEN** la medición termina con error

### Requirement: Referencia de otra medición sin reentrenar
La medición SHALL poder usar la referencia, el pool y el control nulo de los brazos que fabricó una medición anterior,
sin entrenarlos otra vez, solo si el ruido, la referencia y la métrica por pliegue de esos catálogos recalculados son
los que esa medición escribió.

#### Scenario: Métrica distinta de la medición anterior
- **WHEN** la métrica de un pliegue de la referencia o del control nulo no es la escrita por la medición anterior
- **THEN** la medición termina con error y nombra el catálogo

### Requirement: Lecturas descriptivas de los componentes
La medición SHALL informar, fuera de la regla y sin veredicto de adopción, el segundo modelo solo, el binario del
control nulo con el promedio de los rangos de cada semilla, y la diferencia de cada brazo contra la media de ensambles
de 40 semillas del pool. Un brazo que en la corrida agregaría modelos SHALL recomendarse para adopción solo si además
su diferencia sumada contra esa media de 40 es positiva.

#### Scenario: Brazo que agrega modelos y no le gana a 40 semillas
- **WHEN** el brazo con el binario de rangos de cero fijo cumple la regla y su diferencia sumada contra la media de 40
  semillas del pool es negativa
- **THEN** el resultado dice que mejora y que no se recomienda adoptarlo

#### Scenario: Descriptivos sin veredicto
- **WHEN** se lee el resultado
- **THEN** el multiclase solo, el binario de rangos solo y el promedio de rangos por semilla tienen su métrica y su
  diferencia contra la referencia, y ninguno es adoptable
