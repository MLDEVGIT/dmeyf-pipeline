# Design

## Context

Motivación en proposal.md. Lo que hace falta saber para entender el enfoque:

- La conexión es `pg8000` (registro.py), con Cloud SQL o con el Postgres local. Una sentencia **sin** parámetros va
  por el protocolo simple: 1 ida y vuelta. Una sentencia **con** parámetros va por el protocolo extendido
  (`execute_unnamed` en `pg8000/core.py`): PARSE + SYNC, DESCRIBE + SYNC, BIND + EXECUTE + SYNC. Son 3 idas y vueltas,
  sin importar cuántos parámetros lleve. `Cursor.executemany` es un `for` que llama a `execute` por fila
  (`pg8000/dbapi.py`). El `BEGIN` implícito es 1 ida y vuelta y el `COMMIT` son 3.
- El tiempo de una sentencia desde lejos es ≈ (idas y vueltas) × (latencia). Desde la Mac la latencia es ≈ 170 ms, y
  desde una VM de la misma región es ≈ 1 ms. Por eso lo que en la VM tarda segundos desde la Mac tarda minutos.
- `agregados.actualizar(con, raiz, mes, corrida_id)` escribe en una transacción. `reconstruir` vacía las tablas
  (salvo `h_importancia`) y llama a `actualizar` mes por mes: si `actualizar` deja las mismas filas, la reconstrucción
  sigue siendo igual a la incremental.

### Medición del antes (1-dic, Postgres local, sin red)

Con el script de medición (`scripts/medir_idas_y_vueltas.py`, tarea 1.3; la primera vez se corrió desde el
scratchpad) se cuentan las llamadas a `pg8000.core._flush`, una por ida y vuelta, mientras `agregados.actualizar` corre
sobre la carpeta `vivo_agus` (202001 y 202002, catálogo `tc01`, 2 estrategias) en un esquema local vacío:

| mes    | sentencias con parámetros | idas y vueltas | local  | estimado a 170 ms | medido en Cloud SQL desde la Mac |
|--------|---------------------------|----------------|--------|-------------------|----------------------------------|
| 202001 | 1.875                     | 5.628          | 1,95 s | 957 s             | 966 s                            |
| 202002 | 1.989                     | 5.971          | 3,10 s | 1.015 s           | 1.010 s                          |

De dónde salen las filas (202002):

| tabla                 | filas por mes               | crece con                    | hoy                         |
|-----------------------|-----------------------------|------------------------------|-----------------------------|
| `h_calidad` historia  | 1.976 (13 meses × ≈ 152)    | cada mes de historia         | 1 INSERT por fila           |
| `h_curva_ganancia`    | 160 al madurar M−2 (2 × 80) | estrategias × envíos         | 1 INSERT por fila           |
| `h_importancia`       | 40, una vez por catálogo    | estrategias × 20             | 1 INSERT por fila           |
| `h_incidente`         | 4–6                         | reglas que dispararon        | 1 INSERT por fila           |
| `dim_estrategia`, `h_estrategia_mes`, `h_coincidencia`, `dim_mes` | 1–2 cada una | estrategias | 1 sentencia por fila |
| `h_calidad` del mes, `dim_variable`, `h_etapa_corrida`, `dim_etapa` | ≈ 150 | variables | ya es `INSERT … SELECT`: 1 sentencia |

Comparación de formas de escribir las 1.976 filas de historia de 202002, en tablas iguales a `h_calidad`, comparadas
con `EXCEPT` en los dos sentidos contra la escritura fila por fila:

| forma                                          | idas y vueltas | estimado a 170 ms | filas distintas |
|------------------------------------------------|----------------|-------------------|-----------------|
| fila por fila (hoy)                            | 5.937          | 1.009 s           | —               |
| un `INSERT … VALUES (…),(…) … ON CONFLICT`     | 12             | 2 s               | 0               |
| `unnest` de un arreglo por columna             | 12             | 2 s               | 0               |
| `jsonb_populate_recordset` de un parámetro JSON| 12             | 2 s               | 0               |
| `COPY` a tabla temporal + `INSERT … SELECT`    | 30             | 5 s               | 0               |

Hay 12 proporciones `None` en esas filas. `COPY` falló en el primer intento por eso (hubo que escribir `\N` a mano), y
eso muestra su riesgo.

Fuera de `actualizar`, en el camino del mes:

- `calidad`: `control_calidad` usa `executemany` con 152 filas, que son 456 idas y vueltas, ≈ 78 s desde la Mac. En el
  log de 202002 la etapa tardó 91,6 s, y entre el aviso `variable_rota` (23:35:10) y el fin (23:36:28) pasaron 78 s.
  Está **antes** de publicar, así que demora la salida.
