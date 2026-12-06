# Design

## Context

Ver `proposal.md` para el porqué. Estado actual:

- `pipeline_competencia02/catalogo.py`: `ACTIVO = "cf01"`; lo leen `preparar_ejecucion`, `correr_meses` y el propio
  `catalogo` como valor por defecto de `--catalogo`. Una carpeta ya preparada guarda su copia del catálogo.
- `catalogo/estrategias_cf01_m25.json`: dos estrategias (`binario_cf01_m25_20s`, recomendada, corte 2,325 % de los
  clientes; `multiclase_p1_cf01_m25_20s`, alternativa, corte 3,525 %), 20 modelos cada una, cortes derivados en el
  § 25 de `docs/PLAN_PRUEBAS.md` con el procedimiento de los § 13–14. Su texto de estado dice «BRAZO DE M01, no
  activo». R02 comprobó que sus modelos publicados son los del manifiesto.
- La regla de pliegues midió solo el **binario** (la recomendada). El multiclase de `cf01_m25` no se midió con ella.
- `scripts/reajuste_vm.sh` ya hace, para `cf01_rj`, lo que acá hace falta para `cf01_m25`: bajar los modelos,
  `control_de_tiempo.py` en 202001 y 202006 y el ensayo de seis meses en carpetas nuevas sin base de registro.

## Goals / Non-Goals

**Goals:**
- Que la corrida use por defecto `cf01_m25`, con el tiempo y el ensayo medidos y escritos antes de activar.
- Que volver atrás sea una línea.

**Non-Goals:**
- Entrenar, cambiar cortes o tocar los modelos.
- Comparar `cf01` y `cf01_m25` en 2020.
- Reajuste con la receta de M25, hiperparámetros, etiqueta de la clase.

## Decisions

1. **Se usa `cf01_m25` tal como está, no un catálogo nuevo con otro nombre.** Los modelos son los que midieron R01 y
   R02 (mismas 20 semillas del catálogo) y ya están publicados con sha256. Alternativa descartada: refabricar como
   `cf02`; no agrega nada medido y obliga a volver a comprobar que es el mismo modelo.
2. **El manifiesto JSON no se reescribe si algo fija su sha256.** Antes de tocar el texto de estado se busca quién
   referencia el sha del manifiesto de `cf01_m25` (catálogos derivados, resultados, pruebas). Si alguien lo fija, el
   estado nuevo va solo en `catalogo.py` y en los documentos, y el manifiesto conserva su texto histórico con una
   nota en `docs/fabrica.md`. Si nadie lo fija, se regenera con el estado nuevo y se comprueba que los sha de los
   modelos no cambian.
3. **Los cortes quedan como están** (2,325 % y 3,525 %). Se derivaron con 2019 por el procedimiento vigente; volver a
   derivarlos es otro cambio (la «medición del corte declarada de antemano» anotada como posible seguimiento).
4. **Medir antes de activar, en una sola VM y en este orden:** modelos bajados y verificados → control de tiempo en
   202001 y 202006 con `--limite 900` → se escribe el tiempo → ensayo 202001–202006. Un script nuevo,
   `scripts/activar_vm.sh`, con las acciones `tiempo` y `ensayo`, copiado de la parte correspondiente de
   `reajuste_vm.sh` con el catálogo como única diferencia. Alternativa descartada: parametrizar `reajuste_vm.sh`; ese
   script documenta una medición ya hecha y conviene no moverlo.
5. **El ensayo comprueba, no compara.** Mira que los seis meses terminen, que pasen las verificaciones de la salida y
   cuánto tardan. No calcula la ganancia de `cf01_m25` contra la de `cf01` en 2020: eso sería elegir con 2020. Se
   anota solo la cantidad de envíos por mes, que sale del corte y no de la clase.
6. **La activación es el último paso de código** y es una línea (`ACTIVO`), más los textos de estado y las pruebas que
   suponen `cf01`. Va en un commit aparte para que revertirla sea revertir ese commit.
7. **`cf01_rj` no cambia.** Sigue siendo `cf01` más el reajuste, pedido por nombre. Un reajuste sobre M25 no se midió.

8. **Los árboles de cada modelo se derivan de las rondas cuando el manifiesto no los dice** (agregada el 5-dic,
   después del primer control de tiempo). El control de 202001 y 202006 en la VM falló antes de medir nada: la
   inferencia verificaba `b.num_trees() == m["arboles"]` y ningún catálogo de la fábrica (`cf01_m25`, ni los demás
   brazos) escribe `arboles` por modelo; solo los de `construir` (`cf01`, `ce02`, `tc01`) y el reajuste. Ningún brazo
   había pasado nunca por la corrida mensual: R01 y R02 los puntúan con el código de evaluación. Arreglo, decidido por
   Agustina: `catalogo.arboles_esperados(e, m)` devuelve `arboles` si está y si no `rondas × (num_class o 1)` de la
   estrategia (la fábrica entrena un número fijo de rondas, sin parada temprana; en `cf01` la cuenta da exactamente
   los 300 y 900 registrados). La verificación no se afloja: sigue comparando contra un número fijado antes de
   correr. Para que no vuelva a pasar, `catalogo.validar` (que `preparar_ejecucion` corre antes de copiar nada)
   rechaza un modelo que no permite saber cuántos árboles tiene, y las pruebas recorren todos los catálogos
   versionados con modelos publicados y corren de punta a punta un catálogo sintético con el formato de la fábrica.
   Alternativa descartada: escribir `arboles` en el manifiesto de `cf01_m25`, que cambia el sha256 que fijan R02 y
   los pliegues (decisión 2).

