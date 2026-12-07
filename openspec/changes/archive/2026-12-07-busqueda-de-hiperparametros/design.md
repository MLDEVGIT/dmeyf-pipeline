# Design

## Context

La motivación está en `proposal.md`. Lo que condiciona el cómo:

- **La referencia (tarea 1.2, 6-dic): `cf01_m25`**, no `cf01`. R02 (`docs/PLAN_PRUEBAS.md` § 39–40) pasó la
  referencia de la medición a `cf01_m25`, que desde el 6-dic es el catálogo activo y el de la clase; V01 no adoptó
  variables y R02 no adoptó pesos. Su binario: `learning_rate` 0,05, `num_leaves` 63, `min_data_in_leaf` 200,
  `feature_fraction` 0,5, sin bagging, `max_bin` 255, `deterministic`, **300 rondas**, todas las bajas y el 25 % de las
  CONTINUA con peso 4 (una muestra por semilla), 20 semillas (20261124–20261143). Nada de eso salió de una búsqueda.
  Los brazos se llaman `cf01_m25_hr` y `cf01_m25_hb`. El protocolo es el § 41 de `docs/PLAN_PRUEBAS.md`.
- **La regla** (`docs/PLAN_PRUEBAS.md` § 35, `evaluacion/pliegues.py`): pliegues con train 201903…d−2 y validación
  d ∈ {201906, 201907, 201908, 201909}; métrica M_d = ganancia promedio en la banda 2,0–3,5 % del ensamble de 20
  semillas; ruido nulo y referencia R_d con un pool disjunto de 60 semillas (20261144–20261203); un brazo mejora si
  S = ΣΔ_d > 2σ_S y todo Δ_d ≥ −2σ_d. Con `cf01_m25` de referencia, σ y R_d son los de la etapa 1 de R02
  (`resultados/r02_pliegues_etapa1.json`, § 40): σ_d = 3,13, 2,60, 1,94 y 3,21 M, **σ_S = 4,93 M**. Los brazos usan
  las 20 semillas nuevas de R02 (20261224–20261243) y su control nulo es la fila 0b, `cf01_m25_s2`, ya fabricada.
- **Un requisito de esa regla:** un brazo cuya definición usó datos de un mes de validación se declara de antemano y
  no es adoptable («Brazos no elegibles declarados»). Una búsqueda que mira pliegues cae en ese caso.
- **Costos medidos** (`n2-highmem-8`, 8 hilos, 300 rondas, train completo): 24, 35, 47 y 59 s por semilla en los
  pliegues de 201906 a 201909; 55 min para un brazo de 20 semillas en los cuatro. Con M25 (la receta de los brazos):
  ≈ 19 s en 201906 y ≈ 28, 34 y 42 s presupuestados en los otros tres (§ 39, punto 9): ≈ 41 min por brazo. La inferencia del binario en la
  corrida mensual: 17 s (20 modelos de 300 árboles), de un mes de 110–137 s con límite 900 s.
- **LightGBM** (`docs/antecedentes/competencia-1/optuna_y_lightgbm.md`): con `gbdt`, predecir con los primeros k
  árboles es idéntico a entrenar k rondas; sin bagging, lo único que cambia entre semillas es el sorteo de columnas.

## Goals / Non-Goals

**Goals:**
- Que la búsqueda no elija con los meses que después confirman, y que lo que no se pudo separar quede escrito.
- Dos brazos, cada uno con una configuración, declarados antes de medir.
- Un código de búsqueda corto: una función objetivo, una curva de rondas, un estudio que se retoma.
- Un presupuesto de pruebas y de VM-hora declarado y con tope.

**Non-Goals:**
- El multiclase (la regla no lo mide y su inferencia ya es la etapa más larga de la corrida, 58–59 s).
- w1, w3, muestreo de CONTINUA, bagging, `dart`, `max_bin`, `path_smooth`: cada uno es otra dimensión u otro brazo.
- Cambiar la ventana de entrenamiento del catálogo final (F6).
- Volver a buscar después de ver la confirmación, o confirmar más de una configuración por etapa.
- Elegir el corte: el corte del catálogo adoptado se deriva de nuevo con el § 13–15, en el cambio que lo lleve a la
  clase.

