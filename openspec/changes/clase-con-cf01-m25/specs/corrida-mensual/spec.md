# Spec Delta

## ADDED Requirements

### Requirement: Cambio de catálogo en producción
Cuando el catálogo del entorno de producción cambia, el entorno SHALL rehacerse entero con el catálogo nuevo, desde
una versión etiquetada que lo pueda correr, y lo anterior SHALL quedar exportado y legible antes de vaciar nada. La
producción rehecha MUST pasar la comprobación de restauración (carpeta contra registro) antes de darse por lista.

#### Scenario: Respaldo antes de vaciar
- **WHEN** se va a vaciar el entorno de producción para cambiar su catálogo
- **THEN** la exportación del registro y la copia de la carpeta ya existen en el archivo y se pueden leer; si no, no se
  vacía nada

#### Scenario: Producción rehecha con el catálogo nuevo
- **WHEN** termina de rehacerse el entorno de producción
- **THEN** sus meses 202001–202006 figuran completados con el catálogo nuevo en el registro y en la carpeta, y la
  restauración en una máquina nueva dice que carpeta y registro coinciden

#### Scenario: Versión etiquetada que no puede correr el catálogo
- **WHEN** se intenta procesar un mes de producción desde una versión etiquetada cuyo código no puede verificar los
  modelos del catálogo de la carpeta
- **THEN** la corrida falla sin publicar nada
