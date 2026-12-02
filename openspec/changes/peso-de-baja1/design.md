# Design

## Context

La motivación está en `proposal.md` (§ Why). Lo que condiciona el cómo:

- `entrenamiento/fabrica.py` arma **un `Dataset` binado por objetivo** y lo comparte entre las semillas. El muestreo
  de CONTINUA (`muestreo-de-continua`, archivado) ya entrena sobre `Dataset.subset(filas)` con pesos, y aprendió que en
  LightGBM 4.7 el peso tiene que ponerse **después** de `construct()` del subset, o se descarta (PLAN_PRUEBAS § 26).
- El catálogo de la clase es `cf01` (20 + 20 semillas, tratamiento «último valor», cortes 2,40 % y 2,575 % por MVE),
  congelado; su fila 0 de `docs/MEJORAS.md` es la referencia. `cf01_m25` quedó como candidato no adoptado a la clase
  (tarea 5.3 de M01) y el control de fidelidad no fue fiel: **los brazos de este experimento se entrenan con el train
  completo (f = 1) y se comparan con `cf01`** (`docs/MEJORAS.md` § Orden planeado, paso 1). Con f = 1 el peso de
  BAJA+1 es el peso absoluto (CONTINUA y BAJA+2 en 1).
- `experimentos/m01_muestreo.py` ya tiene lo que hace falta para evaluar un brazo contra `cf01`: las tres
  comprobaciones para reutilizar `cf01`, el corte con el procedimiento de `cf01_cortes` (minimax, τ, MVE), la ganancia
  del ensamble en su corte, la transferencia (`evaluacion/comparacion.evaluar_brazo`) y la diferencia pareada por
  semilla.
- El significado del puntaje está escrito a mano en el catálogo (`score` de cada estrategia) y, repetido, en
  `pipeline_competencia02/reporte_html.py` (diccionario fijo con «P(BAJA+1 ∪ BAJA+2)» y «P(BAJA+2)»).
- `limpieza-de-datos-rotos` mide a la vez contra la misma referencia (ver decisión 6).

## Goals / Non-Goals

**Goals:**
- Que la fábrica entrene una estrategia con pesos por clase declarados en el catálogo, sin cambiar nada para los
  catálogos que no los declaran (los sha256 de `cf01` siguen iguales).
- Medir el binario con BAJA+1 a 0,3 y 0,5 contra el binario de `cf01` con un protocolo escrito antes de entrenar.
- Que el significado del puntaje llegue del catálogo a la corrida y al reporte.

**Non-Goals:**
- Pesos en el multiclase (E02 ya lo midió y no se adoptó) y BAJA+3 (`peso-de-baja3`).
- Cambiar el rol del multiclase (alternativa) por un segundo binario: decisión aparte (`proposal.md`).
- Ajustar `min_sum_hessian_in_leaf` u otros hiperparámetros para el peso (`busqueda-de-hiperparametros`).
- Rehacer la versión de la clase: si se adopta, lo decide el equipo (decisión 7).

## Decisions

### 1. El peso va en un subconjunto de todas las filas, no en el `Dataset` compartido

Con pesos por clase, el modelo entrena sobre `Dataset.subset(filas).construct()` del `Dataset` completo, con
`set_weight` después de `construct()`, igual que el muestreo. Sin muestreo, `filas` son todas. Así el `Dataset`
compartido entre semillas y estrategias no se modifica (poner el peso en él cambiaría también el multiclase y los
modelos de otros catálogos que se fabrican en la misma corrida) y el binado es exactamente el del vigente. Alternativa
descartada: un `Dataset` nuevo con `weight=`; rebinaría (otra variable sin controlar) y costaría el binado por
modelo. Peso final de cada fila = peso de su clase × (1/f si es una CONTINUA conservada por el muestreo). Sin
`pesos_clase`, o con todos en 1, el camino es el de hoy.

### 2. El catálogo declara los pesos y el significado del puntaje

Cada estrategia puede llevar `"pesos_clase": {"CONTINUA": 1, "BAJA+1": w, "BAJA+2": 1}`. El campo `score` de la
estrategia se reescribe al derivar el brazo: «puntaje del objetivo binario con BAJA+1 a peso w, CONTINUA y BAJA+2 a
peso 1; ordena clientes, no es P(BAJA+1 ∪ BAJA+2)». Los brazos son catálogos nuevos derivados de `cf01`
(`cf01_p03`, `cf01_p05`) con `pipeline_competencia02.catalogo derivar`, generalizado para declarar pesos además de
muestreo: **solo el binario** lleva el campo y su propia carpeta de modelos; el multiclase queda con los mismos
archivos y sha256 de `cf01` (la fábrica los reanuda y no los reentrena). El manifiesto de la fábrica suma
`pesos_clase` por estrategia.

### 3. El significado del puntaje sale del catálogo

La corrida mensual guarda el `score` de cada estrategia del catálogo en el diagnóstico del mes (que ya guarda el
catálogo y los cortes), y el reporte lo lee de ahí en vez del diccionario fijo de `reporte_html.py`. Con `cf01` el
texto es el mismo de hoy. El cálculo de la corrida no cambia: los pesos solo existen al entrenar.

### 4. Protocolo P01, escrito antes de entrenar

