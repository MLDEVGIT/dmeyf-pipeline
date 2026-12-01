# Spec Delta

## ADDED Requirements

### Requirement: Control de calidad registrado de una vez
La corrida SHALL escribir en el registro el control de calidad del mes (una fila por variable) con una cantidad de idas
y vueltas con la base que no depende de la cantidad de variables, para que la etapa de calidad, que está antes de
publicar, no tarde más desde una notebook lejos de la base que desde una VM por escribir el registro.

#### Scenario: Muchas variables
- **WHEN** la etapa de calidad registra 152 variables y, en otra corrida, 10
- **THEN** las dos escrituras del control de calidad hacen la misma cantidad de idas y vueltas con la base

#### Scenario: Mismo contenido
- **WHEN** se registra el control de calidad de un mes
- **THEN** la tabla tiene una fila por variable, con las mismas proporciones, el mismo PSI y la misma decisión que
  calculó la etapa
