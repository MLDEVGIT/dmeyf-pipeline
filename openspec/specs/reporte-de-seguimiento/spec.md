# reporte-de-seguimiento Specification

## Purpose
Muestra, mes tras mes, cómo se comportan los modelos y los datos en producción y cómo va cada corrida, para que quien
lo mire pueda decidir si confiar en los scores, cambiar de estrategia o reentrenar.

## Requirements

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

### Requirement: Estado de las corridas en vivo
El tablero SHALL mostrar la lista de corridas y, para cada una, sus etapas en orden con estado, duración y eventos,
actualizándose solo mientras la corrida avanza, sin intervenir en ella.

#### Scenario: Corrida en curso
- **WHEN** hay una corrida en curso y el tablero está abierto
- **THEN** la etapa actual figura en curso y pasa a exitosa o fallida en cuanto el registro cambia, sin recargar la
  página

#### Scenario: Sin actividad
- **WHEN** no hay ninguna corrida en curso y el tablero está abierto
- **THEN** el tablero no consulta el registro hasta que algo cambia

#### Scenario: Actualización en vivo no disponible
- **WHEN** el tablero no logra mantener la actualización en vivo durante una corrida
- **THEN** la página sigue mostrando el avance, con unos segundos de demora, indica que está en ese modo y vuelve a la
  actualización en vivo cuando se recupera

#### Scenario: Conexión cortada
- **WHEN** el navegador pierde la conexión con el tablero durante una corrida y la recupera
- **THEN** la página muestra el estado actual, incluidos los cambios que ocurrieron mientras estuvo desconectada

#### Scenario: Eventos de una etapa
- **WHEN** se despliega una etapa de una corrida
- **THEN** se ven sus eventos en orden, y si la etapa está en curso los nuevos aparecen sin recargar

#### Scenario: Etapa larga
- **WHEN** una etapa tarda varios minutos
- **THEN** sus eventos muestran el avance dentro de la etapa

#### Scenario: Reintentos de un mes
- **WHEN** un mes tuvo más de un intento
- **THEN** la corrida del mes muestra cada intento con su estado y cuál es el vigente

#### Scenario: Tiempo que queda
- **WHEN** se mira una corrida en curso
- **THEN** se ve el tiempo transcurrido contra el límite de 15 minutos

#### Scenario: Tablero caído
- **WHEN** el tablero se cierra o falla durante una corrida
- **THEN** la corrida termina igual y deja la copia del reporte

### Requirement: Errores y avisos a la vista
El tablero SHALL mostrar los errores y los avisos de cada corrida con su nivel, su etapa y la regla que los produjo, y
SHALL resumir cuántos hubo por regla en cada mes.

#### Scenario: Etapa que falla
- **WHEN** una etapa falla
- **THEN** la corrida figura fallida y al abrirla se ve en qué etapa fue, el mensaje y el detalle del error

#### Scenario: Corrida rechazada
- **WHEN** una corrida se rechaza (mes ya procesado, fuera de orden, archivo que no corresponde)
- **THEN** figura en la lista como rechazada con su motivo

#### Scenario: Aviso que se repite
- **WHEN** una misma regla dispara avisos en varios meses
- **THEN** se ve la cantidad de cada mes, una al lado de la otra

#### Scenario: Corrida con avisos pero exitosa
- **WHEN** una corrida termina bien con avisos
- **THEN** la lista de corridas muestra cuántos avisos tuvo, sin tener que abrirla

### Requirement: Estado general de un vistazo
El tablero SHALL abrir con un resumen: el último mes procesado y su estado, su tiempo contra el límite, los avisos y
errores recientes, la ganancia acumulada y si el último respaldo salió bien.

#### Scenario: Respaldo que falló
- **WHEN** el respaldo del último mes no terminó
- **THEN** el resumen lo muestra como un problema, aunque la salida del mes esté publicada

### Requirement: Modelos y operación
El reporte SHALL mostrar, por mes, qué catálogo de modelos se usó, con sus cortes y la fuente de cada uno, y los datos
de operación de la corrida: quién la inició, con qué versión del código, en qué máquina, cuánta memoria usó y cuántas
filas entraron y salieron de cada etapa.

