# Reporte y tablero: qué mide cada cosa

## Una página, dos fuentes

El tablero en vivo y el reporte guardado son **la misma página** (`pipeline_competencia02/tablero/`: `pagina.py`,
`logica.js`, `interfaz.js`, `tablero.css`; cambio `tablero-unico`). Cada clase de dato sale de un solo lugar:

- **R, el reporte por mes:** lo arma `reporte_html.datos()` con los archivos de la carpeta de ejecución
  (`registro/meses/`, `diagnosticos/<mes>/reporte.json`, `registro/retrospectiva/`), así que existe con o sin base.
  Las métricas con clase salen de `retrospectiva.py`.
  También trae la importancia de las variables de cada catálogo (`diagnosticos/importancia_<huella>.json`) y el PSI
  de cada mes (`reporte.json`, etapa `calidad`).
- **E, lo que pasa en vivo:** corridas, etapas, eventos, avisos, respaldos, mediciones eventuales e importancia de las
  variables. Sale solo del registro en la base, con la lista cerrada de campos del modo público.

**Reporte guardado** (`registro/reporte_seguimiento.html`): la página con R incrustado, sin `vivo.js`, así que no
tiene ningún pedido de red y abre sin conexión. Dice «copia del <fecha>» y enlaza al tablero en vivo. No tiene las
pestañas Corridas ni Avisos, y cada bloque que sale del registro dice «solo en el tablero en vivo». La etapa
`agregados_y_reporte` lo genera al publicar (con el mes recién publicado), `mensual` lo regenera al completar el mes y
con `--solo-reporte`.

**Tablero en vivo** (`python -m pipeline_competencia02.tablero`, en Cloud Run con `--publico`): la misma página más
`vivo.js`, que pide E a `/api/estado` y R a `/api/reporte`. El servidor lee R del reporte ya publicado en el bucket
(`<esquema>/index.html`), por generación (`docs/nube.md` § Caché del bucket público del reporte), y lo vuelve a
pedir solo cuando cambia la generación. Así `ensayo_general`, en la migración 0004 con la `v3`, se ve
completo sin tocarlo. Si el reporte no se puede leer, Corridas y Avisos siguen andando y las vistas de meses dicen
que no está disponible y por qué.

**Copia pública sin atraso.** `respaldo.subir_reporte` sube el reporte al bucket público como `<esquema>/index.html`
con `Cache-Control: no-store` dos veces por mes: en la etapa `respaldo` (el mes todavía publicado) y en `mensual` al
completar, ya con el mes completado y su tiempo total, antes de cerrar la corrida. El cierre emite el aviso con el
que el tablero vuelve a preguntar, y para entonces el objeto nuevo ya está. Si esa subida falla, el mes queda
completado y el error queda en `tiempos_finales.subida_reporte_error`. **Excepción:** `ensayo_general` corre con la `v3`
(`produccion`, desde el 1-dic, con la `v4`), que no tiene la segunda subida: en el bucket, el último mes queda sin su tiempo total hasta el
mes siguiente. La pestaña Corridas lo muestra completado y con su duración en el momento, desde el registro.

| Pestaña o bloque | Fuente | En el reporte guardado |
| --- | --- | --- |
| Encabezado: ejecución, catálogo, estrategias y modelos, importes | R | sí |
| Franja de estado: último mes publicado, corrida en curso contra 15 min, último respaldo (en rojo si falló) | E | no |
| **Corridas:** lista, etapas desplegables (siguen abiertas al refrescar), eventos, barra de 15 min, intentos | E | no (pestaña oculta) |
| **Negocio:** tarjetas, evolución, curva de ganancia, disponibilidad de etiquetas | R | sí |
| Negocio · Mediciones eventuales | E | «solo en el tablero en vivo» |
| **Modelo y datos:** alertas, scores, distribución, ceros y faltantes, clientes, coincidencia, deriva | R | sí |
| Modelo y datos · Calidad de datos: grilla variable × mes, ceros y faltantes del dataset entero, variables con señales por mes, PSI por variable, deriva de las variables más importantes (abajo, § Gráficos de calidad) | R | sí |
| Modelo y datos · Catálogo de cada mes, con el cambio marcado | R | sí |
| Modelo y datos · Variables más importantes por catálogo, asignadas a los meses por la huella; en negrita, las nuevas | E | «solo en el tablero en vivo» |
| **Operación:** tarjetas, tiempo por etapa con el límite de 900 s, memoria, versiones | R | sí |
| Operación · Corridas mensuales: estado y commit; Respaldos | E | «solo en el tablero en vivo» |
| **Avisos:** cantidad por regla y mes; lista filtrable por mes, etapa, nivel y regla | E | no (pestaña oculta) |

