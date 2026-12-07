# Tasks

## 1. Código y documentos (rama y PR)

- [x] 1.1 `scripts/vm_clase.sh` con `cf01_m25` en los pasos 2 y 5 y en sus comentarios, y el ejemplo de uso con
  `clase-cf01-m25-v6`. Verificar: `bash -n scripts/vm_clase.sh` y una prueba que comprueba que el script no nombra
  `cf01` salvo como `cf01_m25`
- [x] 1.2 `README.md` (§ 3, VM de la clase), `docs/OPERACION.md` (§ Versión de la clase: la `v6`, por qué, cómo se
  rehízo `produccion` y cómo volver a `cf01`), `docs/MEJORAS.md` (cierra la 4.3 de `activar-cf01-m25`) y el mapa de
  `CLAUDE.md`. Verificar: la suite pasa; `openspec validate clase-con-cf01-m25 --strict` pasa
- [x] 1.3 PR a `main`, CI en verde y merge
  - Hecho (6-dic): PR #47, CI en verde, mergeado en `2c1689d`.

## 2. Etiqueta

- [x] 2.1 Etiquetar `main` después del merge como `clase-cf01-m25-v6` (con `gh`, sin escribir en `main`) y borrar
  `clase-cf01-v5` (local y remota). Verificar: `git ls-remote --tags origin 'clase-*'` muestra solo la `v6`, en el
  commit del merge
  - Hecho (6-dic): `clase-cf01-m25-v6` anotada sobre `2c1689d` con `gh api` (sin firma); `clase-cf01-v5` borrada en
    GitHub y en la notebook; `git ls-remote --tags origin 'clase-*'` muestra solo la `v6`.

## 3. `produccion` rehecho

- [x] 3.1 Exportar `produccion`: `registro exportar --entorno produccion --destino ~/datos/archivo/produccion-v5-<fecha>/`
  y copiar `gs://…/entornos/produccion/` y el reporte público a `gs://…/archivo/produccion-v5/`. Verificar: el archivo
  existe, la exportación tiene los seis meses y la copia tiene las seis salidas
  - Hecho (6-dic): `~/datos/archivo/produccion-v5-2026-12-06/` (seis meses completados y publicados) y
    `gs://…/archivo/produccion-v5/` (132 objetos iguales en nombre y tamaño al original, seis salidas; reporte en
    `reporte_publico/`). Detalle en `docs/OPERACION.md` § Rehecho de `produccion` con la `v6`.
- [x] 3.2 Solo después de 3.1: vaciar el esquema (`DROP SCHEMA produccion CASCADE` como `operador`, `acceso entorno
  produccion`, `registro migrar`), `gs://…/entornos/produccion/` y `gs://dmeyf-reporte-…/produccion/index.html`.
  Verificar: `registro estado --entorno produccion` sin meses; el bucket sin la carpeta
  - Hecho (6-dic): esquema vaciado y migrado (0001–0005), `registro estado` sin meses, carpeta y reporte borrados.
- [x] 3.3 En una VM nueva clonada en `clase-cf01-m25-v6`, árbol limpio: `catalogo bajar` y `correr_meses --nueva
  produccion --desde 202001 --hasta 202006 --catalogo cf01_m25 --registro produccion --respaldo gs://… --reporte-publico
  gs://…`. Verificar: los seis meses completados con código 0, todas las verificaciones en verdadero, ningún mes sobre
  900 s; el tablero muestra `produccion` con seis meses; sin mirar ganancias para comparar (decisión 6)
  - Hecho (7-dic, `dmeyf-produccion-v6`): seis meses `OK`, código 0, sin checks fallidos, 128–140 s de 900; desde
    `2c1689d` sin cambios y con la huella de `cf01_m25`; el tablero muestra los seis meses.
- [x] 3.4 En la misma VM, restaurar a una carpeta nueva contra el Postgres local (`DMEYF_PG_URL`, Cloud SQL no se
  escribe). Verificar: «carpeta y base coinciden» y los seis meses completados
  - Hecho (7-dic): «carpeta y base coinciden», seis meses completados, salidas iguales en sha256; Cloud SQL sin cambios.
- [x] 3.5 Borrar la VM y anotarla en `docs/nube.md`; lo hecho en 3.1–3.4, con fechas y commits, en `docs/OPERACION.md`
  (rama y PR aparte). Verificar: `bash scripts/vm.sh lista` vacío
  - Hecho (7-dic): VM borrada (00:00–00:27 UTC), fila en `docs/nube.md` y § Rehecho en `docs/OPERACION.md`.

## 4. Cierre

- [x] 4.1 Archivo del cambio y limpieza de la rama y del worktree
  - Hecho (7-dic): archivado con su requisito agregado a `openspec/specs/corrida-mensual`; ramas
    `agustina/clase-con-cf01-m25` y `agustina/rehecho-produccion-v6` y el worktree borrados después del merge.
