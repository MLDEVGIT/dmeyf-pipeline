# Proposal

## Why

Los profesores pidieron en vivo aprovechar al máximo los 15 minutos por mes. Hoy un mes tarda 123–137 s en la
`n2-highmem-8` (`docs/tiempos.md` § Ensayo general) y el techo propio es la mitad del límite, 450 s (decisión 9 del
cambio archivado `esqueleto-del-pipeline`). El 2-dic el equipo decidió subir el techo a **600 s**
(`docs/CONSIGNA.md` § Fechas, `CLAUDE.md` § Tiempo): deja unos 460 s para lo que paga en ganancia (reentrenar dentro del
pipeline, modelos más grandes, más estrategias) y conserva 300 s de margen contra los 900 s de la consigna, para la
variabilidad de la VM de la clase. Este cambio solo mueve el techo; en qué se gasta el tiempo es de otros cambios
(`reajuste-mensual`, `busqueda-de-hiperparametros`, `estrategias-del-podio`).

## What Changes

- El techo propio pasa de 450 s a 600 s en el requisito «Límite de tiempo» (escenario «Catálogo elegido con margen»:
  de «la mitad del límite» a 600 s).
- El aviso `tiempo_cerca_del_limite` de la corrida se dispara al pasar 600 s hasta publicar
  (`politica_incidentes.json`, `margen_tiempo_s`, versión 7; `etapas/publicacion.py` deja de tener un valor por
  defecto propio).
- El reporte y el tablero dibujan y cuentan el margen de 600 s (`LIMITE_S` y `MARGEN_S` pasan a `tablero/pagina.py`, que
  importan el reporte y el servidor del tablero; `interfaz.js` sin números escritos). Una prueba ata el margen de la
  política con el del tablero.
- Los documentos que fijan 450 s pasan a 600 s con la fecha de la decisión: `docs/tiempos.md`, `docs/reporte.md`, y la
  regla de selección de catálogos que se use de acá en adelante (los resultados viejos que dicen «entra en 450 s»
  quedan como historia).
- Sin efecto en el catálogo de la clase: `cf01` entra con cualquiera de los dos techos.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `corrida-mensual`: el requisito «Límite de tiempo» fija el techo propio en 600 s en vez de la mitad del límite.

## Impact

- **Código**: `pipeline_competencia02/politica_incidentes.json`, `pipeline_competencia02/etapas/publicacion.py`,
  `pipeline_competencia02/reporte_html.py`,
  `pipeline_competencia02/tablero/` (`pagina.py`, `servidor.py`, `interfaz.js`), `scripts/control_de_tiempo.py`; las pruebas que comprueban el aviso o los límites del reporte.
- **Versión de la clase**: toca código que corre en la clase. No agrega migraciones, así que `produccion` no hay que
  rehacerlo. En su PR se decide si entra a la versión de la clase con una etiqueta `clase-cf01-v5`
  (`docs/OPERACION.md` § Versión de la clase); si no entra, el reporte de la clase sigue mostrando 450 s.
- **Docs**: `docs/tiempos.md`, `docs/reporte.md`.
