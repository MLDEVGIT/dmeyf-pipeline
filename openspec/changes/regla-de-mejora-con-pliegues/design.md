# Design

## Context

Motivo y evidencia: `proposal.md` § Why. Estado del código que condiciona el diseño:

- `evaluacion/particiones.py` permite la clase de 201903–201906 (train) y 201908–201909 (desarrollo). 201907 no tiene
  clase: el target versión 2 (`RUTAS.target_2019_v2`, de `experimentos/tc01_target_2019.py`) no lo incluye, y su
  sha256 está escrito en los catálogos, así que ese archivo no puede cambiar.
- `entrenamiento/fabrica.py` ya acepta `--meses` y `--modelos`, y es determinista y reanudable. No sabe entrenar un
  solo objetivo ni semillas que no estén en el catálogo, y con `--subir` copia a `catalogo/<nombre>/` del bucket.
- `fabrica.vista_features(con, meses, …)` lee la historia `WHERE foto_mes <= max(meses)` y calcula ahí la máscara de
  rotas (`calidad.detectar_historia`: cada mes contra los anteriores), `sql_tratada` (ventana hacia atrás),
  `sql_limpieza`, `sql_rellena` y los lags. Todo mira hacia atrás.
- Lo que un catálogo aprende del train y lleva escrito: `relleno` (I01: variables con ≤ 95 % de faltantes y medianas
  de 201903–201906) y `baja3.meses` (P03: 201903–201905, por el horizonte de train 201903–201906).
- Los modelos de los nueve brazos y de `cf01` están en el bucket solo para train 201903–201906.

## Goals / Non-Goals

**Goals:**
- Una medición con cuatro meses, sin corte por brazo y con el ruido de semillas medido, en código corto que se pueda
  explicar a mano.
- Que ninguna fuga dependa de la disciplina de quien corre: los candados están en código y tienen prueba.
- Dejar todo listo para correr y **no correr nada**: el código se revisa antes.

**Non-Goals:**
- No se cambia la elección del corte del catálogo de la clase (§ 13–15): la banda es para medir, no para enviar.
- No se mide el ruido entre meses (no hay cómo con cuatro meses que se pisan): lo dicen los pliegues, uno por uno.
- No se toca la corrida mensual ni `cf01`.
- No se borra `evaluacion/regla_mejora.py`: sus resultados son historia y sus pruebas siguen.

## Decisions

### 1. Pliegues: constantes en `evaluacion/pliegues.py`, permiso en `particiones.py`

`VALIDACION = (201906, 201907, 201908, 201909)`; `train_de(d)` = 201903 … d − 2. `comprobar_ventana(train, d)` exige
que d esté en `VALIDACION` y que el train sea **exactamente** `train_de(d)` (no solo t + 2 ≤ d: el protocolo fija la
ventana, y una ventana más corta sería otro experimento). `particiones.PERMITIDOS_DESARROLLO` suma 201907;
`ENTRENAMIENTO` y `DESARROLLO` no cambian (son los del catálogo de la clase y los usan los experimentos viejos).
201910 sigue fuera de `PERMITIDOS_DESARROLLO`: `leer_target` lo rechaza como hoy.

*Alternativa descartada:* cambiar `ENTRENAMIENTO` a 201903–201907. Cambiaría el default de la fábrica y los modelos
de todos los catálogos.

### 2. La clase de 201907 va en un archivo aparte

`experimentos/tc04_target_201907.py` escribe `RUTAS.target_2019_jul` (`DMEYF_TARGET_2019_JUL`) con la regla versión 2
(`evaluacion/target.py`, las dos implementaciones contrastadas y la cobertura contra la historia, como TC01).
`particiones.rutas_target(rutas, meses)` devuelve el archivo de siempre y, si se pide 201907, también este;
`leer_target` acepta una lista de archivos. `tc01_target_2019.py` pasa a nombrar sus meses
(`ENTRENAMIENTO + DESARROLLO`) en vez de `PERMITIDOS_DESARROLLO`, para que su archivo y su sha256 no cambien.

La clase de 201907 necesita la presencia en 201908 y 201909; como train del pliegue de 201909 cumple t + 2 ≤ d.

*Alternativa descartada:* rehacer el target versión 2 con 201907 adentro. Cambia el sha256 que comprueban la fábrica y
todos los catálogos publicados.

### 3. Fugas revisadas, una por una

