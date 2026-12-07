# Design

## Context

La propuesta (`proposal.md`) lista ocho candidatas y pide elegir una o dos. Lo que hay hoy para medirlas:

- **La referencia y su ruido ya están medidos y guardados.** R02 (`docs/PLAN_PRUEBAS.md` § 39 y § 40) dejó en el bucket,
  por pliegue, los 80 binarios de `cf01_m25` (sus 20 semillas del catálogo y las 60 del pool) y los 20 de
  `cf01_m25_s2` (la misma receta con las semillas nuevas 20261224–20261243, la fila 0b), en
  `gs://…/r02/pliegues/<mes>/<catálogo>/`, y escribió σ_S = 4,93 M, los σ_d y los R_d
  (`resultados/r02_pliegues_etapa1.json`). Medir un brazo nuevo contra `cf01_m25` no necesita volver a entrenar la
  referencia.
- **El multiclase de `cf01_m25` ya se calcula cada mes** en la corrida (es la alternativa, 58–59 s del mes en
  `docs/tiempos.md`) y nunca pasó por la regla de pliegues (`docs/MEJORAS.md`, Sección 3, «lo que queda escrito sin
  medir»).
- `experimentos/r01_pliegues.py` puntúa solo binarios de un catálogo; `scripts/r01_vm.sh` fabrica solo con
  `--objetivo binary`. Las variables se definen una sola vez (`features.py`: `crear_src` para la fábrica y el
  reajuste, `etapas/features.py` para la corrida) y el catálogo declara lo que cambia (`tratamiento`, `limpieza`,
  `relleno`, `variables.bloques`).

Restricciones: solo 2019 y la regla del § 35 con la referencia `cf01_m25` (201910 bloqueado, 2020 nunca para elegir);
900 s por mes; código corto y explicable a mano (examen individual sin conexión); a lo sumo ≈ 12 horas de VM.

## Goals / Non-Goals

**Goals:**

- Elegir dos candidatas con su porqué y medirlas con una sola corrida de VMs, declarada antes en el § 45.
- Decidir entre los rangos de cero fijo y `correccion-por-inflacion` (paso 8 de `docs/MEJORAS.md` § Orden planeado).
- Dejar todo listo para correr: catálogos, código, pruebas, script de la VM y verificador.

**Non-Goals:**

- Correr las VMs, adoptar algo o cambiar el catálogo de la corrida (`catalogo.ACTIVO`). Adoptar un brazo es otro
  cambio, con su corte, su control de tiempo y su ensayo, como `activar-cf01-m25`.
- Una estrategia de tipo «combinación» en el catálogo y la corrida: se agrega al adoptar (decisión 9).
- Medir el corte (la hipótesis del § 36 sobre el máximo de la curva), el umbral sobre probabilidad calibrada o la
  «regla del margen»: la métrica de banda no ve un cambio de corte por construcción; es otra medición declarada.

## Decisions

### 1. Las dos candidatas: el binario combinado por rangos con un segundo modelo distinto

Las dos son la misma forma, **el ensamble por rango de dos modelos distintos**, con distinto segundo modelo:

- **`rango_bm` (E04 del § 4): binario + multiclase.** score = ½·rango(binario) + ½·rango(P(BAJA+2) del multiclase).
- **`rango_bz` (E03 en forma de ensamble): binario + binario con montos en rango de cero fijo.**
  score = ½·rango(binario) + ½·rango(binario con montos en rango de cero fijo, decisión 4).

En los dos, «binario» es `cf01_m25_s2` (la receta de `cf01_m25` con las semillas nuevas, ya en el bucket) y el segundo
modelo usa **las mismas 20 semillas**.

Por qué estas dos, con la evidencia que cita la propuesta:

