# Spec Delta

## ADDED Requirements

### Requirement: Estrategia no disponible a la vista
El reporte y el tablero SHALL mostrar, para cada mes, si una estrategia que se entrena en la corrida estuvo disponible;
cuando no lo estuvo, SHALL decirlo con el motivo en lugar de mostrar ceros o dejar el mes en blanco, y cuando lo
estuvo SHALL mostrar con qué meses se entrenó y cuánto tardó.

#### Scenario: Mes sin reajuste
- **WHEN** se abre el reporte de un mes en que el reajuste no estuvo disponible
- **THEN** la estrategia figura como no disponible con el motivo, sin envíos, distribución ni coincidencia para ese
  mes, y las demás estrategias se ven como siempre

#### Scenario: Mes con reajuste
- **WHEN** se abre el reporte de un mes en que el reajuste estuvo disponible
- **THEN** se ven la ventana de meses con que se entrenó, la cantidad de semillas y el tiempo que tardó, además de las
  métricas de cualquier estrategia