## Decisions

### 1. Pliegues de búsqueda y pliegues de confirmación

| Pliegue | Train | Rol en este cambio |
| --- | --- | --- |
| 201906 | 201903–201904 | **búsqueda** |
| 201907 | 201903–201905 | **búsqueda** |
| 201908 | 201903–201906 | **confirmación**: la búsqueda no lo lee |
| 201909 | 201903–201907 | **confirmación**: la búsqueda no lo lee |

Las etapas 1 a 3 (curvas y estudio) leen la clase solo de los trains de 201906 y 201907 y de esos dos meses:
`MESES_BUSQUEDA = (201906, 201907)` y la lectura de cualquier otro mes de validación termina con `PermissionError`,
como `leer_target`.

**Por qué los dos primeros.** Los pliegues de confirmación son entonces los más parecidos a producción: el de 201908
entrena con la ventana del catálogo publicado (201903–201906) y el de 201909 con la más larga.

**Alternativas descartadas:**
- *Buscar con los cuatro pliegues y confirmar con los cuatro.* Circular: el mejor de 60 pruebas pasa la regla por
  haber sido elegido con ella.
- *Validación interna sin tocar ningún mes de validación.* Los únicos meses con clase que no validan ningún pliegue
  son 201903–201905, y con dos meses de separación la única partición es entrenar con 201903 y validar en 201905: un
  mes de train. `min_data_in_leaf` y las rondas dependen de cuántas filas hay; lo elegido ahí no se traslada.
- *Separar clientes al azar dentro de 201903–201904.* Deja los cuatro pliegues limpios, pero valida en los mismos meses
  en que entrena: premia modelos que interpolan y no mide el paso de un mes a otro, que es lo que hay que predecir. En
  autoresearch lo que sumó fue la validación temporal (entrenar hasta 201904, validar en 201906).

### 2. Tercera condición para los brazos de este cambio

Un brazo de búsqueda **mejora** si cumple las dos condiciones del § 35 con los cuatro pliegues **y además**

    3.  S_fuera = Δ_201908 + Δ_201909 > 2·σ_fuera

donde σ_fuera es el desvío nulo de la suma de esos dos pliegues, calculado con el mismo pool de 60 semillas y el mismo
sorteo (`ruido_nulo` con solo esos dos pliegues). Las condiciones 1 y 2 se informan igual, y los Δ de 201906 y 201907
se marcan «usados en la búsqueda».

**Por qué.** Los Δ de 201906 y 201907 del brazo están inflados por la selección (es el mejor entre hasta 60 pruebas y
hasta 30 puntos de la curva): S, que los suma, también. La parte que la búsqueda no vio tiene que pasar sola.

**Qué cuesta.** Con dos pliegues en vez de cuatro el efecto detectable sube (decisión 8). Es el precio de buscar.

**Cómo queda con «Brazos no elegibles declarados».** `cf01_m25_hr` y `cf01_m25_hb` se declaran de antemano como brazos de
búsqueda, con sus pliegues usados; el requisito se modifica para que un brazo declarado así sea adoptable solo con la
condición 3 (delta de `medicion-de-mejoras`). `cf01_ld` sigue no elegible: su caso no tiene pliegues limpios
suficientes declarados de antemano.

### 3. Etapa 1 — curva de rondas sin reentrenar (diagnóstico)

Con los modelos de `cf01_m25` que dejó la etapa 1 de R02 en los pliegues de 201906 y 201907 (las 60 semillas del
pool, 300 rondas; `gs://…/r02/pliegues/<mes>/cf01_m25/`): M_d del ensamble con los primeros k árboles, k = 50, 100, …, 300. No entrena nada (≈ 15 min de predicción). Grilla 50, 100, …, 300.