- **La única familia con evidencia a favor es «modelos distintos combinados».** En autoresearch, cambiar la función
  objetivo nunca se mantuvo (multiclase sola −5,83 a −7,48 M, lambdarank −10,53 M), forzar el balance empeoró siempre,
  y más semillas del mismo modelo nunca subieron la media; lo que sumó fueron ensambles de modelos distintos (media
  geométrica de un solo-BAJA+2 y uno como el baseline, +1,19 M; promedio de percentiles de 5 modelos distintos,
  +1,02 M; **promediar 50/50 los rangos del modelo vigente y uno igual con montos en percentil, +3,94 M**, la cifra
  más alta de la lista). E01 (§ 5) dio el multiclase por encima del binario en 201908 (+5,8 M) y empatado en 201909
  (+0,4 M), con el AUC a favor del binario: ordenan distinto, que es lo que un ensamble aprovecha.
- **Costo.** `rango_bm` no agrega nada a la corrida (los dos modelos ya se puntúan cada mes) ni al entrenamiento del
  catálogo; medirlo pide solo el multiclase en los cuatro pliegues (80 modelos). `rango_bz` pide 80 binarios.
  Referencia, pool y fila 0b ya están (decisión 7).
- **Es el multiclase que ya existe.** Medirlo combinado lee de paso el multiclase solo, la alternativa que nunca pasó
  por la regla (descriptivo, decisión 6).

Las que no:

| Candidata | Por qué no ahora |
| --- | --- |
| Segunda etapa del 1.º puesto | Los resultados del grupo Ensambles están solo en el video (no revisado; la propuesta pide verlos antes). Pide predicciones fuera de muestra (entrenar dos veces por pliegue) y canaritos: la candidata más cara y más larga de explicar. Además reordena una franja y la métrica de banda la diluye (`backlog.md`: medirla por captura en la franja) |
| Multiclase con BAJA+1 y BAJA+2 distinto | E02 no lo adoptó; en autoresearch cambiar el objetivo nunca se mantuvo |
| Un modelo por profundidad de historia | Se decide con `modelo-de-respaldo` (la propuesta lo pide); en los pliegues casi todos los clientes tienen lag 2 (la historia empieza en 201901 y el train en 201903) |
| Rangos de cero fijo **reemplazando** los montos | Evidencia en contra: autoresearch −3,10 a −12,20 M en cuatro de cuatro corridas; inflacion2 no le ganó a no corregir. Se lee igual, gratis, como descriptivo (el segundo modelo de `rango_bz` es eso) |
| Ensamble por rango de 20+ semillas | Más semillas del mismo modelo nunca subieron la media. El promedio de rangos por semilla se lee gratis como descriptivo |
| Submuestreo por semilla | Ya es `cf01_m25` (M01) |
| Corte por meseta / umbral calibrado | No cambian el orden: la métrica de banda no los ve. Es la medición del corte, aparte |

### 2. Rangos con peso ½, fijo de antemano

rango(x)ᵢ = (posición de xᵢ en el mes, de menor a mayor, con empates promediados) / n, en (0, 1]
(`scipy.stats.rankdata(x, "average") / n`). El score combinado se ordena con `evaluacion.ganancia.orden`, como
cualquier score (a igual valor, cliente ascendente).

- **Por qué rangos y no probabilidades.** El binario da P(BAJA+1 ∪ BAJA+2) y el multiclase P(BAJA+2): están en escalas
  distintas (el multiclase da del orden de la mitad), y promediarlas le daría más peso al de mayor escala. El rango los
  pone en la misma escala. `rango_bz` usa rangos aunque sus dos modelos den la misma probabilidad, para que los dos
  brazos sean la misma operación.
- **Por qué ½ y no un peso elegido.** No queda un mes de 2019 libre para elegirlo: elegirlo con los pliegues sería
  elegir con los meses que miden. ½ es lo que usaron E04 (§ 4) y autoresearch.
- **Por qué rango y no la media geométrica** (la otra que sumó en autoresearch): necesita probabilidades en la misma
  escala, y la del multiclase no lo está.

### 3. El segundo modelo con las semillas y las filas de la fila 0b

El multiclase de `rango_bm` es el de la receta de `cf01_m25` (todas las bajas y el 25 % de CONTINUA con peso 4, 300
rondas, mismos hiperparámetros) con las semillas 20261224–20261243: catálogo `cf01_m25_s2mc`. El binario con rangos es
`cf01_m25_z`, con las mismas semillas. Así:

