# Reporte y tablero: qué mide cada cosa

El tablero en vivo (`python -m pipeline_competencia02.tablero`, en Cloud Run con `--publico`) lee el registro de
corridas y las tablas de lectura de
`migraciones/0002_lectura.sql`. Las tablas de lectura las escribe la etapa `agregados_y_reporte` después de publicar
(las filas del mes M y las del mes M−2, cuya clase madura con M) y las rehace `python -m pipeline_competencia02.reconstruir`
(`docs/registro.md`, `pipeline_competencia02/agregados.py`).

**Reporte guardado.** Es otro circuito, con otra fuente: `registro/reporte_seguimiento.html` (`reporte_html.py` y
`tablero/`, `docs/PLAN_PRUEBAS.md` § 21–22) se arma con los archivos de la carpeta de ejecución (`registro/meses/`,
`diagnosticos/<mes>/reporte.json`, `registro/retrospectiva/`), así que existe con o sin base. La etapa
`agregados_y_reporte` lo genera al publicar (con el mes recién publicado), `mensual` lo regenera al completar el mes y
con `--solo-reporte`, y `respaldo` lo sube al bucket público como `<entorno>/index.html`. La copia pública queda un paso
atrás de la local: `respaldo` sube la versión de `agregados_y_reporte` (el mes publicado, sin su tiempo total) y la
regenerada al completar se sube con el mes siguiente. Pestañas Negocio, Modelo y
datos y Operación, con filtros de meses, estrategia y estado del target en el fragmento de la URL; muestra el
tratamiento de variables rotas del catálogo y, en ejecuciones anteriores a la integración, el detector de E06.
Las métricas con clase salen de `retrospectiva.py`, la misma regla que usan las tablas de lectura.

**Cuándo está disponible.** «Al puntuar» = en cuanto se publica el mes. «Con la clase» = dos meses después: la clase
de M se reconstruye por la presencia de cada cliente en M+1 y M+2 (`retrospectiva.py`, regla versión 2), así que se
conoce al publicar M+2. Hasta entonces la fila dice `pendiente`.

## Tablas de lectura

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

**Variables más importantes** (`h_importancia`, vista Modelos). La importancia no cambia mes a mes sino con el
catálogo, así que se guarda una vez por huella (`dim_mes.catalogo_sha256`): `agregados_y_reporte` la calcula con los
modelos de la carpeta (`agregados.importancia`) solo cuando la base no tiene filas de esa huella, y la vista muestra un
bloque por catálogo, el más reciente primero, con los meses en que se usó. La medida es el gain de LightGBM (cuánto
bajó la pérdida en los cortes que usan la variable; en el multiclase suma los árboles de las tres clases), no la
cantidad de cortes: con 300 rondas una variable puede cortar muchas veces y aportar poco. Se promedia entre las semillas
porque el ensamble es el promedio de sus modelos, y se muestra como proporción del total para comparar catálogos con
distinta cantidad de semillas. En negrita, las que no estaban entre las 20 del catálogo anterior para la misma
estrategia. Son nombres de variables, ningún dato de cliente: el tablero público las muestra con los mismos campos.
Solo se calcula si el catálogo que tiene la carpeta es el de la huella del mes, y `reconstruir` no vacía esta tabla
(la huella determina los modelos): si a una carpeta se le cambió el catálogo, los meses anteriores conservan las filas
de su catálogo en lugar de recibir las del nuevo. Los meses publicados antes de la migración 0004 no tienen huella en
su `reporte.json` y quedan sin variables.

**Al desplegar la migración 0005:** primero `python -m pipeline_competencia02.registro migrar --entorno <esquema>` en
cada esquema que muestra el tablero (sin eso la corrida mensual no arranca), y después volver a correr
`python -m pipeline_competencia02.acceso tablero <usuario> --esquemas …`: los permisos del rol `tablero` se dan tabla
por tabla, y sin ese paso el tablero de Cloud Run no ve `h_importancia` y muestra la vista vacía, sin error.

«Distancia al mejor corte» en el tablero = `ganancia_maxima − ganancia`. «Ganancia realizada acumulada» = suma de
`ganancia` de la recomendada en los meses `realizado`.

## Del registro (en vivo)

| Vista | Sale de |
| --- | --- |
| Corridas: estado, duración contra 15 min, quién, commit, intentos de un mes | `corrida` |
| Etapas con ícono, duración y filas | `etapa` |
| Eventos de cada etapa (avance de la inferencia por bloque, incidentes con su regla) | `evento` |
| Avisos y errores, filtrables por mes, etapa, nivel y regla | `evento` (nivel aviso o error) |

El tablero público devuelve una lista cerrada de campos: no muestra quién corrió, la máquina, las trazas ni los textos
de error o de eventos que no tienen una forma conocida (pueden nombrar un cliente).