| Riesgo | Qué pasa en el código | Candado o prueba |
| --- | --- | --- |
| Clase del train más allá de d | la clase de t usa t+1 y t+2; con t ≤ d − 2 llega a d | `comprobar_ventana`; prueba |
| Modelo entrenado con otra ventana que la del pliegue | el manifiesto guarda `fabrica.meses`; R01 lo compara con `train_de(d)` antes de leer la clase; sin el campo, error | prueba |
| Variables de d con meses posteriores | R01 calcula cada mes de validación en una conexión propia con `meses=(d,)`: la historia se corta en d | prueba de causalidad: las variables de un mes no cambian al agregar meses posteriores |
| Variables del train con meses posteriores | la fábrica corta la historia en `max(meses)` | misma prueba |
| Máscara de rotas | `detectar_historia`: mes contra anteriores | misma prueba (con una variable rota en un mes posterior) |
| «Último valor», limpieza, relleno por cliente | ventanas `PRECEDING`; el cierre de trimestre usa el mes calendario anterior | misma prueba |
| Relleno aprendido del train (I1, I2) | `fabrica.adaptar_a_meses` lo vuelve a aprender con `catalogo.relleno_de_train(…, meses=train)`; la validación usa el del manifiesto del pliegue | prueba |
| BAJA+3 con etiqueta más allá del horizonte | `adaptar_a_meses` deja solo los meses con m + 3 ≤ último de train + 2; `cargar_baja3` ya lo comprueba contra el train | prueba |
| Modelos de otra ventana reanudados en la carpeta del pliegue | `fabrica.comprobar_carpeta` (marca de ventana) | prueba |
| Bins de LightGBM | el `Dataset` se construye con las filas del train del pliegue | por construcción |
| 201910 | fuera de `VALIDACION` y de `PERMITIDOS_DESARROLLO` | pruebas |

Lo que **no** se puede cerrar y queda escrito como limitación: los hiperparámetros, las 300 rondas, los umbrales de
calidad (calibrados con todo 2019), las listas de limpieza de L01 y el **diseño mismo de los nueve brazos** se
decidieron mirando 2019 completo o, peor, mirando 201908 y 201909. Es igual para la referencia y para el brazo en lo
primero; en lo último, los pliegues de 201908 y 201909 ya fueron vistos para estos brazos, y solo 201906 y 201907 son
nuevos.

### 4. Métrica: promedio de la curva en la banda 2,0 %–3,5 %, todos los envíos

`ganancia_banda(score, es_baja2, clientes)` = media de G(k) para k desde ⌈0,020·n⌉ hasta ⌈0,035·n⌉, los dos incluidos
(G de `evaluacion/ganancia.curva`, con su orden y desempate). El ensamble es la media de probabilidades.

- **Todos los k y no la grilla de 0,025 %** (lo propuesto): es el límite de promediar sobre la grilla, no depende de
  ella y son dos líneas. Con ≈ 130.000 clientes la banda tiene ≈ 2.000 envíos.
- **Sin ventana de suavizado:** la banda ya es un promedio cuatro veces más ancho que la ventana de 501 envíos.
- **Peso uniforme:** cualquier otro peso habría que justificarlo con los mismos datos.
- **Limitación, escrita en el protocolo:** la banda se eligió después de ver que los cortes de todos los brazos
  cayeron entre 2,325 % y 3,30 %. Un brazo cuyo óptimo quede fuera de la banda sale perjudicado.

### 5. Ruido nulo y referencia

`ruido_nulo(P, meta)`: `P[d]` es la matriz 60 × clientes del binario de referencia en el pliegue d. Se repite 1.000
veces (generador con semilla fija): permutar las 60 semillas, tomar las 20 primeras (A) y las 20 siguientes (B), las
**mismas** en los cuatro pliegues (un brazo también usa las mismas 20 semillas en los cuatro), y calcular la métrica de
los dos ensambles en cada pliegue. De ahí:

- `sigma[d]` = desvío de M_d(A) − M_d(B); `sigma_suma` = desvío de Σ_d (M_d(A) − M_d(B));
- `referencia[d]` = media de M_d sobre los 2.000 ensambles de 20.

**Por qué la referencia es esa media y no el ensamble de las 20 semillas de `cf01`** (refinamiento del diseño
pedido): el defecto que se quiere corregir es que todos los brazos se restan del mismo número afortunado o
desafortunado. La media de muchos ensambles de 20 tiene el mismo tamaño de ensamble que el brazo (un ensamble de 60
ganaría más por ser más grande, y sesgaría en contra del brazo) y un tercio de la varianza de uno solo.

