# Spec Delta

## MODIFIED Requirements

### Requirement: El ensayo no define nada
El sistema SHALL tratar las métricas con clase de 202001–202006 como seguimiento, y SHALL NOT usar esos meses para
elegir modelos, variables, hiperparámetros, cortes, recetas de reajuste ni qué estrategia es la recomendada. El
reajuste de la corrida entrena con esos meses aplicando su receta: eso no es elegir.

#### Scenario: Cambio de un corte
- **WHEN** se cambia el corte de una estrategia del catálogo
- **THEN** el catálogo cita como fuente un resultado calculado solo con meses de 2019

#### Scenario: Ganancia del ensayo
- **WHEN** el reporte muestra la ganancia realizada de un mes del ensayo
- **THEN** la corrida de ese mes y las siguientes usan los mismos modelos estáticos, la misma receta de reajuste y los
  mismos cortes que antes de conocerla

#### Scenario: Reajuste comparado en el ensayo
- **WHEN** el reporte del ensayo muestra la ganancia del reajuste junto a la de la recomendada
- **THEN** la evidencia sobre si el reajuste puede ser recomendada es la medida con 2019, escrita antes de correr ese
  ensayo, y no cambia por lo que el ensayo muestre
