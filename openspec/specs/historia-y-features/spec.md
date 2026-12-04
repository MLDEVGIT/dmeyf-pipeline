# historia-y-features Specification

## Purpose
Mantiene la historia de los clientes mes a mes y calcula las variables del modelo de una única manera, para que el
entrenamiento y la producción vean exactamente los mismos números.

## Requirements

### Requirement: Historia por mes
El sistema SHALL guardar cada mes recibido como una unidad independiente de la historia, con los tipos de columna
fijados, y SHALL poder leer cualquier subconjunto de meses y columnas sin cargar el resto.

#### Scenario: Agregar un mes
- **WHEN** se procesa un mes nuevo
- **THEN** la historia contiene ese mes y los meses anteriores quedan sin modificar

#### Scenario: Carga inicial
- **WHEN** se ejecuta la carga inicial con el dataset del curso hasta 201912
- **THEN** la historia contiene los doce meses de 2019 y ninguno posterior

### Requirement: Esquema de columnas estable
El sistema SHALL comparar las columnas de cada mes entrante con el esquema de la historia y SHALL rechazar el mes,
sin guardar nada, cuando difieren.

#### Scenario: Esquema distinto
- **WHEN** el archivo trae una columna que no está en el esquema, le falta una o las trae en otro orden
- **THEN** el mes no entra en la historia y el registro nombra las columnas que difieren

#### Scenario: Valor crudo en la historia
- **WHEN** un mes llega con variables rotas
- **THEN** la historia guarda los valores tal como llegaron, y el tratamiento se aplica al calcular las variables

### Requirement: Un solo cálculo de variables
El sistema SHALL calcular las variables con una única definición, usada tanto por la fábrica de modelos como por la
corrida mensual, e identificada por una versión que acompaña a cada modelo del catálogo.

#### Scenario: Igualdad entre entrenamiento y producción
- **WHEN** se calculan las variables de un mes de 2019 por el camino de la fábrica y por el de la corrida mensual
- **THEN** los dos resultados son iguales valor por valor

#### Scenario: Variables que no coinciden con el catálogo
- **WHEN** los nombres, el orden o los tipos de las variables calculadas difieren de los que declara el catálogo
- **THEN** la corrida termina con error antes de puntuar y nombra las diferencias

### Requirement: Cálculo incremental
El sistema SHALL calcular las variables solo del mes nuevo, sin recalcular las de los meses ya procesados, y el
resultado SHALL ser igual al de calcular todo desde cero.

#### Scenario: Mes nuevo
- **WHEN** se procesa un mes
- **THEN** solo se calculan y se guardan las variables de ese mes, y son iguales a las de calcular todo desde cero

#### Scenario: Cliente sin historia
- **WHEN** un cliente aparece por primera vez en el mes
- **THEN** sus variables históricas quedan como faltantes y el cliente recibe puntaje igual que el resto

#### Scenario: Cliente con un mes salteado
- **WHEN** a un cliente le falta un mes intermedio en la historia
- **THEN** sus variables históricas usan su observación anterior, como en el entrenamiento, y la corrida informa
  cuántos clientes están en ese caso

### Requirement: Clases que maduran
El sistema SHALL calcular la clase ternaria de cada mes con una única regla, usada en el entrenamiento, la evaluación y
el seguimiento: un cliente del mes M es CONTINUA si está en M+2, BAJA+2 si está en M+1 y no en M+2, y BAJA+1 si no
está en ninguno de los dos. Ninguna clase de M SHALL darse por definitiva antes de recibir M+2. El entrenamiento SHALL
poder subdividir CONTINUA solo como lo permite el requisito «Bajas a tres meses solo para entrenar»; la clase ternaria
no cambia por eso.

#### Scenario: Llega el mes M
- **WHEN** se procesa el mes M
- **THEN** quedan definidas las clases del mes M−2 y ningún mes posterior a M−2 figura con clases definitivas

#### Scenario: Cliente que vuelve
- **WHEN** un cliente del mes M falta en M+1 y vuelve en M+2
- **THEN** su clase en M es CONTINUA

#### Scenario: Mes con un solo mes posterior
- **WHEN** de M solo se recibió M+1
- **THEN** los ausentes en M+1 se informan aparte como provisionales y M no tiene clases ni métricas definitivas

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

### Requirement: Bajas a tres meses solo para entrenar
El sistema SHALL poder marcar como BAJA+3 a un cliente del mes M que es CONTINUA y que está en M+1 y en M+2 y no en
M+3. BAJA+3 SHALL existir solo en las filas de entrenamiento de un modelo cuyo catálogo la declara; la evaluación, la
ganancia, los cortes, la corrida mensual y el seguimiento SHALL seguir viendo a esos clientes como CONTINUA.

#### Scenario: Cliente que se va al tercer mes
- **WHEN** un cliente del mes M está en M+1 y en M+2 y falta en M+3
- **THEN** su clase ternaria en M es CONTINUA y su etiqueta para entrenar, si el catálogo declara BAJA+3, es BAJA+3

#### Scenario: Cliente que vuelve y se va
- **WHEN** un cliente del mes M falta en M+1, está en M+2 y falta en M+3
- **THEN** su clase en M es CONTINUA y no es BAJA+3

#### Scenario: Evaluación de un modelo entrenado con BAJA+3
- **WHEN** se mide la ganancia o se elige el corte de un modelo entrenado con BAJA+3 en un mes de desarrollo
- **THEN** los clientes de ese mes que se irían al tercer mes cuentan como CONTINUA, igual que para cualquier otro
  modelo

#### Scenario: BAJA+3 madura en M+3
- **WHEN** del mes M se recibieron M+1 y M+2 pero no M+3
- **THEN** M no tiene etiqueta BAJA+3 y no puede usarse como mes con BAJA+3 para entrenar

#### Scenario: Dos cálculos de la etiqueta que coinciden
- **WHEN** se genera la etiqueta BAJA+3 de un mes
- **THEN** dos cálculos independientes de la regla dan las mismas filas, todas son CONTINUA en la clase ternaria, y
  cada BAJA+3 de M es BAJA+2 en M+1 cuando M+1 tiene clase
