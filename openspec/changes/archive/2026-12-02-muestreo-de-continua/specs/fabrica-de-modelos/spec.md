# Spec Delta

## ADDED Requirements

### Requirement: Muestreo de CONTINUA declarado en el catálogo
La fábrica SHALL poder entrenar cada estrategia con todas las filas BAJA+1 y BAJA+2 del entrenamiento y una fracción f
de las filas CONTINUA, con peso 1/f en las CONTINUA conservadas, cuando el catálogo lo declara para esa estrategia. El
catálogo SHALL indicar, por estrategia, la fracción, el peso y de dónde sale la muestra; una estrategia que no lo
declara SHALL entrenarse con todas las filas, igual que antes de este requisito.

#### Scenario: Estrategia con muestreo
- **WHEN** la fábrica entrena una estrategia cuyo catálogo declara una fracción f de CONTINUA
- **THEN** cada modelo ve todas las BAJA+1 y BAJA+2 del entrenamiento y una fracción f de las CONTINUA, y la suma de
  los pesos de las CONTINUA conservadas difiere de la cantidad de CONTINUA del entrenamiento en menos de una fila de
  peso 1/f

#### Scenario: Catálogo sin muestreo
- **WHEN** la fábrica entrena un catálogo que no declara muestreo (por ejemplo, el de la clase)
- **THEN** obtiene los mismos modelos, con la misma huella, que antes de que existiera el muestreo

#### Scenario: Muestreo visible en el catálogo
- **WHEN** se consulta una estrategia del catálogo
- **THEN** el catálogo dice si se entrenó con muestreo de CONTINUA, con qué fracción y peso, y que la muestra de cada
  modelo sale de su semilla

### Requirement: Muestra derivada de la semilla
La muestra de CONTINUA de cada modelo SHALL depender solo de la semilla del modelo, de la fracción y del orden de las
filas del entrenamiento (por mes y cliente), de modo que dos fábricas con los mismos datos elijan las mismas filas, y
modelos con semillas distintas vean muestras distintas.

#### Scenario: Dos fábricas, la misma muestra
- **WHEN** dos máquinas fabrican el mismo modelo de una estrategia con muestreo a partir del dataset del curso
- **THEN** los dos modelos se entrenan con las mismas filas y los mismos pesos

#### Scenario: Semillas distintas
- **WHEN** se fabrican dos modelos de la misma estrategia con semillas distintas
- **THEN** sus muestras de CONTINUA son distintas y las BAJA+1 y BAJA+2 son las mismas en los dos

#### Scenario: Fábrica reanudada
- **WHEN** la fábrica se interrumpe y se retoma con una estrategia con muestreo
- **THEN** los modelos que faltaban se entrenan con la misma muestra que habrían tenido sin la interrupción

### Requirement: Muestreo solo al entrenar
El muestreo de CONTINUA SHALL existir solo en la fábrica: la corrida mensual SHALL puntuar a todos los clientes del mes
con los modelos del catálogo, igual que con un catálogo sin muestreo.

#### Scenario: Mes procesado con un catálogo con muestreo
- **WHEN** la corrida mensual procesa un mes con un catálogo cuyas estrategias se entrenaron con muestreo
- **THEN** la salida tiene una fila por cliente del mes, y la corrida no lee ni aplica la fracción de CONTINUA
