# corrida-mensual Specification

## Purpose
Define qué pasa cuando llega un mes nuevo: qué archivo entra, qué archivo sale, qué estrategias corren y en cuánto
tiempo, de modo que cualquier integrante pueda procesar un mes con un solo comando.

## Requirements

### Requirement: Entrada mensual
El sistema SHALL procesar un mes a partir de un archivo `input/<yyyymm>.csv` separado por comas, con encabezado y sin
columna de clase, iniciando la corrida con un único comando que recibe el mes.

#### Scenario: Mes válido
- **WHEN** existe `input/202001.csv` y se ejecuta el comando de corrida para 202001
- **THEN** la corrida termina con estado exitoso y deja la salida y el reporte de ese mes

#### Scenario: Falta el archivo
- **WHEN** se ejecuta el comando para un mes cuyo archivo no está en `input/`
- **THEN** la corrida termina con error, el mensaje nombra el archivo esperado y no se escribe ninguna salida

#### Scenario: El archivo tiene otro esquema
- **WHEN** al archivo le sobra o le falta una columna respecto de la historia, o las trae en otro orden
- **THEN** la corrida se rechaza sin publicar nada y el mensaje nombra las columnas que difieren

#### Scenario: El archivo no es el del mes
- **WHEN** el archivo está vacío, trae otro mes en `foto_mes` o tiene clientes repetidos
- **THEN** la corrida se rechaza sin publicar nada y el mensaje dice qué encontró

### Requirement: Archivo de salida
El sistema SHALL escribir `output/churn_<yyyymm>.csv` separado por comas y con encabezado, con una fila por cada
cliente del archivo de entrada y las columnas `numero_de_cliente`, `probabilidad` y `enviar` (1 o 0), en un orden fijo.

#### Scenario: Una fila por cliente
- **WHEN** termina la corrida de un mes con N clientes en la entrada
- **THEN** la salida tiene N filas, sin clientes repetidos ni faltantes, y `enviar` solo toma los valores 0 y 1

#### Scenario: Salida completa o ninguna
- **WHEN** la corrida falla antes de terminar de puntuar
- **THEN** no queda un `output/churn_<yyyymm>.csv` parcial

### Requirement: Varias estrategias, una recomendación
El sistema SHALL puntuar cada mes con al menos dos estrategias, publicar solo la recomendación y guardar puntajes y
envíos de todas las disponibles ese mes. El catálogo SHALL tener una sola recomendada; las demás son alternativas y su
cantidad no SHALL requerir cambios en ninguna etapa. Una estrategia entrenada en la corrida puede faltar un mes. La
salida SHALL existir siempre: la de la recomendada estática o, si es un reajuste, la del reajuste o, si falta, la de
su sustituta estática.

#### Scenario: Estrategias alternativas guardadas
- **WHEN** termina la corrida de un mes
- **THEN** están guardados los puntajes y la marca de envío de cada estrategia disponible ese mes, y la salida
  coincide con los de la estrategia de la que salió

#### Scenario: Misma recomendada todos los meses
- **WHEN** un mes llega con muchas variables rotas
- **THEN** la salida sigue siendo la de la estrategia recomendada (o la de su sustituta, si el reajuste no estuvo
  disponible) y `probabilidad` significa lo mismo que en los demás meses: la probabilidad del binario de la misma
  receta

#### Scenario: Catálogo con tres estrategias
- **WHEN** se procesa un mes con un catálogo de una recomendada y dos alternativas
- **THEN** la corrida termina sin modificar ninguna etapa, la salida tiene una fila por cliente con los puntajes y
  envíos de la estrategia de la que salió, y quedan guardados los puntajes, envíos y la coincidencia con la salida de
  cada alternativa

#### Scenario: Catálogo de dos estrategias como antes
- **WHEN** se procesa un mes con un catálogo de una recomendada y una alternativa
- **THEN** la salida y las decisiones son idénticas byte a byte a las que daba la corrida antes de admitir N
  estrategias

