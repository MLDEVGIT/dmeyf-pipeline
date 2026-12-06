# Spec Delta

## ADDED Requirements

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
