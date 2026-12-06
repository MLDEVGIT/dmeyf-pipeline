# Tasks

## 1. Código y documentos (rama y PR)

- [ ] 1.1 `scripts/vm_clase.sh` con `cf01_m25` en los pasos 2 y 5 y en sus comentarios, y el ejemplo de uso con
  `clase-cf01-m25-v6`. Verificar: `bash -n scripts/vm_clase.sh` y una prueba que comprueba que el script no nombra
  `cf01` salvo como `cf01_m25`
- [ ] 1.2 `README.md` (§ 3, VM de la clase), `docs/OPERACION.md` (§ Versión de la clase: la `v6`, por qué, cómo se
  rehízo `produccion` y cómo volver a `cf01`), `docs/MEJORAS.md` (cierra la 4.3 de `activar-cf01-m25`) y el mapa de
  `CLAUDE.md`. Verificar: la suite pasa; `openspec validate clase-con-cf01-m25 --strict` pasa
- [ ] 1.3 PR a `main`, CI en verde y merge

## 2. Etiqueta

- [ ] 2.1 Etiquetar `main` después del merge como `clase-cf01-m25-v6` (con `gh`, sin escribir en `main`) y borrar
  `clase-cf01-v5` (local y remota). Verificar: `git ls-remote --tags origin 'clase-*'` muestra solo la `v6`, en el
  commit del merge

## 3. `produccion` rehecho

- [ ] 3.1 Exportar `produccion`: `registro exportar --entorno produccion --destino ~/datos/archivo/produccion-v5-<fecha>/`
  y copiar `gs://…/entornos/produccion/` y el reporte público a `gs://…/archivo/produccion-v5/`. Verificar: el archivo
  existe, la exportación tiene los seis meses y la copia tiene las seis salidas
- [ ] 3.2 Solo después de 3.1: vaciar el esquema (`DROP SCHEMA produccion CASCADE` como `operador`, `acceso entorno
  produccion`, `registro migrar`), `gs://…/entornos/produccion/` y `gs://dmeyf-reporte-…/produccion/index.html`.
  Verificar: `registro estado --entorno produccion` sin meses; el bucket sin la carpeta
- [ ] 3.3 En una VM nueva clonada en `clase-cf01-m25-v6`, árbol limpio: `catalogo bajar` y `correr_meses --nueva
  produccion --desde 202001 --hasta 202006 --catalogo cf01_m25 --registro produccion --respaldo gs://… --reporte-publico
  gs://…`. Verificar: los seis meses completados con código 0, todas las verificaciones en verdadero, ningún mes sobre
  900 s; el tablero muestra `produccion` con seis meses; sin mirar ganancias para comparar (decisión 6)
- [ ] 3.4 En la misma VM, restaurar a una carpeta nueva contra el Postgres local (`DMEYF_PG_URL`, Cloud SQL no se
  escribe). Verificar: «carpeta y base coinciden» y los seis meses completados
- [ ] 3.5 Borrar la VM y anotarla en `docs/nube.md`; lo hecho en 3.1–3.4, con fechas y commits, en `docs/OPERACION.md`
  (rama y PR aparte). Verificar: `bash scripts/vm.sh lista` vacío

## 4. Cierre

- [ ] 4.1 Archivo del cambio y limpieza de la rama y del worktree
