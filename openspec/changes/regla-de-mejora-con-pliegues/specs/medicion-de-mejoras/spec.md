# Spec Delta

## Purpose

Define cómo se decide, solo con meses de 2019, si un cambio mejora al catálogo vigente: en qué meses se mide, con qué
métrica, contra qué ruido y con qué regla, de modo que la decisión no dependa de un corte ni de un mes afortunado.

## ADDED Requirements

### Requirement: Pliegues temporales sin fuga
La medición de una mejora SHALL usar cuatro pliegues dentro de 2019, cada uno con un mes de validación d (201906,
201907, 201908 y 201909) y un entrenamiento que empieza en 201903 y termina en d − 2. El sistema SHALL rechazar un
pliegue en el que algún mes de entrenamiento t no cumpla t + 2 ≤ d.

#### Scenario: Pliegue válido
- **WHEN** se pide el pliegue que valida 201909
- **THEN** su entrenamiento es 201903–201907 y ningún mes posterior interviene en los modelos

#### Scenario: Entrenamiento demasiado cerca de la validación
- **WHEN** se intenta puntuar en 201908 un modelo cuyo manifiesto dice que se entrenó con 201907
- **THEN** la medición termina con error antes de leer la clase y nombra el mes de entrenamiento y el de validación

#### Scenario: Modelo sin meses declarados
- **WHEN** el manifiesto de un modelo no dice con qué meses se entrenó
- **THEN** la medición termina con error y no lo puntúa

### Requirement: Octubre sigue reservado
La medición con pliegues SHALL negarse a validar en 201910 o en un mes posterior y a leer su clase, igual que el resto
de los experimentos.

#### Scenario: Pliegue en 201910
- **WHEN** se pide un pliegue con validación 201910
- **THEN** termina con error antes de leer ningún dato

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
El catálogo vigente con sus propias 20 semillas SHALL puntuarse en los cuatro pliegues igual que un brazo, como control
de la medición, y para cada brazo SHALL informarse además, fuera de la regla, su diferencia contra ese ensamble por
pliegue y sumada.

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
adoptable aunque cumpla la regla.

#### Scenario: Brazo declarado que cumple la regla
- **WHEN** un brazo de la lista cumple las dos condiciones de la regla
- **THEN** el resultado dice que cumple, que no es elegible, por qué y en qué pliegues, y que no es adoptable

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
Un brazo SHALL considerarse mejora solo si la suma, en los cuatro pliegues, de su diferencia con la referencia supera
2 veces el desvío nulo de la suma y en ningún pliegue pierde más de 2 veces el desvío nulo de ese pliegue. El resultado
SHALL informar siempre la diferencia por pliegue, la suma y su intervalo (suma ± 2 desvíos), cumpla o no.

#### Scenario: Suma grande con un pliegue que pierde mucho
- **WHEN** la suma supera el umbral pero un pliegue pierde más de 2 desvíos de ese pliegue
- **THEN** el brazo no mejora y el resultado dice qué pliegue lo impidió

#### Scenario: Suma dentro del ruido
- **WHEN** la suma es positiva pero no supera 2 desvíos de la suma
- **THEN** el brazo no mejora y se informan igual la suma y el intervalo

#### Scenario: Brazo con otra cantidad de semillas
- **WHEN** un brazo no tiene exactamente 20 semillas en algún pliegue
- **THEN** la medición termina con error, porque el ruido se midió para ensambles de 20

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
