# Proposal

## Why

La consigna pide «al menos dos modelos o estrategias por corrida; una recomendación por cliente; las demás se comparan
en el reporte» (`docs/CONSIGNA.md`, R4), y el requisito «Varias estrategias, una recomendación» de `corrida-mensual`
ya dice «al menos dos». El código, en cambio, supone exactamente dos: una `recomendacion_provisional` y una
`alternativa`. Lo exigen `catalogo.py` al construir y `etapas/inferencia.py` al cargar; `etapas/estrategias.py` toma
`estrategias[0]` y `[1]` para la coincidencia; `estado_mes.py`, `correr_meses.py`, `reporte_html.py` y el tablero
(`logica.js`, `interfaz.js`) indexan por rol, con dos columnas, dos series y un botón «binario / multiclase» fijos. Un
catálogo con dos alternativas pisa una con la otra en esos diccionarios.

Tres propuestas abiertas necesitan una tercera estrategia y apuntan a este trabajo como requisito previo:
`modelo-de-respaldo` (que hasta ahora lo tenía adentro), `reajuste-mensual` y `estrategias-del-podio`. Separarlo deja
la plomería probada sola, sin mezclarla con un modelo nuevo.

## What Changes

- **Catálogo con N ≥ 2 estrategias**: exactamente una con rol `recomendacion_provisional` y las demás con rol
  `alternativa`. Una validación única, usada al preparar la carpeta de ejecución, al cargar los modelos en la corrida y
  al construir un catálogo, rechaza con un mensaje claro: menos de dos estrategias, ninguna o más de una recomendada,
  un rol desconocido e ids repetidos. Los catálogos versionados (`catalogo/estrategias*.json`) cargan sin cambios.
- **La corrida no supone dos**: inferencia, estrategias y escritura ya recorren la lista; la coincidencia se calcula
  de la recomendada contra cada alternativa. La salida oficial sigue siendo la de la recomendada; `decisiones_<mes>.csv`
  y las predicciones por semilla llevan las N.
- **El reporte y el tablero muestran las N**: cada estrategia tiene una clave estable en los datos del reporte (la
  recomendada y la primera alternativa conservan las claves de hoy, las demás usan su id); las tarjetas, series,
  tablas, botones de filtro, la curva, la distribución, la deriva y los tiempos de inferencia iteran sobre el catálogo.
  Los reportes guardados antes de este cambio siguen abriendo.
- **Con el catálogo de dos estrategias nada cambia**: las salidas mensuales son idénticas byte a byte y los datos del
  reporte, iguales a los de antes (prueba contra una referencia capturada con el código de `main`).
- **Prueba con tres estrategias** (la que pedía la tarea 6.10 de `esqueleto-del-pipeline`): un catálogo sintético de
  tres corre sin modificar ninguna etapa, la salida tiene una recomendación por cliente y el reporte y el tablero
  dibujado listan las tres.
- Las propuestas `modelo-de-respaldo`, `reajuste-mensual` y `estrategias-del-podio` pasan a decir que el cambio a N
  estrategias lo hace `n-estrategias`.

No agrega modelos ni cambia ningún puntaje, corte ni la estrategia recomendada.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `corrida-mensual`: «Varias estrategias, una recomendación» gana los escenarios del catálogo con tres estrategias y
  del catálogo mal formado.
- `fabrica-de-modelos`: el escenario «Significado del puntaje» de «Estrategias estáticas» deja de suponer dos roles.
- `reporte-de-seguimiento`: «Métricas disponibles sin la clase» dice que el reporte muestra todas las estrategias del
  catálogo, y que un reporte guardado antes sigue abriendo.

## Impact

- **Código**: `catalogo.py` (validación), `comun.py` (clave de cada estrategia en el reporte),
  `preparar_ejecucion.py`, `etapas/inferencia.py`, `etapas/estrategias.py`, `estado_mes.py`, `agregados.py`,
  `correr_meses.py`, `retrospectiva.py`, `reporte_html.py`, `tablero/logica.js` y `tablero/interfaz.js`; pruebas
  nuevas en `pruebas/`.
- **Base del registro**: sin migraciones. Las tablas por estrategia (`envios`, `dim_estrategia`, `h_estrategia_mes`,
  `h_importancia`) ya tienen como clave el id de la estrategia; `h_coincidencia` tiene `(mes, par)` y suma una fila por
  alternativa extra.
- **Tiempo**: ninguno con `cf01`; con N estrategias la inferencia crece con la suma de las semillas (design, § Tiempo).
- **Tablero en vivo**: mergear redespliega el tablero (Cloud Run) con el JavaScript nuevo.