- **Es la forma de producción.** En `cf01_m25` el binario y el multiclase comparten semillas; la corrida combinaría
  esos dos.
- **Mismas filas.** La muestra de CONTINUA depende solo de la clase y de la semilla (`fabrica.muestra_continua`), así
  que con la misma semilla el multiclase y el binario de cero fijo entrenan **con las mismas filas** que el binario de
  la fila 0b. Se comprueba con la huella que la fábrica anota (`muestra.sha256_filas`): control `mismas_filas`.
- **Ninguna semilla elegida.** Son las de R02, que nadie eligió por su resultado (§ 39, punto 4); ningún catálogo las
  usó para un multiclase ni con rangos.

*Alternativa descartada:* combinar con el multiclase de las semillas del catálogo (20261124–20261143): son las del
ensamble elegido por ser el mejor de nueve en R01 (efecto de selección, § 40).

### 4. Rango de cero fijo: `variables.escala` en el catálogo, una sola definición

`features.escalar(con, src, destino, escala)`: con `escala = "rango_cero_fijo"`, cada **monto** (columna cuyo nombre empieza
con `m`, `Visa_m` o `Master_m`: 73 de las 152) se reemplaza, **antes de lags y deltas**, por

    signo(x) · cume_dist() OVER (PARTITION BY foto_mes, signo(x) ORDER BY |x|)

o sea: positivos en (0, 1] (el mayor del mes vale 1), negativos en [−1, 0) (el más negativo vale −1), el cero queda 0
y el faltante queda faltante. Lags y deltas se calculan sobre el rango (como Abregú, 3.º de la Primera). Es la regla
del `backlog.md` (P2, «ranks con cero fijo»), en una ventana por columna.

- **Dónde.** Un paso más en la cadena de siempre: `src_tratada` → `src_limpia` → `src_rellena` → **`src_escalada`** →
  `src` (razones). En `features.crear_src` (fábrica, evaluación, reajuste) y en `etapas/features.py` (corrida), con
  la misma función, `features.escalar`. Sin escala, `src_escalada` es `SELECT * FROM src_rellena`: la consulta de
  siempre.
- **Cómo, y por qué así.** Una consulta angosta por monto (cliente, mes y su rango) y después una sola consulta que
  reemplaza los 73 montos uniéndolas por cliente y mes. Medido el 6-dic en la Mac con datos sintéticos de 11 meses ×
  150 mil clientes × 155 columnas: **12 s**. Las alternativas, con los mismos datos: las 73 ventanas en un solo
  `SELECT * REPLACE`, 81 s (DuckDB ordena la fila entera una vez por ventana); pasar a formato largo y volver a ancho
  con `PIVOT`, 194 s.
- **Qué lo declara.** `variables.escala` del catálogo, al lado de `variables.bloques`: ya viaja de la preparación de la
  carpeta a la corrida (`preparar_ejecucion` copia `variables` al entorno). Un valor desconocido es un error
  (`features.comprobar_escala`), al derivar, al fabricar y en la corrida.
- **Sin fuga.** El rango de un mes usa solo los clientes de ese mes: no mira otros meses, ni posteriores ni anteriores.
- **Nombres iguales.** Las variables se llaman igual; por eso la evaluación agrega la escala a la clave de su caché de
  variables (si no, el brazo de cero fijo se puntuaría con los montos nominales) y la fábrica la escribe en su informe
  y en el manifiesto.

### 5. Decisión: rangos de cero fijo acá; `correccion-por-inflacion` se archiva sin implementar

`docs/MEJORAS.md` (paso 8) pide elegir acá entre los dos. **Se mide el rango de cero fijo, en este cambio**, en su
forma con mejor evidencia (segundo modelo de un ensamble, `rango_bz`) y, como descripción, en la de reemplazo.
Lo que proponía `correccion-por-inflacion` además se descarta con la evidencia de su propia propuesta:

