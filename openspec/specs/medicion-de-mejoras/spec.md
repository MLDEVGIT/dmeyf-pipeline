# medicion-de-mejoras Specification

## Purpose
Define cómo se decide, solo con meses de 2019, si un cambio mejora al catálogo vigente: en qué meses se mide, con qué
métrica, contra qué ruido y con qué regla, de modo que la decisión no dependa de un corte ni de un mes afortunado.

## Requirements

### Requirement: Pliegues temporales sin fuga
La medición de una mejora SHALL usar cinco pliegues dentro de 2019, cada uno con un mes de validación d (201906,
201907, 201908, 201909 y 201910) y un entrenamiento que empieza en 201903 y termina en d − 2. El sistema SHALL rechazar
un pliegue en el que algún mes de entrenamiento t no cumpla t + 2 ≤ d. Las mediciones escritas antes del 7-dic con
cuatro pliegues (201906–201909) quedan como se hicieron.

#### Scenario: Pliegue válido
- **WHEN** se pide el pliegue que valida 201909
- **THEN** su entrenamiento es 201903–201907 y ningún mes posterior interviene en los modelos

#### Scenario: Quinto pliegue
- **WHEN** se pide el pliegue que valida 201910
- **THEN** su entrenamiento es 201903–201908 y ningún mes posterior a 201910 interviene en los modelos ni en las
  variables del mes validado

#### Scenario: Entrenamiento demasiado cerca de la validación
- **WHEN** se intenta puntuar en 201908 un modelo cuyo manifiesto dice que se entrenó con 201907
- **THEN** la medición termina con error antes de leer la clase y nombra el mes de entrenamiento y el de validación

#### Scenario: Modelo sin meses declarados
- **WHEN** el manifiesto de un modelo no dice con qué meses se entrenó
- **THEN** la medición termina con error y no lo puntúa

### Requirement: Variables del mes validado sin meses posteriores
Las variables del mes de validación d SHALL calcularse con la historia hasta d inclusive, y las del entrenamiento con
la historia hasta su último mes: la máscara de variables rotas, el «último valor», la limpieza, el relleno y los lags
no leen meses posteriores. Lo que un catálogo aprende del entrenamiento (variables rellenables, medianas) SHALL
aprenderse otra vez con los meses de cada pliegue.

#### Scenario: Agregar meses posteriores no cambia el mes
- **WHEN** se calculan las variables de un mes con la historia hasta ese mes y, aparte, con la historia hasta meses
  posteriores
- **THEN** las variables de ese mes son idénticas

#### Scenario: Relleno aprendido por pliegue
- **WHEN** se entrena en el pliegue de 201906 un catálogo que rellena faltantes con la mediana del entrenamiento
- **THEN** la mediana y la lista de variables se aprenden con 201903–201904, no con las de 201903–201906 del catálogo

### Requirement: Métrica de banda sin corte por brazo
La métrica de un ensamble en un mes SHALL ser el promedio de su curva de ganancia sobre todos los envíos entre el
2,0 % y el 3,5 % de los clientes del mes, la misma banda para la referencia y para todos los brazos. Ningún brazo
elige su corte para la medición.

#### Scenario: Curva conocida
- **WHEN** se calcula la métrica de un puntaje sobre un mes sintético cuya curva de ganancia se conoce
- **THEN** el resultado es el promedio de esa curva entre el primer y el último envío de la banda, los dos incluidos

### Requirement: Ruido medido con una comparación nula
El ruido de la medición SHALL estimarse con el binario de referencia entrenado con 60 semillas por pliegue que ningún
brazo usa, como el desvío de la diferencia de la métrica entre dos ensambles disjuntos de 20 sacados al azar, por
pliegue y para la suma, con un sorteo reproducible. La referencia de cada pliegue SHALL ser la media de la métrica de
esos ensambles de 20. El resultado SHALL decir que ese ruido es solo el de las semillas de entrenamiento.

#### Scenario: Sorteo reproducible
- **WHEN** se repite la estimación con las mismas predicciones
- **THEN** los desvíos y la referencia son idénticos

