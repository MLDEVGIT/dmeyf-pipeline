# Spec Delta

## ADDED Requirements

### Requirement: Origen de la salida a la vista
Con un catálogo cuyo reajuste es la recomendación, el reporte y el tablero SHALL mostrar, para cada mes, de qué
estrategia salió la salida (el reajuste o su sustituta), con qué meses y cuántas semillas se reentrenó, cuánto tardó,
la coincidencia entre el reajuste y la sustituta y, cuando la salida salió de la sustituta, el motivo. La serie de la
recomendación SHALL marcar los meses en que salió de la sustituta. Lo mismo SHALL verse en la copia guardada del
reporte.

#### Scenario: Mes con la salida del reajuste
- **WHEN** se abre el reporte de un mes en que el reajuste recomendado estuvo disponible
- **THEN** dice que la salida salió del reajuste, con la ventana, las semillas, el tiempo y la coincidencia con la
  sustituta

#### Scenario: Mes con la salida de la sustituta
- **WHEN** se abre el reporte de un mes en que el reajuste recomendado no estuvo disponible
- **THEN** dice que la salida salió de la sustituta y por qué, y el mes aparece marcado en la serie de la recomendación

#### Scenario: Catálogo sin reajuste recomendado
- **WHEN** se abre el reporte de una carpeta con un catálogo sin reajuste recomendado
- **THEN** el reporte se ve como antes de este requisito
