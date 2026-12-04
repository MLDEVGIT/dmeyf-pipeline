# Spec Delta

## REMOVED Requirements

### Requirement: Límite de tiempo
**Reason**: Traía dos escenarios del techo propio de 600 s («Catálogo elegido con margen» y «Corrida que pasa el techo
propio»). El equipo sacó ese techo el 3-dic: el único límite es el de la consigna.
**Migration**: Lo reemplaza «Límite de tiempo de la consigna», que conserva el límite de 15 minutos y la medición por
etapa. El aviso `tiempo_cerca_del_limite` deja de emitirse; los ya registrados quedan como están.

## ADDED Requirements

### Requirement: Límite de tiempo de la consigna
El sistema SHALL completar la corrida de un mes, desde el inicio del comando hasta tener la salida y el reporte
actualizados, en menos de 15 minutos en una VM `n2-highmem-8`, y SHALL medir y guardar la duración de cada etapa. El
único límite de tiempo es el de la consigna: el sistema no aplica un techo propio más bajo.

#### Scenario: Corrida dentro del límite
- **WHEN** se procesa un mes del ensayo en una `n2-highmem-8`
- **THEN** la duración total registrada es menor que 15 minutos

#### Scenario: Catálogo elegido contra el límite
- **WHEN** se elige el catálogo de modelos para la corrida en clase
- **THEN** su mes más largo medido en una `n2-highmem-8` tarda menos de 15 minutos, y queda escrito cuánto le sobra

#### Scenario: Corrida larga sin aviso de techo
- **WHEN** una corrida llega a publicar la salida después de 600 s y antes de 900 s
- **THEN** la corrida termina sin dejar ningún aviso por el tiempo, y el reporte la muestra dentro del límite