Filtros de meses, estrategia y estado del target, la pestaña y el entorno van en el fragmento de la URL
(`#v=negocio&m=202001,202002&e=binario&t=completa&entorno=produccion`), así una vista se puede compartir. Sin
entorno en la URL, la página abre en `produccion` (si no existe, en el de la corrida más reciente).

**Cuándo está disponible.** «Al puntuar» = en cuanto se publica el mes. «Con la clase» = dos meses después: la clase
de M se reconstruye por la presencia de cada cliente en M+1 y M+2 (`retrospectiva.py`, regla versión 2), así que se
conoce al publicar M+2. Hasta entonces la fila dice `pendiente`.

**Estrategia que se entrena en la corrida** (cambio `reajuste-mensual`, catálogo `cf01_rj`). Puede no estar disponible
un mes (no terminó dentro de su plazo o falló). Ese mes no tiene fila en `h_estrategia_mes`, ni coincidencia, ni
columnas en el reporte acumulado: el reporte y el tablero dicen «no disponible» con el motivo (banda en Negocio; tabla
«Estrategias que se entrenan en la corrida» en Operación) en lugar de un cero, y sus sumas cuentan solo los meses en
que estuvo. Cuando estuvo, la tabla muestra los meses con que se entrenó, la cantidad de semillas y cuánto tardó, y el
gráfico de tiempos tiene la etapa «Reajuste». En los datos del reporte: `meses[].estr[<id>].reajuste` y
`meses[].no_disponibles` (`reporte_html.mes_datos`); en el JavaScript, `L.entrenadasEnLaCorrida` (`logica.js`).

## Qué significa el score

El significado del score de cada estrategia sale del catálogo con que se puntuó cada mes (cambio `peso-de-baja1`): la
etapa de estrategias guarda en el diagnóstico del mes el `score` del catálogo y su nombre corto
(`catalogo.score_corto`), que llega a `dim_estrategia` y al encabezado del reporte. Con el catálogo de la clase es
P(BAJA+1 ∪ BAJA+2) para el binario y P(BAJA+2) para el multiclase, como siempre; con un binario entrenado con pesos por
clase es «puntaje (BAJA+1 a peso w)», que ordena clientes pero no es una probabilidad. Si el significado cambia de un
mes a otro (otro catálogo), el encabezado lo muestra con el mes del cambio (`catalogo.cambios_score` en los datos del
reporte). La columna `probabilidad` de la salida es el score de la recomendación de ese mes.

## Tablas de lectura

Las escribe la etapa `agregados_y_reporte` después de publicar (las filas del mes M y las del mes M−2, cuya clase
madura con M) y las rehace `python -m pipeline_competencia02.reconstruir` (`docs/registro.md`,
`pipeline_competencia02/agregados.py`). Siguen siendo la forma de consultar con SQL, pero el tablero ya no las lee,
salvo `h_importancia`: las cifras por mes salen del reporte (R). Qué hacer con ellas se decide después de la clase.

| Tabla | Una fila por | Qué tiene | Disponible |
| --- | --- | --- | --- |
| `dim_mes` | mes | clientes del mes, corrida que lo publicó, si quedó degradado, catálogo (nombre y huella) | al puntuar |
| `dim_estrategia` | estrategia | rol (recomendada o alternativa), objetivo, score, semillas, corte y su fuente | al puntuar |
| `dim_variable` | variable | las 152 variables originales | al puntuar |
| `dim_etapa` | etapa | orden de las etapas de la corrida | al puntuar |
| `h_estrategia_mes` | estrategia × mes | ver abajo | al puntuar y con la clase |
| `h_curva_ganancia` | estrategia × mes × envíos | ganancia realizada si se enviaran los primeros *k* clientes, cada 250 envíos | con la clase |
| `h_calidad` | variable × mes | proporción de ceros y de faltantes, PSI y decisión (copia de `control_calidad`) | al puntuar |
| `h_etapa_corrida` | etapa × corrida | duración, filas y pico de memoria de cada etapa hasta publicar | al puntuar |
| `h_coincidencia` | par de estrategias × mes | clientes enviados por las dos, jaccard, correlación de rangos | al puntuar |
| `h_incidente` | regla × mes | cantidad de incidentes de la política y su nivel | al puntuar |
| `h_importancia` | catálogo × estrategia × puesto | las 20 variables más importantes: gain de LightGBM promediado entre las semillas del ensamble y su proporción del total | al puntuar el primer mes de cada catálogo |

## Cómo escribe la etapa (una sentencia por tabla)

