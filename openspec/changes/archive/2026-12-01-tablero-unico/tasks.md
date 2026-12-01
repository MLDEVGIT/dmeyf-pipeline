# Tasks

Fase 1 (grupos 1–7) y fase 2 (grupo 8, PSI e importancia en el reporte guardado). Las dos se hicieron el 1-dic:
la fase 2 no esperó a la clase (decisión 11, actualizada). Nunca se migra ni se corre `produccion` ni
`ensayo_general` desde esta rama.

## 1. Comprobaciones previas

- [x] 1.1 Comprobar que una lectura **con credenciales** de `gs://dmeyf-reporte-…/produccion/index.html` (API JSON,
  `alt=media`, `Authorization: Bearer $(gcloud auth print-access-token)`) devuelve la generación nueva enseguida
  después de reemplazar un objeto de prueba (`gs://dmeyf-reporte-…/prueba_cache/index.html`, que después se borra),
  mientras la lectura anónima sigue sirviendo la vieja. Verificar: anotado en `docs/nube.md` con los encabezados y
  las generaciones observadas. Si la lectura con credenciales también pasa por la caché, cambiar la decisión 3 por
  pedir `generation=<n>` antes de seguir
- [x] 1.2 Portar a esta rama el sondeo cuando falla `pedir()` que otra sesión está escribiendo en `tablero.html`
  (8.4/8.9 de `esqueleto-del-pipeline`) en cuanto llegue a `main`, o anotar su comportamiento esperado para el
  grupo 4. Verificar: el comportamiento figura en `docs/reporte.md` § En vivo

## 2. Una carpeta para el tablero

- [x] 2.1 Mover `tablero.py` a `pipeline_competencia02/tablero/servidor.py`, crear `tablero/__init__.py` y
  `tablero/__main__.py`, y dejar `tablero/logica.js`, `interfaz.js` y `tablero.css` donde están. Verificar:
  `python -m pipeline_competencia02.tablero --help` funciona, ya no hay un módulo y una carpeta con el mismo nombre, y
  las pruebas pasan sin cambiar lo que comprueban
- [x] 2.2 Sacar el armado del HTML de `reporte_html.py` a `tablero/pagina.py` (`html(R=None)`), sin importar
  `evaluacion` ni nada fuera de la biblioteca estándar. Verificar: `reporte_html.generar` produce el mismo archivo
  byte a byte que antes para la carpeta de muestra de `test_reporte.py`
- [x] 2.3 `Dockerfile`: copiar la carpeta `tablero/` entera más `__init__.py`, `config.py` y `registro.py`.
  `.github/workflows/tablero.yml`: disparar con `pipeline_competencia02/tablero/**`, `registro.py`, `config.py`,
  `Dockerfile`, `requirements-tablero.txt` y el propio workflow. Prueba nueva (`pruebas/test_imagen_tablero.py`): lee
  el `Dockerfile` y el workflow, recorre con `ast` los `import` de `servidor.py` y `pagina.py`, y falla si algo que
  importan no se copia o no dispara el despliegue. Verificar: la prueba falla si se borra una línea del `COPY` y pasa
  con el `Dockerfile` nuevo

## 3. Permisos y entornos sin pasos a mano

- [x] 3.1 El rol `tablero` lee todo: `acceso roles` y `acceso tablero` le dan `pg_read_all_data` (decisión 5, cambiada el 1-dic;
  antes `registro.migrar` daba `SELECT` sobre una lista cerrada, que se borró con `TABLAS_TABLERO`). Verificar con el
  Postgres local (`pruebas/test_acceso.py`): un usuario del rol, sin ningún permiso por esquema, lee el entorno
  compartido y el `pruebas_<usuario>` de un integrante, y no puede escribir
- [x] 3.2 `acceso tablero <usuario>` solo hace miembro del rol a la cuenta (sin `--esquemas`). `tablero.py --entornos`
  y `DMEYF_TABLERO_ENTORNOS` se retiran. `/api/entornos` devuelve los esquemas con `corrida` visible para el rol,
  con el de la corrida más reciente primero. Verificar: `pruebas/test_tablero.py` crea dos esquemas de `operador` y
  uno `pruebas_…`, y `/api/entornos` (conectado con un usuario del rol `tablero`) lista los tres, con el
  de la corrida más reciente primero
