# fabrica-de-modelos Specification

## Purpose
Entrena fuera de línea, sin límite de tiempo, los modelos y las políticas de corte que después usa la corrida mensual,
y los deja en un catálogo que cualquier integrante puede descargar.

## Requirements

### Requirement: Meses permitidos para definir modelos
La fábrica SHALL usar solo los meses 201901–201912 para elegir hiperparámetros, variables, estrategias y políticas de
corte, con BAJA+2 definida hasta 201910.

#### Scenario: Intento de usar 2020
- **WHEN** se configura la fábrica con un mes posterior a 201912
- **THEN** la fábrica termina con error antes de entrenar

#### Scenario: Roles de los meses declarados
- **WHEN** termina una corrida de la fábrica
- **THEN** el catálogo indica qué meses se usaron para entrenar, cuáles para elegir (hiperparámetros y cortes) y cuál
  queda reservado para la evaluación final

#### Scenario: Mes de la evaluación final bloqueado
- **WHEN** un experimento intenta leer la clase del mes reservado para la evaluación final
- **THEN** termina con error, salvo en la evaluación final misma, que se corre una sola vez

### Requirement: Fábrica reproducible por cualquier integrante
La fábrica SHALL poder reconstruir la historia de 2019, la clase y el catálogo completo a partir del dataset del curso
con comandos documentados, sin rutas ni archivos propios de la máquina de una persona.

#### Scenario: Reentrenamiento en una VM limpia
- **WHEN** un integrante ejecuta la fábrica en una VM recién creada, con el dataset del curso
- **THEN** obtiene modelos cuyas predicciones coinciden con las del catálogo publicado, o difieren en una cantidad
  medida y anotada

### Requirement: Catálogo de modelos
La fábrica SHALL publicar cada modelo en un catálogo con un manifiesto que indica su estrategia, sus semillas, sus
hiperparámetros, los meses usados, la versión de variables, la política de corte y la huella de cada archivo.

#### Scenario: Modelo utilizable por producción
- **WHEN** la corrida mensual carga un modelo del catálogo
- **THEN** verifica la huella del archivo contra el manifiesto y falla si no coincide

#### Scenario: Catálogo descargable
- **WHEN** un integrante con una copia limpia del repo ejecuta el comando de descarga del catálogo
- **THEN** obtiene los modelos que el manifiesto del repo declara, sin reentrenar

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
  el puntaje de un objetivo con pesos por clase, nombrando los pesos) y si es la recomendada o una de las alternativas

#### Scenario: Puntaje de un objetivo con pesos
- **WHEN** una estrategia se entrena con pesos por clase distintos de 1
- **THEN** el catálogo no describe su puntaje como una probabilidad de irse, sino como un puntaje para ordenar
  clientes, con los pesos con que se entrenó

#### Scenario: Puntaje de un objetivo con BAJA+3
- **WHEN** una estrategia se entrena con BAJA+3 como positiva
- **THEN** el catálogo describe su puntaje como un puntaje para ordenar clientes que incluye las bajas al tercer mes,
  con el peso de BAJA+3, los meses que la llevan y el peso de las demás clases

### Requirement: Política de corte
La fábrica SHALL definir para cada estrategia una política que decide cuántos clientes se marcan con `enviar = 1`,
elegida con varios meses de 2019 y no con el máximo de la curva de un solo mes.

#### Scenario: Corte elegido con varios meses
- **WHEN** se define la política de corte de una estrategia
- **THEN** el catálogo guarda la curva de ganancia de cada mes usado y la regla aplicada

#### Scenario: Corte que no depende de las semillas
- **WHEN** se define la política de corte de una estrategia
- **THEN** hay evidencia guardada de que ensambles con otras semillas eligen un corte equivalente

#### Scenario: Corte aplicado en producción
- **WHEN** la corrida mensual marca los envíos de un mes
- **THEN** usa la política del catálogo y guarda la cantidad de envíos resultante

### Requirement: Fábrica reanudable
La fábrica SHALL poder retomarse después de una interrupción sin repetir el trabajo ya terminado.

#### Scenario: Corte a mitad de camino
- **WHEN** la fábrica se interrumpe y se vuelve a ejecutar con la misma configuración
- **THEN** continúa desde lo último guardado y el catálogo final es igual al de una corrida sin interrupciones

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