`agregados.actualizar` escribe todo el mes en una transacción, y **cada tabla en una sola sentencia**:
`INSERT … VALUES (…), (…), … ON CONFLICT (clave) DO UPDATE` (o `DO NOTHING`), armada por
`registro.insertar_lote`. El porqué es la latencia: cada sentencia con parámetros son 3 idas y vueltas con la base
(`docs/registro.md`, «Idas y vueltas»). Desde una VM de la región de la base son ≈ 1 ms cada una. Desde la Mac, en
Argentina, son ≈ 170 ms, y escribir 2.000 filas de a una tardaba ≈ 17 minutos. Con una sentencia por tabla, la etapa
hace ≈ 35–55 idas y vueltas por mes, sin importar cuántas filas haya.

- **Van por lote**: `dim_mes`, `dim_estrategia`, `h_coincidencia`, `h_incidente` (después de borrar las del mes),
  `h_importancia`, `h_curva_ganancia` y la historia de `h_calidad`. Las claves y las reglas de conflicto son las de
  antes. El contenido de las tablas no cambió: lo comparan `pruebas/test_agregados_lote.py` (por lote contra una fila
  por sentencia, con un mes que madura) y el volcado de `vivo_agus` antes y después (abajo).
- **Quedan por estrategia** (una sentencia por estrategia, hoy 2): el alta de `h_estrategia_mes`, que no pisa lo
  realizado y pone `actualizado = now()`, y el `UPDATE` de lo que madura en M−2. La regla: va por lote lo que crece con
  variables, meses o envíos; lo que crece solo con la cantidad de estrategias puede ir fila por fila.
- **Ya eran una sentencia**: con la corrida, `h_calidad` del mes, `dim_variable`, `h_etapa_corrida` y `dim_etapa` se
  copian con `INSERT … SELECT` desde `control_calidad` y `etapa`.
- **La historia de `h_calidad` se manda todos los meses.** El `reporte.json` de cada mes trae, en `calidad_historia`,
  las proporciones de todos los meses anteriores (2019 y los ya publicados), y la etapa las manda completas con
  `DO NOTHING`: solo cuentan los meses que la tabla todavía no tiene, y lo que ya estaba (el valor de
  `control_calidad`, con PSI) no se pisa. No se carga una sola vez en `preparar_ejecucion` porque `reconstruir` vacía
  `h_calidad` y rehace mes a mes con `actualizar`: sin la historia en `actualizar`, la reconstrucción perdería 2019. Y
  con el lote, mandar 2.000 filas cuesta lo mismo que mandar 150.

Antes y después, contados con `scripts/medir_idas_y_vueltas.py` sobre `vivo_agus` en el Postgres local (sin el bloque
de la corrida, 15 idas y vueltas fijas; ningún mes madura en esa carpeta) y con la prueba sintética (con corrida y
con M−2 madurando). El estimado es idas y vueltas × 170 ms; en Cloud SQL desde la Mac se midieron 966 s y 1.010 s
antes del cambio.

| caso | sentencias antes | idas y vueltas antes | estimado antes | sentencias después | idas y vueltas después | estimado después |
| --- | --- | --- | --- | --- | --- | --- |
| `vivo_agus` 202001 (con importancia) | 1.875 | 5.629 | 957 s | 10 | 34 | 6 s |
| `vivo_agus` 202002 | 1.989 | 5.971 | 1.015 s | 9 | 31 | 5 s |
| sintético 202003, 2 meses de historia | — | 2.362 | 402 s | — | 55 | 9 s |
| sintético 202003, 12 meses de historia | — | 6.922 | 1.177 s | — | 55 | 9 s |

El volcado de las tablas de `vivo_agus` después de 202001 y 202002 (sin la columna `actualizado`) es igual, archivo
por archivo, con el código de antes y con el de ahora.

## Métricas de `h_estrategia_mes`

| Métrica | Qué mide | Disponible |
| --- | --- | --- |
| `envios`, `fraccion` | clientes enviados y el corte del catálogo (fracción de los clientes del mes) | al puntuar |
| `probabilidad_minima` | el score del último cliente enviado | al puntuar |
| `p50`, `p99`, `media`, `saturados` | distribución de los scores del ensamble; saturados = exactamente 0 o 1 | al puntuar |
| `estado_clase` | `pendiente` o `realizado` | — |
| `ganancia` | 1.100.000 · BAJA+2 enviados − 27.500 · envíos (`evaluacion/ganancia.py`; los importes de la Primera Competencia) | con la clase |
| `auc_baja2` | AUC del score para separar BAJA+2 del resto | con la clase |
| `baja2_enviados`, `baja1_enviados` | aciertos en el corte | con la clase |
| `precision_corte` | BAJA+2 enviados / envíos | con la clase |
| `captura_baja2` | BAJA+2 enviados / BAJA+2 del mes | con la clase |
| `lift` | precisión en el corte / tasa de BAJA+2 del mes | con la clase |
| `ganancia_maxima`, `envios_ganancia_maxima` | el mejor corte posible con la clase ya conocida (referencia ex post, no usable para decidir) | con la clase |
| `tasa_baja2` | BAJA+2 del mes / clientes | con la clase |

