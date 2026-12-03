# Tasks

Rama `agustina/limpieza-de-datos-rotos`, PR a `main` al cerrar. Las corridas pesadas van en una `n2-highmem-8`
(`bash scripts/vm.sh crear`), que se borra al terminar y se anota en `docs/nube.md`. Solo 2019: desarrollo en 201908 y
201909, 201910 bloqueado, nada de 2020. Corre a la vez que `peso-de-baja1` (design, decisión 7).

## 1. Protocolo L01 y evidencia de los patrones

- [x] 1.1 Escribir `docs/PLAN_PRUEBAS.md` § 29 «L01 — limpieza de datos rotos (protocolo, escrito antes de mirar las
  series)» con lo del design, decisiones 2 y 4: el criterio de existencia de cada patrón, los pasos en orden, qué es
  idéntico al vigente, la regla de mejora con el tope de transferencia en cifras, lo que se informa sin entrar en la
  regla, las limitaciones y el orden con `peso-de-baja1`. Verificar: la sección está commiteada antes del commit que
  agrega `resultados/l01_series.json`
- [x] 1.2 Escribir `experimentos/l01_series.py` (design, decisión 2): series mensuales 201901–201912 de las columnas
  nombradas, sin leer la clase, y la lista que sale del criterio. Verificar: prueba con una serie armada a mano (salto
  en 3 de 4 cierres entra; en 2 no; cambio de nivel en 201906 entra) y, corrido sobre la historia de 2019,
  `resultados/l01_series.json` con las series, el criterio aplicado por columna y la lista; la lista se copia al § 29
  como evidencia
  - Si ningún patrón pasa el criterio, el cambio se cierra acá: fila en `docs/MEJORAS.md` «no medido: el patrón no
    aparece en nuestros datos» y las tareas 2 a 5 se marcan con esa razón

## 2. Tratamientos declarados en el catálogo

- [x] 2.1 Agregar `features.sql_limpieza(src, limpieza)` (design, decisión 1) y llamarla después de `sql_tratada` en
  `etapas/features.py` y en `fabrica.vista_features`, con la `limpieza` del catálogo. Verificar: pruebas en
  `pruebas/test_limpieza.py` con datos armados: el cierre toma el valor del mes calendario anterior, queda NULL sin
  ese mes, no toca meses que no son cierre, usa el valor ya tratado si el anterior estaba roto; la definición pone NULL
  antes del mes de cambio; sin `limpieza` el SQL es `SELECT * FROM src`
- [x] 2.2 Comprobar fábrica = corrida en un mes de cierre: con la muestra chica y un catálogo de prueba con
  `limpieza`, las variables de un mes de cierre calculadas por los dos caminos son iguales valor por valor, y el lag1
  del mes siguiente usa el valor tratado. Verificar: prueba en `pruebas/test_limpieza.py`; con el catálogo de la clase
  los sha256 de un modelo de `cf01` reentrenado en la muestra no cambian
- [x] 2.3 Generalizar `derivar` en `pipeline_competencia02/catalogo.py` para declarar `limpieza` (con la lista de
  `resultados/l01_series.json`) y su carpeta; agregar `cf01_lt`, `cf01_ltd` y `cf01_ld`; llevar `limpieza` al
  manifiesto de la fábrica y a `cf01_cortes.datos`. Verificar: `python -m pipeline_competencia02.catalogo derivar
  --catalogo cf01_lt` lo construye y `catalogo/estrategias_cf01.json` no cambia (diff vacío)
- [x] 2.4 Guardar la evidencia del salto en cada cierre procesado (spec, «Evidencia del salto en cada cierre»): media
  cruda, tratada y del mes anterior por columna de la lista, en la evidencia de calidad del mes, y mostrarla en el
  reporte. Verificar: prueba con la muestra chica en un mes de cierre; el reporte la muestra
- [x] 2.5 Documentar los dos tratamientos en `docs/calidad.md` (qué declara el catálogo, el orden de los tratamientos,
  la lista con su evidencia, por qué por calendario). Verificar: cada función y campo que nombra existe

