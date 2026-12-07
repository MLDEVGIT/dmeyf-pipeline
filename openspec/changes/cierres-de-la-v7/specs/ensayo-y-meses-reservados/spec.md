# Spec Delta

## MODIFIED Requirements

### Requirement: Muestra de prueba
El sistema SHALL poder ejecutar el ensayo y la fábrica sobre una muestra reducida de clientes, con el mismo código y la
misma configuración que la versión completa salvo el tamaño. Sobre la muestra, los comandos del README SHALL correr tal
como están escritos con el catálogo activo, incluida la bajada de sus modelos, tanto con el reentrenamiento de la
corrida encendido como con el reentrenamiento apagado (`DMEYF_REAJUSTE_PLAZO_S=0`). La bajada de modelos SHALL
funcionar con la cuenta de cualquier integrante a la que se le dio acceso de lectura al bucket, sin credenciales de
otra persona; el README SHALL decir qué acceso hace falta y quién lo da.

#### Scenario: Ensayo corto
- **WHEN** se ejecuta el ensayo con la muestra de prueba en una notebook de 16 GB
- **THEN** termina en pocos minutos y pasa por todas las etapas

#### Scenario: Catálogo activo con reentrenamiento sobre la muestra
- **WHEN** un integrante sigue los comandos del README sobre la muestra con el catálogo activo y el reentrenamiento
  encendido
- **THEN** cada mes del ensayo de la muestra termina completado, y el reporte de cada mes dice si la salida salió del
  reentrenamiento o de la sustituta, con el motivo

#### Scenario: Catálogo activo sin reentrenamiento sobre la muestra
- **WHEN** se corren los mismos comandos con `DMEYF_REAJUSTE_PLAZO_S=0`
- **THEN** cada mes termina completado con la salida de la sustituta y el reporte dice que el reentrenamiento no se
  intentó

#### Scenario: Integrante sin acceso al bucket
- **WHEN** un integrante sin acceso de lectura al bucket pide bajar los modelos del catálogo
- **THEN** el comando termina con error antes de escribir ningún modelo, y el README dice qué acceso pedir y a quién