#### Scenario: Catálogo mal formado
- **WHEN** se prepara una ejecución o se corre un mes con un catálogo con menos de dos estrategias, sin recomendada,
  con más de una recomendada, con un rol que no es recomendada ni alternativa o con dos estrategias del mismo nombre
- **THEN** se rechaza antes de puntuar y el mensaje dice cuál de esas condiciones no se cumple

#### Scenario: Alternativa no disponible en un mes
- **WHEN** una estrategia de reajuste alternativa no está disponible en un mes
- **THEN** la corrida se completa, la salida es la de la recomendada, quedan guardados los puntajes y envíos de las
  demás, y de la no disponible queda guardado que no lo estuvo y por qué, sin puntajes ni envíos

### Requirement: Cada mes se procesa una sola vez
El sistema SHALL negarse a procesar un mes que ya está completado y SHALL exigir que los meses se procesen en orden.

#### Scenario: Segunda corrida del mismo mes
- **WHEN** se ejecuta el comando para un mes ya completado
- **THEN** la corrida no hace nada, informa que el mes ya fue procesado y la salida existente queda intacta

#### Scenario: Mes fuera de orden
- **WHEN** se pide procesar 202003 y 202002 todavía no fue procesado
- **THEN** la corrida termina con error y nombra el mes que falta

#### Scenario: Reintento después de una falla
- **WHEN** una corrida falló a mitad de camino y se vuelve a ejecutar el mismo mes
- **THEN** la corrida se completa y el resultado es igual al de una corrida sin fallas

#### Scenario: El proceso muere después de publicar
- **WHEN** el proceso muere con la salida ya publicada y el mes sin marcar como completado
- **THEN** el mes siguiente se rechaza hasta reintentar ese mes, y el reintento reconoce lo publicado, comprueba que
  está íntegro y sigue sin volver a calcular

#### Scenario: Falla después de publicar
- **WHEN** la salida del mes ya está publicada y falla la actualización del reporte o la copia de respaldo
- **THEN** la salida queda como está, y al reintentar el mes solo se ejecuta lo que faltaba

### Requirement: Corrida por etapas
El sistema SHALL ejecutar la corrida de un mes como una secuencia declarada de etapas, cada una con sus entradas y sus
salidas guardadas, de modo que una etapa se pueda ejecutar, probar y reemplazar sin modificar las demás.

#### Scenario: Etapa probada sola
- **WHEN** se ejecuta una etapa con las salidas guardadas de las anteriores
- **THEN** produce lo mismo que dentro de la corrida completa

#### Scenario: Mismos resultados que antes de ordenar en etapas
- **WHEN** se corre 202001–202006 con el mismo catálogo que la línea de base guardada antes de ordenar en etapas
- **THEN** las seis salidas son idénticas byte a byte a las de la línea de base

### Requirement: Resultados reproducibles
El sistema SHALL producir la misma salida al procesar un mes en el mismo entorno con la misma entrada, la misma
historia, el mismo catálogo de modelos y la misma configuración. Cuando la salida es la de una estrategia estática,
SHALL ser la misma también en otro entorno. Cuando es la de un reajuste, la diferencia entre entornos SHALL medirse y
anotarse, y con el plazo del reajuste en cero la salida SHALL ser la de la sustituta en cualquier entorno.

#### Scenario: Mismo mes en dos entornos
- **WHEN** se procesa un mes en dos entornos sin cambiar entrada, historia, catálogo ni configuración, con un catálogo
  sin reajuste recomendado o con el plazo del reajuste en cero
- **THEN** el archivo de salida es idéntico byte a byte al anterior

#### Scenario: Mismo mes dos veces en la misma máquina con reajuste
- **WHEN** se procesa dos veces un mes en la misma máquina, con el reajuste recomendado disponible las dos veces
- **THEN** los modelos reajustados tienen las mismas huellas y los dos archivos de salida son idénticos byte a byte

