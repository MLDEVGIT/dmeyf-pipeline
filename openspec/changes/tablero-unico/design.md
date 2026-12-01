# Design

## Context

Motivo en `proposal.md`. Estado al 30-nov (`main` = `d7ca919`):

- **Tablero en vivo:** `tablero.py` (276 líneas, servidor de la biblioteca estándar) y `tablero.html` (284). Lee el
  registro (`corrida`, `etapa`, `evento`) y las tablas de lectura `h_*`/`dim_*` con el rol `tablero`. Los cambios
  llegan por `NOTIFY` → `LISTEN` → Server-Sent Events, con sondeo cada 2 s como respaldo. En modo público devuelve una
  lista cerrada de campos. En Cloud Run (`dmeyf-tablero`), desplegado por `.github/workflows/tablero.yml` en cada push a
  `main` que toque `tablero.py`, `tablero.html`, `Dockerfile` o `requirements-tablero.txt`.
- **Reporte de seguimiento:** `reporte_html.py` (300; `datos()` arma un JSON con los archivos de la carpeta y `html()`
  lo incrusta) y `tablero/` (`interfaz.js` 477, `logica.js` 197, `tablero.css` 94). Funciona sin base. Lo generan
  `agregados_y_reporte` al publicar y `mensual` al completar; `respaldo` lo sube a
  `gs://dmeyf-reporte-…/<nombre de la carpeta>/index.html`.
- **Hoy, `tablero.py` (módulo) y `tablero/` (carpeta sin `__init__.py`) conviven con el mismo nombre:** Python importa
  el módulo y la carpeta funciona como datos. Es una trampa para el examen.
- **La versión de la clase no cambia el reporte:** `git diff clase-cf01-v3 origin/main` no toca `reporte_html.py` ni
  `tablero/`. Por eso el `index.html` que la `v3` sube para `produccion` y `ensayo_general` tiene el mismo formato de
  datos que el de `main`.
- **Caché del bucket público:** el objeto `produccion/index.html` se sirve con `cache-control: public, max-age=3600`,
  tanto por la dirección pública como por la API JSON con `alt=media` sin credenciales (comprobado el 30-nov). Quien lo
  lea sin cuidado puede recibir una versión de hasta una hora atrás.
- **El rol `tablero` y los permisos:** `information_schema.tables` ya devuelve solo las tablas sobre las que el rol
  tiene algún permiso, así que `tablero.esquemas()` ya descubre los entornos por permiso; la lista
  `DMEYF_TABLERO_ENTORNOS` es redundante. Hoy el rol tiene `SELECT` tabla por tabla, dado a mano con
  `acceso tablero --esquemas` en cada entorno nuevo y en cada tabla nueva.
- **Restricción dura:** `produccion` y `ensayo_general` quedan en 0001–0004 y se corren solo con `clase-cf01-v3`. No se
  migran ni se escriben desde este cambio.

### Vista por vista

| Tema | En vivo (`tablero.html`, base) | Seguimiento (Martín, archivos) | Queda |
| --- | --- | --- | --- |
| Corridas, etapas y eventos en vivo, barra de 15 min, intentos | sí, solo acá | intentos y rechazos por mes, sin etapas | en vivo |
| Avisos y errores, filtros, cantidad por regla y mes | sí | alertas de datos por variable | los dos: avisos del registro; alertas de datos en Modelo y datos |
| Resumen | 6 indicadores | tarjetas de Negocio por estrategia | tarjetas de Martín y una franja de estado en vivo en el encabezado |
| Ganancia, envíos, AUC, curva | tabla, una curva de la recomendada | 8 métricas, las dos estrategias, curva del mes, pendientes nunca en 0, disponibilidad de etiquetas | Martín |
| Coincidencia | tabla | serie con 5 métricas | Martín |
| Calidad de datos | mapa de rotas y PSI > 0,25 | ceros y faltantes por variable, mapa de alertas, clientes nuevos y lags, deriva | Martín; el PSI queda como brecha (decisión 10) |
| Modelos | catálogo por mes con el cambio marcado, corte y su fuente, variables más importantes | catálogo y sha de cada modelo en el encabezado, versiones | Martín más el bloque de importancia y el cambio de catálogo |
| Operación | tabla etapa × mes, memoria, filas, commit, respaldos | barras por etapa con 900 s y 450 s, memoria, versiones | Martín más commit y respaldos |
| Mediciones eventuales | sí | no | en vivo |
| Filtros en la URL, ayuda, modo oscuro | no | sí | Martín |

