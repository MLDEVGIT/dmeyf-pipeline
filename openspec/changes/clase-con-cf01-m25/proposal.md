# Proposal

## Why

`activar-cf01-m25` dejó `cf01_m25` como catálogo predeterminado de la corrida, pero la clase del 10-dic sigue con
`cf01`: la etiqueta `clase-cf01-v5` (2-dic), `scripts/vm_clase.sh` y el entorno `produccion` (202001–202006 corridos
con `cf01`). El código de `v5` ni siquiera puede correr `cf01_m25` (pide `arboles` por modelo; decisión 8 de
`activar-cf01-m25`). Agustina decidió el 6-dic (tarea 4.3 de ese cambio) llevar `cf01_m25` a la clase con una etiqueta
nueva sobre `main`.

## What Changes

- `scripts/vm_clase.sh` baja y prueba `cf01_m25` en lugar de `cf01`.
- Etiqueta nueva de la clase sobre `main`, después de mergear este cambio: `clase-cf01-m25-v6` (sigue la numeración de
  las versiones de la clase). Trae todo lo mergeado desde `v5` (PRs #29 a #45), no solo el catálogo.
- `produccion` se rehace con el procedimiento de `docs/OPERACION.md` § Versión de la clase, como el 1-dic con `v4`:
  exportarlo (base y carpeta) a `gs://…/archivo/`, vaciarlo (esquema, carpeta del bucket y reporte público) y volver a
  correr 202001–202006 desde la etiqueta con `cf01_m25`, con registro, respaldo y reporte público; después, la
  restauración en una VM contra el Postgres local.
- Documentos: `README.md`, `docs/OPERACION.md`, `docs/MEJORAS.md` (cierra la 4.3 de `activar-cf01-m25`), `CLAUDE.md`,
  `docs/nube.md`.
- **No entra:** la VM de la clase en sí (se arma el 9-dic con `vm_clase.sh`, como estaba previsto); el reajuste
  (`cf01_rj`) en la clase; entrenar o cambiar cortes.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `corrida-mensual`: se agrega qué tiene que pasar cuando cambia el catálogo de producción (respaldo antes de vaciar,
  producción rehecha entera con el catálogo nuevo y comprobada).

## Impact

- Código: `scripts/vm_clase.sh` (dos líneas y sus comentarios).
- Datos en la nube: el esquema `produccion` de Cloud SQL, `gs://agustinarazanov_buckito2026/entornos/produccion/` y
  `gs://dmeyf-reporte-…/produccion/index.html` se vacían y se rehacen; lo anterior queda en `gs://…/archivo/`.
- Cómputo: una VM `n2-highmem-8`, ≈ 1 h (armado, seis meses, restauración).
- Equipo: el tablero muestra `produccion` rehecho; la vuelta a `cf01` es restaurar el archivo y re-etiquetar el commit
  de `v5`.