- [x] 3.3 Documentar en `docs/nube.md` (roles) y `docs/reporte.md` (quitar § «Al desplegar la migración 0005») que el
  rol del tablero lee todo, qué se resigna y por qué. Verificar: ningún documento ni script
  nombra `acceso tablero … --esquemas` ni `DMEYF_TABLERO_ENTORNOS` (`grep -rn`)

## 4. Una sola página

- [x] 4.1 `interfaz.js`: arrancar desde `iniciar(R, vivo)` en vez de leer `#datos` al cargar; con `vivo`, pedir
  `/api/estado` y `/api/reporte?entorno=…`, abrir los eventos (`EventSource`, sondeo cada 2 s con la marca al tercer
  error o al minuto sin nada, conexión cerrada con la pestaña oculta), y volver a pedir el reporte solo cuando
  `/api/estado` trae otra generación. Selector de entorno en el encabezado y `entorno` en el fragmento de la URL.
  Verificar: con el servidor local y la base local, la página en vivo dibuja Negocio, Modelo y datos y Operación con
  las mismas cifras que el archivo guardado de la misma carpeta
- [x] 4.2 Portar las pestañas **Corridas** (lista, etapas desplegables que se mantienen abiertas, eventos, barra de
  15 min con el margen, intentos) y **Avisos** (filtros por mes, etapa, nivel y regla; cantidad por regla y mes) de
  `tablero.html`, y la franja de estado del encabezado (último mes publicado, corrida en curso contra 15 min, último
  respaldo, marcado en rojo si falló). Las funciones puras van a `logica.js`. Verificar: `pruebas/test_reporte_tablero.py`
  (Node) prueba la cantidad por regla y mes, el estado del último respaldo y los intentos de un mes; a mano, una
  corrida de humo en otra terminal avanza en Corridas sin recargar
- [x] 4.3 Bloques del en vivo en las pestañas de Martín: variables más importantes por catálogo (asignadas a los meses
  por los primeros 12 caracteres de la huella, en negrita las nuevas contra el catálogo anterior) y el cambio de
  catálogo marcado, en Modelo y datos; commit y estado de cada corrida y respaldos, en Operación; mediciones
  eventuales, en Negocio. Sin E, cada bloque dice «solo en el tablero en vivo». Verificar: `test_reporte_tablero.py`
  prueba la asignación por huella y la marca «nueva»; `test_importancia.py` sigue pasando contra la página nueva
- [x] 4.4 Modo guardado: con `R` incrustado, la página no abre conexiones, oculta Corridas y Avisos y dice «copia del
  <fecha>» con el enlace al tablero en vivo. Verificar: `pruebas/test_reporte.py` comprueba que el archivo no tiene
  `EventSource` activo ni pedidos a `/api/`, y que abre con `file://` (prueba existente de autocontención)
- [x] 4.5 Borrar `tablero.html`, `_lectura` y `_resumen` de `servidor.py` y el `window.DATOS` sin uso. Verificar:
  `grep -rn "tablero.html\|_lectura\|window.DATOS"` no encuentra nada fuera de la historia de OpenSpec; las pruebas
  pasan
- [x] 4.6 Actualizar `docs/reporte.md` (una página, dos fuentes: qué sale de la carpeta y qué del registro, cuáles
  vistas existen solo en vivo) y `docs/PLAN_PRUEBAS.md` § 22 (pestañas nuevas). Verificar: cada pestaña y cada
  bloque de la página figura en `docs/reporte.md` con su fuente

## 5. El servidor lee el reporte publicado

- [x] 5.1 `/api/reporte?entorno=<esquema>`: baja `<esquema>/index.html` de `--reportes` (bucket con la API JSON por
  generación según 1.1, o una carpeta local), extrae el JSON de `<script id="datos">`, lo guarda en memoria por
  generación y lo devuelve. `/api/estado` informa la generación. Si no hay objeto o no se puede leer: 200 con
  `{"disponible": false, "motivo": …}` y Corridas y Avisos siguen andando. Verificar: `pruebas/test_tablero.py` con
  `--reportes <carpeta temporal>`: devuelve los meses del archivo, no lo vuelve a leer si no cambió, y con el archivo
  borrado responde `disponible: false` sin afectar `/api/estado`