### Requirement: Resultado del comando
El sistema SHALL terminar cada corrida con un código de salida que distingue completado, fallido, rechazado, registro
inalcanzable y corrida reemplazada, y con un mensaje que dice qué hacer.

#### Scenario: Operador sin el tablero
- **WHEN** una corrida termina y el tablero no está disponible
- **THEN** el código de salida y el mensaje alcanzan para saber qué pasó y cuál es el comando siguiente

### Requirement: Producción con versión congelada
El sistema SHALL negarse a procesar un mes en el entorno de producción cuando el código tiene cambios sin commitear o
no corresponde a una versión etiquetada, y SHALL comprobar al empezar que la carpeta de trabajo y el registro son del
mismo entorno.

#### Scenario: Cambios sin commitear en producción
- **WHEN** se inicia una corrida de producción con cambios sin commitear
- **THEN** la corrida se rechaza sin procesar nada

#### Scenario: Carpeta de un entorno contra el registro de otro
- **WHEN** se inicia una corrida con una carpeta que no corresponde al registro al que se conectó
- **THEN** la corrida se rechaza sin procesar nada

### Requirement: Significado del puntaje tomado del catálogo
La corrida mensual SHALL tomar del catálogo en uso qué significa el puntaje de cada estrategia y SHALL dejarlo
registrado con la corrida, de modo que el reporte diga qué es la columna `probabilidad` de la salida sin suponerlo.

#### Scenario: Catálogo con un objetivo ponderado
- **WHEN** la corrida procesa un mes con un catálogo cuya estrategia recomendada se entrenó con BAJA+1 a peso 0,3
- **THEN** el registro de la corrida y el reporte de ese mes dicen que `probabilidad` es el puntaje de un objetivo con
  BAJA+1 a peso 0,3, y no P(BAJA+1 ∪ BAJA+2)

#### Scenario: Catálogo sin pesos
- **WHEN** la corrida procesa un mes con el catálogo de la clase
- **THEN** el registro y el reporte dicen lo mismo que antes de este requisito: P(BAJA+1 ∪ BAJA+2) para el binario y
  P(BAJA+2) para el multiclase

#### Scenario: Cambio de catálogo entre meses
- **WHEN** dos meses se procesaron con catálogos cuyos puntajes significan cosas distintas
- **THEN** el reporte muestra el significado de cada mes y en qué mes cambió

#### Scenario: Catálogo con BAJA+3
- **WHEN** la corrida procesa un mes con un catálogo cuya estrategia recomendada se entrenó con BAJA+3 a peso 0,25
- **THEN** el registro y el reporte dicen que `probabilidad` es un puntaje que incluye las bajas al tercer mes a peso
  0,25, y la corrida puntúa a los clientes del mes sin calcular ni leer ninguna etiqueta BAJA+3

### Requirement: Límite de tiempo de la consigna
El sistema SHALL completar la corrida de un mes, desde el inicio del comando hasta tener la salida y el reporte
actualizados, en menos de 15 minutos en una VM `n2-highmem-8`, y SHALL medir y guardar la duración de cada etapa. El
único límite de tiempo es el de la consigna: el sistema no aplica un techo propio más bajo.

#### Scenario: Corrida dentro del límite
- **WHEN** se procesa un mes del ensayo en una `n2-highmem-8`
- **THEN** la duración total registrada es menor que 15 minutos

#### Scenario: Catálogo elegido contra el límite
- **WHEN** se elige el catálogo de modelos para la corrida en clase
- **THEN** su mes más largo medido en una `n2-highmem-8` tarda menos de 15 minutos, y queda escrito cuánto le sobra

#### Scenario: Corrida larga sin aviso de techo
- **WHEN** una corrida llega a publicar la salida después de 600 s y antes de 900 s
- **THEN** la corrida termina sin dejar ningún aviso por el tiempo, y el reporte la muestra dentro del límite