- Etapas del registro (`al_empezar` y `al_terminar`): ≈ 15 etapas × 2 sentencias × 3 = ≈ 90 idas y vueltas, ≈ 15 s
  repartidos en todo el mes.
- Eventos: ≈ 46 líneas de log por mes × 3, ≈ 23 s, escritos desde otro hilo (`cola_de_eventos`). El latido también va
  en su propio hilo.
- `respaldo`: ≈ 38 s por mes desde la Mac (COPY de exportación de cada tabla del esquema). Depende más del volumen que de
  las sentencias.

## Goals / Non-Goals

**Goals:**

- Que la cantidad de idas y vueltas de `agregados.actualizar` sea chica y **no crezca** con los meses de historia, la
  cantidad de variables ni la cantidad de puntos de la curva.
- Que `control_calidad` haga una cantidad fija de idas y vueltas, sin importar la cantidad de variables.
- Que las tablas queden **iguales fila por fila**, y la reconstrucción siga siendo igual a la incremental.
- Que se pueda explicar en el examen en dos frases: «cada sentencia es una ida y vuelta de 170 ms; mandamos todas las
  filas de una tabla en una sola sentencia».

**Non-Goals:**

- Cambiar las tablas, sus claves o las migraciones.
- Acelerar la etapa en la VM (ya tarda segundos), los eventos, las etapas del registro, el latido o el `respaldo`.
- Cambiar de driver (`psycopg` tiene `execute_values` y pipeline, pero suma una dependencia y otra forma de
  conectarse).

## Decisions

### 1. Un `INSERT … VALUES (…), (…), … ON CONFLICT` por tabla

Las filas de una tabla se mandan juntas en un solo `INSERT`, con el grupo `(%s, %s, …)` repetido una vez por fila. Los
parámetros se aplanan en una sola lista. La cláusula `ON CONFLICT` es la misma que hoy: `DO UPDATE SET c = EXCLUDED.c`
cuando hay columnas fuera de la clave, y `DO NOTHING` cuando no las hay o cuando se pide no pisar, como en la historia
de `h_calidad`.

Por qué esta y no las otras:

- **Es la sentencia de hoy, con más filas.** `pg8000` no tipa los parámetros: los manda como texto y sin tipo
  (`oids=()` en `send_PARSE`), y Postgres convierte cada valor al tipo de la columna destino. Eso pasa igual con una
  fila que con muchas, así que un `None` en la primera fila o filas con valores mezclados no cambian nada. No hay
  conversión nueva que pueda cambiar un número. Se explica a mano con el SQL que ya está en el código.
- `unnest` necesita escribir el tipo de cada columna (`%s::float8[]`, …) en cada tabla: es más SQL para explicar y más
  lugares donde equivocarse.
- `jsonb_populate_recordset` es genérico (toma los tipos de la tabla), pero los números pasan por texto JSON, y `NaN` o
  `Infinity` no se pueden escribir en JSON. Además suma un concepto más.
- `COPY` a una tabla temporal es lo más rápido con millones de filas, que acá no hay. Tiene más idas y vueltas que un
  `INSERT` (crear la temporal, COPY, INSERT … SELECT), y el formato de texto se arma a mano, con los nulos como `\N`:
  falló en la medición justamente por eso.
- **Borrar las filas del mes y reinsertar** cambia la semántica. La historia de `h_calidad` hoy conserva el **primer**
  valor que llegó (`DO NOTHING`), y `h_estrategia_mes` no pisa lo realizado cuando se repite la etapa. Con borrar y
  reinsertar las tablas ya no serían las mismas.
- `executemany` de `pg8000` es un `for` de `execute`: no ahorra nada.

### 2. Una sola función, en `registro.py`, para escribir de a muchas filas

`insertar_lote(cur, tabla, columnas, filas, claves=(), pisar=True, tanda=None)` arma el SQL y lo ejecuta. Las
`filas` son tuplas en el orden de `columnas`. `agregados._upsert` pasa a recibir una lista de diccionarios y los
convierte a tuplas; `RegistroCorrida.control_calidad` ya tiene tuplas. Tiene estas reglas, cada una con su porqué:

- **Conflicto.** Sin `claves` no hay `ON CONFLICT`: es un `INSERT` simple, como el de `control_calidad`, cuya tabla
  solo agrega. Con `claves` hay `ON CONFLICT (claves)`: `DO UPDATE SET c = EXCLUDED.c` para las columnas fuera de la
  clave, o `DO NOTHING` si no hay columnas fuera de la clave o si `pisar=False`.