Las vistas de meses las resuelve mejor el de Martín en cada tema; el en vivo aporta lo que solo está en el registro.

## Goals / Non-Goals

**Goals:**

- Un HTML y un JavaScript para el tablero en vivo y el reporte guardado.
- Cada cifra por mes se calcula en un solo lugar.
- Ningún paso a mano al crear un entorno, agregar una tabla que el tablero lee o cambiar el código del tablero.
- `produccion` y `ensayo_general` (0004, `v3`) se ven completos sin tocarlos.

**Non-Goals:**

- Cambiar las tablas `h_*`, `agregados.py` o `reconstruir`: siguen como están (Open Questions).
- Cambiar qué calcula `reporte_html.datos()`, salvo lo que nombra la decisión 10.
- Un tablero con sesión o escritura: sigue siendo de solo lectura y público con lista cerrada de campos.
- Cambiar el empuje (`NOTIFY`/SSE/sondeo) más allá de mudarlo a la página nueva.

## Decisions

### 1. La página de Martín es la base; el en vivo le agrega dos pestañas y cuatro bloques

Pestañas: **Corridas**, **Negocio**, **Modelo y datos**, **Operación**, **Avisos**. Corridas y Avisos se traen de
`tablero.html` tal cual, con su comportamiento (etapas desplegables que no se cierran al refrescar, filtros de avisos,
la marca «actualizando cada 2 s»). A Modelo y datos se le suma el bloque de variables más importantes por catálogo y el
cambio de catálogo marcado. A Operación, el commit y el estado de cada corrida y los respaldos. A Negocio, las
mediciones eventuales. El encabezado lleva una franja de estado (último mes publicado, corrida en curso y su tiempo
contra 15 min, último respaldo) que reemplaza a la pestaña Resumen. **Se borra `tablero.html`.**

Las funciones puras nuevas (agrupar avisos por regla y mes, asignar importancia a los meses por huella, resumen de
corridas) van a `logica.js`, que se prueba con Node como hoy.

*Por qué esta base:* en cada vista de meses la de Martín es más completa y ya tiene reglas probadas (los meses sin
clase no suman, nunca se muestran como 0). Portar Corridas y Avisos son ~110 líneas; rehacer las vistas de Martín
sobre `tablero.html` serían ~500. *Alternativa descartada:* dos pestañas de navegador con un enlace entre ambas.
Seguirían siendo dos códigos y dos fuentes para las mismas cifras.

### 2. Dos clases de datos, una fuente cada una

```
  carpeta de ejecución (VM o Windows, con o sin base)
  registro/meses, diagnosticos/<mes>/reporte.json, retrospectiva/
              |
              |  reporte_html.datos()  -->  R: reporte por mes (ya es público)
              v
  registro/reporte_seguimiento.html  ==(respaldo / mensual)==>  gs://dmeyf-reporte-.../<esquema>/index.html
  (la página + R incrustado; abre sin red)                                   |
                                                                             | R, por generación (API JSON)
  Cloud SQL: corrida, etapa, evento,                                         v
  publicacion, medicion_eventual,      --LISTEN-->  tablero (Cloud Run)  --SSE + /api-->  navegador:
  h_importancia                         E: en vivo                                         la misma página, R + E
```

- **R (reporte):** lo que hoy arma `reporte_html.datos()`. Se calcula **solo** desde la carpeta de ejecución.
- **E (en vivo):** corridas, etapas, eventos, avisos, respaldos, mediciones e importancia. Sale **solo** del registro,
  con la lista cerrada de campos del modo público.

