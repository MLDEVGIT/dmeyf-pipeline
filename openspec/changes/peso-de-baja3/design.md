# Design

## Context

La motivación está en `proposal.md` (§ Why). Lo que condiciona el cómo:

- **La etiqueta.** `evaluacion/target.py` (versión 2) define la clase con la presencia en t+1 y t+2, con dos
  implementaciones que se contrastan (`etiquetar` en numpy, `sql_etiquetas` en DuckDB). `experimentos/tc01_target_2019`
  la genera para 201903–201906, 201908 y 201909 en `RUTAS.target_2019_v2`, con su sha256 en
  `resultados/tc01_target_2019_v2.json`. `evaluacion/particiones.leer_target` impide leer la clase de 201910.
- **La fábrica.** `entrenamiento/fabrica.py` carga la clase como 0/1/2 (`CLASES`), arma **un `Dataset` binado por
  objetivo** con etiqueta `clase > 0` para el binario y lo comparte entre semillas y estrategias. El peso por clase
  (`peso-de-baja1`) y el muestreo (`muestreo-de-continua`) entrenan sobre `Dataset.subset(filas).construct()` con
  `set_weight` **después** de `construct()`: antes, LightGBM 4.7 lo descarta (PLAN_PRUEBAS § 26). `filas_y_pesos`
  rechaza clases que no están en `CLASES`.
- **El catálogo.** `pipeline_competencia02/catalogo.py derivar` arma brazos desde `cf01`; con `pesos_clase` y
  `objetivos: ("binary",)` reescribe el `score` del binario (`score_con_pesos`, `score_corto`) y deja el multiclase con
  los archivos y sha256 de `cf01`. La corrida ya toma el significado del puntaje del catálogo (spec de
  `corrida-mensual`), así que no cambia de cálculo.
- **La referencia.** P01 no adoptó peso de BAJA+1 (§ 28) y L01 e I01 tampoco adoptaron nada (§ 30, § 32): la referencia
  es `cf01` y los brazos llevan w1 = 1. Train completo (f = 1), como en P01–I01.
- **La evaluación.** `experimentos/p01_peso_baja1.py` ya hace todo lo que pide este experimento con dos pesos de un
  binario contra `cf01`: comprobaciones de `cf01`, corte, ganancia, pareadas, transferencia, la regla común
  (`evaluacion/regla_mejora.py`) y la elección entre dos pesos.
- El protocolo nuevo es el § 33 de `docs/PLAN_PRUEBAS.md` (el último es el § 32, resultados de I01). La propuesta lo
  llama «E02» por error de redacción: se llama **P03**.

## Goals / Non-Goals

**Goals:**
- Una etiqueta BAJA+3 de 201903–201905 reproducible desde el crudo, contrastada con dos implementaciones y con la
  clase de t+1, con su huella en el catálogo.
- Que la fábrica entrene un binario con BAJA+3 positiva a peso w3 sin tocar el `Dataset` compartido ni los modelos de
  los catálogos que no la declaran (los sha256 de `cf01` siguen iguales).
- Medir w3 = 0,25 y w3 = 0,5 contra `cf01` con un protocolo escrito antes de fabricar.

**Non-Goals:**
- BAJA+3 en el multiclase (un multiclase de cuatro clases es otro cambio de objetivo) y en 201906 (`proposal.md`).
- Buscar w1 y w3 con Optuna, o combinar w1 ≠ 1 con w3: `busqueda-de-hiperparametros`.
- Ajustar `min_data_in_leaf` u otros hiperparámetros al peso.
- Cambiar la clase ternaria, la versión del target o algo de la corrida mensual más allá del texto del puntaje.

## Decisions

### 1. Una etiqueta aparte, no una versión 3 del target

BAJA+3 va en un archivo propio, `RUTAS.target_2019_b3` (variable `DMEYF_TARGET_2019_B3`), con
`numero_de_cliente`, `foto_mes` y `baja3` (booleano) para **todas** las filas de 201903–201905. Lo genera
`experimentos/tc03_target_b3.py`, hermano de `tc01`, con dos funciones nuevas en `evaluacion/target.py`
(`etiquetar_b3` en numpy sobre la presencia en t+1, t+2 y t+3, y `sql_etiquetas_b3` en DuckDB), y deja su sha256 y los
conteos por mes en `resultados/tc03_target_b3.json`. `VERSION`, `REGLA`, `etiquetar` y `sql_etiquetas` no cambian.

