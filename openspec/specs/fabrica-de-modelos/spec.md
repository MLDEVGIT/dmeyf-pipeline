# fabrica-de-modelos Specification

## Purpose
Entrena fuera de línea, sin límite de tiempo, los modelos y las políticas de corte que después usa la corrida mensual,
y los deja en un catálogo que cualquier integrante puede descargar.

## Requirements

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

### Requirement: Receta de reajuste en el catálogo
El catálogo SHALL poder declarar una estrategia de reajuste sin modelos, con una receta (hiperparámetros, rondas,
semillas, ventana con primer mes, máximo de meses o ninguno y último M−2, muestreo de CONTINUA y plazo) y una política
de corte. La receta SHALL usar solo 2019 y citar su medición. Con sustituta estática SHALL ser la suya
(hiperparámetros, rondas, muestreo) y sus semillas, las primeras de la sustituta; sin ella ni otra decisión medida,
SHALL entrenar sin muestreo de CONTINUA.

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

### Requirement: Variables por estrategia
Una estrategia del catálogo SHALL poder declarar que usa solo una parte de la lista de variables del catálogo (solo las
del mes, sin las variables que nombra, o las dos cosas). La fábrica SHALL entrenar sus modelos con esa parte, en el
orden de la lista, y SHALL dejar en el manifiesto cuántas variables usa y la huella de sus nombres. Una estrategia que
no lo declara SHALL entrenarse con la lista entera, como antes de este requisito.

#### Scenario: Estrategia sin historia
- **WHEN** se fabrica una estrategia que declara solo las variables del mes con la lista de 760 de la clase
- **THEN** sus modelos tienen los 152 nombres del mes, en el orden de la lista, y el manifiesto dice 152 y su huella

#### Scenario: Estrategia sin variables declaradas
- **WHEN** se fabrica el catálogo de la clase
- **THEN** los modelos tienen la misma huella que antes de este requisito

#### Scenario: Variable excluida desconocida
- **WHEN** una estrategia excluye una variable que no está en la lista del catálogo, o declara solo las del mes con
  bloques de ventana
- **THEN** la fábrica termina con error antes de entrenar y nombra la estrategia o las variables

#### Scenario: Lista cambiada después de derivar
- **WHEN** la lista que resulta para una estrategia no tiene la huella que declara el catálogo
- **THEN** la fábrica, la medición y la corrida terminan con error en lugar de usar otra lista

### Requirement: Respaldo en el catálogo
Un catálogo SHALL poder tener a lo sumo una estrategia de respaldo, que SHALL ser una alternativa (nunca la
recomendada) y SHALL usar el corte de la recomendada. Las demás estrategias del catálogo del que deriva SHALL quedar
iguales, con los mismos modelos y huellas.

#### Scenario: Catálogo con respaldo
- **WHEN** se deriva el catálogo con el respaldo a partir del vigente
- **THEN** tiene las estrategias del vigente sin cambios y una tercera, alternativa, marcada como respaldo, con el corte
  de la recomendada

#### Scenario: Respaldo como recomendada
- **WHEN** un catálogo marca como respaldo a la recomendada, o tiene dos respaldos
- **THEN** se rechaza al validarlo, antes de puntuar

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