## 3. Brazos en la VM y evaluación

- [x] 3.1 Escribir `evaluacion/regla_mejora.py` idéntico al de `peso-de-baja1` (si ya existe allá, copiarlo; si no,
  escribirlo en las dos ramas, tarea 4.0 de `peso-de-baja1`). Verificar: `cmp` entre los dos worktrees y
  `pruebas/test_regla_mejora.py` en verde
- [x] 3.2 Escribir `experimentos/l01_limpieza.py` (design, decisión 5): comprobaciones de `cf01`, corte de cada brazo
  por estrategia, ganancia del ensamble, pareadas, transferencia, AUC, tamaño del salto en 201909, la regla sobre el
  binario y el paso 2 contra la referencia que dejó el paso 1. Verificar: corre sobre la muestra chica en las pruebas
  (`pruebas/test_l01.py`) y elige la referencia del paso 2 bien en los dos casos (cierre adoptado o no)
- [x] 3.3 Escribir `scripts/l01_vm.sh` (design, decisión 6), pushear la rama, crear la VM y correrlo. Verificar: 40
  modelos por brazo en el bucket con su sha256 en el manifiesto y `resultados/l01_limpieza.json` con la regla aplicada
  en cada paso; VM borrada y anotada en `docs/nube.md`
  - Hecho (2/3-dic, `dmeyf-vm-l01`, 22:09–00:39 UTC): `cf01_lt` (paso 1) y `cf01_ld` (paso 2, porque el cierre no
    mejoró), 40 modelos cada uno en el bucket con sha256 y cortes en su catálogo; `cf01_ltd` no se fabricó; VM
    borrada y anotada

## 4. Decisión y registro

- [x] 4.1 Escribir `docs/PLAN_PRUEBAS.md` § 30 «Resultados de L01» y una fila de `docs/MEJORAS.md` por patrón medido
  (se adopte o no). Verificar: `python scripts/verificar_l01.py` comprueba que las cifras coinciden con
  `resultados/l01_series.json` y `resultados/l01_limpieza.json`
  - Hecho: ninguno de los dos patrones mejora (filas 3 y 4); `python scripts/verificar_l01.py`: 159 cifras, 0 faltan

## 5. Nueva medición sobre `peso-de-baja1` (solo si los dos mejoran)

- [x] 5.1 Si `peso-de-baja1` adoptó un peso y algún patrón de limpieza mejoró: después del merge de `peso-de-baja1`
  (`but pull` en esta rama), derivar `cf01_p0x_l` (el binario con el peso adoptado y la limpieza adoptada), fabricarlo
  en la VM y medirlo contra `cf01_p0x` con la misma regla (design, decisión 7). Verificar: el resultado está en
  `resultados/l01_sobre_p01.json`, en el § 30 y en la fila de `docs/MEJORAS.md` (sumable o no). Si no corresponde
  (uno de los dos no mejoró), la tarea se marca con esa razón
  - No corresponde: no mejoró ninguno de los dos (P01, § 28; L01, § 30), así que no hay nada que volver a medir
- [x] 5.2 Anotar en `docs/MEJORAS.md` § Orden planeado, paso 2, el resultado final de los dos cambios en orden.
  Verificar: la nota cita los § 28 y § 30
  - Hecho: nota de L01 en el paso 2 (cita § 28 y § 30) y en el paso 3 (`imputacion-de-faltantes` se mide sobre
    `cf01`, sin limpieza). La nota de P01 en el paso 2 está en la rama de `peso-de-baja1`
- [x] 5.3 Si se adopta algún patrón: decidir con el equipo si entra a la versión de la clase (design, decisión 8).
  Verificar: la decisión y su motivo quedan en esta tarea
  - No corresponde: no se adoptó ningún patrón (§ 30); `cf01` sigue siendo la versión de la clase

## Workflow follow-up

- PR de `agustina/limpieza-de-datos-rotos` a `main` con las pruebas en verde, después del de `peso-de-baja1` si hubo
  nueva medición; archivar el cambio después; borrar el worktree y la rama (local y remota) tras el merge.
