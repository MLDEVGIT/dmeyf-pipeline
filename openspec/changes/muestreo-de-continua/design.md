# Design

## Context

La motivación está en `proposal.md` (§ Why). Lo que condiciona el cómo:

- `entrenamiento/fabrica.py` arma **un `Dataset` binado por objetivo** (`max_bin` 255, `data_random_seed` 1) sobre todo
  el entrenamiento 201903–201906 (≈ 507.000 filas, ordenadas por mes y cliente en `cargar_entrenamiento`) y lo
  comparte entre las semillas; cada modelo se guarda en su archivo y la fábrica reanuda por existencia del archivo. Es
  determinista: el sha256 de cada modelo de `cf01` se reproduce.
- El catálogo de la clase (`cf01`, 20 + 20 semillas con el tratamiento último valor, cortes 2,40 % y 2,575 % por MVE)
  está congelado con la etiqueta `clase-cf01-v4` (`docs/OPERACION.md` § Versión de la clase). Su fila 0 de
  `docs/MEJORAS.md` es la referencia.
- Los cortes de `cf01` salen de `experimentos/cf01_cortes.py` (minimax, τ = ruido entre semillas en el corte, MVE) y la
  comparación de brazos de `evaluacion/comparacion.py` (`evaluar_brazo`: ganancia del ensamble en la fracción,
  transferencia del corte entre 201908 y 201909).
- La regla de meses vigente sigue siendo la del `CLAUDE.md` (decisión pendiente sobre F6 de `docs/CONSIGNA.md`). Este
  experimento no depende de esa decisión: compara regímenes de entrenamiento con 2019 y no mira 2020.

## Goals / Non-Goals

**Goals:**
- Que la fábrica entrene con muestreo de CONTINUA declarado en el catálogo, sin cambiar nada para los catálogos que no
  lo declaran (los sha256 de `cf01` siguen iguales).
- Medir f = 0,5 y f = 0,25 contra el catálogo vigente con un protocolo escrito antes de entrenar, y adoptar o no con
  una regla de «no perder y ahorrar tiempo».

**Non-Goals:**
- Muestrear dentro de LightGBM (`neg_bagging_fraction`, GOSS): es la alternativa de `estrategias-del-podio` si esta
  no ahorra lo suficiente.
- La búsqueda de hiperparámetros sobre el 10 % al azar (`busqueda-de-hiperparametros`) y más semillas con el tiempo
  ganado (medición aparte, `proposal.md`).
- Tocar la corrida mensual: la inferencia no cambia (spec, «Muestreo solo al entrenar»).

## Decisions

### 1. La muestra es un subconjunto del `Dataset` completo, no un `Dataset` nuevo

Se construye el `Dataset` completo una vez por objetivo, como hoy, y cada modelo con muestreo entrena sobre
`Dataset.subset(filas)` con sus pesos. El subconjunto **hereda los cortes de los bins** del completo, así que el binado
es el mismo que el del vigente y la única diferencia entre brazos son las filas y los pesos. Alternativa descartada:
construir un `Dataset` con las filas de cada muestra; cambia los bins con cada semilla (otra variable sin controlar) y
agrega el costo de binar en cada modelo. El costo de armar el subconjunto se cuenta dentro del tiempo por modelo.

### 2. Regla de la muestra

Para el modelo de semilla `s` y fracción `f`: `rng = numpy.random.default_rng(s)`; de los índices de las filas
CONTINUA en el orden del entrenamiento (mes, cliente) se eligen sin reposición `round(f · n_continua)`; las filas del
modelo son todas las BAJA+1 y BAJA+2 más esas, en orden creciente. Peso 1/f para las CONTINUA elegidas y 1 para el
resto. Depende solo de la semilla, la fracción y el orden de las filas (spec, «Muestra derivada de la semilla»), se
explica a mano y no comparte estado entre modelos, así que reanudar da la misma muestra. Semilla de la muestra =
semilla del modelo: el ensamble de 20 ve 20 muestras distintas. La alternativa (una muestra fija para todas) se mide
solo si la principal pierde (`proposal.md`).

### 3. Peso 1/f solo en CONTINUA

Con peso 1/f la proporción ponderada de clases es la del entrenamiento completo, así que el corte por fracción y el
significado del puntaje no se mueven por el muestreo mismo. BAJA+1 y BAJA+2 quedan en 1. Cuando llegue
`peso-de-baja1`, su peso se declara relativo al de CONTINUA y se multiplica (peso final = peso de la clase × 1/f si es
CONTINUA). Limitación declarada (`proposal.md` § Impact): `min_data_in_leaf` cuenta filas y no pesos; con
hiperparámetros fijos no se corrige.

### 4. El catálogo declara el muestreo; sin declaración, nada cambia

Cada estrategia del manifiesto puede llevar
`"muestreo_continua": {"fraccion": f, "peso": 1/f, "muestra": "semilla del modelo (numpy default_rng)"}`. Sin el
campo, la fábrica sigue el camino actual sin `subset` ni pesos y produce los mismos archivos (prueba con la muestra
chica y comprobación de sha256 de `cf01`). Los brazos son catálogos nuevos en `pipeline_competencia02/catalogo.py`
(`cf01_m50`, `cf01_m25`): `cf01` con el campo agregado y **otra carpeta de modelos** (`binario_cf01_m50_20s/…`), porque
la fábrica reanuda por existencia de archivo y no debe tomar un modelo de `cf01` como hecho. Así los brazos salen del
mismo código que fabricaría el catálogo adoptado, no de un script de experimento aparte.

