# Spec Delta

## MODIFIED Requirements

### Requirement: El ensayo no define nada
El sistema SHALL tratar las métricas con clase de 202001–202006 como seguimiento, y SHALL NOT usar esos meses para
elegir modelos, variables, hiperparámetros, cortes, recetas de reajuste, la ventana del catálogo, la cantidad de
semillas del reajuste ni qué estrategia es la recomendada. El reajuste de la corrida entrena con esos meses aplicando
su receta: eso no es elegir.

#### Scenario: Cambio de un corte
- **WHEN** se cambia el corte de una estrategia del catálogo
- **THEN** el catálogo cita como fuente un resultado calculado solo con meses de 2019

#### Scenario: Ganancia del ensayo
- **WHEN** el reporte muestra la ganancia realizada de un mes del ensayo
- **THEN** la corrida de ese mes y las siguientes usan los mismos modelos estáticos, la misma receta de reajuste y los
  mismos cortes que antes de conocerla

#### Scenario: Reajuste comparado en el ensayo
- **WHEN** el reporte del ensayo muestra la ganancia del reajuste junto a la de otra estrategia
- **THEN** la decisión sobre si el reajuste es la recomendación está escrita antes de correr ese ensayo (la medida con
  2019 o la decisión del equipo con su porqué) y no cambia por lo que el ensayo muestre

#### Scenario: Ensayo con el reajuste recomendado
- **WHEN** se corre el ensayo con un catálogo cuyo reajuste es la recomendación
- **THEN** la cantidad de semillas, la ventana y la receta ya están commiteadas, y el ensayo solo comprueba que los
  seis meses se completan dentro del límite con una salida válida