**PSI 2019** (Indicadores de deriva, vista Modelo y datos). La etapa `calidad` calcula el PSI de cada variable contra
201903–201906 (`calidad.psi`, `docs/calidad.md`) y lo deja en `control_calidad` y en `reporte.json`
(`calidad.psi`); el reporte muestra por mes el mayor, su variable y cuántas pasan 0,25 (`reporte_html.psi_mes`,
`UMBRAL_PSI`: la convención usual para un corrimiento grande). Los meses procesados antes no lo tienen: «no disponible».

**Gráficos de calidad** (cambio `graficos-de-calidad`, vista Modelo y datos). Salen todos de la carpeta (R), así que
la copia guardada los muestra igual que el tablero en vivo. La lógica está en `logica.js` (probada en Node,
`pruebas/test_reporte_tablero.py`) y el dibujo en `interfaz.js`.

| Bloque | Qué muestra | De dónde sale cada cifra |
| --- | --- | --- |
| Calidad de datos: variable × mes | una fila por variable del esquema, una columna por mes desde 201901; rojo: rota (R) o cambio de régimen (CR); amarillo: PSI > 0,25 (P); gris: sin dato. Al pasar el cursor, ceros, faltantes, PSI y decisión; al tocar una fila, su línea en «Ceros y faltantes por variable». Primero las variables con alguna señal; «solo con señales» (encendido de entrada) esconde las demás | 2019: `datos().historia_2019` (del `reporte.json` del último mes: `calidad_historia` y `calidad.meses_con_rotas_en_la_historia`), sin PSI porque es su referencia. Meses procesados: rotas y régimen de `calidad`, PSI de `meses[].psi_var` (`calidad.psi` completo, 4 decimales), ceros y faltantes de los conteos del perfil. `L.grilla` |
| Ceros y faltantes del dataset entero | % de celdas faltantes (sobre clientes × columnas) y % de celdas en 0 entre las observadas, por mes, 2019 incluido; tabla por mes con las columnas de cada alerta de calidad (todos los observados en 0, 100 % nulas, constantes, cambio de tasa de nulos), celdas faltantes y columnas con faltantes | 2019: promedio de las proporciones por variable (todas tienen los mismos clientes) y ceros ponderados por los observados. Meses procesados: `nulos`, `ceros` y `alertas` de cada mes. `L.datasetEntero` |
| Variables con señales por mes | cuántas variables están rotas, con PSI > 0,25 y con cambio de tasa de nulos | `calidad.rotas`, `psi_var` (o, en un reporte anterior, `psi.sobre_umbral`), alerta `cambio_tasa_nulos`. `L.senalesPorMes` |
| PSI por variable | las 20 de mayor PSI del mes elegido, con las líneas de 0,10 y 0,25 | `psi_var` del mes. `L.topPsi` |
| Deriva de las variables más importantes | el PSI de cada mes de las 10 columnas más importantes de la recomendada, con la línea de 0,25; marca el mes en que cambia el catálogo | la importancia del catálogo de cada mes (`catalogo_sha12` contra `importancia`, estrategia recomendada): cada variable del modelo se lleva a su columna sacando `_lag1`, `_delta1`, `_lag2` o `_delta2` y se suma su parte del gain, entre las 20 que guarda el reporte; las que no tienen columna (razones, tendencias, eventos) no tienen PSI y se cuentan aparte. `L.derivaImportantes` |

**Reporte de una versión anterior.** Un mes sin `psi_var` o un reporte sin `historia_2019` (por ejemplo `produccion`
con la `v6`) muestra esas celdas como «sin dato», salvo las rotas que sí conoce, y la página dice qué meses son; nunca
las pinta sanas. El tamaño de la copia guardada de la muestra (tres meses) pasó de 139 KB a 239 KB: 77 KB de datos (el
PSI de 150 variables por mes y la historia de 2019) y 22 KB de código.

