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

**Cómo se actualiza.** Los cambios se empujan: la base emite `NOTIFY` en la misma transacción que escribe `corrida`,
`etapa` o `evento`, el servidor escucha y avisa a cada navegador por Server-Sent Events, y la página pide el estado
completo (`/api/estado`). Respaldo por sondeo, con la marca «actualizando cada 2 s» visible:

- si los eventos fallan tres veces seguidas, o pasa un minuto sin nada (ni el mensaje vacío de cada 20 s);
- si **falla el pedido del estado** (red, un 429 de Cloud Run, la base reiniciándose): el pedido no lanza ni deja la
  página congelada en el último estado, pasa a sondear cada 2 s (8.4/8.9 de `esqueleto-del-pipeline`).

Cuando la conexión de eventos se abre de nuevo, deja de sondear y vuelve a «en vivo». Con la pestaña oculta, la
conexión se cierra; al volver, se reabre.