Responde una sola pregunta: ¿a 300 rondas la curva sigue subiendo? No define ningún brazo y no cambia la referencia
(usa las predicciones del pool, no las modifica). Queda en `resultados/h01_rondas_existentes.json`.

### 4. Etapa 2 — curva larga y brazo H1 «más rondas»

- La receta de `cf01_m25` (hiperparámetros y muestreo de CONTINUA por semilla, con las funciones de la fábrica),
  **3.000 rondas**, train completo de los pliegues de búsqueda, **5 semillas nuevas** (20261204–20261208: no son de
  los brazos de R01 ni de R02 ni del pool). Un entrenamiento por semilla y pliegue: ≈ 40 min.
- La curva sale de un solo modelo por semilla: se suman los puntajes crudos entre puntos consecutivos de la grilla
  (`predict(start_iteration=…, num_iteration=…, raw_score=True)`) y se convierte a probabilidad en cada punto. Es una
  pasada de predicción, no una por punto. Salida: `resultados/h01_rondas_largas.json`.
- Grilla: K = (300, 400, 500, 750, 1.000, 1.500, 2.000, 3.000).
- **k\*** = el k de la grilla que maximiza M_201906(k) + M_201907(k) del ensamble de las 5 semillas; si empatan, el
  menor.
- **H1 = `cf01_m25_hr`**: `cf01_m25` con `rondas = k*` en el binario y nada más. Si k\* = 300 no hay brazo H1 y se registra.

No se prueba otro `learning_rate` en esta etapa: en autoresearch bajarlo a ciegas restó. Entra en la búsqueda.

### 5. Etapa 3 — búsqueda acotada y brazo H2 «búsqueda»

**Espacio** (4 hiperparámetros; lo demás, como `cf01_m25`, con `feature_pre_filter = False` para poder cambiar
`min_data_in_leaf` sobre el mismo `Dataset`):

| Hiperparámetro | Rango | Escala | `cf01_m25` | Abregú |
| --- | --- | --- | --- | --- |
| `learning_rate` | 0,02 – 0,10 | log | 0,05 | 0,042 |
| `num_leaves` | 16 – 255 | log | 63 | 36 |
| `min_data_in_leaf` (en filas del entrenamiento de un modelo del brazo) | 50 – 2.000 | log | 200 | 1.855 |
| `feature_fraction` | 0,2 – 0,8 | lineal | 0,5 | 0,40 |

- **Rondas:** no las propone Optuna. Cada prueba entrena R = min(3.000, 60 / `learning_rate`) rondas, redondeado a 100
  (0,05 → 1.200; 0,02 → 3.000) y se lee la curva cada 100 rondas, como en la etapa 2.
- **Muestra:** 10 % de las filas del train de cada pliegue de búsqueda, uniforme, sorteada una vez con semilla fija
  (20261204) e igual para todas las pruebas, con peso 1. El mes de validación va completo. El brazo entrena con M25
  (todas las bajas y el 25 % de las CONTINUA, peso 4): las dos ven la misma distribución de clases (la muestra
  uniforme la conserva, el peso 4 la restituye) y difieren en cuántas filas. En la muestra, `min_data_in_leaf` se
  multiplica por n_muestra / n_receta (mínimo 5), con n_receta = todas las bajas + round(0,25 · n_CONTINUA) del train
  del pliegue: ≈ 0,39.
- **Valor de una prueba:** 3 semillas (20261204–20261206), ensamble por media; V(k) = M_201906(k) + M_201907(k);
  valor = max_k V(k). Se guardan k, V por pliegue y el tiempo.
- **Estudio:** Optuna, `TPESampler(seed=20261204)`, guardado en un archivo SQLite que se copia al bucket al terminar
  cada prueba; al relanzar, `load_if_exists` sigue desde la última prueba terminada. Dos pruebas iniciales
  encoladas: la de `cf01_m25` (prueba 0) y la de Abregú (prueba 1). Una prueba cortada a mitad se marca fallida y sus
  parámetros se vuelven a encolar. Las 4 horas son la suma de los segundos de las pruebas terminadas, también entre
  relanzamientos.