#### Scenario: Semillas insuficientes
- **WHEN** la referencia tiene menos de 40 semillas en algún pliegue
- **THEN** la estimación termina con error

#### Scenario: Semilla de un brazo dentro del pool
- **WHEN** un brazo usa una semilla que está entre las 60 de la referencia
- **THEN** la medición termina con error y nombra la semilla

### Requirement: Catálogo vigente puntuado como un brazo
El catálogo vigente con sus propias 20 semillas SHALL puntuarse en todos los pliegues del protocolo igual que un brazo,
como control de la medición, y para cada brazo SHALL informarse además, fuera de la regla, su diferencia contra ese
ensamble por pliegue y sumada.

#### Scenario: Control nulo
- **WHEN** se calcula el resultado
- **THEN** incluye la suma y el intervalo del catálogo vigente contra la referencia y dice si queda dentro de ±2
  desvíos

#### Scenario: Lectura pareada de un brazo
- **WHEN** se puntúa un brazo que usa las mismas semillas que el catálogo vigente
- **THEN** el resultado trae las dos lecturas y marca cuál decide (la de la referencia)

### Requirement: Brazos no elegibles declarados
Un brazo cuya definición usó datos de un mes de validación SHALL declararse de antemano, con sus pliegues contaminados
y el motivo, en una lista del experimento. Se puntúa e informa igual, pero el resultado SHALL marcarlo como no
adoptable aunque cumpla la regla, salvo que esté declarado como brazo de búsqueda según el requisito «Brazo elegido con
una parte de los pliegues», que fija cuándo ese brazo es adoptable.

#### Scenario: Brazo declarado que cumple la regla
- **WHEN** un brazo de la lista cumple las dos condiciones de la regla
- **THEN** el resultado dice que cumple, que no es elegible, por qué y en qué pliegues, y que no es adoptable

#### Scenario: Brazo de búsqueda declarado
- **WHEN** un brazo usó 201906 y 201907 para elegir su configuración y está declarado como brazo de búsqueda con esos
  pliegues
- **THEN** no figura como no elegible, y es adoptable solo si cumple también la condición de los pliegues de
  confirmación

### Requirement: Modelos comprobados al puntuar
La medición SHALL comprobar la huella de cada archivo de modelo que carga contra la del manifiesto de su pliegue, y la
clase de 201907 SHALL leerse solo de su archivo: pedirla sin él, encontrarla en dos archivos o encontrar filas
repetidas SHALL terminar con error.

#### Scenario: Modelo cambiado después de fabricar
- **WHEN** un archivo de modelo no tiene la huella que dice el manifiesto
- **THEN** la medición termina con error y nombra el archivo

#### Scenario: Clase de 201907 sin su archivo
- **WHEN** un experimento pide la clase de 201907 pasando solo el archivo del target versión 2
- **THEN** termina con error en vez de devolver cero filas

### Requirement: Regla de mejora con pliegues
Un brazo SHALL considerarse mejora solo si la suma, en todos los pliegues de su protocolo, de su diferencia con la
referencia supera 2 veces el desvío nulo de la suma y en ningún pliegue pierde más de 2 veces el desvío nulo de ese
pliegue. El resultado SHALL informar siempre la diferencia por pliegue, la suma y su intervalo (suma ± 2 desvíos),
cumpla o no. Sumas y desvíos de protocolos con distinta cantidad de pliegues no se comparan ni se suman.

#### Scenario: Suma grande con un pliegue que pierde mucho
- **WHEN** la suma supera el umbral pero un pliegue pierde más de 2 desvíos de ese pliegue
- **THEN** el brazo no mejora y el resultado dice qué pliegue lo impidió

#### Scenario: Suma dentro del ruido
- **WHEN** la suma es positiva pero no supera 2 desvíos de la suma
- **THEN** el brazo no mejora y se informan igual la suma y el intervalo

