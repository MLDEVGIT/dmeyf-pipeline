# Proposal

## Why

El límite de la consigna es de 15 minutos por mes (900 s, R3 de `docs/CONSIGNA.md`). El techo propio de 600 s (cambio
archivado `techo-de-600-segundos`, 2-dic) es una regla del equipo, no de la cátedra, y hoy le saca 300 s por mes a lo
que más puede mover la ganancia: `reajuste-mensual` (reentrenar con los meses que llegan; el catálogo de la clase se
entrenó con 201903–201906 y va a puntuar 202007–202009) y ensambles o modelos más grandes. Los ocho experimentos de
`docs/MEJORAS.md` (filas 1 a 7) no adoptaron nada, así que el tiempo es el recurso que queda sin usar: un mes tarda
110–137 s en la `n2-highmem-8` (`docs/tiempos.md`). Agustina decidió el 3-dic sacar el techo: el único límite es el de
la consigna.

## What Changes

- El requisito «Límite de tiempo» se reemplaza por «Límite de tiempo de la consigna», con un solo número, los 15
  minutos. Se van los escenarios «Catálogo elegido con margen» y «Corrida que pasa el techo propio».
- **BREAKING** (para quien lea el registro): la corrida deja de emitir el aviso `tiempo_cerca_del_limite`. La regla y
  `umbrales.margen_tiempo_s` salen de `politica_incidentes.json` (versión 8), y `DMEYF_MARGEN_TIEMPO_S` deja de
  existir. Los avisos ya registrados no se tocan (cada uno guarda su criterio).
- El reporte y el tablero dibujan y cuentan solo el límite de 900 s: sin línea punteada, sin «margen interno», sin
  «meses sobre el margen». Un mes es «dentro del límite» o «sobre el límite».
- `scripts/control_de_tiempo.py` falla si el mes tarda más que el límite (`--limite`, 900 por defecto), no que un
  margen.
- Los documentos vigentes dejan de nombrar el techo (`CLAUDE.md`, `docs/CONSIGNA.md`, `docs/tiempos.md`,
  `docs/reporte.md`, `docs/OPERACION.md`), con la fecha de la decisión; las propuestas abiertas que lo citan
  (`reajuste-mensual`, `busqueda-de-hiperparametros`) pasan a citar 900 s. Lo medido contra 450 s o 600 s queda como
  historia.
- Sin efecto en el catálogo de la clase ni en las salidas: `cf01` tarda lo mismo y produce lo mismo.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `corrida-mensual`: el requisito «Límite de tiempo» se reemplaza por «Límite de tiempo de la consigna», sin el techo
  propio ni su aviso; queda el límite de 15 minutos.

## Impact

- **Código**: `pipeline_competencia02/politica_incidentes.json`, `pipeline_competencia02/etapas/publicacion.py`,
  `pipeline_competencia02/reporte_html.py`, `pipeline_competencia02/tablero/` (`pagina.py`, `servidor.py`, `logica.js`,
  `interfaz.js`, y `tablero.css` si queda un estilo sin uso), `scripts/control_de_tiempo.py`.
- **Pruebas**: `pruebas/test_incidentes.py`, `pruebas/test_reporte.py`, `pruebas/test_reporte_tablero.py`.
- **Versión de la clase**: toca código que corre en la clase, sin migraciones. Mergear el PR despliega el tablero en
  vivo; el reporte guardado de `produccion` cambia cuando se etiquete la versión siguiente (`docs/OPERACION.md`
  § Versión de la clase).
- **Riesgo que se acepta**: ya no hay una regla que reserve tiempo para la variabilidad de la VM de la clase. Cada
  cambio que gaste tiempo tiene que medir su mes más largo en la `n2-highmem-8` y decir cuánto le queda contra 900 s.
