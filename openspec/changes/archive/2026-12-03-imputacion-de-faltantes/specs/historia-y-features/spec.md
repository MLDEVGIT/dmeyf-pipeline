# Spec Delta

## ADDED Requirements

### Requirement: Relleno de faltantes antes de lags y deltas
El sistema SHALL rellenar los faltantes de las variables originales con el método que declara el catálogo, después del
tratamiento de variables rotas y antes de calcular lags y deltas, con la misma definición en la fábrica y en la
corrida. Los métodos son: ninguno, último valor del cliente sin límite de antigüedad, y último valor más un valor de
reemplazo por variable fijado en el catálogo. La historia en disco SHALL guardar siempre el valor crudo.

#### Scenario: Catálogo sin relleno
- **WHEN** se calculan las variables de un mes con un catálogo que no declara relleno (por ejemplo, `cf01`)
- **THEN** las variables son iguales, valor por valor, a las de antes de este requisito

#### Scenario: Último valor del cliente
- **WHEN** el catálogo declara último valor y una variable rellenable llega faltante en el mes M para un cliente que la
  tuvo observada en algún mes anterior
- **THEN** su valor en M es el del mes anterior más reciente en que estaba observada, sin importar cuántos meses atrás

#### Scenario: Sin valor anterior
- **WHEN** el catálogo declara último valor y el cliente nunca tuvo observada la variable antes de M
- **THEN** con último valor solo, el valor en M queda faltante; con último valor más reemplazo, toma el valor de
  reemplazo que el catálogo fija para esa variable

#### Scenario: Solo meses anteriores
- **WHEN** se rellena el mes M
- **THEN** el relleno usa solo meses anteriores a M del mismo cliente, nunca M+1 ni posteriores, y da lo mismo con
  o sin meses posteriores en la historia

#### Scenario: Derivadas de un valor rellenado
- **WHEN** una variable se rellenó en el mes M
- **THEN** su lag y su delta en M+1 y M+2 que dependen de M se calculan con el valor rellenado

#### Scenario: Cliente sin historia
- **WHEN** un cliente aparece por primera vez en el mes
- **THEN** sus lags y deltas siguen faltantes: el relleno completa las variables originales, no observaciones previas
  que no existen

#### Scenario: Igualdad entre fábrica y corrida con relleno
- **WHEN** se calculan las variables de un mes de 2019 con un catálogo con relleno, por el camino de la fábrica y por
  el de la corrida mensual
- **THEN** los dos resultados son iguales valor por valor, con los mismos nombres, orden y tipos que declara el
  catálogo

### Requirement: Variables que no se rellenan
El sistema SHALL rellenar solo las variables que el catálogo lista como rellenables. Una variable con más del 95 % de
faltantes en los meses de entrenamiento SHALL quedar fuera de la lista: su faltante significa «no aplica».

#### Scenario: Variable casi siempre faltante
- **WHEN** se arma el catálogo de un brazo con relleno con el train 201903–201906
- **THEN** `tmobile_app`, `cmobile_app_trx`, `Master_Finiciomora` y `Visa_Finiciomora` no están entre las rellenables y
  sus faltantes llegan al modelo como faltantes

#### Scenario: Variable fuera de la lista en la corrida
- **WHEN** la corrida procesa un mes en que una variable que el catálogo no lista llega faltante
- **THEN** queda faltante, aunque el cliente la tenga observada en meses anteriores
