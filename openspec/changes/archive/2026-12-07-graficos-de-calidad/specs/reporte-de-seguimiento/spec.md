# Spec Delta

## MODIFIED Requirements

### Requirement: Calidad de datos por mes
El reporte SHALL mostrar un mapa de variables por mes con la proporción de ceros y de faltantes, la cantidad de
variables rotas por mes, los meses degradados, las variables con cambio de régimen y qué tratamiento se aplicó.
El mapa SHALL ser una grilla con todas las variables del esquema y todos los meses desde 201901 hasta el último
procesado, que marca en un color las variables rotas o con cambio de régimen, en otro las que superan el umbral de
PSI, y como sin dato las celdas que no tienen información; cada celda SHALL decir sus ceros, faltantes, PSI y
decisión. El reporte SHALL mostrar además la evolución de ceros y faltantes del dataset entero por mes, con una tabla
por mes de columnas anómalas, y la cantidad de variables con cada señal por mes.

#### Scenario: Mes con variables rotas
- **WHEN** se procesó un mes con variables rotas
- **THEN** el mapa las destaca en ese mes y se indica cuántas se trataron y qué meses siguientes heredan variables
  históricas faltantes

#### Scenario: Variable con PSI alto
- **WHEN** una variable supera el umbral de PSI en un mes
- **THEN** su celda de ese mes se marca con el color de PSI y dice el valor, aunque la variable no esté rota

#### Scenario: Meses de 2019 en el mapa
- **WHEN** alguien abre el reporte después del primer mes procesado
- **THEN** el mapa muestra también 201901–201912 con sus ceros, faltantes y variables rotas, sin PSI (es la referencia)

#### Scenario: Reporte armado con una versión anterior
- **WHEN** el reporte de un mes no trae el PSI por variable o la historia de 2019
- **THEN** esas celdas figuran sin dato y el gráfico lo dice, en lugar de mostrarlas sanas

#### Scenario: Dataset entero
- **WHEN** alguien mira la calidad de datos de varios meses
- **THEN** ve en un gráfico el % de celdas en 0 entre las observadas y el % de celdas faltantes de cada mes, y en una
  tabla por mes cuántas columnas quedaron todas en 0, 100 % nulas, constantes o con cambio de tasa de nulos

## ADDED Requirements

### Requirement: PSI por variable y deriva de las variables más importantes
El reporte SHALL mostrar, para el mes que se elija, las variables de mayor PSI con los umbrales marcados, y la
evolución mes a mes del PSI de las variables más importantes de la estrategia recomendada según el catálogo de cada
mes. Estos gráficos SHALL salir de la carpeta de ejecución, así que también están en el reporte guardado.

#### Scenario: Mes elegido
- **WHEN** alguien elige un mes en el gráfico de PSI
- **THEN** ve las 20 variables de mayor PSI de ese mes, ordenadas, con las líneas de 0,10 y 0,25

#### Scenario: Variables importantes con deriva
- **WHEN** una de las 10 variables más importantes de la recomendada supera el umbral de PSI en un mes
- **THEN** su línea pasa la marca del umbral en ese mes y se ve cuál es

#### Scenario: Copia sin conexión
- **WHEN** se abre el reporte guardado sin conexión
- **THEN** la grilla, el gráfico del dataset entero, el PSI por variable y la deriva de las importantes se ven igual
  que en el tablero en vivo
