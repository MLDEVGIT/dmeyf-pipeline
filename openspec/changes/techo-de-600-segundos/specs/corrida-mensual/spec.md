# Spec Delta

## MODIFIED Requirements

### Requirement: Límite de tiempo
El sistema SHALL completar la corrida de un mes, desde el inicio del comando hasta tener la salida y el reporte
actualizados, en menos de 15 minutos en una VM `n2-highmem-8`, y SHALL medir y guardar la duración de cada etapa.

#### Scenario: Corrida dentro del límite
- **WHEN** se procesa un mes del ensayo en una `n2-highmem-8`
- **THEN** la duración total registrada es menor que 15 minutos

#### Scenario: Catálogo elegido con margen
- **WHEN** se elige el catálogo de modelos para la corrida en clase
- **THEN** su tiempo por mes medido en una `n2-highmem-8` no supera el techo propio de 600 s

#### Scenario: Corrida que pasa el techo propio
- **WHEN** una corrida llega a publicar la salida después de 600 s
- **THEN** la corrida sigue y termina, y deja un aviso en el registro con el tiempo hasta publicar y el techo
