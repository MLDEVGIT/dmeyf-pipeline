# Proposal

## Why

La `v7` (`clase-cf01-m25-v7`) quedó en la clase con tres cosas escritas como abiertas en los cambios archivados el
7-dic, y con decisiones de la exploración del 7-dic que todavía no están en `docs/MEJORAS.md`:

- **`graficos-de-calidad`, tarea 3.3:** el costo de tiempo del tablero (la etapa `agregados_y_reporte`, antes y
  después) no se midió como estaba escrito.
- **`todos-los-meses`, tarea 6.6:** los comandos del README no se corrieron sobre la muestra chica, que no tiene los
  modelos de `cf01_m25_t10`. Es la regla «operable por cualquiera de los tres, solo» y lo que pide el requisito
  «Muestra de prueba»; además, `catalogo bajar` lee un bucket privado (sin `allUsers`) y no está escrito quién puede
  leerlo.
- **La serie de Jaccard del ensayo** (reentrenamiento contra sustituta, 202001–202006) tiene tres de seis valores de un
  registro no versionado (§ 48).

Los tres se cierran **sin VM y sin medir nada nuevo**: los datos ya existen. Los registros de cada mes
(`registro/log_<mes>_….txt`) de `produccion` con la `v6` (archivada en `gs://…/archivo/produccion-v6/`) y con la `v7`
dicen la duración de `agregados_y_reporte` (202001: 1,26 s y 1,367 s), y los `reporte.json` de la `v7` traen el
Jaccard con la sustituta de los mismos seis meses del ensayo (202006: 0,708033, igual al § 48).

## What Changes

- **Tiempo del tablero (3.3):** la duración de `agregados_y_reporte` de los seis meses de `produccion` `v6` y `v7`,
  leída de sus registros, en `docs/tiempos.md` con lo que sobra de 900 s. No es un antes y después limpio (cambió
  también el catálogo); es una cota. La tarea 3.3 del cambio archivado se tilda con una nota que remite acá.
- **README sobre la muestra chica (6.6):** los comandos del README, tal cual, sobre la muestra del 5 %: `catalogo
  bajar` del catálogo activo, `preparar_ejecucion` y los meses del ensayo de la muestra con el reentrenamiento
  encendido y con `DMEYF_REAJUSTE_PLAZO_S=0`. Lo que no corra tal cual se corrige en el README (o en el código, si el
  arreglo es chico) y se anota. Antes, quién puede leer el bucket de modelos: si un integrante no puede, se escribe
  cómo se da el acceso (lo decide Agustina; ninguna credencial entra al repo).
- **Jaccard del ensayo:** los seis valores de `produccion` `v7` en `resultados/` (archivo nuevo, con su fuente) y su
  comparación con los del § 48. Si coinciden, los tres del registro no versionado quedan confirmados; si no, la
  diferencia se escribe como hallazgo. **El ensayo no se vuelve a correr.**
- **`docs/MEJORAS.md` § Orden planeado:** las decisiones de la exploración del 7-dic: el paso siguiente es
  `modelos-mas-baratos` (CONTINUA al 10 %, N fijado por el tiempo, regla de «no pierde» escrita antes de medir);
  `cf01_m25_b305` queda postergado, medido encima de ese si se mide; el especialista con segunda etapa (1.º de la
  Primera) y los modelos por profundidad de historia (2.º) se descartan, con sus razones.
- **No entra:** medir nada nuevo, VMs, cambios de catálogo, receta, N o corte, otra versión de la clase ni rehacer
  `produccion`. Un arreglo de código que haga falta para el punto 2 entra solo si es chico y no cambia la salida de un
  mes; si no, se escribe y va a otro cambio.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `ensayo-y-meses-reservados`: el requisito «Muestra de prueba» pasa a pedir que la muestra corra **el catálogo
  activo, con su reentrenamiento y sin él**, con los comandos del README tal cual.

## Impact

- Documentos: `docs/tiempos.md`, `docs/PLAN_PRUEBAS.md` § 48 (nota sobre la serie de Jaccard), `docs/MEJORAS.md`
  § Orden planeado, `README.md` (lo que la corrida sobre la muestra muestre), tareas 3.3 y 6.6 de los cambios
  archivados (nota de cierre).
- Archivos nuevos: un resumen en `resultados/` con los tiempos de `agregados_y_reporte` y el Jaccard de `produccion`
  `v6` y `v7`, y el script que los lee (solo lectura del bucket), con su prueba.
- Código del pipeline: ninguno previsto; solo si el punto 2 encuentra un arreglo chico.
- Nube: lecturas del bucket, sin VM. `produccion` y Cloud SQL no se escriben.
- La versión de la clase no cambia: la `v7` sigue siendo la etiqueta.
