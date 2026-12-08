## ADDED Requirements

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