- [x] 5.2 Prueba del modo público: recorrer `/`, `/api/entornos`, `/api/estado` y `/api/reporte` para una corrida que
  falló por un cliente repetido, y comprobar que ninguna respuesta tiene `quien`, `maquina`, `latido`, `error`,
  `traza`, mails ni números de cliente. Verificar: `pruebas/test_tablero.py` (extiende la prueba de hoy)
- [x] 5.3 `scripts/tablero_desplegar.sh`: `DMEYF_REPORTES=gs://dmeyf-reporte-…` en el servicio y quitar la lista de
  entornos (sin permisos sobre el bucket: es público y se lee por generación, 1.1). Verificar: corrido una vez; `gcloud
  run services describe` muestra `DMEYF_REPORTES` y no `DMEYF_TABLERO_ENTORNOS`; gasto anotado en `docs/nube.md`.
  Hecho el 1-dic por el workflow del merge (#22), que fija las mismas variables que el script: el servicio quedó con
  `DMEYF_REPORTES=gs://dmeyf-reporte-proj-uba-261012163242176` y sin `DMEYF_TABLERO_ENTORNOS`

## 6. Sin atraso en la copia pública

- [x] 6.1 `respaldo.subir_reporte(raiz, cfg)`: sube `registro/reporte_seguimiento.html` a
  `<reporte_publico>/<esquema>/index.html` (el de la carpeta si no hay registro) con `--cache-control=no-store`. La
  usan la etapa `respaldo` y `mensual` después de `regenerar_reporte` y antes de cerrar la corrida, fuera de
  `total_desde_entrada_s` (`tiempos_finales.subida_reporte_s`). Si falla, el mes sigue completado y queda el error en
  `tiempos_finales` y en el log. Verificar: prueba con `gs` simulado: al completar un mes se sube dos veces (respaldo y
  cierre), la segunda con el mes completado y su tiempo total, antes de `cerrar`; una subida que falla no cambia el
  código de salida
- [x] 6.2 Documentar en `docs/reporte.md` que la copia pública ya no va un paso atrás, salvo en `produccion` y
  `ensayo_general` con la `v3`, donde Corridas muestra el mes completado en el momento. Verificar: el párrafo del
  atraso de hoy ya no está, y el caso de la `v3` sí

## 7. Despliegue y verificación de la fase 1

- [x] 7.1 Workflow: `gcloud run deploy --no-traffic --tag candidata --remove-env-vars DMEYF_TABLERO_ENTORNOS`, prueba
  de humo contra la dirección de la etiqueta (`/`, `/api/entornos`, `/api/estado` y `/api/reporte` del primer entorno,
  con 200 y JSON) y después `update-traffic --to-latest`. Documentar en `docs/nube.md` § Despliegue automático, y la
  vuelta atrás (`update-traffic --to-revisions=<anterior>=100`) en `docs/OPERACION.md`. Verificar: con
  `workflow_dispatch`, una revisión que falla la prueba de humo (provocada en una rama de prueba con un `/api/entornos`
  que devuelve 500, desplegada a mano con `--no-traffic`) no recibe tráfico. Hecho el 1-dic. El camino feliz, en
  el merge (7.6). La falla, con los mismos pasos a mano (el workflow solo despliega desde `main`): una revisión con
  `/api/entornos` en 500 desplegada con `--no-traffic --tag=candidata`; `scripts/tablero_humo.sh` contra su dirección
  salió con 1 (en el workflow, el paso del tráfico no corre), el tráfico siguió 100 % en `00021-xil` y el enlace
  público respondió. Después, la etiqueta volvió a la que sirve y la rota se borró (antes, una revisión sin tráfico
  con la misma imagen, porque Cloud Run no deja borrar la última creada; `docs/OPERACION.md`)
- [x] 7.2 Desplegar a mano una candidata desde la rama y mirarla contra `produccion`, `ensayo_general` y `ensayo`
  (solo lectura). Verificar: los seis meses de `produccion` con 632,0 M de ganancia realizada acumulada, iguales al
  `index.html` del bucket; Corridas muestra sus corridas; ninguna fila nueva en `produccion` ni en `ensayo_general`
  (conteo antes y después)
- [x] 7.3 Agustina, en Cloud SQL y una vez: `python -m pipeline_competencia02.acceso roles` (da `pg_read_all_data` al
  rol `tablero`; idempotente, no toca ningún esquema). Verificar: la candidata lista todos los esquemas con registro,
  también los `pruebas_<usuario>`, y ningún conteo de `produccion` ni `ensayo_general` cambia. (El 30-nov se corrió
  `registro migrar` en `ensayo`, `humo` y `planb` con el mecanismo anterior: `aplicadas()` no cambió; en `humo` el rol
  quedó solo con la lista cerrada, que `pg_read_all_data` vuelve a cubrir entera)
- [x] 7.4 Ensayo de punta a punta: crear un entorno compartido nuevo (`acceso entorno tablero_unico` + `registro
  migrar`), procesar 202001 con `--reporte-publico` en una VM y seguirlo por el enlace público. Verificar: el entorno
  aparece solo, Corridas avanza en vivo, al completar el mes el reporte del enlace y el del bucket lo muestran
  completado con su tiempo total, y no se corrió ningún comando de permisos ni se tocó la configuración del servicio.
  Después, borrar el esquema, el objeto del bucket y la VM; gasto anotado en `docs/nube.md`. Hecho el 1-dic con la
  candidata (el enlace público sigue en la revisión de `main` hasta el merge): `tablero_unico` apareció solo; 202002
  apareció completado en Corridas con la página abierta desde antes, sin recargar; el bucket y el tablero dieron
  202001 con 133,6 s y 202002 con 123,6 s; el objeto se subió con `no-store`
- [x] 7.5 README: un solo enlace (el tablero) y el reporte guardado como copia sin conexión. Verificar: el README no
  describe dos tableros
- [x] 7.6 PR a `main` antes del 7-dic, con las pruebas pasando. Verificar: el workflow despliega la candidata, pasa la
  prueba de humo y mueve el tráfico; el enlace público muestra la página nueva. Hecho el 1-dic: #22 mergeado, el
  workflow desplegó la candidata, pasó la prueba de humo y le pasó el tráfico (revisión `dmeyf-tablero-00019-vus`,
  100 %); `scripts/tablero_humo.sh` pasa contra el enlace público, que sirve la página en vivo
- [x] 7.7 La página abre en `produccion` salvo que la URL pida otro entorno (si no existe, en el de la corrida más
  reciente), porque abrir el más reciente mostraba un entorno de pruebas sin reporte publicado. Verificar:
  `pruebas/test_reporte_tablero.py` (`entornoInicial`)

## 8. Fase 2

- [x] 8.1 La etapa `calidad` deja el PSI de cada variable en `reporte.json`, y el bloque de deriva lo muestra (la
  columna «PSI 2019» deja de decir «no disponible» en las ejecuciones nuevas). Verificar: prueba sobre la muestra
  con el mismo PSI que `h_calidad` para un mes
- [x] 8.2 Las variables más importantes pasan al reporte (`diagnosticos/importancia_<huella>.json` al calcularlas en
  `agregados_y_reporte`, y en `R`), así la copia sin base las muestra. Verificar: el reporte de una ejecución sin base
  muestra el bloque con los mismos valores que `h_importancia`
- Hecho el 1-dic: `etapas/calidad.py` deja `calidad.psi` en `reporte.json` y el reporte lo resume por mes
  (`reporte_html.psi_mes`: el mayor, su variable y cuántas pasan 0,25); `agregados.importancia_del_catalogo` guarda
  `diagnosticos/importancia_<huella>.json`, que la etapa escribe con o sin base, la base toma de ahí y el reporte
  incluye. Verificado en `pruebas/test_importancia.py` (mismo PSI que `h_calidad` para 202002, mismas filas que
  `h_importancia`, y `reconstruir` recupera la importancia de un catálogo viejo desde su archivo) y `TestPSI`

## Workflow follow-up

- Archivado el 1-dic sin sincronizar la spec, sin esperar a `esqueleto-del-pipeline` (decisión de Agustina): la spec
  `reporte-de-seguimiento` tiene requisitos MODIFIED que necesitan la capacidad ya creada. Se aplica a mano al
  archivar `esqueleto-del-pipeline` (anotado en su «Workflow follow-up»).
- Decidir con el equipo, después de la clase, qué pasa con las tablas `h_*` y `dim_*` (design, Open Questions), en un
  cambio aparte.
- Agregar `tablero-unico` al orden de `docs/MEJORAS.md` § Orden planeado.