#### Scenario: Brazo con otra cantidad de semillas
- **WHEN** un brazo no tiene exactamente 20 semillas en algún pliegue
- **THEN** la medición termina con error, porque el ruido se midió para ensambles de 20

#### Scenario: Brazo sin el quinto pliegue
- **WHEN** se puntúa con el protocolo de cinco pliegues un brazo que no tiene modelos del pliegue de 201910
- **THEN** la medición termina con error en vez de aplicar la regla con cuatro

### Requirement: Protocolo escrito antes de calcular
La banda, la cantidad de semillas, la constante de la regla, los brazos que se vuelven a puntuar y lo que se espera
SHALL estar escritos y commiteados en `docs/PLAN_PRUEBAS.md` antes de calcular ninguna ganancia con la métrica nueva.
Un cambio de protocolo SHALL abrir una sección nueva en el registro de mejoras: las diferencias medidas con protocolos
distintos no se suman.

#### Scenario: Constantes del protocolo y del código
- **WHEN** se corre la verificación del experimento
- **THEN** comprueba que la banda, la constante y las cantidades de semillas del protocolo escrito son las del código

#### Scenario: Brazos ya medidos
- **WHEN** se aplica la regla nueva a los brazos de las filas 1 a 7 del registro
- **THEN** se puntúan los nueve, y ninguno se adopta por su lectura de 201908 y 201909 con el protocolo anterior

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

### Requirement: Reajuste contra estático con los modelos de los pliegues
La medición del reajuste en 2019 SHALL comparar, en un mes de validación d, el modelo del pliegue de d (entrenado
hasta d−2) contra un modelo de un pliegue anterior (entrenado hasta t < d−2), sin entrenar modelos nuevos, con la
métrica de banda y con el estático de 20 semillas y el reajuste de las semillas que fija la receta. SHALL rechazar un
modelo cuyo manifiesto no diga un entrenamiento 201903…t con t + 2 ≤ d, y un mes d que no sea 201907, 201908 o 201909.

#### Scenario: Par válido
- **WHEN** se compara en 201909 el modelo entrenado con 201903–201906 contra el entrenado con 201903–201907
- **THEN** el resultado trae la diferencia de la métrica, su error por semillas y los meses de cada modelo

#### Scenario: Modelo demasiado cerca del mes
- **WHEN** se intenta puntuar en 201908 un modelo cuyo manifiesto dice que se entrenó con 201907
- **THEN** la medición termina con error antes de leer la clase

#### Scenario: Diagonal igual a la referencia
- **WHEN** se calcula la métrica media del modelo de cada pliegue en su propio mes con ensambles de 20
- **THEN** coincide con la referencia de ese pliegue que dejó la medición del ruido nulo

### Requirement: Resultado del reajuste como estimación con su ruido
El resultado SHALL informar cada diferencia como estimación ± 2 errores, separando el efecto de la ventana (a igual
cantidad de semillas) del costo de usar menos semillas, y SHALL decir que el error es solo el de las semillas, cuántos
meses de validación hay y que no son independientes. El error y el efecto detectable SHALL poder calcularse sin
calcular ninguna diferencia, y SHALL quedar escritos antes de calcularlas.

#### Scenario: Solo el ruido
- **WHEN** se corre la medición en el modo que solo calcula el ruido
- **THEN** el resultado trae el error de cada par y de la suma y el efecto detectable con potencia 80 %, y ninguna
  métrica media ni diferencia

#### Scenario: Medición sin potencia
- **WHEN** el efecto detectable con potencia 80 % es mayor que el efecto plausible declarado en el protocolo
- **THEN** el resultado se informa como descriptivo y no declara evidencia a favor de que el reajuste sea recomendada

#### Scenario: Veredictos separados
- **WHEN** se aplica la regla del protocolo
- **THEN** el resultado dice por separado si el reajuste puede entrar como alternativa y si tiene evidencia para ser
  recomendada, con las cantidades que decidieron cada cosa

