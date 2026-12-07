# Spec Delta

## MODIFIED Requirements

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

## REMOVED Requirements

### Requirement: Octubre sigue reservado
**Reason**: Decisión de Agustina del 7-dic (`docs/CONSIGNA.md`): usar todos los datos posibles. 201910 deja de estar
reservado para una evaluación final y pasa a ser la validación del quinto pliegue y un mes de entrenamiento.
**Migration**: Lo reemplaza «Ningún pliegue después de 201910». Las mediciones anteriores que dejaron 201910 sin leer
quedan como se hicieron; `PLAN_PRUEBAS.md` § 1 y § 2 llevan una nota fechada.

## ADDED Requirements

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
