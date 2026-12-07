# Spec Delta

## ADDED Requirements

### Requirement: Medición con variables rotas inyectadas
La medición de mejoras SHALL poder puntuar la referencia, su pool y los brazos con variables versionadas puestas en
cero en el mes validado o en el anterior, calculando las variables como la corrida (detección y tratamiento del
catálogo, historia cortada en el mes validado). El ruido y la referencia de cada escenario SHALL salir del pool
puntuado con la misma inyección.

#### Scenario: Sin inyección
- **WHEN** se mide el escenario sin inyectar
- **THEN** el ruido, la referencia y las métricas son los de las mediciones ya escritas con esos modelos, o la medición
  termina con error

#### Scenario: Inyección en un mes de train
- **WHEN** un escenario pide romper un mes de train del pliegue, o un mes posterior al validado
- **THEN** la medición termina con error antes de puntuar

#### Scenario: Variable inyectada que la detección no ve
- **WHEN** una variable inyectada ya era casi toda cero y la detección no la marca
- **THEN** el resumen lo dice por escenario y pliegue, junto con si la corrida habría marcado el mes como degradado

#### Scenario: Brazo con otras filas que su control nulo
- **WHEN** un brazo no sorteó las mismas filas que la referencia con sus semillas
- **THEN** la medición termina con error
