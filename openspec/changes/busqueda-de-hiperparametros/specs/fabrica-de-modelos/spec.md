# Spec Delta

## ADDED Requirements

### Requirement: Origen de los hiperparámetros declarado
El catálogo SHALL decir, para cada estrategia, de dónde salieron sus hiperparámetros y su cantidad de rondas: sin
búsqueda, de una curva de rondas o de una búsqueda, y en los dos últimos casos con qué meses se eligieron y qué
resultado versionado lo respalda. Una estrategia que no lo declara SHALL entrenarse igual que antes de este requisito.

#### Scenario: Catálogo de la clase
- **WHEN** se fabrica el catálogo de la clase, que no declara origen
- **THEN** los modelos tienen la misma huella que antes de este requisito

#### Scenario: Binario elegido por la búsqueda
- **WHEN** se consulta el catálogo de un brazo cuyo binario salió de la búsqueda
- **THEN** dice los hiperparámetros, las rondas, la prueba del estudio de la que salieron, los meses de búsqueda y el
  archivo de resultados con su huella, y el multiclase figura sin búsqueda

### Requirement: Búsqueda solo con los meses de búsqueda
La búsqueda de hiperparámetros y las curvas de rondas SHALL usar solo meses de 2019 y SHALL leer la clase únicamente
de los pliegues declarados como de búsqueda (validación 201906 y 201907 y sus entrenamientos). Los pliegues de
confirmación (validación 201908 y 201909) SHALL quedar fuera de su alcance.

#### Scenario: Intento de leer un mes de confirmación
- **WHEN** la búsqueda o una curva de rondas pide la clase de 201908 o de 201909
- **THEN** termina con error antes de leer ningún dato y nombra el mes

#### Scenario: Mes reservado
- **WHEN** la búsqueda pide 201910 o un mes de 2020
- **THEN** termina con error antes de leer ningún dato

#### Scenario: Semillas de la búsqueda
- **WHEN** se corre una curva o una prueba del estudio
- **THEN** sus semillas no están entre las 20 de los brazos ni entre las 60 de la referencia

### Requirement: Rondas elegidas con una curva
La cantidad de rondas SHALL elegirse con la curva de la métrica de banda según los primeros k árboles de los mismos
modelos, sin entrenar un modelo por cada cantidad, con una grilla y una regla de elección escritas antes de mirar la
curva.

#### Scenario: Curva igual a entrenar menos rondas
- **WHEN** se calcula la métrica con los primeros k árboles de un modelo de más rondas
- **THEN** es la misma que la de un modelo entrenado con k rondas y la misma semilla

#### Scenario: Empate
- **WHEN** dos cantidades de rondas de la grilla dan la misma suma de la métrica
- **THEN** se elige la menor

#### Scenario: Ninguna cantidad supera a la vigente
- **WHEN** la cantidad de rondas elegida es la del catálogo vigente
- **THEN** no se arma un brazo de rondas y el resultado lo dice

### Requirement: Búsqueda acotada y reanudable
La búsqueda SHALL tener un espacio, una cantidad máxima de pruebas y un tiempo máximo declarados antes de empezar, y
SHALL terminar con lo que ocurra primero. Interrumpida y vuelta a lanzar, SHALL continuar sin repetir las pruebas
terminadas. El estudio completo SHALL quedar versionado como resultado, con todas sus pruebas y no solo la elegida.

#### Scenario: Corte a mitad del estudio
- **WHEN** la búsqueda se interrumpe después de 25 pruebas y se vuelve a lanzar
- **THEN** sigue desde la prueba 26 y las 25 primeras conservan su valor

#### Scenario: Tope de tiempo
- **WHEN** se cumple el tiempo máximo antes de llegar a la cantidad máxima de pruebas
- **THEN** la búsqueda no empieza otra prueba y elige entre las terminadas

#### Scenario: Prueba inicial con los hiperparámetros vigentes
- **WHEN** empieza un estudio nuevo
- **THEN** su primera prueba usa los hiperparámetros del catálogo vigente, para que la elegida se compare con ellos
  dentro del mismo estudio

#### Scenario: La mejor prueba es la vigente
- **WHEN** ninguna prueba supera a la de los hiperparámetros vigentes
- **THEN** no se arma un brazo de búsqueda y el resultado lo dice

### Requirement: Muestra de la búsqueda solo para buscar
La búsqueda SHALL poder entrenar sus pruebas con una muestra uniforme de las filas de entrenamiento, la misma para
todas las pruebas, y SHALL validar siempre con el mes completo. Los modelos de un brazo y del catálogo SHALL entrenarse
con el régimen del catálogo, no con la muestra de la búsqueda.

#### Scenario: Misma muestra en todas las pruebas
- **WHEN** se corren dos pruebas del mismo estudio
- **THEN** entrenan con las mismas filas

#### Scenario: Brazo de la búsqueda
- **WHEN** se fabrica el brazo con la configuración elegida
- **THEN** sus modelos se entrenan con todas las filas de cada pliegue

### Requirement: Una configuración por etapa
De la curva de rondas y de la búsqueda SHALL salir, como máximo, un brazo de cada una, con una sola configuración,
escrita en el protocolo antes de fabricarlo. Después de ver su medición, el sistema de trabajo SHALL NOT confirmar
otra configuración del mismo estudio.

#### Scenario: Brazo que no mejora
- **WHEN** el brazo de la búsqueda no cumple la regla
- **THEN** se registra como no adoptado y la segunda mejor prueba no se fabrica
