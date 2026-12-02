# Tasks

## 1. El aviso de la corrida

- [x] 1.1 `politica_incidentes.json`: versión 7, `umbrales.margen_tiempo_s = 600` y el `criterio` de
  `tiempo_cerca_del_limite` con «el techo propio de 600 s (decisión del 2-dic)» (design, decisión 3); verificar que
  `python -m unittest discover -s pruebas -t .` pasa (las pruebas que fijan la versión de la política usan sus propios
  reportes de ejemplo).
- [x] 1.2 `etapas/publicacion.py`: leer `pol.umbrales["margen_tiempo_s"]` sin valor por defecto (decisión 1),
  manteniendo `DMEYF_MARGEN_TIEMPO_S`; prueba nueva que, con un umbral bajo por la variable, el aviso
  `tiempo_cerca_del_limite` lleva en el detalle `margen_s` y `hasta_publicar_s`, y que sin la variable el margen es 600.
- [x] 1.3 `scripts/control_de_tiempo.py`: `--margen` por defecto 600 y docstring con el techo propio; verificar con
  `python scripts/control_de_tiempo.py --help`.

## 2. El reporte y el tablero

- [x] 2.1 Mover `LIMITE_S = 900` y `MARGEN_S = 600` a `tablero/pagina.py`; `reporte_html.py` y `tablero/servidor.py`
  los importan de ahí (sin 900 ni 450 escritos en el servidor); actualizar `pruebas/test_reporte.py` (`(900, 600)`) y
  verificar que `pruebas/test_imagen_tablero.py` sigue pasando.
- [x] 2.2 Prueba del lazo: `umbrales.margen_tiempo_s` de la política es igual a `pagina.MARGEN_S`; verificar que falla
  cambiando uno de los dos a mano y que pasa al volverlo.
- [x] 2.3 `tablero/interfaz.js`: la ayuda de «Tiempo por mes y por etapa» y el «margen interno 7 min 30 s» de la vista
  Corridas se arman con `lim.margen_s` / `E.margen_s` (decisión 2); actualizar `pruebas/test_reporte_tablero.py`
  («margen 600 s») y verificar con `grep -n "450\|7 min 30" pipeline_competencia02/tablero/` que no queda ninguno.
- [x] 2.4 Generar el reporte de una carpeta de ensayo local (`python -m pipeline_competencia02.reporte_html`) y
  comprobar a ojo en Operación la línea punteada y los textos en 600 s, y la versión 7 de la política solo en los meses
  corridos después del cambio.

## 3. Documentos

- [x] 3.1 `docs/tiempos.md`: encabezado con el techo de 600 s y la fecha de la decisión (antes, la mitad: 450 s); la
  frase del 31 % con su equivalente contra 600 s; la columna «¿Entra en 450 s?» del 28-nov queda como historia
  (decisión 5); verificar con `grep -n 450 docs/tiempos.md` que cada 450 que queda está fechado.
- [x] 3.2 `docs/reporte.md`: «tiempo por etapa con 900 s y 600 s»; verificar con `grep -n 450 docs/reporte.md`.

## 4. Cierre

- [x] 4.1 `openspec validate techo-de-600-segundos --strict` y la suite completa de pruebas pasan; commit en
  `agustina/techo-de-600-segundos`.
- [x] 4.2 En el PR, decidir si entra a la versión de la clase (`clase-cf01-v5`, `docs/OPERACION.md` § Versión de la
  clase) y anotar la decisión en `docs/OPERACION.md`; si no entra, dejar escrito que el reporte guardado de
  `produccion` sigue con 450 s mientras el tablero en vivo muestra 600 s.

## Workflow follow-up

- Mergear el PR a `main` y comprobar que el workflow del tablero despliega y la franja en vivo dice 600 s.
- Entra a la versión de la clase (decidido el 2-dic): etiquetar `clase-cf01-v5` en el merge y borrar `clase-cf01-v4`,
  local y remota (`docs/OPERACION.md` § Versión de la clase).
- Archivar el cambio (`/opsx:archive`) y limpiar worktree y rama.
