# Spec Delta

## MODIFIED Requirements

### Requirement: Reporte acumulativo actualizado en cada corrida
El sistema SHALL actualizar el reporte como parte de la corrida mensual, de modo que al terminar un mes el reporte
incluya ese mes y todos los anteriores, y SHALL dejar una copia en un único archivo que se abre sin servidor ni conexión.

#### Scenario: Después de seis meses
- **WHEN** se procesaron 202001 a 202006
- **THEN** el reporte muestra los seis meses en cada serie y la corrida no terminó hasta que estuvo actualizado

#### Scenario: Copia sin servidor
- **WHEN** se abre el archivo del reporte en una máquina sin conexión
- **THEN** se ven las mismas métricas que en el tablero, con sus gráficos

#### Scenario: Copia pública al día
- **WHEN** termina un mes en un entorno con copia pública
- **THEN** antes de que la corrida figure completada, la copia pública muestra ese mes completado y con su tiempo
  total, sin esperar al mes siguiente

#### Scenario: Copia que no se queda en caché
- **WHEN** se abre la copia pública o el tablero inmediatamente después de que se actualizó
- **THEN** se ve la versión nueva, no una guardada en una caché intermedia

### Requirement: Lectura desde tablas agregadas
Las tablas agregadas SHALL derivarse solo del registro y de los datos guardados, y SHALL actualizarse una vez publicado
el mes y únicamente para los meses que cambiaron: el que se procesó y el que maduró su clase.

#### Scenario: Reconstrucción completa
- **WHEN** se ejecuta el comando que vacía y reconstruye las tablas agregadas
- **THEN** el contenido es igual al que dejaron las actualizaciones incrementales

#### Scenario: Actualización repetida
- **WHEN** la actualización de las tablas agregadas se vuelve a ejecutar para el mismo mes
- **THEN** las tablas no tienen filas duplicadas y el contenido es el mismo

#### Scenario: Corrida que falla
- **WHEN** una corrida falla antes de publicar
- **THEN** las tablas agregadas no tienen ninguna fila de ese mes

#### Scenario: Reporte coherente con lo publicado
- **WHEN** el reporte incluye un mes
- **THEN** la salida y la historia de ese mes existen y coinciden con la huella registrada

### Requirement: Tablero con dirección fija
El tablero SHALL poder abrirse desde cualquier navegador con un enlace, sin acceso a la VM ni herramientas instaladas,
y SHALL mostrar solo agregados y eventos, nunca datos por cliente. La copia guardada del reporte SHALL tener también su
enlace, y el tablero SHALL mostrar en un solo enlace las corridas en vivo y el reporte de cada entorno.

#### Scenario: Alguien de afuera del equipo
- **WHEN** el tutor abre el enlace del tablero desde su máquina
- **THEN** ve las corridas y el reporte sin iniciar sesión ni instalar nada

#### Scenario: Error que nombra a un cliente
- **WHEN** una corrida falla con un mensaje que incluye un número de cliente, o registra quién la corrió
- **THEN** el tablero público no muestra el número de cliente, el detalle del error ni datos de la persona

#### Scenario: Datos privados
- **WHEN** alguien sin sesión pide la historia, las salidas o la exportación del registro
- **THEN** el pedido se rechaza

#### Scenario: Sin VM
- **WHEN** no hay ninguna VM de trabajo encendida
- **THEN** el tablero sigue mostrando las corridas y el reporte de los meses procesados

#### Scenario: Entorno con una versión anterior del registro
- **WHEN** el tablero muestra un entorno que quedó en una migración anterior (`produccion` con la versión de la clase)
- **THEN** se ven sus corridas en vivo y todo su reporte, sin migrarlo ni escribir en él

## ADDED Requirements

### Requirement: Una sola página para el tablero y el reporte guardado
El tablero en vivo y el reporte guardado SHALL ser la misma página con el mismo código. El reporte guardado SHALL
llevar sus datos incrustados y no abrir conexiones; el tablero en vivo SHALL agregarle las corridas y los avisos del
registro.

#### Scenario: Mismas cifras en los dos
- **WHEN** se compara un mes en el tablero en vivo y en el reporte guardado de la misma ejecución
- **THEN** cada cifra por mes es la misma y se ve en la misma vista

#### Scenario: Reporte guardado sin conexión
- **WHEN** se abre el reporte guardado sin red
- **THEN** muestra todas sus vistas de meses, indica de qué fecha es la copia y no intenta conectarse a ningún servidor

#### Scenario: Lo que solo existe en vivo
- **WHEN** el reporte guardado no tiene un dato que solo está en el registro, como las variables más importantes
- **THEN** la vista lo indica como «solo en el tablero en vivo», nunca como vacío ni como cero

### Requirement: Reporte calculado desde lo publicado
Las cifras por mes del reporte SHALL calcularse en un solo lugar, a partir de lo publicado en la carpeta de ejecución, y SHALL
estar disponible con o sin base del registro.

#### Scenario: Sin base
- **WHEN** una ejecución corre sin base del registro
- **THEN** el reporte guardado se genera con todos los meses completados y sus métricas

#### Scenario: Reporte que no se puede leer
- **WHEN** el tablero en vivo no logra leer el reporte publicado de un entorno
- **THEN** las corridas y los avisos se siguen viendo en vivo, y las vistas de meses dicen que no está disponible y por qué

### Requirement: Entornos y permisos sin pasos a mano
El tablero SHALL mostrar cada esquema que tiene registro (los entornos compartidos y los de pruebas de cada
integrante), sin una lista configurada y sin dar permisos por esquema ni por tabla, y SHALL leer la base sin poder
escribirla.

#### Scenario: Entorno nuevo
- **WHEN** se crea un entorno compartido y se le aplican las migraciones
- **THEN** el tablero lo lista y muestra sus corridas, sin cambiar la configuración del tablero ni dar permisos a mano

#### Scenario: Tabla nueva del tablero
- **WHEN** una migración agrega una tabla que el tablero lee y se aplica a un entorno
- **THEN** el tablero la lee en ese entorno sin otro paso

#### Scenario: Tabla con datos por cliente
- **WHEN** un entorno tiene tablas con datos por cliente, o una migración agrega una tabla nueva
- **THEN** el tablero público no la muestra: sus consultas son fijas y devuelve una lista cerrada de campos

#### Scenario: Esquema de pruebas de un integrante
- **WHEN** un integrante aplica las migraciones a su propio esquema de pruebas
- **THEN** el tablero lo lista junto a los entornos compartidos, sin dar permisos a mano

#### Scenario: El tablero no escribe
- **WHEN** el tablero intenta escribir en cualquier esquema
- **THEN** la base lo rechaza

### Requirement: Despliegue del tablero sin pasos a mano y sin enlace roto
Un cambio del tablero mergeado a la rama principal SHALL quedar en el enlace público sin pasos a mano, y SHALL recibir
tráfico solo después de que la revisión nueva respondió bien una prueba de humo.

#### Scenario: Cambio mergeado
- **WHEN** se mergea a la rama principal un cambio en cualquier archivo del tablero, incluido uno nuevo
- **THEN** el enlace público lo muestra sin correr nada a mano

#### Scenario: Revisión rota
- **WHEN** la revisión nueva no responde bien la prueba de humo
- **THEN** el enlace sigue sirviendo la revisión anterior y el despliegue queda marcado como fallido

#### Scenario: Cambio propuesto sin mergear
- **WHEN** se abre un pedido de cambios que toca el tablero
- **THEN** no se despliega nada