### 5. Protocolo M01 antes de entrenar, con δ fijado desde `cf01`

El protocolo va a `docs/PLAN_PRUEBAS.md` § 25 (M01) y se commitea antes de fabricar un brazo. Lo idéntico al vigente:
760 variables, tratamiento último valor, train 201903–201906, hiperparámetros, 300 rondas, las 20 + 20 semillas, binado;
desarrollo en 201908 y 201909; 201910 bloqueado; nada de 2020.

- **δ** (margen de «no perder») sale del ruido entre semillas del vigente, ya calculado y sin mirar los brazos:
  `δ_m = τ · ganancia máxima suavizada del ensamble en el mes m` (τ de `resultados/cf01_cortes.json`, por
  estrategia). Para el binario: τ ≈ 0,86 %, δ ≈ 1,7 M$ en 201908 y ≈ 2,1 M$ en 201909. Los valores exactos se escriben
  en el protocolo.
- **Corte de cada brazo**: el mismo procedimiento que `cf01` (`cf01_cortes`: minimax, τ, MVE) con sus 20 semillas, como
  si el brazo fuera el catálogo; la ganancia se mide en ese corte.
- **Tiempo por semilla**: en la `n2-highmem-8`, 8 hilos, sin otro proceso. Por objetivo, la mediana de (armar el
  subconjunto + `lgb.train`) de sus modelos; el tiempo «por semilla» es la suma de las dos medianas (un binario y un
  multiclase, como cuesta cada semilla del catálogo). f = 1 se vuelve a medir en la misma sesión con 3 semillas por
  objetivo: los 5.580 s de `cf01` se midieron compartiendo la CPU y no sirven.
- **Regla de adopción** (en cada estrategia, binario y multiclase, porque f se aplica al catálogo entero):
  1. ganancia del ensamble en su corte ≥ la del vigente − δ_m, en 201908 **y** 201909;
  2. peor caso de transferencia del corte ≤ el del vigente + τ;
  3. tiempo por semilla del vigente / el del brazo ≥ 1,5.
  Se adopta el f más chico que cumple. Si ninguno cumple, queda f = 1 y la fila de `docs/MEJORAS.md` lo registra.
- **Reutilización de f = 1**: los modelos de `cf01`, sin reentrenar, si pasan las comprobaciones de E02: filas, clases
  y clientes de 201908 y 201909 iguales; las predicciones reproducen las cifras de `resultados/cf01_cortes.json`
  (envíos, ganancia y AUC por mes); y el sha256 de cada modelo es el del manifiesto. Si alguna falla, se reentrena.
- **f = 0,1** solo si 0,25 cumple, como exploratorio, sin entrar en la regla.

Alternativas descartadas para δ: un margen fijo en millones (no tiene relación con el ruido de este catálogo) o el
desvío de una semilla sola (exagera el ruido de un ensamble de 20).

### 6. Control de fidelidad, solo si se adopta

Para que los experimentos siguientes puedan entrenar sus brazos con muestreo, se repite E02 (multiclase, BAJA+1 con
peso 0,5 contra 1, 5 semillas) dos veces con el régimen actual (variables tratadas): con el train completo y con el f
adoptado. Es fiel si la diferencia del ensamble 0,5 − 1 tiene el mismo signo en 201908 y en 201909 en los dos. Va en un
script de experimento (`experimentos/m01_fidelidad.py`), no en la fábrica, porque el peso de BAJA+1 es de
`peso-de-baja1`. Si no es fiel, el muestreo sirve para el catálogo pero no para comparar brazos, y queda escrito.

### 7. Adopción y versión de la clase

Adoptar f cambia el régimen de los experimentos siguientes, no la versión de la clase por sí mismo: el catálogo
congelado de la clase solo cambia si el equipo lo decide, y entonces hay que repetir cortes, tiempo y ensayo
202001–202006 y rehacer `produccion` (`docs/OPERACION.md` § Versión de la clase). Esa decisión se toma con el resultado
en la mano y queda anotada en la tarea.

## Risks / Trade-offs

- [El ensamble de muestras distintas gana diversidad pero cada modelo ve menos CONTINUA] → la regla mide el ensamble de
  20, que es lo que se usa, y no la semilla sola.
- [`min_data_in_leaf` = 200 filas permite hojas más livianas en peso con f < 1] → limitación declarada; si un brazo
  pierde por esto, `min_sum_hessian_in_leaf` es de `busqueda-de-hiperparametros`.
- [Dos meses de desarrollo y una regla con tres condiciones: un f bueno puede no pasar] → se informa la diferencia
  completa aunque no se adopte; un «no adopta» bien medido también es una fila de `docs/MEJORAS.md`.
- [El tiempo depende de la VM] → mismas condiciones para todos los brazos en una sola sesión; f = 1 se mide de nuevo.
- [`Dataset.subset` con pesos no funcionara como se espera] → prueba que entrena con el subconjunto y comprueba filas y
  suma de pesos con la muestra chica, antes de fabricar.

## Migration Plan

Los catálogos existentes no cambian (sin el campo, el camino es el de hoy). Los brazos se fabrican en una VM y se suben
a `gs://agustinarazanov_buckito2026/catalogo/<nombre>/` como cualquier catálogo. Si no se adopta, los brazos quedan en el
bucket como evidencia y no se usan.
