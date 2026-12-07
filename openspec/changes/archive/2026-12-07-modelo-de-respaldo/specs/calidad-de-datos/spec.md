# Spec Delta

## MODIFIED Requirements

### Requirement: La corrida no se detiene por datos rotos
El sistema SHALL completar la corrida aunque haya variables rotas, con la misma estrategia recomendada, y SHALL marcar
el mes como degradado cuando la cantidad de variables rotas que usa esa estrategia supera un límite configurado. Si el
catálogo tiene una estrategia de respaldo, en un mes degradado SHALL puntuarla y guardarla como a cualquier
alternativa, sin que reemplace la salida.

#### Scenario: Pocas variables rotas
- **WHEN** llegan variables rotas por debajo del límite
- **THEN** la corrida termina con la estrategia recomendada y un aviso

#### Scenario: Muchas variables rotas
- **WHEN** las variables rotas superan el límite
- **THEN** la corrida termina con la estrategia recomendada, y el registro y el reporte marcan el mes como degradado
  con la lista de variables

#### Scenario: Variable rota en cualquier columna
- **WHEN** llega rota una variable que nunca lo había estado
- **THEN** se detecta y se trata igual que las que ya se rompieron en la historia

#### Scenario: Mes degradado con respaldo
- **WHEN** las variables rotas superan el límite y el catálogo tiene una estrategia de respaldo
- **THEN** la salida es la de la recomendada, y quedan guardados los puntajes y envíos del respaldo y su coincidencia
  con la salida

## ADDED Requirements

### Requirement: Respaldo que no depende de la historia
La estrategia de respaldo SHALL usar solo variables del mes (sin lags, deltas ni variables de ventana), de modo que una
variable rota en el mes M no cambie sus puntajes de M+1 ni de M+2. Si el catálogo le declara variables excluidas, el
respaldo SHALL no usarlas en ningún mes.

#### Scenario: Mes siguiente a uno roto
- **WHEN** una variable llegó rota en M y se puntúa M+1 con un catálogo que tiene un respaldo
- **THEN** los puntajes del respaldo en M+1 son los mismos que con esa variable sana en M

#### Scenario: Variable que ya se rompió
- **WHEN** el respaldo declara excluida una variable que se rompió en 2019 y esa variable llega rota otra vez
- **THEN** los puntajes del respaldo no cambian por esa variable, porque su modelo no la tiene
