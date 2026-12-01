# Proposal

## Why

Hoy hay dos tableros que muestran casi lo mismo con dos códigos y dos fuentes: el tablero en vivo (`tablero.py` y
`tablero.html`, Cloud Run, lee la base) y el reporte de seguimiento de Martín (`reporte_html.py` y `tablero/`, lee los
archivos de la carpeta de ejecución). Las mismas cifras (ganancia, envíos, coincidencia, tiempos por etapa) se calculan
dos veces, en el examen hay que explicar las dos, y quien abre el enlace público ve las vistas pobres de los meses
mientras las buenas quedan en un archivo aparte. Además, mantener el tablero en vivo tiene tres pasos a mano: dar
permisos con `acceso tablero` en cada entorno o tabla nueva, la lista `DMEYF_TABLERO_ENTORNOS` fija en Cloud Run y una
copia pública que va un mes atrás.

## What Changes

- **Una sola página.** La base es el reporte de seguimiento (pestañas Negocio, Modelo y datos y Operación, filtros en
  la URL, `logica.js` probada con Node). Se le agregan las pestañas **Corridas** y **Avisos** del tablero en vivo y los
  bloques que hoy solo tiene el en vivo: variables más importantes por catálogo, respaldos, commit de cada corrida y
  mediciones eventuales. **Se borra `tablero.html`** y las consultas de las tablas `h_*` de `tablero.py`.
- **Una fuente por clase de dato.** Las cifras por mes salen solo de los archivos de la carpeta de ejecución
  (`reporte_html.datos`, que ya funciona sin base). Lo que pasa en vivo (corridas, etapas, eventos, avisos) sale solo
  del registro en la base.
- **El reporte guardado es una foto del tablero:** el mismo HTML con sus datos incrustados; abre sin conexión y sin
  base, como hoy.
- **El tablero en vivo lee el reporte ya publicado** en el bucket público (`<esquema>/index.html`), así
  funciona igual con `produccion` y `ensayo_general`, que quedan en la migración 0004 con `clase-cf01-v3`.
- **Permisos sin pasos a mano:** el rol `tablero` lee todo (`pg_read_all_data`, dado una vez por `acceso`). No hay
  permisos por esquema ni por tabla; `acceso tablero --esquemas` deja de hacer falta.
- **Entornos sin lista:** el tablero muestra todos los esquemas con registro, también los de pruebas de cada
  integrante. **Se retira `DMEYF_TABLERO_ENTORNOS`** y la opción `--entornos`.
- **Sin atraso:** al completar el mes, `mensual` vuelve a subir el reporte regenerado antes de cerrar la corrida, y las
  subidas van con `Cache-Control: no-store`.
- **Un despliegue que no se toca:** todo el tablero vive en la carpeta `pipeline_competencia02/tablero/`. El workflow y
  el `Dockerfile` cubren la carpeta entera, y el despliegue prueba la revisión nueva con su propia dirección antes de
  mandarle tráfico.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `reporte-de-seguimiento`: el reporte guardado y el tablero en vivo pasan a ser la misma página; las cifras por mes salen
  de la carpeta de ejecución y no de las tablas agregadas; la copia pública incluye el mes completado; el tablero se
  mantiene solo (entornos, permisos, despliegue).

La capacidad la crea `esqueleto-del-pipeline`, que se archiva antes que este cambio.

## Impact

- **Código:** `pipeline_competencia02/tablero.py` y `tablero/` pasan a una carpeta-paquete `tablero/` (servidor,
  página, `logica.js`, `interfaz.js`, `tablero.css`); se borra `tablero.html`; `reporte_html.py` conserva `datos()` y
  usa la página compartida; `respaldo.py` y `mensual.py` suben el reporte al completar; `acceso.py` le da
  `pg_read_all_data` al rol `tablero`, se borra `TABLAS_TABLERO` y `acceso tablero` queda en dar el rol una vez.
- **Nube:** `.github/workflows/tablero.yml` (caminos, revisión candidata, prueba de humo, tráfico),
  `Dockerfile`, `scripts/tablero_desplegar.sh` (sin lista de entornos; `DMEYF_REPORTES` con el bucket
  del reporte, que el servicio lee por generación, sin permisos). Se quita la variable `DMEYF_TABLERO_ENTORNOS` del servicio.
- **No cambia:** `produccion` ni `ensayo_general` (no se migran ni se corren), las tablas de lectura `h_*` y
  `reconstruir`. Las tablas `h_*` siguen escribiéndose, aunque el tablero deje de leerlas salvo `h_importancia`; qué
  hacer con ellas queda abierto (design, Open Questions).
- **Pruebas:** `test_tablero.py`, `test_reporte.py`, `test_reporte_tablero.py`, `test_acceso.py` y una prueba nueva de
  que la imagen y el workflow cubren todo lo que el servidor importa.
- **Docs:** `docs/reporte.md`, `docs/nube.md`, `docs/OPERACION.md`, README (un solo enlace del tablero, el del
  reporte guardado como copia), `docs/PLAN_PRUEBAS.md` § 22.
- **Clase del 10-dic:** el tablero en Cloud Run se despliega solo desde `main`, así que lo que se mergee antes cambia
  lo que ve el tutor. El design fija qué entra antes, con fecha de corte, y qué queda para después.