### Requirement: Brazos que combinan dos modelos por rangos
La medición SHALL poder puntuar un brazo cuyo score es ½·rango del binario del control nulo de los brazos más ½·rango
de un segundo modelo con sus mismas 20 semillas (cada uno, el ensamble de sus 20). El rango SHALL ser la posición en
el mes, de menor a mayor y con empates promediados, sobre la cantidad de clientes. El brazo SHALL juzgarse con la
regla de mejora con pliegues, y su lectura pareada SHALL ser contra el control nulo de los brazos.

#### Scenario: Combinación conocida
- **WHEN** en un mes de cuatro clientes los dos scores son (0,1, 0,4, 0,3, 0,2) y (0,8, 0,2, 0,6, 0,4)
- **THEN** los rangos son (0,25, 1, 0,75, 0,5) y (1, 0,25, 0,75, 0,5), y el score del brazo es
  (0,625, 0,625, 0,75, 0,5)

#### Scenario: Segundo modelo con otras semillas
- **WHEN** el segundo modelo no usa exactamente las semillas del control nulo de los brazos
- **THEN** la medición termina con error y nombra el catálogo y el pliegue

#### Scenario: Otras filas que el control nulo
- **WHEN** para alguna semilla el segundo modelo entrenó con otras filas que el binario del control nulo
- **THEN** la medición termina con error y nombra la semilla y el pliegue

#### Scenario: Otros clientes
- **WHEN** en un pliegue los catálogos de un brazo no puntúan los mismos clientes con la misma clase
- **THEN** la medición termina con error

### Requirement: Referencia de otra medición sin reentrenar
La medición SHALL poder usar la referencia, el pool y el control nulo de los brazos que fabricó una medición anterior,
sin entrenarlos otra vez, solo si el ruido, la referencia y la métrica por pliegue de esos catálogos recalculados son
los que esa medición escribió.

#### Scenario: Métrica distinta de la medición anterior
- **WHEN** la métrica de un pliegue de la referencia o del control nulo no es la escrita por la medición anterior
- **THEN** la medición termina con error y nombra el catálogo

### Requirement: Lecturas descriptivas de los componentes
La medición SHALL informar, fuera de la regla y sin veredicto de adopción, el segundo modelo solo, el binario del
control nulo con el promedio de los rangos de cada semilla, y la diferencia de cada brazo contra la media de ensambles
de 40 semillas del pool. Un brazo que en la corrida agregaría modelos SHALL recomendarse para adopción solo si además
su diferencia sumada contra esa media de 40 es positiva.

#### Scenario: Brazo que agrega modelos y no le gana a 40 semillas
- **WHEN** el brazo con el binario de rangos de cero fijo cumple la regla y su diferencia sumada contra la media de 40
  semillas del pool es negativa
- **THEN** el resultado dice que mejora y que no se recomienda adoptarlo

#### Scenario: Descriptivos sin veredicto
- **WHEN** se lee el resultado
- **THEN** el multiclase solo, el binario de rangos solo y el promedio de rangos por semilla tienen su métrica y su
  diferencia contra la referencia, y ninguno es adoptable

### Requirement: Medición con variables rotas inyectadas
La medición de mejoras SHALL poder puntuar la referencia, su pool y los brazos con variables versionadas puestas en
cero en el mes validado o en el anterior, calculando las variables como la corrida (detección y tratamiento del
catálogo, historia cortada en el mes validado). El ruido y la referencia de cada escenario SHALL salir del pool
puntuado con la misma inyección.

#### Scenario: Sin inyección
- **WHEN** se mide el escenario sin inyectar
- **THEN** el ruido, la referencia y las métricas son los de las mediciones ya escritas con esos modelos, o la medición
  termina con error

#### Scenario: Inyección en un mes de train
- **WHEN** un escenario pide romper un mes de train del pliegue, o un mes posterior al validado
- **THEN** la medición termina con error antes de puntuar

#### Scenario: Variable inyectada que la detección no ve
- **WHEN** una variable inyectada ya era casi toda cero y la detección no la marca
- **THEN** el resumen lo dice por escenario y pliegue, junto con si la corrida habría marcado el mes como degradado

