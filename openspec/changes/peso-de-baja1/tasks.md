# Tasks

Rama `agustina/peso-de-baja1`, PR a `main` al cerrar. Las corridas pesadas van en una `n2-highmem-8`
(`bash scripts/vm.sh crear`), que se borra al terminar y se anota en `docs/nube.md`. Solo 2019: desarrollo en 201908 y
201909, 201910 bloqueado, nada de 2020. Corre a la vez que `limpieza-de-datos-rotos` (design, decisión 6).

## 1. Protocolo P01 (antes de fabricar)

- [x] 1.1 Escribir `docs/PLAN_PRUEBAS.md` § 27 «P01 — peso de BAJA+1 en el binario (protocolo, escrito antes de
  entrenar)» con lo del design, decisión 4: qué es idéntico al vigente, los brazos 0,3 y 0,5, la reutilización de
  `cf01` con sus tres comprobaciones, el corte de cada brazo, la regla de mejora con sus tres condiciones y el tope de
  transferencia en cifras, la elección entre dos pesos, lo que se informa sin entrar en la regla, las limitaciones y
  el orden con `limpieza-de-datos-rotos`. Verificar: la sección está commiteada antes del primer commit que fabrique un
  brazo

## 2. Fábrica con pesos por clase

- [x] 2.1 Agregar a `entrenamiento/fabrica.py` el peso por clase (design, decisión 1): una función que, con la clase,
  los pesos declarados y el muestreo, devuelve filas y pesos; `entrenar` usa `subset(filas).construct()` y
  `set_weight` después cuando la estrategia declara `pesos_clase` distintos de 1 o muestreo, y el camino actual si no.
  Verificar: pruebas en `pruebas/test_fabrica.py`: el peso que lee `get_field("weight")` tras entrenar es el de la
  clase (y × 1/f en CONTINUA con muestreo); el modelo con BAJA+1 a 0,3 difiere del de peso 1; pesos todos en 1 o sin
  campo no llaman a `subset` y dan el mismo sha256 que antes
- [x] 2.2 Generalizar `derivar` en `pipeline_competencia02/catalogo.py` para declarar `pesos_clase` en el binario (con
  su `score` reescrito y su carpeta) y dejar el multiclase con los archivos de `cf01`; agregar `cf01_p03` y `cf01_p05`
  y llevar `pesos_clase` al manifiesto de la fábrica. Verificar: `python -m pipeline_competencia02.catalogo derivar
  --catalogo cf01_p03` los construye, `catalogo/estrategias_cf01.json` y los de M01 no cambian (diff vacío), y una
  prueba comprueba que el multiclase del brazo tiene los mismos archivos y sha256 que `cf01`
- [x] 2.3 Documentar los pesos por clase en `docs/fabrica.md` (qué declara el catálogo, por qué `subset`, cómo se
  combinan con el muestreo, qué dice el `score`). Verificar: cada función y campo que nombra existe

## 3. Significado del puntaje en la corrida y el reporte

- [x] 3.1 La corrida mensual guarda el `score` de cada estrategia del catálogo en el diagnóstico del mes, y
  `reporte_html.py` lo lee de ahí en vez del diccionario fijo (design, decisión 3). Verificar: prueba con la muestra
  chica: con `cf01` el reporte dice lo mismo que hoy; con un catálogo de prueba con BAJA+1 a 0,3 el diagnóstico y el
  reporte dicen el texto del catálogo; dos meses con catálogos distintos muestran el cambio
- [x] 3.2 Actualizar `docs/reporte.md` (y `docs/OPERACION.md` si nombra el significado de `probabilidad`) para decir
  que el significado sale del catálogo. Verificar: `grep -rn "P(BAJA+1 ∪ BAJA+2)" docs/ pipeline_competencia02/` no
  deja afirmaciones fijas que contradigan un catálogo con pesos

## 4. Brazos en la VM y evaluación

- [x] 4.0 Escribir `evaluacion/regla_mejora.py` (las tres condiciones de la decisión 4, común con
  `limpieza-de-datos-rotos`, idéntico en las dos ramas). Verificar: `pruebas/test_regla_mejora.py` con casos armados
  a mano (cumple, falla cada condición por separado, empate en una semilla) y `cmp` del archivo entre los dos worktrees
- [x] 4.1 Escribir `experimentos/p01_peso_baja1.py` (design, decisión 5): comprobaciones de `cf01`, corte de cada
  brazo, ganancia del ensamble, pareadas, transferencia, AUC, tiempo por semilla, la regla de mejora de cada peso, la
  comparación 0,3 contra 0,5 y la elección. Verificar: corre sobre la muestra chica en las pruebas
  (`pruebas/test_p01.py`) y aplica la regla a un caso armado a mano en que gana uno solo, los dos y ninguno
- [x] 4.2 Escribir `scripts/p01_vm.sh` (cadena desde el crudo, `cf01` del bucket, `derivar` y fábrica de los dos
  brazos con `--subir`, evaluación, resultados al bucket), pushear la rama, crear la VM y correrlo. Verificar: 20
  modelos binarios por brazo en el bucket con su sha256 en el manifiesto y `resultados/p01_peso_baja1.json` con cada
  condición de la regla por peso; VM borrada y anotada en `docs/nube.md`
  - Hecho (2-dic, `dmeyf-vm-p01`, 21:58–22:42 UTC): 20 + 20 binarios en el bucket, sha256 y cortes en
    `catalogo/estrategias_cf01_p0x.json`; las tres comprobaciones de `cf01` pasan; VM borrada y anotada

## 5. Decisión y registro

- [x] 5.1 Escribir `docs/PLAN_PRUEBAS.md` § 28 «Resultados de P01» y la fila de `docs/MEJORAS.md` (se adopte o no).
  Verificar: `python scripts/verificar_p01.py` comprueba que las cifras de la sección y de la fila coinciden con
  `resultados/p01_peso_baja1.json`
  - Hecho: `python scripts/verificar_p01.py`: 69 cifras, 0 faltan
- [x] 5.2 Coordinar con `limpieza-de-datos-rotos` (design, decisión 6): anotar en `docs/MEJORAS.md` § Orden planeado,
  paso 2, el resultado de P01 y, si los dos mejoran, que la limpieza se vuelve a medir sobre el peso adoptado.
  Verificar: la nota existe y cita el § 28
  - Hecho: P01 no mejora, así que L01 no se vuelve a medir sobre P01; nota en el paso 2 y en el paso 4
    (`peso-de-baja3`) del Orden planeado
- [x] 5.3 Si se adopta un peso: actualizar `peso-de-baja3` (su propuesta parte del peso que haya quedado) y decidir
  con el equipo si entra a la versión de la clase (design, decisión 7). Verificar: la decisión y su motivo quedan en
  esta tarea; si no se adoptó ningún peso, la tarea se marca con esa razón
  - No corresponde: **no se adoptó ningún peso** (§ 28), así que no hay nada que llevar a la versión de la clase y
    `cf01` sigue. Igual se anotó en la propuesta de `peso-de-baja3` que sus brazos llevan w1 = 1 y se comparan con
    `cf01`

## Workflow follow-up

- PR de `agustina/peso-de-baja1` a `main` con las pruebas en verde; archivar el cambio después; borrar el worktree y la
  rama (local y remota) tras el merge.