Comprobaciones antes de escribir (si alguna falla, no se publica): las dos implementaciones coinciden fila a fila;
mismas claves que el target versión 2 en cada mes; toda BAJA+3 es CONTINUA en la versión 2; y cada BAJA+3 de t es
BAJA+2 de t+1 en la versión 2 (la regla, vista desde el mes siguiente: los tres meses tienen clase), y al revés, todo
BAJA+2 de t+1 que estaba en t y era CONTINUA es BAJA+3 de t.

Alternativa descartada: una versión 3 con cuatro clases. Obligaría a que la evaluación, el reporte y la retrospectiva
ignoren una clase que no usan, y el requisito dice que BAJA+3 existe solo al entrenar.

### 2. Los meses con BAJA+3 son una constante, comprobada contra el horizonte

`MESES_BAJA3 = (201903, 201904, 201905)` en `evaluacion/particiones.py`, con la regla que la justifica: la etiqueta
BAJA+3 de M necesita M+3, que tiene que ser ≤ (último mes de train) + 2 = 201908. El generador y la fábrica rechazan
cualquier otro mes con error que nombra el mes y el que necesitaría. 201906 queda con la clase de siempre.

### 3. El catálogo declara BAJA+3 dentro de `pesos_clase`

El binario del brazo lleva `"pesos_clase": {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": w3}` y
`"baja3": {"meses": [201903, 201904, 201905], "sha256": <de tc03>, "filas": {mes: n}}`. Un solo campo de pesos para
las cuatro clases, en vez de uno aparte, porque así el peso de cada fila sale de la misma tabla y la combinación con
w1 (futura) no necesita otra regla. `derivar` se generaliza para aceptar `baja3` y arma `cf01_b3025` (w3 = 0,25) y
`cf01_b305` (w3 = 0,5) con `objetivos: ("binary",)`; el multiclase queda con los archivos de `cf01`.
`score_con_pesos` y `score_corto` nombran BAJA+3 y sus meses: «puntaje del objetivo binario con BAJA+1 y BAJA+2 a peso
1 y BAJA+3 (se va al tercer mes; solo 201903–201905) a peso 0,25; ordena clientes, no es P(BAJA+1 ∪ BAJA+2)». El
manifiesto de la fábrica suma `baja3` por estrategia (meses, filas, sha256 leído).

### 4. En la fábrica, la clase de un renglón con BAJA+3 lleva un 3; el `Dataset` compartido no cambia

- `cargar_entrenamiento` lee el target versión 2 como hoy. Solo si alguna estrategia del catálogo declara `baja3`,
  la fábrica lee además `RUTAS.target_2019_b3`, comprueba su sha256 contra el catálogo y devuelve un vector booleano
  `b3` alineado con las filas (falso en 201906). Si ninguna la declara, el archivo no se lee: el camino de `cf01` es el
  de siempre.
- `clase` sigue siendo 0/1/2 para el `Dataset` compartido (binario con `clase > 0`, multiclase con `clase`).
- Para un renglón con `baja3`, `entrenar` arma `clase_r = where(b3, 3, clase)` (`CLASES` gana `"BAJA+3": 3`) y
  `filas_y_pesos(r, clase_r)` da filas y pesos: el peso de cada fila sale de `pesos_clase`; `muestra_continua` conserva
  las BAJA+3 porque no son CONTINUA (clase ≠ 0), que es lo que pide la propuesta. Después,
  `ds.subset(filas).construct()`, y **después** `set_label((clase_r[filas] > 0))` y `set_weight(pesos)`.
- Un renglón multiclase con `baja3`, o `pesos_clase` con `BAJA+3` sin `baja3` (o al revés), es error en `plan`, antes
  de cargar datos.

Alternativa descartada: un segundo `Dataset` binario con la etiqueta extendida. El binado de LightGBM no depende de la
etiqueta, así que los bins serían los mismos, pero costaría un binado más por catálogo y dos caminos de código; el
subset ya existe y está probado para el peso. Lo que no está probado es `set_label` después de `construct()` en un
subset: lo cubre una prueba que lee `get_label()` del `Dataset` usado y comprueba que el modelo cambia (riesgo 1).

### 5. Protocolo P03, escrito antes de fabricar

Va a `docs/PLAN_PRUEBAS.md` § 33 y se commitea antes del primer commit que fabrique un brazo. Idéntico a `cf01`: 760
variables, tratamiento «último valor», sin limpieza ni relleno, target versión 2, train 201903–201906 completo
(f = 1), hiperparámetros, 300 rondas, binado, las 20 semillas 20261124–20261143 del binario, w1 = 1. Desarrollo en
201908 y 201909; 201910 bloqueado; nada de 2020.

