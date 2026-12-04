# Spec Delta

## ADDED Requirements

### Requirement: Reajuste mensual con receta fija
Cuando el catálogo trae una estrategia de reajuste, la corrida del mes M SHALL entrenarla aplicando la receta del
catálogo (hiperparámetros, rondas, semillas y ventana) a los meses de la ventana, que no pasan de M−2, y SHALL NOT
elegir ni ajustar nada con los datos que llegan. La ventana SHALL ser la que la receta define a partir de M: desde su
primer mes hasta M−2 mientras no supere su máximo de meses, y después los últimos de ese máximo.

#### Scenario: Ventana con el máximo de meses
- **WHEN** la corrida procesa 202003 con una receta de primer mes 201903 y máximo de cinco meses
- **THEN** el reajuste entrena con 201909–202001 y con ningún otro mes

#### Scenario: Ventana más corta que el máximo
- **WHEN** se procesa 201908 con esa receta
- **THEN** el reajuste entrena con 201903–201906, la misma ventana que el pliegue que valida 201908

#### Scenario: Mes sin clase madura en la ventana
- **WHEN** el reajuste recibe una ventana con un mes posterior a M−2, o distinta de la que la receta define para M
- **THEN** termina con error antes de entrenar y la estrategia queda no disponible para el mes

#### Scenario: Nada se elige en la corrida
- **WHEN** se entrena el reajuste de un mes
- **THEN** los hiperparámetros, las rondas, las semillas y el corte son los del catálogo cuya huella verificó la
  corrida, y el comando del reajuste no acepta ninguno de ellos como argumento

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
- **THEN** el reajuste no se intenta, la corrida se completa y la salida es la misma que con cualquier otro plazo

#### Scenario: Reintento después de un reajuste
- **WHEN** se reintenta un mes cuya etapa de reajuste ya había terminado, disponible o no
- **THEN** el reintento usa lo que quedó guardado y no vuelve a entrenar

#### Scenario: Mes más largo medido
- **WHEN** se propone un catálogo con reajuste para la corrida
- **THEN** su mes más largo medido en una `n2-highmem-8` tarda menos de 15 minutos con el reajuste disponible, y queda
  escrito cuánto sobra y cuánto tardó el reajuste

### Requirement: La salida no depende del reajuste
La estrategia de reajuste SHALL ser una alternativa: el sistema SHALL rechazar un catálogo que la declara recomendada,
y el archivo de salida SHALL ser idéntico byte a byte con y sin la estrategia de reajuste en el catálogo, esté
disponible o no ese mes.

#### Scenario: Mismo mes con y sin reajuste
- **WHEN** se procesa un mes con un catálogo y con el mismo catálogo más una estrategia de reajuste
- **THEN** los dos archivos de salida son idénticos byte a byte

#### Scenario: Reajuste declarado recomendada
- **WHEN** se prepara una ejecución o se corre un mes con un catálogo cuya estrategia recomendada es de reajuste
- **THEN** se rechaza antes de puntuar y el mensaje lo dice

### Requirement: Reajuste repetible en el mismo entorno
El sistema SHALL guardar los modelos reajustados de cada mes con un manifiesto que dice la ventana, las filas, las
semillas, el tiempo y la huella de cada modelo, y SHALL producir modelos con la misma huella al repetir el reajuste de
un mes en el mismo entorno con la misma historia y el mismo catálogo. Entre entornos distintos no se exige la misma
huella: la diferencia se mide y se anota.

#### Scenario: Dos veces en la misma máquina
- **WHEN** se repite el reajuste de un mes en la misma máquina con la misma historia y el mismo catálogo
- **THEN** los modelos tienen las mismas huellas

#### Scenario: Reajuste de un mes de 2019 contra su pliegue
- **WHEN** se reajusta 201909 en la VM con la historia hasta 201909
- **THEN** los modelos coinciden con los del pliegue que valida 201909 con las mismas semillas, o difieren en una
  cantidad medida y anotada

## MODIFIED Requirements

### Requirement: Varias estrategias, una recomendación
El sistema SHALL puntuar cada mes con al menos dos estrategias y publicar en la salida la de una sola, la estrategia
recomendada, guardando los puntajes y los envíos de todas las disponibles ese mes para compararlas en el reporte. El
catálogo SHALL tener exactamente una estrategia recomendada; las demás son alternativas, y su cantidad no SHALL
requerir cambios en ninguna etapa de la corrida. Una alternativa que se entrena en la corrida puede no estar
disponible en un mes; la recomendada SHALL estar disponible siempre.

#### Scenario: Estrategias alternativas guardadas
- **WHEN** termina la corrida de un mes
- **THEN** están guardados los puntajes y la marca de envío de cada estrategia disponible ese mes, y la salida
  coincide con los de la recomendada

#### Scenario: Misma recomendada todos los meses
- **WHEN** un mes llega con muchas variables rotas
- **THEN** la salida sigue siendo la de la estrategia recomendada y `probabilidad` significa lo mismo que en los demás
  meses

#### Scenario: Catálogo con tres estrategias
- **WHEN** se procesa un mes con un catálogo de una recomendada y dos alternativas
- **THEN** la corrida termina sin modificar ninguna etapa, la salida tiene una fila por cliente con los puntajes y
  envíos de la recomendada, y quedan guardados los puntajes, envíos y la coincidencia con la recomendada de cada
  alternativa

#### Scenario: Catálogo de dos estrategias como antes
- **WHEN** se procesa un mes con un catálogo de una recomendada y una alternativa
- **THEN** la salida y las decisiones son idénticas byte a byte a las que daba la corrida antes de admitir N
  estrategias

#### Scenario: Catálogo mal formado
- **WHEN** se prepara una ejecución o se corre un mes con un catálogo con menos de dos estrategias, sin recomendada,
  con más de una recomendada, con un rol que no es recomendada ni alternativa o con dos estrategias del mismo nombre
- **THEN** se rechaza antes de puntuar y el mensaje dice cuál de esas condiciones no se cumple

#### Scenario: Alternativa no disponible en un mes
- **WHEN** la estrategia de reajuste no está disponible en un mes
- **THEN** la corrida se completa, la salida es la de la recomendada, quedan guardados los puntajes y envíos de las
  demás, y de la no disponible queda guardado que no lo estuvo y por qué, sin puntajes ni envíos