- **Lista vacía: no ejecuta nada.** Un `VALUES` sin filas es un error de sintaxis.
- **Clave repetida en la lista: error antes de mandar.** Se busca en **toda la lista**, no tanda por tanda. Con
  `DO UPDATE`, Postgres rechaza tocar la misma fila dos veces en una sentencia («ON CONFLICT DO UPDATE command cannot
  affect row a second time»). Partida en tandas, en cambio, ganaría la última sin avisar. Con `DO NOTHING`, se queda
  con la primera. Las filas de cada tabla ya salen con claves únicas (vienen de diccionarios), así que la regla no
  cambia nada: está para que un cambio futuro no altere el resultado sin avisar.
- **Tanda: tantas filas como entren en 65.535 parámetros** (`65535 // len(columnas)`), el máximo del protocolo de
  Postgres. Para `h_calidad` (6 columnas) son 10.922 filas, y la historia en 202108 tendría ≈ 4.700. Así, en todos los
  meses de la competencia, cada tabla es **una sola sentencia** y la cuenta de idas y vueltas no depende de la historia.
  El parámetro `tanda` permite forzar otro tamaño. Con `tanda=1`, una sentencia por fila, es la escritura de hoy: la
  usan las pruebas como referencia (decisión 6).

`control_calidad` además se vuelve atómico. La conexión del registro está en autocommit (`RegistroCorrida.abrir`), así
que hoy, si falla una fila, las anteriores quedan grabadas. Con una sola sentencia quedan todas o ninguna, y eso es una
mejora. La clave `(corrida_id, variable)` no cambia.

### 3. Qué queda fila por fila

El alta de `h_estrategia_mes` (con `actualizado = now()` y sin pisar lo realizado) y el `UPDATE` de lo que madura en
M−2 quedan como están: hay una sentencia por **estrategia**, que son 2 (≈ 2 s desde la Mac). Pasarlas a lote pediría
un `UPDATE … FROM (VALUES …)` o una variante del ayudante solo para ellas. La regla que queda escrita es: va por lote
lo que crece con variables, meses o envíos; lo que crece solo con la cantidad de estrategias puede ir fila por fila.

### 4. La historia de `h_calidad` se sigue mandando todos los meses, y en `actualizar`

Opción evaluada: cargarla una vez por esquema en `preparar_ejecucion`, o mandar solo los meses que la tabla todavía no
tiene. No:

- `reconstruir` vacía `h_calidad` y rehace mes a mes con `actualizar`. Si la historia se cargara en
  `preparar_ejecucion`, la reconstrucción perdería 2019 y dejaría de ser igual a la incremental.
- `preparar_ejecucion` no calcula la calidad: la calcula la etapa `calidad` de cada mes con la historia que hay en ese
  momento.
- Con el lote, mandar 2.000 filas cuesta lo mismo que mandar 150: una sentencia. Filtrar los meses que ya
  están agregaría una consulta y una regla más sin cambiar el tiempo.

Lo que sí se corrige es el comentario de `agregados.py` que dice que la primera corrida carga 2019. La historia se
reenvía todos los meses, y `DO NOTHING` hace que solo cuente la primera vez.

### 5. La etapa sigue en el camino de `completado`

Opción evaluada: que `agregados_y_reporte` corra aparte y no bloquee el mes siguiente. No:

- La regla de 4.5 (`completado` al terminar las etapas posteriores, y el mes siguiente exige el anterior `completado`)
  es la que garantiza que el reporte y el tablero estén al día con lo publicado. El requisito «Reporte acumulativo
  actualizado en cada corrida» dice que la corrida no termina hasta que el reporte esté actualizado.
- `actualizar` de M completa M−2 con un `UPDATE` sobre la fila que creó `actualizar` de M−2. Si corrieran sueltas,
  habría que ordenarlas y protegerlas de correr a la vez. Sería otro candado, otro estado y otra explicación para el
  examen.
- `respaldo` sube el reporte que esta etapa genera.
- Con el lote, la etapa tarda segundos desde cualquier lado: el problema desaparece sin tocar la máquina de estados.

### 6. Cómo se mide: contar idas y vueltas, no cronometrar

- **Prueba automática** (`pruebas/`, con el Postgres local): cuenta las llamadas a `pg8000.core._flush` mientras corre
  `actualizar`, con un `mock.patch` que envuelve la función original. Se arma con datos sintéticos: el mismo mes, una
  vez con 2 meses de historia y otra con 12, en los dos casos con 152 variables (como el dataset), con un mes que
  madura y con corrida (filas de `corrida`, `publicacion`, `control_calidad` y `etapa`, para que corra también el bloque
  `INSERT … SELECT`). La cuenta tiene que ser **igual** en los dos casos y no pasar de 100. Es determinista: no depende
  de la red ni de la carga de la máquina.