### Requirement: Catálogo predeterminado respaldado
El catálogo predeterminado SHALL ser uno cuya recomendada (o, si la recomendada es un reajuste, su receta) cumplió la
regla de pliegues contra el predeterminado anterior, o uno que solo cambia respecto de él la ventana de entrenamiento
o el reentrenamiento en la corrida por una decisión del equipo escrita con su porqué; y SHALL tener escritos, medidos
con ese mismo catálogo, el control de tiempo de su mes más largo y un ensayo completo de 202001–202006. El ensayo MUST
NOT elegir catálogos.

#### Scenario: Carpeta nueva sin pedir catálogo
- **WHEN** se prepara una carpeta de ejecución nueva sin indicar catálogo
- **THEN** la carpeta queda con el catálogo predeterminado vigente y su nombre figura en lo que la corrida registra

#### Scenario: El tiempo o el ensayo no pasan
- **WHEN** el mes más largo supera el límite de la consigna o algún mes del ensayo falla sus verificaciones
- **THEN** el predeterminado no cambia y el motivo queda escrito

#### Scenario: Cambio por la ventana de entrenamiento
- **WHEN** el predeterminado pasa a un catálogo con la misma receta entrenada con más meses, o con reentrenamiento en
  la corrida
- **THEN** la decisión del equipo, la receta medida de la que sale y su control de tiempo y ensayo están escritos, y el
  ensayo se informa sin comparar para elegir

### Requirement: Cambio de predeterminado sin efecto hacia atrás
Cambiar el catálogo predeterminado MUST NOT alterar las carpetas de ejecución ya preparadas, y el predeterminado
anterior SHALL seguir disponible pidiéndolo por su nombre.

#### Scenario: Carpeta preparada antes del cambio
- **WHEN** se procesa un mes en una carpeta preparada con el predeterminado anterior
- **THEN** la corrida usa el catálogo con el que se preparó esa carpeta y sus salidas no cambian

#### Scenario: Predeterminado anterior pedido por nombre
- **WHEN** se prepara una carpeta nueva pidiendo `cf01`
- **THEN** la carpeta queda con `cf01` y la corrida produce las mismas salidas que antes del cambio

### Requirement: Reajuste mensual con receta fija
Cuando el catálogo trae una estrategia de reajuste, la corrida del mes M SHALL entrenarla aplicando la receta del
catálogo (hiperparámetros, rondas, muestreo, semillas y ventana) a los meses de la ventana, que no pasan de M−2, y
SHALL NOT elegir ni ajustar nada con los datos que llegan. La ventana SHALL ser la que la receta define a partir de M:
desde su primer mes hasta M−2, y, si la receta declara un máximo de meses, solo los últimos de ese máximo.

#### Scenario: Ventana con el máximo de meses
- **WHEN** la corrida procesa 202003 con una receta de primer mes 201903 y máximo de cinco meses
- **THEN** el reajuste entrena con 201909–202001 y con ningún otro mes

#### Scenario: Ventana sin tope
- **WHEN** la corrida procesa 202009 con una receta de primer mes 201903 sin máximo de meses
- **THEN** el reajuste entrena con 201903–202007, los diecisiete meses

#### Scenario: Ventana más corta que el máximo
- **WHEN** se procesa 201908 con una receta de primer mes 201903 y máximo de cinco meses
- **THEN** el reajuste entrena con 201903–201906, la misma ventana que el pliegue que valida 201908

#### Scenario: Mes sin clase madura en la ventana
- **WHEN** el reajuste recibe una ventana con un mes posterior a M−2, o distinta de la que la receta define para M
- **THEN** termina con error antes de entrenar y la estrategia queda no disponible para el mes

#### Scenario: Nada se elige en la corrida
- **WHEN** se entrena el reajuste de un mes
- **THEN** los hiperparámetros, las rondas, el muestreo, las semillas y el corte son los del catálogo cuya huella
  verificó la corrida, y el comando del reajuste no acepta ninguno de ellos como argumento