- **IPC:** inflacion2, unos 8 M menos que no corregir (lo peor que probaron); Inflación_1, no mejora; 0 de 27
  sobrevivientes de la Primera usaron IPC o mediana (2 de 39 muertos), contra 16 de 27 con rango de cero fijo
  (`backlog.md`, «Lo que ningún sobreviviente hizo»). Además pide un dato externo por mes y una regla para cuando falta.
- **División por la mediana del mes:** inflacion2, no le ganó a no corregir; autoresearch, −2,05 M.
- **Percentil como complemento** (agregado al nominal): autoresearch, +0,37 M, del orden del ruido.

Por eso, después de EP01, `correccion-por-inflacion` **se archiva sin implementar** (paso 10), citando esa evidencia y
el resultado de EP01, sea cual sea: si `rango_bz` mejora, el rango de cero fijo entra por la adopción de este cambio;
si no, no queda variante con evidencia a favor. Si el equipo quiere medir IPC igual, es otra medición declarada.

**Límite que no se arregla:** en los pliegues, entre el train y el mes validado hay de 2 a 6 meses; en la corrida, el
catálogo (train 201903–201906) puntúa hasta 202108, 26 meses después. El beneficio principal de corregir la deriva
en pesos casi no se ve en 2019, y 2020 no se puede usar para elegir. Un «no mejora» de `rango_bz` quiere decir «no
mejora en 2019», no «no sirve en 2021».

### 6. Lecturas descriptivas, gratis con los mismos modelos

No entran en la regla ni son adoptables:

- `multiclase`: P(BAJA+2) del multiclase solo (la alternativa de la corrida, nunca medida con pliegues).
- `cero_fijo`: el binario de rangos solo (E03 en forma de reemplazo).
- `rango_de_semillas`: el binario de la fila 0b con el promedio de los rangos de cada semilla en vez del promedio de
  probabilidades (la candidata «ensamble por rango de 20+ semillas»).
- **Referencia de 40, R40_d**: la media de M_d sobre ensambles de **40** semillas del pool (los 40 primeros de cada
  permutación del mismo sorteo). Un brazo combina 40 modelos; S40 = Σ_d (M_d(brazo) − R40_d) dice si el segundo
  modelo agrega más que 20 semillas más del mismo binario.
- Lectura pareada de cada brazo contra la fila 0b (mismo binario, mismas semillas): lo que agrega el segundo modelo.

### 7. Sin etapa 1: se reutiliza R02, con controles

La referencia, el pool y la fila 0b son los modelos de R02 (`gs://…/r02/pliegues/`); solo se leen. Controles que
detienen la medición si fallan:

- `nulo_igual_a_la_etapa_1`: σ_d, σ_S y R_d recalculados son los de `resultados/r02_pliegues_etapa1.json`;
- `igual_a_r02`: la métrica por pliegue de la fila 0 (`cf01_m25`) y de la fila 0b (`cf01_m25_s2`) es la de
  `resultados/r02_pliegues.json` (tolerancia relativa 1e-9);
- `semillas_del_protocolo`: referencia y pool en su orden; fila 0b y segundos modelos con las 20 nuevas;
- `mismas_filas`: por semilla, la huella de las filas de cada segundo modelo es la del binario de la fila 0b;
- clientes y clase iguales en todos los catálogos de un pliegue; train del pliegue (`pliegues.comprobar_ventana`) y
  sha256 de cada modelo contra el manifiesto de su carpeta (como R01).

La compuerta de siempre: si la fila 0 o la 0b quedan fuera de ±2·σ_S, ningún brazo es adoptable (en R02 quedaron
adentro; con los mismos modelos tienen que dar lo mismo).

### 8. Código: `experimentos/ep01_podio.py` sobre las funciones de R01

