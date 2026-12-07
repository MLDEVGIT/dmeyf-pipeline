# calidad-de-datos Specification

## Purpose
Detecta las variables que llegan rotas en un mes (por ejemplo, todas en cero) o que cambian de régimen, las trata de
la misma manera en la historia y en los meses nuevos, y deja evidencia para que el reporte lo muestre.

## Requirements

### Requirement: Detección de variables rotas
El sistema SHALL medir, para cada variable de cada mes, la proporción de ceros y de faltantes, y SHALL marcar la
variable como rota en ese mes cuando esas proporciones se apartan de las de sus meses anteriores más allá de umbrales
configurados.

#### Scenario: Variable toda en cero
- **WHEN** una variable que en los meses anteriores tenía menos del 95 % de ceros llega con más del 99,9 % de ceros
- **THEN** queda marcada como rota en ese mes

#### Scenario: Variable que siempre fue casi toda cero
- **WHEN** una variable llega casi toda en cero y en sus meses anteriores también lo estaba
- **THEN** no se marca como rota

#### Scenario: Meses conocidos de la historia
- **WHEN** se corre la detección sobre la historia de 2019
- **THEN** quedan marcadas las variables de rentabilidad y comisiones de 201905 y de 201910

### Requirement: Umbrales fijados con 2019
El sistema SHALL tomar los umbrales de detección de una configuración versionada, definida solo con los meses
201901–201912.

#### Scenario: Umbrales versionados
- **WHEN** se consulta qué umbrales usó una corrida
- **THEN** el registro indica la versión de la configuración y esa configuración está en el repositorio

### Requirement: Tratamiento de variables rotas
El sistema SHALL aplicar a los valores de una variable rota, en el mes en que está rota y antes de calcular las
variables derivadas, un único tratamiento (reemplazarlos por faltante o por el último valor conocido del cliente),
elegido con meses de 2019, y SHALL aplicar el mismo tratamiento a la historia que usa la fábrica de modelos. Las
variables de ventana (tendencia y evento) SHALL calcularse con ese valor tratado en todos los meses de su ventana.

#### Scenario: Derivadas de una variable rota
- **WHEN** una variable está rota en el mes M
- **THEN** su valor en M y sus variables históricas en M+1 y M+2 que dependen de M se calculan con el valor tratado,
  no con el cero que llegó

#### Scenario: Mismo tratamiento en entrenamiento
- **WHEN** la fábrica de modelos arma el conjunto de entrenamiento con un mes que tiene variables rotas
- **THEN** esas variables figuran tratadas en ese mes, igual que en la corrida mensual

#### Scenario: El mes anterior también está roto
- **WHEN** una variable está rota en M y también lo estaba en M−1
- **THEN** el tratamiento no toma como valor conocido el de un mes roto

#### Scenario: Tratamiento elegido con 2019
- **WHEN** se consulta por qué se aplica ese tratamiento y no otro
- **THEN** hay un experimento versionado que inyecta variables rotas en meses de 2019, compara no tratar, faltante y
  último valor, y tiene la regla de decisión escrita antes de correrlo

#### Scenario: Ventana que incluye un mes roto
- **WHEN** una variable estuvo rota en M y se calculan las variables de ventana de M+3 con un catálogo que declara
  tendencia o evento
- **THEN** el punto de M entra en la ventana con su valor tratado (o no entra, si el tratamiento lo dejó faltante), y
  nunca con el cero que llegó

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

### Requirement: Cambio de régimen
El sistema SHALL distinguir una variable rota en meses aislados de una que queda en el estado nuevo durante varios
meses seguidos, y SHALL marcar a esta última como cambio de régimen.

#### Scenario: Variable que queda en cero
- **WHEN** una variable lleva tres meses seguidos marcada como rota
- **THEN** pasa a figurar como cambio de régimen, deja de arrastrarse un valor anterior y el reporte la lista aparte

### Requirement: Evidencia por variable y mes
El sistema SHALL guardar, para cada variable y mes procesado, la proporción de ceros, la proporción de faltantes, una
medida de corrimiento de la distribución respecto de los meses de referencia y la decisión tomada.

#### Scenario: Consulta de un mes
- **WHEN** se consulta la calidad de datos de un mes procesado
- **THEN** hay una fila por variable con sus proporciones, su corrimiento y si fue tratada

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

### Requirement: Faltantes comunes separados de variables rotas
El sistema SHALL aplicar primero el tratamiento de variables rotas, después la limpieza que declare el catálogo y al
final el relleno de faltantes comunes. El relleno SHALL dejar como están las celdas que reemplazó el tratamiento de
rotas o la limpieza, y SHALL no tomarlas como valor conocido.

#### Scenario: Faltante que deja el tratamiento de rotas
- **WHEN** una variable está rota en M y el tratamiento de rotas la deja faltante (sin valor anterior válido, o por
  cambio de régimen)
- **THEN** el relleno no la completa con un valor más viejo y queda faltante

#### Scenario: Faltante común después de un mes roto
- **WHEN** una variable llega faltante en M sin estar rota, y en M−1 estaba rota
- **THEN** el relleno toma el valor del mes anterior más reciente en que no estaba rota y estaba observada, no el que
  llegó ni el tratado de M−1

#### Scenario: Faltante que deja la limpieza
- **WHEN** el catálogo declara un cambio de definición y la limpieza pone una variable en faltante en los meses
  anteriores al cambio
- **THEN** el relleno no la completa: el faltante significa «todavía no se medía así»

#### Scenario: Calidad del mes con relleno
- **WHEN** se consulta la calidad de datos de un mes procesado con un catálogo con relleno
- **THEN** el registro del mes dice qué relleno se aplicó y cuántas celdas se rellenaron, aparte de las variables
  rotas y su tratamiento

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