#### Scenario: Brazo con otras filas que su control nulo
- **WHEN** un brazo no sorteó las mismas filas que la referencia con sus semillas
- **THEN** la medición termina con error

### Requirement: Brazo elegido con una parte de los pliegues
Un brazo cuya configuración se eligió mirando una parte de los pliegues (los de búsqueda) SHALL declararse de antemano
con esos pliegues, y SHALL considerarse mejora solo si cumple la regla de mejora con los cuatro pliegues y además la
suma de sus diferencias en los pliegues que no se usaron para elegirlo supera 2 veces el desvío nulo de esa suma. El
resultado SHALL marcar qué diferencias son de pliegues usados en la búsqueda.

#### Scenario: Pasa con los cuatro y no con los de confirmación
- **WHEN** un brazo de búsqueda supera el umbral con la suma de los cuatro pliegues pero la suma de 201908 y 201909 no
  supera 2 desvíos de esa suma
- **THEN** el brazo no mejora y el resultado dice que falló la condición de los pliegues de confirmación

#### Scenario: Pasa las tres condiciones
- **WHEN** un brazo de búsqueda cumple la regla con los cuatro pliegues y la condición de los pliegues de confirmación
- **THEN** el brazo mejora, y el resultado informa las dos sumas, sus intervalos y la advertencia de que las
  diferencias de los pliegues de búsqueda están sesgadas por la selección

#### Scenario: Desvío de la suma parcial
- **WHEN** se calcula el desvío nulo de la suma de los pliegues de confirmación
- **THEN** sale de las mismas 60 semillas de la referencia y del mismo sorteo que el desvío de la suma de los cuatro

#### Scenario: Brazo de búsqueda sin declarar
- **WHEN** se puntúa un brazo cuyo catálogo dice que sus hiperparámetros salieron de una búsqueda y no está declarado
  con sus pliegues de búsqueda
- **THEN** la medición termina con error

### Requirement: Dos mejoras medidas contra la misma referencia
Cuando dos brazos que pueden combinarse cumplen la regla contra la misma referencia, SHALL adoptarse primero uno y el
otro SHALL volver a medirse encima, como un brazo que combina los dos, contra la referencia del catálogo ya adoptado.
Entre variables e hiperparámetros, las variables van primero. Dos brazos que no pueden combinarse (dos configuraciones
de los mismos hiperparámetros) SHALL tratarse como excluyentes: se adopta uno solo.

#### Scenario: Variables e hiperparámetros pasan a la vez
- **WHEN** un brazo de variables y un brazo de hiperparámetros cumplen la regla contra el mismo catálogo
- **THEN** se adoptan las variables, se mide la referencia del catálogo nuevo, y la configuración de hiperparámetros se
  mide encima sin repetir la búsqueda antes de adoptarla

#### Scenario: Dos configuraciones del binario
- **WHEN** el brazo de rondas y el de búsqueda cumplen los dos
- **THEN** se adopta el de mayor suma en los pliegues de confirmación y el otro queda registrado como no adoptado

### Requirement: Ningún pliegue después de 201910
La medición con pliegues SHALL negarse a validar en un mes posterior a 201910 y a leer su clase: 201911 solo tiene
BAJA+1 y 201912 ninguna clase con datos de 2019. La clase de 201910 SHALL leerse solo de su archivo aparte, con las
mismas comprobaciones que la de 201907, para que el target versión 2 y su huella no cambien.

#### Scenario: Pliegue en 201911
- **WHEN** se pide un pliegue con validación 201911 o posterior
- **THEN** termina con error antes de leer ningún dato

#### Scenario: Clase de 201910 sin su archivo
- **WHEN** un experimento pide la clase de 201910 pasando solo el archivo del target versión 2
- **THEN** termina con error en vez de devolver cero filas

