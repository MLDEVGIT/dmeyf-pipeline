# Spec Delta

## Purpose

Cómo se calculan las variables de cada mes, igual en el entrenamiento y en la corrida. Este delta agrega una escala
por mes de los montos que el catálogo puede declarar (cambio `estrategias-del-podio`, `docs/PLAN_PRUEBAS.md` § 45).

## ADDED Requirements

### Requirement: Escala por mes de los montos declarada en el catálogo
El catálogo SHALL poder declarar `variables.escala`. Con `rango_cero_fijo`, cada monto (nombre que empieza con `m`,
`Visa_m` o `Master_m`) SHALL reemplazarse, después del relleno y antes de lags y deltas, por su rango en el mes con el
cero fijo: positivos en (0, 1], negativos en [−1, 0) por su valor absoluto, el cero en 0 y el faltante faltante. La
misma definición SHALL usarse en la fábrica, en la medición y en la corrida; sin escala, las variables SHALL ser las de
antes.

#### Scenario: Catálogo sin escala
- **WHEN** se calculan las variables de un mes con un catálogo que no declara escala
- **THEN** la consulta y los valores son los de antes de este requisito

#### Scenario: Valores conocidos
- **WHEN** en un mes los montos de una columna son 300, 100, 0, faltante, −50 y −200
- **THEN** quedan 1, 0,5, 0, faltante, −0,5 y −1

#### Scenario: Empates
- **WHEN** dos clientes del mes tienen el mismo monto positivo
- **THEN** los dos reciben el mismo rango, el de la posición más alta del empate

#### Scenario: Solo el mes
- **WHEN** se agregan a la historia meses anteriores o posteriores con otros montos
- **THEN** el rango de cada cliente en el mes no cambia

#### Scenario: Lag del rango
- **WHEN** se calcula el lag 1 de un monto con la escala
- **THEN** es el rango del cliente en su observación anterior, calculado dentro de ese mes

#### Scenario: Igualdad entre fábrica y corrida con la escala
- **WHEN** se calculan las variables de un mes con un catálogo que declara la escala, por el camino de la fábrica y
  por el de la corrida mensual
- **THEN** los dos resultados son iguales valor por valor

#### Scenario: Escala desconocida
- **WHEN** el catálogo declara una escala que no existe
- **THEN** la fábrica y la corrida terminan con error antes de calcular variables y nombran la escala