### Requirement: Reajuste dentro del límite de tiempo
El sistema SHALL dar al reajuste un plazo, contado desde el inicio del comando y menor que el límite de la corrida, y
SHALL terminar la corrida con las demás estrategias cuando el reajuste no terminó dentro del plazo o falló. Un
reajuste SHALL estar disponible solo si entrenó todas las semillas de la receta.

#### Scenario: Reajuste que no entra en el tiempo
- **WHEN** el reajuste no terminó al vencer su plazo
- **THEN** se interrumpe, esa estrategia queda marcada como no disponible para el mes con el motivo, queda un aviso en
  el registro y la corrida termina con las demás dentro del límite de la consigna

#### Scenario: Reajuste que falla
- **WHEN** el entrenamiento del reajuste termina con error (por memoria, porque faltan las variables de un mes de la
  ventana o por cualquier otro motivo)
- **THEN** la estrategia queda no disponible para el mes con el motivo y la corrida termina con las demás

#### Scenario: Reajuste a medias
- **WHEN** al vencer el plazo hay modelos de algunas semillas y no de todas
- **THEN** la estrategia queda no disponible y esos modelos no se usan para puntuar

#### Scenario: Plazo mínimo
- **WHEN** se procesa un mes con el plazo del reajuste en cero
- **THEN** el reajuste no se intenta y la corrida se completa; con el reajuste alternativo la salida es la misma que
  con cualquier otro plazo, y con el reajuste recomendado es la de su sustituta

#### Scenario: Reintento después de un reajuste
- **WHEN** se reintenta un mes cuya etapa de reajuste ya había terminado, disponible o no
- **THEN** el reintento usa lo que quedó guardado y no vuelve a entrenar

#### Scenario: Mes más largo medido
- **WHEN** se propone un catálogo con reajuste para la corrida
- **THEN** su mes más largo medido en una `n2-highmem-8` tarda menos de 15 minutos con el reajuste disponible, y queda
  escrito cuánto sobra y cuánto tardó el reajuste

#### Scenario: Semillas fijadas por el tiempo de la ventana más larga
- **WHEN** se fija la cantidad de semillas de un reajuste recomendado
- **THEN** sale de una medición de tiempo en una `n2-highmem-8` con una ventana del tamaño de la más larga que va a
  procesar la clase, escrita antes del ensayo, y es al menos cinco; si no llega a cinco, el reajuste no es la
  recomendación

### Requirement: Reajuste repetible en el mismo entorno
El sistema SHALL guardar los modelos reajustados de cada mes con un manifiesto (ventana, filas, semillas, tiempo y
huella de cada modelo) y SHALL producir modelos con la misma huella al repetir el reajuste de un mes en el mismo
entorno, con la misma historia y el mismo catálogo. Entre entornos distintos no se exige la misma huella: la
diferencia se mide y se anota. Con la ventana de un pliegue o de un catálogo estático, el reajuste SHALL reproducir
sus modelos con las mismas semillas.

#### Scenario: Dos veces en la misma máquina
- **WHEN** se repite el reajuste de un mes en la misma máquina con la misma historia y el mismo catálogo
- **THEN** los modelos tienen las mismas huellas

#### Scenario: Reajuste de un mes de 2019 contra su pliegue
- **WHEN** se reajusta 201909 o 201910 en la VM con la historia hasta ese mes
- **THEN** los modelos coinciden con los del pliegue que valida ese mes con las mismas semillas, o difieren en una
  cantidad medida y anotada

#### Scenario: Reajuste con la ventana del catálogo estático
- **WHEN** se reajusta 201912 en la VM con la receta de un reajuste cuya sustituta se entrenó con 201903–201910
- **THEN** los modelos coinciden con los primeros de la sustituta con las mismas semillas, o difieren en una cantidad
  medida y anotada