9. **`catalogo bajar` trae solo lo que el catálogo usa** (agregada el 6-dic, al verificar la tarea 4.1 sobre la
   muestra chica). Hacía `gcloud storage rsync` de la carpeta publicada entera, que trae además los modelos de otros
   catálogos que había en la máquina que la subió: la de `cf01_m25` pesa 856 MB y su catálogo usa 163 MB (la de `cf01`,
   450 MB). En la Mac la bajada quedó horas reintentando errores de red con los modelos ajenos. Ahora baja los `.json`
   del primer nivel (los scripts de la VM preparan con `<modelos>/estrategias_<nombre>.json`) y, con rsync, solo las
   carpetas de los modelos del manifiesto: 23 s y 170 MB para `cf01_m25`, los 40 verificados. Es lo que tienen que
   correr Martín y José para usar el predeterminado nuevo.

### Relevamiento de la tarea 1.1 (5-dic)

**Quién fija el sha256 del manifiesto de `cf01_m25`** (`cc6793fa…3c32`): los cuatro catálogos de R02 que derivan de
él, `catalogo/estrategias_cf01_m25_s2.json`, `_p05.json`, `_b305.json` y `_p05_b305.json` (campo `deriva_de.sha256`).
`copiar_de_pliegue` compara además el sha del manifiesto con el que dejó cada pliegue en `meses_de_train.json`
(`gs://…/pliegues/<d>/cf01_m25/` y `gs://…/r02/pliegues/`). **Decisión 2 resuelta: el manifiesto no se reescribe.**
Conserva su texto «BRAZO DE M01, no activo»; el estado nuevo va en `CATALOGOS["cf01_m25"]["estado"]` de
`catalogo.py` (que solo se escribe en un manifiesto al derivar, y `cf01_m25` no se vuelve a derivar) y en los
documentos, con una nota en `docs/fabrica.md`. La huella que registra cada corrida (`huella_catalogo`) es la de la
copia en la carpeta, igual al manifiesto: no cambia.

**Qué supone `cf01` como predeterminado:**
- Código: `catalogo.ACTIVO`, que leen `catalogo.archivo()` sin nombre, los `--catalogo` por defecto de
  `catalogo bajar|verificar|construir`, `preparar_ejecucion` (función y argumento) y `correr_meses --catalogo`.
- Pruebas: `pruebas/test_catalogo.py::test_el_activo_es_el_congelado_cf01` (`ACTIVO == "cf01"`); la verificación de
  `cf01` que hace sigue valiendo y se separa de la del activo. `pruebas/test_target.py` solo pide que el activo exista.
- Scripts: ninguno usa el valor por defecto. Todos nombran el catálogo (`humo.sh`, `ensayo_plan_b.sh`,
  `control_de_tiempo.py`, `matriz_de_fallas.py`, `medir_tiempos_catalogos.py` con `tc01 ce02 ce02_b20m10`) salvo
  `probar_reintentos.py`, que sin `--catalogo` usa el activo y así queda.
- **La clase no cambia con `ACTIVO`.** `scripts/vm_clase.sh` baja y prueba `cf01` por nombre, la etiqueta vigente es
  `clase-cf01-v5` y la carpeta `produccion` del bucket se preparó con `cf01`, que conserva (requisito «sin efecto
  hacia atrás»). Que la clase use `cf01_m25` necesita una carpeta `produccion` nueva, `vm_clase.sh` con `cf01_m25` y
  una etiqueta nueva: es la decisión de equipo de la tarea 4.3, no este cambio.
- Documentos: `README.md` (§ 1 «Catálogo predeterminado», § 4, Windows «--catalogo cf01 es el predeterminado»),
  `docs/INTEGRACION.md`, `docs/fabrica.md`, `CLAUDE.md`.
- Resultados: los `resultados/*.json` que nombran `cf01_m25` (M01, R01, R02) son mediciones cerradas; no se tocan.

## Risks / Trade-offs

- [El multiclase de `cf01_m25` no pasó por la regla de pliegues y su corte (3,525 %) es bastante más alto que el de
  `cf01` (2,575 %)] → es la alternativa, no la recomendada: no decide la salida. Se deja escrito en `docs/MEJORAS.md`
  como no medido; si el equipo quiere medirlo, es otro cambio.
- [La ventaja se midió en 2019 y puede no repetirse en 2020–2021] → es el límite de toda la medición, ya escrito en
  el § 39; el pool contra pool (+36,34 M) descuenta la suerte de las 20 semillas, no la de los meses.
- [Pruebas o scripts que suponen `cf01` por defecto] → se buscan antes de activar; la suite tiene que pasar entera
  con `ACTIVO` nuevo.
- [Un integrante prepara una carpeta nueva sin haber bajado los modelos de `cf01_m25`] → `preparar_ejecucion` ya
  verifica los modelos contra el manifiesto y falla con un mensaje; el README dice el comando para bajarlos.
- [El tiempo] → se espera igual al de `cf01` (misma cantidad de modelos y de rondas; el muestreo solo existe al
  entrenar), pero se mide igual.

## Migration Plan

1. Medir tiempo y ensayo con `--catalogo cf01_m25` (no cambia nada para nadie).
2. Activar en un commit aparte, con la suite en verde.
3. Volver atrás: revertir ese commit. Las carpetas preparadas con `cf01_m25` siguen funcionando.

## Open Questions

- La etiqueta de versión de la clase: si se crea una nueva al activar o al cerrar el resto de los cambios. No cambia
  este cambio; se decide con el equipo.
