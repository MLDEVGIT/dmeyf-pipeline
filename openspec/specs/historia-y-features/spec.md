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

### Requirement: Variables de los meses de la ventana disponibles
Cuando el catálogo trae una estrategia de reajuste, el sistema SHALL conservar las variables calculadas de cada mes
procesado y SHALL calcular, al preparar la carpeta de ejecución y con la misma definición, las de los meses anteriores
que una ventana de reajuste puede necesitar (desde el primer mes de la receta, o los del máximo de meses si lo
declara), de modo que el reajuste lea las variables de su ventana sin recalcularlas. Con un catálogo sin reajuste la
carpeta SHALL quedar como antes.

#### Scenario: Mes procesado
- **WHEN** termina la corrida del mes M con un catálogo con reajuste
- **THEN** las variables de M quedan guardadas donde las va a leer el reajuste de los meses siguientes

#### Scenario: Catálogo sin reajuste
- **WHEN** se prepara una carpeta y se procesa un mes con un catálogo sin estrategia de reajuste
- **THEN** no se guardan variables aparte ni modelos reajustados, y el diagnóstico del mes es el de siempre

#### Scenario: Meses anteriores al primero
- **WHEN** se prepara una carpeta cuyo primer mes a procesar es 202001, con un catálogo de ventana máxima de cinco meses
- **THEN** quedan guardadas las variables de 201907–201912, calculadas con el tratamiento que declara el catálogo

#### Scenario: Meses anteriores al primero sin máximo de meses
- **WHEN** se prepara una carpeta cuyo primer mes a procesar es 202001, con un catálogo de ventana desde 201903 sin
  máximo
- **THEN** quedan guardadas las variables de 201903–201912, calculadas con el tratamiento que declara el catálogo

#### Scenario: Guardadas igual que recalculadas
- **WHEN** se comparan las variables guardadas de un mes con las que da calcularlo otra vez con la historia hasta un
  mes posterior
- **THEN** son iguales valor por valor

#### Scenario: Falta un mes de la ventana
- **WHEN** el reajuste no encuentra las variables de un mes de su ventana
- **THEN** no las recalcula: la estrategia queda no disponible para el mes y el motivo nombra el mes que falta

### Requirement: Etiqueta del reajuste con la regla única
La etiqueta con que la corrida reentrena SHALL salir de la misma regla de clases que usan el entrenamiento, la
evaluación y el seguimiento, calculada con los meses presentes en la historia: en un binario, un cliente del mes t es
positivo si no está en t+2.

#### Scenario: Igual al target de 2019
- **WHEN** se calcula la etiqueta de un mes de 2019 por el camino de la corrida
- **THEN** coincide, cliente por cliente, con la del target versión 2 que usa la fábrica

#### Scenario: Cliente que vuelve
- **WHEN** un cliente del mes t falta en t+1 y vuelve en t+2
- **THEN** su etiqueta en t es negativa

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