**Cuánto ruido tiene la diferencia brazo − referencia.** Sea σ₁² la varianza por semillas de la métrica de un
ensamble de 20. Entonces σ_nulo² = 2·σ₁² (dos ensambles independientes). La media sobre los subconjuntos de 20 de un
pool de 60 tiene varianza ≈ σ₁²·20/60 (para un estadístico aproximadamente lineal en las semillas). Si el brazo tiene
el mismo ruido que la referencia: Var(brazo − referencia) ≈ σ₁²·(1 + 1/3), o sea **desvío ≈ σ_nulo·√(2/3) ≈ 0,82·σ_nulo**.

**Límites, escritos:** es solo ruido de semillas de entrenamiento, no de meses; el pool es finito (60: el desvío
estimado tiene un error relativo de ≈ 9 %); el brazo puede tener más ruido que la referencia (M25 sortea además las
filas) y eso no se mide.

*Alternativa descartada:* bootstrap de clientes del mes. Mide otra cosa (ruido de muestreo de clientes con el modelo
fijo) y no el que hace que dos entrenamientos iguales den distinto.

### 6. Regla: una constante, K = 2

`regla(brazo, nulo)` con Δ_d = M_d(brazo) − referencia[d] y S = Σ_d Δ_d:

1. S > 2·σ_suma, y
2. Δ_d ≥ −2·σ[d] en los cuatro pliegues.

Se informa siempre S y el intervalo S ± 2·σ_suma: la condición 1 es «el intervalo no toca el cero».

- **Por qué 2 y sobre σ_nulo** (como se pidió), sabiendo que el desvío real de S es ≈ 0,82·σ_suma: equivale a 2,45
  desvíos. Sin efecto y solo con ruido de semillas, un brazo pasa la condición 1 el 0,7 % de las veces; con nueve
  brazos, a lo sumo 6,4 % en total (suma de las nueve). El margen sobrante cubre a un brazo con hasta 5/3 de la
  varianza de la referencia. Es una sola constante para el umbral, el veto y el intervalo.
- **Por qué el veto por pliegue:** el patrón que se vio (gana en un mes, pierde en otro) es heterogeneidad entre
  meses, que σ_nulo no mide. El veto es la única parte de la regla que habla de meses.
- **Potencia** (solo ruido de semillas, sin el veto): para un efecto verdadero δ por pliegue,
  P(S > 2·σ_suma) = Φ((4·δ − 2·σ_suma) / (σ_suma·√(2/3))). Se calcula para δ = 5 M y 10 M cuando exista σ_suma
  (etapa 1) y se escribe **antes** de puntuar los brazos.

*Alternativas descartadas:* contar semillas a favor (mide semillas sueltas, no el ensamble); una prueba t entre
pliegues (cuatro pliegues que comparten train: 3 grados de libertad y dependencia; se informa la media y el desvío de
Δ_d como descripción, fuera de la regla).

### 7. Fábrica: una variante sin bifurcar el código

En `entrenamiento/fabrica.py`:

- `--objetivo binary|multiclass`: solo las estrategias de ese objetivo (`solo_objetivo`).
- `--semillas-extra N`: N modelos más por estrategia, con las semillas siguientes a la última y el archivo en la misma
  carpeta (`con_semillas_extra`). Para `cf01`: 20261144–20261183.
- `adaptar_a_meses(cat, meses)`: si la ventana no es `particiones.ENTRENAMIENTO`, recorta `baja3.meses` y `filas`
  (`particiones.meses_baja3_de`) y vuelve a aprender `relleno`. Con la ventana de siempre devuelve el catálogo tal cual.
- `manifiesto` escribe `fabrica.meses`.
- Con otra ventana, `--objetivo` o `--semillas-extra`, `--subir` es un error: no se pisa `catalogo/<nombre>/`. Los
  modelos de los pliegues van a `gs://<bucket>/pliegues/<mes>/` desde el script de la VM.
- `cargar_entrenamiento` y `cargar_baja3` leen la clase con `particiones.rutas_target`.
- `comprobar_carpeta`: una carpeta de modelos, una ventana. La fábrica reanuda lo que encuentra sin saber con qué
  meses se entrenó; con otra ventana deja una marca (`meses_de_train.json`) y rechaza una carpeta con otra marca o
  una sin marca que ya tenga esos modelos. Sin esto, relanzar en la carpeta equivocada daría un manifiesto que dice
  los meses del pliegue con modelos de otra ventana (agregado al implementar).

Sin ninguna opción nueva el camino es el de siempre (prueba: misma huella).