### Requirement: Cambio de catálogo en producción
Cuando el catálogo del entorno de producción cambia, el entorno SHALL rehacerse entero con el catálogo nuevo, desde
una versión etiquetada que lo pueda correr, y lo anterior SHALL quedar exportado y legible antes de vaciar nada. La
producción rehecha MUST pasar la comprobación de restauración (carpeta contra registro) antes de darse por lista.

#### Scenario: Respaldo antes de vaciar
- **WHEN** se va a vaciar el entorno de producción para cambiar su catálogo
- **THEN** la exportación del registro y la copia de la carpeta ya existen en el archivo y se pueden leer; si no, no se
  vacía nada

#### Scenario: Producción rehecha con el catálogo nuevo
- **WHEN** termina de rehacerse el entorno de producción
- **THEN** sus meses 202001–202006 figuran completados con el catálogo nuevo en el registro y en la carpeta, y la
  restauración en una máquina nueva dice que carpeta y registro coinciden

#### Scenario: Versión etiquetada que no puede correr el catálogo
- **WHEN** se intenta procesar un mes de producción desde una versión etiquetada cuyo código no puede verificar los
  modelos del catálogo de la carpeta
- **THEN** la corrida falla sin publicar nada

### Requirement: Respaldo puntuado sin reemplazar la salida
Con un catálogo que tiene una estrategia de respaldo, la corrida SHALL puntuarla todos los meses como a una
alternativa, con las variables que declara, y la salida SHALL ser siempre la de la recomendada, también en un mes
degradado. Con un catálogo sin respaldo, la salida y las decisiones SHALL ser las de antes de este requisito.

#### Scenario: Mes degradado
- **WHEN** se procesa un mes degradado con un catálogo con respaldo
- **THEN** `churn_<mes>.csv` tiene los puntajes y envíos de la recomendada, y el reporte del mes guarda los envíos del
  respaldo, su coincidencia con la salida y que la salida fue la recomendada

#### Scenario: Mes sano
- **WHEN** se procesa un mes sin degradar con un catálogo con respaldo
- **THEN** el respaldo se puntúa y se guarda como cualquier alternativa, y la salida es la de la recomendada

#### Scenario: Modelo del respaldo con otras variables
- **WHEN** un modelo del respaldo no tiene exactamente los nombres de las variables que declara su estrategia, en ese
  orden
- **THEN** la corrida termina con error antes de puntuar

#### Scenario: Catálogo sin respaldo
- **WHEN** se procesa un mes con el catálogo vigente, sin respaldo
- **THEN** la salida, las decisiones y el reporte del mes son idénticos a los de antes de este requisito

### Requirement: Salida del reajuste recomendado o de su sustituta
Con un catálogo cuyo reajuste es la recomendada, la salida del mes SHALL ser la del reajuste cuando está disponible y
la de su sustituta estática cuando no lo está, y el reporte del mes SHALL decir de cuál salió y, si fue la sustituta,
por qué. La sustituta SHALL puntuarse todos los meses como la primera alternativa. Con un catálogo cuyo reajuste es una
alternativa, la salida SHALL ser idéntica byte a byte con y sin la estrategia de reajuste.

#### Scenario: Reajuste disponible
- **WHEN** se procesa un mes y el reajuste recomendado termina todas sus semillas dentro del plazo
- **THEN** `churn_<mes>.csv` tiene los puntajes y envíos del reajuste con el corte heredado de la sustituta, y el
  reporte guarda los de la sustituta y la coincidencia entre los dos

#### Scenario: Reajuste no disponible
- **WHEN** el reajuste recomendado no termina dentro del plazo, falla o le faltan las variables de un mes
- **THEN** `churn_<mes>.csv` tiene los puntajes y envíos de la sustituta, idénticos a los de un catálogo con solo las
  estrategias estáticas, y el reporte dice que la salida salió de la sustituta y el motivo

#### Scenario: Mismo mes con y sin reajuste alternativo
- **WHEN** se procesa un mes con un catálogo y con el mismo catálogo más una estrategia de reajuste alternativa
- **THEN** los dos archivos de salida son idénticos byte a byte
