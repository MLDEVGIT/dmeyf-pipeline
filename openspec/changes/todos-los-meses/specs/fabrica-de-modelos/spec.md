# Spec Delta

## MODIFIED Requirements

### Requirement: Meses permitidos para definir modelos
La fábrica SHALL usar solo los meses 201901–201912 para elegir hiperparámetros, variables, estrategias, recetas de
reajuste y políticas de corte, con BAJA+2 definida hasta 201910, y SHALL poder entrenar con cualquier mes de
201903–201910: ningún mes de 2019 queda reservado. La única excepción al uso de meses posteriores para entrenar SHALL
ser el reajuste de la corrida mensual, que aplica una receta ya fijada a los meses que llegan y no elige nada; la
fábrica SHALL seguir rechazando esos meses.

#### Scenario: Intento de usar 2020
- **WHEN** se configura la fábrica con un mes posterior a 201912
- **THEN** la fábrica termina con error antes de entrenar

#### Scenario: Roles de los meses declarados
- **WHEN** termina una corrida de la fábrica
- **THEN** el catálogo indica qué meses se usaron para entrenar y cuáles para elegir (hiperparámetros y cortes)

#### Scenario: Catálogo con toda la clase de 2019
- **WHEN** se fabrica un catálogo con los meses 201903–201910
- **THEN** los modelos se entrenan con esos ocho meses, la clase de 201907 y la de 201910 salen de sus archivos aparte,
  y el manifiesto dice 201903–201910

#### Scenario: Mes de la evaluación final bloqueado
- **WHEN** un experimento o la fábrica piden la clase de 201910, desde la decisión del 7-dic
- **THEN** la leen de su archivo aparte, porque ningún mes de 2019 queda reservado para una evaluación final; pedir la
  clase de 201911 o de 201912 para entrenar o validar sigue terminando con error antes de entrenar

#### Scenario: Reajuste de la corrida con meses de 2020
- **WHEN** la corrida mensual procesa 202003 con un catálogo con estrategia de reajuste
- **THEN** el reajuste entrena con meses de la ventana posteriores a 201912 aplicando la receta sin cambios, y la
  fábrica, configurada con esos mismos meses, sigue terminando con error

#### Scenario: Receta definida con 2019
- **WHEN** se cambia un campo de la receta de reajuste
- **THEN** el catálogo cita como fuente un resultado calculado solo con meses de 2019, o una medición de tiempo

### Requirement: Receta de reajuste en el catálogo
El catálogo SHALL poder declarar una estrategia de reajuste: sin modelos propios, con una receta que fija los
hiperparámetros, las rondas, las semillas, la ventana de meses (primer mes, máximo de meses o ninguno, y último mes
M−2), el muestreo de CONTINUA y el plazo, y con una política de corte. La receta SHALL definirse solo con meses de
2019 y SHALL citar la medición que la respalda. Cuando el reajuste tiene una sustituta estática, la receta SHALL ser la
de la sustituta (hiperparámetros, rondas y muestreo) y sus semillas las primeras de la sustituta; sin sustituta, y sin
otra decisión medida, la receta SHALL entrenar con todas las filas, sin muestreo de CONTINUA.

#### Scenario: Receta completa
- **WHEN** se consulta la estrategia de reajuste de un catálogo
- **THEN** el catálogo dice sus hiperparámetros, rondas, semillas, ventana, muestreo, plazo, el tiempo medido en la VM
  y de dónde sale cada uno

#### Scenario: Receta incompleta
- **WHEN** se arma o se carga un catálogo cuya estrategia de reajuste no trae alguno de esos campos
- **THEN** se rechaza y el mensaje nombra el campo que falta

#### Scenario: Corte heredado
- **WHEN** la estrategia de reajuste usa el corte de la estrategia estática del mismo objetivo
- **THEN** el catálogo dice de qué estrategia lo hereda y que no se volvió a derivar para el reajuste

#### Scenario: Estrategias estáticas sin cambios
- **WHEN** se agrega una estrategia de reajuste a un catálogo publicado
- **THEN** las estrategias estáticas conservan sus archivos, sus huellas y sus cortes

#### Scenario: Ventana sin tope
- **WHEN** la receta declara primer mes 201903 y ningún máximo de meses
- **THEN** la ventana de cada mes M es 201903…M−2 entera

#### Scenario: Receta distinta de la sustituta
- **WHEN** un reajuste con sustituta declara otros hiperparámetros, otras rondas, otro muestreo o semillas que no son
  las primeras de la sustituta
- **THEN** el catálogo se rechaza y el mensaje dice qué campo difiere

## ADDED Requirements

### Requirement: Reajuste recomendado con sustituta estática
El catálogo SHALL poder declarar como recomendada una estrategia de reajuste solo si nombra una sustituta: una
estrategia estática del mismo objetivo y la misma receta, que es la primera alternativa. El reajuste SHALL heredar el
corte de la sustituta. Un catálogo con el reajuste recomendado sin sustituta, con una sustituta que es otro reajuste o
que no es la primera alternativa SHALL rechazarse antes de puntuar.

#### Scenario: Catálogo con reajuste recomendado
- **WHEN** se valida un catálogo cuya recomendada es un reajuste con la receta y las primeras semillas de su sustituta
  estática, puesta como primera alternativa
- **THEN** el catálogo valida y dice qué estrategia es la sustituta y de dónde hereda el corte

#### Scenario: Reajuste recomendado sin sustituta
- **WHEN** se valida un catálogo cuya recomendada es un reajuste sin sustituta
- **THEN** se rechaza y el mensaje lo dice

#### Scenario: Catálogos con el reajuste alternativo
- **WHEN** se valida un catálogo con el reajuste como alternativa, como `cf01_rj`
- **THEN** valida como antes de este requisito

### Requirement: Catálogo sin validación posterior declarado
Un catálogo publicado entrenado con un mes después del cual no queda ningún mes de 2019 con clase SHALL declarar que
no tiene validación propia, de qué receta medida con pliegues sale, qué evidencia descriptiva lo acompaña y que sus
cortes son heredados de un catálogo que sí se midió.

#### Scenario: Catálogo de 201903–201910
- **WHEN** se consulta el catálogo estático entrenado con 201903–201910
- **THEN** dice que no se validó en 2019, la receta y la medición de pliegues de las que sale, la evidencia descriptiva
  de ventanas y de qué catálogo hereda cada corte
