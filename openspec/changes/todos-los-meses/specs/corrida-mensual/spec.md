# Spec Delta

## MODIFIED Requirements

### Requirement: Varias estrategias, una recomendación
El sistema SHALL puntuar cada mes con al menos dos estrategias, publicar en la salida solo la recomendación y guardar
los puntajes y envíos de todas las disponibles ese mes para compararlas en el reporte. El catálogo SHALL tener
exactamente una recomendada; las demás son alternativas y su cantidad no SHALL requerir cambios en ninguna etapa. Una
estrategia entrenada en la corrida puede no estar disponible un mes. La salida SHALL existir todos los meses: es la de
la recomendada estática o, cuando la recomendada es un reajuste, la del reajuste si está disponible y la de su
sustituta estática si no.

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

### Requirement: Catálogo predeterminado respaldado
El catálogo que la corrida usa cuando no se le pide otro SHALL ser uno cuya estrategia recomendada (o, si es un
reajuste, su receta) cumplió la regla de mejora con pliegues contra el predeterminado anterior, o uno que solo cambia
respecto de él la ventana de entrenamiento o el reentrenamiento en la corrida por una decisión del equipo escrita con
su porqué; y SHALL tener escritos, medidos con ese mismo catálogo, el control de tiempo de su mes más largo y un ensayo
completo de 202001–202006. El ensayo MUST NOT usarse para elegir entre catálogos.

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

### Requirement: Reajuste repetible en el mismo entorno
El sistema SHALL guardar los modelos reajustados de cada mes con un manifiesto que dice la ventana, las filas, las
semillas, el tiempo y la huella de cada modelo, y SHALL producir modelos con la misma huella al repetir el reajuste de
un mes en el mismo entorno con la misma historia y el mismo catálogo. Entre entornos distintos no se exige la misma
huella: la diferencia se mide y se anota. Con la ventana de un pliegue o la de un catálogo estático, el reajuste SHALL
reproducir sus modelos con las mismas semillas.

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

## REMOVED Requirements

### Requirement: La salida no depende del reajuste
**Reason**: Decisión de Agustina del 7-dic (`docs/CONSIGNA.md`): el reentrenamiento con todos los meses con clase es la
recomendación cuando termina dentro del plazo. La salida pasa a depender del reajuste en los catálogos que lo declaran
recomendado.
**Migration**: Lo reemplaza «Salida del reajuste recomendado o de su sustituta». Con un catálogo con el reajuste como
alternativa (`cf01_rj`), la salida sigue sin depender de él, por «Varias estrategias, una recomendación».

## ADDED Requirements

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
