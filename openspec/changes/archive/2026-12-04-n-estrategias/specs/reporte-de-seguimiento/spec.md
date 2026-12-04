# Spec Delta

## MODIFIED Requirements

### Requirement: Métricas disponibles sin la clase
El reporte SHALL mostrar para cada mes y estrategia, el mismo día de la corrida: cantidad de clientes y de envíos,
distribución de los puntajes, probabilidad mínima enviada, coincidencia entre las listas de envío de las estrategias y
entre las semillas de cada una, clientes nuevos sin historia y cambio respecto del mes anterior. «Cada estrategia» son
todas las del catálogo del mes, sean dos o más: la coincidencia se muestra de la recomendada contra cada alternativa.

#### Scenario: Mes recién procesado
- **WHEN** termina la corrida del mes M
- **THEN** esas métricas de M están en el reporte para cada estrategia

#### Scenario: Catálogo con tres estrategias
- **WHEN** se procesa un mes con un catálogo de tres estrategias
- **THEN** el reporte guardado y el tablero listan las tres, cada una con sus envíos, su distribución y su tiempo de
  inferencia, se puede filtrar por cualquiera de ellas, y la coincidencia aparece para cada alternativa

#### Scenario: Reporte guardado antes de admitir N estrategias
- **WHEN** se abre un reporte guardado generado con el catálogo de dos estrategias antes de este cambio
- **THEN** muestra sus dos estrategias y todas sus vistas como antes, y una ejecución nueva con dos estrategias
  produce los mismos datos del reporte que antes del cambio