### 8. Re-evaluación de los nueve brazos

`cf01_m25`, `cf01_p05`, `cf01_p03`, `cf01_lt`, `cf01_ld`, `cf01_i1`, `cf01_i2`, `cf01_b3025`, `cf01_b305` (las filas
1 a 7 de `docs/MEJORAS.md` tienen nueve brazos, no ocho). Quedan fuera, declarado: `cf01_m50`, `cf01_m10` y `cf01_ltd`
(no son filas del registro).

- **Solo el binario** (la estrategia recomendada; el multiclase cuesta ≈ 3× y la regla no lo usa).
- **Pliegue 201908:** los modelos del bucket. R01 comprueba que el sha256 de los 20 es el del catálogo versionado.
- **Pliegues 201906, 201907 y 201909:** se entrenan (20 semillas por brazo y pliegue).
- **BAJA+3:** el brazo es el del catálogo (meses 201903–201905) recortado al horizonte de cada ventana: 201903;
  201903–201904; 201903–201905; 201903–201905. En el pliegue de 201909 el horizonte permitiría también 201906, pero
  esa etiqueta no existe (TC03 cubre 201903–201905) y no se agrega: el brazo queda un mes corto, en su contra.
- **I1 e I2:** el relleno se aprende por pliegue (decisión 3).
- **L01:** las listas son del catálogo (calendario); en los pliegues de 201906 y 201907 `cpagodeservicios` y
  `mpagodeservicios` quedan NULL en todo el train.
- **La forma más barata que sigue siendo honesta:** puntuar los nueve en los cuatro pliegues sin filtro intermedio.
  Filtrar por el pliegue de 201908 (gratis) sería elegir con un mes ya mirado. El costo es chico (decisión 9).
- **Expectativa escrita en el protocolo:** probablemente pase solo BAJA+3 a 0,5; posiblemente ninguno.

### 9. Cómputo en dos etapas (no se corre en este cambio)

Tiempos por semilla del binario en `n2-highmem-8`: 47 s con cuatro meses de train (medido, § 28 y § 34); con 2, 3 y 5
meses, ≈ 24, 35 y 59 s (inferido, proporcional a las filas).

- **Etapa 1 — referencia y ruido nulo: 1 VM, ≈ 3 h.** `cf01` con 40 semillas extra en los cuatro pliegues: 60 × (24 +
  35 + 59) s + 40 × 47 s ≈ 2,5 h de entrenamiento, más la cadena desde el crudo y la evaluación. Deja σ, la referencia
  y la potencia. Se escriben en el § 36 y se commitean antes de la etapa 2.
- **Etapa 2 — nueve brazos: 4 VMs en paralelo (el tope de la cuota), ≈ 2 h cada una, y ≈ 1 h de evaluación en una.**
  9 × 20 × 118 s ≈ 5,9 h de entrenamiento repartidas en (M25, P05, P03), (LT, LD), (I1, I2), (B3025, B305).
- Total ≈ 12 horas de VM. Cada VM sube sus modelos a `gs://<bucket>/pliegues/` y se borra al terminar.

`scripts/r01_vm.sh referencia | brazos <catálogos> | evaluar <brazos>`.

### 10. Experimento, resultado y verificación

`experimentos/r01_pliegues.py --modelos <dir>/pliegues [--brazos …]`: por pliegue lee el manifiesto de cada catálogo
en `<dir>/<mes>/`, aplica `comprobar_ventana`, calcula las variables del mes (una vez por combinación de tratamiento,
limpieza y relleno), predice el binario y guarda la matriz. Después: `ruido_nulo`, `potencia`, y por brazo
`ganancia_banda` y `regla`. Además, como control de que los datos y los modelos son los de siempre: en el pliegue de
201908, la ganancia del ensamble de las 20 primeras semillas de la referencia en el corte de `cf01` tiene que ser la
de `resultados/cf01_cortes.json`. Salida: `resultados/r01_pliegues.json`.

`scripts/verificar_r01.py`: (a) hoy, que las constantes del § 35 son las del código; (b) cuando exista el JSON, que las
cifras del § 36 y de la tabla nueva de `docs/MEJORAS.md` son las del JSON.

### 11. Enmiendas de la revisión del PR #37 (antes de cualquier corrida)

Donde este punto contradice las decisiones 5, 7, 9 o 10, vale este.