- **Presupuesto:** **60 pruebas o 4 horas de estudio, lo que ocurra primero**, en una VM. Estimación por prueba:
  2,5 min típico, 6 min en el peor caso (3.000 rondas). No se amplía después de ver resultados.
- **Elección:** la prueba de mayor valor (empate: la de número menor). Con sus hiperparámetros se repite la etapa 2
  (train completo de los pliegues de búsqueda con la receta M25, 5 semillas, R rondas, grilla K ∩ [300, R] más R,
  ≈ 15–40 min) para elegir las rondas con todo el train: las de la muestra quedan cortas para 10 veces más filas.
  Salida: `resultados/h01_rondas_elegida.json`.
- **H2 = `cf01_m25_hb`**: `cf01_m25` con esos 4 hiperparámetros y esas rondas en el binario. Si la mejor prueba es la
  de `cf01_m25` (la prueba 0), no hay brazo H2 y se registra.

**Por qué la muestra del 10 % aunque sea una hipótesis.** Sin muestra, 60 pruebas son ≈ 10 horas. Si la hipótesis de
Sampling_1 no vale acá, el daño es un brazo peor, que la confirmación (con train completo) rechaza: no puede producir
una mejora falsa. No se mide aparte.

**Por qué 3 semillas por prueba.** Una semilla suelta gana 17 a 20 M menos que el ensamble y su ruido (8 a 14 M
pareado) taparía las diferencias entre pruebas. Tres es lo que entra en el presupuesto.

**Por qué w1 y w3 no están** (lo pedía `peso-de-baja3`): P01 no encontró ningún peso de BAJA+1 que no pierda (§ 28);
BAJA+3 en los pliegues de búsqueda solo cabe en 201903 (pliegue de 201906) y 201903–201904 (201907), así que la
búsqueda la evaluaría con una fracción de sus etiquetas; y cada dimensión más pide más pruebas. Si R01 adopta BAJA+3,
entra fija por la referencia.

**Por qué no `LightGBMTunerCV`:** valida con folds al azar que mezclan meses (`optuna_y_lightgbm.md`).

### 6. Confirmación

- H1 y H2 se fabrican con la fábrica (`--objetivo binary`, `--meses` de cada pliegue), con las 20 semillas nuevas de
  R02 (20261224–20261243; las del catálogo arrastran el efecto de selección de la fila 0, § 39, punto 4), train
  completo con la receta M25, en los cuatro pliegues, y se puntúan con `experimentos/r01_pliegues.py` (`--referencia
  cf01_m25 --nulo-brazos cf01_m25_s2 --brazos cf01_m25_hr cf01_m25_hb --salida resultados/h01_busqueda.json`), que
  para los brazos de `DE_BUSQUEDA` agrega la condición 3. La fila 0b y el pool se bajan de `gs://…/r02/pliegues/`
  (`scripts/r01_vm.sh`, variable `R01_REF_EN`); los brazos van a `gs://…/h01/pliegues/`.
- **Una configuración por brazo.** Si un brazo no pasa, no se prueba la segunda mejor ni otra grilla.
- **Si pasan los dos:** son excluyentes (los dos reemplazan los hiperparámetros del binario). Se adopta el de mayor
  S_fuera. No hace falta medir uno encima del otro.
- **Familia:** 2 brazos; sin efecto, cada uno cumple la condición 1 a lo sumo el 0,72 % de las veces (y menos con la
  3): ≤ 1,4 %. Con los 2 de R02 contra la misma referencia (`cf01_m25`), ≤ 2,9 %.
- Tiempo de fabricar un brazo con M25: ≈ 41 min × (rondas / 300), más con hojas más grandes. Con una VM por pliegue,
  el reloj es el del pliegue más largo: ≈ 14 min × (rondas / 300).

### 7. Optimismo que queda (se copia al protocolo)