- **Brazos:** binario con BAJA+3 a **0,25** (`cf01_b3025`) y a **0,5** (`cf01_b305`), solo en 201903–201905, contra el
  binario de `cf01` (w3 = 0), reutilizado si pasa las tres comprobaciones de M01.
- **Corte de cada brazo:** el procedimiento de `cf01` sobre sus 20 semillas.
- **Regla de mejora:** la de P01, sin cambios (`evaluacion/regla_mejora.py`): ensamble mayor en 201908 **y** 201909;
  al menos 15 de 20 semillas con diferencia pareada positiva en cada mes; transferencia ≤ 0,0200 + 0,0086 = 0,0286.
- **Elección entre dos pesos que mejoran**, fijada ahora: se adopta **0,25** (el cambio más chico) salvo que 0,5
  también cumpla la regla **contra 0,25**; entonces, 0,5. Si mejora uno, ese. Si ninguno, queda w3 = 0 y la fila de
  `docs/MEJORAS.md` lo registra igual.
- **Se informa además**, sin entrar en la regla: filas BAJA+3 por mes y su proporción sobre las positivas; AUC de
  BAJA+2; ganancias máximas suavizadas; la ganancia en el corte de `cf01`; el tiempo de entrenar por semilla; y, como
  diagnóstico, cuántos de los enviados en 201908 se irían al tercer mes (BAJA+2 de 201909 presentes en 201908, que
  tiene clase), para ver si el brazo sube a esos clientes.
- **Limitaciones escritas de antemano:** F nunca se probó con w1 = 1 (un «no mejora» no descarta F); los pesos de F
  no se conocen; hiperparámetros fijos y `min_data_in_leaf` cuenta filas; el antecedente es del test 201910, que acá
  está bloqueado.

### 6. Evaluación con el código de P01

`experimentos/p03_peso_baja3.py` reutiliza `experimentos/p01_peso_baja1.py` (`solo`, `elegir`, `tiempo_binario`,
`actualizar`) y `experimentos/m01_muestreo.py`. Para no copiar `elegir`, se generaliza el orden («primero el cambio
más chico») como argumento; P01 lo llama con su orden de siempre y su prueba sigue pasando. `evaluacion/regla_mejora.py`
no cambia. Con `--actualizar` escribe los sha256 y el corte en `catalogo/estrategias_cf01_b3*.json`, como P01.
`scripts/p03_vm.sh` sigue a `p01_vm.sh` y agrega `tc03` a la cadena desde el crudo.

### 7. Adopción, muestreo y reajuste

Adoptar w3 cambia la referencia de los experimentos siguientes (paso 5 del Orden planeado en adelante), no la versión
de la clase: eso lo decide el equipo, y entonces se repiten cortes, tiempo y ensayo y se vuelve a congelar. Si se
adopta: se anota en la propuesta de `reajuste-mensual` que su último mes con BAJA+3 es M−3, y en
`busqueda-de-hiperparametros` que w3 puede entrar al espacio de búsqueda. La interacción con el muestreo queda resuelta
en la fábrica (decisión 4), con prueba.

## Risks / Trade-offs

- [`set_label` después de `construct()` en un subset se descarta, como pasó con el peso en M01] → prueba en
  `pruebas/test_fabrica.py` que lee `get_label()` y `get_field("weight")` del `Dataset` entrenado y compara el modelo
  con el de w3 = 0, antes de fabricar.
- [La etiqueta de 201905 mira 201908, el mes de validación] → es el mismo horizonte que ya tiene la clase de 201906
  (decisión 2); ninguna fila de 201908 entra al entrenamiento, y el diagnóstico de la decisión 5 muestra si el brazo
  sube a los que se van al tercer mes.
- [Las BAJA+3 de t son, por construcción, las BAJA+2 de t+1 que estaban en t: del orden de las BAJA+2, así que con w3
  alto se diluye el objetivo] → los brazos están en la mitad baja del rango; `tc03` informa los conteos por mes.
- [Un efecto real y chico no pasa 15 de 20 en los dos meses] → la diferencia completa se informa; un «no mejora» bien
  medido también es una fila de `docs/MEJORAS.md`.
- [El puntaje se lee como probabilidad] → el catálogo, el registro y el reporte dicen qué es (spec de
  `corrida-mensual`).

## Migration Plan

Los catálogos existentes no cambian: sin `baja3`, la fábrica no lee la etiqueta nueva y entrena igual (prueba de
sha256). Los brazos se fabrican en una `n2-highmem-8` y se suben a `gs://agustinarazanov_buckito2026/catalogo/<nombre>/`;
si no se adoptan, quedan ahí como evidencia. La etiqueta BAJA+3 se rehace desde el crudo con `tc03` y su sha256
versionado; no hace falta subirla.
