# Spec Delta

## ADDED Requirements

### Requirement: Tratamientos antes de lags y deltas
El sistema SHALL aplicar todos los tratamientos de datos que declara el catálogo (variables rotas, cierre de trimestre
y cambio de definición) a los valores de la historia antes de calcular lags y deltas, en ese orden, y la historia SHALL
seguir guardando los valores crudos.

#### Scenario: Lag de un mes de cierre
- **WHEN** se calculan las variables de 201904 con un catálogo que declara `Visa_mpagado` en la lista de cierre de
  trimestre
- **THEN** `Visa_mpagado_lag1` de cada cliente es el valor tratado de 201903 (el de 201902), y `Visa_mpagado_delta1`
  se calcula con ese valor

#### Scenario: Cierre sobre un mes anterior roto
- **WHEN** una columna de la lista de cierre está rota en el mes anterior a un cierre
- **THEN** el valor que toma el cierre es el del mes anterior ya tratado por el tratamiento de variables rotas, no el
  cero que llegó

#### Scenario: Historia cruda
- **WHEN** se procesa un mes de cierre con los tratamientos declarados
- **THEN** la historia guarda los valores tal como llegaron y el tratamiento se vuelve a aplicar cada vez que se
  calculan las variables
