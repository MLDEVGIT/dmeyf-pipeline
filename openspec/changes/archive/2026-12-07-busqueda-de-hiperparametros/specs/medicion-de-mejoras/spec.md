# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
