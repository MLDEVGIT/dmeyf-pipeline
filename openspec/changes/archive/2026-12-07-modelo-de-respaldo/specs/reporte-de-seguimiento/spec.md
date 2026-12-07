# Spec Delta

## ADDED Requirements

### Requirement: Respaldo a la vista en los meses degradados
El reporte y el tablero SHALL mostrar al respaldo como a cualquier estrategia todos los meses y, en un mes degradado,
SHALL decir además cuántos clientes habría enviado el respaldo, cuánto coincide con la salida y que la salida fue la de
la recomendada.

#### Scenario: Mes degradado con respaldo
- **WHEN** se abre el reporte de un mes degradado procesado con un catálogo con respaldo
- **THEN** la nota de calidad de ese mes dice los envíos del respaldo, la coincidencia con la recomendada y que la
  salida fue la recomendada

#### Scenario: Mes sano con respaldo
- **WHEN** se abre el reporte de un mes sano procesado con un catálogo con respaldo
- **THEN** el respaldo aparece como una alternativa más, sin la nota del mes degradado

#### Scenario: Catálogo sin respaldo
- **WHEN** se abre el reporte de meses procesados con un catálogo sin respaldo
- **THEN** los datos del reporte son los de antes de este requisito
