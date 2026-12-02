# Spec Delta

## ADDED Requirements

### Requirement: Tratamiento de saltos de cierre de trimestre
El sistema SHALL poder reemplazar, en los meses 03, 06, 09 y 12, el valor de cada columna de una lista declarada en el
catálogo por el valor del mismo cliente en el mes anterior, por calendario y sin mirar meses posteriores. La lista
SHALL salir solo de 2019 y quedar escrita con su evidencia.

#### Scenario: Mes de cierre
- **WHEN** se calculan las variables de un mes de cierre (por ejemplo 201906) con un catálogo que declara
  `Visa_mpagado` en la lista
- **THEN** el valor de `Visa_mpagado` de cada cliente en 201906 es el que tenía en 201905

#### Scenario: Mes que no es de cierre
- **WHEN** se calculan las variables de 201907
- **THEN** las columnas de la lista conservan el valor que llegó (o el del tratamiento de variables rotas, si están
  rotas)

#### Scenario: Cliente sin el mes anterior
- **WHEN** un cliente aparece en un mes de cierre y no estaba en el mes anterior
- **THEN** las columnas de la lista quedan como faltantes para ese cliente en ese mes

#### Scenario: Producción
- **WHEN** la corrida mensual procesa 202003 con un catálogo que declara la lista
- **THEN** aplica el reemplazo con los valores de 202002 de la historia, sin necesitar 202004

### Requirement: Tratamiento de cambios de definición
El sistema SHALL poder poner como faltante, en los meses anteriores a un mes de cambio declarado en el catálogo, los
valores de cada columna cuya definición cambió. Cada columna SHALL entrar solo si el cambio se ve en su serie de 2019.

#### Scenario: Mes anterior al cambio
- **WHEN** el catálogo declara que `mpagomiscuentas` cambia de definición en 201906 y se calculan las variables de
  201905
- **THEN** `mpagomiscuentas` es faltante en 201905

#### Scenario: Mes posterior al cambio
- **WHEN** se calculan las variables de 201906 o de cualquier mes posterior
- **THEN** la columna conserva el valor que llegó

### Requirement: Tratamientos de limpieza declarados en el catálogo
Los tratamientos de cierre de trimestre y de cambio de definición SHALL aplicarse solo cuando el catálogo los declara,
igual en la fábrica y en la corrida mensual; un catálogo que no los declara SHALL producir las mismas variables que
antes de este requisito.

#### Scenario: Catálogo de la clase
- **WHEN** la fábrica o la corrida usan el catálogo de la clase, que no declara estos tratamientos
- **THEN** las variables y los modelos son los mismos, con la misma huella, que antes de este requisito

#### Scenario: Mismo tratamiento en la fábrica y en la corrida
- **WHEN** se calculan las variables de un mes de 2019 con un catálogo que declara los tratamientos, por el camino de
  la fábrica y por el de la corrida mensual
- **THEN** los dos resultados son iguales valor por valor

### Requirement: Evidencia del salto en cada cierre
El sistema SHALL guardar, para cada columna de la lista de cierre de trimestre y cada mes de cierre procesado, la media
del valor que llegó, la del valor tratado y la del mes anterior, para que el reporte muestre si el salto sigue
existiendo.

#### Scenario: Cierre en 2020
- **WHEN** la corrida procesa 202006 con un catálogo que declara la lista
- **THEN** la evidencia de calidad del mes tiene, por columna de la lista, la media que llegó, la tratada y la de
  202005
