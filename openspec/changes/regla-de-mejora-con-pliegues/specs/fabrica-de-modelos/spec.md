# Spec Delta

## ADDED Requirements

### Requirement: Catálogo entrenado en otra ventana de meses
La fábrica SHALL poder entrenar las estrategias de un catálogo con una ventana de meses distinta de la publicada, solo
uno de sus objetivos y con semillas adicionales a las del catálogo, dejando en el manifiesto los meses usados. Esa
variante SHALL quedar en la carpeta que se le indica y la fábrica SHALL negarse a subirla al lugar del catálogo
publicado.

#### Scenario: Ventana de un pliegue
- **WHEN** se fabrica el binario de un catálogo con los meses 201903–201904
- **THEN** los modelos se entrenan solo con esos meses y el manifiesto dice 201903–201904

#### Scenario: Semillas adicionales
- **WHEN** se piden 40 semillas adicionales para un catálogo de 20
- **THEN** la fábrica entrena 60 modelos, los 20 del catálogo y 40 con las semillas siguientes a la última, y los que
  ya estaban en la carpeta no se reentrenan

#### Scenario: Intento de subir una variante
- **WHEN** se pide subir al bucket un catálogo fabricado con otra ventana, un solo objetivo o semillas adicionales
- **THEN** la fábrica termina con error antes de entrenar

#### Scenario: Carpeta con modelos de otra ventana
- **WHEN** se fabrica una ventana en una carpeta que ya tiene modelos de ese catálogo entrenados con otra
- **THEN** la fábrica termina con error antes de entrenar o reanudar, en vez de rotular esos modelos con la ventana nueva

#### Scenario: Carpeta de otro catálogo o receta cambiada
- **WHEN** se fabrica una variante en una carpeta marcada con otro catálogo, o con el mismo después de que cambió
- **THEN** la fábrica termina con error antes de entrenar o reanudar

#### Scenario: Modelos publicados copiados a un pliegue
- **WHEN** se preparan los modelos publicados de un catálogo para el pliegue cuyo train es el publicado
- **THEN** se copian solo los modelos de ese catálogo y objetivo, cada uno con la huella del catálogo versionado, y
  ningún manifiesto; si uno falta o no coincide, termina con error

#### Scenario: Catálogo sin variantes
- **WHEN** se fabrica un catálogo sin pedir otra ventana, objetivo ni semillas adicionales
- **THEN** los modelos tienen la misma huella que antes de este requisito

### Requirement: Lo aprendido del entrenamiento sigue a la ventana
Cuando la ventana de meses no es la publicada, lo que el catálogo declara en función del entrenamiento SHALL rehacerse
para esa ventana: el relleno de faltantes se aprende con sus meses, y BAJA+3 la llevan solo los meses declarados cuya
etiqueta no pasa del último mes de la ventana más dos.

#### Scenario: BAJA+3 en una ventana corta
- **WHEN** se fabrica con 201903–201904 un catálogo que declara BAJA+3 en 201903–201905
- **THEN** solo 201903 lleva BAJA+3, porque la etiqueta de 201904 necesita 201907

#### Scenario: Ventana sin ningún mes con BAJA+3
- **WHEN** ningún mes declarado puede llevar BAJA+3 en la ventana pedida
- **THEN** la fábrica termina con error antes de entrenar