- **Mismas tablas, contra la escritura de hoy.** La reconstrucción contra la incremental no alcanza, porque las dos usan
  el mismo código: si el lote cambiara un valor, cambiaría igual en las dos. La prueba procesa los mismos meses
  sintéticos (con uno que madura) en dos esquemas, uno con `insertar_lote` normal y otro con `tanda=1`, que es una
  sentencia por fila como hoy, y compara los volcados. Antes del grupo 2, la misma prueba se corre con el código de
  `main` para dejar un volcado de referencia y confirmar que `tanda=1` reproduce lo de hoy.
- **Script** `scripts/medir_idas_y_vueltas.py --carpeta <entorno> --meses 202001 202002 [--latencia-ms 170]`: corre
  `actualizar` contra un esquema `medicion_<n>` del Postgres local (se niega a correr sin `DMEYF_PG_URL`), imprime por
  mes las sentencias, las idas y vueltas, el tiempo local y el estimado (idas y vueltas × latencia). Además deja un
  volcado de las tablas para compararlo con el de otra versión del código. Es el «antes y después» de la tabla de
  arriba. Corre con `corrida_id = None`, así que no cuenta el bloque de la corrida (`DELETE` de `h_calidad` del mes y 4
  `INSERT … SELECT`: 15 idas y vueltas, ≈ 2,6 s a 170 ms, que no crecen con nada). Tampoco madura ningún mes en
  `vivo_agus` (201911 y 201912 no están publicados): la curva y el `UPDATE` de lo maduro los cubre la prueba sintética.
- **Criterio de aceptación**:
  1. Con la prueba: `actualizar` hace ≤ 100 idas y vueltas por mes, y la misma cantidad con 2 o 12 meses de historia.
     Con 170 ms, eso da ≤ 17 s. `control_calidad` hace la misma cantidad con 10 y con 152 variables.
  2. Con la prueba: las tablas por lote son iguales a las de `tanda=1`, con un mes que madura. Con el script sobre
     `vivo_agus`: el volcado después de 202001 y 202002 es igual al del código de `main`. En las dos comparaciones se
     excluye la columna `actualizado`, que es la hora de escritura.
  3. En la realidad, una vez y la decide Agustina: un mes de `pruebas_agustina` corrido desde la Mac contra Cloud SQL,
     con `agregados_y_reporte` en **menos de 30 s**, según la tabla `etapa`. Esos 30 s incluyen conectarse (conector de
     Cloud SQL), `usar_esquema`, `meses_completados` y el HTML; el margen sobre los ≈ 17 s de `actualizar` todavía no
     está medido. Para `calidad` se mira su duración, pero esa duración también depende de la máquina, así que el
     criterio firme es la cuenta del punto 1. Esa corrida escribe en Cloud SQL, así que no la lanza quien implementa:
     se propone.

Por qué contar y no simular latencia con un proxy: la cuenta reproduce los 966/1.010 s medidos con un error menor al
1 %, son 10 líneas y da el mismo número en cualquier máquina. Un proxy con demora sería otro programa para explicar y
daría tiempos que dependen de la máquina.

## Risks / Trade-offs

- [El lote cambia algún valor sin que se note] → La prueba de lote contra `tanda=1` con un mes que madura (tareas 1.1 y
  2.2) y el volcado antes/después sobre `vivo_agus` (tareas 1.3 y 4.2) comparan las tablas fila por fila. El ayudante
  pasa los valores como parámetros, igual que hoy.
- [Una sentencia grande falla y se pierde todo el mes] → Ya es así hoy: todo `actualizar` es una transacción. Si falla,
  vuelve atrás entera y el reintento de la etapa la repite (4.5).
- [Una sentencia de 2.000 filas es menos legible en el log de Postgres] → El SQL se arma con una sola función de pocas
  líneas, y la prueba del ayudante muestra el SQL que genera para 2 filas.
- [Clave repetida dentro de un lote futuro] → El ayudante lo rechaza con un error que nombra la tabla y la clave.
- [Quedan ≈ 15 s de etapas y eventos fila por fila desde la Mac] → Se acepta: no crecen con la historia ni con las
  variables. Si algún día molestan, el mismo ayudante sirve.

## Migration Plan

- Sin migraciones ni datos que mover. El código nuevo escribe las mismas filas en los esquemas de 0005.
- Va a `main` por PR desde `agustina/agregados-por-lote`. La etiqueta `clase-cf01-v3`, y con ella `produccion` y
  `ensayo_general` en 0004, no cambia. La clase del 10-dic no depende de este cambio: es independiente y puede entrar
  antes o después. Conviene antes si hay una corrida desde notebook planeada antes del 10-dic.
- Vuelta atrás: revertir el commit. Las tablas que dejó el código nuevo son las mismas que dejaría el viejo.