1. Los Δ de 201906 y 201907 de H1 y H2 están sesgados hacia arriba por la selección; no se corrige el tamaño del
   sesgo, por eso la condición 3 no los usa. S y su intervalo se informan con esa advertencia.
2. 201908 y 201909 comparten con la búsqueda los meses de train 201903–201905 y los mismos clientes: «no vistos»
   quiere decir que la búsqueda no leyó su clase, no que sean independientes.
3. Elegir entre H1 y H2 con S_fuera, si pasan los dos, es una elección entre dos hecha con los meses de confirmación.
4. El espacio, la prueba de Abregú y el tope de 3.000 rondas vienen de la Primera Competencia (2021), no de los meses
   de validación; `cf01` (y con él `cf01_m25`) sí se diseñó mirando 201908 y 201909.
5. Los pliegues de búsqueda entrenan con 2 y 3 meses, y el catálogo final con 4: lo elegido puede no ser lo mejor para
   4. La condición 3 lo mide en los pliegues de 4 y 5 meses.
6. La búsqueda entrena con una muestra uniforme y los brazos con M25: la escala de `min_data_in_leaf` es una
   equivalencia por cantidad de filas, no una igualdad.
7. La regla mide solo ruido de semillas (y del sorteo de filas de M25), no de meses (§ 35).

### 8. Efecto detectable

Con `evaluacion.pliegues.potencia` (solo ruido de semillas, sin el veto), para un efecto verdadero δ por mes:

- Condición 1 (cuatro pliegues): `potencia(δ, σ_S)`. 50 % con δ = 0,50·σ_S; 80 % con δ = 0,67·σ_S.
- Condición 3 (dos pliegues): `potencia(δ, σ_fuera, pliegues=2)`. 50 % con δ = 1,00·σ_fuera; 80 % con
  δ = 1,34·σ_fuera. Si los pliegues tuvieran el mismo ruido y fueran independientes, σ_fuera ≈ σ_S/√2 y el 80 % pide
  δ ≈ 0,95·σ_S: **un efecto ≈ 40 % mayor que el que detecta la regla de cuatro pliegues**.

Con σ_S = 4,93 M (§ 40): condición 1, 50 % con 2,46 M por mes, 80 % con 3,31 M; +5 M por mes, 99 %. σ_fuera se
calcula con las predicciones del pool de `cf01_m25` antes de puntuar ningún brazo y se escribe en el § 41.

### 9. Relación con `variables-de-tendencia-y-evento`

- **Resultado (4-dic, § 38): no adoptó ningún bloque**, y R02 cambió la referencia a `cf01_m25`.
- **Orden:** la búsqueda (etapas 2 y 3) empieza después de que ese cambio escribió su resultado. Si adoptó un bloque,
  la referencia de este cambio es ese catálogo (con su pool y su σ nuevos) y los brazos se llaman con su nombre; los
  hiperparámetros se buscan con las variables que van a quedar (`feature_fraction` depende de cuántas hay).
- **Si se midieron contra la misma referencia y pasan uno de cada cambio:** primero se adoptan las variables (orden de
  `docs/MEJORAS.md`; los hiperparámetros dependen de las variables y no al revés). La configuración se **vuelve a
  medir encima**: el catálogo con las variables adoptadas y esos hiperparámetros, como un brazo, contra la referencia
  nueva, con las tres condiciones. La búsqueda no se repite: la configuración queda congelada.
- La etapa 1 (diagnóstico) puede correr antes: no define nada.

### 10. Tiempo de la corrida mensual

El peor caso del espacio (20 modelos de 3.000 árboles y 255 hojas) se estima en ≈ 220 s de inferencia del binario
contra 17 s: mes de ≈ 340 s, **sobran ≈ 560 s**. Con el brazo adoptado se fabrica el catálogo completo (binario nuevo,
multiclase de siempre) y se corre `scripts/control_de_tiempo.py --limite 900` en 202001 y 202006; `sobra_s` va a
`docs/tiempos.md`. Es una medición de tiempo: no elige nada. Si no entra, no se adopta.