### Requirement: Nueva juzgada con pliegues ya vistos
Cuando un brazo medido con cuatro pliegues se vuelve a juzgar con cinco, el protocolo SHALL declarar antes de calcular
qué brazos y por qué, y SHALL escribir, antes de puntuar ningún brazo en el quinto pliegue, el umbral que la regla le
pide en ese pliegue dado lo ya visto y el error de la familia condicional. Sus modelos de los cuatro pliegues SHALL
reutilizarse con la métrica ya escrita.

#### Scenario: Modelos de un pliegue viejo cambiados
- **WHEN** la métrica de un brazo en un pliegue viejo no es la que dejó la medición anterior
- **THEN** la medición termina con error y nombra el brazo y el pliegue

#### Scenario: Umbral escrito antes
- **WHEN** se puntúa un brazo en el pliegue de 201910
- **THEN** el ruido de cinco pliegues y el umbral de cada brazo ya están commiteados en el protocolo

#### Scenario: Brazo de una búsqueda
- **WHEN** se juzga con cinco pliegues un brazo cuyos hiperparámetros salieron de una búsqueda con 201906 y 201907
- **THEN** además de la regla, su suma en 201908, 201909 y 201910 tiene que superar 2 desvíos nulos de esa suma

### Requirement: Largo de la ventana como descripción
La comparación de ventanas de entrenamiento de distinto largo en un mismo mes de validación SHALL informarse como
descriptiva, con el desvío nulo del pliegue como escala, y MUST NOT elegir la ventana de ningún catálogo.

#### Scenario: Ventana corta que rinde más
- **WHEN** en el pliegue de 201910 una ventana más corta rinde más que la de 201903–201908 por más de 2 desvíos del
  pliegue
- **THEN** se escribe como riesgo del catálogo y la ventana del catálogo no cambia

### Requirement: Receta más barata juzgada a igual tiempo
Una receta que solo cambia el muestreo para entrenar más rápido SHALL compararse a igual tiempo de la corrida: la
cantidad de modelos de su ensamble SHALL fijarla el tiempo medido con la ventana más larga de la clase y la fórmula
vigente, commiteada antes de puntuar ningún pliegue, y SHALL compararse en los cinco pliegues contra un ensamble del
tamaño que usa la corrida vigente, con un pool propio que no comparta semillas con el de la referencia.

#### Scenario: Tamaño del ensamble sin escribir
- **WHEN** se pide puntuar la receta más barata sin la cantidad de modelos commiteada
- **THEN** la medición termina con error antes de puntuar ningún modelo de la receta

#### Scenario: Semillas compartidas con la referencia
- **WHEN** el pool de la receta más barata usa una semilla del pool de la referencia
- **THEN** la medición termina con error y nombra la semilla

#### Scenario: Más modelos que no entran
- **WHEN** el tiempo medido no deja entrar más modelos que los de la corrida vigente
- **THEN** no se fabrica ningún pool y el resultado dice que la receta no se adopta por tiempo

### Requirement: Regla de no pierde escrita antes de medir
La receta más barata SHALL adoptarse solo si la suma media de sus diferencias en los cinco pliegues no es negativa,
ningún pliegue pierde más de 2 desvíos del ruido nulo de la referencia con el tamaño de la corrida vigente (escrito
antes de puntuar la receta) y pasa un control de que el corte heredado le sirve. El resultado SHALL decir que no es
una mejora medida.

#### Scenario: Ruido nulo sin escribir
- **WHEN** se pide aplicar la regla sin el ruido nulo de la referencia commiteado
- **THEN** la medición termina con error antes de puntuar ningún modelo de la receta

#### Scenario: Suma no negativa con un pliegue que pierde mucho
- **WHEN** la suma media es positiva pero en un pliegue la diferencia media es menor que −2 desvíos de ese pliegue
- **THEN** la receta no se adopta y el resultado nombra el pliegue

#### Scenario: Corte que no le sirve
- **WHEN** la transferencia del corte entre pliegues o el arrepentimiento en el corte heredado de la receta más barata
  pasan los de la referencia más el margen declarado
- **THEN** la receta no se adopta aunque su suma no sea negativa, y el resultado dice qué control falló
