# Spec Delta

## ADDED Requirements

### Requirement: BAJA+3 como positiva en el binario
La fábrica SHALL poder entrenar el binario con las filas BAJA+3 como positivas, a un peso propio, cuando el catálogo
lo declara para esa estrategia junto a los meses que la llevan. Una estrategia que no lo declara SHALL entrenarse igual
que antes de este requisito, y un objetivo que no es binario SHALL rechazarlo.

#### Scenario: Binario con BAJA+3 a peso 0,25
- **WHEN** la fábrica entrena un binario cuyo catálogo declara BAJA+3 a peso 0,25 en 201903–201905
- **THEN** cada modelo se entrena con todas las filas de 201903–201906; las BAJA+3 de 201903–201905 son positivas con
  peso 0,25, las demás filas tienen la etiqueta y el peso de siempre, y la etiqueta y el peso que usa el entrenamiento
  son esos (no solo los declarados)

#### Scenario: Catálogo sin BAJA+3
- **WHEN** la fábrica entrena un catálogo que no declara BAJA+3 (por ejemplo, el de la clase)
- **THEN** no lee la etiqueta BAJA+3 y obtiene los mismos modelos, con la misma huella, que antes de este requisito

#### Scenario: BAJA+3 declarada en el multiclase
- **WHEN** el catálogo declara BAJA+3 en una estrategia multiclase
- **THEN** la fábrica termina con error antes de entrenar y nombra la estrategia

#### Scenario: BAJA+3 con muestreo de CONTINUA
- **WHEN** una estrategia declara BAJA+3 y muestreo de CONTINUA con fracción f
- **THEN** todas las filas BAJA+3 se conservan, como las bajas, con su peso de BAJA+3, y la fracción f se aplica solo
  a las demás CONTINUA

#### Scenario: Etiqueta BAJA+3 que no coincide
- **WHEN** la etiqueta BAJA+3 disponible no tiene la huella que declara el catálogo
- **THEN** la fábrica termina con error antes de entrenar

### Requirement: Meses con BAJA+3 dentro del horizonte del entrenamiento
La etiqueta BAJA+3 de un mes de entrenamiento SHALL necesitar solo meses que ya alcanza la clase ternaria del último
mes de entrenamiento, de modo que el entrenamiento no mire más allá de lo que mira sin BAJA+3. Con train 201903–201906,
SHALL llevar BAJA+3 solo 201903–201905; 201906 SHALL quedar con la clase vigente.

#### Scenario: Catálogo que declara BAJA+3 en 201906
- **WHEN** un catálogo con train 201903–201906 declara BAJA+3 en 201906
- **THEN** la fábrica termina con error antes de entrenar, porque esa etiqueta necesita 201909

#### Scenario: Meses visibles en el catálogo
- **WHEN** se consulta una estrategia con BAJA+3
- **THEN** el catálogo y el manifiesto de la fábrica dicen su peso, los meses que la llevan, cuántas filas BAJA+3 hay
  por mes y la huella de la etiqueta usada

## MODIFIED Requirements

### Requirement: Estrategias estáticas
La fábrica SHALL producir al menos dos estrategias estáticas con objetivos distintos, cada una un ensamble de modelos
con distintas semillas, entrenado con meses de 2019 que tienen clase, que la corrida mensual aplica sin modificar; el
catálogo SHALL indicar cuál es la recomendada y qué significa el puntaje de cada una.

#### Scenario: Ensamble por semillas
- **WHEN** se entrena una estrategia con N semillas
- **THEN** el catálogo contiene N modelos y el puntaje de la estrategia es el promedio de los N

#### Scenario: Significado del puntaje
- **WHEN** se consulta una estrategia del catálogo
- **THEN** el catálogo dice qué es su puntaje (la probabilidad de irse en uno o dos meses, la de irse en dos meses, o
  el puntaje de un objetivo con pesos por clase, nombrando los pesos) y si es la recomendada o la alternativa

#### Scenario: Puntaje de un objetivo con pesos
- **WHEN** una estrategia se entrena con pesos por clase distintos de 1
- **THEN** el catálogo no describe su puntaje como una probabilidad de irse, sino como un puntaje para ordenar
  clientes, con los pesos con que se entrenó

#### Scenario: Puntaje de un objetivo con BAJA+3
- **WHEN** una estrategia se entrena con BAJA+3 como positiva
- **THEN** el catálogo describe su puntaje como un puntaje para ordenar clientes que incluye las bajas al tercer mes,
  con el peso de BAJA+3, los meses que la llevan y el peso de las demás clases