*Por qué la carpeta para el reporte:* es la única fuente que existe en todos los modos (VM con Cloud SQL, plan B con
Postgres local, Windows sin base), y es lo que ya mira el reporte guardado. *Alternativas descartadas:*
(a) calcular R desde las tablas `h_*`: sería un segundo código para las mismas cifras y no funciona sin base;
(b) guardar R como JSON en una tabla nueva: necesita una migración que `produccion` y `ensayo_general` no van a tener,
así que igual haría falta otro camino para ellos; (c) que el servidor lea la carpeta del bucket de datos: ese bucket es
privado y tiene salidas por cliente, y el servicio público no debe poder leerlo.

### 3. El servidor lee el reporte publicado, por generación

`/api/reporte?entorno=<esquema>` baja `gs://dmeyf-reporte-…/<esquema>/index.html`, extrae el JSON de
`<script id="datos">` y lo devuelve. Lo guarda en memoria por generación del objeto: si la generación no cambió, no lo
vuelve a bajar. La página pide `/api/reporte` al abrir y cuando `/api/estado` informa una generación distinta.

- **Por generación, sin credenciales:** primero los metadatos (`?fields=generation`, que nunca se cachean) y después
  el contenido con `?alt=media&generation=<n>`, que devuelve exactamente esa generación aunque la caché tenga otra.
  Comprobado el 30-nov (tarea 1.1, `docs/nube.md` § Caché del bucket público del reporte): una lectura con
  credenciales **sí** pasa por la caché, así que las credenciales no resolvían nada. El bucket ya es público, y la
  cuenta `dmeyf-tablero` no necesita ningún permiso sobre él.
- **Nombre del objeto = esquema.** Hoy se sube como `cfg['nombre']` (la carpeta). En los cinco entornos del bucket
  coincide con el esquema; el código nuevo sube como `cfg['registro']['esquema']` para que sea una regla y no una
  coincidencia. Sin registro (Windows), sigue el nombre de la carpeta.
- **Fuente configurable:** `--reportes gs://…` (Cloud Run, por defecto desde la configuración) o `--reportes <carpeta>`
  con `<esquema>/index.html` adentro (pruebas y uso local sin red). En la carpeta, la «generación» es la fecha de
  modificación del archivo.

*Por qué del bucket y no de la base:* `produccion` y `ensayo_general` ya tienen su `index.html`, en el mismo formato
(Context), sin migrar nada. Y lo que el servidor devuelve como reporte es por construcción lo que ya es público, así
que no necesita otra lista cerrada de campos.

### 4. El reporte guardado es la misma página con R incrustado

Un solo armador, `tablero/pagina.py`: `html(R=None)`. Sin R, es la página en vivo (pide `/api/estado`,
`/api/reporte` y abre los eventos). Con R, es la foto: no abre conexiones, oculta Corridas y Avisos, y dice «copia
del <fecha>» con el enlace al tablero en vivo. `reporte_html.generar()` llama a `pagina.html(datos(carpeta))`. Ningún
recurso externo, como hoy.

*Por qué sin E en la foto:* la foto se genera dentro de la corrida (en `agregados_y_reporte` y al completar), y E en
ese momento mostraría la corrida misma a medio terminar. Los intentos y rechazos por mes ya están en R (Operación).
*Alternativa descartada:* incrustar también E cuando hay base. Agrega un caso al armador sin aportar nada que R no
tenga.

### 5. Permisos: el rol `tablero` lee todo (`pg_read_all_data`)

`acceso roles` y `acceso tablero` le dan al rol `tablero` el rol predefinido `pg_read_all_data` (aparte de los otros
subcomandos: si Cloud SQL no deja otorgarlo, fallan solo esos dos): lectura de todas las tablas de
todos los esquemas, también las futuras. No hay permisos por esquema ni por tabla, ni ningún paso al crear un entorno o
agregar una tabla. `acceso tablero <usuario>` queda solo para hacer miembro del rol a la cuenta del servicio, una vez,
desde `tablero_desplegar.sh`. `TABLAS_TABLERO` se borra. El rol sigue sin poder escribir.