- **A. Pool disjunto.** Todos los brazos usan las semillas 20261124–20261143, que en el diseño original estaban dentro
  del pool de 60: el ruido del brazo quedaba correlacionado con parte de la referencia. Ahora el pool son 60 semillas
  que ningún brazo usa (20261144–20261203), entrenadas en los cuatro pliegues con `--semillas-extra 60` (el manifiesto
  de `cf01` en cada pliegue tiene 80 modelos: los 20 del catálogo y los 60 del pool). `cf01` con sus 20 se puntúa
  como un brazo (fila 0, control nulo). Para cada brazo se informa además, fuera de la regla, la diferencia contra
  `cf01` con las mismas semillas. `potencia` no cambia (el término sigue siendo 20/60). R01 exige que ninguna semilla
  de un brazo esté en el pool.
- **B. Brazos no elegibles, declarados.** `experimentos/r01_pliegues.NO_ELEGIBLES` = `cf01_ld` con sus pliegues
  contaminados (201906 y 201907) y el motivo. La regla se calcula igual; el resultado lleva `elegible` y `adoptable =
  mejora y elegible`. *Alternativa descartada:* excluir esos pliegues de la suma de `ld` (sería otra regla, con otro σ).
- **C. Una carpeta por catálogo y pliegue** (`pliegues/<mes>/<catálogo>/`, en la VM y en el bucket): el `rsync` de un
  catálogo no puede tocar los archivos de otro. Los modelos publicados de 201908 se bajan a una carpeta temporal y
  `catalogo.copiar_publicados` copia a la carpeta del pliegue **solo** los modelos de ese catálogo y objetivo, cada uno
  comprobado contra el sha256 del catálogo versionado; nunca un manifiesto del bucket. Si falta uno o no coincide,
  error (ya no «la fábrica entrena lo que falte»).
- **D. Integridad al puntuar.** `r01_pliegues.puntajes` comprueba el sha256 de cada archivo de modelo contra el del
  manifiesto de su carpeta (el manifiesto de la fábrica ya guarda el sha256 de todos, también de las semillas extra).
  La marca de la carpeta guarda meses, catálogo y sha256 del catálogo versionado, y se escribe para toda variante:
  relanzar en la carpeta de otro catálogo, con otra ventana o después de cambiar la receta se rechaza.
- **E. Etapa 1 por pliegue.** `r01_vm.sh referencia-pliegue <mes>` (una VM por pliegue) y `nulo` (baja los cuatro y
  calcula σ, referencias, potencia y la fila 0).
- **F. Fallas visibles.** `trap … ERR` escribe `== <hora> FALLO en la línea N (código C)`; `train_de` se asigna a una
  variable para que su falla corte el script. El script no borra ni apaga la VM.
- **G. Clase de 201907.** `leer_target` falla si se pide 201907 con un solo archivo, si un mes pedido sale de más de
  un archivo (el target versión 2 con filas de 201907) o si hay (cliente, mes) repetidos. R01 guarda el sha256 del
  archivo de 201907.

## Risks / Trade-offs

- [Los pliegues comparten meses de train y los de 201908 y 201909 ya se miraron] → se informa cada pliegue; el veto;
  la limitación queda en el protocolo. La regla no afirma significación entre meses.
- [Pliegues de 201906 y 201907 con 2 y 3 meses de train: un cambio puede rendir distinto que con 4 o 5] → se informa
  por pliegue; es el precio de tener cuatro meses.
- [La suma pesa más los meses con más BAJA+2] → es la ganancia en pesos, que es lo que se optimiza.
- [El brazo tiene más ruido que la referencia] → margen de 5/3 en la regla (decisión 6); queda escrito.
- [`bajar` falla en la VM porque al brazo le falta algún archivo en el bucket] → el script sigue y la fábrica entrena
  lo que falte; el sha256 contra el catálogo versionado detecta cualquier diferencia.
- [201907 como train cambia algo para los catálogos existentes] → no: `ENTRENAMIENTO` y el target versionado no
  cambian; hay prueba de huella.

## Migration Plan

Nada que migrar: los catálogos, los modelos publicados y la corrida no cambian. Si la regla nueva se descarta, se
borran los archivos nuevos y `PERMITIDOS_DESARROLLO` vuelve a no tener 201907.

## Open Questions

- Si algún brazo pasa, hay que fabricar su catálogo completo (y volver a elegir el corte con el procedimiento del
  § 13–15, repetir tiempo y ensayo): es otro cambio, y la regla «en orden, no en paralelo» de `docs/MEJORAS.md` sigue
  valiendo (el segundo que pase se vuelve a medir sobre el primero).