Un módulo nuevo y corto, en vez de otra opción más en `r01_pliegues.py` (que ya tiene referencia, fila 0b,
descriptivos y condicionados): EP01 no puntúa catálogos sino combinaciones de catálogos. Reutiliza de
`r01_pliegues`: `puntajes` (que gana `objetivo` y la escala del manifiesto en la clave de su caché),
`verificar_modelos`, `semillas`, `lectura` y `nulo_de_la_etapa_1`; de `pliegues`: `ganancia_banda`, `ruido_nulo` y
`regla`. R01 y R02 dan lo mismo que antes (sus pruebas no cambian).

`scripts/ep01_vm.sh`: `brazo <catálogo>` fabrica con `scripts/r01_vm.sh brazos` (que gana `R01_OBJETIVO`, por defecto
`binary`, y pregunta por los modelos publicados **del objetivo que fabrica**) en `gs://…/ep01/pliegues/`; `evaluar`
baja las carpetas de R02 y de EP01 y corre `ep01_podio`. `scripts/verificar_ep01.py` comprueba el § 45 contra las
constantes del código y, cuando exista el resumen, el § 46 y la fila de `docs/MEJORAS.md`.

### 9. Si un brazo se adopta (otro cambio)

- **`rango_bm`:** una estrategia de tipo combinación en el catálogo, con los modelos publicados de `cf01_m25` (sus 20
  semillas de cada objetivo): no se entrena nada. La corrida y el reporte ya admiten N estrategias (`n-estrategias`);
  falta el tipo «combinación» (lee los scores de otras dos estrategias). Tiempo: dos rangos de ≈ 150–200 mil números,
  menos de 1 s.
- **`rango_bz`:** además, 20 binarios con rangos fabricados con las semillas del catálogo, y la corrida calcula las
  variables dos veces (nominal y con rangos). Tiempo: la etapa `features` (13–17 s) más la escala (≈ 12 s cada 1,65
  millones de filas en la Mac; la historia hasta 202108 tiene ≈ 4,5 millones: del orden de 35 s), y la inferencia de
  un binario (≈ 17 s); el mes más largo de `cf01_m25` deja 770 s de los 900 (`docs/tiempos.md`).
- **Política de corte de los dos:** fracción de clientes elegida con el procedimiento del § 13–15 (MVE con 201908 y
  201909) sobre el score combinado de los modelos publicados, como todo catálogo. Un umbral de probabilidad no aplica:
  el score es un rango.
- El cambio que adopte repite cortes, `scripts/control_de_tiempo.py` (mes más largo y cuánto sobra) y el ensayo
  202001–202006, sin comparar ganancias de 2020.

## Risks / Trade-offs

- **[Más modelos, no modelo distinto]** Un brazo promedia 40 modelos y la referencia 20: puede ganar por tamaño.
  → R40 y S40 (decisión 6). Para `rango_bz`, que agrega 20 modelos a la corrida, la recomendación de adoptarlo exige
  además S40 > 0 (§ 45); para `rango_bm`, que no agrega nada, S40 es descriptivo.
- **[Ruido del brazo distinto del pool]** El brazo promedia 40 modelos: su ruido de semillas debería ser menor que el de
  un ensamble de 20, y la regla, conservadora. No se mide.
- **[Brazos acoplados]** Los dos comparten el binario de la fila 0b: si esas semillas tienen suerte en un pliegue, se
  mueven juntos. La fila 0b (+0,50 M en R02) y la lectura pareada están para verlo.
- **[Meses ya mirados]** Es la cuarta lectura de 201908 y 201909 y la tercera de 201906 y 201907. Las candidatas no se
  eligieron mirando estos pliegues (la evidencia es de autoresearch, E01 y la Primera), pero la banda y la regla sí
  se fijaron con ellos.
- **[Deriva de largo plazo]** Decisión 5, último párrafo.
- **[Escala y tiempo]** La ventana de rangos ordena cada monto por mes sobre toda la historia; en la corrida la
  historia crece. Se mide antes de adoptar; para medir acá alcanza con que la fábrica entre en la VM.

## Open Questions

- Ninguna que bloquee la corrida. El tipo «combinación» de estrategia, su lugar en el reporte y en el tablero, y si la
  alternativa sigue siendo el multiclase solo, se deciden al adoptar.