*Qué se resigna* (decidido con Agustina el 1-dic): la base ya no le impide al tablero leer `control_calidad` y
`envios`, que tienen números de cliente. Que el público no los vea lo aseguran el servidor (consultas a tablas y
columnas fijas) y el modo público (lista cerrada de campos), probados en `test_publico_en_todas_las_direcciones`. Se
pierde una segunda barrera: si una consulta nueva del servidor leyera una de esas tablas, la base no la frenaría.

*Por qué igual:* el servicio es de solo lectura, sobre el dataset del curso, con consultas fijas y probadas, y así no
queda ninguna pieza de permisos para operar ni para explicar. *Alternativas descartadas:* (a) que `registro migrar`
diera `SELECT` sobre una lista cerrada de tablas (lo primero que se implementó): falla cerrado, pero necesita que la
administradora le dé el `USAGE` de cada `pruebas_<usuario>` al crearlo (el esquema es suyo y las tablas del integrante)
y es código que mantener; (b) `ALTER DEFAULT PRIVILEGES … TO tablero` por esquema: los mismos permisos amplios que
`pg_read_all_data`, pero esquema por esquema; (c) seguir con `acceso tablero --esquemas` a mano.

**Todos los esquemas se muestran**, también los `pruebas_<usuario>` (decidido con Agustina el 1-dic): el tablero sirve
para seguir las pruebas de cada integrante, y el modo público ya filtra quién corrió, la máquina, las trazas y los
errores en cualquier esquema.

### 6. Entornos: los que el rol puede leer

`/api/entornos` devuelve los esquemas con tabla `corrida` visible para el rol (con `pg_read_all_data`, todos), como
hoy, y deja de filtrar por `--entornos`/`DMEYF_TABLERO_ENTORNOS`. El entorno que se abre por defecto es `produccion`, salvo que la URL
pida otro (`#…&entorno=x`); si `produccion` no existe, el de la corrida más reciente. (Al principio era siempre el de
la corrida más reciente; el 1-dic eso abría `pruebas_agustina`, sin reporte publicado, y Negocio, Modelo y datos y
Operación se veían vacías.) Para sacar un entorno del tablero se borra el esquema; no hay lista que
mantener.

### 7. Sin atraso: el reporte se sube otra vez al completar, antes de cerrar la corrida

`respaldo.subir_reporte(raiz, cfg)` (la misma función que usa la etapa `respaldo`) se llama también en `mensual`,
después de `regenerar_reporte` y antes de `rc_base.cerrar(...)`. El cierre de la corrida emite el `NOTIFY` que hace que
la página pregunte de nuevo, y para entonces el objeto nuevo ya está. Queda fuera de `total_desde_entrada_s`, junto a la
regeneración final (`tiempos_finales.subida_reporte_s`). Si la subida falla, el mes sigue completado (la salida ya
está publicada y respaldada) y queda anotado en `tiempos_finales` y en el log. Cada subida lleva
`--cache-control=no-store`.

*Límite:* `produccion` y `ensayo_general` corren con la `v3`, que no tiene esto: el día de la clase el último mes del
bucket queda sin su tiempo total hasta el mes siguiente. La pestaña Corridas lo muestra completado y con su duración en
el momento, desde el registro.

### 8. Una carpeta, un despliegue, y la revisión se prueba antes de recibir tráfico

```
pipeline_competencia02/tablero/
  __init__.py      __main__.py  (python -m pipeline_competencia02.tablero, como hoy)
  servidor.py      (ex tablero.py: /, /api/entornos, /api/estado, /api/reporte, /api/eventos)
  pagina.py        (arma el HTML; sin pandas ni evaluacion)
  logica.js  interfaz.js  tablero.css
```