### 11. Código (corto, para explicar a mano)

- `experimentos/h01_rondas.py`: `curva(modelos, X, es_baja2, clientes, grilla)` (puntajes crudos acumulados →
  M por k) y `elegir_k(curvas)`. Sirve a las etapas 1, 2 y al final de la 3 (un archivo de resultados por etapa:
  `h01_rondas_existentes.json`, `h01_rondas_largas.json`, `h01_rondas_elegida.json`, porque corren en VMs distintas).
- `experimentos/h01_busqueda.py`: `muestra(filas, 0.10, semilla)`, `objetivo(trial)` (≈ 30 líneas: parámetros,
  entrenar 3 semillas × 2 pliegues, curva, valor) y `main` (estudio, pruebas encoladas, tope de pruebas y de tiempo,
  copia del estudio). Resultado: `resultados/h01_busqueda_estudio.json` con todas las pruebas y el sha256 del estudio.
- `evaluacion/pliegues.py`: `regla` devuelve además la condición 3 cuando recibe los pliegues de confirmación.
- Catálogo: campo `hiperparametros_de` por estrategia (`sin búsqueda`, `curva de rondas` o `búsqueda` con el número de
  prueba, los meses de búsqueda y el resumen que lo respalda); `derivar` arma `cf01_m25_hr` y `cf01_m25_hb` desde los
  resultados versionados (y falla si la etapa dijo «no hay brazo»).
- `requirements.txt`: Optuna con versión fijada, comentado «solo para la búsqueda».

### 12. Presupuesto de cómputo

| Paso | VM-hora |
| --- | --- |
| Etapa 1 (curva sobre modelos existentes) | 0,5 |
| Etapa 2 (curva larga de `cf01_m25`) | 1,25 |
| Etapa 3 (estudio, tope de 4 h, y rondas de la elegida) | 5 |
| Fabricar H1 y H2 en los cuatro pliegues (según k\*: 300 → 3.000 rondas) | 2 – 18 |
| Evaluación y σ_fuera | 1,5 |
| Si se adopta: catálogo completo, control de tiempo y referencia nueva | 2 + 5 |

Total sin adopción: **10 a 26 VM-hora (≈ US$ 6 a 14)**; tope declarado de **30 VM-hora**. Hasta 4 VMs a la vez.

## Risks / Trade-offs

- **La condición 3 baja la potencia** → un efecto real moderado puede no confirmarse. Se acepta: la alternativa es una
  confirmación que no confirma.
- **La muestra del 10 % engaña al estudio** → brazo peor, rechazado por la confirmación; se pierde el cómputo, no la
  validez.
- **TPE con ruido** (3 semillas, dos meses) → puede perseguir ruido; por eso hay una sola configuración confirmada y no
  se itera.
- **Muchas rondas** → fabricar los brazos puede llevar hasta 18 VM-hora; el tope de 3.000 rondas lo acota.
- **Estudio retomado** → no es bit a bit igual al de una corrida sin cortes (el muestreador reinicia su azar); lo que
  queda versionado es el estudio que se usó, con su sha256.
- **Ningún brazo pasa** → resultado válido; `cf01_m25` queda con 300 rondas y se registra.

## Migration Plan

1. `regla-de-mejora-con-pliegues` en `main`, § 36 escrito y resultado de `variables-de-tendencia-y-evento`. 2.
Protocolo H01. 3. Código y pruebas; revisión. 4. Etapas 1, 2 y 3 en la VM. 5. Los dos brazos escritos en el protocolo
(configuración congelada) **antes** de fabricarlos. 6. Confirmación. 7. Resultados y filas de `docs/MEJORAS.md`. Vuelta
atrás: un catálogo sin `hiperparametros_de` se comporta como hoy.

## Open Questions

- ~~σ_S, σ_d y R_d~~: los de R02 (§ 40). σ_fuera: tarea 7.1.
- ~~Si `variables-de-tendencia-y-evento` adopta un bloque~~: no adoptó ninguno (§ 38).