#### Scenario: Cambio de catálogo
- **WHEN** dos meses se procesaron con catálogos distintos
- **THEN** el reporte muestra en qué mes cambió

### Requirement: Tiempo de cada corrida
El reporte SHALL mostrar, para cada mes, la duración de cada etapa y el total contra el límite de 15 minutos.

#### Scenario: Presupuesto de tiempo
- **WHEN** se mira un mes del reporte
- **THEN** se ve cuánto tardó cada etapa, el total y cuánto margen quedó contra el límite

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

### Requirement: Métricas que llegan con la clase
El reporte SHALL completar la ganancia, la curva de ganancia, el AUC, la captura y el lift de cada estrategia para un
mes cuando madura su clase, y hasta entonces SHALL mostrarlas como pendientes.

#### Scenario: Maduración
- **WHEN** se procesa el mes M
- **THEN** el mes M−2 pasa de pendiente a tener ganancia realizada por estrategia, y M y M−1 siguen pendientes

#### Scenario: Corte realizado contra el mejor corte
- **WHEN** un mes tiene su clase madura
- **THEN** el reporte muestra, por estrategia, la ganancia con los envíos que se hicieron y la del mejor corte posible

### Requirement: Calidad de datos por mes
El reporte SHALL mostrar un mapa (grilla de todas las variables del esquema por mes, desde 201901 hasta el último
procesado) que marca en un color las variables rotas o con cambio de régimen, en otro las de PSI sobre el umbral, y
como sin dato las celdas sin información; cada celda SHALL decir ceros, faltantes, PSI y decisión. SHALL mostrar
además meses degradados, tratamiento aplicado y, por mes, ceros y faltantes del dataset entero, columnas anómalas y
variables con cada señal.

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

### Requirement: Señales para decidir
El reporte SHALL mostrar por mes la tasa de bajas observada, el corrimiento de las variables más importantes de cada
modelo y qué estrategia fue la recomendada.

#### Scenario: Vista de decisión
- **WHEN** alguien abre el reporte después de varios meses
- **THEN** ve en una sola vista la ganancia realizada por estrategia, el corrimiento de las variables y la estrategia
  usada en cada mes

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

### Requirement: Estrategia no disponible a la vista
El reporte y el tablero SHALL mostrar, para cada mes, si una estrategia que se entrena en la corrida estuvo disponible;
cuando no lo estuvo, SHALL decirlo con el motivo en lugar de mostrar ceros o dejar el mes en blanco, y cuando lo
estuvo SHALL mostrar con qué meses se entrenó y cuánto tardó.

#### Scenario: Mes sin reajuste
- **WHEN** se abre el reporte de un mes en que el reajuste no estuvo disponible
- **THEN** la estrategia figura como no disponible con el motivo, sin envíos, distribución ni coincidencia para ese
  mes, y las demás estrategias se ven como siempre

#### Scenario: Mes con reajuste
- **WHEN** se abre el reporte de un mes en que el reajuste estuvo disponible
- **THEN** se ven la ventana de meses con que se entrenó, la cantidad de semillas y el tiempo que tardó, además de las
  métricas de cualquier estrategia

### Requirement: Respaldo a la vista en los meses degradados
El reporte y el tablero SHALL mostrar al respaldo como a cualquier estrategia todos los meses y, en un mes degradado,
SHALL decir además cuántos clientes habría enviado el respaldo, cuánto coincide con la salida y que la salida fue la de
la recomendada.

#### Scenario: Mes degradado con respaldo
- **WHEN** se abre el reporte de un mes degradado procesado con un catálogo con respaldo
- **THEN** la nota de calidad de ese mes dice los envíos del respaldo, la coincidencia con la recomendada y que la
  salida fue la recomendada

#### Scenario: Mes sano con respaldo
- **WHEN** se abre el reporte de un mes sano procesado con un catálogo con respaldo
- **THEN** el respaldo aparece como una alternativa más, sin la nota del mes degradado

#### Scenario: Catálogo sin respaldo
- **WHEN** se abre el reporte de meses procesados con un catálogo sin respaldo
- **THEN** los datos del reporte son los de antes de este requisito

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
