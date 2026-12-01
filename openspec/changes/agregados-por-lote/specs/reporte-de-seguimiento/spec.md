# Spec Delta

## ADDED Requirements

### Requirement: Tablas agregadas al día en segundos desde cualquier máquina
La actualización de las tablas agregadas de un mes SHALL hacer una cantidad acotada de idas y vueltas con la base, que
no crece con los meses de historia, la cantidad de variables ni los puntos de la curva de ganancia, de modo que termine
en segundos tanto desde una VM de la región de la base como desde una notebook lejos de ella. El contenido de las
tablas SHALL ser el mismo que deja la escritura fila por fila.

#### Scenario: Más historia, mismas idas y vueltas
- **WHEN** se actualizan las tablas agregadas del mismo mes, una vez con 2 meses de historia y otra con 12, y en los dos
  casos madura la clase de M−2
- **THEN** la cantidad de idas y vueltas con la base es la misma en los dos casos y no pasa de 100

#### Scenario: Desde una notebook
- **WHEN** un integrante procesa un mes desde su notebook, con ≈ 170 ms de latencia hasta la base
- **THEN** la etapa que actualiza las tablas agregadas tarda menos de 30 s, y el mes queda completado sin esperar más

#### Scenario: Mismas tablas que con una sentencia por fila
- **WHEN** se actualizan las tablas agregadas de tres meses seguidos, uno de los cuales madura la clase de M−2, una
  vez escribiendo cada tabla de una vez y, en otro esquema, escribiendo una fila por sentencia como antes del cambio
- **THEN** las tablas de los dos esquemas tienen las mismas filas, salvo la hora de escritura