- El `Dockerfile` copia la carpeta entera (más `__init__.py`, `config.py` y `registro.py`).
- El workflow se dispara con `pipeline_competencia02/tablero/**`, `registro.py`, `config.py`, `Dockerfile`,
  `requirements-tablero.txt` y el propio workflow. Un archivo nuevo del tablero queda cubierto sin tocar nada.
- **Revisión candidata:** `gcloud run deploy --no-traffic --tag candidata`, prueba de humo contra la dirección de la
  etiqueta (`scripts/tablero_humo.sh`: `/`, `/api/entornos`, `/api/estado` y `/api/reporte` del entorno más reciente,
  con código 200 y JSON, y `/api/estado` en modo público), y recién entonces `gcloud run services update-traffic --to-latest`. Si la prueba falla, el tráfico sigue en la
  revisión anterior y el workflow queda en rojo.
- Antes de la candidata, el workflow corre las mismas pruebas que cada PR (`pruebas.yml`, reutilizable; vino de
  `main`, PR #20): si fallan, no se despliega.
- Se quita `DMEYF_TABLERO_ENTORNOS` del servicio una vez (`--remove-env-vars` en el workflow, idempotente).
- Una prueba unitaria lee el `Dockerfile` y el workflow y comprueba que todo lo que importa el servidor está copiado y
  en los caminos que disparan el despliegue.

*Por qué la candidata:* `main` despliega solo, y el día de la clase el tutor mira este enlace. Probar la revisión con su
propia dirección antes de moverle el tráfico cuesta un paso del workflow, y evita que un merge deje el enlace roto.

### 9. Qué ve el público

- R: lo que ya está en el bucket público. No se filtra de nuevo.
- E: la lista cerrada de hoy (sin `quien`, `maquina`, `latido`, `error`, `traza`), sin el motivo de ninguna corrida
  (el de una falla puede nombrar un cliente; el de una corrida liberada, quién y en qué máquina) y con los eventos
  recortados a la parte que reconoce `EVENTOS_PUBLICOS` («[etapa] fallida en 1,2 s:», sin el texto del error), más `h_importancia` (nombres de variables) y `medicion_eventual` (mes y motivo).
- La prueba del modo público recorre todas las direcciones, incluida `/api/reporte`.

### 10. Lo que el en vivo tenía y el reporte no: PSI e importancia sin base

- **PSI** (`h_calidad.psi`): hoy R no lo tiene, porque la etapa `calidad` lo calcula pero no lo deja en
  `reporte.json`. Va al bloque de deriva cuando la etapa lo escriba en `reporte.json` (tarea de la fase 2); hasta
  entonces la columna «PSI 2019» dice «no disponible», como hoy en el reporte de Martín.
- **Variables más importantes:** salen de E (`h_importancia`), así que la foto sin base no las tiene y lo dice.
  Pasarlas a R (un `importancia.json` por catálogo en la carpeta) queda para la fase 2.

### 11. Antes y después de la clase del 10-dic

**Fase 1, antes de la clase, con corte el 7-dic:** decisiones 1 a 9. No toca la `v3` ni `produccion`: la clase corre
con la `v3`, y lo único que cambia para el tutor es la página del enlace. Se mergea solo si para el 7-dic está
verificada contra `produccion` y `ensayo_general` (la revisión candidata con su dirección propia, solo lectura). Si
no, se mergea después del 10. Del 8 al 10 no se mergea nada que toque `pipeline_competencia02/tablero/`.

**Fase 2:** PSI e importancia en R (decisión 10), y decidir qué pasa con las tablas `h_*` (Open Questions). Se
pensó para después de la clase; el 1-dic se decidió no esperar y se hizo junto con el cierre de la fase 1 (las
ejecuciones de la clase corren con la `v3`, que no tiene este código).

*Por qué este corte:* la fase 1 es lo que ve el tutor y lo que saca los pasos a mano. La revisión candidata y el
tráfico que no se mueve sin prueba de humo hacen que el riesgo del día sea el de un enlace que sigue en la revisión
anterior, no el de uno roto. Tres días de margen alcanzan para mirar el tablero nuevo con el ensayo.

### Cuánto código queda

| | Hoy | Después (estimado) |
| --- | --- | --- |
| Servidor (`tablero.py` → `servidor.py`) | 276 | ~200 (sin `_lectura` ni `_resumen`; con `/api/reporte`) |
| `tablero.html` | 284 | 0 |
| `reporte_html.py` | 300 | ~270 (sin `html()`, que pasa a `pagina.py`, ~40) |
| `interfaz.js` + `logica.js` + `tablero.css` | 768 | ~950 (Corridas, Avisos, bloques, transporte en vivo) |
| **Total** | **1.628** | **~1.460**, con un HTML en lugar de dos |

## Risks / Trade-offs

- [La caché del bucket] → Comprobado (tarea 1.1): las credenciales no la saltean, la generación sí. El servidor
  lee por generación; la dirección pública, desde la primera subida con `no-store`.
- [El tablero en vivo queda atado al bucket del reporte] → Sin bucket (plan B local, Windows) se usa
  `--reportes <carpeta>`. Si el bucket no responde, Corridas y Avisos siguen andando y el reporte muestra «no
  disponible» con el motivo.

- [Un entorno sin `--reporte-publico` no tiene reporte en el tablero en vivo] → Se muestra «sin reporte publicado»
  con el comando que lo agrega. Todos los entornos compartidos actuales lo tienen.
- [Las tablas `h_*` siguen escribiéndose sin que el tablero las lea] → Costo chico (una transacción por mes) y siguen
  siendo la forma de consultar con SQL. Su destino queda abierto, sin bloquear este cambio.
- [Merge cerca de la clase] → Corte el 7-dic, revisión candidata, tráfico que no se mueve sin prueba de humo, y
  `gcloud run services update-traffic --to-revisions=<anterior>=100` documentado en `docs/OPERACION.md`.
- [Otra sesión está cambiando `tablero.html` (sondeo cuando falla `pedir()`, 8.4/8.9)] → Ese comportamiento se
  porta tal cual a la página nueva, y la prueba de 8.4 (eventos bloqueados → sondeo con la marca → vuelve solo) se
  repite sobre ella.

## Migration Plan

1. Rama `agustina/tablero-unico` desde `main`. Implementar la fase 1 con las pruebas.
2. Desplegar a mano una revisión candidata desde la rama (`gcloud run deploy --no-traffic --tag candidata`) y mirarla
   contra `produccion`, `ensayo_general` y `ensayo`.
3. `python -m pipeline_competencia02.acceso roles` una vez en Cloud SQL, como administradora (`GRANT pg_read_all_data
   TO tablero`), y `bash scripts/tablero_desplegar.sh` (`DMEYF_REPORTES` en el servicio; el rol sin lista de esquemas).
4. PR a `main` antes del 7-dic. El workflow despliega la candidata, la prueba y le pasa el tráfico.
5. Nada por entorno: `produccion` y `ensayo_general` (0004) se ven sin migrarlos ni tocarlos.

**Vuelta atrás:** `gcloud run services update-traffic dmeyf-tablero --to-revisions=<revisión anterior>=100`.
`pg_read_all_data` no estorba al tablero viejo (que lee un subconjunto), y `DMEYF_TABLERO_ENTORNOS` se vuelve a poner con
`--update-env-vars` si hiciera falta.

## Open Questions

- **Las tablas `h_*` y `dim_*`:** borrarlas (con `agregados.py` y `reconstruir`), o que vuelvan a ser la fuente del
  reporte cuando no haga falta el modo sin base. No cambia la fase 1. Se decide después de la clase, con el equipo,
  en un cambio aparte. Este cambio ya corrige el requisito «Lectura desde tablas agregadas», que desde la integración
  del 30-nov (8.10) no se cumplía: describe las tablas tal como quedan y ya no dice que el reporte lee solo de ellas.