### Requirement: Peso por clase declarado en el catálogo
La fábrica SHALL poder entrenar una estrategia con un peso por clase (CONTINUA, BAJA+1, BAJA+2) en las filas del
entrenamiento cuando el catálogo lo declara para esa estrategia, y SHALL indicarlo en el catálogo. Una estrategia que
no lo declara, o que lo declara con todos los pesos en 1, SHALL entrenarse igual que antes de este requisito.

#### Scenario: Estrategia con peso de BAJA+1
- **WHEN** la fábrica entrena una estrategia cuyo catálogo declara BAJA+1 con peso 0,3 y las otras clases con peso 1
- **THEN** cada modelo se entrena con todas las filas del entrenamiento, las BAJA+1 pesan 0,3 y las demás 1, y el peso
  que usa el entrenamiento es ese (no solo el declarado)

#### Scenario: Catálogo sin pesos por clase
- **WHEN** la fábrica entrena un catálogo que no declara pesos por clase (por ejemplo, el de la clase)
- **THEN** obtiene los mismos modelos, con la misma huella, que antes de que existiera el peso por clase

#### Scenario: Peso por clase con muestreo de CONTINUA
- **WHEN** una estrategia declara a la vez un peso por clase y muestreo de CONTINUA con fracción f
- **THEN** el peso de cada fila es el de su clase, multiplicado por 1/f si es una CONTINUA conservada

#### Scenario: Peso visible en el catálogo
- **WHEN** se consulta una estrategia del catálogo
- **THEN** el catálogo dice qué peso tiene cada clase en su entrenamiento, o que todas pesan 1

### Requirement: Relleno de faltantes declarado en el catálogo
El catálogo SHALL declarar el relleno de faltantes con el que se entrenaron sus modelos: el método, las variables
rellenables y, si el método usa un valor de reemplazo, ese valor por variable, aprendido solo con los meses de
entrenamiento. La fábrica SHALL entrenar con ese relleno y la corrida SHALL aplicar los mismos valores sin
recalcularlos. Un catálogo que no lo declara SHALL entrenarse igual que antes de este requisito.

#### Scenario: Catálogo sin relleno
- **WHEN** la fábrica entrena un catálogo que no declara relleno (por ejemplo, el de la clase)
- **THEN** obtiene los mismos modelos, con la misma huella, que antes de que existiera el relleno

#### Scenario: Valor de reemplazo aprendido en train
- **WHEN** se arma el catálogo de un brazo con último valor más reemplazo
- **THEN** el valor de reemplazo de cada variable es la mediana de sus valores observados en 201903–201906 (un valor
  que la variable tomó, del mismo tipo), y ningún mes posterior a 201906 interviene en el cálculo

#### Scenario: La corrida no recalcula el reemplazo
- **WHEN** la corrida procesa un mes con un catálogo con valor de reemplazo
- **THEN** usa los valores escritos en el catálogo, aunque la mediana de la historia disponible sea otra

#### Scenario: Relleno visible en el catálogo y en el manifiesto
- **WHEN** se consulta un catálogo o el manifiesto de su fábrica
- **THEN** dicen qué relleno se usó (o que no hay), cuántas variables son rellenables y cuáles quedaron fuera

#### Scenario: Relleno desconocido
- **WHEN** el catálogo declara un método de relleno que el sistema no conoce
- **THEN** la fábrica y la corrida terminan con error antes de calcular variables y nombran el método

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

### Requirement: Predictores según los bloques del catálogo
La fábrica SHALL entrenar cada modelo con la lista de variables que resulta de los bloques que declara su catálogo, y
SHALL dejar en el catálogo fabricado los bloques, la cantidad de variables y la huella de la lista ordenada de
nombres. Un catálogo con bloques SHALL calcularse desde la historia cruda con los tratamientos del catálogo.

#### Scenario: Brazo con tendencia
- **WHEN** se fabrica un catálogo que declara el bloque de tendencia
- **THEN** sus modelos se entrenan con las 760 variables de la clase más una tendencia por variable original, y el
  manifiesto dice el bloque, 912 variables y la huella de sus nombres

#### Scenario: Catálogo de la clase
- **WHEN** se fabrica el catálogo de la clase, que no declara bloques
- **THEN** los modelos tienen la misma huella que antes de este requisito

#### Scenario: Bloques sin historia cruda
- **WHEN** se pide fabricar un catálogo con bloques a partir de las variables ya calculadas sin tratamiento
- **THEN** la fábrica termina con error antes de entrenar

#### Scenario: Medición de un brazo con bloques
- **WHEN** la medición de mejoras puntúa un brazo cuyo manifiesto declara bloques
- **THEN** calcula las variables del mes validado con esos bloques y con la historia cortada en ese mes
