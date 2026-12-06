# Design

## Context

Ver `proposal.md` para el porqué. Estado al 6-dic:

- Etiqueta `clase-cf01-v5` en `bdd3c0c` del 2-dic (`main` después del PR #28). `registro_corrida.version_congelada`:
  `produccion` corre solo desde un commit con etiqueta (cualquiera) y sin cambios sin commitear.
- `produccion` (Cloud SQL y `gs://agustinarazanov_buckito2026/entornos/produccion/`): 202001–202006 con
  `estrategias_cf01.json`, preparado el 2-dic, armado con `v4` y migrado a 0005.
- Migraciones: 0001–0005 en `v5` y en `main`; ninguna nueva. El esquema no necesita migrar, pero el entorno sí se
  rehace: una carpeta no cambia de catálogo y un mes completado no se reprocesa.
- `scripts/vm_clase.sh` nombra `cf01` en el paso 2 (`catalogo bajar --catalogo cf01`) y en el 5 (prepara la prueba con
  `modelos/estrategias_cf01.json`). Elige la etiqueta `clase-*` más reciente si no se le pasa una.
- Precedente: el 1-dic se rehízo `produccion` con `v4` (tarea 10.4 de `esqueleto-del-pipeline`): exportado a
  `~/datos/archivo/produccion-v3-2026-12-01/` y `gs://…/archivo/produccion-v3/`, esquema vaciado como `operador`,
  `acceso entorno`, `registro migrar`, seis meses en una VM desde la etiqueta y restauración contra el Postgres local.

## Goals / Non-Goals

**Goals:**
- La clase corre `cf01_m25` desde una etiqueta que lo puede correr, con `produccion` rehecho y comprobado.
- La vuelta a `cf01` queda posible y escrita.

**Non-Goals:**
- Armar la VM de la clase (9-dic, `vm_clase.sh`, sin cambios de procedimiento).
- Reajuste en la clase, cortes, entrenamiento.

## Decisions

1. **Etiqueta sobre `main`, no `v5` más el arreglo.** Lo decidió Agustina (6-dic). `main` es lo que corrió el ensayo de
   `activar-cf01-m25` y tiene las 679 pruebas en verde; trae además todo lo mergeado desde `v5` (reajuste, n
   estrategias, sin techo propio, bloques de variables, pesos por clase), que solo actúa si el catálogo lo pide y
   `cf01_m25` no lo pide. Alternativa descartada: una rama desde `v5` con solo el arreglo de los árboles, menos código
   nuevo pero una combinación que no corrió nunca.
2. **Nombre `clase-cf01-m25-v6`.** Mantiene el patrón `clase-<catálogo>-v<n>` y sigue la cuenta de versiones de la
   clase (v1 a v5).
3. **`v5` se borra al etiquetar la `v6`**, como dice `docs/OPERACION.md` (`produccion` acepta cualquier etiqueta, y
   `v5` no puede correr una carpeta con `cf01_m25`). El commit sigue en la historia: volver es re-etiquetarlo y
   restaurar el archivo. Confirmado por Agustina el 6-dic.
4. **`vm_clase.sh` nombra `cf01_m25`** en vez de leer el catálogo de `produccion`: sigue siendo un script que se lee de
   arriba abajo, y la etiqueta y el catálogo de la clase cambian juntos.
5. **Rehacer con el procedimiento existente, en este orden y sin saltear pasos:** (a) exportar el registro
   (`registro exportar --entorno produccion`) y copiar la carpeta del bucket a `gs://…/archivo/produccion-v5/`;
   comprobar que el archivo existe y se lee; (b) recién entonces vaciar: esquema (`DROP SCHEMA produccion CASCADE`
   como `operador`, `acceso entorno produccion`, `registro migrar`), carpeta del bucket y reporte público; (c) en una
   VM nueva clonada en la etiqueta, árbol limpio: `catalogo bajar`, `correr_meses --nueva produccion --desde 202001
   --hasta 202006 --catalogo cf01_m25 --registro produccion --respaldo gs://… --reporte-publico gs://…`; (d) en la
   misma VM, restaurar a una carpeta nueva contra el Postgres local (Cloud SQL no se escribe) y comprobar «carpeta y
   base coinciden». Los pasos (a) y (b) los corre Agustina o el agente desde la notebook (necesitan la cuenta de la
   administradora).
6. **Sin comparar ganancias.** El tablero va a mostrar la ganancia realizada de `produccion` rehecho; no se usa para
   evaluar `cf01_m25` contra `cf01` (2020 no se usa para elegir). Solo se mira que los seis meses estén completos y
   que las verificaciones pasen.

## Risks / Trade-offs

- [Vaciar `produccion` borra datos compartidos] → se exporta y se comprueba el archivo antes (decisión 5a).
- [La `v6` trae mucho código nuevo respecto de la `v5`] → el ensayo y las pruebas lo cubren; la prueba de la VM de la
  clase el 9-dic lo vuelve a correr sin GitHub ni PyPI.
- [Quedan 4 días para la clase] → el rehecho tarda ≈ 1 h; si algo falla, la vuelta a `cf01` es restaurar el archivo y
  re-etiquetar `v5`.
- [Martín y José usan `produccion` desde el tablero] → se les avisa que se rehace (Agustina; el agente no escribe en
  Zulip).
