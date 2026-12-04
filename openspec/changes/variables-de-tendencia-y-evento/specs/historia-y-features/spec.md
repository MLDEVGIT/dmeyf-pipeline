# Spec Delta

## ADDED Requirements

### Requirement: Bloques de variables declarados en el catálogo
El sistema SHALL poder agregar a las variables de un mes bloques adicionales (tendencia, razones del mes y evento) que
el catálogo declara, con una única definición usada por la fábrica de modelos, la medición de mejoras y la corrida
mensual. Un catálogo que no declara bloques SHALL producir exactamente las variables de antes de este requisito.

#### Scenario: Catálogo sin bloques
- **WHEN** se calculan las variables de un mes con el catálogo de la clase, que no declara bloques
- **THEN** los nombres, el orden, los tipos y los valores son los de antes de este requisito

#### Scenario: Igualdad entre fábrica y corrida con un bloque
- **WHEN** se calculan las variables de un mes de 2019 con un catálogo que declara un bloque, por el camino de la
  fábrica y por el de la corrida mensual
- **THEN** los dos resultados son iguales valor por valor, con los nombres, el orden y los tipos que declara el
  catálogo

#### Scenario: Bloque desconocido
- **WHEN** el catálogo declara un bloque que no existe
- **THEN** la fábrica y la corrida terminan con error antes de calcular variables y nombran el bloque

### Requirement: Ventana por meses de calendario
Las variables de los bloques de tendencia y de evento del mes M SHALL calcularse con los valores del cliente en los
meses de calendario M−3, M−2, M−1 y M, ya tratados (variables rotas, limpieza y relleno). Un mes en que el cliente no
estuvo SHALL contar como faltante y no reemplazarse por una observación más vieja.

#### Scenario: Ventana que cruza el cambio de año
- **WHEN** se calculan las variables de 202002
- **THEN** la ventana es 201911, 201912, 202001 y 202002

#### Scenario: Cliente con un mes salteado en la ventana
- **WHEN** un cliente estuvo en M−3, M−2 y M pero no en M−1
- **THEN** sus variables de ventana usan tres puntos, con M−1 faltante, y no toman M−4 en su lugar

#### Scenario: Solo meses anteriores
- **WHEN** se calculan las variables del mes M con la historia hasta M y, aparte, con la historia hasta meses
  posteriores
- **THEN** las variables de M son idénticas

### Requirement: Tendencia de cuatro meses
Con el bloque de tendencia, cada variable original SHALL tener una variable más: la pendiente de la recta de mínimos
cuadrados de sus valores en la ventana contra el mes, en unidades de cambio por mes, calculada con los puntos no
faltantes. Con menos de tres puntos la pendiente SHALL ser faltante.

#### Scenario: Cuatro puntos
- **WHEN** una variable vale 10, 20, 30 y 40 en M−3, M−2, M−1 y M
- **THEN** su tendencia en M es 10

#### Scenario: Tres puntos
- **WHEN** un cliente tiene la variable en M−2, M−1 y M pero no estuvo en M−3
- **THEN** su tendencia es la mitad de la diferencia entre M y M−2

#### Scenario: Menos de tres puntos
- **WHEN** un cliente tiene la variable solo en M−1 y M
- **THEN** su tendencia es faltante y el cliente recibe puntaje igual que el resto

#### Scenario: Mismo resultado en dos entornos
- **WHEN** se calcula la tendencia de un mes en dos máquinas o con distinta cantidad de hilos
- **THEN** los valores son idénticos bit a bit

### Requirement: Razones del mes
Con el bloque de razones, el sistema SHALL agregar a las variables del mes las sumas y los cocientes que lista el
protocolo del experimento, calculados solo con columnas de ese mes después de los tratamientos, y SHALL calcular sus
lags y deltas igual que los de una variable original. Una suma SHALL tomar como cero un sumando faltante y ser faltante
si faltan todos; un cociente SHALL ser faltante si su denominador es faltante, cero o negativo.

#### Scenario: Cliente con una sola tarjeta
- **WHEN** un cliente tiene saldo en Visa y las columnas de Master faltantes
- **THEN** la suma de saldos de tarjetas es el saldo de Visa

#### Scenario: Denominador en cero
- **WHEN** el límite de compra total de un cliente es cero
- **THEN** sus cocientes sobre el límite son faltantes, sin error ni infinitos

#### Scenario: Lag de una razón
- **WHEN** se calculan las variables de M con el bloque de razones
- **THEN** el lag 1 de cada razón es su valor en la observación anterior del cliente, y el delta 1, la diferencia

### Requirement: Señales de evento acotadas a la ventana
Con el bloque de evento, para cada variable de actividad que lista el protocolo el sistema SHALL calcular cuántos meses
de la ventana estuvo en cero y cuántos meses pasaron desde el último mes con valor positivo, y para cada cliente en
cuántos meses de la ventana estuvo. Los valores posibles SHALL ser los mismos cualquiera sea el largo de la historia.

#### Scenario: Actividad en el mes
- **WHEN** la variable es positiva en M
- **THEN** los meses desde la última actividad son 0

#### Scenario: Sin actividad en la ventana
- **WHEN** la variable no es positiva en ninguno de los cuatro meses, aunque lo haya sido antes
- **THEN** los meses desde la última actividad son 4

#### Scenario: Cliente nuevo
- **WHEN** un cliente aparece por primera vez en M
- **THEN** sus meses presentes en la ventana son 1 y sus conteos se calculan solo con M

### Requirement: Tiempo de las variables de ventana
El cálculo de los bloques SHALL leer solo los cuatro meses de la ventana, de modo que su duración no crezca con la
cantidad de meses de la historia, y la corrida mensual con un catálogo que los declara SHALL seguir dentro del límite
de tiempo de la consigna.

#### Scenario: Catálogo con bloques contra el límite
- **WHEN** se adopta un catálogo que declara bloques
- **THEN** su mes más largo medido en una `n2-highmem-8` tarda menos de 15 minutos y queda escrito cuánto le sobra
