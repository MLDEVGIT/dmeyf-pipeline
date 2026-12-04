# Spec Delta

## MODIFIED Requirements

### Requirement: Significado del puntaje tomado del catálogo
La corrida mensual SHALL tomar del catálogo en uso qué significa el puntaje de cada estrategia y SHALL dejarlo
registrado con la corrida, de modo que el reporte diga qué es la columna `probabilidad` de la salida sin suponerlo.

#### Scenario: Catálogo con un objetivo ponderado
- **WHEN** la corrida procesa un mes con un catálogo cuya estrategia recomendada se entrenó con BAJA+1 a peso 0,3
- **THEN** el registro de la corrida y el reporte de ese mes dicen que `probabilidad` es el puntaje de un objetivo con
  BAJA+1 a peso 0,3, y no P(BAJA+1 ∪ BAJA+2)

#### Scenario: Catálogo sin pesos
- **WHEN** la corrida procesa un mes con el catálogo de la clase
- **THEN** el registro y el reporte dicen lo mismo que antes de este requisito: P(BAJA+1 ∪ BAJA+2) para el binario y
  P(BAJA+2) para el multiclase

#### Scenario: Cambio de catálogo entre meses
- **WHEN** dos meses se procesaron con catálogos cuyos puntajes significan cosas distintas
- **THEN** el reporte muestra el significado de cada mes y en qué mes cambió

#### Scenario: Catálogo con BAJA+3
- **WHEN** la corrida procesa un mes con un catálogo cuya estrategia recomendada se entrenó con BAJA+3 a peso 0,25
- **THEN** el registro y el reporte dicen que `probabilidad` es un puntaje que incluye las bajas al tercer mes a peso
  0,25, y la corrida puntúa a los clientes del mes sin calcular ni leer ninguna etiqueta BAJA+3
