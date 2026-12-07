# Spec Delta

## MODIFIED Requirements

### Requirement: Variables de los meses de la ventana disponibles
Cuando el catálogo trae una estrategia de reajuste, el sistema SHALL conservar las variables calculadas de cada mes
procesado y SHALL calcular, al preparar la carpeta de ejecución y con la misma definición, las de los meses anteriores
que una ventana de reajuste puede necesitar (desde el primer mes de la receta, o los del máximo de meses si lo
declara), de modo que el reajuste lea las variables de su ventana sin recalcularlas. Con un catálogo sin reajuste la
carpeta SHALL quedar como antes.

#### Scenario: Mes procesado
- **WHEN** termina la corrida del mes M con un catálogo con reajuste
- **THEN** las variables de M quedan guardadas donde las va a leer el reajuste de los meses siguientes

#### Scenario: Catálogo sin reajuste
- **WHEN** se prepara una carpeta y se procesa un mes con un catálogo sin estrategia de reajuste
- **THEN** no se guardan variables aparte ni modelos reajustados, y el diagnóstico del mes es el de siempre

#### Scenario: Meses anteriores al primero
- **WHEN** se prepara una carpeta cuyo primer mes a procesar es 202001, con un catálogo de ventana máxima de cinco meses
- **THEN** quedan guardadas las variables de 201907–201912, calculadas con el tratamiento que declara el catálogo

#### Scenario: Meses anteriores al primero sin máximo de meses
- **WHEN** se prepara una carpeta cuyo primer mes a procesar es 202001, con un catálogo de ventana desde 201903 sin
  máximo
- **THEN** quedan guardadas las variables de 201903–201912, calculadas con el tratamiento que declara el catálogo

#### Scenario: Guardadas igual que recalculadas
- **WHEN** se comparan las variables guardadas de un mes con las que da calcularlo otra vez con la historia hasta un
  mes posterior
- **THEN** son iguales valor por valor

#### Scenario: Falta un mes de la ventana
- **WHEN** el reajuste no encuentra las variables de un mes de su ventana
- **THEN** no las recalcula: la estrategia queda no disponible para el mes y el motivo nombra el mes que falta
