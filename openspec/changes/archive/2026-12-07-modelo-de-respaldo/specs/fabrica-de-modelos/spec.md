# Spec Delta

## ADDED Requirements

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