Va a `docs/PLAN_PRUEBAS.md` § 27 (P01) y se commitea antes de fabricar un brazo. Idéntico al vigente: 760 variables,
tratamiento «último valor», target versión 2, train 201903–201906 completo (f = 1), hiperparámetros, 300 rondas,
binado, las 20 semillas 20261124–20261143 del binario. Desarrollo en 201908 y 201909; 201910 bloqueado; nada de 2020.

- **Brazos:** binario con BAJA+1 a **0,3** (`cf01_p03`) y a **0,5** (`cf01_p05`), contra el binario de `cf01`
  (peso 1), que se reutiliza si pasa las tres comprobaciones de M01 (filas, clases y clientes; predicciones que
  reproducen `resultados/cf01_cortes.json`; sha256 del manifiesto). Si alguna falla, se reentrena.
- **Corte de cada brazo:** el procedimiento de `cf01` (`cf01_cortes.cortar`) sobre sus 20 semillas.
- **Regla de mejora** (cada peso contra 1, por separado; comparaciones declaradas ahora). Un peso **mejora** si cumple
  las tres:
  1. ganancia del ensamble de 20 en su corte mayor que la de `cf01` en su corte, en 201908 **y** 201909;
  2. diferencia pareada por semilla (cada brazo en su corte) positiva en **al menos 15 de 20** semillas en **cada**
     mes (por azar, < 2,1 % por mes, `docs/MEJORAS.md` § Protocolo);
  3. peor caso de transferencia del corte ≤ el de `cf01` + τ (0,0200 + 0,00858 = 0,0286).
- **Elección entre dos pesos que mejoran**, fijada ahora para no elegir el mejor de tres por azar: se adopta 0,5
  (el cambio más chico) salvo que 0,3 también cumpla la regla **contra 0,5**; entonces, 0,3. Si mejora uno solo, ese.
  Si ninguno, queda peso 1 y la fila de `docs/MEJORAS.md` lo registra igual.
- **Se informa además**, sin entrar en la regla: AUC de BAJA+2, las ganancias máximas suavizadas, la ganancia en el
  corte de `cf01`, el tiempo de entrenar por semilla y el multiclase de `cf01` contra el binario adoptado (diagnóstico
  para la decisión aparte del rol del multiclase).

Por qué una regla de mejora y no la de «no perder» de M01: acá no se gana tiempo, así que solo vale adoptar si gana.
Por qué semillas pareadas y no δ: M01 mostró que dos ensambles de 20 con distinto entrenamiento difieren en hasta
±11 M por azar (§ 26); la pareada por semilla es la medida que no depende de un solo ensamble.

### 5. Evaluación con el código de M01

`experimentos/p01_peso_baja1.py` reutiliza las funciones de `experimentos/m01_muestreo.py` (`predecir`, `evaluar`,
`comprobar_referencia`, `pareadas`) y agrega la elección entre pesos. La regla de mejora (las tres condiciones de la
decisión 4) va en `evaluacion/regla_mejora.py`, común con `limpieza-de-datos-rotos`: el mismo archivo, idéntico, en
las dos ramas; si un cambio necesita modificarlo, lo hace en las dos a la vez. Solo evalúa el binario
(el multiclase de los brazos es el de `cf01`). Con `--actualizar` escribe los sha256 y el corte del brazo en su
catálogo, como M01.

### 6. Orden con `limpieza-de-datos-rotos`

Los dos experimentos corren a la vez contra `cf01`. Si **los dos** mejoran, se adopta primero **`peso-de-baja1`**
(fijado ahora: no cambia variables ni la corrida, y `peso-de-baja3` depende de él), y la limpieza adoptada se vuelve a
medir encima, con la misma regla, antes de adoptarla («en orden, no en paralelo», `docs/MEJORAS.md`). Esa nueva
medición es tarea de `limpieza-de-datos-rotos`. Si mejora uno solo, ese se adopta y no hay nada que volver a medir.

### 7. Adopción y versión de la clase

Adoptar el peso cambia la referencia de los experimentos siguientes (el binario de `cf01_p0x` pasa a ser el de
referencia), no la versión de la clase por sí mismo. Si entra a la clase lo decide el equipo con el resultado en la
mano; entonces se repiten cortes, tiempo y ensayo 202001–202006 y se vuelve a congelar (`docs/OPERACION.md` § Versión
de la clase).

## Risks / Trade-offs

- [Con BAJA+1 a 0,3 hay menos peso positivo y `min_data_in_leaf` cuenta filas, no pesos] → limitación declarada en el
  protocolo; si pierde por eso, es de `busqueda-de-hiperparametros`.
- [La regla de 15 de 20 en cada mes es exigente: un efecto real y chico puede no pasar] → se informa la diferencia
  completa; un «no mejora» bien medido también es una fila de `docs/MEJORAS.md`.
- [El grupo «targets» vio que el efecto no se sostiene en 201909 (4 de 20)] → la regla pide los dos meses.
- [El peso no llega a LightGBM, como pasó en M01] → prueba que lee `get_field("weight")` del `Dataset` usado y
  comprueba que el modelo cambia con el peso, antes de fabricar.
- [Cambio de significado del puntaje que alguien lea como probabilidad] → el catálogo, el registro y el reporte lo
  dicen (spec de `corrida-mensual`).

## Migration Plan

Los catálogos existentes no cambian (sin el campo, el camino es el de hoy). Los brazos se fabrican en una VM y se suben
a `gs://agustinarazanov_buckito2026/catalogo/<nombre>/`. Si no se adopta, quedan en el bucket como evidencia.
