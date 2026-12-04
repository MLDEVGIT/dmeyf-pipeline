# Spec Delta

## Purpose

Define cómo se decide, solo con meses de 2019, si un cambio mejora al catálogo de referencia: en qué meses se mide,
con qué métrica, contra qué ruido y con qué regla. Este delta agrega lo que hace falta cuando la referencia cambia.

## ADDED Requirements

### Requirement: Referencia que cambia al adoptar un brazo
Cuando más de un brazo cumple la regla, la medición siguiente SHALL tomar como referencia el de mayor suma y medir los
demás encima de él, con un pool de 60 semillas de esa referencia que ningún brazo usa. El ruido y la referencia SHALL
calcularse con ese pool y no con el de la referencia anterior.

#### Scenario: Otra referencia de punta a punta
- **WHEN** se corre la medición con un catálogo distinto del vigente como referencia, con sus 20 semillas y su pool
- **THEN** el resultado trae el ruido, la referencia por pliegue y la fila 0 de ese catálogo, y los brazos se leen
  contra él

#### Scenario: Referencia que sortea filas
- **WHEN** la referencia entrena cada modelo con una muestra de filas elegida con la semilla del modelo
- **THEN** la medición comprueba que los 60 modelos del pool de cada pliegue tienen registrada su muestra y que las 60
  son distintas, y termina con error si dos coinciden o si a alguno le falta

#### Scenario: Fábrica relanzada
- **WHEN** a algún modelo del pool le falta el registro de su muestra porque la fábrica se relanzó sobre la carpeta
- **THEN** la medición termina con error, dice cuántos faltan y que el pliegue se rehace; no acepta un subconjunto

#### Scenario: Semillas del pool en todos los pliegues
- **WHEN** en cualquiera de los cuatro pliegues las semillas de la referencia o del pool no son las del protocolo o
  no están en su orden
- **THEN** la medición termina con error

### Requirement: Brazos con semillas que nadie eligió
Cuando la referencia es un brazo elegido por su resultado, los brazos SHALL usar 20 semillas que no usaron ni la
referencia ni su pool, y la referencia SHALL puntuarse además con esas mismas semillas como control nulo de los
brazos. La lectura pareada de un brazo SHALL ser contra ese control y nunca contra las semillas del catálogo de la
referencia. Ningún brazo es adoptable si alguno de los dos controles queda fuera de 2 desvíos nulos de la suma.

#### Scenario: Brazo con las semillas del catálogo de la referencia
- **WHEN** un brazo no usa exactamente las semillas del control nulo de los brazos
- **THEN** la medición termina con error y nombra el brazo y el pliegue

#### Scenario: Brazos sin su control nulo
- **WHEN** se pide puntuar brazos contra una referencia elegida sin indicar su control nulo de semillas nuevas
- **THEN** la medición termina con error antes de leer ningún dato

#### Scenario: Control nulo de los brazos fuera del ruido
- **WHEN** la referencia con las semillas de los brazos queda a más de 2 desvíos nulos de la suma del pool
- **THEN** el resultado lo dice y ningún brazo sale adoptable

### Requirement: Modelos reutilizados de otra medición
Los modelos de la referencia que otra medición ya fabricó para el mismo pliegue SHALL poder reutilizarse en vez de
volver a entrenarse, solo si cada archivo tiene la huella del manifiesto de ese pliegue y el pliegue y el catálogo son
los pedidos. Si algo no coincide, SHALL no copiarse ninguno.

#### Scenario: Modelo cambiado en la carpeta de origen
- **WHEN** un archivo de la carpeta de la otra medición no tiene la huella de su manifiesto
- **THEN** la copia termina con error, nombra el archivo y no copia nada

#### Scenario: Carpeta de otro pliegue
- **WHEN** la carpeta de origen dice otros meses de entrenamiento que los del pliegue pedido
- **THEN** la copia termina con error

### Requirement: Misma métrica que la medición anterior
Un catálogo que ya se puntuó en una medición anterior con los mismos pliegues SHALL dar la misma métrica por pliegue
al volver a puntuarse. Si no coincide, la medición SHALL terminar con error antes de escribir el resultado.