**Variables más importantes** (`h_importancia`, vista Modelo y datos). La importancia no cambia mes a mes sino con el
catálogo, así que se calcula una vez por huella (`dim_mes.catalogo_sha256`): `agregados_y_reporte` la calcula con los
modelos de la carpeta (`agregados.importancia`) la primera vez que publica un mes de esa huella, con o sin base, y la
deja en `diagnosticos/importancia_<huella de 12>.json` (`agregados.importancia_del_catalogo`). De ese archivo la toma
la base cuando no tiene filas de esa huella, y el reporte guardado, que así la muestra sin conexión. La vista usa las
del registro si las tiene y si no las del reporte (`produccion`, anterior a la migración 0005), y muestra un
bloque por catálogo, el más reciente primero, con los meses en que se usó (los del reporte cuya huella, `catalogo_sha12`,
coincide en los primeros 12 caracteres; `logica.importanciaPorCatalogo`). La medida es el gain de LightGBM (cuánto
bajó la pérdida en los cortes que usan la variable; en el multiclase suma los árboles de las tres clases), no la
cantidad de cortes: con 300 rondas una variable puede cortar muchas veces y aportar poco. Se promedia entre las semillas
porque el ensamble es el promedio de sus modelos, y se muestra como proporción del total para comparar catálogos con
distinta cantidad de semillas. En negrita, las que no estaban entre las 20 del catálogo anterior para la misma
estrategia. Son nombres de variables, ningún dato de cliente: el tablero público las muestra con los mismos campos.
Solo se calcula si el catálogo que tiene la carpeta es el de la huella del mes, y `reconstruir` no vacía esta tabla
(la huella determina los modelos): si a una carpeta se le cambió el catálogo, los meses anteriores conservan las filas
de su catálogo (o las recuperan de su archivo) en lugar de recibir las del nuevo. Los meses publicados antes de la migración 0004 no tienen huella en
su `reporte.json` y quedan sin variables.

**Permisos del tablero.** El rol `tablero` lee todos los esquemas (`pg_read_all_data`, `docs/nube.md` § Recursos y
acceso): no hay un paso aparte al crear un entorno ni al desplegar una migración que agrega una tabla.

## Del registro (en vivo)

| Vista | Sale de |
| --- | --- |
| Corridas: estado, duración contra 15 min, quién, commit, intentos de un mes | `corrida` |
| Etapas con ícono, duración y filas | `etapa` |
| Eventos de cada etapa (avance de la inferencia por bloque, incidentes con su regla) | `evento` |
| Avisos y errores, filtrables por mes, etapa, nivel y regla; cantidad por regla y mes | `evento` (nivel aviso o error) |
| Franja de estado: último mes publicado | `publicacion` |
| Respaldos y último respaldo | `etapa` (`respaldo`, `respaldo_datos`) |
| Mediciones eventuales | `medicion_eventual` |
| Variables más importantes | `h_importancia`; si el entorno no la tiene (anterior a 0005), las del reporte |

El tablero público devuelve una lista cerrada de campos: no muestra quién corrió, la máquina, las trazas ni los textos
de error o de eventos que no tienen una forma conocida (pueden nombrar un cliente).

**Cómo se actualiza** (`tablero/vivo.js`, `tablero/servidor.py`). Los cambios se empujan: la base emite `NOTIFY` en la
misma transacción que escribe `corrida`, `etapa` o `evento`, el servidor escucha y avisa a cada navegador por
Server-Sent Events, y la página pide el estado completo (`/api/estado`). Una insignia en el encabezado dice el estado
de la conexión con la hora del último dato: **en vivo** (círculo verde), **actualizando cada 2 s** (ámbar: sondeo) o
**sin conexión** (rojo: falló el último pedido). Pasa a sondeo:

- si los eventos fallan tres veces seguidas, o el navegador deja cerrada la conexión de eventos (reintenta abrirla
  cada 10 s), o pasa un minuto sin nada (ni el mensaje vacío de cada 20 s);
- si falla el pedido del estado (red, un 429 de Cloud Run, la base reiniciándose): marca «sin conexión» y sigue
  preguntando cada 2 s; un error al dibujar no cuenta como «sin conexión» y queda en la consola;
- si el navegador avisa que perdió la red; al volver, reconecta y pide todo.

Cuando la conexión de eventos se abre de nuevo, vuelve a «en vivo». Con la pestaña oculta, la conexión se cierra; al
volver, se reabre. El servidor cierra cada conexión de eventos a los 5 min (el navegador reconecta solo): detrás del
proxy de Cloud Run una conexión huérfana ocupaba un lugar hasta una hora, y con una instancia se llegaba a los 429. Si
la base se reinicia, la conexión de consultas del servidor se rehace sola en el próximo pedido.
