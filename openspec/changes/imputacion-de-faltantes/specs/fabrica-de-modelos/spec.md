# Spec Delta

## ADDED Requirements

### Requirement: Relleno de faltantes declarado en el catálogo
El catálogo SHALL declarar el relleno de faltantes con el que se entrenaron sus modelos: el método, las variables
rellenables y, si el método usa un valor de reemplazo, ese valor por variable, aprendido solo con los meses de
entrenamiento. La fábrica SHALL entrenar con ese relleno y la corrida SHALL aplicar los mismos valores sin
recalcularlos. Un catálogo que no lo declara SHALL entrenarse igual que antes de este requisito.

#### Scenario: Catálogo sin relleno
- **WHEN** la fábrica entrena un catálogo que no declara relleno (por ejemplo, el de la clase)
- **THEN** obtiene los mismos modelos, con la misma huella, que antes de que existiera el relleno

#### Scenario: Valor de reemplazo aprendido en train
- **WHEN** se arma el catálogo de un brazo con último valor más reemplazo
- **THEN** el valor de reemplazo de cada variable es la mediana de sus valores observados en 201903–201906 (un valor
  que la variable tomó, del mismo tipo), y ningún mes posterior a 201906 interviene en el cálculo

#### Scenario: La corrida no recalcula el reemplazo
- **WHEN** la corrida procesa un mes con un catálogo con valor de reemplazo
- **THEN** usa los valores escritos en el catálogo, aunque la mediana de la historia disponible sea otra

#### Scenario: Relleno visible en el catálogo y en el manifiesto
- **WHEN** se consulta un catálogo o el manifiesto de su fábrica
- **THEN** dicen qué relleno se usó (o que no hay), cuántas variables son rellenables y cuáles quedaron fuera

#### Scenario: Relleno desconocido
- **WHEN** el catálogo declara un método de relleno que el sistema no conoce
- **THEN** la fábrica y la corrida terminan con error antes de calcular variables y nombran el método
