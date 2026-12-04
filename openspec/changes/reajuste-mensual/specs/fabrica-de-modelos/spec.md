# Spec Delta

## ADDED Requirements

### Requirement: Receta de reajuste en el catálogo
El catálogo SHALL poder declarar una estrategia de reajuste: una alternativa sin modelos propios, con una receta que
fija los hiperparámetros, las rondas, las semillas, la ventana de meses (primer mes, máximo de meses y último mes
M−2), el muestreo de CONTINUA y el plazo, y con una política de corte. La receta SHALL definirse solo con meses de
2019 y SHALL citar la medición que la respalda. Sin otra decisión medida, la receta SHALL entrenar con todas las filas,
sin muestreo de CONTINUA.

#### Scenario: Receta completa
- **WHEN** se consulta la estrategia de reajuste de un catálogo
- **THEN** el catálogo dice sus hiperparámetros, rondas, semillas, ventana, muestreo (ninguno), plazo, el tiempo medido
  en la VM y de dónde sale cada uno

#### Scenario: Receta incompleta
- **WHEN** se arma o se carga un catálogo cuya estrategia de reajuste no trae alguno de esos campos
- **THEN** se rechaza y el mensaje nombra el campo que falta

#### Scenario: Corte heredado
- **WHEN** la estrategia de reajuste usa el corte de la estrategia estática del mismo objetivo
- **THEN** el catálogo dice de qué estrategia lo hereda y que no se volvió a derivar para el reajuste

#### Scenario: Estrategias estáticas sin cambios
- **WHEN** se agrega una estrategia de reajuste a un catálogo publicado
- **THEN** las estrategias estáticas conservan sus archivos, sus huellas y sus cortes

## MODIFIED Requirements

### Requirement: Meses permitidos para definir modelos
La fábrica SHALL usar solo los meses 201901–201912 para elegir hiperparámetros, variables, estrategias, recetas de
reajuste y políticas de corte, con BAJA+2 definida hasta 201910. La única excepción al uso de meses posteriores para
entrenar SHALL ser el reajuste de la corrida mensual, que aplica una receta ya fijada a los meses que llegan y no
elige nada; la fábrica SHALL seguir rechazando esos meses.

#### Scenario: Intento de usar 2020
- **WHEN** se configura la fábrica con un mes posterior a 201912
- **THEN** la fábrica termina con error antes de entrenar

#### Scenario: Roles de los meses declarados
- **WHEN** termina una corrida de la fábrica
- **THEN** el catálogo indica qué meses se usaron para entrenar, cuáles para elegir (hiperparámetros y cortes) y cuál
  queda reservado para la evaluación final

#### Scenario: Mes de la evaluación final bloqueado
- **WHEN** un experimento intenta leer la clase del mes reservado para la evaluación final
- **THEN** termina con error, salvo en la evaluación final misma, que se corre una sola vez

#### Scenario: Reajuste de la corrida con meses de 2020
- **WHEN** la corrida mensual procesa 202003 con un catálogo con estrategia de reajuste
- **THEN** el reajuste entrena con meses de la ventana posteriores a 201912 aplicando la receta sin cambios, y la
  fábrica, configurada con esos mismos meses, sigue terminando con error

#### Scenario: Receta definida con 2019
- **WHEN** se cambia un campo de la receta de reajuste
- **THEN** el catálogo cita como fuente un resultado calculado solo con meses de 2019, o una medición de tiempo