#### Scenario: Referencia nueva que fue un brazo
- **WHEN** las 20 semillas de la referencia nueva dan en algún pliegue una métrica distinta de la que tuvo como brazo
- **THEN** la medición termina con error y nombra el catálogo

#### Scenario: Falta la medición anterior
- **WHEN** el resumen de la medición anterior no trae a la referencia nueva
- **THEN** la medición termina con error al empezar, antes de bajar o puntuar ningún modelo, y dice qué resumen falta

### Requirement: Ruido de la etapa escrita
Al puntuar brazos, el ruido y la referencia recalculados SHALL ser los de la primera etapa de esa referencia, que se
escribe y se commitea antes. Si difieren o el archivo de la primera etapa no está, la medición SHALL terminar con
error.

#### Scenario: Pool cambiado entre etapas
- **WHEN** el desvío de la suma recalculado al puntuar brazos no es el del resumen de la primera etapa
- **THEN** la medición termina con error y no escribe el resultado

### Requirement: Brazo condicionado a otros
Un brazo que combina otros dos SHALL declararse de antemano con sus componentes. Solo SHALL puntuarse junto con ellos,
SHALL informar su diferencia contra el componente de mayor suma por pliegue y sumada, y SHALL ser adoptable solo si los
dos componentes mejoran y esa diferencia supera 2 desvíos nulos de la suma sin perder más de 2 en ningún pliegue.

#### Scenario: Combinado sin sus componentes
- **WHEN** se pide puntuar el brazo combinado sin sus dos componentes
- **THEN** la medición termina con error antes de leer ningún dato

#### Scenario: Un componente no mejora
- **WHEN** el combinado cumple la regla contra la referencia pero uno de sus componentes no mejora
- **THEN** el resultado lo marca como no adoptable y dice qué componente no mejoró

#### Scenario: Combinado que no agrega
- **WHEN** los dos componentes mejoran y la diferencia del combinado contra el mejor no supera 2 desvíos de la suma
- **THEN** el resultado dice que no agrega y que el candidato es el mejor componente

#### Scenario: Combinado que agrega
- **WHEN** los dos componentes mejoran, los controles nulos están dentro del ruido y el combinado supera al mejor
- **THEN** el combinado es adoptable y es el candidato

#### Scenario: Sin candidato
- **WHEN** un componente no mejora o un control nulo queda fuera del ruido
- **THEN** el resultado no nombra ningún candidato

#### Scenario: Fabricar el combinado antes de tiempo
- **WHEN** se pide fabricar el brazo combinado y el resumen escrito de la etapa anterior no dice que sus dos
  componentes mejoran
- **THEN** la fabricación termina con error antes de preparar datos, salvo que se fuerce de manera explícita

### Requirement: Catálogos puntuados solo como descripción
La medición SHALL poder puntuar, contra la referencia, catálogos declarados como descriptivos: con sus 20 semillas del
catálogo, fuera de la regla y nunca adoptables.

#### Scenario: Catálogo anterior contra la referencia nueva
- **WHEN** se puntúa como descriptivo el catálogo anterior, cuyo manifiesto de pliegue tiene además su propio pool
- **THEN** se usan solo sus 20 primeras semillas y el resultado lo informa aparte de los brazos, sin veredicto de
  adopción

### Requirement: Mediciones que no se pisan
Una medición con otra referencia SHALL escribir sus modelos y sus resúmenes en lugares propios, y la medición anterior
SHALL poder repetirse con los mismos comandos y los mismos archivos.

#### Scenario: Medición anterior sin cambios
- **WHEN** se corre la medición anterior sin indicar otra referencia
- **THEN** usa las mismas carpetas y escribe los mismos archivos que antes

#### Scenario: Otra referencia con el nombre o la carpeta de la medición anterior
- **WHEN** se indica otra referencia y el nombre del resumen o la carpeta de modelos son los de la medición anterior
- **THEN** el comando termina con error antes de hacer nada

#### Scenario: Brazo sin modelos publicados
- **WHEN** se fabrica en el pliegue de 201908 un brazo cuyo catálogo versionado no tiene huellas de modelos
- **THEN** sus modelos se entrenan en ese pliegue en vez de copiarse del catálogo publicado
