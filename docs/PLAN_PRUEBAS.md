# Plan de pruebas

Actualizado el 24-nov-2026. Requisitos en `CONSIGNA.md`, ganancia en `GANANCIA.md`, propuestas en
`RELEVAMIENTO.md` § 2.5. **Todas las decisiones se toman con 201901–201912 (R1).**

## 1. Particiones y disponibilidad del target

`clase_ternaria` del mes *t* sale de la **lista de clientes** de *t+1* y *t+2*
(`entrenamiento/legado/03_construir_target.py`):

| Caso | Necesita |
|---|---|
| BAJA+1: ausente en *t+1* | lista de *t+1* |
| BAJA+2: presente en *t+1*, ausente en *t+2* | listas de *t+1* y *t+2* |
| CONTINUA: presente en *t+1* y en *t+2* | listas de *t+1* y *t+2* |

| Mes | Rol | Features (historia que usan) | Etiqueta usa la presencia en | Etiqueta con datos hasta 201912 |
|---|---|---|---|---|
| 201901–201902 | Sólo historia | 201901 sin lags; 201902 sin lag2 | 201902–201904 | Completa, no se usa |
| 201903–201906 | **Entrenamiento** | 201901–201905 | 201904–201908 | Completa |
| 201907 | **Hueco**: sólo historia para agosto/septiembre | — | 201908–201909 | Completa, **no se usa** (ver abajo) |
| 201908 | **Desarrollo** y elección de cortes | 201906–201907 | 201909–201910 | Completa |
| 201909 | **Desarrollo** y elección de cortes | 201907–201908 | 201910–201911 | Completa |
| 201910 | **Validación del quinto pliegue** y train del catálogo estático (desde el 7-dic, § 47; hasta entonces «evaluación final, una sola vez») | 201908–201909 | 201911–201912 | Completa; **reservada hasta el 7-dic** |
| 201911 | Pendiente | 201909–201910 | 201912–**202001** | Sólo BAJA+1 (ausentes en 201912). BAJA+2/CONTINUA necesitan 202001 |
| 201912 | Pendiente | 201910–201911 | **202001–202002** | Ninguna |

**Cuándo se conoce cada etiqueta y por qué julio no entra.** La etiqueta completa del mes *t* se
conoce recién cuando llega la lista de clientes de *t+2*:

| Etiqueta de | Se conoce completa al recibir | Disponible para predecir agosto (llega 201908)? | ¿Y septiembre (llega 201909)? |
|---|---|---|---|
| 201906 | 201908 | Sí | Sí |
| 201907 | 201909 | **No**: falta saber quién sigue en septiembre | Sí |
| 201908 | 201910 | No | No |

Dos razones para cortar el entrenamiento en 201906:
1. **Simulación de producción.** Cuando llega agosto, el último mes con etiqueta completa es
   junio. Entrenar con julio usaría información que en producción no existe todavía.
2. **Fuga hacia el desarrollo.** Una BAJA+2 de julio está presente en agosto y ausente en
   septiembre: es exactamente una BAJA+1 de agosto. Entrenar con julio le daría al modelo parte de
   la etiqueta de agosto.

En general, un mes de entrenamiento *t* sirve para evaluar el mes *d* sólo si *t + 2 ≤ d*.

**Para septiembre, cortar en 201906 es conservador.** Julio ya estaría disponible, pero se usa el
mismo modelo para los dos meses de desarrollo, para que el corte elegido entre ambos sea comparable.
Para la evaluación final en 201910 se reentrena con 201903–201908 (= 201910 − 2), como pide
Zulip 211210.

**Octubre y las listas de clientes.** Etiquetar agosto y septiembre usa las **listas** de clientes de
octubre y noviembre (sólo `numero_de_cliente`), no las features ni la etiqueta de octubre. "Reservar
octubre" significa que no se miran sus features, scores ni etiquetas hasta la evaluación final.

**Noviembre y diciembre.** La única información que completaría sus etiquetas es la presencia de
cada cliente en **202001** (noviembre) y **202001–202002** (diciembre). Esa presencia está en los
archivos de 2020, fuera del período autorizado por R1. Es la contradicción registrada en
`CONSIGNA.md` (la presentación valida en 201911 y testea en 201912). Mientras no se aclare:
noviembre y diciembre sólo aportan historia; la BAJA+1 de noviembre, que sí se puede calcular, no se
usa sola porque sesgaría la clase.

`evaluacion/particiones.py` aplica esto en código: `leer_target` rechaza cualquier mes fuera de
201903–201909 (hasta el 3-dic, fuera de 201903–201906 y 201908–201909), y hay una prueba unitaria que lo comprueba.

**Desde el 3-dic (§ 35), 201906 y 201907 también son meses de desarrollo y 201907 también es train**, cada uno en su
pliegue y siempre con t + 2 ≤ d: train 201903–201904 → 201906; 201903–201905 → 201907; 201903–201906 → 201908;
201903–201907 → 201909. La tabla de arriba describe el catálogo de la clase (`cf01`: train 201903–201906), que no
cambia. Julio como train de septiembre no contradice las dos razones de arriba: su etiqueta se conoce al recibir
201909. La clase de 201907 está en un archivo aparte (`experimentos/tc04_target_201907.py`). 201910 sigue reservado.

**Desde el 7-dic (decisión de Agustina, § 47; `docs/CONSIGNA.md`), 201910 deja de estar reservado.** Es la validación
de un quinto pliegue (train 201903–201908) y un mes de train del catálogo estático, que entrena con **201903–201910**
(`cf01_m25_t10`); su clase va en un archivo aparte, como la de 201907. La corrida reentrena con 201903…M−2. **No queda
ningún mes de 2019 sin mirar:** la única prueba fuera de muestra es el ensayo 202001–202006, que compara y nunca elige.
201911 y 201912 siguen siendo solo historia (la tabla de arriba describe el catálogo `cf01` y queda como se escribió).

## 2. Antecedente: octubre de 2019 ya se usó

| Dónde | Uso de 201910 | ¿Se eligió algo con 201910? |
|---|---|---|
| `dmeyf-experimento-sampling` (grupo, 1 al 13-nov-2026; README y `experimentos/control/docs/hipotesis.md`) | **Test** del control y de las variantes H1–H4. Métrica G: ganancia a N\* = 3.300 envíos con los importes de la cátedra, más ΔAUC al lado. **Dos rondas evaluadas en 201910**: final 201903–201906 con 10 semillas, y final 201903–201908 con 20 semillas (la vigente, por Zulip 211210). De ahí salen los veredictos por variante (gana / no pierde / pierde, con margen δ = 2 % de la ganancia del control en 201910) y la conclusión "achicar la optimización, no el entrenamiento final". | Hiperparámetros: no (Optuna valida en 201908). Corte: no (N\* = 3.300 se fijó con el control en 201908). **Conclusiones del experimento: sí**, salen de 201910. El valor de δ también depende de 201910. |
| `C:\dev\DMEyF\experimento_sampling\06_comparar_control_h3.py` y `07_sensibilidad_muestra_h3.py` (Martín) | No leen 201910: eligen y evalúan en 201908. | No |
| `C:\dev\DMEyF\experimento_sampling\08_evaluar_ganancia_h3.py` (Martín) | Ganancia en 201910 de los modelos de 07 (control y la elección de H3 por semilla), con N = 3.300 fijo y sin reentrenar; "una sola vez por configuración", según su docstring. | Según el script, no; sus resultados forman parte de lo que el grupo vio de 201910. |
| `C:\dev\DMEyF\experimento_sampling\05` y el pipeline mensual | No leen la etiqueta de 201910. | No |
| Este repo | No leyó la etiqueta de 201910; lo garantiza `particiones.py`. | No |

**Qué no es independiente en octubre:**
- la ganancia del LightGBM de control del baseline 208135 en ese mes;
- las conclusiones sobre optimizar con una muestra (H3, H4) y sobre la ventana 201903–201908.

**Cómo evaluar respetando el antecedente:**
1. **Las decisiones salen de agosto y septiembre**: elección entre estrategias, cortes y regla de
   recomendación. Octubre no decide nada.
2. **Ninguna conclusión del experimento de sampling decide entre A, B o A+B.** Si se adopta alguna,
   por ejemplo optimizar con una muestra para ahorrar tiempo, se marca "informada por 201910
   (experimento de sampling)" y se aplica igual a todas las estrategias, para que no favorezca a
   ninguna.
3. **Protocolo congelado:** antes de leer octubre se fija en un commit con tag `protocolo-final`:
   features, objetivos, hiperparámetros, semillas, fracciones de corte, regla de recomendación y
   el script de evaluación. El script de octubre verifica ese tag y corre una sola vez.
4. **Lo que se reporta de octubre**: el ordenamiento entre A, B y A+B, la ganancia en la fracción ya
   fijada y el arrepentimiento contra el máximo de octubre. Se reporta todo, aunque contradiga a
   desarrollo. La ganancia absoluta no se compara con el control del experimento de sampling.
5. **Evidencia de transferencia sin octubre**: cada experimento mide la transferencia cruzada del
   corte (elegido en agosto y medido en septiembre, y al revés). Es la evidencia principal de
   robustez temporal; octubre la confirma o no.

**Nota del 7-dic (§ 47).** La evaluación final no se hace: por decisión de Agustina, 201910 pasa a ser el quinto
pliegue y un mes de train. Lo de arriba sobre qué no es independiente en octubre sigue siendo cierto y es una
limitación de TM01: la idea de M25 salió, en parte, de conclusiones del experimento de sampling medidas en 201910.

## 3. Detección, alerta y tratamiento de anomalías

| Etapa | Qué hace | Estado |
|---|---|---|
| **Detección** | Regla objetiva sobre el mes que llega, sin etiquetas: columna 100 % nula; todos los observados en 0; constante no nula; cambio > 20 pp en la tasa de nulos (`politica_incidentes.json`). A agregar: PSI por variable contra la referencia de 2019, con NaN como bin aparte. | Implementada, menos PSI |
| **Alerta** | Incidente en `reporte.json` y `reporte_acumulado.csv` con variable, regla y acción. `estado_calidad = con_alertas`. No bloquea. | Implementada |
| **Tratamiento** | Cambiar el dato antes de calcular features. E06 (§ 19–20) evaluó N y L **con los modelos fijos** (entrenados sin tratar) y ninguno cumplió el criterio fijado. C02 (§ 23–24) evaluó los mismos tratamientos **reentrenando** con cada uno y adoptó «último valor» (L) para los catálogos nuevos: el de la clase, `cf01`, lo aplica; `ce02` y `tc01` siguen sin tratar. El tratamiento lo declara cada catálogo. | E06: no adoptado con modelos fijos · C02: adoptado al reentrenar (`cf01`) |

**Sustitución automática por faltante (NA): no se adopta sin prueba.**
- *A favor:* LightGBM trata NA como faltante con una dirección aprendida. Un 0 por falla de carga se
  confunde con "no tiene el producto", que es un valor con significado.
- *En contra, con evidencia propia:* en la prueba de robustez del 2-nov sobre 202001, `mcaja_ahorro`
  en 0 dejó 827 de los 1.000 seleccionados originales, y `mcaja_ahorro` en NULL dejó **800**. Para
  esa variable, NA alteró más la selección que el 0. Además, el valor sustituido entra en la
  historia y cambia los lags del mes siguiente.

**Prueba E06** (diseño original; el protocolo vigente, ampliado, está en el § 19):

| Variante | Qué se hace con las columnas detectadas en el mes |
|---|---|
| O | Original, sin inyección (referencia) |
| Z | Inyección del patrón de 202006: las 47 columnas con todos los observados en 0 pasan a 0, tal como llegaría |
| N | Z con tratamiento NA: esas columnas pasan a NULL antes de calcular features |
| L | Z con tratamiento "último valor": esas columnas toman el valor del mes anterior del cliente |

- *Inyección en un mes:* inyectar en 201909, recalcular features (crudas y deltas; los lags vienen
  de la historia) y medir: ganancia a la fracción f\* de E01, coincidencia del top-f\* con O y AUC.
- *Efecto en la historia:* inyectar en 201908 y puntuar 201909. Los lags de septiembre heredan el
  tratamiento de agosto.
- *Falsos positivos de la detección:* correr la regla sobre 201901–201909 y listar cada detección
  (hay casos conocidos en 201905). Una detección en un mes normal impide automatizar el tratamiento.
- *Regla de adopción, fijada de antemano:* N o L se adoptan sólo si recuperan más ganancia que Z en
  los dos escenarios y la detección no da falsos positivos en 2019. Si no, se queda en detectar y
  alertar, y el tratamiento sigue siendo una decisión humana registrada.

## 4. Pruebas incrementales

Cada paso cambia **una** cosa respecto del de referencia. Todos comparten:
- particiones del § 1;
- ganancia de `GANANCIA.md`;
- curva suavizada con media móvil de 501;
- corte por fracción con menor arrepentimiento máximo entre 201908 y 201909;
- transferencia cruzada;
- ganancia por semilla en el corte, con media, desvío y mínimo;
- envíos, memoria y tiempos.

| Paso | Pregunta | Cambia respecto de | Estado |
|---|---|---|---|
| **E01** | ¿Binario o multiclase, con features e hiperparámetros idénticos? | — | **Ejecutada** (§ 5): no se cumple la regla; binario sigue de referencia |
| E02 | Peso de BAJA+1 en el multiclase: 0,5 contra 1 (= E01). El peso 0,25 queda fuera de esta corrida (§ 7) | E01 multiclase | **Ejecutada** (§ 8): 0,5 no se adopta; queda peso 1; el binario sigue de referencia |
| E03 | Escalado monetario por mes, antes de lags: crudo (= E01), rank con cero fijo, división por la mediana mensual | Objetivo elegido en E01 | Pendiente; requiere cambiar `features.py` en entrenamiento **y** producción |
| E04 | Combinación por rangos de binario y multiclase | Predicciones guardadas de E01, sin reentrenar | Pendiente; costo bajo |
| E05 | Lags por calendario con indicador de disponibilidad contra lags por fila | El mejor de E01–E04 | Pendiente |
| E06 | Tratamiento de anomalías (§ 3; protocolo ampliado en § 19) | `ce02_b20m10` fijo | **Ejecutada** (§ 20): N y L no cumplen el criterio; se conserva advertir |
| C02 | Tratamiento de variables rotas, con modelos reentrenados (posterior a E06, otro diseño y criterio; § 23) | `ce02`, 5 semillas reentrenadas | **Ejecutada** (§ 24): último valor; catálogo `cf01` |
| T01 | Tiempo de inferencia con modelos representativos | Modelos de E01 | **Ejecutada** (§ 6) |
| F01 | Evaluación final en 201910, protocolo congelado (§ 2) | Todo lo anterior | Al final, una vez. **Sin efecto desde el 7-dic** (§ 47): 201910 es un pliegue y un mes de train |

**Regla de decisión de E01, escrita antes de ver resultados.** Gana un objetivo si cumple las tres:
1. mayor ganancia del ensamble en su propia fracción, **en los dos** meses de desarrollo;
2. la diferencia pareada por semilla tiene el mismo signo en al menos 4 de 5 semillas, en cada mes;
3. no empeora la transferencia cruzada del corte.

Si no se cumplen las tres, se mantiene **binario** como referencia, que es el objetivo del
baseline 208135. Las mismas reglas valen para E02–E05 contra su referencia.

**Parámetros fijos de las comparaciones.** No están optimizados: sirven para comparar objetivos y
features en igualdad. La optimización (Optuna según 208135, validación 201908) va después, sobre la
configuración elegida.
- lr 0,05, 63 hojas, `min_data_in_leaf` 200, `feature_fraction` 0,5, sin bagging;
- 300 rondas;
- `deterministic`;
- 5 semillas.

## 5. Resultados de E01

Corrida `ejecuciones/e01/20261124T092205_3832` (24-nov, 09:22–10:08):
- 5 semillas, 300 rondas, parámetros del § 4;
- máquina de Martín: 8 hilos, 15,7 GB, Windows 11, Python 3.12.0, LightGBM 4.7.0.

Train: 506.871 filas (CONTINUA 501.558, BAJA+1 2.717, BAJA+2 2.596). Desarrollo: 201908 con 131.775
filas (543 BAJA+2) y 201909 con 133.419 (615 BAJA+2). Octubre no se leyó.

**Ganancia en el corte elegido** (millones, ganancia **sin suavizar** en el envío número
⌈*f*·n⌉).

Cómo leer las columnas:
- **Ensamble**: ganancia del **promedio de probabilidades** de las 5 semillas, ordenado y cortado
  una sola vez. Es lo que haría el pipeline en producción.
- **Semillas: media ± desvío** y **mín–máx**: ganancia de **cada semilla sola**, cortada en el mismo
  *f* del ensamble; después, media, desvío (n − 1) y extremos de esas 5 ganancias. **No es el
  ensamble.** Mide la estabilidad entre semillas.
- *f* se eligió con la curva **suavizada del ensamble** (menor arrepentimiento máximo entre
  agosto y septiembre). Como se eligió con estos mismos dos meses, las cifras son optimistas. La
  transferencia de la tabla siguiente es la medida fuera de muestra.
- Criterios de la regla: el 1 usa la columna Ensamble; el 2 compara las semillas una por una.

| Objetivo | *f* | Mes | Envíos | Ensamble | Semillas: media ± desvío | Mín–máx semillas | AUC BAJA+2 (ensamble) |
|---|---|---|---|---|---|---|---|
| Binario | 2,900 % | 201908 | 3.822 | 202,9 | 191,9 ± 1,9 | 188,6–193,0 | 0,9105 |
| | | 201909 | 3.870 | 250,0 | 243,6 ± 5,8 | 233,5–247,8 | 0,9092 |
| Multiclase, P(BAJA+2) | 2,800 % | 201908 | 3.690 | **208,7** | 196,8 ± 3,1 | 192,2–199,9 | 0,9061 |
| | | 201909 | 3.736 | **250,4** | 241,6 ± 4,2 | 237,2–248,2 | 0,9067 |
| Multiclase, P(B1)+P(B2) (diagnóstico) | 3,950 % | 201908 | 5.206 | 198,9 | 191,5 ± 7,1 | 182,4–200,0 | 0,9072 |
| | | 201909 | 5.271 | 247,7 | 244,2 ± 4,7 | 240,0–251,0 | 0,9081 |

**Transferencia del corte** (sobre el ensamble: *f* elegido con la curva suavizada de un mes y
aplicado al otro; arrepentimiento = pérdida relativa al máximo suavizado del mes medido):

| Objetivo | 201908 → 201909 | 201909 → 201908 | Peor caso |
|---|---|---|---|
| Binario | 2,725 % · 248,7 M · 1,0 % | 2,175 % · 196,2 M · 3,8 % | 3,8 % |
| Multiclase | 2,675 % · 250,6 M · 1,0 % | 2,850 % · 206,9 M · 0,5 % | **1,0 %** |
| Multiclase B1+B2 | 2,525 % · 244,0 M · 2,2 % | 4,250 % · 192,5 M · 3,1 % | 3,1 % |

**Comparación pareada por semilla** (multiclase − binario, cada uno en su *f*):
- 201908: +6,9, +4,7, +5,8, +8,0 y −0,8 M ⇒ 4 de 5 a favor del multiclase.
- 201909: −1,8, +0,4, +5,9, −5,1 y −9,5 M ⇒ 2 de 5.

**Decisión según la regla fijada antes de correr:**

| Criterio | ¿Se cumple? |
|---|---|
| 1. Mayor ganancia del ensamble en los dos meses | Sí: +5,8 M en agosto, +0,4 M en septiembre |
| 2. Mismo signo en ≥ 4 de 5 semillas en cada mes | Agosto sí; **septiembre no (2 de 5)** |
| 3. No empeora la transferencia | Sí: peor caso 1,0 % contra 3,8 % |

⇒ **No se cumple la regla: el binario sigue como referencia.** El multiclase queda como candidato con
señal a favor en agosto y en la transferencia del corte, y empate en septiembre. E02 (peso de BAJA+1)
parte del multiclase de E01.

**Otras observaciones:**
- El ensamble de 5 semillas supera a la semilla media en 11–12 M en agosto y en 6–9 M en septiembre:
  promediar semillas aporta más que la diferencia entre objetivos.
- El AUC de BAJA+2 es mayor en el binario (0,909–0,911 contra 0,906–0,907), aunque la ganancia en el
  corte favorece al multiclase: el AUC no ordena igual que la ganancia en la zona de corte.
- El corte óptimo está entre 2,2 % y 2,9 % de los clientes (unos 2.900–3.900 envíos). El cupo
  diagnóstico de 1.000 queda muy por debajo.

**Tiempo y memoria** (8 hilos para entrenar, 4 para predecir, como el pipeline):

| | Binario | Multiclase |
|---|---|---|
| Entrenar 300 rondas (5 semillas) | 104–166 s, media 131 s | 330–396 s, media 368 s |
| Predecir un mes de desarrollo (~132 mil filas) | 2,8–5,2 s | 10,1–16,0 s |

Carga de datos: 71 s. Binado: 32 s. Total: 2.774 s.
Memoria: pico de working set 5,45 GB, durante la carga y el binado (matrices float64 de train y desarrollo más el Dataset);
2,0–2,4 GB durante el entrenamiento.

## 6. Tiempos de inferencia (T01)

Corrida `ejecuciones/t01/20261124T101351`, en la misma máquina, después de E01, sin otra carga del
experimento. Modelos de E01 (63 hojas). `predict` puro sobre 201909 (133.419 filas × 760, float64),
mediana de 3 repeticiones. Se hicieron dos corridas: la primera falló en la parte punta a punta (ver
abajo). La tabla muestra la segunda, con la primera entre paréntesis.

**Medido:**

| Modelo | Árboles | 4 hilos (s) | 8 hilos (s) |
|---|---|---|---|
| Binario | 100 | 2,4 (2,0) | 1,3 (1,1) |
| | 200 | 3,7 (3,2) | 2,7 (2,9) |
| | 300 | 5,2 (5,4) | 4,0 (4,2) |
| Multiclase (3 árboles por ronda) | 100 rondas | 5,0 (6,0) | 3,3 (3,4) |
| | 200 rondas | 11,6 (11,6) | 5,7 (8,2) |
| | 300 rondas | 16,6 (16,1) | 10,7 (10,8) |

Pendiente con 4 hilos: **0,014 s por ronda** en el binario y **0,058 s por ronda** en el multiclase,
cada 133 mil filas. La variación entre corridas es de hasta ±20 %, por la carga de la máquina.

**Medido punta a punta** con el pipeline real (`ejecutar_mes`) sobre 202001 (142.929 clientes,
ensayo operativo), con el modelo binario de 300 rondas de E01:
- total **57,0 s**: validación 14,8 · features 22,0 · inferencia 17,8 · estrategias 2,0;
- pared 63,3 s; pico de working set 3,0 GB; pico de commit 4,0 GB;
- la salida pasó los 11 chequeos de `scripts/verificar_salida.py`.

La etapa de inferencia tardó casi lo mismo que con el modelo diagnóstico de 100 árboles (17,3 s):
**unos 12 s son conversión de datos** (lectura por bloques con DuckDB en un hilo y paso a float64),
no `predict`. Es un costo fijo que se puede bajar.

**Ensambles: qué se midió y qué no.**
- T01 midió **un modelo por vez**. Ningún `predict` de un ensamble se midió como una sola
  operación.
- Lo más parecido medido es la **suma de los `predict` individuales de E01** (5 semillas de 300
  rondas, una tras otra, 4 hilos, sobre ~132 mil filas):

| Mes | Binario: suma de 5 semillas (medido) | Multiclase: suma de 5 semillas (medido) | Estimación lineal para el mismo caso |
|---|---|---|---|
| 201908 (131.775 filas) | 18,9 s | 66,2 s | 25,6 s · 83,2 s |
| 201909 (133.419 filas) | 18,3 s | 62,9 s | 25,9 s · 84,2 s |

  Para este caso, la estimación lineal sobreestima entre un 26 % y un 41 %: es conservadora.
  Promediar las probabilidades cuesta milisegundos y no cambia el total.
- **Lo que no se midió**: más de 300 rondas, más de 5 semillas, más de 63 hojas, y dos estrategias en
  el mismo proceso del pipeline.

**Estimaciones** (no medidas). Son lineales en rondas y semillas a partir de la pendiente medida,
escaladas a 153.000 filas (202006), con 4 hilos. No incluyen la conversión ni el resto del pipeline,
unos 45–60 s.

| Configuración | Binario | Multiclase |
|---|---|---|
| 300 rondas × 5 semillas | 30 s | 97 s |
| 300 rondas × 20 semillas | 119 s | 386 s |
| 1.000 rondas × 5 semillas | 87 s | 330 s |
| 1.000 rondas × 10 semillas | 174 s | 659 s |
| 1.000 rondas × 20 semillas | 348 s | **1.318 s (no entra en 15 min)** |

**Implicancia para el presupuesto** (a confirmar en la máquina del vivo, T12): dos estrategias con 5–10
semillas de hasta 1.000 rondas entran con margen si una es binaria. Un multiclase de 1.000 rondas
con más de ~10 semillas no entra junto con otra estrategia. Con más de 63 hojas, `predict` es más
lento; no se midió.

**Incidente de la primera corrida de T01.** La copia del modelo con los nombres de features se
escribió con `write_text`, que en Windows convierte los fines de línea a `\r\n`. LightGBM no pudo
leer los árboles (`Model format error`). Se corrigió escribiendo en bytes y verificando que la copia
prediga igual que el original. Las mediciones de `predict` de esa corrida son válidas y figuran entre
paréntesis.

## 7. E02 — peso de BAJA+1 en el multiclase (protocolo, escrito antes de correr)

Rama `martin/e02-peso-baja1`. Script: `experimentos/e02_peso_baja1.py`.

**Qué cambia respecto de E01:** sólo el peso de las filas BAJA+1 en el `Dataset` multiclase, que pasa
de 1 a **0,5**. CONTINUA y BAJA+2 siguen con peso 1. Todo lo demás es idéntico a E01:
- las 760 features;
- particiones: train 201903–201906, desarrollo 201908 y 201909, octubre bloqueado;
- las 5 semillas, los hiperparámetros y las 300 rondas;
- el binado (`max_bin` 255, `data_random_seed` 1);
- 8 hilos para entrenar y 4 para predecir.

El score es P(BAJA+2). El script se detiene si la configuración de E01 o la composición del train no
coinciden.

**Peso 0,25.** Estaba en la lista inicial de E02, pero la tarea pedida compara 1 contra 0,5. Queda como
extensión: correrlo después y presentarlo como exploratorio no invalida esta decisión.

**Reutilización de E01.** El brazo de peso 1 son exactamente los modelos multiclase de E01 (mismo
código, datos, semillas y parámetros, sin pesos), y el binario de E01 es la referencia del proyecto.
No se reentrenan. Se reutilizan sólo si pasan tres comprobaciones; si alguna falla, se reentrenan:
1. filas, clases y clientes de agosto y septiembre idénticos a los de E01;
2. los modelos guardados de E01, vueltos a predecir acá, reproducen exactamente las predicciones que
   E01 guardó;
3. la evaluación de `evaluacion/comparacion.py` reproduce las cifras de `resultados.json` de E01:
   fracción, envíos, ganancias del ensamble y por semilla, y transferencias.

**Métricas** (`evaluacion/comparacion.py`, idéntica a E01):
- ganancia del ensamble de probabilidades en la fracción de cada brazo;
- ganancia por semilla en esa fracción y diferencias pareadas por semilla y mes;
- transferencia del corte entre agosto y septiembre;
- estabilidad del corte: la fracción que elegiría cada semilla sola;
- AUC de BAJA+2, tiempos y memoria.

**Regla de adopción** (la misma de E01, en dos pasos):
1. **Peso 0,5 contra peso 1.** Se adopta 0,5 sólo si se cumplen las tres condiciones:
   - mayor ganancia del ensamble en su fracción, en 201908 **y** en 201909;
   - diferencia pareada positiva en al menos 4 de 5 semillas en **cada** mes;
   - peor caso de transferencia del corte no mayor que el de peso 1.

   Si no se cumplen, queda peso 1.
2. **Multiclase elegido contra binario de E01**, con la misma regla. Si la cumple, el multiclase pasa a
   ser la referencia del proyecto para E03. Si no, el binario sigue de referencia.

El otro multiclase también se compara con el binario, solo como diagnóstico, sin efecto en la decisión.

**Limitaciones conocidas de antemano:**
- 5 semillas y 2 meses: la regla de 4 de 5 es exigente y una diferencia chica puede no alcanzarla
  aunque exista.
- Hiperparámetros fijos, no optimizados para ningún brazo. Un peso distinto podría requerir otros
  hiperparámetros.
- El corte se elige con los mismos dos meses en que se mide; la transferencia es la medida fuera de
  muestra.

## 8. Resultados de E02

Corrida `ejecuciones/e02/20261124T161122_13560` (24-nov, 16:11–17:07, 3.391 s). Resumen versionado:
`resultados/e02_peso_baja1.json`, sin datos por cliente.
- **Regla fijada antes de correr:** el sha256 de `PLAN_PRUEBAS.md` registrado al inicio
  (`03ee1d46e616…`) es el del archivo con el § 7 y sin este § 8.
- **Compatibilidad con E01: total.** Coinciden los datos de desarrollo, las 20 predicciones repetidas
  con los modelos de E01 (binario y multiclase, bit a bit en float32) y las cifras recalculadas
  (fracción, envíos y ganancias del ensamble, por semilla y de transferencia). El binario y el
  multiclase de peso 1 no se reentrenaron. Train: 506.871 filas; suma de pesos con BAJA+1 a 0,5:
  505.512,5.

**Ganancia en el corte de cada brazo** (millones). "Ensamble" = promedio de probabilidades de las 5
semillas; "semillas" = cada semilla sola en la misma fracción. Ganancia sin suavizar.

| Brazo | *f* | Mes | Envíos | Ensamble | Semillas: media ± desvío | AUC BAJA+2 |
|---|---|---|---|---|---|---|
| Binario (E01) | 2,900 % | 201908 | 3.822 | 202,9 | 191,9 ± 1,9 | 0,9105 |
| | | 201909 | 3.870 | 250,0 | 243,6 ± 5,8 | 0,9092 |
| Multiclase, peso 1 (E01) | 2,800 % | 201908 | 3.690 | **208,7** | 196,8 ± 3,1 | 0,9061 |
| | | 201909 | 3.736 | 250,4 | 241,6 ± 4,2 | 0,9067 |
| Multiclase, peso 0,5 | 2,850 % | 201908 | 3.756 | 202,5 | 192,4 ± 6,4 | 0,9049 |
| | | 201909 | 3.803 | **256,2** | 243,9 ± 4,4 | 0,9061 |

**Diferencias pareadas por semilla y mes** (millones, cada brazo en su fracción; semillas 20261124 a
20261128):

| Comparación | Mes | Por semilla | A favor | Media | Ensamble |
|---|---|---|---|---|---|
| Peso 0,5 − peso 1 | 201908 | +3,7 · +0,4 · −13,9 · −7,3 · −5,1 | 2 de 5 | −4,5 | −6,2 |
| | 201909 | +2,6 · −5,1 · +1,5 · +10,3 · +2,6 | 4 de 5 | +2,3 | +5,9 |
| Peso 1 − binario | 201908 | +6,9 · +4,7 · +5,8 · +8,0 · −0,8 | 4 de 5 | +5,0 | +5,8 |
| | 201909 | −1,8 · +0,4 · +5,9 · −5,1 · −9,5 | 2 de 5 | −2,0 | +0,4 |
| Peso 0,5 − binario (diagnóstico) | 201908 | +10,6 · +5,1 · −8,1 · +0,7 · −5,9 | 3 de 5 | +0,5 | −0,4 |
| | 201909 | +0,7 · −4,8 · +7,3 · +5,1 · −7,0 | 3 de 5 | +0,3 | +6,2 |

**Estabilidad del corte:**

| Brazo | Arrepentimiento máx. (en muestra) | Transferencia ago → sep | Transferencia sep → ago | Peor caso | *f* que elegiría cada semilla sola |
|---|---|---|---|---|---|
| Binario | 0,9 % | 2,725 % · 248,7 M · 1,0 % | 2,175 % · 196,2 M · 3,8 % | 3,8 % | 2,275 %–3,875 % |
| Peso 1 | 0,4 % | 2,675 % · 250,6 M · 1,0 % | 2,850 % · 206,9 M · 0,5 % | **1,0 %** | 2,500 %–3,375 % |
| Peso 0,5 | 0,3 % | 2,600 % · 252,2 M · 1,5 % | 2,950 % · 200,0 M · 0,6 % | 1,5 % | 2,300 %–3,050 % |

**Decisión según la regla del § 7:**

| Paso | Criterio 1 (ensamble, 2 meses) | Criterio 2 (≥ 4/5 semillas, cada mes) | Criterio 3 (transferencia) | Resultado |
|---|---|---|---|---|
| Peso 0,5 contra peso 1 | No (−6,2 M en agosto) | No (2 de 5 en agosto) | No (1,5 % > 1,0 %) | **Queda peso 1** |
| Peso 1 contra binario | Sí | No (2 de 5 en septiembre) | Sí | **El binario sigue de referencia** |

⇒ **E02: el peso 0,5 de BAJA+1 no se adopta.** Con estos hiperparámetros, el efecto del peso cambia de
signo entre meses: −6,2 M en agosto y +5,9 M en septiembre en el ensamble. Es del mismo orden que la
dispersión entre semillas (desvío de 2–6 M según brazo y mes), así que no hay evidencia de que mejore. E03 (escalado
monetario) parte del binario como referencia y vuelve a incluir al multiclase de peso 1 como
candidato.

**Tiempos** (8 hilos para entrenar, 4 para predecir):

| | Medido en E01 | Medido en E02 |
|---|---|---|
| Entrenar multiclase, 300 rondas | peso 1: 330–396 s | peso 0,5: 528–601 s |
| Predecir multiclase, un mes (~132 mil filas) | peso 1: 10,1–16,0 s | peso 1 (modelos de E01, vueltos a predecir): 18,9–22,4 s · peso 0,5: 20,2–23,5 s |
| Predecir binario, un mes | 2,8–5,2 s | 4,1–6,4 s (modelos de E01, vueltos a predecir) |
| Carga · binado · total | 71 s · 32 s · 2.774 s | 79 s · 24 s · 3.391 s (incluye 268 s de comprobación de E01) |
| Pico de working set | 5,45 GB | 5,13 GB |

Los mismos modelos de E01 predijeron un 40–50 % más lento en E02: probablemente la máquina tuvo otra carga
durante esta corrida; la CPU estaba al 100 % y no se identificó otro proceso dominante. Por eso:
- **predecir**: la única comparación válida es dentro de E02. Peso 0,5 y peso 1 tardan lo mismo, con
  diferencias menores al 10 %, que es lo esperable con la misma cantidad de árboles;
- **entrenar**: los 528–601 s del peso 0,5 **no** son comparables con los 330–396 s de E01. No se
  puede atribuir la diferencia al peso. Para medirlo habría que entrenar los dos brazos en la misma
  corrida.

**Limitaciones:**
- 5 semillas y 2 meses: la regla es exigente; un efecto chico y real podría no detectarse.
- Hiperparámetros fijos y no optimizados para ningún brazo. Con Optuna, el peso podría interactuar
  con `min_data_in_leaf` o con la cantidad de rondas.
- Solo se probaron los pesos 1 y 0,5; el 0,25 queda pendiente como exploración.
- El corte se elige con los mismos meses en que se mide. Las cifras "en muestra" son optimistas; la
  transferencia es la medida fuera de muestra.
- Octubre no se leyó: ninguna de estas cifras dice cómo se comporta el modelo a 4 meses del
  entrenamiento.

## 9. TC01 — target consistente (protocolo, escrito antes de entrenar)

Rama `martin/target-consistente`.
- **Scripts:** `experimentos/tc01_target_2019.py` (etiquetas) y `experimentos/tc01_target_corregido.py`
  (modelos y comparación).
- **Definición única del target:** `evaluacion/target.py`. La usan el entrenamiento, la evaluación y la
  retrospectiva del pipeline.

**Qué cambia.** Sólo la regla del target, de la versión 1 a la 2. El cliente presente en *t*, ausente
en *t+1* y presente en *t+2* pasa de BAJA+1 a CONTINUA. La etiqueta definitiva necesita *t+2*.
- **Paso 1, ya corrido:** el target de 2019 se regeneró por presencia, sólo para 201903–201906 y
  201908–201909. Cambian 17 filas, todas de BAJA+1 a CONTINUA: 5 en entrenamiento y 12 en 201908. BAJA+2
  queda idéntico (`resultados/tc01_target_2019_v2.json`). El target anterior se conserva.
- **Lo que queda igual que en E01:**
  - las 760 features;
  - entrenamiento 201903–201906 y desarrollo 201908–201909; octubre bloqueado;
  - las mismas 5 semillas (20261124–20261128), hiperparámetros y 300 rondas;
  - el mismo binado (`max_bin` 255, `data_random_seed` 1);
  - 8 hilos para entrenar y 4 para predecir.
- **Brazos:**
  - binario, positivo = BAJA+1 ∪ BAJA+2;
  - multiclase con peso 1, score = P(BAJA+2).

**Comprobaciones antes de comparar** (si alguna falla, el script se detiene):
1. **Configuración y train.** La configuración es la de E01. El train difiere del de E01 sólo en las 5
   filas esperadas: BAJA+1 −5 y CONTINUA +5.
2. **Modelos anteriores.** Los de E01, vueltos a predecir, reproducen bit a bit sus predicciones
   guardadas, y sus cifras reproducen `resultados.json` de E01. Se usa `reusar_e01` de E02, con las
   etiquetas de desarrollo de la versión 1.
3. **Las cifras de los modelos anteriores no dependen de la versión del target.** Evaluados con las
   etiquetas de la versión 2, dan las mismas cifras de corte y ganancia, porque BAJA+2 es idéntico.

**Comparación**, anteriores (E01) contra corregidos (TC01). Se evalúan en 201908 y 201909 con las
etiquetas de la versión 2, por objetivo, semilla y ensamble:
- **Ganancia:** del ensamble y por semilla, cada brazo en su fracción, con diferencias pareadas por
  semilla (`evaluacion/comparacion.py`). También, para aislar el efecto del score, cada brazo en la
  fracción del otro.
- **Scores:** correlación de Pearson, correlación de rangos y diferencia absoluta media y máxima entre
  el score anterior y el corregido de la misma semilla y del ensamble; media del score.
- **Rankings y envíos:** envíos en la fracción de cada brazo y Jaccard del conjunto enviado anterior
  contra el corregido. Como escala de ruido se usa el Jaccard entre dos semillas distintas del modelo
  anterior.
- **AUC de BAJA+2.**
- **Estabilidad del corte:** fracción minimax, arrepentimiento máximo, transferencia agosto ↔
  septiembre y fracción que elegiría cada semilla sola.

**Procedimiento de corte** (el documentado en § 4 y § 5, sin cambios): fracción de clientes con menor
arrepentimiento máximo entre 201908 y 201909, sobre la curva suavizada del ensamble, en la grilla de
0,25 % a 8 %. Se aplica a cada modelo corregido y se registra si la fracción cambia respecto de E01.

**Decisión, fijada de antemano:**
- **Los modelos corregidos reemplazan a los anteriores por consistencia de definición, no por
  desempeño.** El catálogo nuevo usa los modelos corregidos y su propia fracción minimax.
- **Alerta, para revisar antes del vivo.** En un objetivo, se registra una alerta si se cumple
  cualquiera de dos condiciones:
  - la ganancia del ensamble corregido es menor que la anterior en **ambos** meses por más de dos
    desvíos entre semillas del modelo anterior;
  - el AUC de BAJA+2 cae más de 0,005 en ambos meses.

  Con una alerta, el catálogo nuevo se arma igual, pero no pasa a ser el activo hasta discutirlo.
- **Roles de recomendación y alternativa.** Se aplica a los modelos corregidos la regla de adopción de
  E02 (§ 7, paso 2: multiclase contra binario). El catálogo sigue su resultado. Si no se cumple, el
  binario sigue como recomendación.

**Después:** catálogo nuevo (`catalogo/estrategias_tc01.json`) y secuencia 202001–202006 en una
carpeta nueva, con las mismas comprobaciones, el reintento en 202003 y las métricas retrospectivas
de la versión 2. Se compara con la secuencia anterior, que se conserva: envíos, coincidencia de las
salidas por mes y métricas retrospectivas.

**Limitaciones conocidas de antemano:**
- **El cambio es mínimo.** Son 5 filas de 506.871 en entrenamiento. Las diferencias esperables son del
  orden del ruido entre ejecuciones con distinto target. LightGBM es determinista con la misma entrada,
  pero un cambio de etiqueta puede alterar una división temprana y propagarse.
- **El desarrollo no distingue las versiones en la ganancia.** Las 12 filas que cambian en 201908 no
  son BAJA+2, así que el target de desarrollo no puede distinguir entre las versiones por la ganancia.
  Sí cambia la clase BAJA+1 del multiclase y el positivo del binario.

## 10. Resultados de TC01

- **Corrida:** `ejecuciones/tc01/20261124T212203_16624`.
- **Resumen versionado:** `resultados/tc01_target_corregido.json`, sin datos por cliente. Target:
  `resultados/tc01_target_2019_v2.json`.
- **Protocolo fijado antes de entrenar:** el sha256 de `PLAN_PRUEBAS.md` registrado al inicio
  (`5bccf983c903…`) es el del archivo con el § 9 y sin este § 10.
- **Comprobaciones previas, todas OK:**
  - el train difiere de E01 sólo en las 5 filas esperadas: 501.563 CONTINUA, 2.712 BAJA+1 y 2.596
    BAJA+2;
  - BAJA+2 de desarrollo es idéntico;
  - los modelos de E01 se reprodujeron bit a bit;
  - las cifras de E01 dan iguales con el target versión 2.
- **Desarrollo con el target versión 2:** en 201908, 12 BAJA+1 pasan a CONTINUA (659 → 647); 201909
  no cambia.

**Ganancia en el corte de cada modelo** (millones, sin suavizar; "semillas" = cada semilla sola en
la misma fracción):

| Brazo | Modelos | *f* | Mes | Envíos | Ensamble | Semillas: media ± desvío | AUC BAJA+2 |
|---|---|---|---|---|---|---|---|
| Binario | anterior (E01) | 2,900 % | 201908 | 3.822 | 202,9 | 191,9 ± 1,9 | 0,9105 |
| | | | 201909 | 3.870 | 250,0 | 243,6 ± 5,8 | 0,9092 |
| | **corregido** | **4,475 %** | 201908 | 5.897 | 200,8 | 190,5 ± 4,2 | 0,9094 |
| | | | 201909 | 5.971 | 253,8 | 243,2 ± 4,2 | 0,9080 |
| Multiclase peso 1 | anterior (E01) | 2,800 % | 201908 | 3.690 | 208,7 | 196,8 ± 3,1 | 0,9061 |
| | | | 201909 | 3.736 | 250,4 | 241,6 ± 4,2 | 0,9067 |
| | **corregido** | 2,800 % | 201908 | 3.690 | 208,7 | 198,6 ± 5,4 | 0,9079 |
| | | | 201909 | 3.736 | 253,7 | 245,1 ± 4,4 | 0,9059 |

- **Binario corregido en la fracción anterior (2,9 %):** 197,4 M en agosto y 243,4 M en septiembre.
- **Multiclase:** el ensamble corregido manda en agosto la misma cantidad de BAJA+2 que el anterior;
  por eso la ganancia sale igual.

**Diferencias pareadas por semilla, corregido − anterior** (millones, cada modelo en su fracción):

| Brazo | Mes | Por semilla | A favor | Ensamble |
|---|---|---|---|---|
| Binario | 201908 | +2,3 · +2,3 · −4,3 · −7,6 · +0,1 | 3 de 5 | −2,1 |
| | 201909 | −0,6 · −2,8 · +2,7 · +1,6 · −2,8 | 2 de 5 | +3,8 |
| Multiclase | 201908 | +5,5 · −4,4 · +7,7 · −2,2 · +2,2 | 3 de 5 | 0,0 |
| | 201909 | +7,7 · −2,2 · +6,6 · +4,4 · +1,1 | 4 de 5 | +3,3 |

**Scores y rankings**, anterior contra corregido, 201908 / 201909:

| | Binario | Multiclase |
|---|---|---|
| Ensamble: Pearson · correlación de rangos | 0,997 / 0,997 · 0,983 / 0,984 | 0,995 / 0,994 · 0,987 / 0,988 |
| Ensamble: media del score (anterior → corregido) | 0,00793 → 0,00795 / 0,00821 → 0,00821 | 0,00338 → 0,00338 / 0,00352 → 0,00352 |
| Por semilla: correlación de rangos | 0,938–0,944 / 0,938–0,947 | 0,948–0,953 / 0,950–0,955 |
| Jaccard de los enviados con la misma cantidad *k*: ensamble | 0,883 / 0,881 | 0,889 / 0,887 |
| Jaccard con la misma *k*: misma semilla, anterior contra corregida | 0,767–0,787 / 0,748–0,793 | 0,776–0,790 / 0,774–0,788 |
| **Escala de ruido**: Jaccard entre dos semillas anteriores | 0,683–0,709 / 0,674–0,696 | 0,677–0,694 / 0,668–0,695 |

Cambiar el target mueve el ranking **menos que cambiar de semilla**. El ensamble atenúa la diferencia:
coinciden el 88–89 % de los enviados con la misma *k*.

**Estabilidad del corte** (procedimiento de § 4, sin cambios):

| Brazo | Modelos | *f* minimax | Arrepentimiento máx. | Transferencia: peor caso | *f* que elegiría cada semilla sola |
|---|---|---|---|---|---|
| Binario | anterior | 2,900 % | 0,87 % | 3,8 % | 2,275 %–3,875 % |
| | corregido | **4,475 %** | 0,24 % | 0,55 % | 2,475 %–4,075 % |
| Multiclase | anterior | 2,800 % | 0,41 % | 1,0 % | 2,500 %–3,375 % |
| | corregido | 2,800 % | 0,18 % | 3,5 % | 2,450 %–3,475 % |

**El corte del binario cambia de 2,9 % a 4,475 %.** No es un cambio del modelo, sino de dónde cae el
mínimo en una curva plana. *(Corregido en § 12: la zona no es contigua. Son dos zonas casi equivalentes,
cerca de 2,2 % y de 3,7 % a 4,65 %, y el 2,9 % cae en el valle entre ambas. Además, el reentrenamiento sí
corrió los máximos de la curva del ensamble.)* El peor arrepentimiento del binario corregido, con la ganancia suavizada,
en cada fracción:

| *f* | 2,5 % | 2,9 % | 3,5 % | 4,0 % | 4,475 % | 5,0 % |
|---|---|---|---|---|---|---|
| Peor arrepentimiento | 2,5 % | 3,0 % | 1,8 % | 0,8 % | **0,24 %** | 4,8 % |
| Ganancia suavizada 201908 / 201909 (M) | 200,0 / 246,1 | 198,6 / 244,9 | 199,8 / 248,0 | 201,1 / 250,3 | 201,0 / 252,0 | 197,4 / 240,2 |

- **La meseta.** Entre 2,5 % y 4,475 % la ganancia varía entre 1 y 3 %. El minimax elige el extremo
  derecho de la meseta, y a 5 % la curva cae.
- **Fuera del rango de las semillas.** La fracción del ensamble, 4,475 %, queda por encima de la que
  elegiría cualquier semilla sola (hasta 4,075 %).
- **Efecto en los envíos.** Son un 54 % más que con 2,9 %. En un mes de baja prevalencia, como
  202002 en el ensayo, enviar más cuesta más.
- **Decisión.** Según el protocolo, el catálogo usa 4,475 %. Queda señalado como riesgo para la
  decisión de corte (pendientes en `INTEGRACION.md`).

**Decisión según el § 9:**
- **Alertas: ninguna.**
  - La ganancia del ensamble corregido no cae más de dos desvíos en ambos meses: binario −2,1 M en
    agosto y +3,8 M en septiembre; multiclase 0,0 y +3,3 M.
  - El AUC no cae más de 0,005 en ambos meses: cambia entre −0,0012 y +0,0018.
- **Modelos.** Los corregidos reemplazan a los anteriores. El catálogo activo pasa a ser `tc01`
  (`catalogo/estrategias_tc01.json`).
- **Roles.** La regla de E02 aplicada a los modelos corregidos (multiclase contra binario) no se cumple
  en ninguna de sus tres condiciones. El binario sigue como recomendación provisional y el multiclase
  como alternativa.
- **Cortes.** Binario 4,475 % (cambia desde 2,9 %) y multiclase 2,8 % (sin cambio).

**Tiempos** (8 hilos para entrenar, 4 para predecir): binario 108–182 s y multiclase 296–563 s por
semilla. La multiclase de la semilla 20261127 registró 36.467 s porque la máquina se suspendió
durante el entrenamiento (eventos de energía entre las 22:01 y las 08:02). El resultado no cambia,
porque el entrenamiento es determinista, pero ese tiempo no es comparable. Total de la corrida:
39.610 s, de los cuales unas 10 horas fueron de suspensión.

**Limitaciones:**
- **El cambio de target es mínimo.** Son 5 filas de 506.871 en entrenamiento, y las diferencias que
  produce son del orden del ruido entre semillas.
- **El desarrollo no separa las versiones por ganancia.** BAJA+2 es igual en las dos, así que cualquier
  diferencia de ganancia viene del modelo, no de la etiqueta de evaluación.
- **El corte es sensible a la meseta.** Las alternativas, como una fracción central de la meseta, la
  mediana de las fracciones por semilla o un umbral de probabilidad, se evalúan con 2019 antes del
  vivo.

## 11. CE01 — estabilidad del corte (protocolo, escrito antes de calcular un corte nuevo)

Rama `martin/estabilidad-corte`. Script: `experimentos/ce01_estabilidad_corte.py`. No reentrena: usa
los modelos guardados de E01 (anteriores) y de TC01 (corregidos), vueltos a predecir.

**Motivación.**
- **Origen.** La revisión la motivó el ensayo **exploratorio** de 2020 (`INTEGRACION.md`, secuencia
  con `tc01`). El corte del binario corregido, 4,475 %, envió en 2020 entre 6.400 y 6.800 clientes
  por mes y perdió entre 7 y 38 M por mes frente al 2,9 % anterior.
- **Qué no se usa.** Esos números de 2020 **no se usan** en este análisis ni para elegir nada.
- **Datos.** Todo se calcula con 201908 y 201909, con el target versión 2. Octubre sigue bloqueado
  (`evaluacion/particiones.py`).

**1. Descomposición reentrenamiento contra corte.**
- **Celdas:** modelos {anterior, corregido} × cortes {2,9 %, 4,475 %} y, para el multiclase, también
  2,8 %.
- **Métricas por celda y mes:**
  - envíos;
  - ganancia del ensamble, sin suavizar y suavizada;
  - ganancia por semilla, con media y desvío.
- **Efectos:**
  - del reentrenamiento: corregido − anterior, con el corte fijo;
  - del corte: 4,475 % − 2,9 %, con el modelo fijo;
  - interacción.

**2. Revisión del minimax vigente** (`evaluacion/ganancia.corte_minimax`, sin cambios):
- **Curva:** Gs_m(k), la ganancia del ensamble suavizada con una media móvil centrada de 501
  posiciones.
- **Grilla:** *f* de 0,25 % a 8 % en pasos de 0,025 %, con k_m(f) = ⌈f · n_m⌉.
- **Arrepentimiento por mes:** r_m(f) = 1 − Gs_m(k_m(f)) / max Gs_m.
- **Objetivo:** peor(f) = max_m r_m(f); se elige f* = argmin peor(f).
- **Desempate:** `np.nanargmin` toma el **primer** mínimo, que es la fracción **menor**.
- **Se informa:**
  - el máximo de cada mes (ganancia suavizada y sin suavizar, *k* y fracción);
  - peor(f) en toda la grilla;
  - las 10 mejores fracciones;
  - por qué gana f*.
- **Meseta.** Para cada tolerancia τ, el conjunto {f : peor(f) ≤ peor(f*) + τ}. Se informa si es
  **contiguo** (cantidad de tramos), el rango de *f* y de envíos, y cuánto varía Gs_m al recorrerlo.

**3. Procedimiento nuevo: mínimo volumen equivalente (MVE).**
- **Regla:** f_τ = **min** { f : peor(f) ≤ peor(f*) + τ }. Entre las fracciones prácticamente
  equivalentes a la del minimax, se queda con la de **menos envíos**. Con τ = 0 reproduce el minimax.
- **Por qué favorecer el menor volumen.**
  - **El margen en la meseta ya es casi cero.** Dentro de la meseta, la ganancia marginal de un envío
    es G(k+1) − G(k) = 1.100.000 · 1[BAJA+2] − 27.500. Su valor esperado es casi cero: la precisión
    marginal ronda el umbral de 2,5 %.
  - **Una caída de prevalencia vuelve negativos esos envíos.** Si en un mes hay menos BAJA+2, la
    precisión marginal cae debajo del umbral. Cada envío extra de la meseta pasa a restar, y la
    pérdida crece con la cantidad de envíos extra.
  - **Con ganancias equivalentes, menos envíos significa menos exposición** a ese riesgo. Es un
    argumento de la fórmula de ganancia, no de los datos de 2020.
- **Tolerancia τ**, fijada con 2019 por modelo y objetivo. Es el **error estándar entre semillas** de
  la ganancia del ensamble en f*, relativo al máximo:

  τ = media_m [ desvío_s( Gs_{m,s}(k_m(f*)) ) / ( √S · max Gs_m ) ]

  con Gs_{m,s} la curva suavizada de la semilla *s* sola y S = 5.
  - **Lectura:** dos fracciones cuya ganancia difiere menos que el ruido del ensamble entre semillas no
    se pueden distinguir con estos datos.
  - **Sensibilidad:** tabla con τ ∈ {0; 0,25; 0,5; 1; 1,5; 2; 3; 5} %. Para cada τ: *f*, envíos,
    ganancia de cada mes, peor arrepentimiento y traslados.

**4. Estabilidad y traslado** (para minimax y para MVE con el τ calculado):
- **Entre semillas.** Fracción que elegiría cada semilla sola, con sus propias curvas y la misma τ:
  rango y desvío.
- **Traslado agosto → septiembre y septiembre → agosto.** Se elige con un solo mes (r_m(f) ≤ τ y la
  menor *f*; con τ = 0, el máximo del mes) y se mide en el otro: ganancia y arrepentimiento.
- **Selección contra evaluación.** Se informan por separado:
  - **selección:** las cifras en los mismos meses con que se eligió el corte (peor(f) en muestra,
    optimista);
  - **evaluación:** el traslado al otro mes y la ganancia de cada semilla en el corte elegido.

**5. Criterio de recomendación, fijado de antemano.** Para el binario corregido se recomienda MVE con
el τ calculado en lugar del minimax si se cumplen las tres condiciones:
- el rango de *f* entre semillas no es mayor que el del minimax;
- el peor arrepentimiento de traslado no supera al del minimax en más de τ;
- envía menos que el minimax.

Si no se cumplen, se recomienda conservar el minimax o, si las condiciones se contradicen, discutirlo.
La recomendación **no activa** ningún corte. El catálogo `tc01` y las corridas existentes no cambian:
activar otro corte requiere un catálogo nuevo y acuerdo del grupo.

**Verificaciones del script:**
- las predicciones vueltas a predecir, en float32, son iguales a las guardadas por E01 y TC01;
- el minimax recalculado reproduce las fracciones registradas: 2,9 % y 2,8 % para E01, 4,475 % y
  2,8 % para TC01;
- las ganancias en esas fracciones coinciden con `resultados.json`.

## 12. Resultados de CE01

- **Resumen versionado:** `resultados/ce01_estabilidad_corte.json`, sin datos por cliente.
- **Figuras:** `docs/figuras/ce01_curvas_ganancia.png`, `ce01_peor_arrepentimiento.png` y
  `ce01_sensibilidad_tau.png`.
- **Protocolo fijado antes de calcular:** el sha256 de `PLAN_PRUEBAS.md` registrado al inicio
  (`af3c670606c3…`) es el del archivo con el § 11 y sin este § 12.
- **Motivación:** el ensayo exploratorio de 2020. Ningún dato de 2020 se usó: todo con 201908 y
  201909, target versión 2. Octubre bloqueado.
- **Verificaciones, todas OK:**
  - las 20 predicciones, vueltas a predecir, son iguales a las guardadas por E01 y TC01;
  - el minimax reproduce 2,9 %, 2,8 %, 4,475 % y 2,8 %;
  - las ganancias en esas fracciones coinciden con `resultados.json`.

![Curvas de ganancia](figuras/ce01_curvas_ganancia.png)

### 1. Reentrenamiento contra corte (binario)

Ganancia del ensamble sin suavizar, 201908 / 201909, en millones. Entre paréntesis, la media ±
desvío de las semillas solas.

| Modelos | 2,9 % (3.822 / 3.870 envíos) | 4,475 % (5.897 / 5.971 envíos) |
|---|---|---|
| Anteriores (E01) | 202,9 / 250,0 (191,9 ± 1,9 / 243,6 ± 5,8) | 195,3 / 245,0 (186,3 ± 4,0 / 239,9 ± 5,3) |
| Corregidos (TC01) | 197,4 / 243,4 (195,0 ± 3,0 / 243,8 ± 6,7) | 200,8 / 253,8 (190,5 ± 4,2 / 243,2 ± 4,2) |

| Efecto (ensamble, M) | 201908 | 201909 |
|---|---|---|
| Reentrenamiento con corte 2,9 % | −5,5 | −6,6 |
| Reentrenamiento con corte 4,475 % | +5,5 | +8,8 |
| Corte (4,475 − 2,9) con los anteriores | −7,6 | −5,0 |
| Corte (4,475 − 2,9) con los corregidos | +3,4 | +10,4 |
| Interacción | +11,0 | +15,4 |

**Lectura.**
- **No hay un efecto del reentrenamiento independiente del corte.** El reentrenamiento cambió la
  forma de la curva del ensamble. Los máximos suavizados de los anteriores están en 2,72 % y 2,18 %;
  los de los corregidos, en 4,27 % y 4,42 %. Por eso cada modelo gana en su propio corte y pierde en
  el del otro.
- **Por semilla (evaluación) la preferencia no se mantiene.** Las semillas corregidas solas rinden
  igual o mejor en 2,9 % que en 4,475 %: 195,0 contra 190,5 M en agosto y 243,8 contra 243,2 M en
  septiembre. La preferencia por 4,475 % es del ensamble de 5 semillas, no de cada modelo.
- **Multiclase.** Con su corte de 2,8 %, reentrenar da 0,0 M en agosto y +3,3 M en septiembre. Con
  4,475 % los dos modelos pierden entre 9 y 23 M por mes, así que su curva no tiene el
  desplazamiento del binario.

### 2. Revisión del minimax vigente

![Peor arrepentimiento](figuras/ce01_peor_arrepentimiento.png)

- **Función objetivo y desempate:** los del § 11. En el óptimo no hay empates: el binario corregido
  da 4,475 % con 0,236 %, 4,5 % con 0,246 % y 4,35 % con 0,273 %. El desempate por la menor
  fracción no interviene.
- **Por qué elige 4,475 %.** Los dos meses tienen su máximo en la misma zona:

  | Mes | Máximo suavizado | Fracción | Máximo sin suavizar | Fracción |
  |---|---|---|---|---|
  | 201908 | 201,5 M (k = 5.624) | 4,27 % | 203,5 M (k = 5.440) | 4,13 % |
  | 201909 | 252,4 M (k = 5.891) | 4,42 % | 254,4 M (k = 5.989) | 4,49 % |

  En 4,475 % el arrepentimiento es de 0,24 % en agosto, que es el que manda, y de 0,14 % en
  septiembre.
- **El 2,9 % cae en un valle de la curva corregida.** Ahí el peor arrepentimiento es 2,95 %, con
  septiembre en 2,95 % y agosto en 1,41 %.
- **Binario anterior.** Su minimax, 2,9 % con 0,866 %, casi empata con 2,45 % (0,872 %): también
  estaba sobre una zona plana.
- **¿La meseta es contigua?** No. Para el binario corregido, el conjunto {f : peor(f) ≤ peor* + τ}
  es así:

| τ | Tramos | Envíos 201908 | Ganancia suavizada en el conjunto, 201908 / 201909 (M) |
|---|---|---|---|
| 0,25 % | [4,30 – 4,525] | 5.667–5.963 | 200,6–201,3 / 251,3–252,4 |
| 0,5 % | [3,925 – 3,95] · [4,20 – 4,575] | 5.173–6.029 | 200,1–201,5 / 250,6–252,4 |
| 1 % | [3,70 – 4,65] | 4.876–6.128 | 199,0–201,5 / 249,4–252,4 |
| 1,5 % | [2,25 – 2,375] · [3,125 – 3,30] · [3,625 – 4,70] | 2.965–6.194 | 198,3–201,5 / 248,0–252,4 |
| 2 % | [2,15 – 2,45] · [3,025 – 4,725] | 2.834–6.227 | 197,1–201,5 / 246,7–252,4 |
| 3 % | [2,025 – 2,625] · [2,875 – 4,825] | 2.669–6.359 | 195,0–201,5 / 244,3–252,4 |
| 5 % | [1,85 – 5,025] | 2.438–6.622 | 191,2–201,5 / 239,7–252,4 |

- **Dos zonas.** Hay dos zonas casi equivalentes, una cerca de 2,2 % y otra de 3,7 % a 4,65 %,
  separadas por un valle de 2,5 % a 3,0 %. La zona baja vuelve a entrar con τ ≥ 1,5 %.
- **Dentro de la zona alta,** recorrerla (τ = 1 %) cambia la ganancia suavizada hasta 2,5 M en agosto
  y 3,0 M en septiembre, alrededor de 1,2 %.
- **Corrección de lo dicho antes.** El § 10 y `INTEGRACION.md` decían "meseta entre 2,5 % y 4,475 %".
  No es contigua y el 2,9 % está en el valle.

### 3. Mínimo volumen equivalente (MVE) y sensibilidad

![Sensibilidad a τ](figuras/ce01_sensibilidad_tau.png)

**τ calculado con el error estándar entre semillas.**

| Objetivo | Modelos | τ | Minimax | MVE |
|---|---|---|---|---|
| Binario | anteriores | 0,78 % | 2,9 % | 2,375 % |
| Binario | corregidos | **0,82 %** | 4,475 % | **3,85 %** (5.074 / 5.137 envíos, −14 %) |
| Multiclase | anteriores | 0,92 % | 2,8 % | 2,6 % |
| Multiclase | corregidos | 0,88 % | 2,8 % | 2,525 % |

**Sensibilidad del binario corregido.** "Selección" son las cifras en los meses con que se elige, en
muestra. "Evaluación" es el traslado al otro mes y la fracción que elige cada semilla sola.

| τ | *f* | Envíos 201908 | Selección: ganancia 201908 / 201909 (M) | Selección: peor arrepentimiento | Evaluación: peor traslado | Evaluación: *f* por semilla |
|---|---|---|---|---|---|---|
| 0 (minimax) | 4,475 % | 5.897 | 200,8 / 253,8 | 0,24 % | **0,55 %** | 2,475–4,075 % |
| 0,25 % | 4,30 % | 5.667 | 200,6 / 253,6 | 0,44 % | 0,80 % | 2,325–4,05 % |
| 0,5 % | 3,925 % | 5.173 | 200,9 / 252,0 | 0,68 % | 0,69 % | 2,30–4,025 % |
| **0,82 % (calculado)** | **3,85 %** | 5.074 | 199,3 / 252,5 | 0,99 % | 2,29 % | 2,275–3,975 % |
| 1 % | 3,70 % | 4.876 | 199,2 / 248,1 | 1,23 % | 1,76 % | 2,25–3,20 % |
| 1,5 % | 2,25 % | 2.965 | 199,0 / 250,8 | 1,71 % | 1,58 % | 2,175–2,65 % |
| 2 % | 2,15 % | 2.834 | 197,1 / 248,9 | 2,23 % | 2,10 % | 2,075–2,575 % |
| 3 % | 2,025 % | 2.669 | 195,0 / 242,5 | 3,20 % | 7,07 % | 1,875–2,275 % |
| 5 % | 1,85 % | 2.438 | 191,5 / 243,4 | 5,10 % | 8,46 % | 1,75–2,075 % |

**Traslados del binario corregido.**
- **Minimax:** elegido en agosto (4,275 %) da 252,3 M en septiembre, con 0,55 % de arrepentimiento;
  elegido en septiembre (4,40 %) da 202,4 M en agosto, con 0,43 %.
- **MVE con τ calculado:** elegido en agosto (2,475 %) da 245,8 M en septiembre, con 2,29 %; elegido
  en septiembre (3,825 %) da 198,0 M en agosto, con 1,08 %. Con un solo mes, agosto tiene su propia
  zona baja dentro de τ, por eso el traslado empeora.

**Estabilidad entre semillas (evaluación).**

| Modelos | Minimax | MVE con τ calculado |
|---|---|---|
| Binario corregido | 2,475 · 4,075 · 2,65 · 2,825 · 3,425 % (rango 1,60 pp) | 2,275 · 3,975 · 2,40 · 2,60 · 3,25 % (rango 1,70 pp) |
| Binario anterior | 3,875 · 2,975 · 2,50 · 2,275 · 2,80 % (rango 1,60 pp) | 2,375 · 2,65 · 2,35 · 2,20 · 2,575 % (rango 0,45 pp) |
| Multiclase corregido | 2,70 · 3,275 · 2,45 · 3,375 · 3,475 % (rango 1,03 pp) | rango 0,78 pp |

La fracción del ensamble del binario corregido, 4,475 %, queda **fuera** del rango de las semillas
solas. Tres de las cinco eligen menos de 2,9 %.

### 4. Criterio del § 11 y recomendación

| Condición (binario corregido, MVE con τ = 0,82 % contra minimax) | Resultado |
|---|---|
| 1. Rango de *f* entre semillas no mayor | **No** (1,70 contra 1,60 pp) |
| 2. Peor traslado no mayor que el del minimax + τ | **No** (2,29 % contra 0,55 % + 0,82 %) |
| 3. Envía menos | Sí (3,85 % contra 4,475 %) |

⇒ **Según el criterio fijado, MVE no se recomienda en lugar del minimax.** No se activa ningún corte:
`tc01` y las corridas existentes no cambian.

**Recomendación (para discutir antes de activar otro corte).**
1. **No reemplazar el corte por MVE con τ = 0,82 %.** Manda menos, pero es menos estable y traslada
   peor.
2. **El corte del binario corregido está mal determinado con 2 meses y 5 semillas.**
   - Las semillas solas eligen entre 2,5 % y 4,1 %, y el ensamble queda fuera de ese rango.
   - Hay dos zonas casi equivalentes. La baja, cerca de 2,2 %, queda a unos 1,5 puntos de
     arrepentimiento del óptimo.
   - Con τ = 1,5 % aparece una solución de 2,25 % con mejor estabilidad: rango de semillas 0,48 pp y
     traslado 1,58 %. Pero esa τ no surge de la regla fijada, y elegirla ahora sería ajustar mirando
     el resultado.
3. **Próximo paso propuesto (CE02, offline, sólo con 2019).** Bajar el ruido del ensamble antes de
   volver a elegir: por ejemplo, 20 semillas en lugar de 5. Después, aplicar sin cambios el minimax y
   el MVE de este protocolo, y además, como variante fijada de antemano, evaluar el corte bajo una
   caída simulada de la prevalencia de BAJA+2 en 201908–201909. Requiere reentrenar y queda para
   acordar.
4. **Hasta entonces.** La decisión de qué catálogo usar en vivo es del grupo:
   - `tc01` (4,475 %), según el protocolo § 9;
   - `e01` (2,9 %), disponible con `--catalogo e01`.

   El multiclase tiene un corte más estable (2,8 %, zona contigua), pero traslada peor (3,5 %) y la
   regla de E02 no lo adopta como recomendación.

## 13. CE02 — ensambles de 20 semillas (protocolo, escrito antes de entrenar)

Rama `martin/estabilidad-20-semillas`.
- **Scripts:** `experimentos/ce02_composicion.py` (semillas y composiciones), `ce02_entrenar.py`
  (modelos) y `ce02_analisis.py` (comparación).
- **Registro previo, versionado:** `resultados/ce02_composicion.json` (sha256 `5f430c8f5e6c…`).
- **Motivación:** CE01 (§ 12) mostró que, con 5 semillas, el corte del binario corregido está mal
  determinado.
- **Datos:** **201908 y 201909, los dos meses de desarrollo.** Son los meses en que se elige el corte
  y también en que se lo mide; la única medida fuera de muestra es el traslado entre ellos. Octubre
  sigue bloqueado (`evaluacion/particiones.py`). No se usa nada de 2020.

**Modelos.**
- **Target:** versión 2 (`RUTAS.target_2019_v2`), el mismo de TC01.
- **Igual que E01/TC01:**
  - las 760 features;
  - entrenamiento 201903–201906;
  - los hiperparámetros y las 300 rondas;
  - el binado (`max_bin` 255, `data_random_seed` 1);
  - 8 hilos para entrenar.
- **Objetivos:** binario (BAJA+1 ∪ BAJA+2) y multiclase con peso 1 (score P(BAJA+2)).
- **Semillas:** 20261124 + *i*, con *i* = 0…19.
  - Las 5 primeras, 20261124–20261128, son las de TC01 y se reutilizan, previa comprobación de
    compatibilidad.
  - Las 10 primeras coinciden con `SEMILLAS` de E01.
  - Se entrenan 15 nuevas por objetivo: 20261129–20261143.
- **Compatibilidad, antes de entrenar las nuevas:**
  1. la configuración es igual a TC01;
  2. el train es igual a TC01 (mismas clases);
  3. los 10 modelos de TC01 reproducen sus predicciones guardadas;
  4. **se reentrena el binario de la semilla 20261124 y debe dar predicciones idénticas a las de
     TC01**. Así queda probado que las semillas nuevas se entrenan en las mismas condiciones.
- **Durante la corrida** la máquina se mantiene despierta (`SetThreadExecutionState`). Si la corrida
  se interrumpe, se reanuda con los modelos ya guardados.

**Composición de los ensambles** (índices sobre la lista de 20 semillas):
- **anidados:** 5 = semillas 0–4 (el ensamble de TC01), 10 = 0–9 y 20 = 0–19;
- **disjuntos:** cuatro de 5 ({0–4}, {5–9}, {10–14}, {15–19}) y dos de 10 ({0–9}, {10–19});
- **aleatorios:** 200 subconjuntos de 5 y 200 de 10, sin repetición, con `numpy default_rng(20261125
  + tamaño)`. Están en el registro.

Ensamble = promedio de probabilidades, como en el pipeline.

**Comparaciones:**
1. **Ganancia y curvas** de los ensambles anidados de 5, 10 y 20, por objetivo y mes:
   - ganancia sin suavizar y suavizada en su corte minimax;
   - máximo suavizado y su fracción;
   - AUC de BAJA+2;
   - ganancia de cada semilla sola (20), con media y desvío.
2. **Corte minimax y sensibilidad a la composición.** El minimax es el de § 4 y § 11, sin cambios.
   - Para cada composición (anidados, disjuntos y aleatorios) se informa su fracción.
   - Para los aleatorios, la distribución: mínimo, p10, mediana, p90 y máximo.
   - El arrepentimiento de cada elección **medido sobre la curva del ensamble de 20**, la mejor
     estimación disponible.
   - El MVE de CE01 sobre el ensamble de 20, con su τ (error estándar entre semillas) y la
     sensibilidad a τ.
   - El traslado entre agosto y septiembre.
3. **Estabilidad de rankings y de clientes seleccionados:**
   - correlación de rangos y Jaccard de los enviados entre ensambles **disjuntos** del mismo tamaño
     (6 pares de 5 y 1 par de 10);
   - lo mismo entre anidados contra el de 20;
   - con la misma *k*: la del 2,9 % y la del minimax del ensamble de 20.
4. **Reducción simulada de BAJA+2.** Procedimiento y supuestos fijados acá:
   - **Qué se conserva:** los **scores**, la cantidad de clientes, el costo por envío (27.500) y el
     premio (1.100.000).
   - **Qué cambia:** cada BAJA+2 deja de pagar con probabilidad ρ, en forma **uniforme e independiente
     del score**. Es decir, la caída no se concentra arriba ni abajo del ranking.
   - **Cálculo exacto, sin muestreo:** la ganancia esperada es

     E[G_ρ(k)] = 1.100.000 · (1 − ρ) · TP(k) − 27.500 · k.

     La curva se suaviza igual que la original.
   - **Grilla:** ρ ∈ {0; 0,10; 0,20; 0,33; 0,50}.
     - 0,33 es la caída máxima de prevalencia **observada entre meses permitidos de 2019**: de 0,616 %
       en 201903 a 0,412 % en 201908 (`resultados/tc01_target_2019_v2.json`).
     - 0,50 es un estrés más allá de lo observado en 2019.
     - ρ = 0 es el resultado original y se informa junto a los simulados.
   - **Qué no representa:**
     - cambios en los scores, ni drift de features;
     - que las bajas perdidas sean las de score alto o bajo;
     - variación en la cantidad de clientes.
   - **Se informa, por objetivo, mes y ρ:**
     - la ganancia esperada y el arrepentimiento (contra el máximo de la curva ρ) de los cortes
       candidatos: 2,9 %, 4,475 %, minimax de 5, 10 y 20, y MVE de 20;
     - la fracción que elegiría el minimax sobre la curva ρ.
5. **Tiempo de inferencia.**
   - **Medido:** cada modelo se predice sobre 201909 (133.419 filas) con 4 hilos, como en el pipeline,
     ambos objetivos, después de una predicción de calentamiento.
   - **Ensamble:** su tiempo es la suma de sus modelos, porque el pipeline los predice en secuencia.
   - **Proyección mensual (estimada):** se escala a 153.000 filas, como en 202006, y se suma la parte
     no inferencial medida en la secuencia `tc01`.

**Regla de recomendación, fijada de antemano:**
- **Tamaño del ensamble:** el menor N ∈ {5, 10, 20} que cumpla las dos condiciones.
  - **(a) Estabilidad del corte.** Al menos el 80 % de los subconjuntos aleatorios de tamaño N eligen
    una fracción dentro del conjunto equivalente del ensamble de 20: {f : peor₂₀(f) ≤ peor₂₀* + τ₂₀},
    con τ₂₀ calculado como en CE01. Para N = 20, se cumple por definición.
  - **(b) Tiempo.** La inferencia estimada de las dos estrategias juntas no supera 450 s por mes, el
    50 % del límite de 15 minutos.

  Si ningún N < 20 cumple (a) y 20 cumple (b), se recomienda 20. Si 20 no cumple (b), se recomienda el
  mayor N que la cumpla y se registra la pérdida de estabilidad.
- **Corte:** el minimax del ensamble recomendado. Se recomienda en cambio su MVE (τ de CE01) sólo si,
  con ρ = 0,33, el arrepentimiento del minimax supera al del MVE en más de τ en algún mes. Es la
  protección ante menos BAJA+2 que justificó el MVE en § 11.
- **Activación:** no se activa ningún catálogo. La activación se decide después de revisar estos
  resultados.

## 14. Resultados de CE02

- **Modelos:** `ejecuciones/ce02/20261125T094345_13976`, con 20 semillas por objetivo.
- **Resumen versionado:** `resultados/ce02_ensambles_20.json`, sin datos por cliente.
- **Figuras:** `docs/figuras/ce02_curvas_ganancia.png`, `ce02_minimax_composicion.png` y
  `ce02_reduccion_baja2.png`.
- **Fijado antes de entrenar:**
  - el sha256 de `PLAN_PRUEBAS.md` registrado al inicio (`b520a607ade4…`) es el del archivo con el
    § 13 y sin este § 14;
  - la composición usada es la registrada antes de entrenar (sha256 `5f430c8f5e6c…`).
- **Compatibilidad, todas OK:**
  - configuración, target y train iguales a TC01;
  - los 10 modelos de TC01 reproducen sus predicciones;
  - **el binario de la semilla 20261124, reentrenado, predice exactamente igual que en TC01**.
- **Entrenamiento:** las 15 semillas nuevas llevaron 8.272 s en total; el binario tardó 131–200 s
  por semilla y el multiclase, 291–520 s.
- **Datos:** 201908 y 201909 son de desarrollo: se elige y se mide en ellos, y el traslado es la única
  medida fuera del mes. Octubre no se leyó.

### 1. Ganancia y curvas (ensambles anidados, cada uno en su corte minimax)

![Curvas](figuras/ce02_curvas_ganancia.png)

| Objetivo | Semillas | *f* minimax | Envíos ago / sep | Ensamble ago / sep (M) | Máximo suavizado ago / sep (fracción) | AUC BAJA+2 ago / sep | Semillas solas en el corte, ago / sep (M) |
|---|---|---|---|---|---|---|---|
| Binario | 5 (TC01) | 4,475 % | 5.897 / 5.971 | 200,8 / 253,8 | 201,5 (4,27 %) / 252,4 (4,42 %) | 0,9094 / 0,9080 | 190,5 ± 4,2 / 243,2 ± 4,2 |
| | 10 | 4,25 % | 5.601 / 5.671 | 200,2 / 250,0 | 203,8 (4,48 %) / 254,1 (3,85 %) | 0,9103 / 0,9090 | 193,0 ± 3,8 / 242,5 ± 4,3 |
| | **20** | **3,675 %** | 4.843 / 4.904 | 203,4 / 252,3 | 203,1 (2,55 %) / 253,0 (4,07 %) | 0,9103 / 0,9090 | 193,6 ± 3,0 / 244,4 ± 5,1 |
| Multiclase | 5 (TC01) | 2,8 % | 3.690 / 3.736 | 208,7 / 253,7 | 209,8 (2,80 %) / 252,5 (2,29 %) | 0,9079 / 0,9059 | 198,6 ± 5,4 / 245,1 ± 4,4 |
| | 10 | 2,9 % | 3.822 / 3.870 | 209,5 / 255,5 | 209,8 (3,06 %) / 255,0 (2,76 %) | 0,9076 / 0,9062 | 197,2 ± 5,7 / 247,2 ± 4,3 |
| | **20** | **2,775 %** | 3.657 / 3.703 | 208,5 / 253,5 | 209,6 (2,61 %) / 255,4 (2,96 %) | 0,9071 / 0,9064 | 197,2 ± 5,4 / 243,9 ± 5,1 |

**Lectura.**
- **El AUC y la ganancia máxima casi no cambian con el tamaño.** Lo que cambia es **dónde** cae el corte.
- **Con 20 semillas, el máximo suavizado del binario de agosto vuelve a 2,55 %.** Con 5 estaba en
  4,27 %, así que el corrimiento que vio TC01 era en buena parte ruido del ensamble de 5.

### 2. Corte minimax y sensibilidad a la composición

![Composición](figuras/ce02_minimax_composicion.png)

**Conjunto equivalente del ensamble de 20.** Es {f : peor₂₀(f) ≤ peor₂₀* + τ₂₀}, con τ₂₀ igual al
error estándar entre semillas.
- **Binario:** τ₂₀ = 0,38 %. Son **dos tramos, 2,35–2,525 % y 3,55–3,95 %**: las dos zonas persisten
  con 20 semillas.
- **Multiclase:** τ₂₀ = 0,48 %. Un solo tramo, 2,725–2,925 %.

| Objetivo | Composición | *f* elegidas | Dentro del equivalente de 20 | Peor arrepentimiento medido sobre la curva de 20 |
|---|---|---|---|---|
| Binario | anidados 5 · 10 · 20 | 4,475 · 4,25 · 3,675 % | no · no · sí | 2,40 · 1,81 · 0,63 % |
| | disjuntos de 5 | 4,475 · 4,05 · 2,475 · 3,875 % | — | — |
| | disjuntos de 10 | 4,25 · 2,625 % | — | — |
| | 200 aleatorios de 5 | mediana 3,325 % (p10 2,40 – p90 3,90; 2,15–4,35) | **41,5 %** | mediana 1,22 % (p90 2,02) |
| | 200 aleatorios de 10 | mediana 3,65 % (p10 2,40 – p90 3,95; 2,20–4,50) | **73,0 %** | mediana 0,81 % (p90 1,51) |
| Multiclase | anidados 5 · 10 · 20 | 2,8 · 2,9 · 2,775 % | sí · sí · sí | 0,62 · 1,01 · 0,61 % |
| | disjuntos de 5 | 2,8 · 3,0 · 2,725 · 2,825 % | — | — |
| | disjuntos de 10 | 2,9 · 2,775 % | — | — |
| | 200 aleatorios de 5 | mediana 2,875 % (p10 2,70 – p90 3,10; 2,275–3,275) | 52,5 % | mediana 1,09 % (p90 1,90) |
| | 200 aleatorios de 10 | mediana 2,80 % (p10 2,675 – p90 3,05; 2,30–3,25) | 55,5 % | mediana 1,01 % (p90 1,80) |

- **Binario: el corte se reparte entre las dos zonas.** Con 5 semillas, el 40 % de los ensambles
  elige menos de 3 % y el 39 % elige 3,5 % o más. Con 10, el 31,5 % y el 63,5 %.
- **El 4,475 % de TC01 era una elección de un ensamble de 5.** Medido sobre la curva de 20 queda fuera
  del conjunto equivalente, con 2,4 % de arrepentimiento.
- **Multiclase: el corte es estable con cualquier tamaño.** El desvío entre subconjuntos es de
  0,15–0,18 pp. Si "dentro del equivalente" no llega al 80 %, es porque ese conjunto es angosto
  (0,2 pp), no por dispersión.
- **Semillas solas.** Cada una de las 20 elegiría entre 2,475 % y 4,075 % en el binario (mediana
  3,225 %) y entre 2,325 % y 3,775 % en el multiclase.

**MVE sobre el ensamble de 20.**

| | Binario | Multiclase |
|---|---|---|
| τ₂₀ | 0,38 % | 0,48 % |
| MVE con τ₂₀ | **2,35 %** (envíos 3.097 / 3.136) | 2,725 % |
| Sensibilidad: τ = 0 · 0,25 · 0,5 · 1 · 2 · 5 % | 3,675 · 2,375 · 2,325 · 2,25 · 2,125 · 1,90 % | 2,775 · 2,75 · 2,725 · 2,675 · 2,475 · 1,925 % |
| Selección, en muestra: ganancia ago / sep (M) del MVE | 200,8 / 251,5 (arrepentimiento 0,9 / 0,7 %) | 208,2 / 252,0 (0,3 / 1,0 %) |

**Traslado** (evaluación fuera del mes; ensamble de 20):

| Objetivo | Procedimiento | ago → sep | sep → ago |
|---|---|---|---|
| Binario | minimax | 2,55 % · 249,6 M · 1,05 % | 4,075 % · 199,9 M · 1,31 % |
| | MVE | 2,45 % · 253,3 M · **0,75 %** | 3,80 % · 202,2 M · **0,66 %** |
| Multiclase | minimax | 2,60 % · 250,0 M · 2,09 % | 2,95 % · 208,8 M · 1,20 % |
| | MVE | 2,425 % · 247,6 M · 2,67 % | 2,80 % · 207,6 M · 0,62 % |

### 3. Estabilidad de rankings y clientes seleccionados

Jaccard de los enviados con la misma *k* (la del 2,9 %) y correlación de rangos, 201908 / 201909:

| Comparación | Binario: Jaccard | Binario: rangos | Multiclase: Jaccard | Multiclase: rangos |
|---|---|---|---|---|
| Disjuntos de 5 (6 pares) | 0,834–0,848 | 0,982–0,983 | 0,833–0,849 | 0,985–0,986 |
| Disjuntos de 10 | 0,873 / 0,885 | 0,991 | 0,888 / 0,881 | 0,992 |
| Anidado 5 contra 20 | 0,901 / 0,901 | 0,993 | 0,902 / 0,900 | 0,994 |
| Anidado 10 contra 20 | 0,938 / 0,942 | 0,998 | 0,944 / 0,939 | 0,998 |

Con la *k* del minimax de 20 los valores son parecidos: binario 0,844–0,857 para pares de 5 y 0,890
para el par de 10. Dos ensambles de 5 independientes coinciden en el 84 % de los enviados; dos de 10,
en el 88 %. El desacuerdo con el ensamble de 20 baja del 10 % (con 5) al 6 % (con 10).

### 4. Reducción simulada de BAJA+2 (resultados originales y simulados)

![Reducción](figuras/ce02_reduccion_baja2.png)

**Supuestos** (§ 13, sin cambios):
- scores fijos;
- cada BAJA+2 deja de pagar con probabilidad ρ, uniforme e independiente del score;
- ganancia esperada exacta;
- grilla justificada sólo con 2019: ρ = 0,33 es la caída de prevalencia observada entre meses
  permitidos.

**No representa:** drift de scores ni pérdida concentrada en una parte del ranking.

**Binario, ensamble de 20:** ganancia esperada en M, agosto / septiembre, y entre paréntesis el
arrepentimiento contra el máximo de la curva ρ.

| ρ | 2,9 % | 4,475 % (`tc01`) | minimax 20 (3,675 %) | MVE 20 (2,35 %) | Minimax sobre la curva ρ |
|---|---|---|---|---|---|
| **0 (original)** | 197,4 / 248,9 (2,1 / 1,9 %) | 199,7 / 246,1 (2,1 / 2,4 %) | **203,4 / 252,3 (0,6 / 0,6 %)** | 200,8 / 251,5 (0,9 / 0,7 %) | 3,675 % |
| 0,10 | 167,2 / 213,3 (3,0 / 2,8 %) | 163,5 / 205,1 (6,2 / 6,0 %) | 169,8 / 213,6 (3,0 / 2,7 %) | **172,2 / 217,7 (0,6 / 0,6 %)** | 2,35 % |
| 0,20 | 136,9 / 177,8 (4,3 / 5,1 %) | 127,4 / 164,0 (12,2 / 11,8 %) | 136,1 / 174,9 (6,5 / 6,7 %) | **143,6 / 183,9 (0,2 / 1,6 %)** | 2,10 % |
| **0,33** | 97,6 / 131,6 (8,3 / 9,7 %) | 80,3 / 110,7 (25,8 / 23,5 %) | 92,3 / 124,6 (15,1 / 14,7 %) | **106,5 / 140,0 (0,7 / 3,8 %)** | 1,975 % |
| 0,50 | 46,2 / 71,2 (28,0 / 23,9 %) | 18,8 / 41,0 (71,8 / 55,6 %) | 35,1 / 58,7 (47,2 / 37,4 %) | **57,8 / 82,6 (10,8 / 11,5 %)** | 1,50 % |

**Multiclase, ensamble de 20:**

| ρ | 2,9 % | 4,475 % | minimax 20 (2,775 %) | MVE 20 (2,725 %) | Minimax sobre la curva ρ |
|---|---|---|---|---|---|
| **0 (original)** | 206,2 / 257,7 (1,0 / 0,1 %) | 194,2 / 235,1 (7,5 / 8,4 %) | 208,5 / 253,5 (0,5 / 0,6 %) | 208,2 / 252,0 (0,3 / 1,0 %) | 2,775 % |
| 0,10 | 175,1 / 221,3 (1,7 / 0,0 %) | 158,6 / 195,2 (11,8 / 11,4 %) | 177,6 / 217,9 (1,0 / 0,3 %) | 177,5 / 216,8 (0,6 / 0,7 %) | 2,725 % |
| 0,20 | 143,9 / 184,9 (3,0 / 0,1 %) | 123,0 / 155,2 (17,9 / 15,7 %) | 146,7 / 182,4 (1,9 / 0,1 %) | 146,8 / 181,6 (1,3 / 0,4 %) | 2,275 % |
| **0,33** | 103,5 / 137,5 (6,1 / 4,4 %) | 76,6 / 103,3 (31,3 / 27,9 %) | 106,5 / 136,2 (4,2 / 4,0 %) | 106,9 / 135,9 (3,3 / 4,0 %) | 2,025 % |
| 0,50 | 50,6 / 75,6 (24,6 / 21,5 %) | 16,0 / 35,5 (76,7 / 63,2 %) | 54,0 / 75,8 (20,5 / 19,8 %) | 54,7 / 76,0 (18,8 / 19,3 %) | 1,30 % |

**Lectura.**
- **Binario.**
  - Sin reducción, el minimax de 20 y el MVE de 20 son prácticamente equivalentes (2,6 M de
    diferencia en agosto y 0,9 M en septiembre).
  - Con cualquier ρ > 0, el MVE queda cerca del óptimo, entre 0,2 y 3,8 % de arrepentimiento hasta ρ
    = 0,33, mientras el minimax pierde entre 2,7 y 15,1 %.
  - El 4,475 % es el que más pierde en todos los escenarios con ρ > 0.
- **Multiclase.** Sus cortes ya están en la zona baja y casi no se distinguen bajo reducción.

### 5. Tiempo de inferencia

Medido en 201909 (133.419 filas, 4 hilos, como el pipeline), sumando los modelos de cada ensamble.
El análisis corrió dos veces y las dos mediciones difieren por la carga de la máquina:

| | Por modelo (binario · multiclase) | Ensamble de 5: inferencia de las dos estrategias | de 10 | de 20 |
|---|---|---|---|---|
| Medición 1 | 3,04 · 10,28 s | 76,8 s | 153,0 s | 305,5 s |
| Medición 2 (la del JSON) | 3,01 · 11,52 s | 78,6 s | 157,5 s | 333,4 s |

- **Escala:** los ensambles están escalados linealmente a 153.000 filas, como 202006; es una
  **estimación**.
- **Mes completo estimado:** inferencia más la parte no inferencial medida en la secuencia `tc01`
  (mediana 62,9 s, con arranque):
  - 5 semillas: 140–142 s;
  - 10 semillas: 216–220 s;
  - 20 semillas: **368–396 s**, sobre un límite de 900 s.
- **Multiclase:** es el 77–79 % de la inferencia. En la máquina del vivo falta medir (T12).

### 6. Recomendación según la regla del § 13

| Objetivo | (a) Estabilidad del corte: 5 · 10 · 20 | (b) Inferencia ≤ 450 s: 5 · 10 · 20 | Tamaño | Arrepentimiento con ρ = 0,33, minimax contra MVE | Corte |
|---|---|---|---|---|---|
| Binario | no (41,5 %) · no (73,0 %) · sí | sí · sí · sí | **20** | 15,1 / 14,7 % contra 0,7 / 3,8 %: diferencia mayor que τ₂₀ | **MVE 2,35 %** |
| Multiclase | no (52,5 %) · no (55,5 %) · sí | sí · sí · sí | **20** | 4,2 / 4,0 % contra 3,3 / 4,0 %: 0,9 pp en agosto, mayor que τ₂₀ | **MVE 2,725 %** |

**Recomendación** (no activa nada; la activación se decide después de revisar estos resultados):
1. **Tamaño del ensamble: 20 semillas para el binario.**
   - Con 5 o 10, el corte depende de qué semillas se usen: elige entre dos zonas.
   - Con 20, la elección ya no depende de la composición. Las dos zonas siguen en el conjunto
     equivalente (2,35–2,525 % y 3,55–3,95 %), y los enviados coinciden en un 94 % con los del
     ensamble de 10.
   - La inferencia estimada de las dos estrategias con 20 es de 305–333 s.
2. **Multiclase: 20 según la regla.** Su corte es estable desde 5, con desvío de 0,15–0,18 pp y
   siempre entre 2,7 % y 3,0 %. Si en la máquina del vivo el tiempo no alcanza, el multiclase de 10 es
   lo primero que conviene recortar: es la alternativa y aporta tres cuartos de la inferencia.
3. **Corte del binario: 2,35 % (MVE del ensamble de 20).**
   - En los meses de desarrollo es equivalente al minimax: 0,9 / 0,7 % de arrepentimiento contra
     0,6 / 0,6 %.
   - Traslada mejor: 0,75 / 0,66 % contra 1,05 / 1,31 %.
   - Ante una caída de BAJA+2 como la observada en 2019 pierde mucho menos: 0,7 / 3,8 % contra
     15,1 / 14,7 %.
   - Manda un 36 % menos que el minimax de 20 y un 47 % menos que el 4,475 % de `tc01`.
4. **Corte del multiclase: 2,725 %.** Es una diferencia de 0,05 pp con el minimax, unos 65 envíos, y
   práctica­mente indistinguible.
5. **Para activar:** armar un catálogo nuevo con los 40 modelos y esos cortes, repetir la secuencia
   202001–202006 y medir el tiempo en la máquina del vivo. `tc01` y las corridas existentes no
   cambian.

**Limitaciones:**
- Dos meses de desarrollo: se elige y se mide en ellos. El traslado es la única medida fuera del mes.
- La simulación supone pérdida uniforme de BAJA+2 con scores fijos. Si la pérdida se concentrara
  arriba del ranking, el beneficio del corte bajo sería menor.
- Los tiempos son de la máquina de Martín, con carga variable.

## 15. CA01 — catálogo candidato de 20 semillas (protocolo, escrito antes de correr)

Rama `martin/catalogo-20-semillas`.
- **Scripts:**
  - `pipeline_competencia02/catalogo.py`: catálogos `ce02` y `ce02_b20m10`;
  - `pipeline_competencia02/correr_meses.py`: la secuencia, sin cambios de lógica;
  - `scripts/verificar_scores.py`: los scores contra los modelos originales;
  - `scripts/comparar_secuencias.py`: la comparación con `tc01`;
  - `experimentos/ca01_separar_efectos.py`: el efecto del ensamble y del corte.
- **Qué es:** un ensayo operativo del candidato que recomendó CE02 (§ 14). **No cambia el catálogo
  activo:** `catalogo.ACTIVO` sigue en `tc01` hasta terminar esta evaluación y que el grupo decida.
  `tc01`, `e01` y todas las corridas existentes se conservan.

**Catálogo candidato `ce02`** (`catalogo/estrategias_ce02.json`, con los modelos copiados en
`RUTAS.modelos/<id>/`):

| Estrategia | Rol | Modelos | Corte | Procedimiento del corte |
|---|---|---|---|---|
| `binario_ce02_20s` | recomendación provisional | 20 semillas, 20261124–20261143 | **2,35 %** | MVE del ensamble de 20 (criterio de robustez, § 11 y § 13) |
| `multiclase_p1_ce02_20s` | alternativa | 20 semillas, 20261124–20261143 | **2,725 %** | MVE del ensamble de 20 |

- **Los roles no cambian respecto de `tc01`.** El binario sigue siendo la recomendación provisional,
  con score P(BAJA+1 ∪ BAJA+2); el multiclase de peso 1 sigue siendo la alternativa, con score
  P(BAJA+2). CE02 no reevaluó los roles.
- **El 2,35 % no es el minimax.**
  - Sale del **mínimo volumen equivalente**: la menor fracción cuyo peor arrepentimiento entre
    201908 y 201909 queda a τ₂₀ = 0,38 % del mínimo (§ 11, § 13 y § 14).
  - Lo eligió la regla fijada en el § 13, porque ante una reducción simulada de BAJA+2 (ρ = 0,33)
    la diferencia con el minimax supera τ.
  - **El minimax original del ensamble de 20 da 3,675 %**, y el de 5 semillas (`tc01`), 4,475 %.
  - Ambos quedan registrados en el catálogo.
- **Del multiclase:** el minimax de 20 da 2,775 % y el MVE, 2,725 %.
- **Qué registra el catálogo:**
  - **Modelos:** archivo, semilla y sha256 de la copia y del original.
    - Los 5 de TC01 tienen su origen en `ejecuciones/ce02/<marca>/modelos/`, copias byte a byte de
      `ejecuciones/tc01/<marca>/modelos/` (comprobado en CE02).
    - Las 15 restantes son nuevas de CE02.
  - **Features:** las 760, con sha256 de los nombres (`catalogo/predictores.json`).
  - **Target:** versión 2, con el sha256 del archivo de entrenamiento.
  - **Composición:** anidada, índices 0–19 sobre `resultados/ce02_composicion.json`, con sha256 del
    registro.
  - **Corte:** fracción, procedimiento (MVE), minimax, τ₂₀ y tramos equivalentes, con su fuente en
    `resultados/ce02_ensambles_20.json`.
- **Copia de los modelos:** se reemplaza sólo la línea `feature_names`, porque los modelos de CE02 se
  entrenaron sin nombres. Cada copia se verifica: mismos árboles y predicciones idénticas, como en
  `e01` y `tc01`.

**Configuración de respaldo `ce02_b20m10`** (`catalogo/estrategias_ce02_b20m10.json`):
- binario de 20 semillas en 2,35 %, y multiclase con las **10 primeras semillas** (0–9) en 2,725 %;
- el corte del multiclase es el MVE de 20: CE02 mostró que el corte del multiclase es estable con
  cualquier tamaño, entre 2,7 % y 3,0 %;
- **sólo se prepara**: se arma el catálogo y se verifica la copia de los modelos. Se mide si en la
  máquina del vivo el de 20 no entra en el tiempo.

**Secuencia.**
- **Carpeta nueva:** `ejecuciones/entornos/secuencia_ce02_202001_202006_<marca>`, preparada con
  `--catalogo ce02`.
- **Igual a la de `tc01` (§ 10):**
  - un proceso por mes, cada archivo copiado de a uno;
  - historia inicial 201901–201912, más sólo los meses ya recibidos;
  - las mismas comprobaciones de `correr_meses.comprobar`.
- **Reintento provocado en 202003**, como en `tc01`:
  1. el proceso muere después de publicar;
  2. el mes siguiente se rechaza;
  3. el reintento reconcilia sin recalcular;
  4. un nuevo intento se rechaza sin cambios.
- **Tiempo mensual:** pared del proceso, desde antes de lanzarlo (arranque del intérprete, imports y
  copia de la entrada a `input/`) hasta la salida publicada y el reporte acumulado regenerado.
  - En 202003 se suman los dos intentos que hacen trabajo.
  - La preparación se mide aparte.
- **Memoria:** pico de working set y de commit privado del proceso, del `reporte.json` del mes.
- **Mientras corre,** la máquina se mantiene despierta.

**Verificaciones, en los seis meses:**
1. **Scores contra los modelos originales** (`scripts/verificar_scores.py`): cada semilla, el
   ensamble, las decisiones y la salida oficial, bit a bit.
2. **Secuencia:** decisiones de las dos estrategias, historia, reporte acumulado y retrospectiva según
   los meses recibidos (`correr_meses.comprobar`).
3. **Recuperación ante el fallo intermedio:** los pasos 1 a 4 del reintento.
4. **Identidad con `tc01`:** el promedio de las 5 primeras semillas del candidato debe ser **idéntico**
   a la probabilidad publicada por `tc01` en cada mes. Es la base para separar efectos.

**Comparación con `tc01`, por mes** (`secuencia_tc01_202001_202006_20261125T082349`):
- **Ganancia retrospectiva:** sólo cuando el target está completo, es decir 202001–202004. 202005 queda
  parcial y 202006 pendiente.
- **Envíos y clientes:** cantidad de envíos, Jaccard de los enviados y correlación de rangos del score.
- **Scores y anomalías:** distribución del score (cuantiles, media y probabilidad mínima enviada) y
  alertas y anomalías del reporte, que deben ser iguales: dependen de la entrada, no del catálogo.
- **Tiempo total y memoria pico.**

**Separación de efectos**, con las predicciones guardadas (`diagnosticos/<mes>/predicciones_<mes>.parquet`
del candidato, que tiene cada semilla). No se reentrena ni se vuelve a predecir.
- **Binario,** grilla de 2 × 2 más una referencia:

  | | corte 4,475 % (`tc01`) | corte 2,35 % (candidato) | referencia: minimax de 20, 3,675 % |
  |---|---|---|---|
  | **Ensamble de 5** (semillas 0–4 = `tc01`) | `tc01` publicado | efecto del corte solo | |
  | **Ensamble de 20** | efecto del ensamble solo | candidato publicado | ✓ |

- **Efectos que se informan:**
  - el del **ensamble**, con el corte fijo en cada uno de los dos cortes;
  - el del **corte**, con el ensamble fijo en cada uno de los dos ensambles;
  - la **interacción**: total − ensamble − corte.
- **Multiclase:** lo mismo, con el 2,8 % de `tc01` y el 2,725 % del candidato. También el ensamble de
  10 (semillas 0–9), el de la configuración de respaldo.
- **Por mes:** envíos, Jaccard contra `tc01` y, con target completo, la ganancia y los BAJA+2 enviados.

**Uso de los resultados de 2020 (R1).**
- **Todo lo de 2020 es exploratorio** y queda identificado como tal en cada archivo.
- **Las ganancias retrospectivas no son un criterio:** no cambian el tamaño, los cortes ni los roles,
  que se eligieron sólo con 201908–201909. Se informan para monitoreo.

**Criterio de activación, fijado antes de correr.** Se recomienda activar `ce02` si se cumple todo lo
siguiente:
1. **Verificaciones:** todas pasan, en los seis meses.
2. **Tiempo en esta máquina:** cada mes tarda ≤ 450 s de pared, la mitad del límite de 900 s, como
   margen para una máquina más lenta. En 202003 se mide cada intento.
3. **Memoria:** el pico de commit privado es ≤ 8 GB, la mitad de la RAM de esta máquina (15,7 GB).

Además:
- **El tiempo en la máquina del vivo (T12) es condición para usarlo en vivo.** Si esta no es esa
  máquina, la recomendación queda condicionada a esa medición.
- **Si el criterio 2 o 3 falla,** se mide `ce02_b20m10` antes de recomendar.
- **La activación** (`catalogo.ACTIVO = "ce02"`) la decide el grupo y no se hace en esta rama.

## 16. Resultados de CA01

**Corridas:**
- **Candidato:** `ejecuciones/entornos/secuencia_ce02_202001_202006_20261125T143926`. Resumen en
  `resultados/i06_secuencia_ce02_202001_202006.json`.
- **Comparación con `tc01`:** `resultados/i07_comparacion_secuencias_tc01_ce02.json`.
- **Separación de efectos:** `resultados/ca01_separacion_efectos.json`.
- **Medición alternada de tiempos:** `resultados/ca01_tiempos_catalogos_202001.json`.
- **Catálogos:** `catalogo/estrategias_ce02.json` y `catalogo/estrategias_ce02_b20m10.json`.
  `catalogo.ACTIVO` sigue en `tc01`.

> **Todo lo de 2020 es exploratorio (R1).** Las ganancias retrospectivas no cambian el tamaño, los
> cortes ni los roles, que se eligieron sólo con 201908–201909.

### 1. Verificaciones

| Verificación | Resultado |
|---|---|
| Copia de los 40 modelos (árboles y predicciones idénticas; sha256 en el catálogo) | ✓ |
| Las 5 primeras semillas de cada objetivo son byte a byte los modelos de `tc01` | ✓ |
| Secuencia, en los 6 meses: estado, integridad, salida oficial, decisiones de las dos estrategias, historia sin huecos, lecturas permitidas, reporte acumulado y retrospectiva según los meses recibidos | ✓ |
| Reintento en 202003: (a) muere tras publicar, código 3 · (b) 202004 rechazado, código 4, sin cambios · (c) reconcilia sin recalcular, código 0 · (d) nuevo intento rechazado, sin cambios | ✓ |
| Scores contra los modelos originales (`verificar_scores.py`), en los 6 meses: 40 semillas, ensambles, decisiones y salida oficial bit a bit | ✓ (`resultados/ca01_verificacion_scores.json`) |
| Identidad con `tc01`: el promedio de las semillas 0–4 del candidato es **idéntico** a la probabilidad publicada por `tc01`, en los 6 meses y en los dos objetivos | ✓ |
| Las celdas `tc01` y candidato de la separación de efectos reproducen la ganancia retrospectiva de cada corrida | ✓ |

### 2. Comparación con `tc01` por mes

**Recomendación (binario).** Las columnas de envíos y de score van `tc01` → candidato.

| Mes | Envíos | Jaccard de enviados | Correlación de rangos del score | Probabilidad mínima enviada | Ganancia retrospectiva (M) |
|---|---|---|---|---|---|
| 202001 | 6.397 → 3.359 | 0,525 | 0,9927 | 0,032 → 0,066 | 233,3 → **259,6** |
| 202002 | 6.542 → 3.436 | 0,525 | 0,9925 | 0,039 → 0,078 | −11,6 → **37,5** |
| 202003 | 6.638 → 3.486 | 0,525 | 0,9929 | 0,036 → 0,071 | 131,0 → **170,3** |
| 202004 | 6.661 → 3.498 | 0,525 | 0,9925 | 0,041 → 0,080 | 177,6 → **176,6** |
| 202005 | 6.725 → 3.532 | 0,525 | 0,9928 | 0,042 → 0,080 | parcial |
| 202006 | 6.834 → 3.589 | 0,521 | 0,9883 | 0,140 → 0,197 | pendiente |

**Alternativa (multiclase).**

| Mes | Envíos | Jaccard de enviados | Ganancia retrospectiva (M) |
|---|---|---|---|
| 202001 | 4.003 → 3.895 | 0,889 | 256,2 → 255,9 |
| 202002 | 4.094 → 3.984 | 0,881 | 29,3 → 31,2 |
| 202003 | 4.153 → 4.042 | 0,888 | 153,1 → 152,8 |
| 202004 | 4.168 → 4.056 | 0,882 | 180,2 → 182,2 |
| 202005 | 4.208 → 4.095 | 0,884 | parcial |
| 202006 | 4.276 → 4.162 | 0,762 | pendiente |

**Acumulado 202001–202004, con target completo (exploratorio):**
- binario: 530,2 M → **644,1 M**;
- multiclase: 618,8 M → 622,1 M.

**Distribución de scores y anomalías:**
- **Score:** la distribución casi no cambia entre `tc01` y el candidato.
  - Binario: media de 0,0088 → 0,0088 en 202001 y de 0,0318 → 0,0315 en 202006.
  - Percentil 99: 0,154 → 0,154 y 0,335 → 0,322.
  - El ensamble de 20 tiene algo menos de scores extremos: más de 0,5 hay 518 → 510 en 202001.
- **Anomalías:** el estado de calidad y las reglas de incidentes son **iguales** en las dos corridas
  todos los meses, porque dependen de la entrada y no del catálogo.
  - Columnas observadas en cero: 6 en 202002 y 47 en 202006.
  - Todos los meses hay clientes sin historia y lags por fila distintos del calendario.
- **202006 vuelve a ser el mes anómalo** (§ 3 y E06):
  - la probabilidad mínima enviada se triplica;
  - la coincidencia entre estrategias del candidato baja de 0,70–0,73 a 0,50;
  - el ensamble de 20 se separa más del de 5: Jaccard de 0,77 en el corte de `tc01`, contra 0,90 en
    los otros meses.

  Las columnas en cero afectan distinto a las semillas nuevas.

**Tiempo y memoria** (pared del proceso, con arranque; en 202003, suma de los dos intentos):

| Mes | `tc01` (s) | Candidato (s) | Inferencia del candidato, binario + multiclase (s) | Commit privado pico, `tc01` → candidato (MB) |
|---|---|---|---|---|
| 202001 | 161,1 | **431,9** | 83 + 283 | 4.023 → 4.019 |
| 202002 | 135,3 | **524,2** | 111 + 352 | 4.076 → 4.079 |
| 202003 | 261,7 | **698,2** | 127 + 466 | 4.115 → 4.123 |
| 202004 | 170,5 | **729,7** | 144 + 487 | 4.132 → 4.130 |
| 202005 | 181,8 | **695,5** | 148 + 456 | 4.168 → 4.170 |
| 202006 | 143,2 | **706,3** | 148 + 478 | 4.196 → 4.205 |

- **La memoria no cambia:** los modelos pesan poco frente a las features.
- **El tiempo creció de mes a mes** porque la inferencia por modelo se frenó: el binario pasó de 4,2 a
  7,4 s por modelo.
- **La máquina es una laptop** (i7-1165G7, 4 núcleos y 8 hilos, 15,7 GB), que corrió a 1,2 GHz con
  otras aplicaciones abiertas. No es la máquina del vivo.
- **Las dos secuencias no se corrieron en las mismas condiciones.** Por eso se midió aparte en forma
  alternada.

**Medición alternada en 202001** (142.929 clientes), en el orden `tc01`, `ce02`, `ce02_b20m10`,
`ce02_b20m10`, `ce02`, `tc01`, cada corrida en una carpeta nueva:

| Catálogo | Modelos | Pared, repetición 1 · 2 (s) | Inferencia, repetición 1 · 2 (s) |
|---|---|---|---|
| `tc01` | 5 + 5 | 231,2 · 125,4 | 154 · 83 |
| `ce02` | 20 + 20 | 636,2 · 448,9 | 559 · 404 |
| `ce02_b20m10` | 20 + 10 | 294,6 · 346,8 | 245 · 283 |

- **Variabilidad:** el mismo catálogo varía hasta 1,8 veces entre repeticiones, así que las
  comparaciones valen como cociente aproximado.
- **Cociente de inferencia contra el `tc01` contiguo:** `ce02` necesita 3,6–4,9 veces la de `tc01`;
  `ce02_b20m10`, 1,6–3,4 veces.

### 3. Separación de efectos (predicciones guardadas, exploratorio)

**Binario.** Ganancia en millones; la diferencia total es candidato − `tc01`:

| Mes | Total | Ensamble, con corte 4,475 % | Ensamble, con corte 2,35 % | Corte, con ensamble de 5 | Corte, con ensamble de 20 | Interacción |
|---|---|---|---|---|---|---|
| 202001 | +26,3 | +2,2 | 0,0 | +26,3 | +24,1 | −2,2 |
| 202002 | +49,1 | −1,1 | −1,1 | +50,2 | +50,2 | 0,0 |
| 202003 | +39,4 | +2,2 | +2,2 | +37,2 | +37,2 | 0,0 |
| 202004 | −1,0 | −1,1 | +1,1 | −2,1 | +0,1 | +2,2 |
| **Suma** | **+113,8** | **+2,2** | **+2,2** | **+111,6** | **+111,6** | 0,0 |

- **Casi toda la diferencia es efecto del corte.**
  - El ensamble de 20 mueve la ganancia en ±1–2 BAJA+2 por mes, es decir ±2,2 M.
  - Su AUC de BAJA+2 es prácticamente igual: 0,9381 contra 0,9366 en 202001.
- **Referencia, minimax de 20 (3,675 %):** acumulado de 604,3 M, entre `tc01` (530,2 M) y el candidato
  (644,1 M).
- **Coincidencia con `tc01`:** con el mismo corte de 4,475 %, el ensamble de 20 coincide con `tc01` en
  el 90 % de los enviados (77 % en 202006). Con el corte del candidato coincide en el 52 %, porque
  manda la mitad.

**Multiclase.**
- **Diferencias:** todas las celdas quedan dentro de ±3,3 M por mes, es decir ±3 BAJA+2.
- **Acumulado:**
  - ensamble de 5: 618,8 M con el 2,8 % y 622,1 M con el 2,725 %;
  - ensamble de 10: 624,3 M y 627,6 M;
  - ensamble de 20: 622,1 M y 622,1 M.
- **Ni el tamaño ni el corte cambian el multiclase** de forma distinguible del ruido.

**Lectura** (exploratoria; no cambia la elección hecha con 2019):
- **Ensamble de 20:** en 2020 no aporta ganancia por sí mismo. Su valor, según CE02, es que **estabiliza
  la elección del corte**: con 5 semillas el minimax eligió 4,475 %, que en 2019 depende de la
  composición del ensamble.
- **Corte de 2,35 %:** su ventaja en 202001–202003 es consistente con la caída de BAJA+2 que CE02
  simuló. 202002 tiene 213 BAJA+2 contra 521 en 202001, y con el corte de `tc01` la ganancia es
  negativa.

### 4. Criterio del § 15 y recomendación

| Criterio | `ce02` (20 + 20) | `ce02_b20m10` (20 + 10) |
|---|---|---|
| 1. Verificaciones | sí: todas | mismos modelos y código; la copia de los modelos está verificada y la medición alternada terminó con código 0 |
| 2. ≤ 450 s por mes en esta máquina | **no**: 432–730 s en la secuencia y 449–636 s en la medición alternada | **sí** en la medición alternada: 295–347 s. **Estimación:** ~290 s en las condiciones de 202001 de la secuencia y ~485 s en las más lentas, las de 202004 (binario ~145 s + multiclase ~240 s + ~100 s de lo demás) |
| 3. Pico de commit ≤ 8 GB | sí: 4,0–4,2 GB | sí: 4,0 GB |

- **El límite de 900 s** nunca se superó: el máximo fue 730 s. Pero el candidato completo no cumple
  el margen fijado.

**Recomendación de activación** (la decide el grupo; esta rama no cambia `ACTIVO`):
1. **No activar `ce02` (20 + 20) con esta máquina como referencia.** No cumple el criterio de tiempo.
   Sólo sería viable si la máquina del vivo lo corre en ≤ 450 s por mes.
2. **Activar `ce02_b20m10`, sujeto a medir el tiempo en la máquina del vivo (T12).** Es lo que el § 15
   previó como respaldo:
   - binario de 20 semillas en 2,35 %, la recomendación provisional y la salida oficial;
   - multiclase de 10 semillas en 2,725 %, la alternativa.

   Por qué:
   - conserva lo que motivó CE02: el corte del binario elegido con el ensamble de 20;
   - el multiclase de 10 tiene su corte estable desde 5 semillas (§ 14);
   - según la separación exploratoria, no pierde nada frente al de 20 en 2020;
   - entra en el criterio en la medición controlada. Si la máquina se frena como en la segunda mitad
     de la secuencia, se estima que lo excede (~485 s), aunque queda lejos de los 900 s.
3. **Medición pendiente (T12).** Esta no es la máquina del vivo. Hay que repetir en ella:

   ```
   python scripts/medir_tiempos_catalogos.py --mes 202001 --catalogos tc01 ce02 ce02_b20m10 --repeticiones 2
   ```

   Con las ventanas cerradas y la laptop enchufada, en modo de máximo rendimiento.
   - Si `ce02` da ≤ 450 s, se puede preferir `ce02` según la regla de CE02.
   - Si `ce02_b20m10` pasa de 450 s, hay que volver a `tc01` o reducir semillas del binario. Esto
     último necesitaría un análisis nuevo con 2019.
4. **Antes del vivo:** activar el catálogo elegido (`catalogo.ACTIVO`) y repetir la secuencia
   202001–202006 con él. Para `ce02_b20m10` falta la secuencia completa, porque sólo se midió 202001.

**Limitaciones:**
- 2020 es exploratorio.
- Las ganancias retrospectivas son de 4 meses con target completo.
- Los tiempos son de una laptop con carga y frecuencia variables.
- La estimación de `ce02_b20m10` en las condiciones de la secuencia es una extrapolación.

## 17. CA02 — ensayo de `ce02_b20m10` (protocolo, escrito antes de calcular y de correr)

Rama `martin/ensayo-b20m10`. Seguimos en local: GCP todavía no está configurado.
- **Scripts:**
  - `experimentos/ca02_b20m10.py corte`: respaldo del corte multiclase con las semillas 0–9 (2019);
  - `pipeline_competencia02/correr_meses.py`: la secuencia; ahora registra además las condiciones de la
    máquina antes y después de cada proceso mensual;
  - `scripts/verificar_scores.py`, `scripts/comparar_secuencias.py`: como en CA01;
  - `experimentos/ca02_b20m10.py identidad`: el multiclase de 10 contra las semillas 0–9 guardadas
    por la corrida `ce02`.
- **No cambia el catálogo activo** (`tc01`) ni modifica `ce02`, `ce02_b20m10`, `tc01` o `e01`, ni las
  corridas existentes.

**Paso 1. ¿Respalda 2019 el 2,725 % para el multiclase de 10 semillas?** En CA01 el corte del
multiclase de `ce02_b20m10` se tomó del ensamble de 20 (MVE₂₀). Antes de correr se verifica con el
ensamble anidado de 10 (semillas 0–9, índices 0–9 de `resultados/ce02_composicion.json`), con las
mismas predicciones, meses (201908 y 201909, target versión 2; octubre bloqueado) y funciones de CE01
y CE02:
- **Criterio (fijado ahora):** el 2,725 % está respaldado si cae dentro del **conjunto equivalente del
  ensamble de 10**: su peor arrepentimiento suavizado entre 201908 y 201909 queda a ≤ τ₁₀ del mínimo,
  con τ₁₀ el ruido entre semillas en el minimax de 10, igual que τ₂₀ en CE02.
- **Se informa además:** minimax₁₀, MVE₁₀, el peor arrepentimiento en 2,725 %, en MVE₁₀ y en
  minimax₁₀; el arrepentimiento con ρ = 0,33; el traslado del corte fijo de 2,725 % a cada mes; y qué
  corte daría la regla del § 13 aplicada al tamaño 10.
- **Si se cumple,** la secuencia se corre con `ce02_b20m10` tal como está: mismo corte que el
  multiclase de `ce02`, sin una decisión nueva.
- **Si no se cumple,** `ce02_b20m10` no se modifica: se crea un catálogo aparte con el corte de la regla
  del § 13 para 10 semillas y se corre ése, informando el cambio.

**Paso 2. Secuencia 202001–202006.** Igual que la de CA01 (§ 15):
- carpeta nueva `ejecuciones/entornos/secuencia_ce02_b20m10_202001_202006_<marca>`, preparada con
  `--catalogo ce02_b20m10`; un proceso por mes; historia inicial 201901–201912 más sólo los meses
  recibidos; reintento provocado en 202003 con los mismos cuatro pasos;
- **tiempo mensual:** pared del proceso, desde antes de lanzarlo (arranque del intérprete, imports y
  copia de la entrada a `input/`) hasta la salida publicada y el reporte acumulado regenerado; incluye
  validación, features, inferencia, publicación y reporte, que se informan además por separado con los
  tiempos internos. En 202003 se informa cada intento y la suma;
- **memoria:** pico de working set y de commit privado del proceso;
- **condiciones de la máquina,** antes y después de cada proceso: frecuencia y carga de la CPU, RAM
  libre, si está enchufada y el plan de energía. La máquina se mantiene despierta y sin otras tareas
  pesadas del ensayo mientras corre.

**Verificaciones, en los seis meses:**
1. scores contra los modelos originales: cada semilla, el ensamble, las decisiones y la salida oficial,
   bit a bit;
2. secuencia: decisiones, historia, reporte acumulado y retrospectiva (`correr_meses.comprobar`);
3. recuperación ante el fallo intermedio: los pasos 1 a 4 del reintento;
4. identidad con la corrida `ce02` guardada: el binario debe ser **idéntico** (probabilidad, envíos y
   salida oficial), porque son los mismos 20 modelos y el mismo corte; el ensamble multiclase debe ser
   **idéntico** al promedio de las semillas 0–9 guardadas por `ce02`.

**Comparación con `ce02` (20 + 20)**, usando `secuencia_ce02_202001_202006_20261125T143926`: envíos y
Jaccard por rol, ganancia retrospectiva con target completo (202001–202004), distribución de scores y
anomalías, tiempo y memoria por mes. Todo lo de 2020 es **exploratorio** (R1).

**Se informa por separado:**
1. **Límite de la consigna, 900 s por mes:** cada intento y la suma de 202003.
2. **Margen interno, 450 s por mes** en esta máquina (§ 15).
3. **Medición en GCP:** pendiente hasta que esté configurado; no se estima con esta máquina.

**Con estos resultados** se da una recomendación provisional para seguir las pruebas locales. La
activación la decide el grupo.

## 18. Resultados de CA02

**Corridas y archivos:**
- **Secuencia:** `ejecuciones/entornos/secuencia_ce02_b20m10_202001_202006_20261125T190118`. Resumen en
  `resultados/i08_secuencia_ce02_b20m10_202001_202006.json`, con las condiciones de la máquina por intento.
- **Respaldo del corte (2019):** `resultados/ca02_corte_multiclase_10.json`.
- **Identidad con `ce02`:** `resultados/ca02_identidad_con_ce02.json`.
- **Comparación con `ce02`:** `resultados/i09_comparacion_secuencias_ce02_b20m10.json`.
- **Scores contra los modelos originales:** `resultados/ca02_verificacion_scores.json`.
- `catalogo.ACTIVO` sigue en `tc01`; `ce02`, `ce02_b20m10`, `tc01` y `e01` no cambian.

> **Todo lo de 2020 es exploratorio (R1).** El paso 1 usa sólo 201908–201909.

### 1. Respaldo del 2,725 % con las semillas 0–9 (2019)

| Ensamble de 10 multiclase (semillas 0–9) | Valor |
|---|---|
| Minimax₁₀ | 2,9 % (peor arrepentimiento 0,18 %) |
| τ₁₀ | 0,67 % |
| Conjunto equivalente de 10 | **2,675 %–3,075 %** (peor arrepentimiento ≤ 0,845 %) |
| Peor arrepentimiento en **2,725 %** | **0,57 %**: dentro del conjunto |
| MVE₁₀ | 2,675 % (peor arrepentimiento 0,82 %) |
| Arrepentimiento con ρ = 0,33 (201908 / 201909) | 2,725 %: 3,1 / 4,1 % · MVE₁₀: 2,9 / 3,8 % · minimax₁₀: 4,5 / 5,6 % |
| Corte fijo de 2,725 % en cada mes | 201908: 3.591 envíos, 210,4 M, arrepentimiento 0,57 % · 201909: 3.636 envíos, 254,2 M, 0,07 % |

- **El 2,725 % está respaldado** según el criterio del § 17.
- El cálculo reproduce exactamente el minimax₁₀, τ₁₀ y MVE₁₀ que registró CE02 (§ 14).
- **La regla del § 13 aplicada sólo al tamaño 10** daría 2,675 % (MVE₁₀), un paso de grilla más abajo
  (unos 70 envíos menos). Se mantiene 2,725 %: es lo fijado antes de calcular, está dentro del conjunto
  equivalente y deja el multiclase con el mismo corte que `ce02`.

### 2. Verificaciones (secuencia 202001–202006)

| Verificación | Resultado |
|---|---|
| Secuencia, en los 6 meses: estado, integridad, salida oficial, decisiones de las dos estrategias, historia sin huecos, lecturas permitidas, reporte acumulado y retrospectiva según los meses recibidos | ✓ |
| Reintento en 202003: (a) muere tras publicar, código 3 · (b) 202004 rechazado, código 4, sin cambios · (c) reconcilia sin recalcular, código 0 · (d) nuevo intento rechazado, sin cambios | ✓ |
| Scores contra los modelos originales, en los 6 meses: 30 semillas, ensambles, decisiones y salida oficial bit a bit | ✓ (`resultados/ca02_verificacion_scores.json`) |
| Binario idéntico a la corrida `ce02`: semillas, ensamble, decisiones y `output/churn_<mes>.csv` byte a byte | ✓ |
| Multiclase: semillas 0–9 idénticas a las de `ce02`; ensamble **idéntico** al promedio de las semillas 0–9 guardadas por `ce02` | ✓ |
| Alertas y anomalías iguales a `ce02` (dependen de la entrada) | ✓ |

### 3. Tiempo, memoria y condiciones de la máquina

Pared del proceso mensual, con arranque, imports y copia de la entrada hasta la salida y el reporte
acumulado. En 202003, el intento que muere tras publicar (410,3 s) más la reconciliación (6,4 s).

| Mes | `ce02` (s) | **`ce02_b20m10` (s)** | Validación · features (s) | Inferencia binario + multiclase (s) | Resto (s) | Commit privado pico (MB) | Carga de CPU antes de lanzar |
|---|---|---|---|---|---|---|---|
| 202001 | 431,9 | **395,3** | 18 · 31 | 127 + 193 | 26 | 4.026 | 30 % |
| 202002 | 524,2 | **476,2** | 18 · 40 | 146 + 234 | 38 | 4.071 | 83 % |
| 202003 | 698,2 | **416,7** (410,3 + 6,4) | 17 · 25 | 131 + 207 | 37 | 4.112 | 44 % |
| 202004 | 729,7 | **395,1** | 16 · 23 | 128 + 202 | 26 | 4.131 | 48 % |
| 202005 | 695,5 | **346,9** | 12 · 23 | 106 + 171 | 35 | 4.161 | 51 % |
| 202006 | 706,3 | **375,0** | 14 · 25 | 121 + 187 | 28 | 4.205 | 17 % |

- **Inferencia:** 80–84 % del mes. El multiclase de 10 tarda 1,5–1,6 veces el binario de 20.
- **Memoria:** igual que `ce02` y `tc01` (4,0–4,2 GB de commit privado; working set 2,6–3,4 GB).
- **Condiciones:** laptop i7-1165G7 (4 núcleos, 8 hilos, 15,7 GB), enchufada, plan "Equilibrado",
  unos 425–433 procesos, con Chrome, Outlook y VS Code abiertos: 1,9–4,2 GB de RAM libre y 17–83 % de
  carga antes de cada mes. `psutil` informó siempre 1.201 MHz: en Windows da la frecuencia nominal, así
  que no sirve para seguir la frecuencia real.
- **Contra `ce02`:** las dos secuencias no se corrieron en las mismas condiciones; la medición alternada
  de CA01 (§ 16) es la comparación controlada.

**Por separado:**
1. **Límite de la consigna, 900 s por mes: se cumple en los 6 meses.** El máximo es 476,2 s (202002), el
   53 % del límite. En 202003 cada intento y la suma (416,7 s) quedan por debajo.
2. **Margen interno, 450 s por mes en esta máquina: se cumple en 5 de 6 meses.** 202002 lo excede
   (476,2 s, +26 s), con 83 % de carga de CPU de otras aplicaciones al lanzar. Los demás: 347–417 s.
3. **Medición en GCP: pendiente.** GCP todavía no está configurado y estos tiempos no se trasladan a
   otra máquina. Cuando esté, correr allí:

   ```
   python scripts/medir_tiempos_catalogos.py --mes 202001 --catalogos tc01 ce02 ce02_b20m10 --repeticiones 2
   python -m pipeline_competencia02.correr_meses --nueva <nombre> --catalogo ce02_b20m10 --desde 202001 --hasta 202006 --reintento-en 202003
   ```

### 4. Comparación con `ce02` (20 + 20), exploratoria

**Binario:** idéntico en todos los meses (mismos 20 modelos y mismo corte de 2,35 %): 3.359–3.589
envíos, Jaccard 1 y la misma ganancia retrospectiva, 644,1 M en 202001–202004.

**Multiclase** (2,725 %; los envíos son iguales porque el corte es una fracción de clientes):

| Mes | Envíos | Jaccard de enviados, 20 vs 10 | Correlación de rangos | Ganancia retrospectiva `ce02` → `ce02_b20m10` (M) |
|---|---|---|---|---|
| 202001 | 3.895 | 0,937 | 0,9979 | 255,9 → 258,1 |
| 202002 | 3.984 | 0,931 | 0,9979 | 31,2 → 32,3 |
| 202003 | 4.042 | 0,942 | 0,9979 | 152,8 → 157,2 |
| 202004 | 4.056 | 0,925 | 0,9977 | 182,2 → 180,0 |
| 202005 | 4.095 | 0,932 | 0,9980 | parcial |
| 202006 | 4.162 | 0,845 | 0,9959 | pendiente |

- **Acumulado 202001–202004:** 622,1 M → 627,6 M (+5,5 M, unos ±2–4 BAJA+2 por mes). Coincide con la
  celda «ensamble de 10, corte 2,725 %» de la separación de CA01 (§ 16).
- **Distribución de scores:** prácticamente igual (media y cuantiles 0,5–0,999 dentro de ±5 %); en
  202006 el ensamble de 10 da algo menos de probabilidad media (0,0095 contra 0,0100).
- **202006 sigue siendo el mes anómalo:** el Jaccard entre 10 y 20 baja a 0,85 y la coincidencia entre
  estrategias, a 0,48 (0,50 en `ce02`).
- **Lectura:** el multiclase de 10 no pierde nada distinguible del ruido frente al de 20, y en esta
  máquina ahorra unos 90–290 s de inferencia por mes.

### 5. Recomendación provisional para seguir las pruebas locales

1. **Usar `ce02_b20m10` como catálogo de trabajo en las pruebas locales**, pasándolo explícitamente
   (`--catalogo ce02_b20m10`). `ACTIVO` sigue en `tc01` hasta que el grupo decida.
   - Cumple el límite de 900 s con holgura todos los meses y conserva el binario de 20 en 2,35 %, que
     es la salida oficial y lo que motivó CE02.
   - Su multiclase está respaldado por 2019 con las semillas 0–9 y no difiere del de 20 en 2020.
2. **El margen de 450 s queda en el límite en esta laptop:** lo excedió un mes con carga alta de otras
   aplicaciones. Para las próximas mediciones locales, cerrar las aplicaciones y usar el plan de máximo
   rendimiento; las condiciones quedan registradas en cada intento.
3. **`ce02` (20 + 20) no sirve como referencia local:** 432–730 s.
4. **Antes de activar para el vivo:** medir en GCP (pendiente) con los comandos de arriba. Si allí
   `ce02` entra en 450 s, se puede preferir el de 20 + 20; si `ce02_b20m10` no entra, la opción es
   volver a `tc01` o analizar con 2019 un multiclase de menos semillas.

**Limitaciones:** 2020 es exploratorio; las ganancias retrospectivas son de 4 meses; los tiempos son de
una laptop con carga variable y no se trasladan a GCP.

## 19. E06 — detección y tratamiento de columnas anómalas (protocolo, escrito antes de calcular)

Rama `martin/e06-columnas-anomalas`. Amplía el diseño del § 3, que queda como antecedente.
- **Scripts:**
  - `pipeline_competencia02/tratamiento.py`: detector y tratamientos, los mismos para la simulación y
    para el pipeline;
  - `experimentos/e06_columnas_anomalas.py`: simulación en 2019.
- **Catálogo de trabajo:** `ce02_b20m10`, pasado explícitamente, con modelos y cortes fijos: binario de
  20 semillas en 2,35 % (salida oficial) y multiclase de 10 en 2,725 %. No se reentrena nada.
  `catalogo.ACTIVO` sigue en `tc01`.

**Origen del problema.** Se identificó en el ensayo exploratorio de 2020 (§ 3, `INTEGRACION.md`):
- en 202006 llegaron 47 columnas con todos los observados en 0, y en 202002 llegaron 6;
- el pipeline advierte y no trata, así que esos 0 entran al score del mes y a la historia, y de ahí a
  los lags y deltas de los meses siguientes.

La política se elige **sólo con 2019**. 202006 se usa después, sólo para describir el efecto de la
política ya definida. No se elige por normalización de scores ni por coincidencia entre modelos. Su
ganancia queda pendiente hasta tener 202007 y 202008.

**Lo que muestra el crudo de 2019, sin etiquetas** (revisado antes de fijar la regla; 201910 no se
lee):
- **No hay ceros legítimos a nivel de columna.** Las únicas columnas con todos los observados en 0 son:
  - **201904:** las 2 de débitos automáticos de Visa, que eran distintas de 0 en el 67 % de los
    observados el mes anterior;
  - **201905:** 7 columnas de rentabilidad, comisiones y márgenes, que eran distintas de 0 en el
    96–99,8 % de los observados.

  Las dos vuelven al nivel normal el mes siguiente: son incidentes reales de carga y sirven como
  positivos reales del detector.
- **Los ceros legítimos están dentro de las columnas.** Hay columnas dispersas, como cheques
  rechazados, adelantos en dólares o payroll2, con entre 15 y 900 valores distintos de 0 por mes.
- **Las columnas 100 % nulas** de 201901–201906 (`tmobile_app`, `cmobile_app_trx`) son estructurales y
  no entran en E06.

### 1. Regla de detección `cero_anomalo`

Sólo usa el mes recibido y su historia disponible; no usa etiquetas. Una columna *c* se detecta en el
mes *t* si se cumplen las tres condiciones:
1. En *t* tiene al menos un valor observado (no nulo) y todos los observados valen 0.
2. Existe un **mes de referencia** *r*: el más reciente de la historia, entre *t*−1 y *t*−3, en el que
   *c* tiene al menos un observado distinto de 0. Si *t*−1 también fue anómalo, la referencia es
   *t*−2 o *t*−3, así que las anomalías consecutivas se siguen detectando.
3. La cantidad **esperada** de valores distintos de 0 es **E = observados en *t* × fracción distinta de
   0 en *r* ≥ 30**.
   - Si nada hubiera cambiado, la probabilidad de ver todos en 0 es de alrededor de e^−E, menor que
     10^−13 con E ≥ 30.
   - Columnas con poca actividad, como la de adelantos en dólares (E ≈ 15–20), o sin actividad en los
     últimos 3 meses, no se detectan: un 0 en todas puede ser legítimo.

Fuera de esta regla:
- las reglas existentes (`observados_en_cero`, `columna_100_nula`, `constante_no_nula`,
  `cambio_tasa_nulos`) siguen advirtiendo como hasta ahora;
- **no se detectan corrupciones parciales**, por ejemplo una columna en 0 sólo para algunos clientes.

### 2. Tratamientos

Se aplican sólo a las columnas detectadas, **antes de calcular las features**. La historia guarda el
mes **tratado**, así que los lags y deltas de *t*+1 y *t*+2 heredan el tratamiento.

| Tratamiento | Qué se hace con la columna detectada en *t* |
|---|---|
| **A, advertir** (vigente) | nada: se usa el valor recibido; incidente y alerta, como hoy |
| **N, faltantes** | todos los valores pasan a NULL |
| **L, último valor válido** | cada valor observado pasa al último valor válido del cliente |

**Definición de L:**
- **Último valor válido:** el del mes más reciente *m* con *t* − *m* ≤ **2 meses calendario**, en el
  que el cliente fue observado, la columna no fue tratada en *m* y el valor no es nulo.
- **Antigüedad máxima de 2 meses:** la de los dos lags de las features. Así un valor imputado no se
  arrastra más allá de *t*−2.
- **Sin valor válido:** NULL. Le pasa a los clientes nuevos, a los que no tienen observaciones en *t*−1
  ni en *t*−2, y a los que tienen tres meses consecutivos tratados.
- **Valores nulos de origen:** siguen nulos, porque no hay evidencia de que estén corruptos.
- **Historia inicial:** no se trata retroactivamente; por ejemplo, 201905 queda como llegó.

### 3. Escenarios simulados en 2019

**Corrupción inyectada:** todos los valores observados de un conjunto de columnas pasan a 0, y los
nulos se conservan. Es el patrón de 202002 y 202006.

| Conjunto | Columnas | Por qué |
|---|---|---|
| **C47** | las 47 de 202006 | el caso que motivó E06 |
| **C7** | las 7 de 201905 | el patrón real de 2019 |
| **C6** | las 6 de descuentos de 202002 | dispersas y de poca importancia |

**Meses inyectados y meses evaluados.** Sólo se evalúan 201908 y 201909, los meses de desarrollo;
201907 se inyecta pero no se evalúa, y octubre sigue bloqueado.

| Escenario | Meses inyectados | Evaluado en | Qué prueba |
|---|---|---|---|
| S1 | 201909 | 201909 | anomalía en el mes |
| S2 | 201908 | 201908 y 201909 | el mes y su propagación a lag1 y delta1 en el mes siguiente |
| S3 | 201907 | 201908 y 201909 | propagación a lag1 y delta1, y a lag2 y delta2 |
| S4 | 201908 y 201909 | 201908 y 201909 | anomalías consecutivas |
| S5 | 201907, 201908 y 201909 | 201909 | tres consecutivas: L llega a su antigüedad máxima |

- C47 corre en S1–S5, C7 en S1 y S2, y C6 en S1.
- **Referencia O:** sin corrupción, por el mismo camino de código. Sus features deben ser idénticas a
  las de `features_2019/` (control de la simulación) y el detector no debe marcar nada en 201907–201909.

**Ceros legítimos y falsas alarmas del detector:**
- **Meses reales 201902–201909:** el detector debe marcar sólo los incidentes de 201904 y 201905. Toda
  otra detección cuenta como falsa alarma, sobre todas las combinaciones de columna y mes.
- **Columnas de poca actividad:** en 201908 y 201909, todas las columnas activas con E < 30 se pasan a
  0. El detector no debe marcarlas.
- **Ceros legítimos dentro de las columnas:** en C47 la mayoría de los valores son 0 legítimos. L los
  repone con el valor del cliente (0 si lo era) y N los pierde.
- **2020, sólo descriptivo:** qué marcaría el detector en 202001–202006.

### 4. Medidas

Por escenario, mes evaluado, tratamiento y estrategia, con los cortes fijos:
- envíos, BAJA+2 enviados y ganancia (target versión 2);
- pérdida contra O, y la parte que recupera cada tratamiento respecto de A;
- cambio de selección contra O: Jaccard, clientes que entran y que salen;
- AUC de BAJA+2.

Además se registra:
- columnas detectadas y no detectadas, con su E;
- cantidad de valores imputados según su antigüedad, puestos en NULL y sin historia;
- tiempo de detección y tratamiento por mes y pico de memoria del proceso.

### 5. Criterio de adopción (fijado ahora)

N o L se adoptan sólo si cumplen todo lo siguiente:
1. **Detector:**
   - ninguna falsa alarma en 201902–201909;
   - no marca ninguna columna de poca actividad;
   - detecta todas las columnas inyectadas con E ≥ 30;
   - no marca nada en O.
2. **Salida oficial (binario), en C47 y C7:**
   - en cada combinación de escenario y mes, G_T ≥ G_A − 2,2 M, una tolerancia de 2 BAJA+2;
   - la suma de G_T − G_A sobre esas combinaciones es > 0.
3. **Alternativa (multiclase):** la suma de G_T − G_A sobre las mismas combinaciones es ≥ 0.
4. **C6:** ninguna combinación con G_T < G_A − 2,2 M en el binario.
5. **Costo:**
   - detección y tratamiento ≤ 30 s por mes en esta máquina, con ≤ 1 GB más de pico;
   - una vez integrado, el mes completo respeta los 900 s de la consigna.

Si cumplen los dos, se elige el de mayor suma en el binario. Si la diferencia es ≤ 2,2 M, se elige N,
que no depende de la historia. **Si ninguno cumple, se conserva A, la política de alerta,** y se
documenta.

### 6. Conservación del crudo, del dato tratado y de la trazabilidad (en el pipeline)

- **Crudo:**
  - `input/<mes>.csv` no se toca; su sha256 ya está en `reporte.json`;
  - además, `diagnosticos/<mes>/crudo_columnas_tratadas_<mes>.parquet` guarda el cliente y los
    valores recibidos de las columnas tratadas.
- **Tratado:** `historia/foto_mes=<mes>.parquet`, la base de las features del mes y de los lags de los
  dos meses siguientes; `features_<mes>.parquet` como siempre.
- **Trazabilidad:** `diagnosticos/<mes>/tratamiento.json`. Lo lee el tratamiento L de los meses
  siguientes para saber qué columnas fueron tratadas.
  - Registra la regla, los parámetros y el método; por columna, observados, mes de referencia,
    fracción distinta de 0 y E.
  - Registra los conteos: imputados según su antigüedad, puestos en NULL y nulos de origen.
  - Registra los sha256 del crudo, del parquet de columnas crudas y de la historia tratada.
  - En `reporte.json` hay un resumen, con el incidente `tratamiento_aplicado`.
- **Activación:** configurable por ejecución. El valor por defecto sigue siendo A.
- **En la simulación,** los mismos objetos quedan en `ejecuciones/e06/<marca>/`, que no se versiona;
  los resúmenes van a `resultados/e06_*.json`.

**Si un tratamiento se adopta:** se integra en forma configurable y se repite la secuencia
202001–202006 con `ce02_b20m10` y el tratamiento, con reintento en 202003, para verificar el tiempo
mensual completo y la trazabilidad. Esa secuencia también describe 202006.

## 20. Resultados de E06

**Archivos:**
- `resultados/e06_simulacion_2019.json`: celdas, controles, detector, criterio y medición de tiempos;
- `resultados/e06_deteccion.json`: detector sobre los meses reales de 2019, las columnas de poca
  actividad y 2020;
- trabajo en `ejecuciones/e06/20261125T211705/`, que no se versiona.

**Catálogo:** `ce02_b20m10` fijo, con binario en 2,35 % y multiclase en 2,725 %. `catalogo.ACTIVO` sigue
en `tc01`.

**Datos:** crudo de 201901–201909 y target versión 2 de 201908–201909. 201910 no se leyó.

> **Resultado: ningún tratamiento cumple el criterio del § 19. Se conserva A, la política de alerta.**
> El tratamiento no se integra en el pipeline. `pipeline_competencia02/tratamiento.py` queda probado
> para un experimento futuro, pero ninguna ejecución mensual lo llama.

### 1. Controles de la simulación

| Control | Resultado |
|---|---|
| Features de O recalculadas desde el crudo con `features.sql_mes` = `features_2019/` (201908 y 201909, todas las filas y las 760 features) | ✓ |
| Ensamble de O = promedio de las predicciones guardadas por CE02 (semillas 0–19 del binario y 0–9 del multiclase), bit a bit | ✓ |
| En los meses sin inyección el detector no marca nada, así que los tratamientos no cambian nada | ✓ |

### 2. Detector `cero_anomalo`

| Prueba | Resultado |
|---|---|
| Meses reales 201902–201909 | Marca sólo **201904** (2 columnas de débitos automáticos de Visa, E ≈ 84.000) y **201905** (7 de rentabilidad, comisiones y márgenes, E ≈ 122.000–127.000), que se interpretan como incidentes porque vuelven al nivel normal el mes siguiente. No marca ninguna otra columna. **Alcance:** en esos meses no hubo ninguna columna legítimamente en 0 contra la cual medir falsas alarmas (ver abajo) |
| Ceros legítimos por poca actividad: columnas activas con E < 30 pasadas a 0 en 201908 y 201909 (`Master_madelantodolares`, E = 18 y 20) | no detectadas ✓ |
| Columnas inyectadas con E ≥ 30, en todos los escenarios | todas detectadas ✓ (incluidas las anomalías consecutivas, con referencia en *t*−2 o *t*−3) |
| Columnas inyectadas sin referencia | `tmobile_app` y `cmobile_app_trx` empiezan a tener datos en 201907 (antes eran 100 % nulas): inyectadas en 201907, o en tres meses seguidos, no tienen referencia y la regla no las evalúa. Quedan fuera del criterio por definición. **Limitación:** una columna nueva que falla en sus primeros meses no se detecta |
| 2020, descriptivo | 202002: las 6 de descuentos (E = 1.769–21.510); 202006: las 47 (E = 559–152.278). Ningún otro mes |

**Alcance de la verificación de falsas alarmas** (aclaración posterior, 27-nov):
- **Qué evalúa la regla:** sólo las columnas con todos los observados en 0. En 201902–201909 las únicas
  fueron las 9 de 201904 y 201905.
- **Qué quedó verificado:**
  - el detector no se dispara en los meses sin columnas enteras en 0;
  - no marca la columna sintética de poca actividad (`Master_madelantodolares`, 2 meses);
  - marca todas las columnas inyectadas con E ≥ 30.
- **Qué no quedó verificado:**
  - **La tasa de falsas alarmas no está estimada.** No hubo en 2019 un caso real de columna entera en
    0 que fuera legítima: con productos que dejan de usarse de verdad, la regla podría marcar.
  - **Que 201904 y 201905 son incidentes** es una inferencia, no una verdad conocida.
  - **En 2020,** las 6 columnas de descuentos de 202002 podrían ser legítimas, por ejemplo sin
    descuentos ese mes; no hay forma de saberlo con los datos.
- **«Ninguna falsa alarma en 2019»** debe leerse con este alcance.

**Reconciliación de la referencia O con CE02** (27-nov): la ganancia de O es idéntica a la de CE02 con
el mismo ensamble y el mismo corte.

| Estrategia | 201908 | 201909 |
|---|---|---|
| Binario, 20 semillas, 2,35 % | 200,83 M (3.097 envíos) | 251,46 M (3.136 envíos) |
| Multiclase, 10 semillas, 2,725 % | 210,35 M (3.591 envíos) | 254,21 M (3.636 envíos) |

- **Qué se verificó:**
  - **Modelos:** los scores de O son bit a bit el promedio de las predicciones de CE02, sobre los
    originales de `ejecuciones/ce02/<marca>/`; E06 usa las copias del catálogo.
  - **Cortes:** la fracción del catálogo y el redondeo hacia arriba de `envios`.
  - **Etiquetas:** los BAJA+2 de CE02 (543 y 615) coinciden cliente a cliente con el target versión 2.
  - **Datos:** las features de O coinciden con `features_2019/`.
- **Por qué los números de `resultados/ce02_ensambles_20.json` son distintos:**
  - el binario de 20 que figura en `anidados.20.por_mes` está en su corte minimax, de 3,675 %:
    203,42 M y 252,34 M;
  - además se informa la ganancia suavizada.

  No es una diferencia de datos ni de modelos.

### 3. Ganancia por escenario (millones; cortes fijos)

Referencia O sin corrupción: binario 200,8 M en 201908 y 251,5 M en 201909; multiclase 210,3 M y 254,2 M.

| Conjunto · escenario | Mes evaluado | Binario: A / N / L | Multiclase: A / N / L | Jaccard del binario con O: A / N / L |
|---|---|---|---|---|
| C47 · S1 (201909) | 201909 | 216,3 / 198,7 / **246,0** | 232,2 / 231,1 / **248,7** | 0,45 / 0,40 / 0,77 |
| C47 · S2 (201908) | 201908 | 162,3 / 146,9 / **201,9** | 190,5 / 189,4 / **208,1** | 0,47 / 0,41 / 0,77 |
| C47 · S2 (201908) | 201909, propagación | 252,6 / 252,6 / 253,7 | 256,4 / 252,0 / 253,1 | 0,91 / 0,81 / 0,94 |
| C47 · S3 (201907) | 201908, propagación a lag1 | 200,8 / 194,2 / **197,5** | 210,3 / 207,0 / 208,1 | 0,91 / 0,81 / 0,93 |
| C47 · S3 (201907) | 201909, propagación a lag2 | 244,9 / 249,3 / 251,5 | 255,3 / 243,2 / 252,0 | 0,74 / 0,70 / 0,90 |
| C47 · S4 (201908 y 201909) | 201908 | 162,3 / 146,9 / **201,9** | 190,5 / 189,4 / **208,1** | 0,47 / 0,41 / 0,77 |
| C47 · S4 (201908 y 201909) | 201909 | 206,4 / 183,3 / **229,5** | 238,8 / 221,2 / 233,3 | 0,45 / 0,34 / 0,70 |
| C47 · S5 (201907–201909) | 201909 | 202,0 / 196,5 / **195,4** | 231,1 / 212,4 / 231,1 | 0,47 / 0,37 / 0,39 |
| C7 · S1 (201909) | 201909 | 242,7 / 246,0 / 246,0 | 250,9 / 243,2 / 254,2 | 0,91 / 0,89 / 0,94 |
| C7 · S2 (201908) | 201908 | 198,6 / 205,2 / 200,8 | 202,6 / 211,4 / 212,5 | 0,92 / 0,91 / 0,95 |
| C7 · S2 (201908) | 201909, propagación | 253,7 / 255,9 / 252,6 | 255,3 / 254,2 / 257,5 | 0,96 / 0,95 / 0,97 |
| C6 · S1 (201909) | 201909 | 250,4 / 254,8 / 251,5 | 254,2 / 257,5 / 254,2 | 1,00 / 0,96 / 1,00 |

- **El daño de la corrupción está en el mes afectado.**
  - Con A, el binario pierde 35–50 M frente a O cuando las 47 columnas llegan en 0 en el mes evaluado.
  - La propagación al mes siguiente casi no pierde: −6,6 M a lag2 y 0 a +1,1 M a lag1.
  - C7 y C6 mueven ±9 M o menos.
- **L recupera la mayor parte cuando el mes evaluado es el corrupto:** +29,7 M en S1, +39,6 M en S2 y
  +23,1 M en S4. El AUC sube de 0,889–0,894 a 0,904–0,905, contra 0,909–0,910 de O.
- **L pierde en dos situaciones:**
  - **Propagación donde A no pierde:** C47 · S3 en 201908, −3,3 M.
  - **Tres meses seguidos tratados:** C47 · S5 en 201909, −6,6 M. Ahí L llega a su antigüedad máxima y
    deja la columna en NULL, como N.
- **N es peor que A en casi todo C47:** hasta −23,1 M. Los modelos no vieron esas columnas vacías en
  entrenamiento.

**Celdas tratadas por L** (C47, mes inyectado):
- el 98 % de los valores se imputa con *t*−1 y el 1,7–1,9 % queda en NULL, por 2.147–2.514 clientes sin
  observaciones en *t*−1 ni *t*−2;
- con dos meses seguidos se imputa con *t*−2 (96 %);
- con tres, todo queda en NULL.

### 4. Tiempo y memoria

**Detección y tratamiento por mes**, medidos aparte, sin features ni inferencia, con la máquina
despierta (2 repeticiones de los 8 escenarios):

| Tratamiento | Mediana (s) | Máximo (s) |
|---|---|---|
| A | 2,5 | 7,9 |
| N | 4,8 | 9,2 |
| L | 4,5 | 7,7 |

- **Pico de working set del proceso de medición:** 1,2 GB, con DuckDB limitado a 4 GB.
- **Los tiempos medidos dentro de las celdas no sirven para el criterio:**
  - una celda incluye una suspensión de la máquina (24.579 s);
  - otras corrieron con la laptop cargada: la inferencia tardó 2,5 veces lo normal y L llegó a 39 s.

  Se informan en el JSON, pero el criterio usa la medición aparte. La elección no depende de esto: L
  falla por ganancia.
- **Costo total de la simulación:** 35 celdas de 3–9 minutos, dominadas por la inferencia de los 30
  modelos.

### 5. Criterio del § 19

| Condición | N | L |
|---|---|---|
| 1. Detector | ✓ | ✓ |
| 2a. Binario: en cada combinación de C47 y C7, G_T ≥ G_A − 2,2 M | ✗ (peor: −23,1 M) | **✗** (C47 · S3 201908: −3,3 M; C47 · S5 201909: −6,6 M) |
| 2b. Binario: suma de G_T − G_A > 0 | ✗ (−67,1 M) | ✓ (+134,2 M) |
| 3. Multiclase: suma ≥ 0 | ✗ (−59,4 M) | ✓ (+52,8 M) |
| 4. C6 sin pérdida mayor a 2,2 M | ✓ (+4,4 M) | ✓ (+1,1 M) |
| 5. Costo ≤ 30 s por mes | ✓ (9,2 s) | ✓ (7,7 s) |
| **Cumple** | **no** | **no** |

**Decisión:**
- **Se conserva A:** detectar y alertar sin cambiar el dato. Es lo que el § 3 y el § 19 fijaron para el
  caso en que ningún tratamiento cumpla.
- **El tratamiento sigue siendo una decisión humana registrada.**
- **No se integra** el tratamiento al pipeline, ni se mide el mes completo con él.

**202006, sólo descriptivo.**
- Con la política definida (A), lo publicado no cambia: es la corrida de CA02. El detector marcaría
  las 47 columnas, las mismas que ya informa la alerta `observados_en_cero`.
- La ganancia de 202006 sigue pendiente de las etiquetas de 202007 y 202008.

**Lectura** (no cambia la decisión):
- **L es el único tratamiento con beneficio claro** cuando la columna corrupta está en el mes evaluado:
  suma +134 M en el binario.
- **Su riesgo está en dos lugares:** la propagación, donde A casi no pierde, y las anomalías largas,
  donde termina en NULL.
- **Una variante,** por ejemplo L sólo para el mes y no para la historia, o con otro tratamiento al
  agotar la antigüedad, sería un experimento nuevo. Habría que registrarlo antes de calcular y no
  podría evaluarse con estas mismas celdas como si fueran independientes. Lo decide el grupo.

**Limitaciones:**
- la corrupción simulada es sólo el patrón "toda la columna en 0"; no hay corrupciones parciales;
- son dos meses de desarrollo y una sola realización por escenario;
- los modelos se entrenaron con 201905, que trae el incidente real;
- 202006 no tiene ganancia medible todavía.

## 21. Reporte de seguimiento y detector en el circuito mensual

> **Desde la integración (30-nov-2026):** el detector `cero_anomalo` quedó fuera del circuito (la detección es la
> etapa `calidad`; ver § 23 y `politica_incidentes.json`) y `mensual.detectar_cero_anomalo` ya no existe. El HTML lo
> genera la etapa `agregados_y_reporte` al publicar y `estado_mes.regenerar_reporte` al completar. Lo que sigue es la
> bitácora del 27-nov.

Rama `martin/reporte-seguimiento`, 27-nov. Pruebas locales con `ce02_b20m10`, pasado explícitamente;
`catalogo.ACTIVO` sigue en `tc01`.

### 1. Antes del reporte

- **Ganancias de referencia de E06 y CE02:** coinciden exactamente. Se verificaron modelos, cortes,
  etiquetas y datos (§ 20). Los números distintos de `ce02_ensambles_20.json` corresponden a otro
  corte, el minimax de 3,675 %, y a la ganancia suavizada.
- **Falsas alarmas:** la afirmación del § 20 se ajustó al alcance verificado. La tasa de falsas alarmas
  no está estimada, porque 2019 no tiene columnas legítimamente en 0.
- **Detector de E06:** no estaba conectado al circuito mensual; `tratamiento.py` sólo lo usaba la
  simulación. Ahora sí lo está, como **alerta**:
  - **Regla:** `cero_anomalo` en `politica_incidentes.json` (versión 3), de tipo `calidad_datos` y
    acción `advertir`, con `umbrales.cero_anomalo` (E ≥ 30 y referencia entre *t*−1 y *t*−3).
  - **Dónde corre:** `mensual.detectar_cero_anomalo`, después del perfil del mes y antes de las
    features.
  - **Qué no cambia:** el dato recibido, las features, el score, la selección ni la historia.
  - **Qué registra:** `reporte.json` → `deteccion_cero_anomalo`, con las columnas, E y el mes de
    referencia, y el incidente `cero_anomalo`; en el CSV acumulado, la columna
    `columnas_cero_anomalo`.
  - **Costo:** sin columnas candidatas, es decir sin columnas enteras en 0, no lee la historia.
- **Perfil del mes:** registra además los ceros por columna (`faltantes.ceros`), para la evolución de
  ceros del reporte.
- **Retrospectiva:** guarda los puntos de la curva de ganancia de cada estrategia (`curva`: 160 puntos,
  más el corte y el máximo ex post). Recalcula los meses completos que todavía no la tenían.

### 2. Reporte HTML

`<ejecución>/registro/reporte_seguimiento.html`, generado por `pipeline_competencia02/reporte_html.py`.

**Cuándo se genera.** Dentro de `mensual.regenerar_reporte`, el mismo paso que reescribe
`reporte_acumulado.csv`:
- al completar un mes;
- al recuperarlo después de un fallo;
- con `--solo-reporte`.

Se escribe en un temporal y se reemplaza entero. Si falla, se registra el error y la salida, la historia
y el CSV no cambian.

**A mano:** `python -m pipeline_competencia02.reporte_html --ejecucion <carpeta> --abrir`.

**Autocontenido.** No tiene scripts ni recursos externos: CSS y SVG van en línea, así que abre sin
conexión. Se adapta a modo claro y oscuro, y a un celular de 390 px sin desplazamiento horizontal.

**Contenido:**
1. **Resumen:** meses procesados, tiempo máximo, meses con alertas y meses con etiquetas completas.
2. **Catálogo y modelos:** id, score, corte, semillas y sha256 de cada modelo; versión de la política.
3. **Meses procesados:** estado, recuperado, intentos, calidad, clientes y estado de las etiquetas.
4. **Tiempo por mes y por etapa:** barras apiladas, con el límite de 900 s y el margen interno de 450 s
   marcados, y una tabla.
5. **Clientes, clientes nuevos e historia disponible.**
6. **Calidad de datos:**
   - un recuadro por mes con alertas (202002 y 202006), con reglas, alcance y la decisión de conservar
     los datos;
   - la evolución de ceros y faltantes;
   - una tabla por regla.
7. **Distribución de scores:** mediana y percentil 99 en escala logarítmica; el cambio contra el mes
   anterior; el significado de cada score.
8. **Envíos y coincidencia entre estrategias.**
9. **Etiquetas y ganancia:**
   - el estado de las etiquetas por mes, completa, parcial o pendiente;
   - las métricas pendientes se muestran como «pendiente», nunca como 0;
   - la ganancia, los BAJA+2 enviados, el AUC y el máximo ex post;
   - las curvas de ganancia de los meses completos.
10. **Importes:** 1.100.000 y 27.500, de la competencia 01, con su confirmación pendiente para la
    competencia 02; definiciones y límites.

**Gráficos:** colores validados con `validate_palette` en los dos modos. Como en modo claro tres colores
quedan por debajo de 3:1, cada gráfico tiene su tabla y su leyenda.

### 3. Verificación

| Prueba | Resultado |
|---|---|
| Secuencia guardada de CA02 (copia `reporte_copia_secuencia_ce02_b20m10_…`, `--solo-reporte`) | genera los 6 meses; los meses anteriores a esta rama muestran «no evaluada» o «no registrado» en lo que no tenían |
| **Secuencia nueva por el punto de entrada normal** (`secuencia_reporte_ce02_b20m10_202001_202006_20261127T205026`, `correr_meses` → `mensual` mes a mes, con reintento en 202003): todas las comprobaciones de siempre más `reporte_html_con_todos_los_completados` | ✓ en los 6 meses, incluido 202003, recuperado tras el fallo provocado |
| Detector en la secuencia | 202002: 6 columnas (E = 1.769–21.510, referencia 202001); 202006: 47 (E = 559–152.278, referencia 202005); ningún otro mes. El dato no cambia: `output/churn_<mes>.csv` e `historia/foto_mes=<mes>.parquet` son byte a byte iguales a los de CA02 en los 6 meses |
| Revisión visual (Chrome sin interfaz: escritorio en modo oscuro y claro, y 390 px en un marco) | se corrigieron escalas que no cubrían el máximo, rótulos superpuestos, marcas de eje no redondas y desbordes en celular |
| Pruebas | `pruebas/test_reporte.py`: HTML autocontenido, pendiente distinto de 0, alertas, límites e importes; detector en el circuito sin cambiar el dato; puntos de la curva |

### 4. Costo añadido al tiempo mensual

| Parte | Costo medido en la secuencia |
|---|---|
| Detector `cero_anomalo` | 0 s en los meses sin candidatas; 0,09 s en 202002 y 1,02 s en 202006 |
| Generación del HTML | 0,02–0,05 s, dos veces por mes (la segunda incorpora el tiempo total) |
| Curvas en la retrospectiva | dentro de la regeneración del reporte: 0,09–0,51 s en total |
| **Total** | **≤ 1,7 s por mes (< 0,5 %)** |

**Tiempo mensual de la secuencia,** con arranque: 282,7, 321,1, 327,8 (320,0 + 7,8), 293,1, 297,2 y
390,7 s. Cumple el límite de 900 s y el margen interno de 450 s en los 6 meses.
- La máquina estaba menos cargada que en CA02 (347–476 s).
- La diferencia entre las dos corridas es carga de la máquina, no el reporte.

### 5. Pendientes para migrar a GCP

- **Rutas:** `config.toml` o variables `DMEYF_*` para datos, insumos, modelos y entornos.
  - Conviene que la carpeta de ejecución esté en el **disco local de la VM**: la publicación usa
    `os.replace` y renombres de carpetas, que no son atómicos sobre un bucket montado.
  - El bucket sirve para copiar las entradas y para respaldar `output/`, `registro/` y el HTML.
- **Modelos:** subir las copias de `RUTAS.modelos` (`ce02_b20m10`: 30 archivos). El catálogo verifica su
  sha256 al preparar la ejecución.
- **Versiones:** fijar Python, LightGBM, DuckDB y numpy iguales a las locales, y repetir en la VM la
  verificación de scores bit a bit (`scripts/verificar_scores.py`).
- **Hilos:** `HILOS = 4` está fijo; revisarlo según las vCPU de la VM.
- **Medición en la VM (T12):**
  - `scripts/medir_tiempos_catalogos.py` y una secuencia completa con reintento;
  - el reporte HTML muestra el tiempo por etapa contra 900 s y 450 s.
- **Diferencias de sistema operativo:**
  - las condiciones de máquina en Linux no tienen plan de energía, y la batería da `None`;
  - evitar la suspensión es sólo de Windows; en la VM, correr bajo `tmux` o `nohup`.
- **Ver el reporte:** abrirlo localmente después de copiarlo desde la VM o el bucket. Es un solo
  archivo y no necesita servidor ni conexión.

## 22. Tablero de seguimiento interactivo

Rama `martin/dashboard-seguimiento`. Reemplaza el reporte estático del § 21 por un tablero, en el mismo
archivo y con la misma integración: `<ejecución>/registro/reporte_seguimiento.html`, regenerado por
`mensual.regenerar_reporte` al publicar, al recuperar y con `--solo-reporte`.

**Cómo está armado:**
- **`reporte_html.py`:** arma un JSON sólo con los datos registrados y lo incrusta en el HTML.
- **`tablero/logica.js`:** selección, agregación, reglas de pendientes y formato; sin DOM, probado con
  Node.
- **`tablero/interfaz.js`:** pestañas, filtros y gráficos SVG.
- **`tablero/tablero.css`:** estilos con modo claro y oscuro.
- **Sin conexión:** JS y CSS van en línea, sin recursos externos.
- **Estado en la URL:** el de los filtros queda en el fragmento, por ejemplo
  `#v=negocio&m=202001,202002&e=binario&t=completa&c=202001`.

**Vistas** (pestañas en el mismo archivo):

| Vista | Contenido |
|---|---|
| **Negocio** | tarjetas de envíos, BAJA+2 capturadas, ganancia acumulada y costo, por estrategia; evolución con selector de métrica (ganancia, BAJA+2, envíos, costo, precisión, AUC, máximo ex post, ganancia / máximo); tabla con la diferencia entre estrategias; curva de ganancia del mes elegido; disponibilidad de etiquetas |
| **Modelo y datos** | scores con selector de estadístico y escala logarítmica, con el significado de cada score; cuantiles del mes; ceros y faltantes por variable, con selector de variable y mapa de alertas; clientes nuevos e historia; coincidencia entre estrategias; indicadores de deriva con su definición |
| **Operación** | meses completados, tiempo máximo, meses sobre 450 s o 900 s, intentos y rechazos; tiempo por etapa con etapas seleccionables y las líneas de 900 s (continua) y 450 s (punteada); memoria; versiones de catálogo, política, regla del target, software y modelos |

**Filtros compartidos:** meses, estrategia (ambas, binario o multiclase) y estado del target (completa,
parcial o pendiente), más el botón «Restablecer filtros». El catálogo de la ejecución se ve en el
encabezado, con su detalle desplegable.

**Reglas de agregación y pendientes:**
- **Al sumar meses** sólo se suman métricas aditivas: envíos, costo, BAJA+2 capturadas y ganancia.
- **La ganancia acumulada** es la suma de las campañas mensuales con target completo y se rotula así.
- **Los meses sin target** no suman: quedan «pendiente» o «parcial», nunca 0, al filtrar y al agregar
  meses.
- **AUC, precisión, cuantiles, coincidencia, tiempos y memoria** se muestran por mes: no hay promedios.
- **Dato faltante:** lo que una ejecución no registró, por ejemplo ceros, detector o versiones en meses
  anteriores, se muestra como «no disponible».

**Visible en todas las vistas:**
- **Importes:** 1.100.000 y 27.500, de la competencia 01, con la confirmación para C02 pendiente.
- **Alertas de datos:** las de 202002 y 202006, con la decisión de conservar el dato.
- **Por vista:** en Negocio, los meses sin target; en Operación, los meses sobre los límites y los
  reintentos.

**Indicadores de deriva disponibles**, contra el mes procesado anterior:
- **Δ nulos:** mayor cambio de la tasa de faltantes de una variable, y cuántas variables superan 20 pp.
- **Δ ceros:** lo mismo con el % de ceros entre observados, sólo para variables con al menos 1.000
  observados en los dos meses.
- **Mediana del score:** cociente contra el mes anterior.
- **Columnas en 0 inesperadas:** las de `cero_anomalo`.
- **PSI contra 2019:** no implementado; se muestra como «no disponible».

**Registro nuevo:** `reporte.json` → `versiones` (Python, LightGBM, DuckDB, numpy y pandas), para la vista
de Operación.

**Verificación:**

| Prueba | Resultado |
|---|---|
| Lógica (Node, `pruebas/test_tablero.py`; desde la integración, `pruebas/test_reporte_tablero.py`): filtros combinados, combinación sin meses, selección vacía, sumas sólo aditivas y sólo con target, meses sin target siguen pendientes, AUC por mes, agregar un mes, estado en la URL, formato | ✓ 8 pruebas |
| Dibujo (Chrome sin interfaz sobre `file://`): Negocio, Negocio con target pendiente, selección vacía, Modelo con filtro de estrategia, Operación | ✓ 5 pruebas |
| Apertura sin conexión: Chrome con la red bloqueada (proxy y DNS inválidos) | ✓ se dibuja |
| Corrida anterior al registro de ceros, detector y versiones (copia de CA02) | ✓ las tres vistas; lo faltante figura «no disponible» |
| Actualización mensual por el punto de entrada normal: copia de la secuencia sin 202006, `mensual --mes 202006 --copiar-desde` | ✓ 6 meses; 202004 pasa de parcial a completa, 202005 parcial, 202006 pendiente; salida idéntica a la original |
| Revisión visual: escritorio en modo claro y oscuro, y celular de 390 px | ajustados el tamaño de texto, los rótulos, el mapa de alertas con desplazamiento y el indicador de ceros |

**Costo de generación:**
- 0,07–0,13 s fuera del proceso, para 6 meses y un archivo de 149 KB;
- dentro del mes, 0,06 s más 0,05 s, con la regeneración final.
### 22 bis. Una sola página para el tablero en vivo y el reporte guardado (cambio `tablero-unico`, 30-nov)

El tablero de este § pasa a ser también el tablero en vivo (`docs/reporte.md` § Una página, dos fuentes). Se le
agregan las pestañas **Corridas** y **Avisos** (solo en vivo), la franja de estado del encabezado y cuatro bloques
del registro: mediciones eventuales (Negocio), catálogo de cada mes y variables más importantes (Modelo y datos),
corridas con su commit y respaldos (Operación). En el reporte guardado, Corridas y Avisos no aparecen y los bloques
del registro dicen «solo en el tablero en vivo». `tablero.html` se borró.

| Prueba | Resultado |
|---|---|
| Lógica en vivo (Node, `test_reporte_tablero.TestLogicaEnVivo`): cantidad por regla y mes, último respaldo, intentos de un mes, cambio de catálogo, importancia asignada por huella con la marca «nueva» | ✓ 5 pruebas |
| Mismas cifras (`test_tablero.test_mismas_cifras_en_vivo_y_en_el_guardado`, Chrome por DevTools con `pruebas/navegador.js`): Negocio, Modelo y datos y Operación dibujadas en vivo (servidor + Postgres local + reporte publicado) y desde el archivo guardado de la misma carpeta | ✓ idénticas hasta los bloques del registro |
| Corridas en vivo (`test_corridas_avanza_sin_recargar`): una etapa insertada en la base aparece en la pestaña abierta | ✓ sin recargar |
| Copia sin conexiones (`test_reporte.test_copia_sin_conexiones`, `test_reporte_tablero.test_copia_sin_pestañas_en_vivo`): sin `EventSource` ni `/api/`; sin Corridas ni Avisos | ✓ |
| Modo público en todas las direcciones (`test_publico_en_todas_las_direcciones`) | ✓ sin quién, máquina, trazas, errores, mails ni números de cliente |

## 23. C02 — tratamiento de variables rotas (protocolo, escrito antes de correr)

> **Numeración y relación con E06 (nota de la integración, 30-nov-2026).** En la rama `esqueleto-del-pipeline` este
> protocolo y sus resultados eran los § 19 y § 20; al integrarla con `main`, esos números ya eran de E06 (§ 19–20) y
> del reporte y el tablero de seguimiento (§ 21–22), así que C02 pasa a § 23–24. `resultados/c02_tratamiento.json` y
> el historial de la rama citan «§ 19»: es este protocolo. El texto del protocolo, la regla y los resultados no se
> cambiaron; sólo se agregaron esta nota y la del umbral de ruido (después de la regla).
>
> **C02 es un experimento posterior a E06, con otro diseño y otro criterio de adopción.** No revisa E06 ni lo
> invalida: responde otra pregunta.
>
> | | E06 (§ 19–20) | C02 (§ 23–24) |
> |---|---|---|
> | Modelos | `ce02_b20m10` fijo, sin reentrenar | 5 semillas de `ce02` **reentrenadas** con cada tratamiento (y las actuales, como referencia) |
> | Detector | `cero_anomalo` (`tratamiento.py`): columna en 0 con E ≥ 30 valores distintos de 0 esperados | `calidad.py`: proporción de ceros o faltantes contra la mediana de la historia (`politica_incidentes.json`) |
> | Último valor | valor del mes anterior del cliente, hasta tres meses tratados | último valor **sano** entre las dos observaciones previas; al tercer mes roto seguido, faltante |
> | Inyección | patrones C47 (las 47 de 202006, con su forma), C7 y C6 en 201907–201909 | patrón real de 201905 y 9, 20 y 40 variables al azar, en 201908 y 201909 |
> | Criterio | sin falsas alarmas del detector; **en cada** escenario y mes, pérdida ≤ 2,2 M (2 BAJA+2); suma > 0 en binario y ≥ 0 en multiclase; costo | **suma** de la ganancia del binario sobre los casos inyectados > 0, con 4 de 5 semillas a favor; meses limpios sin caer más de 2 % |
> | Resultado | N y L no cumplen (L pierde 3,3 M y 6,6 M en dos combinaciones): **se conserva advertir** | faltante y último valor cumplen; **último valor** (catálogo `cf01`) |
>
> Las dos conclusiones no se contradicen como mediciones: E06 mide L sin reentrenar y exige no perder en ninguna
> combinación; C02 mide el tratamiento con modelos entrenados con él y juzga la suma. La pérdida puntual que hizo caer
> L en E06 (propagación y tres meses seguidos tratados) no está evaluada por el criterio de C02. Que se adopte C02 para
> el catálogo de la clase es una decisión del grupo registrada en `cf01` (`catalogo.ACTIVO`), no un resultado de E06.


Rama `esqueleto-del-pipeline`, tarea 7.3. Script `experimentos/c02_tratamiento.py`; resumen en
`resultados/c02_tratamiento.json`.

- **Pregunta:** cuando una variable llega rota (toda en cero) en un mes, ¿conviene no tratarla, pasarla a faltante o
  arrastrar el último valor del cliente? El tratamiento se aplica antes de lags y deltas
  (`features.sql_tratada`), igual en la fábrica y en la corrida, y la historia guarda el valor crudo.
- **Datos:** solo 2019. Entrenamiento 201903–201906; medición en 201908 y 201909 (desarrollo). 201910 sigue
  bloqueado. No se usa nada de 2020; que haga falta probar 40 variables se sabe por 202006 (30 a 47 variables rotas
  según la regla), y eso se declara al tutor.
- **Máscara:** la detección de `calidad.py` con los umbrales de `politica_incidentes.json` v3, mes a mes contra los
  anteriores (`resultados/c01_calidad_2019.json`): en el entrenamiento marca `Visa_Finiciomora` en 201903 y 201906,
  los débitos automáticos de Visa en 201904 y las 7 de rentabilidad, comisiones y márgenes en 201905. Las variables
  inyectadas se agregan a la máscara del mes inyectado y se comprueba que la detección también las marca.
- **Inyección:** las variables elegidas valen 0 para todos los clientes del mes inyectado. Patrones:
  1. `real`: las 7 de 201905;
  2. `n9`, `n20`, `n40`: 9, 20 y 40 variables al azar (`numpy default_rng(20261128)`) entre las que no fueron casi
     todas cero en 2019 (se excluyen las 33 de `c01`), anidadas (las 9 están en las 20 y las 20 en las 40).
  Casos: inyectar en 201908 y medir en 201908 (el mes roto) y en 201909 (sus lags); inyectar en 201909 y medir en
  201909. Más los meses limpios (sin inyección) 201908 y 201909.
- **Tratamientos:** `ninguno`, `faltante` y `ultimo_valor` (el último valor del cliente en un mes sano entre sus
  dos observaciones previas; con tres meses seguidos rotos, faltante: es la regla de cambio de régimen del diseño,
  y por eso la ventana es de dos observaciones y no de tres meses).
- **Modelos** (los hiperparámetros, el binado y las 300 rondas de `ce02`; 8 hilos):
  - `actuales`: las 5 primeras semillas de `ce02` por objetivo (20261124–20261128, idénticas a `tc01`), entrenadas
    con el entrenamiento crudo;
  - `reentrenados_<T>` para `T` = `faltante` y `ultimo_valor`: las mismas 5 semillas, entrenadas con el tratamiento
    `T` aplicado a la máscara del entrenamiento. Semillas pareadas: la semilla *i* de cada conjunto se compara con la
    semilla *i* del otro. Control previo: las features sin tratamiento que arma el script son iguales a las
    versionadas (`RUTAS.features_2019`) en los meses de entrenamiento y de medición.
- **Medida:** ganancia (`evaluacion/ganancia.py`) del binario (la recomendada) en el corte de `ce02` (2,35 % de los
  clientes), para el ensamble de 5 y para cada semilla sola en el mismo corte. El multiclase en su corte (2,725 %) y
  el AUC de BAJA+2 se informan sin entrar en la regla.
- **Comparación principal:** cada `T` aplicado con sus modelos reentrenados (`reentrenados_<T>` + `T`) contra lo de
  hoy (`actuales` + `ninguno`). `Δ_T` = suma, sobre los casos inyectados (4 patrones × 3 casos), de la diferencia de
  ganancia, para el ensamble y semilla por semilla.

**Regla de decisión** (escrita antes de correr):
1. `T` **mejora** si `Δ_T` del ensamble es positiva y la diferencia pareada es positiva en al menos 4 de las 5
   semillas (umbral de ruido: con 5 semillas, 4 de 5 a favor es lo mínimo que no se explica por azar con una
   moneda al 90 %; **la justificación es incorrecta**, ver la nota después de la regla).
2. `T` **no empeora los meses limpios** si la diferencia del ensamble en 201908 + 201909 sin inyección es mayor que
   −2 % de la ganancia de `actuales` en esos meses.
3. Entre los `T` que cumplen 1 y 2 se elige el de mayor `Δ_T`; si los dos cumplen y la diferencia pareada entre ellos
   no es positiva en al menos 4 de 5 semillas, se elige `faltante` (no inventa valores y es más simple de explicar).
4. Si ninguno cumple, el tratamiento es `ninguno` y la corrida sigue advirtiendo, como hoy.

> **Nota sobre el umbral de ruido (agregada en la integración, 30-nov-2026; la regla y los resultados no cambian).**
> La justificación «4 de 5 es lo mínimo que no se explica por azar con una moneda al 90 %» es incorrecta. Si cada
> semilla tuviera la misma probabilidad de quedar a favor o en contra (moneda equilibrada, independientes), la
> probabilidad de ver **al menos 4 de 5** a favor es (5 + 1)/32 = **18,75 %**: 4 de 5 se explica por azar casi una vez
> de cada cinco. Con 5 semillas, el único resultado por debajo de 10 % (prueba de signos unilateral) es **5 de 5**,
> con 1/32 = 3,1 %. Además, las semillas se miden sobre los mismos meses y casos inyectados: miden la variación entre
> semillas, no la de meses nuevos, así que ni 5 de 5 garantiza que el efecto se repita en otros meses.
> Lo que se observó (§ 24): 5 de 5 en las tres comparaciones (faltante contra hoy, último valor contra hoy y último
> valor contra faltante); cada una tiene p = 1/32 ≈ 0,031 unilateral y, corrigiendo por las tres (Bonferroni),
> ≈ 0,094. La elección de último valor también pasa con el umbral bien justificado (5 de 5), pero la regla escrita
> (4 de 5) no es un control al 90 %, y su uso en otros experimentos debe leerse así.

Se informa además, sin entrar en la regla, `actuales` con cada tratamiento aplicado solo en la inferencia (lo que
pasaría sin reentrenar).

**Consecuencia:** el tratamiento elegido se aplica en la fábrica y en la corrida (7.5) y obliga a reentrenar el
catálogo y volver a derivar los cortes (7.7).

## 24. Resultados de C02

Corrido el 28-nov-2026 en `dmeyf-vm-1` (`experimentos/c02_tratamiento.py`, resumen completo en
`resultados/c02_tratamiento.json`).

**Verificaciones.** Las features sin tratamiento que arma el script son iguales a las versionadas en 201903 y 201908.
La detección marca todas las variables inyectadas salvo 2 o 3 de las 40 (`ctransferencias_recibidas`,
`mtransferencias_recibidas`, `ccajeros_propios_descuentos`), que ya tenían 95 % o más de ceros y la regla no considera
rotas a propósito; el protocolo las agrega igual a la máscara.

**Ganancia del binario en el corte de ce02 (millones), sumada sobre los casos de cada patrón** (inyectado en 201908
medido en 201908 y 201909, e inyectado en 201909 medido en 201909; limpio = 201908 + 201909 sin inyectar):

| Patrón | Hoy (actuales, sin tratar) | Faltante, reentrenados | Último valor, reentrenados | Actuales + faltante | Actuales + último valor |
| --- | --- | --- | --- | --- | --- |
| limpio | 430,3 | 445,7 | 445,7 | 421,5 | 429,2 |
| real (7 de 201905) | 663,1 | 691,7 | 689,5 | 640,0 | 665,3 |
| 9 al azar | 642,2 | 690,6 | 679,6 | 623,5 | 645,5 |
| 20 al azar | 494,8 | 611,4 | 665,3 | 571,8 | 623,5 |
| 40 al azar | 445,3 | 600,4 | 655,4 | 534,4 | 580,6 |

**Regla del § 23** (citada como § 19 en el resumen guardado):
1. *Mejora* (casos inyectados, contra hoy): faltante +348,7 M, último valor +444,4 M; los dos con la diferencia pareada
   positiva en las 5 semillas.
2. *No empeora los meses limpios*: los dos +15,4 M.
3. Entre los dos, último valor gana en las 5 semillas pareadas → **se elige último valor**.

Las tres diferencias pareadas quedaron a favor en 5 de 5 semillas (prueba de signos: ver la nota del § 23).

Lectura: con pocas variables rotas los dos tratamientos se parecen (faltante apenas arriba); con muchas, arrastrar el
último valor sano pierde mucho menos, que es justamente el caso de 202006. Reentrenar con el tratamiento suma además
en los meses limpios (los modelos dejan de aprender del 201905 roto). Sin reentrenar, faltante empeora y último valor
queda igual o mejor que hoy.

**Consecuencia:** el catálogo de la clase es `cf01` (ce02 reentrenado con último valor, 7.7), con sus cortes vueltos a
derivar con el procedimiento del § 13 (`experimentos/cf01_cortes.py`). El tratamiento lo declara cada catálogo
(`tratamiento` en el manifiesto), así ce02 y tc01 siguen corriendo sin tratar.

> **Nota (2-dic, § 26, tarea 5.4 de `muestreo-de-continua`).** El +15,4 M de los meses limpios no se reproduce con los
> catálogos de 20 semillas, cada uno en su corte minimax: `cf01` − `ce02` da, en el binario, +0,00 M en 201908 y
> −4,40 M en 201909 (11 y 6 de 20 semillas a favor). La elección de «último valor» no cambia: se decidió por los
> casos inyectados (regla 1), y los meses limpios solo tenían que no empeorar.

## 25. M01 — muestreo de CONTINUA (protocolo, escrito antes de entrenar)

Rama `agustina/muestreo-de-continua` (cambio de OpenSpec `muestreo-de-continua`). Fábrica `entrenamiento/fabrica.py`
con los catálogos `cf01_m50` y `cf01_m25`; evaluación `experimentos/m01_muestreo.py`; resumen en
`resultados/m01_muestreo.json`. Este protocolo se commitea antes de fabricar ningún brazo.

- **Pregunta:** ¿se puede entrenar el catálogo con todas las bajas y una fracción f de CONTINUA, con peso 1/f, sin
  perder ganancia y bastante más rápido? Acá no se busca ganar: se busca **no perder** y ahorrar tiempo.
- **Qué cambia respecto del vigente (`cf01`):** solo las filas y los pesos del `Dataset` de entrenamiento de cada
  modelo. El modelo de semilla `s` entrena con todas las BAJA+1 y BAJA+2 de 201903–201906 y con `round(f · n_continua)`
  CONTINUA elegidas sin reposición por `numpy.random.default_rng(s)` sobre los índices de las CONTINUA en el orden del
  entrenamiento (mes, cliente); las CONTINUA elegidas pesan 1/f y las bajas 1. El subconjunto sale de
  `Dataset.subset` del `Dataset` completo, así que hereda sus bins.
- **Qué es idéntico al vigente:** las 760 variables; el tratamiento de variables rotas «último valor»; el target
  versión 2; train 201903–201906; los hiperparámetros (`min_data_in_leaf` 200 incluido), las 300 rondas y el binado
  (`max_bin` 255, `data_random_seed` 1); las 20 + 20 semillas 20261124–20261143; el promedio de probabilidades.
- **Meses:** desarrollo en 201908 y 201909. 201910 sigue bloqueado (por código). Nada de 2020.
- **Brazos:** f = **0,5** (peso 2, `cf01_m50`) y f = **0,25** (peso 4, `cf01_m25`), contra f = 1 (`cf01`).
- **Margen de «no perder» δ**, fijado ahora desde `resultados/cf01_cortes.json`, sin mirar ningún brazo:
  δ_m = τ · ganancia máxima suavizada del ensamble de `cf01` en el mes m, con el τ de cada estrategia (ruido entre
  semillas en el corte, § 13).

  | Estrategia | τ | δ 201908 | δ 201909 |
  | --- | --- | --- | --- |
  | binario | 0,858 % | **1,72 M** (de 200,63 M) | **2,09 M** (de 243,62 M) |
  | multiclase | 0,894 % | **1,78 M** (de 198,74 M) | **2,07 M** (de 231,16 M) |

- **Corte de cada brazo:** el procedimiento de `cf01` (`experimentos/cf01_cortes.py`, § 13–14: minimax del peor
  arrepentimiento del ensamble de 20, τ del brazo, MVE y la prueba con ρ = 0,33), aplicado a las 20 semillas del brazo
  como si fuera el catálogo. La ganancia del brazo se mide en ese corte.
- **Transferencia del corte:** `evaluacion/comparacion.evaluar_brazo` (grilla de E01), el peor caso entre
  201908 → 201909 y 201909 → 201908, calculado igual para los tres f (el del vigente se calcula acá: no está en
  `cf01_cortes.json`).
- **Tiempo:** en una `n2-highmem-8`, 8 hilos, sin otro proceso, los tres f en la misma sesión. Por modelo, el tiempo
  de la fábrica (`entrenar_s`: armar el subconjunto + `lgb.train`; con f = 1, solo `lgb.train`, porque el `Dataset`
  completo se arma una vez por objetivo en los tres casos). Por objetivo, la mediana; el tiempo **por semilla** es la
  suma de la mediana del binario y la del multiclase. f = 1 se mide de nuevo con 3 semillas por objetivo (las
  primeras), porque los 5.580 s de `cf01` se midieron compartiendo la CPU.
- **Regla de adopción** (escrita antes de entrenar). Un f cumple si, en **las dos** estrategias (binario y multiclase,
  porque f se aplica al catálogo entero):
  1. la ganancia del ensamble en su corte es ≥ la del vigente en su corte − δ_m, en 201908 **y** en 201909;
  2. el peor caso de transferencia del corte es ≤ el del vigente + τ de la estrategia;

  y además:
  3. tiempo por semilla del vigente / tiempo por semilla del brazo ≥ **1,5**.

  Se adopta el f más chico que cumple. Si ninguno cumple, queda f = 1 y se registra igual en `docs/MEJORAS.md`.
- **Reutilización de f = 1:** los modelos de `cf01`, sin reentrenar, si pasan tres comprobaciones; si alguna falla, se
  reentrena `cf01` y queda escrito:
  1. filas, clases y clientes de 201908 y 201909 iguales a los de `cf01_cortes` (cantidad por clase y huella de la
     lista de clientes);

     > **Nota (2-dic, antes de fabricar ningún brazo).** `resultados/cf01_cortes.json` no guarda conteos ni clientes,
     > así que la referencia de la comprobación 1 es `conteo_v2` de `resultados/tc01_target_2019_v2.json` (cantidad
     > por clase y mes del target con que se entrenó y evaluó `cf01`) más clientes sin repetir; la huella de la lista
     > de clientes se guarda en `resultados/m01_muestreo.json` para los cambios siguientes. La comprobación 2 (envíos
     > por mes) ya fija las filas de cada mes.
  2. las predicciones del ensamble reproducen envíos, ganancia y AUC de BAJA+2 de `resultados/cf01_cortes.json` por
     mes y estrategia;
  3. el sha256 de cada modelo es el del manifiesto `catalogo/estrategias_cf01.json`.
- **f = 0,1:** solo si 0,25 cumple; se fabrica después y se informa como exploratorio, sin entrar en la regla.
- **Se informa además**, sin entrar en la regla: AUC de BAJA+2, la ganancia en el corte del vigente, la diferencia
  pareada por semilla en el corte de cada brazo y las ganancias máximas suavizadas.

**Limitaciones conocidas de antemano:**
- `min_data_in_leaf` cuenta filas, no pesos: con f < 1 una hoja de 200 filas pesa menos que en el vigente. Con
  hiperparámetros fijos no se corrige (el que mira pesos, `min_sum_hessian_in_leaf`, es de
  `busqueda-de-hiperparametros`).
- Dos meses de desarrollo, y el corte se elige con los mismos meses en que se mide; la transferencia es la medida
  fuera de muestra.
- La regla compara ensambles de 20; no dice nada de una semilla sola.
- El tiempo depende de la VM; por eso los tres f se miden en la misma sesión.

## 26. Resultados de M01

Corrido el 2-dic-2026 en `dmeyf-vm-m01` (`n2-highmem-8`, 8 hilos, sin otro proceso), sobre el protocolo del § 25.
Resúmenes: `resultados/m01_muestreo.json` (los brazos, la regla y la decisión), `resultados/m01_fidelidad.json`
(control de fidelidad con el f adoptado), `resultados/m01_exploratorio_f010.json` (f = 0,1). Las cifras de esta sección
y de la fila 1 de `docs/MEJORAS.md` las comprueba `python scripts/verificar_m01.py`.

**Primera corrida descartada: el peso 1/f no llegaba a LightGBM.** La fábrica llamaba a `set_weight(pesos)` antes de
`construct()` sobre el subset; con LightGBM 4.7 ese peso queda en el atributo de Python y no en el `Dataset` de C++,
así que los brazos se entrenaron con la muestra **sin repesar**. Lo delató el control de fidelidad: los modelos con
BAJA+1 a peso 0,5 salieron idénticos, semilla por semilla, a los de peso 1. Las pruebas no lo vieron porque leían
`get_weight()`; ahora leen el peso del handle después de entrenar y comprueban que el peso cambia el modelo (las tres
fallan con el código viejo). Arreglado el orden (`subset(filas).construct()` y después `set_weight`), se rehicieron
desde cero los dos brazos, la evaluación y la fidelidad (`scripts/m01_vm_rehacer.sh`). Los resultados sin repesar
quedan en `resultados/m01_muestreo_sin_peso.json` y `resultados/m01_fidelidad_sin_peso.json` como medición no
planeada (más abajo). f = 1 no pasa por `subset`: el vigente y su tiempo valen para las dos corridas.

**Reutilización de f = 1.** Las tres comprobaciones del § 25 pasan: filas, clases y clientes de 201908 y 201909; las
predicciones de `cf01` reproducen envíos, ganancia y AUC de `resultados/cf01_cortes.json`; los sha256 son los del
manifiesto. Los 6 modelos de `cf01` que se reentrenaron para medir el tiempo salieron byte a byte iguales.

**Tiempo por semilla** (mediana de `entrenar_s` por objetivo; por semilla = binario + multiclase):

| f | Binario | Multiclase | Por semilla | Aceleración |
| --- | --- | --- | --- | --- |
| 1 (`cf01`, 3 + 3 semillas) | 47,0 s | 139,5 s | 186,5 s | — |
| 0,5 (`cf01_m50`) | 26,6 s | 78,0 s | 104,6 s | 1,78× |
| 0,25 (`cf01_m25`) | 16,1 s | 47,8 s | 63,9 s | 2,92× |

**Ganancia del ensamble de 20 en el corte de cada brazo** (procedimiento de `cf01`), con δ = 1,72 M / 2,09 M
(binario) y 1,78 M / 2,07 M (multiclase) para 201908 / 201909:

| Brazo | Estrategia | Corte | 201908 | 201909 | AUC BAJA+2 | Transferencia (tope) |
| --- | --- | --- | --- | --- | --- | --- |
| `cf01` | binario | 2,40 % | 199,02 M (3.163 envíos) | 245,22 M (3.203 envíos) | 0,9034 / 0,9039 | 0,0200 |
| `cf01` | multiclase | 2,575 % | 197,06 M (3.394 envíos) | 231,11 M (3.436 envíos) | 0,8965 / 0,8990 | 0,0734 |
| `cf01_m50` | binario | 2,625 % | 201,85 M (+2,83 M; 3.460 envíos) | 242,47 M (**−2,75 M**; 3.503 envíos) | 0,9043 / 0,9044 | **0,0287** (0,0286) |
| `cf01_m50` | multiclase | 2,80 % | 198,82 M (+1,76 M; 3.690 envíos) | 229,46 M (−1,65 M; 3.736 envíos) | 0,8984 / 0,8998 | 0,0011 (0,0823) |
| `cf01_m25` | binario | 2,325 % | 210,54 M (+11,52 M; 3.064 envíos) | 251,29 M (+6,08 M; 3.102 envíos) | 0,9056 / 0,9066 | 0,0181 (0,0286) |
| `cf01_m25` | multiclase | 3,525 % | 201,13 M (+4,07 M; 4.646 envíos) | 230,34 M (−0,77 M; 4.704 envíos) | 0,8991 / 0,9021 | 0,0180 (0,0823) |

**Regla del § 25.**
- `cf01_m50` **no cumple**: en el binario, 201909 cae 2,75 M (más que δ = 2,09 M) y la transferencia (0,0287) pasa el
  tope por 0,0001. El multiclase y el tiempo (1,78×) cumplen.
- `cf01_m25` **cumple** las tres: ninguna caída mayor que δ (la peor, multiclase 201909, −0,77 M), transferencias
  0,0181 y 0,0180 bajo sus topes, 2,92× más rápido.
- **Se adopta f = 0,25** (el más chico que cumple). Semillas con diferencia pareada a favor en el corte del brazo
  (descriptivo): binario 15 de 20 en 201908 y 14 de 20 en 201909; multiclase 13 y 9 de 20.

**Lectura.** Que f = 0,25 cumpla y f = 0,5 no, y que el binario de f = 0,25 gane 11,52 M en 201908, no dice que menos
CONTINUA sea mejor: es variación entre muestras del mismo orden que δ. La medición sin repesar lo muestra (abajo): ahí
cumplía f = 0,5 y no f = 0,25. La regla se escribió antes de entrenar para decidir igual con ese ruido: lo que se
sostiene es que **f = 0,25 no pierde contra `cf01` y entrena casi tres veces más rápido**. La ganancia a favor no se
cuenta como mejora del modelo.

**Control de fidelidad (design, decisión 6; `experimentos/m01_fidelidad.py`).** E02 repetido (multiclase, BAJA+1 con
peso 0,5 contra 1, las 5 primeras semillas, variables tratadas), en el corte minimax de cada ensamble de 5:

| Régimen | 201908 (0,5 − 1) | 201909 (0,5 − 1) | Semillas a favor de 0,5 |
| --- | --- | --- | --- |
| completo (f = 1) | −1,62 M | +13,04 M | 2 de 5 / 2 de 5 |
| muestreo (f = 0,25, `cf01_m25`) | −12,62 M | −5,86 M | 0 de 5 / 0 de 5 |

**No es fiel**: en 201909 el signo se da vuelta. Con f = 0,25 el catálogo no pierde, pero un experimento que compare
brazos entrenados con f = 0,25 puede llegar a otra conclusión que con el train completo. Los cambios siguientes
comparan brazos con f = 1 (`docs/MEJORAS.md` § Orden planeado). La segunda corrida hizo primero el control con
`cf01_m50` (el default viejo del script; `resultados/m01_fidelidad_m50.json`): −9,29 M / +3,13 M, mismos signos que
el completo. Ese f no se adoptó, y el régimen completo es él mismo ruidoso (2 de 5 semillas a favor en cada mes, con
el ensamble +13,04 M en 201909), así que tampoco autoriza a comparar con f = 0,5.

**f = 0,1, exploratorio** (fabricado porque f = 0,25 cumple; no entra en la regla; `cf01_m10`): 38,1 s por semilla
(4,90×). Binario en 2,40 %: 208,92 M (+9,90 M) y 254,02 M (+8,80 M), AUC 0,9088 / 0,9087, pero transferencia 0,0485,
muy por encima del tope de 0,0286. Multiclase en 2,80 %: 196,62 M (−0,44 M) y 232,76 M (+1,65 M), transferencia
0,0099. Con la regla, no cumpliría por la transferencia del binario.

**Medición no planeada: muestreo sin repesar** (primera corrida; `resultados/m01_muestreo_sin_peso.json`). Mismas
filas, peso 1 en todo. `cf01_m50`: binario 206,14 M (+7,12 M) y 249,09 M (+3,88 M) en 2,325 %, multiclase +3,44 M y
−0,19 M en 3,30 %, transferencias 0,0030 y 0,0296: habría cumplido. `cf01_m25`: binario +7,89 M y +1,49 M en 2,00 %
pero transferencia 0,0350; multiclase −1,40 M y −8,06 M en 2,675 %: no. El control de fidelidad de esa corrida no
midió nada (los brazos de peso 0,5 eran los de peso 1; `resultados/m01_fidelidad_sin_peso.json`).

**Consecuencias.**
- El catálogo con f = 0,25 (`cf01_m25`, 40 modelos en el bucket, sha256 y cortes en
  `catalogo/estrategias_cf01_m25.json`) queda como candidato. Si entra a la versión de la clase lo decide el equipo
  (tarea 5.3); `cf01` sigue activo.
- Para comparar brazos, f = 1 (el control no fue fiel).
- `min_data_in_leaf` 200 cuenta filas: con f = 0,25 una hoja de 200 filas pesa hasta 4 veces más. La comparación es
  con los hiperparámetros de `cf01`; `busqueda-de-hiperparametros` puede volver a mirarlo con
  `min_sum_hessian_in_leaf`.

**Comparación con Sampling_1 (H4, agregada el 2-dic después de los resultados).** M01 es la receta «final con bajas»
de H4 (`../experimento-sampling/experimentos/h4/README.md`): todas las bajas y f de CONTINUA con peso 1/f. Allá, en test
201910, con Optuna, final 201903–201908 y 8 réplicas × 20 semillas: `H4O-0.25` no pierde (−0,30 M, IC [−2,97; 2,38],
3,65×), `H4O-0.1` tampoco (−2,25 M, IC [−4,91; 0,41], 5,29×), `H4O-0.05` pierde (−6,14 M) y f = 0,5 no pierde en `H4F`
ni en `H4O-0.5`. Son dos mediciones independientes (otro mes, otros hiperparámetros, otro train) que coinciden en que
f = 0,25 no pierde. Que f = 0,5 no cumpla acá se explica por el margen: el δ de M01 (≈ 0,9 % de la ganancia, el τ de
`cf01`) es menos de la mitad del de Sampling_1 (2 %), y con ese margen su −2,75 M pasaría.
- Sampling_1 no midió fidelidad (si una comparación entre brazos muestreados llega a la misma conclusión que con todo):
  el control del § 26 es la única evidencia, y es débil, porque la comparación que repite (BAJA+1 a 0,5 contra 1) es
  ruido aun con el train completo (2 de 5 semillas a favor en cada mes). «No fiel» no prueba que el muestreo
  distorsione las comparaciones; solo que esta no se sostiene. Un control con una comparación de efecto claro queda
  propuesto como tarea 5.4.
- Lo que Sampling_1 dice de la búsqueda va a `busqueda-de-hiperparametros`: el ahorro grande está en achicar la
  búsqueda con una muestra uniforme (`H3-0.1` +1,71 M; `H3-0.25` 4,38×, `H3-0.05` 10,56×) y no en buscar sobre la receta
  con todas las bajas (`H4H-0.1` −11,41 M, `H4U-0.1` −8,02 M; «siempre OP» con `H4O-0.5`, 2,31× contra 12,50× de
  `H4F-0.05`, sin ganar).

**Control de fidelidad con C02 (tarea 5.4, 2-dic; `experimentos/m01_fidelidad_c02.py`,
`resultados/m01_fidelidad_c02.json`).** Se repitió la comparación de C02 (variables tratadas con «último valor» contra
sin tratar, en los meses limpios) con 20 semillas y las dos estrategias: completo `cf01` − `ce02`, muestreo `cf01_m25` −
`ce02_m25` (`ce02` con f = 0,25, fabricado para esto). Diferencia del ensamble en el corte minimax de cada brazo y
semillas a favor (pareadas, cada brazo en su corte):

| Régimen | Estrategia | 201908 | 201909 |
| --- | --- | --- | --- |
| completo | binario | +0,00 M (11 de 20) | −4,40 M (6 de 20) |
| completo | multiclase | +3,71 M (5 de 20) | +0,77 M (5 de 20) |
| muestreo (f = 0,25) | binario | +8,94 M (12 de 20) | −4,21 M (4 de 20) |
| muestreo (f = 0,25) | multiclase | −2,64 M (5 de 20) | −10,84 M (4 de 20) |

Por la regla escrita, **no es fiel** en ninguna estrategia (el multiclase se da vuelta en los dos meses). Pero la
premisa de la tarea falló: con el train completo, la comparación de C02 en los meses limpios **tampoco tiene efecto
claro** con 20 semillas en el corte de cada brazo (binario 0,00 y −4,40 M; multiclase con el ensamble a favor y 15 de
20 semillas en contra). El +15,4 M del § 24 se midió con 5 semillas en el corte de `ce02`; no se reproduce acá (nota en
el § 24). Así que este control, como el de 5.1, compara signos de dos diferencias que son ruido, y la fidelidad queda
**sin decidir**, no refutada.

**Consecuencia:** sigue f = 1 para comparar brazos (nada mostró que f = 0,25 conserve las conclusiones), y un control
útil necesita una comparación con un efecto que se vea con 20 semillas en 201908 y 201909 con el train completo.
Observación posterior, que no decide nada: la diferencia entre estrategias dentro de un mismo catálogo (binario −
multiclase, cada uno en su corte) tiene el mismo signo en los tres f de la tabla de arriba, y en 201909 es grande
(`cf01` +14,11 M, `cf01_m50` +13,01 M, `cf01_m25` +20,95 M); falta ver si ese efecto es claro semilla por semilla antes de
usarlo como control.


## 27. P01 — peso de BAJA+1 en el binario (protocolo, escrito antes de entrenar)

Rama `agustina/peso-de-baja1` (cambio de OpenSpec `peso-de-baja1`). Fábrica `entrenamiento/fabrica.py` con los
catálogos `cf01_p03` y `cf01_p05`; evaluación `experimentos/p01_peso_baja1.py` con la regla de
`evaluacion/regla_mejora.py`; resumen en `resultados/p01_peso_baja1.json`. Este protocolo se commitea antes de fabricar
ningún brazo. Corre a la vez que L01 (`limpieza-de-datos-rotos`, § 29), contra la misma referencia.

- **Pregunta:** ¿el binario con las filas BAJA+1 a menor peso gana más que el binario de `cf01` en 201908 y en 201909?
  Antecedentes en la propuesta: autoresearch (+8,06 M en validación 201908 con 0,3, otra referencia) y el modelo D del
  grupo «targets» (Optuna eligió 0,40; ganó en 16 de 20 semillas en 201910 pero en 4 de 20 en 201909).
- **Qué cambia respecto del vigente (`cf01`):** solo el peso de las filas BAJA+1 en el `Dataset` de entrenamiento del
  **binario**: 0,3 o 0,5. CONTINUA y BAJA+2 pesan 1. El modelo entrena sobre `Dataset.subset(todas las filas)` del
  `Dataset` completo, con el peso puesto después de `construct()` (hereda los bins; § 26 explica por qué el orden).
- **Qué es idéntico al vigente:** las 760 variables; el tratamiento «último valor»; el target versión 2; train
  201903–201906 **completo** (f = 1: el control de fidelidad de M01 no fue fiel, `docs/MEJORAS.md` § Orden planeado);
  hiperparámetros (`min_data_in_leaf` 200 incluido), 300 rondas, binado (`max_bin` 255, `data_random_seed` 1); las 20
  semillas 20261124–20261143 del binario; el promedio de probabilidades. El multiclase no cambia: los brazos usan los
  mismos 20 modelos de `cf01`.
- **Meses:** desarrollo en 201908 y 201909. 201910 sigue bloqueado (por código). Nada de 2020.
- **Brazos:** BAJA+1 a **0,3** (`cf01_p03`) y a **0,5** (`cf01_p05`), contra el binario de `cf01` (peso 1).
- **Reutilización de `cf01`:** sin reentrenar, si pasan las tres comprobaciones de M01 (§ 25): filas, clases y
  clientes de 201908 y 201909 (con la huella guardada en `resultados/m01_muestreo.json`); las predicciones reproducen
  envíos, ganancia y AUC de `resultados/cf01_cortes.json`; sha256 del manifiesto. Si alguna falla, se reentrena y
  queda escrito.
- **Corte de cada brazo:** el procedimiento de `cf01` (`experimentos/cf01_cortes.py`: minimax, τ del brazo, MVE,
  prueba con ρ = 0,33) sobre sus 20 semillas, como si fuera el catálogo. La ganancia se mide en ese corte.
- **Regla de mejora** (escrita antes de entrenar; cada peso contra 1, por separado). Un peso **mejora** si cumple las
  tres:
  1. la ganancia del ensamble de 20 en su corte es **mayor** que la de `cf01` en su corte (199,02 M y 245,22 M) en
     201908 **y** en 201909;
  2. la diferencia pareada por semilla (cada semilla del brazo en el corte del brazo, menos la misma semilla de `cf01`
     en el corte de `cf01`) es positiva en **al menos 15 de 20** semillas en **cada** mes (por azar, < 2,1 % por mes;
     un empate cuenta como no positivo);
  3. el peor caso de transferencia del corte (`evaluacion/comparacion.evaluar_brazo`, grilla de E01) es ≤ el de `cf01`
     + τ del binario: **0,0200 + 0,0086 = 0,0286**.
- **Elección entre dos pesos que mejoran** (fijada ahora, para no elegir el mejor de tres por azar): se adopta **0,5**
  salvo que 0,3 cumpla también la regla **contra 0,5** (0,5 en el lugar de `cf01`, con su corte, su transferencia + τ
  del binario de `cf01`); entonces, 0,3. Si mejora uno solo, ese. Si ninguno, queda peso 1 y se registra igual en
  `docs/MEJORAS.md`.
- **Se informa además**, sin entrar en la regla: AUC de BAJA+2, las ganancias máximas suavizadas, la ganancia de cada
  brazo en el corte de `cf01` (2,40 %), el tiempo de entrenar por semilla (mediana de `entrenar_s`) y, como
  diagnóstico para la decisión aparte del rol del multiclase, el multiclase de `cf01` contra el binario adoptado.
- **Orden con L01:** si P01 y L01 mejoran los dos, se adopta primero P01 y L01 se vuelve a medir sobre el peso
  adoptado, con la misma regla, antes de adoptarse (§ 29; «en orden, no en paralelo», `docs/MEJORAS.md`).
- **Significado del puntaje:** con BAJA+1 a peso w el binario deja de ser P(BAJA+1 ∪ BAJA+2); el catálogo del brazo lo
  describe como «puntaje del objetivo binario con BAJA+1 a peso w, CONTINUA y BAJA+2 a peso 1». El corte por fracción
  de clientes no depende de la escala.

**Limitaciones conocidas de antemano:**
- `min_data_in_leaf` cuenta filas, no pesos; con BAJA+1 a 0,3 una hoja de 200 filas puede pesar menos. Con
  hiperparámetros fijos no se corrige (`min_sum_hessian_in_leaf` es de `busqueda-de-hiperparametros`).
- Dos meses de desarrollo y el corte se elige con los mismos meses en que se mide; la transferencia es la medida fuera
  de muestra.
- 15 de 20 en cada mes es exigente: un efecto chico y real puede no pasar. Se informa la diferencia completa.
- Solo se prueban 0,3 y 0,5; el 0,4 que eligió Optuna en «targets» queda entre los dos.

## 28. Resultados de P01

Corrido el 2-dic-2026 en `dmeyf-vm-p01` (`n2-highmem-8`, 8 hilos), sobre el protocolo del § 27 (21:58–22:42 UTC).
Resumen: `resultados/p01_peso_baja1.json`; las cifras de esta sección y de la fila 2 de `docs/MEJORAS.md` las comprueba
`python scripts/verificar_p01.py`.

**Reutilización de `cf01`.** Las tres comprobaciones pasan (filas, clases y clientes; las predicciones reproducen
`resultados/cf01_cortes.json`; sha256 del manifiesto): el binario de peso 1 no se reentrenó. τ del binario de `cf01`:
0,00858.

**Binario, ensamble de 20 en el corte de cada brazo** (procedimiento de `cf01`):

| Catálogo | BAJA+1 | Corte | 201908 | 201909 | AUC BAJA+2 | Transferencia | En el corte de `cf01` (2,40 %) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `cf01` | 1 | 2,40 % (MVE) | 199,02 M; 3.163 envíos | 245,22 M; 3.203 envíos | 0,9034 / 0,9039 | 0,0200 | 199,02 M / 245,22 M |
| `cf01_p05` | 0,5 | 2,60 % (minimax) | 208,26 M (+9,24 M); 3.427 envíos | 239,00 M (−6,21 M); 3.469 envíos | 0,9021 / 0,9035 | 0,0403 | 196,82 M / 239,72 M |
| `cf01_p03` | 0,3 | 2,625 % (MVE) | 200,75 M (+1,73 M); 3.460 envíos | 233,67 M (−11,55 M); 3.503 envíos | 0,9001 / 0,9009 | 0,0006 | 200,12 M / 233,12 M |

**Regla de mejora del § 27** (cada peso contra 1):

| Peso | 1. Ensamble mayor en los dos meses | 2. ≥ 15 de 20 semillas en cada mes | 3. Transferencia ≤ 0,0286 | Resultado |
| --- | --- | --- | --- | --- |
| 0,5 | **no** (+9,24 M / −6,21 M) | **no** (12 y 9 de 20; media +3,13 M / −1,04 M) | **no** (0,0403, tope 0,0286) | **no mejora** |
| 0,3 | **no** (+1,73 M / −11,55 M) | **no** (9 y 5 de 20; media −3,99 M / −6,71 M) | sí (0,0006, tope 0,0286) | **no mejora** |

⇒ **Ningún peso mejora: queda BAJA+1 con peso 1.** Como ninguno mejora, no hubo comparación entre pesos ni
diagnóstico del multiclase.

**Lectura.** Los dos pesos ganan en 201908 y pierden en 201909, y en ninguno de los dos meses una mayoría clara de
semillas está a favor: es lo que vio el grupo «targets» con su modelo D (16 de 20 en 201910 pero 4 de 20 en 201909) y
lo que vio E02 con el multiclase (§ 8: −6,2 M y +5,9 M). El AUC de BAJA+2 baja con el peso (0,3 es el más bajo en los
dos meses). La señal de autoresearch (+8,06 M en validación 201908) aparece acá solo en 201908 con 0,5 (+9,24 M en su
corte), y ese brazo es también el de peor transferencia (0,0403): su corte no se sostiene entre meses. Con 0,3 el corte
transfiere muy bien (0,0006) pero pierde 11,55 M en 201909.

**Tiempo** (informado, no entra en la regla): mediana de entrenar el binario 48,2 s con 0,5 y 48,2 s
con 0,3, como el de peso 1 en M01 (47,0 s): el peso no cambia el costo. La inferencia es la misma.

**Consecuencias.**
- El catálogo de referencia sigue siendo `cf01`, con el binario de peso 1. `cf01_p03` y `cf01_p05` quedan en el bucket
  como evidencia (`catalogo/estrategias_cf01_p0x.json` con sus sha256 y cortes) y no se usan.
- L01 (§ 29) no necesita volver a medirse sobre P01: si mejora, se adopta sobre `cf01` (§ 29, punto 5).
- `peso-de-baja3` partía del peso de BAJA+1 que quedara: queda 1, así que su experimento compara BAJA+3 con peso
  propio contra `cf01` (nota en su propuesta).
- El código del peso por clase (`pesos_clase` en la fábrica y el significado del score tomado del catálogo) queda: lo
  usa `peso-de-baja3`.
## 29. L01 — limpieza de datos rotos (protocolo, escrito antes de mirar las series)

Rama `agustina/limpieza-de-datos-rotos` (cambio de OpenSpec `limpieza-de-datos-rotos`). Los § 27–28 son de P01 (peso de
BAJA+1, rama `agustina/peso-de-baja1`), que corre a la vez contra la misma referencia. Series:
`experimentos/l01_series.py` → `resultados/l01_series.json`; fábrica `entrenamiento/fabrica.py` con los catálogos
`cf01_lt`, `cf01_ltd` y `cf01_ld`; evaluación `experimentos/l01_limpieza.py` con la regla de
`evaluacion/regla_mejora.py` (la misma de P01); resumen en `resultados/l01_limpieza.json`. Este protocolo se commitea
antes de calcular las series y antes de fabricar ningún brazo.

- **Pregunta:** ¿existen en nuestros datos de 2019 los dos patrones de dato roto que encontró autoresearch, y
  tratarlos mejora al binario de `cf01` en 201908 y 201909?
  - **Saltos de cierre de trimestre** en `Visa_mpagado`, `Visa_delinquency`, `Master_mpagado` y
    `Master_delinquency`: saltan en los meses 03 y 06 y vuelven al mes siguiente.
  - **Cambio de definición en 201906** de pago de servicios y `pagomiscuentas` (`cpagodeservicios`,
    `mpagodeservicios`, `cpagomiscuentas`, `mpagomiscuentas`).

### 1. Criterio de existencia (fijado ahora, sin haber mirado las series)

`l01_series.py` calcula, para cada mes de 201901–201912 y cada una de las ocho columnas, la media (de los valores no
nulos), la proporción de ceros y la de faltantes. No lee la clase, así que entran los cuatro cierres de 2019.

- **Salto de cierre.** Para un cierre M ∈ {201903, 201906, 201909, 201912}: r_M = media(M) / media(M−1) − 1 y vuelta
  v_M = media(M+1) / media(M) − 1 (para 201912 solo r: 202001 no se mira). Para los meses que no son cierre
  (201902, 201904, 201905, 201907, 201908, 201910, 201911), r se calcula igual; la referencia es la mediana de |r| en
  esos meses. Hay **salto en M** si |r_M| ≥ 5 %, |r_M| ≥ 3 × esa mediana y, cuando hay v_M, v_M tiene el signo
  contrario de r_M. La columna entra en la lista de cierre si hay salto en **al menos 3 de los 4 cierres**.
- **Cambio de definición en 201906.** Para cada una de dos medidas (la media y la proporción de no ceros entre los
  observados): la mediana mensual en 201901–201905 y la mediana mensual en 201906–201912. La columna entra si en alguna
  de las dos medidas una mediana es al menos **el doble** de la otra.
- Una columna que no cumple sale. Un patrón sin columnas sale del cambio y se registra «no medido: no aparece en
  nuestros datos». Las series completas se informan aunque no entren.

### 2. Tratamientos

Se aplican sobre la historia cruda, después del tratamiento de variables rotas («último valor») y antes de lags y
deltas, igual en la fábrica y en la corrida (`features.sql_limpieza`):
- **cierre:** en los meses 03, 06, 09 y 12, cada columna de la lista toma el valor del cliente en el mes calendario
  anterior (ya tratado si estaba roto); si el cliente no estaba en ese mes, faltante. Por calendario: en producción no
  necesita el mes siguiente.
- **definición:** cada columna que entra pasa a faltante en los meses anteriores a 201906. Solo toca el entrenamiento;
  en producción todos los meses son posteriores.

### 3. Medición en orden

- **Paso 1:** `cf01_lt` (cierre) contra `cf01`.
- **Paso 2:** el brazo con la definición contra la referencia que dejó el paso 1: `cf01_ltd` (cierre + definición)
  contra `cf01_lt` si el cierre se adoptó; `cf01_ld` (solo definición) contra `cf01` si no.
- Un patrón que no pasó el criterio del punto 1 no se mide (si es el cierre, el paso 2 es `cf01_ld` contra `cf01`).
- **Qué es idéntico al vigente:** las 760 variables (mismos nombres; cambian los valores tratados); el tratamiento
  «último valor»; el target versión 2; train 201903–201906 **completo** (f = 1); hiperparámetros, 300 rondas, binado;
  las 20 + 20 semillas 20261124–20261143; el promedio de probabilidades. Las dos estrategias se reentrenan, porque
  cambian las variables.
- **Meses:** desarrollo en 201908 y 201909. 201910 sigue bloqueado (por código). Nada de 2020 (tampoco para las
  series: 201912 sin vuelta).
- **Reutilización de `cf01`:** sin reentrenar, con las tres comprobaciones de M01 (§ 25).
- **Corte de cada brazo:** el procedimiento de `cf01` (`cf01_cortes.cortar`) sobre sus 20 semillas, por estrategia.

### 4. Regla de mejora (la de P01, § 27, sobre el binario, la estrategia recomendada)

Un paso **mejora** si el binario del brazo cumple las tres, contra el binario de su referencia:
1. ganancia del ensamble de 20 en su corte **mayor** que la de la referencia en su corte, en 201908 **y** en 201909;
2. diferencia pareada por semilla (cada una en el corte de su catálogo) positiva en **al menos 15 de 20** semillas en
   **cada** mes (un empate cuenta como no positivo);
3. peor caso de transferencia del corte ≤ el de la referencia + τ del binario de `cf01` (0,0086); contra `cf01`:
   **0,0286**.

El multiclase se informa con las mismas medidas, sin entrar en la regla. Se informa además: AUC de BAJA+2, ganancias
máximas suavizadas, la ganancia en el corte de la referencia y, para cada columna de la lista de cierre, la media
cruda, tratada y del mes anterior en 201909 (el único cierre de desarrollo).

### 5. Orden con P01 y nueva medición

Si P01 y algún paso de L01 mejoran los dos, se adopta primero P01 (fijado en su design, decisión 6) y la limpieza
adoptada (los patrones que mejoraron, juntos) se vuelve a medir **encima**: `cf01_p0x_l` (el peso adoptado y la
limpieza) contra `cf01_p0x`, con la misma regla y el tope de transferencia del binario de `cf01_p0x` + 0,0086. Si pasa,
se adopta y su fila de `docs/MEJORAS.md` es sumable; si no, no se adopta. Si mejora uno solo, no hay nueva medición.

**Limitaciones conocidas de antemano:**
- La regla de calendario sale de cuatro cierres de 2019 (uno sin vuelta); puede no valer en 2020. Por eso cada cierre
  procesado guarda el tamaño del salto (spec «Evidencia del salto en cada cierre»).
- 201909 es cierre: el brazo de cierre cambia variables del mismo mes de desarrollo en que se mide.
- El criterio del punto 1 se fijó sin ver las series: puede dejar afuera un patrón real o dejar entrar uno débil. Se
  informan las series completas.
- En autoresearch, 4 de los 8 arreglos que se mantuvieron bajaron la validación 201908, y el modelo que más limpió
  quedó último en el test 201910.

### 6. Evidencia: series de 2019 y listas (agregado después de correr `l01_series.py`, 2-dic)

`resultados/l01_series.json`, sobre la historia cruda, sin la clase. El criterio del punto 1 se aplicó sin cambios.

**Salto de cierre** (r = cambio contra el mes anterior / vuelta al mes siguiente; * = salto según el criterio):

| Columna | Mediana de \|r\| fuera de cierre | 201903 | 201906 | 201909 | 201912 | Entra |
| --- | --- | --- | --- | --- | --- | --- |
| `Visa_mpagado` | 11,2 % | +172,7 % / −57,1 % * | +193,6 % / −55,1 % * | +167,0 % / −55,6 % * | +51,1 % * | **sí** (4 de 4) |
| `Visa_delinquency` | 50,3 % | +383,0 % / −85,5 % * | +401,8 % / −87,3 % * | +457,5 % / −85,3 % * | −23,7 % | **sí** (3 de 4) |
| `Master_mpagado` | 8,0 % | +26,6 % / −12,6 % * | +36,0 % / −11,3 % * | +29,0 % / −14,7 % * | +36,7 % * | **sí** (4 de 4) |
| `Master_delinquency` | 24,4 % | +5,4 % / −22,3 % | −10,9 % / −32,8 % | −23,1 % / −2,2 % | −18,6 % | no (0 de 4) |

**Cambio de definición en 201906** (mediana mensual 201901–201905 → 201906–201912; cociente):

| Columna | Media | No ceros entre observados | Entra |
| --- | --- | --- | --- |
| `cpagodeservicios` | 0,589 → 0,053 (11,1×) | 0,190 → 0,022 (8,5×) | **sí** |
| `mpagodeservicios` | 1.498,4 → 195,0 (7,7×) | 0,189 → 0,022 (8,5×) | **sí** |
| `cpagomiscuentas` | 1,729 → 2,261 (1,31×) | 0,372 → 0,464 (1,25×) | no |
| `mpagomiscuentas` | 6.673,3 → 9.864,8 (1,48×) | 0,372 → 0,464 (1,25×) | no |

**Listas:** cierre = `Visa_mpagado`, `Visa_delinquency`, `Master_mpagado`; definición = `cpagodeservicios`,
`mpagodeservicios` (cambio en 201906). Los dos patrones existen y se miden.

**Nota.** `pagomiscuentas` también tiene un escalón en 201906 (de ≈ 0,37 a ≈ 0,47 de no ceros, estable antes y después),
pero por debajo del factor 2 del criterio: queda afuera, como dice el punto 1, y no se ajusta el umbral con estas
series. Si se quiere medir, va en un cambio aparte.

## 30. Resultados de L01

Corrido el 2/3-dic-2026 en `dmeyf-vm-l01` (`n2-highmem-8`, 8 hilos), sobre el protocolo del § 29 (22:09–00:39 UTC).
Resumen: `resultados/l01_limpieza.json` (un bloque por paso); las series y las listas, `resultados/l01_series.json`
(§ 29, punto 6). Las cifras de esta sección y de las filas 3 y 4 de `docs/MEJORAS.md` las comprueba
`python scripts/verificar_l01.py`.

**Reutilización de `cf01`.** Las tres comprobaciones pasan en los dos pasos: `cf01` no se reentrenó. τ del binario de
`cf01`: 0,00858.

### Paso 1: cierre de trimestre (`cf01_lt` contra `cf01`)

Ensambles de 20 en el corte de cada catálogo (procedimiento de `cf01`):

| Catálogo | Estrategia | Corte | 201908 | 201909 | AUC BAJA+2 | Transferencia |
| --- | --- | --- | --- | --- | --- | --- |
| `cf01` | binario | 2,40 % | 199,02 M; 3.163 envíos | 245,22 M; 3.203 envíos | 0,9034 / 0,9039 | 0,0200 |
| `cf01` | multiclase | 2,575 % | 197,06 M; 3.394 envíos | 231,11 M; 3.436 envíos | 0,8965 / 0,8990 | 0,0734 |
| `cf01_lt` | binario | 2,675 % | 200,06 M (+1,04 M); 3.525 envíos | 239,55 M (−5,67 M); 3.569 envíos | 0,9012 / 0,9035 | 0,0250 |
| `cf01_lt` | multiclase | 2,125 % | 197,97 M (+0,91 M); 2.801 envíos | 230,01 M (−1,10 M); 2.836 envíos | 0,8971 / 0,9001 | 0,0579 |

| Regla (§ 29, punto 4) | 1. Ensamble mayor en los dos meses | 2. ≥ 15 de 20 semillas en cada mes | 3. Transferencia | Resultado |
| --- | --- | --- | --- | --- |
| binario (decide) | **no** (+1,04 M / −5,67 M) | **no** (11 y 10 de 20; media +4,18 M / +1,87 M) | sí (0,0250, tope 0,0286) | **no mejora** |
| multiclase (informado) | **no** (+0,91 M / −1,10 M) | **no** (12 y 10 de 20; media +1,02 M / +1,26 M) | sí (0,0579, tope 0,0823) | no mejoraría |

El tratamiento hace lo que dice: en 201909, el único cierre de desarrollo, las medias quedan en el nivel del mes
anterior.

| Columna | 201908 | 201909 como llegó | 201909 tratada |
| --- | --- | --- | --- |
| `Visa_mpagado` | 2.390,69 | 6.383,66 | 2.394,45 |
| `Visa_delinquency` | 0,0082 | 0,0458 | 0,0078 |
| `Master_mpagado` | 778,14 | 1.003,64 | 776,33 |

⇒ **El cierre de trimestre no se adopta.** Como no mejoró, el paso 2 se midió contra `cf01` (`cf01_ld`).

### Paso 2: cambio de definición (`cf01_ld` contra `cf01`)

| Catálogo | Estrategia | Corte | 201908 | 201909 | AUC BAJA+2 | Transferencia |
| --- | --- | --- | --- | --- | --- | --- |
| `cf01` | binario | 2,40 % | 199,02 M; 3.163 envíos | 245,22 M; 3.203 envíos | 0,9034 / 0,9039 | 0,0200 |
| `cf01` | multiclase | 2,575 % | 197,06 M; 3.394 envíos | 231,11 M; 3.436 envíos | 0,8965 / 0,8990 | 0,0734 |
| `cf01_ld` | binario | 2,575 % | 201,47 M (+2,45 M); 3.394 envíos | 243,21 M (−2,01 M); 3.436 envíos | 0,9019 / 0,9036 | 0,0249 |
| `cf01_ld` | multiclase | 2,425 % | 193,71 M (−3,35 M); 3.196 envíos | 225,61 M (−5,50 M); 3.236 envíos | 0,8969 / 0,8987 | 0,0142 |

| Regla (§ 29, punto 4) | 1. Ensamble mayor en los dos meses | 2. ≥ 15 de 20 semillas en cada mes | 3. Transferencia | Resultado |
| --- | --- | --- | --- | --- |
| binario (decide) | **no** (+2,45 M / −2,01 M) | **no** (13 y 7 de 20; media +1,24 M / −1,62 M) | sí (0,0249, tope 0,0286) | **no mejora** |
| multiclase (informado) | **no** (−3,35 M / −5,50 M) | **no** (6 y 8 de 20; media −5,17 M / −4,62 M) | sí (0,0142, tope 0,0823) | no mejoraría |

⇒ **El cambio de definición no se adopta.**

**Lectura.** Los dos patrones existen en nuestros datos (§ 29, punto 6) y los tratamientos los corrigen, pero el
modelo no gana con eso: los dos brazos ganan poco en 201908 y pierden en 201909, y ninguno tiene mayoría de semillas a
favor en ningún mes. Es el mismo dibujo que P01 (§ 28). Con el cierre, la media pareada por semilla es positiva en los
dos meses (+4,18 M y +1,87 M) con solo 11 y 10 semillas
a favor: unas pocas semillas ganan mucho, no un efecto parejo. Una lectura posible es que LightGBM ya absorbe esos
saltos (cortes por cuantiles, con lags y deltas que los muestran): el autoresearch los midió sobre otro modelo de base,
en un solo mes y con una sola corrida (± 4,6 M de ruido entre dos modelos, según la propuesta).

**Consecuencias.**
- No se adopta ningún patrón: `cf01` sigue de referencia, sin `limpieza`. `cf01_lt` y `cf01_ld` quedan en el bucket
  como evidencia (sha256 y cortes en su catálogo); `cf01_ltd` no se fabricó (el paso 1 no mejoró).
- Como P01 tampoco mejoró (§ 28), no hay nueva medición en orden: el paso 2 de `docs/MEJORAS.md` § Orden planeado
  termina sin cambios en el catálogo.
- `imputacion-de-faltantes` (paso 3) se mide sobre `cf01`, sin limpieza.
- El código queda (`features.sql_limpieza`, `limpieza` en el catálogo, la evidencia del salto en la corrida): un
  catálogo sin el campo no cambia, y sirve si otro cambio quiere declarar una limpieza.

## 31. I01 — relleno de faltantes (protocolo, escrito antes de entrenar)

Rama `agustina/imputacion-de-faltantes` (cambio de OpenSpec `imputacion-de-faltantes`). Relleno
`features.sql_rellena`, declarado en la raíz del catálogo (`relleno`); fábrica `entrenamiento/fabrica.py` con los
catálogos `cf01_i1` y `cf01_i2`; evaluación `experimentos/i01_relleno.py` (en dos pasos, como L01) con la regla de
`evaluacion/regla_mejora.py` (la de P01 y L01); resumen en `resultados/i01_relleno.json`. Este protocolo se commitea
antes de fabricar ningún brazo.

- **Pregunta:** ¿rellenar los faltantes comunes con el último valor del cliente (y, lo que quede, con la mediana de
  train) mejora al binario de `cf01` en 201908 y 201909? Antecedente en la propuesta: el grupo Missings (test 201910,
  que acá está bloqueado) vio +5,46 M (último valor) y +6,60 M (último valor + mediana) con train 201903–201906, en
  una corrida de configuración incompleta, y +1,28 M / +2,42 M, no significativos, con train 201903–201908.
- **Qué cambia respecto del vigente (`cf01`):** solo los valores faltantes de las variables originales, antes de lags
  y deltas, igual en la fábrica y en la corrida:
  - **I1, último valor** (`cf01_i1`): cada faltante toma el último valor observado del mismo cliente en un mes
    anterior, sin límite de antigüedad; si no hay, sigue faltante.
  - **I2, último valor + mediana** (`cf01_i2`): I1 y, lo que quede faltante, la mediana de la variable en 201903–201906
    (`quantile_disc(0,5)`: un valor que la variable tomó, del mismo tipo), calculada al derivar el catálogo y escrita
    en él. La corrida no la recalcula.
- **Qué no se rellena:**
  - las variables con más del 95 % de faltantes en 201903–201906 (`tmobile_app`, `cmobile_app_trx`,
    `Master_Finiciomora`, `Visa_Finiciomora`): ahí el faltante dice «no aplica». Quedan 148 rellenables;
  - las celdas que reemplazó el tratamiento de rotas (una variable en un mes en que está rota) o una limpieza del
    catálogo (`cf01` no tiene): las decide ese tratamiento, incluido el faltante del cambio de régimen. Tampoco sirven
    como valor conocido para un faltante posterior;
  - los lags y deltas: un cliente sin observación previa sigue con lags faltantes.
- **Qué es idéntico al vigente:** las 760 variables (mismos nombres y tipos); el tratamiento de rotas «último valor»
  (dos observaciones, sin cambios); sin limpieza (L01 no adoptó, § 30); el target versión 2; train 201903–201906
  **completo** (f = 1); hiperparámetros, 300 rondas, binado; las 20 + 20 semillas 20261124–20261143; el promedio de
  probabilidades. Las dos estrategias se reentrenan, porque cambian las variables. Hiperparámetros fijos: no se
  reoptimizan por brazo (`busqueda-de-hiperparametros` no se adoptó).
- **Meses:** desarrollo en 201908 y 201909. 201910 sigue bloqueado (por código). Nada de 2020.
- **Reutilización de `cf01`:** sin reentrenar, con las tres comprobaciones de M01 (§ 25).
- **Corte de cada brazo:** el procedimiento de `cf01` (`cf01_cortes.cortar`) sobre sus 20 semillas, por estrategia.
- **Regla de mejora** (la de P01, § 27, sobre el binario, la estrategia recomendada). Un brazo **mejora** a su
  referencia si su binario cumple las tres:
  1. ganancia del ensamble de 20 en su corte **mayor** que la de la referencia en su corte, en 201908 **y** en 201909
     (`cf01`: 199,02 M y 245,22 M);
  2. diferencia pareada por semilla (cada una en el corte de su catálogo) positiva en **al menos 15 de 20** semillas
     en **cada** mes (un empate cuenta como no positivo);
  3. peor caso de transferencia del corte ≤ el de la referencia + τ del binario de `cf01` (0,0086); contra `cf01`:
     **0,0200 + 0,0086 = 0,0286**.
- **Comparaciones declaradas** (para no elegir el mejor de tres por azar):
  - **Paso 1:** `cf01_i1` contra `cf01`. Si mejora, el ganador provisional es I1; si no, I0 (`cf01`).
  - **Paso 2:** `cf01_i2` contra el ganador del paso 1 (`cf01_i1` si ganó; si no, `cf01`). Si mejora, se adopta I2; si
    no, el ganador del paso 1. Con el tope de transferencia de esa referencia + 0,0086.
  - Ante un empate (ninguno mejora al otro), gana el más simple: I0 antes que I1, I1 antes que I2.
- **Se informa además**, sin entrar en la regla: el multiclase con las mismas medidas; AUC de BAJA+2; ganancias
  máximas suavizadas; la ganancia en el corte de la referencia; las celdas rellenadas por mes (201903–201906, 201908
  y 201909), con último valor y con mediana; la mediana de `entrenar_s` por objetivo; y el tiempo de la etapa
  `features` con relleno procesando 201912, extrapolado por filas a la historia de 202108 (techo de 600 s).
- **I3 (Ridge, `IterativeImputer` con `BayesianRidge`):** solo si el ganador del paso 2 no es `cf01`, contra ese
  ganador, con un protocolo propio que se agrega a esta sección antes de entrenarlo. Si el ganador es `cf01`, no se
  corre.
- **Adopción:** un relleno adoptado cambia la referencia de los experimentos siguientes; si entra a la versión de la
  clase lo decide el equipo, y entonces se repiten cortes, tiempo y ensayo 202001–202006 y se vuelve a congelar.

**Limitaciones conocidas de antemano:**
- En train el último valor solo puede mirar hasta 201901 y en producción mira años: la proporción de faltantes que
  encuentra valor crece con la historia. Se informan las celdas rellenadas por mes para verlo.
- Rellenar le quita al árbol la decisión de a qué lado mandar el faltante; si el faltante significaba «no tiene la
  tarjeta», se pierde. Por eso el control es el faltante nativo y las variables de faltante casi total quedan afuera.
- Hiperparámetros fijos: el relleno podría pedir otros (la misma limitación tuvo el grupo).
- Dos meses de desarrollo y el corte se elige con los mismos meses en que se mide; la transferencia es la medida fuera
  de muestra. 15 de 20 en cada mes es exigente: un efecto chico y real puede no pasar.

## 32. Resultados de I01

Corrido el 3-dic-2026 en `dmeyf-vm-i01` (`n2-highmem-8`, 8 hilos), sobre el protocolo del § 31 (17:57–20:26 UTC).
Resumen: `resultados/i01_relleno.json` (un bloque por paso, la decisión y el tiempo del cálculo de variables). Las
cifras de esta sección y de las filas 5 y 6 de `docs/MEJORAS.md` las comprueba `python scripts/verificar_i01.py`.

**Reutilización de `cf01`.** Las tres comprobaciones pasan en los dos pasos: `cf01` no se reentrenó. τ del binario de
`cf01`: 0,00858.

**Qué rellenó.** De las 148 variables rellenables, por mes (cada celda faltante de una variable de un cliente; las de
I2 son las mismas, y lo que I1 deja faltante I2 lo toma de la mediana):

| Mes | Celdas faltantes | Último valor (I1 e I2) | % | Mediana (I2) |
| --- | --- | --- | --- | --- |
| 201903 | 1.047.005 | 83.340 | 8,0 % | 963.665 |
| 201904 | 1.055.227 | 111.023 | 10,5 % | 944.204 |
| 201905 | 1.064.119 | 132.211 | 12,4 % | 931.908 |
| 201906 | 1.101.345 | 165.419 | 15,0 % | 935.926 |
| 201908 | 1.125.095 | 193.237 | 17,2 % | 931.858 |
| 201909 | 1.148.268 | 217.490 | 18,9 % | 930.778 |

El último valor alcanza a pocas celdas: la mayoría de los faltantes son de clientes que nunca tuvieron el dato (por
ejemplo, sin esa tarjeta), y crece con la historia (8,0 % en 201903, 18,9 % en 201909), como anticipaba la primera
limitación del § 31. I2, en cambio, reemplaza casi un millón de celdas por mes con la mediana.

### Paso 1: último valor (`cf01_i1` contra `cf01`)

Ensambles de 20 en el corte de cada catálogo (procedimiento de `cf01`):

| Catálogo | Estrategia | Corte | 201908 | 201909 | AUC BAJA+2 | Transferencia |
| --- | --- | --- | --- | --- | --- | --- |
| `cf01` | binario | 2,40 % | 199,02 M; 3.163 envíos | 245,22 M; 3.203 envíos | 0,9034 / 0,9039 | 0,0200 |
| `cf01` | multiclase | 2,575 % | 197,06 M; 3.394 envíos | 231,11 M; 3.436 envíos | 0,8965 / 0,8990 | 0,0734 |
| `cf01_i1` | binario | 2,875 % | 203,80 M (+4,79 M); 3.789 envíos | 239,91 M (−5,31 M); 3.836 envíos | 0,9040 / 0,9024 | 0,0071 |
| `cf01_i1` | multiclase | 2,925 % | 198,69 M (+1,62 M); 3.855 envíos | 225,97 M (−5,14 M); 3.903 envíos | 0,8982 / 0,9001 | 0,0015 |

| Regla (§ 31) | 1. Ensamble mayor en los dos meses | 2. ≥ 15 de 20 semillas en cada mes | 3. Transferencia | Resultado |
| --- | --- | --- | --- | --- |
| binario (decide) | **no** (+4,79 M / −5,31 M) | **no** (11 y 12 de 20; media +2,37 M / −0,03 M) | sí (0,0071, tope 0,0286) | **no mejora** |
| multiclase (informado) | **no** (+1,62 M / −5,14 M) | **no** (16 y 11 de 20; media +5,36 M / +1,29 M) | sí (0,0015, tope 0,0823) | no mejoraría |

⇒ **I1 no mejora.** El ganador del paso 1 es `cf01`, así que el paso 2 se midió contra `cf01`.

### Paso 2: último valor + mediana (`cf01_i2` contra `cf01`)

| Catálogo | Estrategia | Corte | 201908 | 201909 | AUC BAJA+2 | Transferencia |
| --- | --- | --- | --- | --- | --- | --- |
| `cf01` | binario | 2,40 % | 199,02 M; 3.163 envíos | 245,22 M; 3.203 envíos | 0,9034 / 0,9039 | 0,0200 |
| `cf01` | multiclase | 2,575 % | 197,06 M; 3.394 envíos | 231,11 M; 3.436 envíos | 0,8965 / 0,8990 | 0,0734 |
| `cf01_i2` | binario | 3,275 % | 202,51 M (+3,49 M); 4.316 envíos | 239,53 M (−5,69 M); 4.370 envíos | 0,9050 / 0,9042 | 0,0383 |
| `cf01_i2` | multiclase | 2,625 % | 197,45 M (+0,39 M); 3.460 envíos | 236,97 M (+5,86 M); 3.503 envíos | 0,8997 / 0,8989 | 0,0211 |

| Regla (§ 31) | 1. Ensamble mayor en los dos meses | 2. ≥ 15 de 20 semillas en cada mes | 3. Transferencia | Resultado |
| --- | --- | --- | --- | --- |
| binario (decide) | **no** (+3,49 M / −5,69 M) | **no** (15 y 12 de 20; media +7,89 M / +4,92 M) | **no** (0,0383, tope 0,0286) | **no mejora** |
| multiclase (informado) | sí (+0,39 M / +5,86 M) | sí (16 y 16 de 20; media +6,21 M / +8,83 M) | sí (0,0211, tope 0,0823) | mejoraría |

⇒ **I2 no mejora.** Queda `cf01`; I3 (Ridge) no se corre (§ 31: solo si el ganador no es `cf01`).

**Tiempo.** Entrenar: mediana por semilla de 49,8 s (binario) y 147,4 s (multiclase) con I1; 48,3 s y 142,6 s con I2
(`cf01`: ≈ 47 s y ≈ 140 s, `docs/fabrica.md`). Cálculo de variables de 201912 (historia 201901–201911, 1.563.565
filas, 139.555 clientes): 5,5 s sin relleno, 16,2 s con I1 y 16,1 s con I2; extrapolado a la historia de 202108,
14,7 s, 43,2 s y 43,0 s, lejos del techo de 600 s.

**Lectura.** El mismo dibujo que P01 (§ 28) y L01 (§ 30): los dos brazos ganan en 201908 (+4,79 M y +3,49 M) y pierden
en 201909 (−5,31 M y −5,69 M), y ninguno tiene 15 de 20 semillas a favor en los dos meses. I2 tiene la media pareada
positiva en los dos meses (+7,89 M y +4,92 M, con 15 y 12 semillas a favor), pero su corte sale mucho más alto
(3,275 % contra 2,40 %) y su transferencia (0,0383) pasa el tope (0,0286): el corte de I2 es menos estable. El
antecedente del grupo Missings (+5,46 M y +6,60 M con train 201903–201906) no se reproduce con nuestros meses; ellos
midieron en 201910 con 30 semillas sobre un solo mes, y su versión más parecida a la nuestra tenía la configuración
incompleta (propuesta, § Why).

**El multiclase de I2 pasaría la regla** (+0,39 M y +5,86 M; 16 y 16 de 20; transferencia 0,0211). Es informado, no
decide: la estrategia recomendada es el binario, y el multiclase de I2 sigue por debajo del binario de `cf01` en los
dos meses (197,45 M contra 199,02 M; 236,97 M contra 245,22 M). Queda como dato para `busqueda-de-hiperparametros` y
para la decisión aparte del rol del multiclase.

**Consecuencias.**
- No se adopta ningún relleno: `cf01` sigue de referencia, sin `relleno`. `cf01_i1` y `cf01_i2` quedan en el bucket
  como evidencia (sha256 y cortes en su catálogo). I3 no se corre.
- Nada que llevar a la versión de la clase ni que volver a medir en orden: el paso 3 de `docs/MEJORAS.md` § Orden
  planeado termina sin cambios en el catálogo.
- El código queda (`features.sql_rellena`, `relleno` en el catálogo, las celdas rellenadas en la calidad del mes): un
  catálogo sin el campo no cambia, y sirve si otro cambio (por ejemplo, con hiperparámetros buscados) quiere volver a
  medir un relleno.

## 33. P03 — BAJA+3 como positiva en el binario (protocolo, escrito antes de entrenar)

Rama `agustina/peso-de-baja3` (cambio de OpenSpec `peso-de-baja3`). Etiqueta `experimentos/tc03_target_b3.py`; fábrica
`entrenamiento/fabrica.py` con los catálogos `cf01_b3025` y `cf01_b305`; evaluación `experimentos/p03_peso_baja3.py`
con la regla de `evaluacion/regla_mejora.py`; resumen en `resultados/p03_peso_baja3.json`. Este protocolo se commitea
antes de fabricar ningún brazo. Es el paso 4 de `docs/MEJORAS.md` § Orden planeado; la referencia es `cf01` (P01, L01
e I01 no adoptaron nada: § 28, § 30 y § 32).

- **Pregunta:** ¿el binario que además aprende de los clientes que se van al tercer mes (BAJA+3), a un peso menor que
  1, gana más que el binario de `cf01` en 201908 y en 201909? Antecedente en la propuesta: el modelo F del grupo
  «targets» (BAJA+1 y BAJA+3 con pesos buscados por Optuna entre 0 y 1; 20 de 20 semillas en 201910 y 17 de 20 en
  201909, contra su propio baseline). En contra: autoresearch, −1,74 M en validación 201908 con BAJA+3 positiva (peso
  no informado, probablemente 1).
- **Definición de BAJA+3** (solo para entrenar): un cliente del mes t que es CONTINUA en el target versión 2 y está en
  t+1 y en t+2 y falta en t+3 (o sea, es BAJA+2 de t+1). El que falta en t+1, vuelve en t+2 y falta en t+3 sigue
  siendo CONTINUA. La clase ternaria no cambia: la evaluación, la ganancia y los cortes cuentan a esos clientes como
  CONTINUA (no BAJA+2), igual que para `cf01`.
- **Meses con BAJA+3: solo 201903–201905.** La etiqueta BAJA+3 de M necesita M+3, y el entrenamiento no mira más allá
  de lo que ya alcanza la clase de su último mes (201906 + 2 = 201908). La de 201906 necesitaría 201909 y, además,
  esos clientes (presentes en 201907 y 201908, ausentes en 201909) son los BAJA+1 de 201908, que cuentan como
  negativos en la ganancia de ese mes: el brazo aprendería a subirlos mirando el futuro de la validación. 201906 queda
  con la clase de siempre; las filas de train son las mismas, solo cambian las etiquetas de 201903–201905.
- **Qué cambia respecto del vigente (`cf01`):** solo el `Dataset` de entrenamiento del **binario**: las filas BAJA+3
  de 201903–201905 pasan a positivas con peso w3. CONTINUA, BAJA+1 y BAJA+2 pesan 1. El modelo entrena sobre
  `Dataset.subset(todas las filas)` del `Dataset` completo, con la etiqueta y el peso puestos después de `construct()`
  (§ 26 explica por qué el orden; la prueba de la fábrica lee la etiqueta y el peso del `Dataset` usado).
- **Qué es idéntico al vigente:** las 760 variables; el tratamiento «último valor»; sin limpieza ni relleno; el target
  versión 2; train 201903–201906 **completo** (f = 1); hiperparámetros (`min_data_in_leaf` 200 incluido), 300 rondas,
  binado (`max_bin` 255, `data_random_seed` 1); las 20 semillas 20261124–20261143 del binario; BAJA+1 a peso 1; el
  promedio de probabilidades. El multiclase no cambia: los brazos usan los mismos 20 modelos de `cf01`.
- **Meses:** desarrollo en 201908 y 201909. 201910 sigue bloqueado (por código). Nada de 2020.
- **Brazos:** BAJA+3 a **0,25** (`cf01_b3025`) y a **0,5** (`cf01_b305`), contra el binario de `cf01` (w3 = 0). Con
  peso 1 la evidencia es en contra (autoresearch) o floja (C2 del grupo, 12 de 20): los brazos quedan en la mitad baja
  del rango que buscó F.
- **Reutilización de `cf01`:** sin reentrenar, si pasan las tres comprobaciones de M01 (§ 25): filas, clases y
  clientes de 201908 y 201909; las predicciones reproducen envíos, ganancia y AUC de `resultados/cf01_cortes.json`;
  sha256 del manifiesto. Si alguna falla, se reentrena y queda escrito.
- **Corte de cada brazo:** el procedimiento de `cf01` (`experimentos/cf01_cortes.py`: minimax, τ del brazo, MVE,
  prueba con ρ = 0,33) sobre sus 20 semillas. La ganancia se mide en ese corte.
- **Regla de mejora** (la de P01, § 27, sin cambios; cada peso contra w3 = 0, por separado). Un peso **mejora** si
  cumple las tres:
  1. la ganancia del ensamble de 20 en su corte es **mayor** que la de `cf01` en su corte (199,02 M y 245,22 M) en
     201908 **y** en 201909;
  2. la diferencia pareada por semilla es positiva en **al menos 15 de 20** semillas en **cada** mes (un empate
     cuenta como no positivo);
  3. el peor caso de transferencia del corte es ≤ el de `cf01` + τ del binario: **0,0200 + 0,0086 = 0,0286**.
- **Elección entre dos pesos que mejoran** (fijada ahora): se adopta **0,25** (el cambio más chico) salvo que 0,5
  cumpla también la regla **contra 0,25** (0,25 en el lugar de `cf01`, con su corte, su transferencia + τ del binario
  de `cf01`); entonces, 0,5. Si mejora uno solo, ese. Si ninguno, queda w3 = 0 y se registra igual en
  `docs/MEJORAS.md`.
- **Se informa además**, sin entrar en la regla: filas BAJA+3 por mes de train y su proporción sobre las positivas;
  AUC de BAJA+2; las ganancias máximas suavizadas; la ganancia de cada brazo en el corte de `cf01` (2,40 %); el tiempo
  de entrenar por semilla (mediana de `entrenar_s`); y, como diagnóstico, cuántos de los enviados en 201908 por cada
  catálogo se irían al tercer mes (BAJA+2 de 201909 que estaban en 201908, que tiene clase), para ver si el brazo sube
  a esos clientes.
- **Significado del puntaje:** el binario del brazo deja de ser P(BAJA+1 ∪ BAJA+2); el catálogo lo describe como
  «puntaje del objetivo binario con BAJA+1 y BAJA+2 a peso 1 y BAJA+3 (se va al tercer mes; solo 201903–201905) a peso
  w3; ordena clientes». El corte por fracción de clientes no depende de la escala.

**Limitaciones conocidas de antemano:**
- F nunca se probó con BAJA+1 a peso 1: un «no mejora» acá no descarta la combinación de F (w1 y w3 buscados juntos),
  que queda para `busqueda-de-hiperparametros`.
- Los pesos que eligió Optuna para F no están publicados; 0,25 y 0,5 no son los de F.
- Hiperparámetros fijos; `min_data_in_leaf` cuenta filas, no pesos.
- El antecedente es del test 201910, que acá está bloqueado; F se definió después de ver ese test.
- Dos meses de desarrollo y el corte se elige con los mismos meses en que se mide; la transferencia es la medida fuera
  de muestra. 15 de 20 en cada mes es exigente: un efecto chico y real puede no pasar. Se informa la diferencia
  completa.

## 34. Resultados de P03

Corrido el 3-dic-2026 en `dmeyf-vm-p03` (`n2-highmem-8`, 8 hilos), sobre el protocolo del § 33 (22:26–23:10 UTC).
Resumen: `resultados/p03_peso_baja3.json`; las cifras de esta sección y de la fila 7 de `docs/MEJORAS.md` las comprueba
`python scripts/verificar_p03.py`.

**Etiqueta y reutilización de `cf01`.** La etiqueta BAJA+3 rehecha en la VM desde el crudo tiene el sha256 del
catálogo (`f14900f2…`, `resultados/tc03_target_b3.json`), y la fábrica la leyó con 573, 656 y 585 filas BAJA+3 en
201903, 201904 y 201905 (0,39, 0,49 y 0,47 por cada BAJA+1 o BAJA+2 del mes). Las tres comprobaciones de `cf01` pasan:
el binario de referencia no se reentrenó. τ del binario de `cf01`: 0,00858.

**Binario, ensamble de 20 en el corte de cada brazo** (procedimiento de `cf01`; en los tres el corte sale por MVE):

| Catálogo | BAJA+3 | Corte | 201908 | 201909 | AUC BAJA+2 | Transferencia | En el corte de `cf01` (2,40 %) | Máx. suavizada |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cf01` | 0 | 2,40 % | 199,02 M; 3.163 envíos | 245,22 M; 3.203 envíos | 0,9034 / 0,9039 | 0,0200 | 199,02 M / 245,22 M | 200,63 M / 243,62 M |
| `cf01_b3025` | 0,25 | 3,30 % | 201,60 M (+2,58 M); 4.349 envíos | 243,02 M (−2,20 M); 4.403 envíos | 0,9054 / 0,9044 | 0,0259 | 197,92 M / 233,12 M | 206,43 M / 245,26 M |
| `cf01_b305` | 0,5 | 2,775 % | 203,03 M (+4,01 M); 3.657 envíos | 243,57 M (−1,65 M); 3.703 envíos | 0,9061 / 0,9056 | 0,0202 | 197,92 M / 244,12 M | 207,93 M / 246,88 M |

**Regla de mejora del § 33** (cada peso contra w3 = 0):

| Peso | 1. Ensamble mayor en los dos meses | 2. ≥ 15 de 20 semillas en cada mes | 3. Transferencia ≤ 0,0286 | Resultado |
| --- | --- | --- | --- | --- |
| 0,25 | **no** (+2,58 M / −2,20 M) | **no** (19 y 12 de 20; media +11,05 M / +3,52 M) | sí (0,0259) | **no mejora** |
| 0,5 | **no** (+4,01 M / −1,65 M) | **no** (16 y 13 de 20; media +10,12 M / +7,26 M) | sí (0,0202) | **no mejora** |

⇒ **Ningún peso mejora: queda w3 = 0** (sin BAJA+3). Como ninguno mejora, no hubo comparación entre pesos.

**Los que se van al tercer mes en 201908** (diagnóstico: BAJA+2 de 201909 que estaban en 201908, que ahí cuentan como
CONTINUA; son 611): `cf01` envía 217 de ellos en sus 3.163 envíos; 0,25, 268 en 4.349; 0,5, 248 en 3.657. El brazo
sube a esos clientes: con 0,5, 31 más con 494 envíos más.

**Lectura.** Es el experimento que más cerca quedó de la regla, y por un margen chico sigue sin pasar. Los dos brazos
ganan en 201908 y pierden poco en 201909 (−2,20 M y −1,65 M, contra −6,21 M de P01 con 0,5 y −5,31 M de I01), la media
pareada por semilla es positiva en los dos meses (con 0,5, +10,12 M y +7,26 M), el AUC de BAJA+2 sube en los dos meses
y la ganancia máxima suavizada también. Pero en 201909 solo 12 y 13 de 20 semillas quedan a favor y el ensamble de 20
en su corte pierde: el corte de cada brazo (3,30 % y 2,775 %) se elige con los dos meses y en 201909 no llega al de
`cf01`. Con 0,25 el corte se corre a 3,30 % y en el corte de `cf01` pierde 12,10 M en 201909; con 0,5 el corte es más
estable (transferencia 0,0202, como `cf01`). Es lo que anticipaba el antecedente: el modelo F del grupo «targets» ganó
en 201910 en 20 de 20 semillas y «cayó» en 201909 (17 de 20); acá, en nuestro 201909, la caída alcanza para no pasar.

**Tiempo** (informado, no entra en la regla): mediana de entrenar el binario 48,3 s con 0,25 y 48,2 s con 0,5, como
`cf01` (≈ 47 s): BAJA+3 no cambia el costo. La inferencia es la misma.

**Consecuencias.**
- El catálogo de referencia sigue siendo `cf01`, sin BAJA+3. `cf01_b3025` y `cf01_b305` quedan en el bucket como
  evidencia (`catalogo/estrategias_cf01_b3*.json` con sus sha256 y cortes) y no se usan. Nada que llevar a la versión
  de la clase.
- Un «no mejora» acá no descarta la combinación del modelo F (w1 y w3 buscados juntos con Optuna, con sus
  hiperparámetros; § 33, limitaciones). La señal es la más consistente de los experimentos hasta ahora (media pareada
  y AUC a favor en los dos meses), así que vale como candidata para el espacio de búsqueda de
  `busqueda-de-hiperparametros`.
- El código queda (`tc03`, `baja3` en la fábrica y en el catálogo): un catálogo sin el campo no cambia.

## 35. R01 — regla de mejora con pliegues (protocolo, escrito antes de calcular)

Rama `agustina/regla-de-mejora-con-pliegues` (cambio de OpenSpec `regla-de-mejora-con-pliegues`). Código:
`evaluacion/pliegues.py` (pliegues, métrica, ruido nulo y regla), `experimentos/tc04_target_201907.py` (clase de
201907), `entrenamiento/fabrica.py` (`--meses`, `--objetivo`, `--semillas-extra`), `experimentos/r01_pliegues.py`
(evaluación; resumen en `resultados/r01_pliegues.json`), `scripts/r01_vm.sh`, `scripts/verificar_r01.py`. **Este
protocolo se commitea antes que el código que mide, y ningún número de la métrica nueva se calcula hasta que el código
esté revisado.** **Enmendado el 3-dic después de la revisión del código (PR #37) y antes de cualquier corrida:** el
pool del ruido nulo pasa a ser de 60 semillas que no usa ningún brazo, `cf01` con sus 20 semillas se puntúa como un
brazo (fila 0), se agrega la lectura pareada descriptiva, `cf01_ld` queda declarado no elegible y la etapa 1 se
reparte por pliegue (puntos 4 a 7). Reemplaza, para los experimentos que siguen, a la regla de los § 27, 29, 31 y 33
(`evaluacion/regla_mejora.py`), que queda como historia junto con sus resultados.

**Por qué se cambia la regla.** Las filas 1 a 7 de `docs/MEJORAS.md` (nueve brazos) se midieron en 201908 y 201909 y
ninguna se adoptó por mejora. Releído desde los `resultados/*.json`:

- En su corte, el binario de `cf01` acierta 260 BAJA+2 en 201908 y 303 en 201909 (1,1 M cada una): +5 M son menos de
  5 clientes.
- M01 con f = 0,25, pensado para no cambiar nada, dio +11,52 M y +6,08 M; todo lo demás quedó entre −11,55 M y
  +9,24 M.
- Todos los brazos se restan de los mismos dos números crudos de `cf01`, que en 201909 está 1,60 M arriba de su máximo
  suavizado y en 201908, 1,61 M abajo. Todos los brazos salvo M25 ganan en 201908 y pierden en 201909.
- «15 de 20 semillas» mide semillas sueltas, que en el corte del ensamble ganan en promedio 16,8 M y 20,1 M menos que
  el ensamble; la diferencia pareada por semilla tiene un desvío de 8 M a 14 M.
- Cada brazo elige su corte (2,325 % a 3,30 %) y la ganancia se lee en un punto de una curva dentada.

**1. Pliegues** (origen móvil; § 1: un mes de train t sirve para evaluar d solo si t + 2 ≤ d):

| Validación d | Train | Modelos |
| --- | --- | --- |
| 201906 | 201903–201904 | nuevos |
| 201907 | 201903–201905 | nuevos |
| 201908 | 201903–201906 | los de `cf01` y de cada brazo que ya están en el bucket |
| 201909 | 201903–201907 | nuevos |

El train es exactamente ese (`pliegues.comprobar_ventana`); 201910 y lo posterior siguen bloqueados. 201907 necesita
una clase que no existía: la genera `tc04_target_201907.py` con la regla versión 2 (presencia en 201908 y 201909), en
un archivo aparte; el target versionado no cambia.

**2. Fugas revisadas.** Variables del mes validado: se calculan con la historia cortada en d (máscara de rotas, «último
valor», limpieza, relleno y lags miran solo hacia atrás; hay una prueba que agrega meses posteriores y exige el mismo
resultado). Variables del train: la historia se corta en su último mes. Lo que el catálogo aprende del train se rehace
por pliegue: el relleno de I1 e I2 (variables y medianas) se aprende con los meses del pliegue, y BAJA+3 la llevan solo
los meses cuya etiqueta no pasa del último de train + 2. Los bins de LightGBM salen del train del pliegue. El
manifiesto de cada modelo dice con qué meses se entrenó y la evaluación lo comprueba antes de leer la clase.
**No se puede cerrar:** hiperparámetros, 300 rondas, umbrales de calidad, listas de L01 y el diseño de los nueve brazos
se decidieron mirando 2019 (y los brazos, mirando 201908 y 201909). Para esos brazos solo 201906 y 201907 son meses
nuevos.

**3. Métrica.** M_d(ensamble) = **promedio de la curva de ganancia G(k) sobre todos los envíos k entre ⌈0,020·n⌉ y
⌈0,035·n⌉** (del 2,0 % al 3,5 % de los n clientes del mes d, los dos extremos incluidos), con el ensamble = media de
probabilidades y el orden de `evaluacion/ganancia.py`. La misma banda para todos: ningún brazo elige corte. No se
suaviza: la banda (≈ 2.000 envíos) ya es un promedio más ancho que la ventana de 501. Se usan todos los envíos y no la
grilla de 0,025 % porque es su límite y no depende de ella. **Limitación:** la banda se fijó después de ver que los
cortes de todos los brazos cayeron entre 2,325 % y 3,30 %; un brazo con el óptimo fuera de la banda sale perjudicado.
El corte con el que se envía sigue siendo el del § 13–15: la banda es para medir.

**4. Ruido nulo y referencia.** El binario de `cf01` se entrena, sin cambiar nada más, con **60 semillas** por pliegue
que no usa ningún brazo: 20261144–20261203 (el «pool»). Los brazos, y `cf01` cuando se puntúa como un brazo, usan las
20 del catálogo, 20261124–20261143. **Por qué separadas** (enmienda de la revisión): todos los brazos comparten esas
20 semillas; si estuvieran dentro del pool, el ruido de cada brazo estaría correlacionado con una parte de la
referencia. Ninguna semilla del pool está en el bucket: se entrenan las 60 en los cuatro pliegues. Se hacen
**1.000 sorteos** (generador con semilla 20261203): se permutan las 60, las 20 primeras forman el ensamble A y las 20
siguientes el B, **los mismos en los cuatro pliegues**, y se calcula M_d de los dos. Entonces:

- σ_d = desvío de M_d(A) − M_d(B); σ_S = desvío de Σ_d [M_d(A) − M_d(B)];
- referencia R_d = media de M_d sobre los 2.000 ensambles de **20 semillas** sorteados.

La referencia es esa media y no un ensamble de 20 para que la suerte de un ensamble no se reste de todos los brazos;
tiene el mismo tamaño de ensamble que un brazo (20), así que no sesga. Si σ₁² es la varianza por semillas de un
ensamble de 20: σ_nulo² = 2·σ₁², la referencia tiene ≈ σ₁²/3 y, si el brazo tiene el ruido de la referencia y es
independiente del pool, el desvío de (brazo − referencia) es ≈ σ_nulo·√(2/3) ≈ 0,82·σ_nulo. **Esto mide solo el ruido
de las semillas de entrenamiento.** El ruido entre meses no se mide: de eso hablan los pliegues, uno por uno.

**5. Regla** (una sola, K = 2). Con Δ_d = M_d(brazo) − R_d y S = Σ_d Δ_d, un brazo **mejora** si

1. S > 2·σ_S, **y**
2. Δ_d ≥ −2·σ_d en los cuatro pliegues.

Se informan siempre, cumpla o no: Δ_d por pliegue, S y el intervalo S ± 2·σ_S (la condición 1 es «el intervalo no toca
el cero»), y la media y el desvío de los cuatro Δ_d como descripción. Cada brazo tiene exactamente 20 semillas.

- Por qué 2 sobre σ_nulo: como el desvío de S es ≈ 0,82·σ_S, son 2,45 desvíos. Sin efecto y solo con ruido de semillas,
  un brazo cumple la condición 1 el 0,7 % de las veces; los nueve brazos juntos, a lo sumo 6,4 % (cota de la unión:
  vale aunque los brazos no sean independientes). El margen cubre a un brazo con hasta 5/3 de la varianza de la
  referencia.
- Por qué el veto: ganar en un mes y perder en otro es lo que se vio con la regla anterior, y σ_nulo no lo mide.
- **Potencia** (solo ruido de semillas, sin el veto), para un efecto verdadero de δ por mes:
  P(mejora) = Φ((4·δ − 2·σ_S) / (σ_S·√(2/3))). **Para δ = +5 M y +10 M: 97 % y ≈ 100 % (§ 36, con el σ_S
  de la etapa 1, escrito antes de puntuar ningún brazo).**
- **Control nulo incorporado (fila 0):** `cf01` con sus 20 semillas del catálogo se fabrica en los tres pliegues
  nuevos y se puntúa igual que un brazo. No cambia nada respecto del pool salvo las semillas, así que su S debería
  quedar dentro de ±2·σ_S. Si queda afuera, se escribe y **no se adopta ningún brazo** hasta entender por qué.
- **Segunda lectura, descriptiva (no entra en la regla):** para cada brazo, M_d(brazo) − M_d(`cf01` con las mismas 20
  semillas), por pliegue y sumada. Por qué las dos: brazo − referencia del pool es la regla, y vale si el ruido del
  brazo es independiente del pool y de igual varianza. Brazo − `cf01` con las mismas semillas cancela la suerte
  compartida de esas semillas si la correlación entre el brazo y `cf01` es alta, pero si es baja vuelve a restar un
  único ensamble de referencia (el defecto de la regla anterior). No se sabe de antemano cuál es el caso; se muestran
  las dos y decide la primera. **Los nueve brazos siguen acoplados entre sí** por las 20 semillas que comparten: los
  nueve veredictos no son independientes.

**6. Brazos que se vuelven a puntuar, declarados antes de calcular.** Los nueve de las filas 1 a 7: `cf01_m25`,
`cf01_p05`, `cf01_p03`, `cf01_lt`, `cf01_ld`, `cf01_i1`, `cf01_i2`, `cf01_b3025` y `cf01_b305`. Todos, no solo el
prometedor, y sin filtro intermedio (filtrar con 201908 sería elegir con un mes ya mirado). Solo el binario. En
201908, los modelos del bucket (cada archivo se comprueba contra el sha256 del catálogo versionado antes de copiarlo);
en los otros tres pliegues se entrenan. BAJA+3: meses del catálogo recortados al horizonte (201903; 201903–201904;
201903–201905; 201903–201905: en el pliegue de 201909 cabría 201906, pero esa etiqueta no existe y no se agrega).
Quedan fuera `cf01_m50`, `cf01_m10` y `cf01_ltd` (no son filas del registro).

- **`cf01_ld` no es elegible para adopción en esta medición** (enmienda de la revisión). Su fecha de cambio de
  definición (201906) se detectó con datos del mes validado en el pliegue de 201906 y del mes anterior al validado en
  el de 201907, y en esos dos pliegues el brazo entrena con las dos columnas enteras en NULL mientras la referencia
  entrena con la definición vieja y se puntúa con la nueva. Se fabrica y se informa en los cuatro pliegues, con los de
  201906 y 201907 marcados como contaminados en el JSON y en `docs/MEJORAS.md` (lista declarada en
  `experimentos/r01_pliegues.py`, no un caso especial de la regla); pase o no la regla, no se adopta por esta lectura.
- **Qué se espera:** que pase, a lo sumo, BAJA+3 a 0,5 (con lecturas menos ruidosas de 201908 y 201909 es positivo en
  todo: máximos suavizados +7,30 M y +3,26 M, t pareada 4,7 y 3,2); posiblemente ninguno. BAJA+1 a 0,3 debería dar
  negativo.
- **Ningún brazo se adopta por la lectura de 201908 y 201909 sola**, ni la de antes ni la de esas dos filas de esta
  medición.
- Si pasa más de uno, vale «en orden, no en paralelo» (`docs/MEJORAS.md`): se adopta el de mayor S y los demás se
  vuelven a medir encima. Adoptar obliga a fabricar el catálogo completo, repetir cortes, tiempo y ensayo: es otro
  cambio.

**7. Etapas** (`scripts/r01_vm.sh`; `n2-highmem-8`; binario ≈ 47 s por semilla con cuatro meses de train, ≈ 24, 35 y
59 s con 2, 3 y 5 meses, inferido por filas). Cada catálogo tiene su carpeta por pliegue (`pliegues/<mes>/<catálogo>/`,
en la VM y en el bucket) y la evaluación comprueba el sha256 de cada modelo contra el manifiesto de esa carpeta.

1. **Referencia y ruido nulo:** 4 VMs en paralelo, una por pliegue (`referencia-pliegue <mes>`): las 60 semillas del
   pool y las 20 de `cf01` (en 201908 las 20 son las del bucket). ≈ 45, 60, 60 y 95 min. Después, en una de ellas,
   `nulo` (≈ 30 min): σ_d, σ_S, R_d, la potencia y la fila 0. Control: en 201908, la ganancia de las 20 semillas del
   catálogo en el corte de `cf01` tiene que ser la de `resultados/cf01_cortes.json`. Se escriben en el § 36 y se
   commitean.
2. **Los nueve brazos:** 4 VMs en paralelo, ≈ 2 h cada una, y ≈ 1 h de evaluación. El σ recalculado tiene que ser el de
   la etapa 1.

**Limitaciones conocidas de antemano:**
- Cuatro meses que comparten train y dos que ya se miraron: no son cuatro muestras independientes.
- Los pliegues de 201906 y 201907 entrenan con 2 y 3 meses; un cambio puede rendir distinto que con 4 o 5.
- La suma pesa más los meses con más BAJA+2 (es la ganancia en pesos).
- El ruido del brazo se supone igual al de la referencia; M25 sortea además las filas y puede tener más.
- Los brazos comparten sus 20 semillas entre sí y con `cf01`: si esas semillas tienen suerte en un pliegue, los nueve
  se mueven juntos. La fila 0 y la lectura pareada están para verlo.
- 60 semillas: el σ estimado tiene un error relativo de ≈ 9 %.
- Una diferencia que pase la regla sigue siendo de pocos clientes por mes: la regla dice que no es ruido de semillas,
  no que se repita en 2020.

## 36. Resultados de R01

### Etapa 1 — ruido nulo, referencia, fila 0 y potencia (4-dic; escrito antes de puntuar ningún brazo)

Cuatro `n2-highmem-8`, una por pliegue, y `nulo` en la de 201909. Respaldo: `resultados/r01_pliegues_etapa1.json`
(copia de lo que dejó la etapa 1; `resultados/r01_pliegues.json` fue el mismo archivo hasta que la etapa 2 lo reemplazó).
Tiempo de la fábrica por semilla del binario: ≈ 26, 38, 47 y 57 s con 2, 3, 4 y 5 meses de train (el § 35 había
inferido 24, 35, 47 y 59).

| Pliegue (validación) | Train | Clientes | BAJA+2 | Referencia R_d  | σ_d  | Fila 0: M_d de `cf01`  | Fila 0: Δ_d  | Δ_d / σ_d |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 201906 | 201903–201904 | 128.370 | 589 | 219,47 M | 3,48 M | 221,99 M | +2,52 M | +0,72 |
| 201907 | 201903–201905 | 129.853 | 656 | 282,33 M | 2,43 M | 280,91 M | −1,42 M | −0,59 |
| 201908 | 201903–201906 | 131.775 | 543 | 199,27 M | 3,11 M | 197,46 M | −1,82 M | −0,58 |
| 201909 | 201903–201907 | 133.419 | 615 | 237,54 M | 2,92 M | 238,33 M | +0,79 M | +0,27 |
| **Suma** | | | | | **σ_S = 5,72 M** | | **S = +0,07 M** | intervalo −11,38 M a +11,52 M |

- **Controles.** 80 modelos por pliegue en el bucket (60 del pool y 20 de `cf01`). En 201908 las 20 semillas del
  catálogo reproducen `resultados/cf01_cortes.json` (3.163 envíos, 199.017.500). Las semillas son las del protocolo.
- **Fila 0 (control nulo): dentro del ruido.** S = +0,07 M contra ±2·σ_S = ±11,45 M, y ningún pliegue pasa de 0,72 σ_d.
  El instrumento no ve una diferencia donde no la hay; la etapa 2 puede seguir.
- **Umbral.** Un brazo mejora si S > 11,45 M (suma de los cuatro pliegues, o sea ≈ +2,86 M por mes en promedio) y
  ningún pliegue cae más de 2·σ_d (−6,96, −4,86, −6,21 y −5,84 M).
- **Potencia** (solo ruido de semillas, sin el veto; desvío de S ≈ 0,816·σ_S = 4,67 M): efecto verdadero de +2,86 M
  por mes, 50 %; +3,84 M, 80 %; **+5 M, 97 %**; **+10 M, ≈ 100 %**. Con la regla anterior, +5 M pasaba ≈ 9 % de las
  veces.
- **Qué no dice.** σ es ruido de semillas, no de meses: los cuatro R_d van de 199 a 282 M, y un cambio que rinda
  distinto según el mes no queda cubierto por este σ (para eso está el veto y la lectura de los cuatro Δ_d). Con 60
  semillas, σ tiene un error relativo de ≈ 9 %. σ_S (5,72) es casi √(Σσ_d²) = 6,02: los pliegues son poco
  dependientes en el ruido de semillas, aunque comparten meses de train.

### Etapa 2 — los nueve brazos (4-dic)

Cuatro `n2-highmem-8` (`brazos`, los renglones de `scripts/r01_vm.sh`) y `evaluar` en una. Respaldo:
`resultados/r01_pliegues.json` (reemplaza al de la etapa 1, que queda en `r01_pliegues_etapa1.json`). Δ_d = M_d(brazo)
− R_d, con R_d y σ de la tabla de la etapa 1; umbral S > 2·σ_S = 11,45 M; veto si algún Δ_d < −2·σ_d.

| Brazo | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S | Intervalo S ± 2·σ_S | Peor Δ_d / σ_d (veta bajo −2) | Mejora | Elegible | Adoptable |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cf01_m25` | +10,64 M | +6,83 M | +10,32 M | +13,97 M | **+41,75 M** | +30,31 M a +53,20 M | +2,81 (201907): no veta | sí | sí | sí |
| `cf01_p05` | +8,71 M | +2,01 M | +2,88 M | +5,98 M | **+19,59 M** | +8,14 M a +31,04 M | +0,83 (201907): no veta | sí | sí | sí |
| `cf01_p03` | +6,55 M | +3,75 M | +0,95 M | +3,14 M | **+14,39 M** | +2,95 M a +25,84 M | +0,31 (201908): no veta | sí | sí | sí |
| `cf01_lt` | +0,95 M | −1,13 M | −0,92 M | +1,49 M | **+0,39 M** | −11,06 M a +11,84 M | −0,46 (201907): no veta | no | sí | no |
| `cf01_ld` | +4,25 M | −1,50 M | −0,77 M | +1,96 M | **+3,94 M** | −7,51 M a +15,39 M | −0,62 (201907): no veta | no | no (no elegible: 201906 y 201907 contaminados) | no |
| `cf01_i1` | +3,32 M | −2,29 M | −0,60 M | −0,79 M | **−0,36 M** | −11,81 M a +11,09 M | −0,94 (201907): no veta | no | sí | no |
| `cf01_i2` | +5,20 M | +7,75 M | −1,17 M | +0,30 M | **+12,07 M** | +0,62 M a +23,52 M | −0,38 (201908): no veta | sí | sí | sí |
| `cf01_b3025` | +3,32 M | −2,57 M | +0,07 M | +2,43 M | **+3,25 M** | −8,20 M a +14,70 M | −1,06 (201907): no veta | no | sí | no |
| `cf01_b305` | +9,03 M | +4,56 M | +2,37 M | +5,03 M | **+20,99 M** | +9,54 M a +32,44 M | +0,76 (201908): no veta | sí | sí | sí |

Segunda lectura, descriptiva (no entra en la regla): M_d(brazo) − M_d(`cf01` con las mismas 20 semillas).

| Brazo | 201906 | 201907 | 201908 | 201909 | Suma pareada | S de la regla |
| --- | --- | --- | --- | --- | --- | --- |
| `cf01_m25` | +8,12 M | +8,25 M | +12,13 M | +13,18 M | +41,69 M | +41,75 M |
| `cf01_p05` | +6,20 M | +3,43 M | +4,70 M | +5,20 M | +19,53 M | +19,59 M |
| `cf01_p03` | +4,03 M | +5,17 M | +2,77 M | +2,36 M | +14,33 M | +14,39 M |
| `cf01_lt` | −1,57 M | +0,29 M | +0,89 M | +0,70 M | +0,32 M | +0,39 M |
| `cf01_ld` | +1,73 M | −0,08 M | +1,05 M | +1,17 M | +3,87 M | +3,94 M |
| `cf01_i1` | +0,80 M | −0,86 M | +1,22 M | −1,57 M | −0,42 M | −0,36 M |
| `cf01_i2` | +2,68 M | +9,17 M | +0,64 M | −0,49 M | +12,00 M | +12,07 M |
| `cf01_b3025` | +0,80 M | −1,14 M | +1,88 M | +1,65 M | +3,18 M | +3,25 M |
| `cf01_b305` | +6,51 M | +5,98 M | +4,19 M | +4,24 M | +20,92 M | +20,99 M |

- **Controles** (`controles` en el JSON). Los modelos publicados de `cf01` y de los nueve brazos coinciden con el
  sha256 de su catálogo versionado (pliegue de 201908). En 201908 las 20 semillas de `cf01` reproducen
  `resultados/cf01_cortes.json` (3.163 envíos, 199.017.500). Las semillas son las del protocolo. El bloque `nulo`
  recalculado (R_d, σ_d y σ_S = 5,72 M) y la fila 0 son idénticos, cifra por cifra, a los de
  `r01_pliegues_etapa1.json`.
- **Por la regla mejoran cinco**, en orden de S: `cf01_m25` (+41,75 M), `cf01_b305` (+20,99 M), `cf01_p05`
  (+19,59 M), `cf01_p03` (+14,39 M) y `cf01_i2` (+12,07 M). Ningún pliegue veta a ningún brazo: el peor Δ_d de los
  nueve es −1,06 σ_d. `cf01_i2` pasa por 0,62 M (el extremo inferior de su intervalo).
- **No mejoran** `cf01_lt` (+0,39 M), `cf01_i1` (−0,36 M), `cf01_b3025` (+3,25 M) ni `cf01_ld` (+3,94 M). `cf01_ld`
  no era elegible pasara o no (§ 35, punto 6); además no pasa.
- **La suma pareada difiere de S en 0,07 M en los nueve brazos**: es la fila 0 (S de `cf01` = +0,07 M). Las dos
  lecturas coinciden en la suma porque las 20 semillas de `cf01` cayeron en la media del pool; por pliegue no (difieren
  en el Δ_d de la fila 0, de −1,82 a +2,52 M).
- **Contra lo esperado** (§ 35, punto 6): se esperaba que pasara a lo sumo BAJA+3 a 0,5 y que BAJA+1 a 0,3 diera
  negativo. BAJA+3 a 0,5 pasó; BAJA+1 a 0,3 dio positivo en los cuatro pliegues y pasó; M25, que se había leído como
  «no pierde» (§ 26: «la ganancia a favor no se cuenta como mejora del modelo»), es el brazo con mayor S y el único con
  los cuatro Δ_d por encima de +2·σ_d. Sin efecto y solo con ruido de semillas, la probabilidad de que pase alguno de
  los nueve es a lo sumo 6,4 % (§ 35); pasaron cinco.

### Lectura crítica y sensibilidad a la banda (descriptiva, posterior al resultado; no cambia la regla)

`experimentos/r01_sensibilidad.py` → `resultados/r01_sensibilidad.json`. **Se escribió y se corrió después de ver la
tabla de la etapa 2**, sobre los mismos modelos: no es una regla nueva ni reemplaza a la del § 35; ningún veredicto de
arriba cambia por lo que sigue.

**Por qué se miró.** Con la regla anterior `cf01_p05`, `cf01_p03`, `cf01_b305` y `cf01_i2` ganaban en 201908 y perdían
en 201909 (−6,21, −11,55, −1,65 y −5,69 M, `docs/MEJORAS.md` filas 2, 6 y 7); acá su Δ de 201909 es +5,98, +3,14,
+5,03 y +0,30 M. Entre una lectura y otra cambiaron **dos** cosas, no una:

- *La métrica:* antes, un punto de la curva en el corte de cada brazo, transferido desde 201908; ahora, el promedio de
  la banda, la misma para todos.
- *Los modelos de 201909:* antes 201909 se puntuaba con los modelos del catálogo (train 201903–201906); en el pliegue
  de 201909 se entrenan con 201903–201907. Solo en 201908 los modelos son los mismos.

La sensibilidad permite separar algo: leída en un punto, en el corte publicado de cada catálogo y con los modelos de
cada pliegue, la diferencia contra `cf01` reproduce en 201908 las de la regla anterior (+9,24, +1,73, +4,01 y +3,49 M)
y en 201909 da +5,88 M (`cf01_p05`), +4,95 M (`cf01_p03`), +7,15 M (`cf01_b305`) y −3,49 M (`cf01_i2`). O sea: para
los tres primeros el signo de 201909 ya cambia con los modelos del pliegue aunque se lea en un punto; no se puede
atribuir a la banda. Cuánto se debe al mes de train agregado y cuánto al ruido de un punto, esta medición no lo dice.
**`cf01_i2` no gana en 201909** con ninguna lectura: +0,30 M contra el pool, −0,49 M pareada, −3,49 M en su corte.

**Tabla.** Suma sobre los cuatro pliegues de la diferencia pareada (brazo − `cf01` con las mismas 20 semillas), con
seis bandas fijas; entre paréntesis, esa suma dividida por el σ_S de la banda (pool de 60 de `cf01`, 200 sorteos de dos
ensambles disjuntos de 20). Las dos últimas columnas usan el corte publicado de cada catálogo (el de `cf01` es
2,40 %): el promedio de ± 0,25 pp alrededor del corte y el punto del corte.

| Brazo | 2–3,5 % (protocolo) | 2–2,75 % | 2,75–3,5 % | 1,5–3 % | 2,25–3,25 % | 1,5–4 % | Bandas con S > 2·σ_S | Corte propio ± 0,25 pp | Corte propio, un punto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| σ_S de la banda (2·σ_S) | 5,42 M (10,83 M) | 6,44 M (12,87 M) | 6,68 M (13,36 M) | 5,30 M (10,61 M) | 5,78 M (11,55 M) | 4,87 M (9,75 M) | | sin σ | sin σ |
| `cf01_m25` | +41,69 M (7,70 σ_S) | +49,37 M (7,67 σ_S) | +34,01 M (5,09 σ_S) | +45,57 M (8,59 σ_S) | +42,19 M (7,30 σ_S) | +38,70 M (7,94 σ_S) | 6 de 6 | +47,43 M | +47,11 M |
| `cf01_p05` | +19,53 M (3,61 σ_S) | +21,36 M (3,32 σ_S) | +17,69 M (2,65 σ_S) | +18,84 M (3,55 σ_S) | +19,58 M (3,39 σ_S) | +16,69 M (3,42 σ_S) | 6 de 6 | +28,40 M | +36,11 M |
| `cf01_p03` | +14,33 M (2,65 σ_S) | +7,87 M (1,22 σ_S) | +20,79 M (3,11 σ_S) | +6,80 M (1,28 σ_S) | +16,75 M (2,90 σ_S) | +9,25 M (1,90 σ_S) | 3 de 6 | +25,60 M | +22,61 M |
| `cf01_lt` | +0,32 M (0,06 σ_S) | −0,85 M (−0,13 σ_S) | +1,50 M (0,22 σ_S) | −3,59 M (−0,68 σ_S) | +1,13 M (0,20 σ_S) | −2,67 M (−0,55 σ_S) | 0 de 6 | +13,20 M | +15,46 M |
| `cf01_ld` | +3,87 M (0,71 σ_S) | +3,77 M (0,59 σ_S) | +3,98 M (0,60 σ_S) | −1,05 M (−0,20 σ_S) | +4,01 M (0,69 σ_S) | −0,61 M (−0,13 σ_S) | 0 de 6 | +13,95 M | +16,61 M |
| `cf01_i1` | −0,42 M (−0,08 σ_S) | −5,02 M (−0,78 σ_S) | +4,16 M (0,62 σ_S) | −5,87 M (−1,11 σ_S) | −1,61 M (−0,28 σ_S) | −3,32 M (−0,68 σ_S) | 0 de 6 | +15,61 M | +22,93 M |
| `cf01_i2` | +12,00 M (2,22 σ_S) | +10,03 M (1,56 σ_S) | +13,99 M (2,09 σ_S) | +10,58 M (1,99 σ_S) | +14,70 M (2,54 σ_S) | +11,45 M (2,35 σ_S) | 4 de 6 | +29,24 M | +31,35 M |
| `cf01_b3025` | +3,18 M (0,59 σ_S) | −1,28 M (−0,20 σ_S) | +7,64 M (1,14 σ_S) | +3,15 M (0,59 σ_S) | +2,03 M (0,35 σ_S) | +6,06 M (1,24 σ_S) | 0 de 6 | +27,97 M | +25,55 M |
| `cf01_b305` | +20,92 M (3,86 σ_S) | +17,35 M (2,70 σ_S) | +24,50 M (3,67 σ_S) | +17,84 M (3,36 σ_S) | +21,39 M (3,70 σ_S) | +18,36 M (3,77 σ_S) | 6 de 6 | +36,51 M | +36,22 M |

Cómo leerla: no es la regla (es la lectura pareada, y el σ_S de la banda del protocolo sale 5,42 M con 200 sorteos
contra 5,72 M con los 1.000 de la regla). Dividir la suma pareada por σ_S es una escala, no una prueba: el desvío de
una diferencia pareada no se midió.

- **`cf01_m25`, `cf01_p05` y `cf01_b305` superan 2·σ_S en las seis bandas** (lo mínimo: 5,09, 2,65 y 2,70 σ_S): su
  resultado no depende de dónde se puso la banda.
- **`cf01_p03` depende de la banda:** de +6,80 M a +20,79 M. Pasa en 3 de 6 (la del protocolo, 2,75–3,5 % y
  2,25–3,25 %) y no en las que pesan la parte baja de la curva (2–2,75 %, 1,5–3 % y 1,5–4 %: 1,22, 1,28 y 1,90 σ_S).
- **`cf01_i2` está en el umbral en todas:** de +10,03 M a +14,70 M, entre 1,56 y 2,54 σ_S; pasa en 4 de 6. Su
  ganancia está en los pliegues con 2 y 3 meses de train, sobre todo en 201907 (Δ de la regla +5,20 y +7,75 M; en las
  seis bandas, 201907 aporta de +7,08 a +10,60 M) y es ≈ 0 en 201908 y 201909 (−1,17 y +0,30 M), que son los pliegues
  con el train más parecido al del catálogo. Es un resultado frágil.
- **Los cuatro que no pasan no pasan en ninguna banda:** sumas entre −5,87 M y +7,64 M, a lo sumo 1,24 σ_S en valor
  absoluto.
- **Las columnas de «corte propio» son positivas para los nueve brazos, incluidos los cuatro que no pasan**
  (de +13,20 M a +47,43 M en la banda y de +15,46 M a +47,11 M en el punto). Esa lectura está sesgada y **no se usa**:
  el corte de cada brazo se eligió con 201908, y ocho de los nueve cortan más arriba que `cf01` (2,575 % a 3,30 %
  contra 2,40 %), justo donde la curva de `cf01` sigue subiendo en 201906 y 201907 (punto siguiente). Se informa
  porque es la lectura de la regla anterior.

**Hallazgo: el corte de `cf01` (hipótesis, sin estimación de ruido).** Curva de ganancia del binario de `cf01` (20
semillas del catálogo, sin suavizar) en cada pliegue, en M, por fracción de clientes enviada (`curvas` en el JSON):

| % de clientes | 1,50 | 1,75 | 2,00 | 2,25 | 2,50 | 2,75 | 3,00 | 3,25 | 3,50 | 4,00 | Máximo (en % de clientes) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 201906 | 192,34 | 206,61 | 212,08 | 218,65 | 218,62 | 221,90 | 227,37 | 227,34 | 230,64 | 239,39 | 242,14 M (4,17 %) |
| 201907 | 259,93 | 270,79 | 276,15 | 278,25 | 278,11 | 284,60 | 285,56 | 281,02 | 280,91 | 290,54 | 294,39 M (4,17 %) |
| 201908 | 181,03 | 182,96 | 187,11 | 193,46 | 198,69 | 200,64 | 199,26 | 199,02 | 198,74 | 192,75 | 203,09 M (2,83 %) |
| 201909 | 218,84 | 222,89 | 231,30 | 236,44 | 240,46 | 237,88 | 239,72 | 240,43 | 238,97 | 240,43 | 242,72 M (4,09 %) |
| **Suma** | **852,14** | **883,25** | **906,65** | **926,80** | **935,88** | **945,01** | **951,91** | **947,82** | **949,27** | **963,11** | |

- El máximo de la curva cae en ≈ 4,1–4,2 % de los clientes en 201906, 201907 y 201909, y en 2,83 % solo en 201908, que
  es el mes con el que se eligió el corte (2,40 %, § 13–15). La suma de los cuatro pliegues sube de 935,88 M en 2,5 % a
  951,91 M en 3 % y 963,11 M en 4 %.
- **Límites de esa lectura, que son fuertes.** (1) En 201909 la curva es plana de 2,5 % a 4 % (240,46 y 240,43 M;
  máximo 242,72 M): el «máximo en 4,09 %» es el punto más alto de una meseta, y lo que le saca al valor de 2,5 % es
  menos que el σ_d de la banda en ese pliegue (2,92 M), siendo un punto más ruidoso que una banda. (2) Toda la suba
  de la suma entre 2,5 % y 4 % viene de 201906 y 201907 (+20,77 y +12,43 M), los pliegues con 2 y 3 meses de train;
  201908 baja 5,94 M. No se puede separar «el corte es bajo» de «un modelo con menos train
  conviene cortarlo más arriba», y el catálogo entrena con cuatro meses. (3) Son puntos de una curva dentada, de un
  solo ensamble por pliegue, sin σ. (4) La grilla llega a 4 %; no se sabe qué pasa más arriba.
- **No se decide nada con esto.** Es una hipótesis para una medición aparte y declarada de antemano del corte (elegirlo
  con unos pliegues y comprobarlo en otros, con su ruido). Hasta entonces el corte sigue siendo el del § 13–15.

**Qué no dice el resultado.**

- σ es solo ruido de semillas de entrenamiento; el ruido entre meses no está medido.
- Los cuatro pliegues comparten meses de train: no son cuatro muestras independientes. 201908 y 201909 ya se habían
  mirado al diseñar los brazos; los meses nuevos para ellos son 201906 y 201907, con 2 y 3 meses de train.
- Los tres brazos robustos se midieron de a uno contra `cf01` y comparten sus 20 semillas: sus ganancias pueden no
  sumarse (BAJA+1 a 0,5 y BAJA+3 a 0,5 cambian los pesos del mismo binario; M25 cambia las filas con las que entrena).
- `cf01_m25` sortea además las filas de CONTINUA (una muestra por semilla): el σ del pool no incluye ese ruido. El
  margen de la regla cubre hasta 5/3 de la varianza de la referencia (§ 35) y M25 queda a más de 5 σ_S en todas las
  bandas, pero el supuesto no se midió. El control de fidelidad de M01 (§ 26) sigue diciendo que con f = 0,25 un
  experimento puede dar otro signo que con f = 1.
- La sensibilidad es posterior al resultado: sirve para desconfiar de un brazo que pasa, no para rescatar a uno que no.
- Pasar la regla quiere decir «no es ruido de semillas en estos cuatro meses de 2019», no «se va a repetir en 2020».

**Recomendación de quien orquestó la medición, para el equipo (tarea 8.3; no es una decisión).**

- Candidatos a adopción: `cf01_m25`, `cf01_p05` y `cf01_b305` (pasan la regla y las seis bandas).
- No adoptar `cf01_p03` ni `cf01_i2` aunque pasen la regla declarada: `cf01_p03` es el mismo parámetro que `cf01_p05`
  con menor S y depende de la banda; `cf01_i2` pasa por 0,62 M, no gana en 201908 ni en 201909 y agrega ≈ 10,6 s por
  mes al cálculo de variables (`docs/MEJORAS.md`, fila 6). Es un criterio más exigente que la regla y posterior al
  resultado: por eso es una recomendación.
- Paso siguiente: **un** brazo combinado (M25 + BAJA+1 a 0,5 + BAJA+3 a 0,5; o las combinaciones de a pares, si se
  justifica el costo) medido contra `cf01` con esta misma regla, **declarado antes de fabricarlo**; y, aparte, la
  medición del corte. El § 35 (punto 6) decía para este caso «se adopta el de mayor S y los demás se vuelven a medir
  encima»: el de mayor S es `cf01_m25`, y el brazo combinado es la forma de medir los otros dos encima de él en una
  sola corrida; si se prefiere la letra del § 35, son dos brazos (`cf01_m25` con cada uno de los otros dos cambios).
- Adoptar cualquiera obliga a fabricar el catálogo completo y repetir cortes, tiempo y ensayo: otro cambio.

## 37. A01 — reajuste mensual contra estático (protocolo, escrito antes de calcular)

Cambio `reajuste-mensual` (4-dic). Copia del protocolo fijado en su `design.md`, escrita y commiteada antes del código
que mide (`experimentos/a01_reajuste.py`) y antes de calcular ninguna diferencia. Lo único que ya se conoce al
escribirlo es el ruido de R01 (§ 36: σ_d y la referencia de cada pliegue, fila 0 dentro del ruido).

Las constantes de R01 (§ 35) no se tocan. Notación: F_t es el conjunto de modelos del binario de `cf01` entrenados
con 201903…t (están en `pliegues/<t+2>/cf01/` del bucket: las 20 semillas del catálogo y las 60 del pool);
t ∈ {201904, 201905, 201906, 201907}. Los de F_201906 con las 20 del catálogo son los modelos publicados de `cf01`.

**Qué se compara.** Sin entrenar nada: se puntúan los modelos de los pliegues de `cf01` en meses posteriores al suyo.
Para un mes d, «reajuste» = F_{d−2} (el modelo de su pliegue) y «estático» = F_t con t < d−2 (un modelo que dejó de
reentrenarse en t). Todos cumplen t + 2 ≤ d. Hay seis pares:

| Mes d | Reajuste | Estático, 1 mes atrasado | 2 meses | 3 meses |
| --- | --- | --- | --- | --- |
| 201907 | F_201905 | **a:** F_201904 | | |
| 201908 | F_201906 | **c:** F_201905 | b: F_201904 | |
| 201909 | F_201907 | **f:** F_201906 (el `cf01` publicado) | e: F_201905 | d: F_201904 |

201906 no entra (no hay modelo más viejo que el de su pliegue). 201910 sigue bloqueado.

**Cuántas comparaciones independientes son: a lo sumo tres, y no del todo.** Son tres meses de validación y cuatro
conjuntos de modelos. Los seis pares comparten meses (b y c, y d, e y f, se restan del mismo reajuste) y modelos
(F_201905 es reajuste en a y estático en c). 201908 y 201909 ya se miraron muchas veces. No son seis muestras.

**Métrica.** La del § 35: M_d = promedio de la curva de ganancia entre el 2,0 % y el 3,5 % de los clientes de d.

**Tamaños.** El estático con 20 semillas (como el catálogo) y el reajuste con s₀ (decisión 3; fijado en la tarea 2.1,
antes de calcular ninguna ganancia). Se informan además s ∈ {3, 5, 7, 10, 15, 20}, declarados acá; si el tiempo medido
después obliga a otro s, la lectura principal pasa a ser esa fila y se anota (s lo decide el tiempo, nunca la ganancia).

**Estimación** (con las 60 semillas del pool, 1.000 sorteos, generador con semilla 20261204): en cada sorteo se
permutan las 60 y se arman ensambles de 20 y de s con semillas distintas. Para cada celda (t, d):
- E(t, d) = media de M_d sobre los ensambles de 20 de F_t; R_s(d) = media de M_d sobre los ensambles de s de F_{d−2};
- **D(t, d) = R_s(d) − E(t, d)**: lo que gana por mes el reajuste de s semillas contra el estático de 20;
- se descompone en D = V + C, con V(t, d) = E(d−2, d) − E(t, d) (efecto de la **ventana**, a igual tamaño 20) y
  C(d) = R_s(d) − E(d−2, d) (costo de usar s semillas; se espera ≤ 0).

**Ruido (solo el de las semillas).** σ₁²(n; t, d) = varianza de M_d de un ensamble de n de F_t, estimada como en el
§ 35: la mitad de la varianza de la diferencia entre dos ensambles disjuntos de n. La media sobre todos los ensambles
de n sacados de 60 semillas se comporta como un ensamble de 60: su varianza es ≈ σ₁²(n)·n/60 (la misma aproximación
con que el § 35 dice que la referencia tiene σ₁²/3). Entonces

    ee(D(t, d))² ≈ σ₁²(20; t, d)·20/60 + σ₁²(s; d−2, d)·s/60

y para una suma de pares, lo mismo con las varianzas de las sumas por sorteo (los mismos ensambles en todos los
meses, para que la correlación entre meses quede adentro). A mano: si la varianza cae como 1/n, las dos partes valen
σ₁²(20)/3 y **ee(D) ≈ σ_d/√3 ≈ 0,58·σ_d**, con σ_d el del pliegue en R01. No se resta la covarianza entre el estático
y el reajuste (comparten números de semilla): si es positiva, el error está sobrestimado, que es el lado prudente.

**Lectura principal, una sola: S = D(a) + D(c) + D(f)**, los tres pares de un mes de atraso. Por qué estos: cada mes y
cada conjunto de modelos entra una vez de cada lado; es la dosis más chica (en la clase el atraso es de 13 a 15
meses), así que es la lectura prudente; y el estático más flojo (F_201904, dos meses de train) pesa una sola vez. La
serie con el estático congelado en 201904 (a, b, d) ganaría casi seguro solo por tener más datos, y no se usa para
decidir. El par f es además el único con la forma de producción (estático de cuatro meses, el publicado, contra
reajuste de cinco).

**Regla (K = 2, como el § 35).** Siempre se informa cada D, V, C y S como estimación ± 2·ee.
- **Entra como alternativa** si (i) el tiempo es viable (s₀ ≥ 5 y el mes más largo medido en la VM termina antes de
  900 s) y (ii) V_S = V(a) + V(c) + V(f) > −2·ee(V_S): reentrenar con un mes más, a igual tamaño, no está demostrado
  dañino. No se le pide ganar: como alternativa no cambia la salida, y a un mes de atraso el costo de las pocas
  semillas puede tapar un efecto que en la clase sería mayor. Si (ii) falla, hay un error o la idea no sirve: no entra.
- **Tiene evidencia para recomendada** (se anota; no promueve nada en este cambio) si S > 2·ee(S), D(f) > 0 y ninguno
  de los seis pares tiene D < −2·ee(D).
- Descriptivo, sin regla: los seis pares ordenados por atraso (¿crece D con el atraso?), V y C por separado, y la
  réplica con las 20 semillas del catálogo (estático = las 20; reajuste = las primeras s₀, que es lo que haría la
  corrida).

**Efecto detectable (se calcula antes de calcular ningún D).** Con efecto verdadero medio δ por mes, S vale 3·δ:

    P(S > 2·ee(S)) = Φ(3·δ/ee(S) − 2)   →   δ₅₀ = 0,67·ee(S),   δ₈₀ = 0,95·ee(S),   δ₉₀ = 1,09·ee(S)

A mano, ee(S) ≈ √(Σ_d σ_d²/3) si los tres meses fueran independientes (≈ σ si los σ_d son parecidos; δ₈₀ ≈ 0,95·σ) y
hasta Σ_d σ_d/√3 si estuvieran del todo correlacionados (δ₈₀ ≈ 1,64·σ). Para el par f solo: δ₈₀ = 2,84·ee(D(f)) ≈
1,64·σ_201909. Sin efecto, la regla da positivo ≈ 2,3 % de las veces (menos, si el error está sobrestimado). El script
tiene un modo `--solo-ruido` que calcula σ₁, ee y δ₈₀ sin calcular ninguna media; ese número se escribe y se commitea
primero. **Efecto plausible: 5 M por mes** (el de referencia de R01; 5,8 M es lo que dijo medir Features Históricos).
Si δ₈₀ > 5 M, la medición no tiene potencia: se escribe antes de ver los D, se informa todo como descriptivo y no se
declara «evidencia para recomendada»; agrandar el pool es una decisión que se toma en ese momento, no después.

**Qué se espera, dicho antes:** V > 0 y creciente con el atraso; C < 0; S chico, posiblemente dentro del ruido.

**Controles.** Las celdas de la diagonal (F_{d−2} en d) tienen que reproducir la referencia R_d de
`r01_pliegues.json`; cada modelo se comprueba contra el sha256 del manifiesto de su carpeta; el candado exige que el
train del manifiesto sea 201903…t con t + 2 ≤ d y d ∈ {201907, 201908, 201909}, antes de leer la clase.

**Salvedades que acompañan a cada número.**
- El ± es solo ruido de semillas. El ruido entre meses no se mide, y son tres meses que comparten modelos.
- 201908 y 201909 ya se miraron; solo 201907 es nuevo.
- Atraso de 1 a 3 meses contra 13 a 15 en la clase: 2019 no puede medir lo que más importa. Que D crezca con el
  atraso en 2019 es un indicio, no una medición de 2020.
- «Más datos» y «datos más nuevos» van juntos (ventanas de 2 a 5 meses); en producción la ventana es siempre de
  cinco. Solo el par f tiene esa forma, y es un mes.
- La suma pesa más los meses con más BAJA+2, y +5 M son menos de cinco clientes por mes.

**Precisiones fijadas antes del código** (lo que el texto de arriba no decía con el detalle que el código necesita):

- **Cómo se arman los ensambles en cada sorteo.** Se permutan las 60 posiciones del pool (la misma permutación para
  todas las celdas del sorteo). Estático y diagonal de tamaño 20: posiciones 1–20 y 21–40 (dos ensambles disjuntos).
  Reajuste de tamaño s: posiciones 41…40+s y 21…20+s (disjuntos entre sí; el primero no comparte semillas con el
  primer ensamble de 20). E y R_s son la media sobre los dos ensambles y los 1.000 sorteos; σ₁² es la mitad de la
  varianza de la diferencia entre los dos.
- **Suma de pares.** ee(S)² = var(Σ diferencias de 20 de las celdas estáticas de los pares)/2 · 20/60 + var(Σ
  diferencias de s de las celdas de reajuste de los pares)/2 · s/60, con las sumas hechas sorteo por sorteo. Para V_S,
  lo mismo con tamaño 20 de los dos lados.
- **Control de la diagonal.** Con el sorteo de R01 (semilla 20261203, `pliegues.ruido_nulo`) las celdas (201905,
  201907), (201906, 201908) y (201907, 201909) tienen que dar la referencia y el σ_d de
  `resultados/r01_pliegues_etapa1.json`, sin tolerancia más que el redondeo de punto flotante (1e-9 relativo). Además,
  con el sorteo de A01 (semilla 20261204) E de la diagonal tiene que quedar a menos de ee de esa referencia.
- **Candado de un par** (`pliegues.comprobar_par`): el manifiesto de la carpeta tiene que decir un train 201903…t, con
  t el último mes de un pliegue (201904 a 201907), t + 2 ≤ d y d ∈ {201907, 201908, 201909}. Se comprueba antes de
  leer la clase de d. La clase de 201907 sale de su archivo aparte (`RUTAS.target_2019_jul`, `tc04_target_201907`),
  como en R01. Ningún mes posterior a 201909 se lee.
- **Cantidad de semillas del reajuste, s₀ = 7** (fijada por el tiempo, sin ninguna ganancia): la fábrica tardó ≈ 26,
  38, 47 y 57 s por semilla del binario con 2, 3, 4 y 5 meses de train (§ 36), y s₀ = min(20, ⌊(0,75·(plazo − T_antes)
  − f) / t₅⌋) = ⌊(0,75·(680 − 45) − 60) / 57⌋ = ⌊7,30⌋ = 7. T_antes (45 s), f (60 s, lo fijo: leer cinco meses y armar
  el Dataset) y el plazo (680 s) son todavía estimaciones: el valor queda **provisorio** hasta
  `scripts/control_de_tiempo.py --catalogo cf01_rj` en la VM. 7 está en la grilla declarada. Viabilidad: s₀ ≥ 5 se
  cumple mientras f ≤ 191 s.
- **Anticipo a mano del ruido** (con los σ_d de R01, sin calcular nada nuevo; lo confirma `--solo-ruido`): ee(D) ≈
  0,58·σ_d, o sea ≈ 1,4, 1,8 y 1,7 M para 201907, 201908 y 201909; ee(S) entre √(Σ σ_d²/3) = 2,8 M (meses
  independientes) y Σ σ_d/√3 = 4,9 M (del todo correlacionados), y δ₈₀ = 0,95·ee(S) entre 2,7 y 4,6 M por mes. Es
  una cuenta que supone varianza ∝ 1/n y los σ de la diagonal para todas las celdas; si `--solo-ruido` da δ₈₀ > 5 M,
  vale lo escrito arriba (resultado descriptivo, sin «evidencia para recomendada»).
- **Etapas** (`scripts/a01_vm.sh`, una `n2-highmem-8`): `ruido` (baja los cuatro pliegues de `cf01`, puntúa las nueve
  celdas y guarda los puntajes; escribe solo ee y δ) y, después de escribir y commitear esos números acá, `medir`.

### Ruido de A01 (4-dic; `--solo-ruido`, escrito antes de calcular ninguna diferencia)

Una `n2-highmem-8` (`a01_vm.sh ruido`, 1.362 s el cálculo). Respaldo: `resultados/a01_reajuste_ruido.json`, que no
tiene ninguna media ni diferencia, y `resultados/a01_tiempos_fabrica.json`.

- **ee(S) = 3,27 M** con s₀ = 7 (S = D(a) + D(c) + D(f)). ee de cada par: a 1,99; b 1,89; c 1,55; d 1,76; e 1,41 y
  f 1,32 M. ee(V_S) = 3,30 M.
- **Efecto detectable por mes:** δ₅₀ = 2,18 M, δ₈₀ = 3,10 M y δ₉₀ = 3,58 M. Como δ₈₀ ≤ 5 M, la medición **tiene
  potencia** para el efecto plausible declarado y el veredicto «evidencia para recomendada» se informa (no queda solo
  como descripción). Cayó dentro del anticipo a mano (2,7 a 4,6 M).
- **Casi no depende de s:** ee(S) va de 3,19 M (s = 3) a 3,33 M (s = 20). Es lo esperable: ee es el error de la
  **media** de D sobre todos los ensambles posibles del pool, no la dispersión de un reajuste solo con sus s
  semillas. Un mes de producción con 7 semillas se mueve más que esto alrededor de esa media (σ₁ de un ensamble de 7).
- **Tiempo de la fábrica** (manifiestos de los pliegues, mediana por semilla del binario): 25,5; 38,1; 46,9 y 57,3 s
  con 2, 3, 4 y 5 meses de train; la carga, 13,2; 19,2; 24,6 y 32,2 s.

### Resultados de A01 (4-dic; `a01_vm.sh medir`, después de commitear el ruido)

La misma `n2-highmem-8`, con los puntajes que guardó `ruido` (1.073 s). Respaldo:
`resultados/a01_reajuste.json`; `python scripts/verificar_a01.py` comprueba las cifras de esta sección. Todos los ±
son 2·ee y **solo ruido de semillas**.

**Controles.** La diagonal reproduce R01: con el sorteo de R01, la referencia y el σ_d de 201907, 201908 y 201909
son los de `r01_pliegues_etapa1.json` (282,33 M, 199,27 M y 237,54 M; σ_d 2,43 M, 3,11 M y 2,92 M), y con el sorteo
de A01 la media de la diagonal queda a menos de un ee (282,30 M, 199,27 M y 237,53 M). Cada modelo
tenía el sha256 de su manifiesto y las semillas son las del protocolo. Meses: 129.853, 131.775 y 133.419
clientes, con 656, 543 y 615 BAJA+2.

**Lectura principal, con s₀ = 7: S = D(a) + D(c) + D(f) = −2,01 M ± 6,54 M.** El intervalo contiene el cero: 2019 **no da
evidencia de que el reajuste de 7 semillas le gane a un estático de 20 atrasado un mes.** El efecto de la ventana a
igual tamaño, V_S = +4,58 M ± 6,59 M, tampoco se distingue de cero.

| Par | Mes d | Reajuste | Estático | Meses de atraso | D = R₇ − E (reajuste de 7 contra estático de 20) | V (ventana, 20 contra 20) | E del estático |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **a** | 201907 | F_201905 | F_201904 | 1 | −3,78 M ± 3,97 M | −2,16 M ± 3,97 M | 284,46 M |
| b | 201908 | F_201906 | F_201904 | 2 | +4,82 M ± 3,79 M | +7,47 M ± 3,90 M | 191,80 M |
| **c** | 201908 | F_201906 | F_201905 | 1 | +4,46 M ± 3,09 M | +7,11 M ± 3,22 M | 192,16 M |
| d | 201909 | F_201907 | F_201904 | 3 | +0,64 M ± 3,52 M | +2,95 M ± 3,71 M | 234,58 M |
| e | 201909 | F_201907 | F_201905 | 2 | +4,69 M ± 2,82 M | +7,00 M ± 3,05 M | 230,53 M |
| **f** | 201909 | F_201907 | F_201906 | 1 | −2,69 M ± 2,65 M | −0,38 M ± 2,89 M | 237,91 M |

Media del modelo del pliegue en su mes (la diagonal): E = 282,30 M, 199,27 M y 237,53 M con 20 semillas;
R₇ = 280,67 M, 196,62 M y 235,22 M con 7.

- **Los pares no dicen lo mismo, y la suma los cancela.** Tres pares superan +2·ee a favor del reajuste: c (un mes
  de atraso, 201908), b (dos meses, 201908) y e (dos meses, 201909). Dos son negativos: a (201907, dentro de su
  ± 2·ee) y f (201909, apenas fuera). El resultado depende del mes y del modelo con que se compara: 201908 favorece
  al reajuste contra cualquier estático; 201907 y el par de producción de 201909, no.
- **El par f, el único con la forma de producción** (el `cf01` publicado, F_201906, contra el reajuste de cinco
  meses, en 201909): D = −2,69 M ± 2,65 M. Queda apenas por debajo de −2·ee: es el par que la regla marca como
  «pierde». Su efecto de ventana es V = −0,38 M ± 2,89 M (nada), y lo que lo lleva abajo es el costo de las 7 semillas.
- **Descomposición.** D = V + C. El costo de usar 7 semillas en vez de 20, C = R₇ − E de la diagonal:
  −1,63 M ± 2,78 M (201907), −2,65 M ± 3,33 M (201908) y −2,31 M ± 3,12 M (201909). Negativo en los tres
  meses, como se esperaba, aunque cada uno por separado está dentro de su ± 2·ee; lo que lo sostiene es que crece
  ordenado con el tamaño (tabla de abajo).
- **La ventana no muestra una tendencia con el atraso.** V es +7,47 M y +7,11 M en 201908 (pares b y c), pero
  −2,16 M en 201907 (a) y, en 201909, −0,38 M con un mes de atraso (f), +7,00 M con dos (e) y +2,95 M con tres (d):
  no es monótono, porque en 201909 el modelo más viejo rinde más que el siguiente (E de F_201904 = 234,58 M
  contra 230,53 M de F_201905). Lo que se ve es más idiosincrasia de cada mes y de cada modelo que una ganancia
  por datos más frescos.

**Según la cantidad de semillas** (S y el costo C por mes; V_S no depende de s):

| s | S ± 2·ee | C 201907 | C 201908 | C 201909 | ¿Entra como alternativa? (sin el tiempo) | ¿Evidencia para recomendada? |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | −12,07 M ± 6,39 M | −4,60 M | −6,24 M | −5,81 M | no (menos de 5 semillas) | no |
| 5 | −5,37 M ± 6,44 M | −2,57 M | −3,91 M | −3,47 M | sí | no |
| 7 (s₀) | −2,01 M ± 6,54 M | −1,63 M | −2,65 M | −2,31 M | sí | no |
| 10 | +0,82 M ± 6,59 M | −0,86 M | −1,59 M | −1,30 M | sí | no |
| 15 | +3,20 M ± 6,62 M | −0,29 M | −0,62 M | −0,46 M | sí | no |
| 20 | +4,48 M ± 6,66 M | +0,02 M | −0,08 M | −0,04 M | sí | no |

S pasa de negativo a positivo entre 7 y 10 semillas y con ningún tamaño de la grilla se distingue de cero (ni con 20:
ahí S es prácticamente V_S). Con la receta de `cf01` a ≈ 57 s por semilla con cinco meses, el presupuesto provisorio
del mes da 7 semillas (`docs/tiempos.md`): las que harían falta para no perder por el costo de semillas no entran.

**Réplica con las semillas del catálogo** (descriptiva, una sola realización, sin error propio: lo que haría la
corrida, las primeras 7 del catálogo contra las 20): D = −8,70 M (a), +7,79 M (b), +3,74 M (c), −1,33 M (d), +4,78 M (e) y
−2,43 M (f); suma de a, c y f = −7,40 M. Mismo signo que la lectura principal en cinco de los seis pares (cambia
d); más negativa en a, como cabe en una sola tirada de 7 semillas.

**Veredictos, con la regla escrita antes:**

- **Entra como alternativa: sí** en lo que A01 puede decir (s₀ = 7 ≥ 5 y V_S > −2·ee(V_S): reentrenar con un mes
  más, a igual tamaño, no está demostrado dañino). **Falta la condición de tiempo**: el mes más largo medido en la VM
  por debajo de 900 s (tarea 8.2).
- **Evidencia para recomendada: no.** La medición tenía potencia (δ₈₀ = 3,10 M ≤ 5 M), y no se cumple ninguna de
  las tres condiciones: S no supera 2·ee, D(f) es negativo y el par f pierde más de 2·ee.

**Qué se esperaba (escrito en el protocolo) y qué salió.**

| Se esperaba | Salió |
| --- | --- |
| V > 0 | No se sostiene: V_S es positivo pero no se distingue de cero, y dos de los seis pares (a y f) dan V negativo. |
| V creciente con el atraso | No: en 201909, −0,38 M, +7,00 M y +2,95 M con 1, 2 y 3 meses. |
| C < 0 | Sí en los tres meses, y más negativo con menos semillas. |
| S chico, posiblemente dentro del ruido | Sí: −2,01 M ± 6,54 M. |

**Qué no dice esta medición.**

- El atraso acá es de 1 a 3 meses; en la clase es de 13 a 15. 2019 no puede medir lo que más importa, y acá ni
  siquiera aparece el indicio de que D crezca con el atraso.
- «Más datos» y «datos más nuevos» van juntos (ventanas de 2 a 5 meses). Solo el par f tiene la forma de producción,
  y es un mes.
- El ± es ruido de semillas. El ruido entre meses no está medido, son tres meses que comparten modelos, y 201908 y
  201909 ya se habían mirado.
- La potencia vale para el efecto declarado de antemano: un efecto de 5 M por mes muy probablemente se habría visto;
  uno más chico (por debajo de δ₅₀ = 2,18 M) puede existir sin que esta medición lo vea.

**Consecuencia para el cambio `reajuste-mensual`: el alcance no cambia** (solo alternativa; la salida es la de la
recomendada estática). Dicho sin vueltas: **2019 no da evidencia de ganancia para el reajuste tal como está
especificado** (binario de `cf01`, 7 semillas, ventana de hasta cinco meses). Su valor es exploratorio, como seguro
frente a un envejecimiento del modelo que 2019 no deja medir. Si `cf01_rj` va a la clase lo decide el equipo
(tarea 8.4), con el tiempo medido; el ensayo 202001–202006 es seguimiento y no cambia esta lectura.

**Hipótesis para después, no medida acá.** El costo C viene de las pocas semillas, y las pocas semillas vienen del
tiempo por semilla. Con muestreo de CONTINUA al 25 % (`cf01_m25`) la fábrica entrena ≈ 3× más rápido (§ 26), y en la
etapa 2 de R01 (§ 36) ese brazo pasó la regla de pliegues con S = +41,75 M (intervalo +30,31 M a +53,20 M), con cada
uno de los cuatro pliegues por encima de 2·σ_d, y siguió por encima de 2·σ_S en las seis bandas de la lectura de
sensibilidad (que es posterior al resultado y descriptiva). Si el equipo adopta esa receta, un reajuste con ella
podría pagar ≈ 20 semillas en el mismo tiempo y quitar C. **Nada de eso está medido para el reajuste**: lo que el
§ 36 midió es `cf01_m25` como modelo estático en su propio pliegue, no reentrenado ni puntuado en meses posteriores;
el muestreo agrega un ruido propio (una muestra por semilla) que el σ del pool no incluye; y sus pliegues tienen 20
semillas, no 80. Sería **otra medición, declarada antes**, y otro cambio: no es parte de este.

**Condición de tiempo del veredicto «alternativa» (4-dic, después de la medición de arriba; tareas 8.1 a 8.3).**
Cumplida en lo medido: con `cf01_rj` (7 semillas, plazo de 680 s) el mes más largo del ensayo 202001–202006 en una
`n2-highmem-8` tardó 609,5 s (límite 900 s), el reajuste estuvo disponible los seis meses y las seis salidas son
idénticas byte a byte a las de `cf01`; el reajuste de 201909 dio los mismos sha256 que el pliegue de 201909. Detalle
y límites (los meses posteriores a 202006 no están medidos) en `docs/tiempos.md`. **Veredicto completo: el reajuste
entra como alternativa; no tiene evidencia para ser recomendada.** En 2020 no se calculó ninguna ganancia.

## 38. V01 — variables de tendencia, razones y evento (protocolo, escrito antes de fabricar)

Rama `agustina/variables-de-tendencia-y-evento` (cambio de OpenSpec `variables-de-tendencia-y-evento`; diseño en su
`design.md`). **Este protocolo se commitea antes que el código de las variables, y ningún brazo se fabrica hasta que
ese código esté revisado.** Las filas van a la Sección 2 de `docs/MEJORAS.md`. El resultado de la etapa 2 de R01 (los
nueve brazos viejos) se agrega dentro del § 36; si adoptara alguno, este protocolo se enmienda antes de fabricar
(la referencia dejaría de ser `cf01`). El § 37 queda para el protocolo A01 de `reajuste-mensual`, que entra
antes a `main`; esta sección se escribió como § 37 y se renumeró el 4-dic, antes de fabricar, sin cambiar su contenido
salvo lo que dicen las dos enmiendas de abajo.

**Enmiendas del 4-dic, después de la revisión del código y antes de cualquier corrida:** (a) la pendiente se calcula
con pesos enteros sobre las diferencias contra el primer valor presente (punto 3): es la misma pendiente de mínimos
cuadrados, y una serie plana da exactamente 0 aunque falte un mes; (b) el comando de la evaluación (punto 12) nombra
el experimento, y el evaluador se niega a escribir sobre el resultado de R01 y comprueba los nombres de las variables
de cada modelo.

**Por qué.** Hoy el modelo ve, de cada variable, el mes y sus dos observaciones previas (lag y delta 1 y 2): nada mira
más atrás ni combina columnas del mismo mes. Los brazos de las filas 1 a 7 fueron ajustes chicos de la receta; las
variables son un cambio con efecto plausiblemente mayor. Se declaran pocos brazos: cada brazo de más sube la
probabilidad de un falso «mejora».

**1. Brazos (tres, independientes).** Cada uno es `cf01` con **un** bloque de variables más y todo lo demás igual
(hiperparámetros, 300 rondas, las 20 semillas 20261124–20261143, tratamiento `ultimo_valor`, train completo). Solo el
binario. Los tres se comparan contra la misma referencia R_d del § 36.

| Brazo | Bloque | Variables | Por qué entra |
| --- | --- | --- | --- |
| `cf01_vt` | tendencia | 760 + 152 = 912 | la única técnica que pasó Bonferroni en el postmortem de la 1; la tendencia de 4 meses fue la familia que más sumó en Features Históricos |
| `cf01_vr` | razones del mes | 760 + 14·5 = 830 | +3,22 M en autoresearch; una ficha del podio de la 1 lleva 21 sumas y cocientes del mes |
| `cf01_ve` | evento | 760 + 17 = 777 | señales de evento: 6 de 27 vivos contra 1 de 39 en la matriz de la 1 (p = 0,02, exploratorio); el más débil |

Independientes y no una escalera: la referencia y el σ son los de `cf01`, y un brazo acumulado no diría qué bloque
sirve (en autoresearch, combinar dos bloques que solos daban poco dio −9,05 M).

**2. Ventana.** Tendencia y evento miran los meses de calendario t−3, t−2, t−1 y t. x_k es el valor **ya tratado**
(rotas, limpieza y relleno del catálogo) de la variable en el mes t−k; es faltante si el cliente no estuvo ese mes o
el valor es NULL. Los meses se calculan con aritmética de meses (de 202001 se va a 201912), no restando a `foto_mes`.
Por qué 4: con 3 puntos la pendiente es (x₀ − x₂)/2 = `delta2`/2, que el modelo ya tiene; con 6, los trains de
201903–201905 tendrían la ventana truncada. Con 4 solo 201903 queda con 3 meses (201901–201903). Los lags y deltas
de siempre no cambian (siguen por fila).

**3. Tendencia** (`<v>_tend4`, para cada una de las 152 variables originales). Pendiente de mínimos cuadrados de x
contra la posición p = −k, con los n puntos no faltantes:

    pendiente = Σ_k (n·p_k − Σp)·(x_k − a) / (n·Σpp − Σp²)          faltante si n < 3

donde n, Σp y Σpp se cuentan sobre los puntos presentes y a es el primer valor presente (restar una constante no
cambia la pendiente; es la misma que (n·Σpx − Σp·Σx)/(n·Σpp − Σp²)). Con los cuatro puntos es
(3·x₀ + x₁ − x₂ − 3·x₃)/10; sin x₃ es (x₀ − x₂)/2. Unidad: cambio por mes. La suma se escribe término a término en
orden fijo (k = 0, 1, 2, 3), así que el resultado no depende del motor ni de los hilos y no se redondea; una serie
plana da exactamente 0. Son las 152 y no una lista: elegirlas por importancia sería elegir con los meses de validación.

**4. Razones del mes** (14 columnas calculadas con el mes t solamente, después del relleno y antes de lags y deltas;
cada una recibe `lag1`, `delta1`, `lag2` y `delta2` como una variable original):

| Columna | Definición |
| --- | --- |
| `tc_msaldototal`, `tc_mconsumototal`, `tc_mlimitecompra`, `tc_mpagado`, `tc_mpagominimo`, `tc_cconsumos` | `Visa_x` + `Master_x` |
| `tc_saldo_sobre_limite` | `tc_msaldototal` / `tc_mlimitecompra` |
| `tc_consumo_sobre_limite` | `tc_mconsumototal` / `tc_mlimitecompra` |
| `tc_pagado_sobre_saldo` | `tc_mpagado` / `tc_msaldototal` |
| `tc_pagado_sobre_minimo` | `tc_mpagado` / `tc_mpagominimo` |
| `m_ahorro_total` | `mcaja_ahorro` + `mcaja_ahorro_adicional` + `mcaja_ahorro_dolares` |
| `m_inversiones_total` | `mplazo_fijo_pesos` + `mplazo_fijo_dolares` + `minversion1_pesos` + `minversion1_dolares` + `minversion2` |
| `m_prestamos_total` | `mprestamos_personales` + `mprestamos_prendarios` + `mprestamos_hipotecarios` |
| `c_seguros_total` | `cseguro_vida` + `cseguro_auto` + `cseguro_vivienda` + `cseguro_accidentes_personales` |

Suma: un sumando faltante cuenta como 0; si faltan todos, la suma es faltante. Cociente: faltante si el numerador o
el denominador es faltante o si el denominador es ≤ 0. Todas son de tipo DOUBLE.

**5. Evento** (ventana de 4 meses). Variables: `mpayroll`, `cpayroll_trx`, `ctrx_quarter`,
`ctarjeta_visa_transacciones`, `ctarjeta_master_transacciones`, `ctarjeta_debito_transacciones`,
`chomebanking_transacciones` y `mtransferencias_recibidas`. Para cada una:

- `<v>_ceros4`: en cuántos meses de la ventana vale 0 (0 a 4; un faltante no cuenta);
- `<v>_desde4`: meses desde el último mes con valor > 0: 0 si es t, 1 a 3 si fue antes, 4 si no hubo ninguno en la
  ventana.

Y `meses_presentes4` (1 a 4): en cuántos meses de la ventana estuvo el cliente. Acotado a la ventana para que los
valores posibles sean los mismos en el train de 2019 y en producción.

**6. Regla.** La del § 35, sin cambios, con los números del § 36 (`resultados/r01_pliegues_etapa1.json`): R_d =
219,47, 282,33, 199,27 y 237,54 M; σ_d = 3,48, 2,43, 3,11 y 2,92 M; σ_S = 5,72 M. Un brazo **mejora** si
S = Σ_d (M_d − R_d) > 2·σ_S = **11,45 M** (≈ +2,86 M por mes) y ningún pliegue cae más de 2·σ_d (−6,96, −4,86, −6,21
y −5,84 M). Se informan siempre los cuatro Δ_d, S, el intervalo S ± 11,45 M y la lectura pareada contra `cf01` con las
mismas semillas (descriptiva).

**7. Efecto detectable** (`evaluacion.pliegues.potencia`, solo ruido de semillas, sin el veto): un efecto verdadero de
+2,86 M por mes pasa el 50 % de las veces; **+3,84 M, el 80 %**; +5 M, el 97 %; +10 M, ≈ 100 %. Un bloque que rinda
menos de ≈ +2 M por mes casi nunca pasa (+2 M: 23 %): este experimento no puede decir que un efecto así no existe.

**8. Familia.** 3 brazos. Sin efecto, un brazo cumple la condición 1 el 0,72 % de las veces; los tres, a lo sumo
2,2 % (cota de la unión; vale aunque compartan semillas). Con los 2 brazos de `busqueda-de-hiperparametros`, a lo
sumo 3,6 %. No se agrega un cuarto brazo ni se toca ninguna lista después de ver un resultado.

**9. Qué se espera.** Que pase, a lo sumo, tendencia. Razones: efecto chico, probablemente dentro del ruido. Evento:
probablemente nada (Features Históricos no vio mejora con rachas en cero).

**10. Si pasa más de uno.** Se adopta el de mayor S; cada uno de los otros se vuelve a medir encima (el catálogo con
los dos bloques, como un brazo) contra la referencia nueva del adoptado (su pool de 60 semillas en los cuatro
pliegues). No se adopta una combinación que no se midió. «Adoptar» acá es pasar a ser el catálogo contra el que se
mide; antes, el brazo se fabrica completo y se mide el mes con `scripts/control_de_tiempo.py --limite 900` (202001 y
202006): si no entra en 900 s, no se adopta. Llevarlo a la clase (cortes, ensayo, congelar) es otro cambio.

**11. Controles.** (a) La fila 0 del § 36 está dentro de ±2·σ_S (S = +0,07 M): cumplido. (b) `cf01`, que no declara
bloques, da las mismas 760 variables y los mismos modelos (sha256). (c) Las variables de cada bloque son iguales,
valor por valor, por el camino de la fábrica y por el de la corrida mensual. (d) Las variables de un mes no cambian al
agregar meses posteriores a la historia. (e) Al evaluar, el σ recalculado es el del § 36.

**12. Corrida.** Tres `n2-highmem-8` nuevas, una por brazo: `scripts/r01_vm.sh brazos <brazo>` (los cuatro pliegues;
en 201908 también se entrena, porque estos brazos no tienen modelos publicados) y después, en una de ellas,
`R01_NOMBRE=v01_variables R01_PROTOCOLO="PLAN_PRUEBAS.md § 38" scripts/r01_vm.sh evaluar cf01_vt cf01_vr cf01_ve`, que
escribe `resultados/v01_variables.json` (y `gs://…/v01/v01_variables.json`), se niega a escribir sobre
`resultados/r01_pliegues.json` y falla si el ruido nulo recalculado no es el de la etapa 1. Antes de lanzar los tres
brazos, en la primera VM: `scripts/r01_vm.sh humo cf01_vt` (una semilla en una carpeta descartable, sin ganancia).

**Limitaciones conocidas de antemano:**
- Las del § 35 (cuatro meses que comparten train; σ mide semillas, no meses; solo el binario).
- 201903 tiene 3 meses de historia: su tendencia es de 3 puntos y sus conteos, sobre 3 meses. Es la mitad del train
  del pliegue de 201906 y un quinto del de 201909.
- **No se puede cerrar:** los bloques se eligieron leyendo evidencia que miró 201908 (autoresearch) y 201909 y 201910
  (Features Históricos, de otro grupo). Las listas de este protocolo no se ajustaron con ningún dato nuestro.
- Más columnas con `feature_fraction` 0,5: cada árbol sortea entre más variables; un bloque inútil puede restar por
  dilución. Es parte de lo que mide el brazo.
- El multiclase no se mide: si se adopta un bloque, lo lleva sin medición propia.

### Resultados de V01 (4-dic)

Respaldo: `resultados/v01_variables.json` (experimento `v01_variables`, protocolo «PLAN_PRUEBAS.md § 38»; evaluación
iniciada 2026-12-04T17:04:15 UTC, 685,6 s). Todas las cifras de esta sección salen de ese archivo
(`pruebas/test_bloques.py` lo comprueba). Corrida: el humo en una `n2-highmem-8` nueva pasó (912 variables, 32,0 s por
semilla en el pliegue de dos meses, puntajes entre 0 y 1); después, tres VMs nuevas, una por brazo, y la evaluación en
la de `cf01_vt`. 20 modelos por brazo y pliegue en el bucket. Tiempo de la fábrica por semilla: `cf01_vt` ≈ 32,5, 46,
58 y 71 s con 2, 3, 4 y 5 meses de train (contra 26, 38, 47 y 57 de `cf01`); `cf01_vr` ≈ 54 y 64 s con 4 y 5 meses;
`cf01_ve` 25,8, 36,4 y 58,1 s con 2, 3 y 5 meses.

**Controles (los del punto 11): cumplidos.** Los modelos publicados de `cf01` son los del catálogo versionado; en
201908 sus 20 semillas reproducen `resultados/cf01_cortes.json` (3.163 envíos,
199.017.500); las semillas son las del protocolo; el ruido nulo y la referencia
recalculados son los de la etapa 1 (σ_S = 5,72 M). La fila 0 (`cf01` con sus 20 semillas) da S = +0,07 M.
Los brazos no tienen modelos publicados (se fabricaron los cuatro pliegues), así que ese control no les aplica.

Umbral: S > 11,45 M; veto si algún pliegue cae por debajo de −6,96 M, −4,86 M, −6,21 M, −5,84 M.

| Brazo (bloque, variables) | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S | Intervalo S ± 2·σ_S | Pliegues que vetan | S contra `cf01` con las mismas semillas (descriptivo) | Mejora |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cf01_vt` (tendencia, 912) | −3,60 M (−1,03 σ_d) | +1,06 M (+0,44 σ_d) | −1,06 M (−0,34 σ_d) | +4,18 M (+1,43 σ_d) | **+0,58 M** (+0,10 σ_S) | −10,87 M a +12,03 M | ninguno | +0,52 M | **no** |
| `cf01_vr` (razones del mes, 830) | +3,74 M (+1,08 σ_d) | +1,03 M (+0,43 σ_d) | −7,17 M (−2,31 σ_d) | +0,78 M (+0,27 σ_d) | **−1,62 M** (−0,28 σ_S) | −13,07 M a +9,83 M | 201908 | −1,68 M | **no** |
| `cf01_ve` (evento, 777) | +0,69 M (+0,20 σ_d) | +0,88 M (+0,36 σ_d) | −0,56 M (−0,18 σ_d) | −2,18 M (−0,75 σ_d) | **−1,17 M** (−0,20 σ_S) | −12,61 M a +10,28 M | ninguno | −1,23 M | **no** |

**Ningún brazo mejora.** Ninguna suma se acerca al umbral: las tres quedan a menos de un tercio de σ_S del cero
(+0,10 σ_S, −0,28 σ_S, −0,20 σ_S), igual que la fila 0.

- **Es un negativo informativo para efectos grandes.** La regla tenía 97 % de potencia para +5 M por mes y 80 % para
  +3,84 M (§ 36 y punto 7): un efecto de ese tamaño en cualquiera de los tres bloques habría pasado casi seguro.
- **Qué no excluye.** Los intervalos S ± 2·σ_S llegan hasta +12,03 M (`cf01_vt`), +9,83 M
  (`cf01_vr`) y +10,28 M (`cf01_ve`), o sea hasta ≈ +3,01 M, +2,46 M y +2,57 M
  por mes: un efecto verdadero de 2 a 3 M por mes o menor no queda descartado (para +2 M la potencia era 23 %).
  Tampoco queda descartado un efecto negativo de ese tamaño.
- **`cf01_vr` queda vetado por 201908** (−7,17 M, −2,31 σ_d, contra el
  límite de −6,21 M). Es la única de las 12 lecturas (3 brazos × 4 pliegues) que pasa de 2 σ_d en valor absoluto;
  los otros tres pliegues de ese brazo son positivos. Se informa y no se interpreta: con 12 lecturas, una a ese
  nivel no alcanza para decir que el bloque daña ese mes. Con o sin el veto, el brazo no pasa (S negativa).
- **`cf01_vt`:** dos pliegues a favor y dos en contra; el más bajo es 201906 (−3,60 M,
  −1,03 σ_d) y el más alto 201909 (+4,18 M,
  +1,43 σ_d). 201906 es el pliegue en que la mitad del train (201903) tiene la tendencia
  de 3 puntos (limitación escrita de antemano); una lectura de un pliegue dentro de 2 σ_d no permite atribuirle la
  diferencia.
- **`cf01_ve`:** los cuatro pliegues dentro de ±1 σ_d (+0,20, +0,36, −0,18, −0,75).
- **Lectura pareada (descriptiva):** contra `cf01` con las mismas 20 semillas las sumas son
  +0,52 M, −1,68 M, −1,23 M: el mismo cuadro.

**Contra lo que se esperaba (punto 9).** Se esperaba que pasara, a lo sumo, tendencia, y que razones y evento
quedaran dentro del ruido. Razones y evento salieron como se esperaba; tendencia, que era la candidata, tampoco pasa.
La evidencia previa a favor de la tendencia (postmortem de la 1; Features Históricos) no se reproduce acá sobre las 760
variables de `cf01`.

**Decisión.** No se adopta ningún brazo de V01: los bloques no cambian el catálogo vigente ni la referencia. V01 se
midió contra `cf01`; la etapa 2 de R01 (§ 36, integrada a `main` mientras se medía V01) encontró cinco brazos viejos
que cumplen la regla y todavía no adoptó ninguno, así que la referencia sigue siendo `cf01`, con su pool y su σ. Si
más adelante se adopta alguno de esos, lo medido acá vale sobre `cf01` y no sobre el catálogo nuevo. No se mide el tiempo del mes con ningún brazo ni se fabrica una referencia nueva (punto
10: solo si alguno cumplía). No se prueba ninguna variante de las listas (punto 8). Los tres bloques quedan en el
código como opción que un catálogo puede declarar (`variables.bloques`); `cf01` no los declara y no cambia.

**Qué no se concluye.**
- Que ninguna variable nueva pueda ayudar: se midieron estos tres bloques, con estas listas y esta ventana, sumados
  a las 760 de `cf01` y con sus hiperparámetros (300 rondas, `feature_fraction` 0,5). Otros bloques, o los mismos con
  otros hiperparámetros, no se midieron.
- Que los bloques no tengan ningún efecto: efectos de menos de ≈ 2 a 3 M por mes quedan dentro de lo que la regla no
  distingue.
- Nada sobre el multiclase ni sobre 2020.

**Límites de esta lectura** (los de los § 35 y § 36): σ mide solo el ruido de las semillas de entrenamiento, no el de
los meses; los cuatro pliegues comparten meses de train y dos ya se habían mirado; los tres brazos comparten sus 20
semillas entre sí y con la fila 0 de `cf01` (S = +0,07 M), así que los tres veredictos no son independientes; con 60
semillas en el pool, σ tiene un error relativo de ≈ 9 %.

## 39. R02 — remedición sobre M25 (protocolo, escrito antes de calcular)

Rama `agustina/remedicion-sobre-m25` (cambio de OpenSpec `remedicion-sobre-m25`). Los § 37 y § 38 son de A01
(`agustina/reajuste-mensual`) y de V01 (`agustina/variables-de-tendencia-y-evento`), en otras ramas. Código:
`experimentos/r01_pliegues.py --referencia cf01_m25` (el mismo experimento de R01 con otra referencia),
`scripts/r02_vm.sh` (fija las variables de `scripts/r01_vm.sh`), catálogos `cf01_m25_s2`, `cf01_m25_p05`,
`cf01_m25_b305` y `cf01_m25_p05_b305`. **Este protocolo se commitea antes que el código que mide; ninguna VM se crea y
ningún número se calcula hasta que el código esté revisado. Los lugares que dependían de la etapa 1 (la tabla del punto 8) se completaron
el 5-dic con la etapa 1 de R02 (§ 40) y se commitearon antes de puntuar ningún brazo.** **Enmendado el 4-dic después de la revisión del código y antes
de cualquier corrida:** los brazos pasan a usar 20 semillas nuevas, se agrega la fila 0b, la fila 0 cambia de
significado, las 20 semillas de `cf01_m25` se reutilizan de R01 y se endurecen cuatro controles (puntos 3, 4, 5 y 9).

**De dónde sale.** En R01 (§ 36, etapa 2; PR #40) cinco brazos cumplieron la regla contra `cf01`: `cf01_m25`
(S = +41,75 M), `cf01_b305` (+20,99 M), `cf01_p05` (+19,59 M), `cf01_p03` (+14,39 M) y `cf01_i2` (+12,07 M). El § 35,
punto 6, decía para ese caso: «se adopta el de mayor S y los demás se vuelven a medir encima». Esta es esa medición.
«Adoptar» acá quiere decir **tomar `cf01_m25` como referencia de la medición**; el catálogo de la corrida sigue siendo
`cf01` hasta que otro cambio fabrique el nuevo entero y repita cortes, tiempo y ensayo.

**Lo que no cambia respecto del § 35** (y vale tal cual): los cuatro pliegues (201906, 201907, 201908 y 201909, con
train 201903…d − 2), la clase de 201907, las fugas revisadas, la métrica (promedio de la curva de ganancia entre
⌈0,020·n⌉ y ⌈0,035·n⌉), ensambles de **20 semillas**, las **60 semillas** del pool (20261144–20261203), los **1.000
sorteos** con semilla 20261203, K = 2 y la regla: un brazo **mejora** si S > 2·σ_S y Δ_d ≥ −2·σ_d en los cuatro
pliegues. Solo el binario. 201910 y lo posterior siguen bloqueados; nada de 2020.

**1. Referencia: `cf01_m25`.** El pool son 60 modelos del binario de `cf01_m25` por pliegue, con las semillas
20261144–20261203, que ningún brazo usa: `fabrica --catalogo cf01_m25 --objetivo binary --semillas-extra 60`. R_d, σ_d
y σ_S se calculan igual que en el § 35, punto 4, con esos 60. La medición comprueba **en los cuatro pliegues** que las
semillas de la referencia y del pool son esas, en ese orden.

**2. Cómo se sortean las filas de M25, y por qué el ruido del pool ahora las incluye.** `cf01_m25` entrena cada modelo
con todas las bajas y el 25 % de las CONTINUA, con peso 4. La muestra la elige `entrenamiento/fabrica.muestra_continua`
con `numpy.random.default_rng(semilla)`, donde `semilla` es **la semilla del modelo** (la misma que recibe LightGBM
como `seed`): `round(0,25 · n_continua)` índices sin reposición entre las CONTINUA del train del pliegue, en el orden
(mes, cliente). O sea, **cada modelo sortea sus propias filas**: los 60 del pool tienen 60 muestras distintas, y la
diferencia entre dos ensambles de 20 del pool mezcla las dos fuentes de ruido (semilla de LightGBM y filas), que no se
pueden separar porque son el mismo número. En R01 el pool era de `cf01`, que entrena con todas las filas: su σ no
incluía el sorteo, y M25 se midió contra él (limitación escrita en el § 35). Los bins (`max_bin`, `data_random_seed`)
no cambian con la semilla: salen una vez del train completo del pliegue. Comprobaciones: una prueba fija que semillas
distintas dan muestras distintas (las 100 del protocolo, de a pares) y que la muestra no depende de nada más; y la
fábrica anota la huella de las filas de cada modelo que entrena. Control `muestras_distintas`: **los 60 modelos del
pool de cada pliegue tienen que tener su huella, y las 60 tienen que ser distintas.** Un modelo que la fábrica reanuda
no deja huella: si una fábrica se corta y se relanza sobre la misma carpeta, el control falla y lo dice; ese pliegue
se rehace en una carpeta vacía (no se acepta un subconjunto).

**3. Fila 0 y fila 0b.** Hay dos filas de `cf01_m25` sin ningún cambio, y no quieren decir lo mismo.

- **Fila 0: `cf01_m25` con sus 20 semillas del catálogo (20261124–20261143) contra su pool.** Esas 20 semillas son el
  ensamble que **se eligió por ser el mejor de nueve** en R01: su S contra el pool no es un control nulo limpio, es la
  **lectura directa del efecto de selección**. Se espera S₀ ≥ 0 (lo que esas semillas tuvieron de suerte en R01 lo
  siguen teniendo, porque son los mismos modelos y los mismos meses). Sigue siendo, además, la comprobación del
  instrumento: **si |S₀| > 2·σ_S, ningún brazo es adoptable** hasta entender por qué.
- **Fila 0b: `cf01_m25_s2`**, la misma receta de `cf01_m25` fabricada con las **20 semillas nuevas de los brazos**
  (punto 4) en los cuatro pliegues. Es el control nulo verdadero de esas semillas: no cambia nada respecto del pool
  salvo las semillas, que nadie eligió. Su S debería quedar dentro de ±2·σ_S; si queda afuera, tampoco se adopta nada.
- **Las 20 semillas del catálogo no se vuelven a fabricar:** se copian de la carpeta de cada pliegue de R01
  (`gs://…/pliegues/<mes>/cf01_m25/`), con cada archivo comprobado contra el sha256 del manifiesto de ese pliegue y con
  la marca de meses y catálogo de esa carpeta; acá se entrenan solo las 60 del pool. Son los mismos archivos que
  puntuó R01, así que la métrica de la fila 0 en cada pliegue **tiene que ser** la que R01 escribió para `cf01_m25`
  (`resultados/r01_pliegues.json`; control `igual_a_la_medicion_anterior`, tolerancia relativa 1e-9, que informa la
  mayor diferencia). Si no coincide, la medición termina con error. En 201908 son además los modelos publicados
  (sha256 del catálogo versionado).

**4. Brazos: dos, declarados antes de fabricar, con 20 semillas nuevas.**

| Brazo | Qué cambia respecto de `cf01_m25` | Peso de cada fila de train |
| --- | --- | --- |
| `cf01_m25_p05` | BAJA+1 a peso 0,5 en el binario (el de `cf01_p05`) | CONTINUA conservada 4; BAJA+1 0,5; BAJA+2 1 |
| `cf01_m25_b305` | BAJA+3 como positiva a peso 0,5 en el binario (el de `cf01_b305`) | CONTINUA conservada 4; BAJA+1 1; BAJA+2 1; BAJA+3 0,5 |

- **Semillas: 20261224–20261243**, las mismas para los dos brazos, el combinado del punto 5 y la fila 0b. Ningún
  catálogo ni experimento las usó (20261204–20261208 se dejan libres: el plan de H01 las reserva para su curva de
  rondas y A01 usa 20261204 para un sorteo).
- **Por qué no las 20 del catálogo** (enmienda de la revisión). Si los brazos compartieran las semillas de la fila 0,
  heredarían su sesgo de selección: en R01 los cuatro brazos sin efecto repitieron el signo por pliegue de la fila 0
  en 14 de 16 lecturas. El 0,7 % de falsos positivos del punto 7 no valdría condicionado al S₀ que todos habremos
  visto, y `cf01_m25_p05` heredaría más que `cf01_m25_b305` (que sortea otras filas). Con semillas que nadie eligió,
  **el 0,7 % por brazo vale también condicionado a S₀**.
- **Lectura pareada, descriptiva (no entra en la regla):** M_d(brazo) − M_d(fila 0b), las mismas semillas con y sin el
  cambio. **Nunca contra la fila 0.** La medición exige que cada brazo use exactamente las semillas de la fila 0b y se
  detiene si un brazo usa una semilla del catálogo de la referencia o del pool.
- Las BAJA+3 se conservan todas (son positivas: no entran al sorteo) y solo en los meses que caben en el horizonte del
  pliegue, como en el § 35: 201903; 201903–201904; 201903–201905; 201903–201905.
- **Una diferencia entre los dos brazos, conocida de antemano:** `cf01_m25_p05` sortea, semilla por semilla,
  exactamente las mismas CONTINUA que la fila 0b (el sorteo depende de la clase y de la semilla, y la clase no
  cambia). `cf01_m25_b305` no: las BAJA+3 salen del conjunto de CONTINUA antes de sortear, así que con la misma semilla
  la muestra es otra (y tiene ≈ 0,25 · n_BAJA+3 filas menos). Su lectura pareada comparte la semilla de LightGBM pero
  no las filas: es más débil. La regla no cambia por eso (es contra el pool).
- Ningún brazo tiene modelos publicados: los cuatro pliegues se fabrican, 201908 incluido.
- **`cf01_p03` y `cf01_i2` no se vuelven a medir**, aunque cumplieron la regla de R01 y la letra del § 35 pedía medir
  «los demás». Es un apartamiento de esa letra, declarado acá antes de calcular nada de R02, y se apoya en la lectura
  de sensibilidad a la banda del § 36, que es **posterior al resultado** (post hoc): `cf01_p03` pasa en 3 de 6 bandas y
  es el mismo parámetro que `cf01_p05` con menor S (no se adoptarían los dos); `cf01_i2` pasa en 4 de 6, por 0,62 M en
  la del protocolo, no gana en 201908 ni en 201909 y agrega ≈ 10,6 s por mes al cálculo de variables. Dejarlos afuera
  achica la familia (menos oportunidades de un falso positivo); no rescata a ningún brazo. Si el equipo los quiere
  medir, es otra medición declarada aparte.

**5. Segundo paso, condicionado: `cf01_m25_p05_b305`.** Se fabrica **solo si los dos brazos del punto 4 mejoran**
(los dos con la regla completa). Si mejora uno solo, ese es el candidato y no hay segundo paso; si no mejora ninguno,
queda `cf01_m25`. El brazo combinado (CONTINUA conservada 4; BAJA+1 0,5; BAJA+2 1; BAJA+3 0,5; las mismas 20 semillas
nuevas) se puntúa contra **el mismo pool** (mismos R_d, σ_d y σ_S; el ruido recalculado tiene que ser el de la etapa
1). Dos lecturas:

- contra la referencia (la regla de siempre): se informa; si sus componentes mejoran, se espera que pase;
- **la que decide:** C_d = M_d(combinado) − M_d(mejor de los dos), con «el mejor» = el brazo del punto 4 con mayor S,
  y C = Σ_d C_d. El combinado **agrega** si C > 2·σ_S y C_d ≥ −2·σ_d en los cuatro pliegues. Si agrega (y es
  adoptable), el candidato es el combinado; si no, el candidato es el mejor de los dos y el otro cambio queda como «no
  agrega encima». Si algún componente no mejora o alguna fila 0 quedó fuera del ruido, no hay candidato.
- Por qué ese umbral: σ_S es, por construcción, el desvío de la diferencia entre dos ensambles de 20 independientes.
  Los dos brazos comparten las 20 semillas, así que su diferencia debería tener un desvío menor o igual: el umbral es
  conservador si la correlación es positiva, y no se midió. Se usa el σ del pool de `cf01_m25`, no el de un pool del
  mejor brazo (que no existe): se supone el mismo ruido.
- **Candados:** `scripts/r02_vm.sh brazos cf01_m25_p05_b305` se niega a fabricarlo si
  `resultados/r02_pliegues.json` (el de la etapa 2, commiteado en la rama) no dice que los dos componentes mejoran;
  `R01_FORZAR=1` lo salta, y usarlo es apartarse de este protocolo: se escribe en el § 40 con el motivo. La medición se
  niega a puntuarlo sin los otros dos y lo marca no adoptable si alguno de los dos no mejora.

**6. Lectura descriptiva: `cf01` contra el pool de M25.** Las 20 semillas de `cf01` (las de R01, que ya están en el
bucket) se puntúan contra R_d de `cf01_m25`. No entra en la regla ni decide nada: sirve para releer el efecto de M25
(≈ −41,75 M si se repite el de R01, con el signo invertido) con un σ que incluye su sorteo de filas. **Limitaciones:**
`cf01` no sortea filas, así que su ruido no es el del pool; el cociente contra σ_S es una escala, no una prueba; y son
las semillas del catálogo, con el mismo efecto de selección que la fila 0 (del otro lado de la resta). Control: su
métrica por pliegue tiene que ser la de la fila 0 de R01.

**7. Error de la familia.** Sin efecto y solo con el ruido que mide el pool, un brazo cumple la condición 1 el 0,7 % de
las veces (2·σ_S son 2,45 desvíos de brazo − referencia, § 35); los dos brazos, a lo sumo 1,4 % (cota de la unión;
comparten semillas entre sí, no son independientes). Como las semillas de los brazos son nuevas, esos porcentajes valen
también después de mirar la fila 0. El segundo paso solo existe si los dos pasaron; si los dos efectos son reales y el
combinado no agrega nada, «agrega» sale a lo sumo ≈ 2,3 % de las veces (2 desvíos, con el supuesto del punto 5). **Lo
que esas cuentas no cubren:** R01 ya hizo nueve pruebas con estos mismos meses (cota 6,4 %) y estos dos brazos se
eligieron **porque** pasaron ahí. Los porcentajes son del ruido de semillas y de filas, no de los meses.

**8. Potencia** (misma fórmula del § 35; solo ruido del pool, sin el veto). Para un efecto verdadero de δ por mes:
P(mejora) = Φ((4·δ − 2·σ_S) / (σ_S·√(2/3))). En función del σ_S nuevo: 50 % con δ = 0,500·σ_S; 80 % con
δ = 0,672·σ_S; 90 % con δ = 0,762·σ_S.

| | Con el σ_S de R01 (5,72 M, pool de `cf01`; solo como guía) | Con el σ_S de R02 (pool de `cf01_m25`) |
| --- | --- | --- |
| σ_S | 5,72 M | 4,93 M |
| σ_d (201906, 201907, 201908, 201909) | 3,48, 2,43, 3,11 y 2,92 M | 3,13, 2,60, 1,94 y 3,21 M |
| Umbral: S > 2·σ_S | 11,45 M | 9,85 M (≈ +2,46 M por mes) |
| δ por mes con 50 %, 80 % y 90 % de potencia | 2,86, 3,84 y 4,36 M | 2,46, 3,31 y 3,75 M |
| Potencia para +5 M y +10 M por mes | 97 % y ≈ 100 % | 99 % y ≈ 100 % |

- Se espera un σ_S mayor que el de R01 (se suma el sorteo de filas). Como guía: con σ_S = 7,44 M, +5 M por mes tiene
  80 % de potencia; con 8,58 M (1,5 veces el de R01), 66 %; con 10 M, 50 %.
- **La medición sigue cualquiera sea σ_S** (no hay una decisión intermedia que dependa de él: sería un camino más que
  elegir). Si la potencia para +5 M por mes queda debajo de 50 %, se escribe que un «no mejora» no dice casi nada.
- **Qué se espera:** en R01, contra `cf01`, los dos cambios dieron ≈ +5 M por mes (S = +19,59 M y +20,99 M), con las
  semillas del catálogo. Encima de M25 y con semillas nuevas se espera lo mismo o menos: los dos cambian los pesos del
  mismo binario que M25 ya repesó, y parte de lo que ganaron contra `cf01` puede ser lo mismo que ganó M25. No
  sorprendería que pase uno solo, o ninguno.

**9. Etapas** (`scripts/r02_vm.sh`, que llama a `scripts/r01_vm.sh` con `R01_REFERENCIA=cf01_m25`,
`R01_NOMBRE=r02_pliegues`, `R01_PROTOCOLO="PLAN_PRUEBAS.md § 39"`, `R01_NULO_BRAZOS=cf01_m25_s2`,
`R01_DESCRIPTIVOS=cf01`, `R01_PLIEGUES=r02/pliegues` y `R01_REUSAR=pliegues`). Los modelos de R02 van a
`gs://…/r02/pliegues/<mes>/<catálogo>/`: **las carpetas de R01 (`gs://…/pliegues/…`) no se tocan**; de ahí solo se
leen las 20 semillas de `cf01_m25` y las de `cf01`. Con otra referencia que `cf01`, `scripts/r01_vm.sh` se niega a
correr con el nombre o la carpeta de R01. Tiempo por semilla del binario de M25 en una `n2-highmem-8`: ≈ 19 s con 2
meses de train (medido en R01); con 3, 4 y 5 meses, entre ≈ 13, 16 y 20 s (los de `cf01`, 38, 47 y 57 s, divididos por
2,9) y ≈ 28, 34 y 42 s (los 19 s escalados como los de `cf01`); se presupuesta lo segundo.

0. **Antes de crear ninguna VM:** actualizar la rama con `main` (el PR #40 ya está mergeado:
   `resultados/r01_pliegues.json` trae los nueve brazos). `nulo` lo comprueba al empezar y termina en segundos si
   falta.
1. **Referencia y ruido nulo:** 4 VMs en paralelo, una por pliegue (`referencia-pliegue <mes>`): copian las 20 de R01
   y entrenan las 60 del pool. ≈ 35, 45, 50 y 60 min. Después, en una de ellas, `nulo` (≈ 30 min): σ_d, σ_S, R_d, la
   potencia, la fila 0 y los controles (semillas del protocolo en los cuatro pliegues, modelos publicados, métrica
   igual a la de R01, 60 muestras distintas por pliegue). Se escriben en el § 40 y en la tabla del punto 8, se guarda
   `resultados/r02_pliegues_etapa1.json` y se commitea **antes de puntuar ningún brazo**.
2. **Los dos brazos y la fila 0b:** 3 VMs en paralelo, una por catálogo (`brazos cf01_m25_p05`, `brazos
   cf01_m25_b305` y `brazos cf01_m25_s2`; 80 modelos y ≈ 1 h 15 min cada una), y `evaluar cf01_m25_p05
   cf01_m25_b305` en una de ellas (≈ 50 min): la fila 0b, la regla para los dos, la lectura pareada contra la fila 0b
   y la descriptiva de `cf01`. El ruido recalculado tiene que ser el de `r02_pliegues_etapa1.json` (control
   `nulo_igual_a_la_etapa_1`). Se guarda `resultados/r02_pliegues.json` y se commitea.
3. **Solo si los dos mejoran:** 1 VM para `cf01_m25_p05_b305` (≈ 1 h 15 min) y `evaluar` con los tres
   (`R01_NOMBRE=r02_combinado`, ≈ 50 min).

Total, contando ≈ 12 min de creación por VM: ≈ 10 horas de VM (≈ 12 con el paso 3; ≈ US$ 5,5 y 6,5) y ≈ 4 h 15 min de
reloj (≈ 6 h 30 min).

**Limitaciones conocidas de antemano:**

- **Es la tercera lectura de 201908 y 201909 y la segunda de 201906 y 201907.** 201908 y 201909 se miraron al diseñar
  los brazos (regla anterior, § 27–34), en R01 y ahora; 201906 y 201907, en R01 y ahora. Y los dos brazos llegan acá
  **elegidos por haber pasado en R01 con estos mismos clientes**: lo que un mes tuvo de favorable para BAJA+1 a 0,5 o
  para BAJA+3 a 0,5 contra `cf01` puede seguir siéndolo contra `cf01_m25`, y eso no es ruido de semillas ni de filas:
  σ no lo ve, y las semillas nuevas tampoco lo arreglan (sacan la suerte de las semillas elegidas, no la de los
  meses). Entonces: pasar R02 dice «el cambio sigue aportando encima de M25, más allá del ruido de semillas y del
  sorteo de filas, en estos cuatro meses»; **no es una confirmación independiente** de R01 y no dice que se repita en
  2020. Un mes no mirado solo lo dan el ensayo de 202001–202006 (que no sirve para elegir) o 201910 (reservado).
- **La referencia misma se eligió por su S en R01**, y eso no se corrige: el pool (60 semillas que nadie eligió) mide
  la receta de M25, no su ensamble afortunado, y la fila 0 dice cuánto de los +41,75 M era de esas 20 semillas.
- **σ mide solo semillas** (la de LightGBM y, ahora, la del sorteo de filas, que son la misma por modelo). El ruido
  entre meses no se mide; los cuatro pliegues comparten meses de train y no son cuatro muestras independientes.
- **Los brazos comparten sus 20 semillas** entre sí y con la fila 0b: si esas semillas tienen suerte en un pliegue, se
  mueven juntos, y los dos veredictos no son independientes. La fila 0b y la lectura pareada están para verlo.
- El ruido de cada brazo se supone igual al del pool. Ahora es más creíble que en R01 (brazos y pool sortean filas),
  pero no se midió: un brazo con BAJA+1 a 0,5 o con ≈ 1.800 positivas más podría tener otra varianza.
- La banda es la del § 35, fijada después de ver los cortes de los nueve brazos de R01; la sensibilidad del § 36 dice
  que `cf01_p05` y `cf01_b305` no dependían de ella contra `cf01`. Encima de M25 no se sabe.
- 60 semillas: el σ estimado tiene un error relativo de ≈ 9 %.
- Los pliegues de 201906 y 201907 entrenan con 2 y 3 meses; el catálogo, con 4. La suma pesa más los meses con más
  BAJA+2.
- M25 no fue fiel como sustituto del train completo en M01 (§ 26: un experimento puede dar otro signo con f = 0,25 que
  con f = 1). Acá no se usa como sustituto: los brazos y la referencia entrenan los dos con f = 0,25, y la pregunta es
  cuál es mejor **con** M25. Si el equipo no adopta M25, esta medición no dice nada sobre `cf01`.

## 40. Resultados de R02

### Etapa 1 (5-dic): ruido, referencia y fila 0, antes de puntuar ningún brazo

Respaldo: `resultados/r02_pliegues_etapa1.json` (experimento `r02_pliegues`, protocolo «PLAN_PRUEBAS.md § 39»,
referencia `cf01_m25`; evaluación iniciada 2026-12-05T01:07:22 UTC, 396,9 s). Corrida: cuatro `n2-highmem-8` nuevas,
una por pliegue (`scripts/r02_vm.sh referencia-pliegue <mes>`): las 20 semillas del catálogo de `cf01_m25` copiadas
de los pliegues de R01 y comprobadas contra su manifiesto, y las 60 del pool (20261144–20261203) entrenadas ahí; 80
modelos por pliegue en `gs://…/r02/pliegues/<mes>/cf01_m25/`. Después, `nulo` en la VM de 201909. **Ningún brazo ni la
fila 0b se fabricó ni se puntuó antes de este commit.**

| Pliegue (validación) | 201906 | 201907 | 201908 | 201909 | Suma |
| --- | --- | --- | --- | --- | --- |
| Referencia R_d (media de los sorteos del pool) | 229,44 M | 289,60 M | 205,99 M | 249,92 M | |
| σ_d | 3,13 M | 2,60 M | 1,94 M | 3,21 M | σ_S = 4,93 M |
| Veto: Δ_d < −2·σ_d | −6,26 M | −5,21 M | −3,88 M | −6,42 M | |
| Fila 0: `cf01_m25` con sus 20 semillas del catálogo | +0,67 M | −0,44 M | +3,59 M | +1,58 M | **S = +5,41 M** |

- **Regla para los brazos:** S > 2·σ_S = **9,85 M** (≈ +2,46 M por mes) y ningún pliegue por debajo de su veto.
- **Fila 0:** S = +5,41 M, intervalo −4,45 M a +15,26 M: dentro de ±2·σ_S, así que el instrumento pasa la compuerta.
  Es positiva, como se esperaba de un ensamble elegido por ser el mejor de nueve (efecto de selección), y vale ≈ 1,1·σ_S:
  **de los +41,75 M que `cf01_m25` mostró contra `cf01` en R01, del orden de 5 M pueden ser suerte de esas 20 semillas;
  el resto no.** Es una lectura, no una corrección medida: una sola realización, con ±9,85 M de intervalo.
- **Potencia** (solo ruido del pool, sin el veto): +2,46 M por mes pasa el 50 % de las veces; +3,31 M, el 80 %;
  +3,75 M, el 90 %; +5 M, el 99 %; +2 M, el 32 %; +3 M, el 70 %.
- **σ_S salió menor que el de R01 (4,93 contra 5,72 M), al revés de lo que el § 39 esperaba** (se suponía que el
  sorteo de filas sumaría ruido). Cada σ se estima con un error relativo de ≈ 9 %, así que una diferencia del 14 % no
  alcanza para afirmar que M25 es menos ruidoso; alcanza para decir que el sorteo de filas no agrega un ruido grande.
  El cambio está casi todo en 201908 (1,94 contra 3,11 M). No se tocó nada por esto: el protocolo decía que la
  medición sigue cualquiera sea σ_S.
- **Controles: cumplidos.** Los 20 modelos de `cf01_m25` en 201908 son los del catálogo versionado; las semillas son
  las del protocolo en los cuatro pliegues; cada uno de los 60 modelos del pool sorteó otras filas (60 huellas
  distintas de 60, en los cuatro pliegues); la métrica por pliegue de `cf01_m25` es la misma que en
  `resultados/r01_pliegues.json` (mayor diferencia 0,0).
- **Contra R01:** la referencia de M25 queda +9,97, +7,27, +6,72 y +12,38 M por encima de la de `cf01` (219,47, 282,33,
  199,27 y 237,54 M): +36,34 M en la suma, pool contra pool. Es descriptivo (dos pools con las mismas 60 semillas, no
  una regla), y es la cifra de R01 (+41,75 M) sin la suerte de las 20 semillas elegidas.

### Etapa 2 (5-dic): los dos brazos y la fila 0b

Respaldo: `resultados/r02_pliegues.json` (evaluación terminada 2026-12-05T16:36:03 UTC, 584,5 s). Corrida: tres
`n2-highmem-8` nuevas sobre el commit de la etapa 1 (`0ecfd93`), una por catálogo (`scripts/r02_vm.sh brazos
<catálogo>`): 20 modelos por catálogo y pliegue (semillas 20261224–20261243) en `gs://…/r02/pliegues/<mes>/<catálogo>/`,
≈ 30 min cada una; después `evaluar cf01_m25_p05 cf01_m25_b305` en la de `cf01_m25_s2`. Regla: S > 9,85 M y ningún
Δ_d por debajo de su veto (−6,26, −5,21, −3,88 y −6,42 M).

| Fila | Catálogo | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S | Intervalo (S ± 2·σ_S) | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | `cf01_m25` (sus 20 semillas del catálogo) | +0,67 M | −0,44 M | +3,59 M | +1,58 M | +5,41 M | −4,45 a +15,26 M | dentro del ruido |
| 0b | `cf01_m25_s2` (la referencia con las semillas de los brazos) | +0,49 M | −2,45 M | +2,66 M | −0,20 M | +0,50 M | −9,36 a +10,35 M | dentro del ruido |
| 1 | `cf01_m25_p05` (M25 y BAJA+1 a 0,5) | −0,11 M | −3,65 M | +3,78 M | +0,53 M | **+0,56 M** | −9,29 a +10,42 M | **no mejora** |
| 2 | `cf01_m25_b305` (M25 y BAJA+3 a 0,5) | +0,84 M | −0,78 M | +4,85 M | +1,20 M | **+6,11 M** | −3,74 a +15,97 M | **no mejora** |
| — | `cf01` (descriptivo, 20 semillas) | −7,45 M | −8,69 M | −8,54 M | −11,60 M | −36,28 M | −46,13 a −26,43 M | fuera de la regla |

Lectura pareada, mismas semillas (cada brazo contra la fila 0b; descriptiva, no entra en la regla):

| Brazo − fila 0b | 201906 | 201907 | 201908 | 201909 | Suma |
| --- | --- | --- | --- | --- | --- |
| `cf01_m25_p05` | −0,60 M | −1,19 M | +1,12 M | +0,74 M | +0,07 M |
| `cf01_m25_b305` | +0,35 M | +1,67 M | +2,19 M | +1,40 M | +5,62 M |

- **Ningún brazo mejora sobre M25.** Ninguno supera 9,85 M y ningún pliegue veta. La referencia de la medición sigue
  siendo `cf01_m25` sola.
- **`cf01_m25_p05`: el efecto desapareció.** Contra `cf01` el peso de BAJA+1 a 0,5 había dado +19,59 M (§ 36); encima
  de M25 da +0,56 M, y +0,07 M contra la misma receta con las mismas semillas, con dos pliegues a favor y dos en
  contra. La lectura más simple es que las dos palancas no se suman: lo que BAJA+1 a 0,5 aportaba sobre `cf01` ya lo
  aporta M25. Es una lectura, no algo que esta medición pruebe.
- **`cf01_m25_b305`: positivo, sin alcanzar la regla.** S = +6,11 M (≈ 1,2·σ_S; contra `cf01` había dado +20,99 M) y
  la lectura pareada es positiva en los cuatro pliegues (+5,62 M en la suma). Para un efecto real de ese tamaño
  (≈ +1,5 M por mes) la potencia de la regla es baja (32 % para +2 M por mes), así que el resultado es **«no
  demostrado»**, no «sin efecto». La regla estaba escrita antes de mirar y no se relaja: no se adopta. La lectura
  pareada no tiene un σ propio en el protocolo y se mira después del resultado: sirve como hipótesis para otra
  medición declarada de antemano, no como veredicto.
- **Fila 0b: +0,50 M.** La misma receta con las semillas de los brazos cae en el centro del ruido: esas 20 semillas
  no favorecen ni perjudican, y el instrumento no ve una diferencia donde no la hay.
- **Controles: cumplidos.** `nulo_igual_a_la_etapa_1` verdadero (R_d, σ_d y σ_S son los de la etapa 1, commiteados
  antes); 60 huellas de filas distintas de 60 en los cuatro pliegues; semillas del protocolo; `cf01_m25` y `cf01`
  iguales a `resultados/r01_pliegues.json` (mayor diferencia 0,0); cortes de `cf01` reproducidos (3163 envíos,
  199,02 M).
- **`cf01` descriptivo: −36,28 M** contra el pool de M25, con los cuatro pliegues entre −7,45 y −11,60 M. Coincide
  con el +36,34 M pool contra pool de la etapa 1: la ventaja de M25 no depende de qué 20 semillas de `cf01` se miren.

### Etapa 3: no corresponde

El combinado `cf01_m25_p05_b305` se fabricaba solo si los dos brazos mejoraban (§ 39, punto 5). No mejoró ninguno: no
se fabricó ni se puntuó.

### Conclusión de R02

Encima de `cf01_m25` no se suma ninguno de los dos pesos. Lo que queda para decidir con el equipo (tarea 8.2, otro
cambio) es fabricar entero un catálogo con la receta de `cf01_m25` sola, con su control de tiempo contra los 900 s y
su ensayo 202001–202006 (que comprueba, no elige). `cf01_m25_b305` queda anotado como candidato sin demostrar.

## 41. H01 — rondas y búsqueda de hiperparámetros (protocolo, escrito antes de buscar)

Rama `agustina/busqueda-de-hiperparametros` (cambio de OpenSpec `busqueda-de-hiperparametros`; paso 6 de
`docs/MEJORAS.md` § Orden planeado). Código: `experimentos/h01_rondas.py` (curvas de rondas),
`experimentos/h01_busqueda.py` (estudio de Optuna), la condición 3 en `evaluacion/pliegues.py` y
`experimentos/r01_pliegues.py`, los brazos `cf01_m25_hr` y `cf01_m25_hb` en `pipeline_competencia02/catalogo.py`, y
`scripts/h01_vm.sh`. **Este protocolo se commitea antes que el código que busca; ninguna VM se crea y ningún número se
calcula hasta que el código esté revisado.** Los resultados van al § 42. Solo el binario; el multiclase conserva sus
hiperparámetros.

**0. Referencia vigente (tarea 1.2).** `regla-de-mejora-con-pliegues` está en `main` (capacidad `medicion-de-mejoras`
en `openspec/specs/`) y la fila 0 de R01 quedó dentro del ruido (§ 36: S = +0,07 M contra ± 11,45 M). Después, R02
(§ 39–40) cambió la referencia de la medición a **`cf01_m25`**, que el 6-dic pasó a ser el catálogo activo y el de la
clase (`clase-cf01-m25-v6`). V01 (§ 38) no adoptó ningún bloque de variables y R02 no adoptó ningún peso: **la
referencia de H01 es `cf01_m25` sola**, con las 760 variables, su pool de 60 semillas (20261144–20261203, en
`gs://…/r02/pliegues/<mes>/cf01_m25/`) y el ruido de la etapa 1 de R02 (`resultados/r02_pliegues_etapa1.json`):
σ_d = 3,13, 2,60, 1,94 y 3,21 M (201906 a 201909), σ_S = 4,93 M, R_d = 229,44, 289,60, 205,99 y 249,92 M. Sus fila 0
(+5,41 M) y fila 0b (`cf01_m25_s2`, +0,50 M) quedaron dentro de ±2·σ_S (§ 40). Por eso los brazos se llaman
`cf01_m25_hr` y `cf01_m25_hb` (no `cf01_hr` y `cf01_hb` como decía la propuesta).

El binario de `cf01_m25`: `learning_rate` 0,05, `num_leaves` 63, `min_data_in_leaf` 200, `feature_fraction` 0,5, sin
bagging, `lambda_l2` 0, `max_bin` 255, `data_random_seed` 1, `deterministic`, **300 rondas**, todas las bajas y el
25 % de las CONTINUA con peso 4 (una muestra por semilla). Nada de eso salió de una búsqueda.

**1. Pliegues de búsqueda y de confirmación.** Los cuatro del § 35.

| Pliegue | Train | Rol en H01 |
| --- | --- | --- |
| 201906 | 201903–201904 | **búsqueda** |
| 201907 | 201903–201905 | **búsqueda** |
| 201908 | 201903–201906 | **confirmación**: la búsqueda no lee su clase |
| 201909 | 201903–201907 | **confirmación**: la búsqueda no lee su clase |

Las etapas 1 a 3 leen la clase solo de los trains de 201906 y 201907 y de esos dos meses. Candado en el código:
`MESES_BUSQUEDA = (201906, 201907)`; pedir cualquier otro mes de validación (201908, 201909), 201910 o un mes de 2020
termina con `PermissionError`, que nombra el mes, antes de leer ningún dato.

**2. Semillas.** Ninguna semilla de H01 es de los brazos de R01 (20261124–20261143), del pool (20261144–20261203) ni de
los brazos de R02 (20261224–20261243) — el código lo comprueba antes de leer datos:

- curvas (etapa 2 y rondas de la elegida): **20261204–20261208** (5);
- cada prueba del estudio: **20261204–20261206** (3, las primeras de esas 5);
- sorteo de la muestra del 10 % y `TPESampler`: **20261204** (no es la semilla de ningún modelo de brazo);
- **los brazos `cf01_m25_hr` y `cf01_m25_hb` usan las 20 semillas nuevas de R02, 20261224–20261243**, las de la fila
  0b. Es la decisión de R02 (§ 39, punto 4): con las 20 del catálogo heredarían el efecto de selección de la fila 0
  (S₀ = +5,41 M). La fila 0b (`cf01_m25_s2`) ya está fabricada en `gs://…/r02/pliegues/` y no se vuelve a fabricar:
  la lectura pareada (descriptiva) de cada brazo es contra ella.

**3. Etapa 1 — curva sin reentrenar (diagnóstico).** Los 60 modelos del pool de `cf01_m25` en los pliegues de 201906
y 201907 (300 rondas): M_d del ensamble de los 60 con los primeros k árboles, **k = 50, 100, 150, 200, 250, 300**. Los
puntajes crudos se suman entre puntos consecutivos de la grilla (`predict(start_iteration=…, num_iteration=…,
raw_score=True)`) y se pasan a probabilidad en cada punto; con `gbdt` sin parada temprana, los primeros k árboles son
el modelo de k rondas. Responde una pregunta: ¿a 300 rondas la suma M_201906 + M_201907 sigue subiendo? No define
ningún brazo ni cambia la referencia. Salida: `resultados/h01_rondas_existentes.json`.

**4. Etapa 2 — curva larga y brazo H1 «más rondas».**

- Receta de `cf01_m25` (hiperparámetros, muestreo de CONTINUA por semilla, peso 4), **3.000 rondas**, train completo de
  los dos pliegues de búsqueda, las 5 semillas de la curva. Un entrenamiento por semilla y pliegue, con las funciones
  de la fábrica (`dataset_binado`, `filas_y_pesos`, `parametros`): son los modelos que la fábrica haría con 3.000
  rondas.
- **Grilla K = (300, 400, 500, 750, 1.000, 1.500, 2.000, 3.000).** Curva por puntajes crudos acumulados, como en la
  etapa 1.
- **k\*** = el k de K que maximiza V(k) = M_201906(k) + M_201907(k) del ensamble de las 5 semillas; si empatan, el
  menor.
- **H1 = `cf01_m25_hr`:** `cf01_m25` con `rondas = k*` en el binario y nada más. **Si k\* = 300 no hay brazo H1** y se
  registra. k\* se escribe en el § 42 y se commitea, con el catálogo derivado, **antes** de fabricar el brazo.
- Salida: `resultados/h01_rondas_largas.json`.

**5. Etapa 3 — búsqueda acotada y brazo H2 «búsqueda».**

*Espacio* (4 hiperparámetros; el resto como `cf01_m25`, con `feature_pre_filter = False` para poder cambiar
`min_data_in_leaf` sobre el mismo `Dataset`):

| Hiperparámetro | Rango | Escala | `cf01_m25` | Abregú |
| --- | --- | --- | --- | --- |
| `learning_rate` | 0,02 – 0,10 | log | 0,05 | 0,042 |
| `num_leaves` | 16 – 255 | log, entero | 63 | 36 |
| `min_data_in_leaf` (en filas del entrenamiento de un modelo del brazo) | 50 – 2.000 | log, entero | 200 | 1.855 |
| `feature_fraction` | 0,2 – 0,8 | lineal | 0,5 | 0,40 |

- **Rondas:** no las propone Optuna. Cada prueba entrena R = min(3.000, 60 / `learning_rate`), redondeado a 100
  (0,05 → 1.200; 0,02 → 3.000; 0,10 → 600) y lee la curva cada 100 rondas (100, 200, …, R).
- **Muestra:** el 10 % de las filas del train de cada pliegue de búsqueda, uniforme y sin reposición, sorteado una vez
  con `numpy.random.default_rng(20261204)` e igual para todas las pruebas; peso 1. El mes de validación va completo.
  *Por qué uniforme y sin pesos aunque el brazo entrene con M25:* el 10 % uniforme conserva la proporción de clases y
  el peso 4 de M25 la restituye, así que las dos ven la misma distribución; difieren en cuántas filas. *Por eso*
  `min_data_in_leaf` se escala: en la muestra vale max(5, round(m · n_muestra / n_receta)), con n_receta = las filas
  con que entrena un modelo del brazo en ese pliegue (todas las bajas + round(0,25 · n_CONTINUA)) — una hoja de m filas
  del brazo equivale a m · n_muestra / n_receta filas de la muestra (≈ 0,39·m).
- **Valor de una prueba:** las 3 semillas de prueba en cada pliegue, ensamble por media; V(k) = M_201906(k) +
  M_201907(k); valor = max_k V(k) y su k (empate: el menor). Se guardan k, V por pliegue, R y los segundos.
- **Estudio:** Optuna (versión fijada en `requirements.txt`, solo para la búsqueda; `pipeline_competencia02` no lo
  importa), `TPESampler(seed=20261204)`, `direction="maximize"`, en un archivo SQLite que se copia al bucket
  (`gs://…/h01/h01_estudio.db`) al terminar cada prueba. Al relanzar, `load_if_exists` sigue desde la última prueba
  terminada; una prueba cortada a mitad se marca fallida y sus parámetros se vuelven a encolar. El muestreador
  relanzado usa la semilla 20261204 + la cantidad de pruebas que ya tiene el estudio (con la misma semilla volvería a
  sortear las configuraciones del comienzo; aclaración del 6-dic, antes de la primera VM). **Dos pruebas iniciales
  encoladas**, en este orden: la de `cf01_m25` (prueba 0) y la de Abregú (prueba 1) (columnas de la tabla).
- **Presupuesto: 60 pruebas terminadas o 4 horas de estudio, lo que ocurra primero.** Las 4 horas son la suma de los
  segundos de las pruebas terminadas, también entre relanzamientos; al cumplirse no empieza otra prueba. Estimación por
  prueba: ≈ 2,5 min típica, 6 min en el peor caso (3.000 rondas, 255 hojas). **No se amplía después de ver
  resultados.**
- **Elección:** la prueba terminada de mayor valor (empate: la de número menor). **Si es la prueba 0 (`cf01_m25`), no
  hay brazo H2** y se registra. Si no, con sus 4 hiperparámetros se repite la etapa 2 (train completo de los pliegues
  de búsqueda con la receta M25, 5 semillas de la curva, R rondas, grilla K ∩ [300, R] más R; k elegido con la misma
  regla): las rondas de la muestra quedan cortas para 10 veces más filas.
- **H2 = `cf01_m25_hb`:** `cf01_m25` con esos 4 hiperparámetros (el `min_data_in_leaf` sin escalar) y esas rondas en
  el binario. Se escribe en el § 42 con el estudio completo versionado (`resultados/h01_busqueda_estudio.json`: todas
  las pruebas, el motivo del final y el sha256 del archivo del estudio) y se commitea **antes** de fabricar el brazo.
  Salidas: `resultados/h01_busqueda_estudio.json` y `resultados/h01_rondas_elegida.json`.

**6. Regla de los brazos de búsqueda: tres condiciones.** H1 y H2 se fabrican con la fábrica en los cuatro pliegues
(20 semillas 20261224–20261243, train completo, receta M25) y se puntúan con `experimentos/r01_pliegues.py
--referencia cf01_m25 --nulo-brazos cf01_m25_s2 --brazos cf01_m25_hr cf01_m25_hb --salida resultados/h01_busqueda.json`.
Con Δ_d = M_d(brazo) − R_d, un brazo **mejora** si

1. S = Σ_d Δ_d > 2·σ_S (los cuatro pliegues; 9,85 M),
2. Δ_d ≥ −2·σ_d en los cuatro pliegues (−6,26, −5,21, −3,88 y −6,42 M), **y**
3. **S_fuera = Δ_201908 + Δ_201909 > 2·σ_fuera**, con σ_fuera el desvío nulo de la suma de esos dos pliegues: el mismo
   pool de 60, los mismos 1.000 sorteos (semilla 20261203) que dan σ_S, restringidos a esos dos pliegues.

Los Δ de 201906 y 201907 se marcan «usados en la búsqueda». El brazo es **adoptable** solo si mejora con las tres y
las filas 0 y 0b siguen dentro de ±2·σ_S. Los dos brazos están declarados en `DE_BUSQUEDA` de
`experimentos/r01_pliegues.py`; un catálogo que dice que sus hiperparámetros salieron de una búsqueda o de una curva
(`hiperparametros_de`) y no está declarado termina la medición con error. `cf01_ld` sigue no elegible (§ 35).

- **σ_fuera se calcula antes de puntuar ningún brazo** (etapa 1, en la misma VM; `resultados/h01_nulo.json`) y se
  escribe en el § 42 y en el punto 9 de esta sección. El ruido recalculado (σ_d, σ_S, R_d) tiene que ser el de
  `resultados/r02_pliegues_etapa1.json`.
- **Una configuración por brazo.** Si un brazo no pasa, no se fabrica la segunda mejor prueba ni otra grilla.
- **Si pasan los dos:** son excluyentes (los dos cambian los hiperparámetros del binario); se adopta el de mayor
  S_fuera y el otro queda registrado como no adoptado. No se mide uno encima del otro.
- **Relación con las variables:** V01 no adoptó nada (§ 38), así que no hay una mejora de variables contra la misma
  referencia que adoptar primero. Si en el futuro un bloque se adopta, la configuración que quede de H01 se vuelve a
  medir encima, como un brazo, contra la referencia nueva y con las tres condiciones, sin repetir la búsqueda.
- **Lectura pareada** (descriptiva, no entra en la regla): M_d(brazo) − M_d(`cf01_m25_s2`), mismas semillas.

**7. Optimismo que queda** (se copia al § 42 con el resultado).

1. Los Δ de 201906 y 201907 de H1 y H2 están sesgados hacia arriba por la selección (el mejor de hasta 60 pruebas y de
   hasta 30 puntos de curva); no se corrige el tamaño del sesgo y por eso la condición 3 no los usa. S y su intervalo
   se informan con esa advertencia.
2. 201908 y 201909 comparten con la búsqueda los meses de train 201903–201905 y los mismos clientes: «no vistos»
   quiere decir que la búsqueda no leyó su clase, no que sean independientes.
3. Si pasan los dos, elegir entre H1 y H2 con S_fuera es una elección entre dos hecha con los meses de confirmación.
4. El espacio, la prueba de Abregú y el tope de 3.000 rondas vienen de la Primera Competencia (2021), no de los meses de
   validación; `cf01` (y con él `cf01_m25`) sí se diseñó mirando 201908 y 201909, y M25 se adoptó por su S en los
   cuatro pliegues (§ 36, § 40).
5. Los pliegues de búsqueda entrenan con 2 y 3 meses y el catálogo con 4: lo elegido puede no ser lo mejor para 4. La
   condición 3 lo mide en los pliegues de 4 y 5 meses.
6. La búsqueda entrena con una muestra uniforme del 10 % y los brazos con M25 (todas las bajas y el 25 % de las
   CONTINUA): la escala de `min_data_in_leaf` es una equivalencia por cantidad de filas, no una igualdad. Si engaña,
   el brazo sale peor y la confirmación lo rechaza; no puede producir una mejora falsa.
7. La regla mide solo ruido de semillas (y del sorteo de filas de M25), no de meses (§ 35).

**8. Error de la familia.** Sin efecto, cada brazo cumple la condición 1 a lo sumo el 0,7 % de las veces (§ 35, 39),
y menos con la 3; los dos brazos, ≤ 1,4 %. Contra la misma referencia (`cf01_m25`) se midieron antes los dos brazos de
R02 (§ 40): con los de H01, ≤ 2,9 % (cota de la unión). V01 se midió contra `cf01`, otra referencia.

**9. Efecto detectable** (`evaluacion.pliegues.potencia`: solo ruido del pool, sin el veto; con el σ_S de R02).

- **Condición 1** (cuatro pliegues, σ_S = 4,93 M): 50 % de potencia con δ = 0,50·σ_S = **2,46 M por mes**; 80 % con
  δ = 0,67·σ_S = **3,31 M**; 90 % con 0,76·σ_S = 3,75 M. Potencia para +5 M por mes: **99 %**; para +10 M: ≈ 100 %.
  (Los recalcula `pruebas/test_h01.py` desde `resultados/r02_pliegues_etapa1.json`.)
- **Condición 3** (dos pliegues): `potencia(δ, σ_fuera, pliegues=2)`. 50 % con δ = 1,00·σ_fuera; 80 % con
  δ = 1,34·σ_fuera; 90 % con 1,52·σ_fuera. **σ_fuera = 4,01 M** (tarea 7.1, 7-dic, `resultados/h01_nulo.json`:
  `sigma_confirmacion` = 4.012.234, del mismo sorteo que σ_S = 4,93 M; escrito antes de fabricar ningún brazo): el
  80 % pide δ ≈ 5,4 M por mes; potencia para +5 M por mes: **73 %**; para +10 M: ≈ 100 %. La etapa 1
  (`resultados/h01_rondas_existentes.json`) da V(k) = M_201906 + M_201907 de 506,36 M con 50 árboles, 518,84 M con
  100 y 200, y 520,48 M con 300: **a 300 rondas la suma todavía sube** (+0,59 M de 250 a 300). Antes de medir, como guía: si 201908 y 201909 fueran independientes, σ_fuera ≈ √(1,94² + 3,21²) = 3,75 M, y el 80 % pediría
  δ ≈ 5,0 M por mes (potencia para +5 M ≈ 79 %): **un efecto ≈ 50 % mayor que el que detecta la condición 1**. Es el
  precio de buscar.

**10. Qué se espera.** Que pase, a lo sumo, H1. En autoresearch lo que sumó fue elegir la cantidad de árboles con
validación temporal (377 → 700: +2,55 M) y no una búsqueda al azar; en la Primera Competencia, 2.000 rondas contra
1.000 dieron +6,8 en el privado. Con 300 rondas y lr 0,05 es plausible que la curva siga subiendo. Del estudio se
espera poco: TPE con 3 semillas y dos meses persigue ruido, y la muestra es una hipótesis.

**11. Tiempo de la corrida mensual.** El peor caso del espacio (20 modelos de 3.000 árboles de 255 hojas) se estima en
≈ 220 s de inferencia del binario contra 17 s: un mes de ≈ 340 s, sobran ≈ 560 s de los 900. Con un brazo adoptado se
fabrica el catálogo completo y se corre `scripts/control_de_tiempo.py --limite 900` en 202001 y 202006; si no entra,
no se adopta. Es una medición de tiempo: no elige nada.

**12. Etapas en la VM y presupuesto** (`scripts/h01_vm.sh`; `n2-highmem-8` nuevas, STANDARD; se borran al terminar y
se anotan en `docs/nube.md`). Las tres primeras no dependen entre sí y corren en paralelo (≈ 15 min de preparación
desde el crudo en cada una):

| Paso | Acción de `scripts/h01_vm.sh` | VMs | VM-hora (estimada) |
| --- | --- | --- | --- |
| Etapa 1 y σ_fuera (antes de cualquier brazo) | `rondas-existentes`, después `sigma-fuera` | 1 | ≈ 1,25 |
| Etapa 2: curva larga y k\* | `rondas-largas` | 1 | ≈ 1,25 |
| Etapa 3: estudio (tope 4 h) y rondas de la elegida | `buscar`, después `rondas-elegida` | 1 | ≈ 5,5 |
| Fabricar H1 y H2 en los cuatro pliegues (M25: ≈ 41 min por brazo cada 300 rondas, una VM por brazo) | `brazos <catálogo>` | 1–2 | 0,7 – 14 |
| Evaluación (tres condiciones) | `evaluar cf01_m25_hr cf01_m25_hb` | (una de ellas) | ≈ 1 |
| Si se adopta: catálogo completo y control de tiempo | (otro paso) | 1 | ≈ 2 |

Total sin adopción: **≈ 10 a 24 VM-hora (≈ US$ 6 a 13)**; **tope declarado: 30 VM-hora**. Hasta 4 VMs a la vez.
Reloj: ≈ 5 h 45 min para las etapas 1 a 3 (manda el estudio) y, después, entre ≈ 1 y 7 h para los brazos según k\*.

**Limitaciones conocidas de antemano:** las del punto 7, y además que es la cuarta lectura de 201908 y 201909 (§ 27–34,
R01, R02 y ahora) y la tercera de 201906 y 201907 (R01, R02 y la búsqueda): «confirmación» quiere decir que la búsqueda
no los usó para elegir, no que nadie los haya mirado nunca.

## 42. Resultados de H01

### Etapa 1 (7-dic): curva del pool sin reentrenar y σ_fuera, antes de cualquier brazo

`resultados/h01_rondas_existentes.json` y `resultados/h01_nulo.json` (VM `dmeyf-vm-h01-e1`, ≈ 20 min). V(k) =
M_201906(k) + M_201907(k) del ensamble de las 60 semillas del pool de `cf01_m25`: 506,36 M (50), 518,84 M (100),
518,72 M (150), 518,84 M (200), 519,89 M (250) y 520,48 M (300). **A 300 rondas la suma todavía sube**, poco (+0,59 M
de 250 a 300). σ_fuera = 4,01 M, con σ_S = 4,93 M del mismo sorteo (el de R02, que la VM reprodujo); potencia de la
condición 3 para +5 M por mes: 73 % (§ 41, punto 9).

### Etapa 2 (7-dic): curva larga y brazo H1

`resultados/h01_rondas_largas.json` (VM `dmeyf-vm-h01-e2`, ≈ 30 min): la receta de `cf01_m25`, 5 semillas
(20261204–20261208), 3.000 rondas, train completo de los pliegues de búsqueda.

| k | 300 | 400 | 500 | 750 | 1.000 | 1.500 | 2.000 | 3.000 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M_201906 (M) | 224,01 | 223,71 | 222,38 | 219,06 | 217,89 | 216,43 | 215,27 | 212,72 |
| M_201907 (M) | 286,23 | 287,43 | 287,37 | 286,58 | 284,61 | 287,04 | 287,57 | 281,56 |
| V(k) (M) | 510,24 | **511,14** | 509,75 | 505,63 | 502,50 | 503,47 | 502,84 | 494,28 |

**k\* = 400**: hay brazo H1, **`cf01_m25_hr` = `cf01_m25` con 400 rondas en el binario** y nada más (las 20 semillas
nuevas de R02, `hiperparametros_de` en el catálogo; el multiclase sin cambios). Escrito y commiteado con
`catalogo/estrategias_cf01_m25_hr.json` antes de fabricarlo.

Lectura (descriptiva, no cambia la regla): la ventaja de 400 sobre 300 es +0,90 M con 5 semillas, muy por debajo de
σ_S; después la curva baja (−15,96 M a 3.000 rondas, sobre todo en 201906). Lo esperable es que H1 no pase la regla;
lo que la curva sí descarta es «más rondas» en el sentido de la Primera Competencia (1.000–2.000): con la tasa de
aprendizaje de `cf01_m25`, más de 400 rondas pierde (500 ya queda debajo de 300).

### Etapa 3 (7-dic): búsqueda y brazo H2

`resultados/h01_busqueda_estudio.json` (VM `dmeyf-vm-h01-e3`): **60 pruebas terminadas** (final por el tope de pruebas;
2 h 9 min de estudio, por debajo del tope de 4 h), sin cortes ni relanzamientos. Valor de una prueba (3 semillas,
muestra del 10 %, máximo de la curva): la prueba 0, la receta de `cf01_m25`, 439,03 M; la de Abregú (prueba 1),
458,92 M (tercera). Las cinco mejores: 34 (459,70 M), 21 (459,57 M), 1 (458,92 M), 23 (458,63 M) y 49 (457,77 M):
la diferencia entre la primera y la quinta es de 1,9 M; el ruido del valor de una prueba (3 semillas, muestra del
10 %) no se midió, así que no se puede decir que la elegida sea mejor que las otras cuatro: probablemente es una de
varias equivalentes, como preveía el § 41.

**Elegida: la prueba 34**: `learning_rate` 0,0481, `num_leaves` 114, `min_data_in_leaf` 1.202 (en filas de la receta
M25), `feature_fraction` 0,457; R = 1.200. Sus rondas con el train completo (`resultados/h01_rondas_elegida.json`,
5 semillas 20261204–20261208):

| k | 300 | 400 | 500 | 750 | 1.000 | 1.200 |
| --- | --- | --- | --- | --- | --- | --- |
| M_201906 (M) | 229,47 | 227,59 | 226,67 | 226,14 | 223,44 | 221,78 |
| M_201907 (M) | 289,56 | 289,79 | 287,76 | 283,40 | 279,94 | 277,71 |
| V(k) (M) | **519,03** | 517,37 | 514,43 | 509,53 | 503,38 | 499,49 |

**k\* = 300**: hay brazo H2, **`cf01_m25_hb` = `cf01_m25` con los cuatro hiperparámetros de la prueba 34 y 300
rondas en el binario** (las 20 semillas nuevas de R02; el multiclase sin cambios). Escrito y commiteado con
`catalogo/estrategias_cf01_m25_hb.json` antes de fabricarlo.

Lectura (descriptiva): con las mismas 5 semillas, V(300) de la elegida supera al de la receta en la etapa 2 por
+8,79 M (519,03 contra 510,24), pero esos dos pliegues son los que eligieron: esa diferencia incluye entero el sesgo
de selección.

### Confirmación (7-dic): los dos brazos en los cuatro pliegues

Respaldo: `resultados/h01_busqueda.json` (copia de `gs://…/h01/h01_busqueda.json`; evaluación de 11:12 a 11:22 UTC,
573,1 s). Corrida: dos `n2-highmem-8` nuevas sobre la rama (PR #50, revisado antes de las VMs), una por brazo:
`dmeyf-vm-h01-hr` fabricó `cf01_m25_hr` en los cuatro pliegues (≈ 45 min) y corrió `bash scripts/h01_vm.sh evaluar
cf01_m25_hr cf01_m25_hb`; `dmeyf-vm-h01-hb` fabricó `cf01_m25_hb`. Modelos en `gs://…/h01/pliegues/<mes>/<catálogo>/`;
las dos borradas (`docs/nube.md`). **Ningún número de un brazo se miró antes de esta corrida.**

*Nota del 7-dic (revisión posterior) sobre el orden.* Los rebases de la rama cambiaron las fechas de commit (el
commit de los catálogos, 0b325f4, tiene fecha de commit 08:53 −03), así que el orden no se prueba con ellas. Lo que se
comprobó: las fechas de autor del protocolo (6-dic 21:58 −03 y la aclaración de 23:28 −03, 02:28 UTC del 7-dic) son
anteriores a la etapa 1 (terminada 02:43 UTC); cada catálogo lleva el sha256 de los resultados de los que sale
(`h01_rondas_largas.json`; `h01_busqueda_estudio.json` y `h01_rondas_elegida.json`), iguales a los versionados, y su
`creado` (00:09:40 y 02:09:22 −03, 03:09 y 05:09 UTC) es posterior al fin de la etapa 2 (03:04:44 UTC) y de las
rondas de la elegida (05:05:36 UTC). Lo que no se puede comprobar con git: el commit de los catálogos tiene fecha de
autor 07:23 −03 (10:23 UTC) y las VMs de los brazos se crearon ≈ 10:20 UTC (`docs/nube.md`); que el commit haya
precedido a la fabricación se apoya en que las VMs clonan la rama, no en una fecha. (`inicio_utc` de los JSON se
escribe al armar el resumen: es la hora de fin.)

**Controles: cumplidos.** El ruido y la referencia son los de la etapa 1 de R02 (`nulo_igual_a_la_etapa_1`: σ_S =
4,93 M) y σ_fuera el de la etapa 1 de H01 (`sigma_confirmacion_igual_a_h01`: 4,01 M); la métrica de `cf01_m25` es la
de R01 (`igual_a_la_medicion_anterior`); 60 huellas de filas distintas de 60 en los cuatro pliegues; semillas del
protocolo. Fila 0 (`cf01_m25`): +5,41 M; fila 0b (`cf01_m25_s2`): +0,50 M, las dos dentro de ±9,85 M. Regla (§ 41,
punto 6): 1) S > 9,85 M; 2) vetos en −6,26, −5,21, −3,88 y −6,42 M; 3) S_fuera = Δ_201908 + Δ_201909 > 2·σ_fuera =
8,02 M. Los Δ de 201906 y 201907 son «usados en la búsqueda».

| Brazo | Δ 201906 (búsqueda) | Δ 201907 (búsqueda) | Δ 201908 | Δ 201909 | S | Intervalo (S ± 2·σ_S) | S_fuera | Condiciones 1 / 2 / 3 | Pareada contra la fila 0b | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cf01_m25_hr` (H1: 400 rondas) | +0,47 M | −1,66 M | +2,00 M | −1,90 M | −1,09 M | −10,95 M a +8,76 M | +0,10 M | no / sí / no | −1,59 M | **no mejora** |
| `cf01_m25_hb` (H2: prueba 34, 300 rondas) | −0,84 M | +2,68 M | +0,24 M | +0,54 M | +2,63 M | −7,23 M a +12,48 M | +0,78 M | no / sí / no | +2,13 M | **no mejora** |

Ningún pliegue veta (el Δ más bajo es −1,90 M, −0,59·σ_d en 201909). Los intervalos de S_fuera (±2·σ_fuera) van de
−7,93 M a +8,12 M (`cf01_m25_hr`) y de −7,24 M a +8,81 M (`cf01_m25_hb`): los dos contienen el cero.

**Decisión (regla del § 41, punto 6): ningún brazo se adopta.** La referencia sigue siendo `cf01_m25` con sus
hiperparámetros (lr 0,05, 63 hojas, `min_data_in_leaf` 200, `feature_fraction` 0,5, 300 rondas). No se fabrica el
catálogo completo, no se mide el tiempo (§ 41, punto 11) y H01 no mueve la etiqueta de la clase. Por el punto 6, no se
fabrica la segunda mejor prueba ni otra grilla. Es compatible con lo esperado (§ 41, punto 10: que pase, a lo sumo,
H1).

**Lectura crítica (descriptiva, posterior al resultado; no cambia la decisión).**

- **La ventaja de la búsqueda es consistente con sesgo de selección.** En la etapa 3 la elegida le sacaba +8,79 M en
  201906 y 201907 a la receta de la etapa 2 (las mismas 5 semillas, 20261204–20261208). La confirmación compara contra
  otra cosa, la referencia del pool (R_d): ahí, con 20 semillas y el train completo, en esos mismos pliegues queda en
  −0,84 y +2,68 M (+1,84 M), y en los de confirmación en +0,78 M. La lectura con las mismas semillas (`cf01_m25_hb` −
  fila 0b, 20261224–20261243) da en los pliegues de búsqueda −1,33 y +5,14 M (+3,81 M) y en los de confirmación
  −2,42 y +0,74 M (−1,68 M). La caída de +8,79 M a +3,81 M en los pliegues que eligieron, y a menos de cero en los
  que no, es lo que se espera del sesgo de selección y del ruido de 3 a 5 semillas (lo que la condición 3 estaba
  para separar), pero no lo demuestra; S, que suma también los pliegues de búsqueda, tampoco llega.
- **El valor de la muestra favoreció configuraciones que se saturan pronto.** En 36 de las 60 pruebas (entre ellas
  las seis mejores y la 34) el máximo de la curva en la muestra del 10 % está en k = 100, el borde inferior de la
  grilla; las cinco mejores tienen `min_data_in_leaf` ≥ 962, y la prueba 0 (la receta de `cf01_m25`) tiene su
  máximo en k = 400. Es consistente con la limitación 6 del § 41: lo que la muestra premia no se traslada al train
  completo.
- **Más de 300 rondas no ayuda con esta tasa de aprendizaje.** H1 queda en −1,09 M (+0,10 M fuera de la búsqueda), y
  la curva de la etapa 2 baja después de 400. La ganancia de autoresearch y de la Primera con más árboles no se repite
  acá: `cf01_m25` ya está cerca del máximo de su curva.
- **La pareada contra la fila 0b dice lo mismo** (−1,59 y +2,13 M): no es un efecto de las semillas de los brazos.
- **Lo que no dice:** los pliegues entrenan con 2 a 5 meses; los hiperparámetros que escalan con la cantidad de datos
  (rondas, `min_data_in_leaf`) podrían comportarse distinto con ventanas de train más largas. Un cambio posterior (un
  quinto pliegue con 201910 y ventanas más largas) vuelve a juzgar los dos brazos; hasta entonces, «no mejora en 2019
  con estos pliegues». *Nota del 7-dic, posterior:* cuando se escribió esto, 201910 estaba bloqueado («Meses» de
  `CLAUDE.md`); el quinto pliegue pasó a ser la decisión del 7-dic con el cambio `todos-los-meses`, que es donde se
  vuelve a juzgar.
- El optimismo del § 41, punto 7, queda como se escribió: todos esos sesgos van hacia arriba, y el resultado no pasa
  igual.

## 43. S01 — respaldo sin historia (protocolo, escrito antes de calcular)

Rama `agustina/modelo-de-respaldo` (cambio de OpenSpec `modelo-de-respaldo`; decisión de qué hace el respaldo en
`design.md`, decisión 1). Los § 41 y § 42 son de otra medición, en otra rama. Código: `catalogo.predictores_de`
(variables por estrategia), brazos `cf01_m25_sh` y `cf01_m25_shr`, `experimentos/r01_pliegues.py` (meses sanos;
resumen `resultados/s01_sanos.json`), `experimentos/s01_respaldo.py` (meses rotos; `resultados/s01_rotos.json`),
`scripts/s01_vm.sh`, `scripts/verificar_s01.py`. **Este protocolo se commitea antes que el código que mide; ninguna VM
se crea y ningún número de un brazo se calcula hasta que el código esté revisado.** Los resultados van al § 44.

**Pregunta.** Un modelo sin historia (sin lags ni deltas) no arrastra a M+1 ni a M+2 una variable rota en M. ¿Cuánto
pierde en meses sanos contra `cf01_m25`, y salva algo cuando se rompen muchas variables, con el tratamiento «último
valor» que la corrida ya aplica? Con la decisión (b) del design, el respaldo **nunca cambia la salida**: la medición
decide solo si se agrega como tercera estrategia que se puntúa y se muestra.

**1. Brazos (solo el binario; declarados antes de fabricar).**

| Brazo | Variables | Cuántas |
| --- | --- | --- |
| `cf01_m25_sh` | las del mes: las 760 de la clase sin las terminadas en `_lag1`, `_delta1`, `_lag2` y `_delta2` | 152 variables |
| `cf01_m25_shr` | las del mes sin las 10 que la detección marcó rotas en 201901–201905 | 142 variables |

- Las 10 excluidas de `cf01_m25_shr` (`resultados/c01_calidad_2019.json`, `rotas_por_mes` hasta 201905, el mes
  anterior al primer validado: ningún pliegue elige la lista con su futuro): `Visa_Finiciomora`,
  `ccomisiones_otras`, `ctarjeta_visa_debitos_automaticos`, `mactivos_margen`, `mcomisiones`, `mcomisiones_otras`,
  `mpasivos_margen`, `mrentabilidad`, `mrentabilidad_annual` y `mttarjeta_visa_debitos_automaticos`. Las rotas solo
  en 201910 no entran (mes bloqueado).
- **Todo lo demás es `cf01_m25_s2`** (la fila 0b de R02): muestreo de CONTINUA f = 0,25 con peso 4, tratamiento
  «último valor», hiperparámetros, 300 rondas, y las **20 semillas 20261224–20261243**. Con la misma semilla, la
  muestra de CONTINUA es la misma (depende de la clase y la semilla, § 39 punto 2): contra la fila 0b, cada brazo
  cambia **solo las variables**.
- Train por pliegue: el del § 35 (201903 … d − 2). Los cuatro pliegues se fabrican (no hay modelos publicados); el de
  201908 tiene el train del catálogo (201903–201906).

**2. Referencia, ruido y regla.** Los del § 39 sin cambios: referencia `cf01_m25` con el pool de 60 semillas
(20261144–20261203) de `gs://…/r02/pliegues/<mes>/cf01_m25/`, fila 0b `cf01_m25_s2` de la misma carpeta (no se
fabrica nada de la referencia), banda 2,0–3,5 %, ensambles de 20, 1.000 sorteos con semilla 20261203, K = 2. Un brazo
**cumple la regla** en un escenario si S > 2·σ_S y Δ_d ≥ −2·σ_d en los cuatro pliegues, con R_d, σ_d y σ_S de ese
escenario. Lectura pareada, descriptiva: brazo − fila 0b, por pliegue y sumada.

**3. Meses sanos** (`s01_vm.sh evaluar` = `r01_pliegues` con `--referencia cf01_m25 --nulo-brazos cf01_m25_s2`): la
medición de siempre, con R_d, σ_d y σ_S de la etapa 1 de R02 (§ 40: σ_S = 4,93 M, umbral 9,85 M). **Lo que se lee
acá es cuánto pierde el respaldo** (S e intervalo S ± 2·σ_S), no si mejora.

**4. Meses rotos** (`s01_vm.sh inyectar` = `experimentos/s01_respaldo.py`). Escenario = un patrón en cero para todos
los clientes de un mes, como en C02 (§ 23):

- **Patrones**, los de C02 tal como quedaron en `resultados/c02_tratamiento.json`: `real` (las 7 de rentabilidad,
  comisiones y márgenes de 201905), `n9`, `n20` y `n40` (9, 20 y 40 variables al azar, anidadas).
- **Casos**: el mes roto es el validado d (`_d`) o el anterior, d − 1 (`_d-1`: lo que arrastran los lags). Nunca un
  mes de train (el último es d − 2); el código lo comprueba. En el pliegue de 201906, d − 1 = 201905, que ya tiene
  rotas las 7 de `real`.
- 8 escenarios más `limpio` (sin inyectar). En cada escenario y pliegue, las variables de d se calculan **como la
  corrida** (`fabrica.vista_features` con `inyectar`): la detección de `calidad.py` marca lo que ve, el tratamiento
  del manifiesto («último valor») lo trata, y la historia se corta en d. Se anota, por escenario y pliegue, qué
  inyectadas no detectó y si la corrida habría marcado el mes como degradado (más de 10 rotas).
- Bajo cada escenario se puntúan el pool de 60 (R_d, σ_d y σ_S **de ese escenario**: el ruido con la misma rotura),
  la fila 0b y los dos brazos.
- **Un brazo salva en un escenario** si cumple la regla ahí y la fila 0b queda dentro de ±2·σ_S de ese escenario.
- **Costo de la rotura** (descriptivo): Σ_d [R_d(escenario) − R_d(limpio)], cuánto pierde la referencia tratada.

**5. Regla de entrada** (una sola, escrita antes de calcular). Escenarios decisivos: **`n20_d` y `n40_d`** (20 y 40
variables rotas en el mes validado: los que la corrida marca degradados; con la decisión (b), son los meses en que el
reporte muestra al respaldo).

1. Un brazo **entra** si salva en `n20_d` o en `n40_d`.
2. Si entran los dos, entra el de **mayor S en meses sanos** (el que menos pierde donde se lo ve todos los meses).
3. Si no entra ninguno, no se agrega respaldo: el catálogo sigue siendo `cf01_m25` y `cf01_m25_rs` no se registra.

Los otros seis escenarios y la lectura pareada se informan y no deciden. **Por qué esos dos:** con (b) el respaldo
importa en los meses degradados; `real` (7) y `n9` (9) no llegan al límite de 10, y los casos d − 1 miden el arrastre
de los lags, que el tratamiento ya reemplaza por el último valor sano. Entrar no cambia la ganancia de la salida: la
regla pide que el respaldo, en un mes degradado, ordene mejor que la recomendada más allá del ruido de semillas.

**6. Error de la familia.** Sin efecto y solo con ruido de semillas, un brazo cumple la condición 1 en un escenario el
0,72 % de las veces (§ 35); 2 brazos × 2 escenarios decisivos: a lo sumo 2,9 % (cota de la unión). Los escenarios
comparten pliegues y la rotura de 20 está dentro de la de 40: no son independientes.

**7. Potencia.** En meses sanos, la del § 40 (σ_S = 4,93 M): +2,5 M por mes pasa el 51 % de las veces; +5 M, el 99 %.
En los escenarios rotos σ_S se recalcula con el pool roto y se informa con la potencia de cada uno en el § 44.

**8. Qué se espera.** Que el respaldo pierda en meses sanos (los lags y deltas son parte de lo que ordena: ninguna
medición de la 1 ni de este repo los sacó sin perder), y que **no entre**: con «último valor», C02 midió que el
catálogo tratado pierde poco con 40 variables rotas, y la recomendada recibe en el mes roto el mismo valor tratado que
el respaldo. `cf01_m25_shr` es inmune a `real` por construcción (no tiene esas 7 variables): su lectura en `real_d` es
la esperable, no una prueba.

**9. Controles** (la medición termina con error si alguno falla):

- **sin inyectar, lo ya escrito:** el ruido y la referencia del escenario `limpio` son los de
  `resultados/r02_pliegues_etapa1.json`; la métrica de la fila 0b, la de `resultados/r02_pliegues.json`; la de cada
  brazo, la de `resultados/s01_sanos.json` (por eso los meses sanos se miden antes);
- **mismas filas:** en los cuatro pliegues, cada modelo de cada brazo tiene la huella de filas del modelo de la fila
  0b con su semilla (informes de la fábrica);
- **semillas:** las de la fila 0b en los brazos, las del protocolo en el pool, en los cuatro pliegues;
- **variables:** cada modelo de un brazo tiene exactamente los nombres de su lista (`predictores_de`, con su huella);
- **meses:** el mes roto es d o d − 1, nunca de train; la historia se lee hasta d; 201910 no se lee.

**10. Etapas** (`scripts/s01_vm.sh`; `n2-highmem-8` STANDARD; tiempos estimados, se anotan los reales):

0. Antes de crear ninguna VM: código revisado (PR en borrador), pruebas de GitHub Actions en verde y la rama pusheada.
1. **Brazos:** 2 VMs en paralelo, `brazos cf01_m25_sh` y `brazos cf01_m25_shr` (la cadena desde el crudo y 80
   modelos de 152 o 142 variables cada una; ≈ 35 min). La de `cf01_m25_shr` se borra al terminar.
2. **Medición:** en la de `cf01_m25_sh`, `evaluar` (meses sanos, ≈ 15 min) y después `inyectar` (9 escenarios × 4
   pliegues: variables del mes y 140 modelos cada uno, más los sorteos del ruido; ≈ 1 h 30 min).

Total, con ≈ 12 min de creación por VM: **≈ 4 VM-hora (≈ US$ 2,2) y ≈ 2 h 30 min de reloj.** Si entra un brazo
(tarea 8 del cambio): 1 VM ≈ 1 h para fabricar `cf01_m25_rs` y medir su tiempo en 202006.

**Limitaciones conocidas de antemano:**

- **La rotura es simulada:** todos los clientes en cero, como en C02. La de 2020 (202006: 30 a 47 variables) no se
  puede usar para elegir; si es de otra forma, esta medición no la representa.
- **El tratamiento le da al respaldo un valor del mes anterior** en las variables rotas del mes: el respaldo es inmune
  a lo que arrastran lags y deltas, no a la rotura del mes mismo.
- **Es la cuarta lectura de 201908 y 201909 y la tercera de 201906 y 201907.** Los patrones de C02 se armaron antes y
  no se tocan; la regla, los brazos y la lista de `cf01_m25_shr` se fijan acá.
- **σ mide semillas y filas, no meses**; los cuatro pliegues comparten train; los brazos comparten semillas y filas
  con la fila 0b (se mueven juntos: la fila 0b está para verlo).
- **La decisión es sobre el binario**: el multiclase alternativo conserva su historia.
- **Entrar no dice que convenga cambiar la salida** en un mes degradado: eso sería otra decisión (opción (a)), con otra
  medición declarada.

## 44. Resultados de S01

Respaldo: `resultados/s01_sanos.json` (meses sanos, `r01_pliegues`, 523,0 s) y `resultados/s01_rotos.json` (meses
rotos, `s01_respaldo`, 4.753,8 s), los dos del 7-dic (UTC). Corrida: dos `n2-highmem-8` nuevas sobre el commit del
código revisado (PR #51), una por brazo (`scripts/s01_vm.sh brazos`), y las dos mediciones después (`docs/nube.md`).
**Ningún número de un brazo se miró antes de esta corrida.**

*Nota del 7-dic (revisión posterior).* Las dos mediciones (`evaluar` e `inyectar`) corrieron en la VM de
`cf01_m25_shr`, no en la de `cf01_m25_sh` como decía el § 43, punto 10.2; las dos VMs tenían el mismo código y
leían los mismos modelos del bucket, así que no cambia ningún resultado. Sobre el orden: los rebases cambiaron las
fechas de commit (el del protocolo, 372586f, tiene fecha de commit 7-dic 07:32 −03), así que el orden se apoya en
las fechas de autor y en el grafo: el protocolo (6-dic 23:24:04 −03, 02:24 UTC) es padre del commit del código
(308101b, 23:28:03 −03), y los dos son anteriores al fin de la medición de meses sanos (03:38:00 UTC; `inicio_utc`
de los JSON es la hora de fin) y a la de meses rotos (03:38:03 UTC + 4.753,8 s).

**Controles: cumplidos.** Meses sanos: el ruido y la referencia son los de la etapa 1 de R02
(`nulo_igual_a_la_etapa_1`), la métrica de `cf01_m25` es la de R01 (`igual_a_la_medicion_anterior`), 60 huellas de
filas distintas de 60 en los cuatro pliegues, semillas del protocolo. Meses rotos: sin inyectar, el ruido es el de la
etapa 1 de R02, la fila 0b la de R02 y los brazos los de `s01_sanos.json`; cada brazo sorteó las mismas filas que la
fila 0b en los cuatro pliegues. Fila 0 (`cf01_m25`): +5,41 M; fila 0b (`cf01_m25_s2`): +0,50 M, dentro de ±9,85 M,
y dentro de ±2·σ_S en los nueve escenarios.

**Por escenario** (σ_S, la fila 0b y el costo de la rotura para la referencia, Σ_d [R_d(escenario) − R_d(limpio)]).
Detección: rotas que marca la corrida en el mes roto (d o d − 1) en los pliegues 201906, 201907, 201908 y 201909, y
cuántas de las inyectadas no ve; «degradado» se refiere a la corrida de ese mes roto.

| Escenario | σ_S | Fila 0b | Costo de la rotura | Rotas detectadas por pliegue | Degradado | Potencia para +5 M por mes |
| --- | --- | --- | --- | --- | --- | --- |
| `limpio` | 4,93 M | +0,50 M | — | — | — | 99 % |
| `real_d` | 6,21 M | −0,00 M | −20,88 M | 8, 9, 7, 8 (todas las inyectadas) | 0 de 4 | 93 % |
| `real_d-1` | 4,74 M | +1,24 M | +0,45 M | 7, 8, 9, 7 | 0 de 4 | 100 % |
| `n9_d` | 5,94 M | +0,01 M | −22,56 M | 10, 11, 9, 10 | 1 de 4 | 95 % |
| `n9_d-1` | 4,76 M | −1,37 M | +1,23 M | 15, 10, 11, 9 | 2 de 4 | 100 % |
| `n20_d` | 6,28 M | −0,19 M | −83,87 M | 21, 22, 20, 21 | 4 de 4 | 93 % |
| `n20_d-1` | 5,00 M | −1,38 M | −9,22 M | 26, 21, 22, 20 | 4 de 4 | 99 % |
| `n40_d` | 6,96 M | +0,74 M | −123,66 M | 37, 39, 38, 37 (3, 3, 2 y 3 sin detectar) | 4 de 4 | 86 % |
| `n40_d-1` | 4,83 M | −1,98 M | −11,90 M | 43, 37, 39, 38 (2, 3, 3 y 2 sin detectar) | 4 de 4 | 100 % |

**Por brazo y escenario** (Δ_d contra la referencia de ese escenario; S; intervalo ±2·σ_S; lectura pareada contra la
fila 0b, descriptiva). En todos los renglones los cuatro pliegues vetan (Δ_d < −2·σ_d).

| Escenario | Brazo | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S | ±2·σ_S | Contra la fila 0b | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `limpio` | `cf01_m25_sh` | −24,07 M | −14,96 M | −10,81 M | −20,55 M | −70,39 M | ±9,85 M | −70,89 M | no salva |
| `limpio` | `cf01_m25_shr` | −28,92 M | −13,60 M | −21,27 M | −21,79 M | −85,59 M | ±9,85 M | −86,09 M | no salva |
| `real_d` | `cf01_m25_sh` | −16,82 M | −12,30 M | −7,05 M | −19,66 M | −55,83 M | ±12,41 M | −55,83 M | no salva |
| `real_d` | `cf01_m25_shr` | −17,46 M | −11,73 M | −19,60 M | −15,92 M | −64,71 M | ±12,41 M | −64,71 M | no salva |
| `real_d-1` | `cf01_m25_sh` | −24,07 M | −14,56 M | −11,47 M | −20,74 M | −70,84 M | ±9,48 M | −72,08 M | no salva |
| `real_d-1` | `cf01_m25_shr` | −28,92 M | −13,20 M | −21,93 M | −21,99 M | −86,04 M | ±9,48 M | −87,28 M | no salva |
| `n9_d` | `cf01_m25_sh` | −20,19 M | −14,07 M | −11,52 M | −15,12 M | −60,90 M | ±11,88 M | −60,91 M | no salva |
| `n9_d` | `cf01_m25_shr` | −24,60 M | −15,78 M | −20,36 M | −14,19 M | −74,93 M | ±11,88 M | −74,94 M | no salva |
| `n9_d-1` | `cf01_m25_sh` | −24,17 M | −16,03 M | −10,82 M | −20,61 M | −71,62 M | ±9,53 M | −70,25 M | no salva |
| `n9_d-1` | `cf01_m25_shr` | −29,02 M | −14,67 M | −21,28 M | −21,85 M | −86,82 M | ±9,53 M | −85,45 M | no salva |
| `n20_d` | `cf01_m25_sh` | −8,36 M | −20,96 M | −7,48 M | −21,75 M | −58,56 M | ±12,56 M | −58,37 M | no salva |
| `n20_d` | `cf01_m25_shr` | −15,03 M | −23,49 M | −19,30 M | −17,76 M | −75,58 M | ±12,56 M | −75,39 M | no salva |
| `n20_d-1` | `cf01_m25_sh` | −24,89 M | −13,11 M | −6,91 M | −16,26 M | −61,18 M | ±10,00 M | −59,80 M | no salva |
| `n20_d-1` | `cf01_m25_shr` | −29,74 M | −11,76 M | −17,37 M | −17,50 M | −76,37 M | ±10,00 M | −75,00 M | no salva |
| `n40_d` | `cf01_m25_sh` | −17,64 M | −28,09 M | −27,03 M | −27,61 M | −100,37 M | ±13,93 M | −101,11 M | no salva |
| `n40_d` | `cf01_m25_shr` | −25,26 M | −29,07 M | −36,00 M | −40,50 M | −130,83 M | ±13,93 M | −131,56 M | no salva |
| `n40_d-1` | `cf01_m25_sh` | −25,87 M | −12,78 M | −7,49 M | −16,66 M | −62,80 M | ±9,67 M | −60,81 M | no salva |
| `n40_d-1` | `cf01_m25_shr` | −29,03 M | −11,42 M | −17,95 M | −15,28 M | −73,68 M | ±9,67 M | −71,70 M | no salva |

**Decisión (regla del § 43, punto 5): no entra ningún respaldo.** Ningún brazo salva en `n20_d` ni en `n40_d` (ni en
ningún otro escenario): «ningún brazo salva con 20 ni con 40 variables rotas en el mes validado». El catálogo sigue
siendo `cf01_m25`, `cf01_m25_rs` no se registra y no se fabrica ni se mide su tiempo. Era lo esperado (§ 43, punto 8).

- **Meses sanos:** sin historia se pierde −70,39 M (`cf01_m25_sh`, ≈ −17,6 M por mes) y sin historia ni las 10 rotas,
  −85,59 M (`cf01_m25_shr`): los dos con los cuatro pliegues muy por debajo de su veto. Es el costo de mostrar un
  respaldo así todos los meses.
- **Meses rotos:** la distancia se achica donde la rotura le pega más a la referencia (`n20_d`: −58,56 M; `real_d`:
  −55,83 M) pero nunca se acerca a cero; con 40 rotas en el mes se agranda (−100,37 M y −130,83 M).

**Lectura crítica (descriptiva, posterior al resultado; no cambia la decisión).** Cuánto pierde el respaldo por la
rotura misma se obtiene como S(escenario) + costo de la rotura − S(limpio) (es la caída de su propia métrica):

| Escenario | Referencia (`cf01_m25`) | `cf01_m25_sh` | `cf01_m25_shr` |
| --- | --- | --- | --- |
| `real_d` | −20,88 M | −6,32 M | +0,00 M |
| `n20_d` | −83,87 M | −72,04 M | −73,86 M |
| `n40_d` | −123,66 M | −153,64 M | −168,89 M |

- **Un modelo sin historia no escapa de la rotura del mes: es lo único que tiene.** La rotura en d le pega a las
  variables de d, que son todas las del respaldo; la recomendada tiene además los lags y deltas de las variables que
  no se rompieron y los de las rotas (el mes anterior, sano). Con 20 rotas los dos caen parecido (−72 contra −84 M);
  con 40, el respaldo cae más (−154 contra −124 M).
- **El arrastre a d + 1, que es lo que el respaldo evita, el tratamiento ya lo tapa:** en los casos `_d-1` la
  referencia pierde entre +1,23 M y −11,90 M. No queda nada que salvar.
- **`cf01_m25_shr` es inmune a `real_d` por construcción** (no tiene esas 7 variables: su caída es +0,00 M), y aun así
  queda −64,71 M debajo, porque sacarlas cuesta más en todos los meses (−15,20 M más que `cf01_m25_sh` en meses sanos)
  que lo que la recomendada pierde cuando se rompen (−20,88 M).
- **La lectura pareada contra la fila 0b dice lo mismo que la regla** (difiere en menos de 2 M en todos los
  renglones): no es un efecto de las semillas.
- **Lo que no dice:** la rotura simulada pone todos los clientes en cero; otra forma de rotura (2020) puede pegarle
  distinto. Y la referencia también recibe el «último valor» en el mes roto: la comparación es con el tratamiento que
  la corrida ya aplica, no contra no tratar (C02).

**Qué queda en el código** (decisión del cambio, tarea 7.3): el campo `variables` por estrategia
(`catalogo.predictores_de`, la fábrica, la inferencia y la medición), el bloque `respaldo` del reporte y la nota del
tablero, `derivar_respaldo` y `con_respaldo`, y la inyección de `vista_features`. Sin el campo, ningún catálogo cambia
(mismas huellas y salidas, probado), y quedan como opción para `estrategias-del-podio` (un modelo por profundidad de
historia) y para medir otras roturas, como los bloques de V01.

## 45. EP01 — dos modelos combinados por rangos (protocolo, escrito antes de calcular)

Rama `agustina/estrategias-del-podio` (cambio de OpenSpec `estrategias-del-podio`; por qué estas dos candidatas y no
las otras seis: `design.md`, decisión 1). Los § 41 a 44 son de otros cambios. Código: `features.escalar` (rango de
cero fijo), catálogos `cf01_m25_s2mc` y `cf01_m25_z`, `experimentos/ep01_podio.py`, `scripts/ep01_vm.sh` y
`scripts/verificar_ep01.py`. **Este protocolo se commitea antes que el código que mide; ninguna VM se crea y ningún
número se calcula hasta que el código esté revisado.** No hay etapa 1: la referencia, su ruido y la fila 0b son los de
R02 (§ 40), escritos el 5-dic.

**Lo que no cambia respecto del § 39:** los cuatro pliegues (201906, 201907, 201908 y 201909, train 201903…d − 2), la
clase de 201907, la métrica (promedio de la curva de ganancia entre ⌈0,020·n⌉ y ⌈0,035·n⌉), la referencia
`cf01_m25` con su pool de 60 semillas (20261144–20261203), los 1.000 sorteos con semilla 20261203, K = 2 y la regla:
un brazo **mejora** si S > 2·σ_S y Δ_d ≥ −2·σ_d en los cuatro pliegues. Con el ruido de R02: **S > 9,85 M** y vetos en
−6,26, −5,21, −3,88 y −6,42 M. 201910 y lo posterior siguen bloqueados; nada de 2020.

**1. Los dos brazos, declarados antes de fabricar.** B = ensamble (media de probabilidades) de las 20 semillas del
binario de `cf01_m25_s2` (la fila 0b de R02, semillas 20261224–20261243, ya en `gs://…/r02/pliegues/`). rango(x) =
posición de cada cliente en el mes ordenando x de menor a mayor, con empates promediados, dividida por n
(`scipy.stats.rankdata(x, "average") / n`).

| Brazo | Score | Segundo modelo (20 semillas 20261224–20261243, receta de `cf01_m25`: todas las bajas y el 25 % de CONTINUA con peso 4, 300 rondas) |
| --- | --- | --- |
| `rango_bm` (E04 del § 4) | ½·rango(B) + ½·rango(Mc) | Mc = P(BAJA+2) del multiclase: catálogo `cf01_m25_s2mc` |
| `rango_bz` (E03 como ensamble) | ½·rango(B) + ½·rango(Z) | Z = P(BAJA+1 ∪ BAJA+2) del binario con los 73 montos en rango de cero fijo (punto 2): catálogo `cf01_m25_z` |

- **Peso ½, fijo.** No hay un mes libre para elegirlo; es el de E04 y el de autoresearch.
- **Rangos y no probabilidades:** Mc y B están en escalas distintas.
- **Mismas semillas y mismas filas que B.** La muestra de CONTINUA depende solo de la clase y de la semilla, así que el
  segundo modelo de cada semilla entrena con las filas del binario de B de esa semilla (control `mismas_filas`). Es la
  forma de producción: en `cf01_m25` el binario y el multiclase comparten semillas.
- Los dos segundos modelos se fabrican en los cuatro pliegues, 201908 incluido (no tienen modelos publicados), en
  `gs://…/ep01/pliegues/<mes>/<catálogo>/`. Las carpetas de R01 y R02 solo se leen.

**2. Rango de cero fijo.** Cada monto (columna que empieza con `m`, `Visa_m` o `Master_m`: 73 de las 152) se reemplaza,
después del tratamiento de rotas y antes de lags y deltas, por signo(x) · cume_dist() OVER (PARTITION BY foto_mes,
signo(x) ORDER BY |x|): positivos en (0, 1], negativos en [−1, 0), el cero en 0, el faltante faltante; lags y deltas
sobre el rango. Usa solo los clientes del mes. Lo declara el catálogo (`variables.escala = "rango_cero_fijo"`) y se
calcula con la misma función en la fábrica, en esta medición y en la corrida.

**3. Lecturas descriptivas** (no entran en la regla, no son adoptables): `multiclase` (Mc solo: la alternativa de la
corrida, nunca medida con pliegues), `cero_fijo` (Z solo: E03 reemplazando los montos), `rango_de_semillas` (B con la
media de los rangos de cada semilla en vez de la media de probabilidades). Para cada brazo, la **pareada contra la
fila 0b** (M_d(brazo) − M_d(B): lo que agrega el segundo modelo con las mismas semillas) y **S40** = Σ_d (M_d(brazo) −
R40_d), con R40_d = media de M_d de los ensambles de **40** semillas del pool (las 40 primeras de cada una de las 1.000
permutaciones del sorteo): un brazo promedia 40 modelos y puede ganar solo por tamaño.

**4. Adopción.** Un brazo es **adoptable** si mejora y las filas 0 y 0b quedan dentro de ±2·σ_S (como en R02).
`rango_bz` agrega 20 modelos y un segundo cálculo de variables a la corrida: **se recomienda adoptarlo solo si además
S40 > 0**. `rango_bm` no agrega nada a la corrida (los dos modelos ya se puntúan cada mes): para él S40 es descriptivo.
Si los dos son adoptables, se recomienda el de mayor S, y el otro se vuelve a medir encima antes de sumarlo («en
orden, no en paralelo»). Adoptar es otro cambio (corte por MVE sobre el score combinado, control de tiempo y ensayo).

**5. Controles** (la medición termina con error si alguno falla): ruido, referencia y R_d iguales a
`resultados/r02_pliegues_etapa1.json` (`nulo_igual_a_la_etapa_1`); métrica por pliegue de la fila 0 y de la fila 0b
igual a la de `resultados/r02_pliegues.json` (`igual_a_r02`, tolerancia relativa 1e-9); semillas del protocolo en su
orden; `mismas_filas` (por semilla, la huella de filas de Mc y de Z es la de B); mismos clientes y clase en todos los
catálogos de un pliegue; train del pliegue y sha256 de cada modelo contra el manifiesto de su carpeta.

**6. Error de la familia y potencia.** Dos brazos: sin efecto y solo con ruido de semillas, a lo sumo 1,4 % de que
alguno cumpla la condición 1 (0,7 % cada uno, cota de la unión). Potencia (fórmula del § 35 con σ_S = 4,93 M):
80 % para +3,31 M por mes y 99 % para +5 M. Un brazo promedia 40 modelos: su ruido de semillas debería ser menor que el de
un ensamble de 20, y entonces la regla es conservadora (no se mide).

**7. Qué se espera.** Por autoresearch (+3,94 M en un mes para el 50/50 con percentiles; +1,02 a +1,19 M para otros
ensambles de modelos distintos), efectos de 1 a 4 M por mes: en el borde de la regla. `rango_bm`: E01 decía que el
multiclase y el binario ganan parecido con órdenes distintos; puede pasar. `cero_fijo` solo debería perder (autoresearch:
reemplazar perdió cuatro de cuatro veces). No sorprendería que no pase ninguno.

**8. Etapas** (`scripts/ep01_vm.sh`; `n2-highmem-8`; una VM nueva por catálogo, máximo dos a la vez):

1. **Antes de crear ninguna VM:** la rama actualizada con `main` y pusheada (las VMs la clonan).
2. **Dos VMs en paralelo:** `brazo cf01_m25_s2mc` (80 multiclases; ≈ 15 s por binario de M25 en R02 y el multiclase
   ≈ 2,8 veces el binario en E01: ≈ 1 h 15 min con la preparación) y `brazo cf01_m25_z` (80 binarios con la escala:
   ≈ 40 min).
3. **`evaluar`** en la VM de `cf01_m25_z`, cuando las dos digan «fin» (R02 tardó 10 min; con dos catálogos más y la
   escala, ≈ 20 min). Deja `resultados/ep01_podio.json` y `gs://…/ep01/ep01_podio.json`; se escribe el § 46 y la fila
   de `docs/MEJORAS.md`, se commitea y se pushea.

Total, con ≈ 12 min de creación por VM: **≈ 3 horas de VM (≈ US$ 1,5) y ≈ 1 h 45 min de reloj**. Tope declarado: 6
horas de VM; si una fábrica se corta, se rehace en una VM nueva y carpeta vacía (los modelos reanudados no dejan
huella de filas y `mismas_filas` falla).

**Decisión sobre `correccion-por-inflacion` (paso 8 de `docs/MEJORAS.md`).** El rango de cero fijo se mide acá
(`rango_bz` y `cero_fijo`). IPC y la división por la mediana del mes se descartan con la evidencia de esa propuesta
(inflacion2: IPC ≈ 8 M menos que no corregir y la mediana sin ganarle; autoresearch: mediana −2,05 M; Inflación_1: no
mejora; 0 de 27 sobrevivientes de la Primera con IPC o mediana, 16 de 27 con rango de cero fijo), y el percentil como
complemento (+0,37 M) es del orden del ruido. Después de EP01, `correccion-por-inflacion` se archiva sin implementar,
con este resultado como cierre (`design.md`, decisión 5).

**Limitaciones conocidas de antemano:**

- Es la cuarta lectura de 201908 y 201909 y la tercera de 201906 y 201907. Las candidatas no salen de esos pliegues
  (salen de autoresearch, de E01 y de la Primera), pero la banda y la regla se fijaron con ellos.
- Entre el train y el mes validado hay de 2 a 6 meses; en la corrida, hasta 26. El rango de cero fijo es para la
  deriva en pesos, que en 2019 casi no se ve: un «no mejora» dice «no en 2019».
- Los dos brazos comparten B: no son independientes. La fila 0b y la pareada están para verlo.
- El ruido del brazo se supone igual o menor que el del pool; no se mide.
- La referencia es la elegida por su S en R01; el pool (que nadie eligió) es contra lo que se mide.

## 46. Resultados de EP01

Respaldo: `resultados/ep01_podio.json` (copia de `gs://…/ep01/ep01_podio.json`; evaluación terminada
2026-12-07T04:33:57 UTC, 894,4 s: `inicio_utc` se escribe al armar el resumen). Corrida (7-dic): dos `n2-highmem-8` nuevas sobre la rama, `scripts/ep01_vm.sh brazo
cf01_m25_s2mc` (≈ 1 h 15 min) y `brazo cf01_m25_z` (≈ 1 h 20 min con `evaluar`); borradas (`docs/nube.md`).

*Nota del 7-dic (revisión posterior) sobre el orden.* El protocolo (9a8ed05) y el código (b9567e5) tienen la misma
fecha de autor (6-dic 23:28:04 −03, 02:28 UTC): el orden «protocolo antes del código» lo da el grafo (el protocolo es
padre del código), no una fecha. Los dos son anteriores a la evaluación, terminada 04:33:57 UTC.

**Controles: cumplidos.** `nulo_igual_a_la_etapa_1` (σ_S = 4,93 M, los σ_d y R_d de R02), `igual_a_r02` (filas 0 y
0b con la métrica de `resultados/r02_pliegues.json`), `semillas_del_protocolo` y `mismas_filas` (20 de 20 huellas
iguales a las de la fila 0b, por segundo modelo y pliegue). Filas 0 (+5,41 M) y 0b (+0,50 M) dentro de ±2·σ_S: la
compuerta pasa. Regla: S > 9,85 M y vetos en −6,26, −5,21, −3,88 y −6,42 M.

| Brazo | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S | Intervalo (S ± 2·σ_S) | Pareada contra la fila 0b | S40 | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `rango_bm` (binario + multiclase) | −4,67 M | −10,25 M | +0,42 M | +1,81 M | −12,69 M | −22,55 M a −2,84 M | −13,19 M | −14,73 M | **no mejora**: S negativa y 201907 veta (−3,94·σ_d) |
| `rango_bz` (binario + cero fijo) | +4,13 M | −0,67 M | +3,81 M | −0,12 M | +7,15 M | −2,70 M a +17,01 M | +6,66 M | +5,11 M | **no mejora**: positiva sin alcanzar 9,85 M; ningún pliegue veta |

Descriptivos (fuera de la regla, contra la referencia del pool): `multiclase` −55,87 M (−15,32, −29,60, −5,00 y
−5,95 M), `cero_fijo` +1,10 M (+2,32, −2,04, +0,69 y +0,14 M), `rango_de_semillas` −8,74 M (−0,01, −3,33, −0,72 y
−4,67 M). R40 (media de ensambles de 40 semillas del pool) queda +0,57, +0,44, +0,18 y +0,85 M por encima de R_d:
+2,04 M en la suma.

**Conclusión: ningún brazo mejora; candidato: ninguno.** La referencia sigue siendo `cf01_m25` sola y no hay nada que
adoptar (ni estrategia «combinación», ni corte, ni control de tiempo, ni ensayo). Por el § 45, `correccion-por-inflacion`
se archiva sin implementar (paso 10 de `docs/MEJORAS.md`).

**Lectura crítica (descriptiva, posterior al resultado; no cambia ningún veredicto).**

- **El multiclase solo pierde contra el binario en los cuatro pliegues** (−55,87 M, ≈ −14 M por mes), más en los
  pliegues con 2 y 3 meses de train. Es la alternativa de la corrida: no decide la salida, pero en 2019 ordena peor que
  la recomendada. Coincide con autoresearch (multiclase −5,83 a −7,48 M en 201908) y no con E01 (§ 5), que lo daba
  arriba en 201908 con el catálogo viejo y sin muestreo. Combinarlo arrastra al binario hacia abajo (`rango_bm`).
- **`rango_bz` es positivo y no demostrado,** como `cf01_m25_b305` en R02: la pareada contra la fila 0b es positiva en
  los cuatro pliegues (+3,64, +1,79, +1,15 y +0,08 M) y S40 = +5,11 M, pero S queda en ≈ 1,45·σ_S. Para un efecto real
  de ese tamaño (≈ +1,8 M por mes) la regla pasa ≈ 25 % de las veces. La regla estaba escrita antes y no se relaja.
- **El binario de cero fijo solo empata** (+1,10 M): reemplazar los montos por su rango no pierde en 2019, al revés de
  lo que se esperaba por autoresearch (4 de 4 negativos). Lo que suma `rango_bz` sale de combinar dos binarios con
  distinta escala, no de la escala sola; y es 2019, con 2 a 6 meses de deriva (§ 45, limitaciones).
- **Promediar rangos por semilla pierde** frente a promediar probabilidades (−8,74 M; más en 201907 y 201909): la media
  de probabilidades sigue.
- **Veinte semillas más del mismo binario valen ≈ +2 M** en la suma de los cuatro pliegues (R40 − R_d): es la escala
  de lo que S40 descuenta.

## 47. Todos los meses (protocolo, escrito antes de calcular)

Rama `agustina/todos-los-meses` (cambio de OpenSpec `todos-los-meses`; paso 11 de `docs/MEJORAS.md` § Orden
planeado). Los § 41 y § 42 son de H01 (`agustina/busqueda-de-hiperparametros`, PR #50). Tres mediciones: **TM01**
(nueva juzgada de cuatro brazos en cinco pliegues), **W01** (largo de la ventana de train, descriptiva) y **TR01**
(reentrenamiento en la corrida: tiempo, equivalencias y ensayo). Los resultados van al § 48. **Este protocolo se
commitea antes que el código que mide; ninguna VM se crea y ningún número se calcula hasta que el código esté
revisado.**

**Decisión de Agustina del 7-dic** (`docs/CONSIGNA.md`, § Observación de clase): usar todos los datos posibles dentro
de R1 y R6. (1) **201910 deja de estar reservado** y es el quinto pliegue: validación 201910, train 201903–201908. (2)
Se vuelven a juzgar en cinco pliegues los brazos cuyo veredicto de cuatro pliegues podría depender del largo del train.
(3) El catálogo estático entrena con **201903–201910** (`cf01_m25_t10`) y pasa a ser el activo y el de la clase. (4) La
corrida reentrena el binario con **201903…M−2** y ese reentrenamiento es la **recomendación** cuando termina dentro del
plazo; si no, la recomendación es el binario estático. La decisión es a priori (la consigna permite reentrenar dentro
del pipeline y el principio es no dejar datos sin usar): **no se eligió con 2020 y no cambia por lo que muestre el
ensayo.**

**Qué deja de valer desde hoy.** El § 2 (evaluación final en 201910 con el protocolo congelado) y la fila F01 del § 4
quedan sin efecto: no hay evaluación final en 2019. **No queda ningún mes de 2019 sin mirar**: la única prueba fuera
de muestra es el ensayo 202001–202006, que compara y nunca elige, y las mediciones eventuales (tope de 3). Las
secciones anteriores que dicen «201910 sigue bloqueado» quedan como se escribieron: eran ciertas en su fecha.

**Lo que no cambia respecto de los § 35, 39 y 41:** la métrica (promedio de la curva de ganancia entre ⌈0,020·n⌉ y
⌈0,035·n⌉), ensambles de **20 semillas**, la referencia **`cf01_m25`** con su pool de **60 semillas**
(20261144–20261203), los **1.000 sorteos** con semilla 20261203 (las mismas permutaciones en los cinco pliegues),
K = 2, solo el binario (salvo `rango_bz`, que combina dos binarios), las semillas nuevas de R02 (20261224–20261243)
para los brazos y la fila 0b, las 20 del catálogo (20261124–20261143) para la fila 0.

### TM01 — nueva juzgada en cinco pliegues

**1. El quinto pliegue.** Validación **201910**, train **201903–201908** (seis meses; t + 2 ≤ d). La clase de 201910
sale de la presencia en 201911 y 201912 (regla versión 2) y va en un archivo aparte, como la de 201907
(`experimentos/tc05_target_201910.py`): el target versión 2 versionado y su sha256 no cambian. La clase de 201907 y
201908 del train son las que ya existen. Las variables de 201910 se calculan con la historia hasta 201910 (la prueba
del § 35 que agrega meses posteriores sigue valiendo). Candado: `pliegues.comprobar_ventana` acepta 201910 con ese
train y nada después de 201910 (201911 solo tiene BAJA+1 y 201912 ninguna clase).

**2. Qué se reusa y qué se fabrica.** Los modelos de los cuatro pliegues viejos están en el bucket y **no se vuelven a
fabricar**: el pool y las 20 del catálogo de `cf01_m25` y la fila 0b (`gs://…/r02/pliegues/<d>/`), `cf01_m25_b305`
(ídem), `cf01_m25_hr` y `cf01_m25_hb` (`gs://…/h01/pliegues/<d>/`) y `cf01_m25_z` (`gs://…/ep01/pliegues/<d>/`). Cada
archivo se comprueba contra el sha256 del manifiesto de su carpeta, y la métrica de cada catálogo en cada pliegue viejo
tiene que ser la escrita (`resultados/r02_pliegues.json`, `h01_busqueda.json` y `ep01_podio.json`; tolerancia
relativa 1e-9; control `cuatro_pliegues_iguales`). Solo se fabrica el pliegue de 201910, en
`gs://…/tm01/pliegues/201910/<catálogo>/` (las carpetas de R01, R02, H01 y EP01 solo se leen):

| Catálogo en el pliegue de 201910 | Semillas | Para qué |
| --- | --- | --- |
| `cf01_m25` | pool 20261144–20261203 (60) y catálogo 20261124–20261143 (20) | R_201910, σ_201910, σ_S5, fila 0 |
| `cf01_m25_s2` | 20261224–20261243 | fila 0b y B de `rango_bz` |
| `cf01_m25_hr`, `cf01_m25_hb`, `cf01_m25_b305`, `cf01_m25_z` | 20261224–20261243 | los cuatro brazos |

`cf01_m25_b305` declara BAJA+3 en 201903–201905; en el pliegue de 201910 los tres caben en el horizonte (201908 + 2):
se usan esos tres, como en el catálogo de R02 (`adaptar_a_meses` no agrega meses que el catálogo no declara).

**3. Brazos que se vuelven a juzgar, declarados antes de calcular** (los cuatro que no mejoraron con cuatro pliegues y
cuyo mecanismo puede depender del largo del train):

| Brazo | Medición de origen | S con cuatro pliegues | Por qué puede depender de la ventana |
| --- | --- | --- | --- |
| `cf01_m25_hr` (400 rondas) | H01, § 41–42 | −1,09 M | el número de rondas que conviene crece con las filas de train |
| `cf01_m25_hb` (hiperparámetros de la prueba 34) | H01, § 41–42 | +2,63 M | `min_data_in_leaf` 1.202 y 114 hojas escalan con la cantidad de datos; se buscaron con 2 y 3 meses |
| `cf01_m25_b305` (BAJA+3 a 0,5) | R02, § 39–40 | +6,11 M | positivo en los cuatro pliegues en la pareada; las BAJA+3 pesan distinto con más meses |
| `rango_bz` (binario + binario de cero fijo) | EP01, § 45–46 | +7,15 M | la deriva en pesos que corrige el rango crece con la distancia entre train y mes |

**No se vuelven a juzgar** el respaldo de S01 (`cf01_m25_sh`, `cf01_m25_shr`: −70 a −131 M, § 44), la combinación con
el multiclase (`rango_bm`: −12,69 M con 201907 vetando a −3,94·σ_d, § 46) ni el promedio de rangos por semilla
(−8,74 M, descriptivo, § 46): pierden con claridad (el respaldo, de 14 a 27 veces σ_S) por mecanismos que no dependen
del largo de la ventana (un modelo sin historia, un multiclase que pierde contra el binario en los cuatro pliegues, una
forma de promediar). Tampoco los brazos de la Sección 2 de `docs/MEJORAS.md`
medidos contra `cf01` (otra referencia) ni los de V01. Rehacer todo en 201910 se descartó (`design.md` del cambio).

**4. Ruido con cinco pliegues.** Con los 60 modelos del pool en cada pliegue y los mismos 1.000 sorteos (A y B, las
mismas permutaciones en los cinco): σ_201910 = desvío de M_201910(A) − M_201910(B); **σ_S5** = desvío de
Σ_{d=201906..201910} [M_d(A) − M_d(B)]; **σ_fuera3** = desvío de la misma suma restringida a 201908, 201909 y 201910;
R_201910 = media de M_201910 sobre los 2.000 ensambles de 20. σ_d, R_d y σ_S de los cuatro pliegues viejos tienen que
ser los de `resultados/r02_pliegues_etapa1.json` (control `nulo_igual_a_la_etapa_1`). Se calculan en la etapa 1, se
escriben en el § 48 y en el punto 7 y se commitean **antes de puntuar ningún brazo** en 201910.

**5. Regla de los cinco pliegues.** Con Δ_d = M_d(brazo) − R_d y **S5 = Σ_{d=201906..201910} Δ_d**, un brazo **mejora**
si

1. S5 > 2·σ_S5, **y**
2. Δ_d ≥ −2·σ_d en los cinco pliegues.

Para **`cf01_m25_hr` y `cf01_m25_hb`** (salieron de una búsqueda con 201906 y 201907) vale además la análoga de la
condición 3 del § 41:

3. **S_fuera3 = Δ_201908 + Δ_201909 + Δ_201910 > 2·σ_fuera3** (los tres pliegues que la búsqueda no usó).

Para **`rango_bz`** vale además la condición de adopción del § 45, punto 4, con cinco pliegues: se recomienda adoptarlo
solo si **S40_5 > 0** (contra la media de ensambles de 40 semillas del pool), porque promedia 40 modelos y suma una
segunda cuenta de variables. Un brazo es **adoptable** si mejora (con las condiciones que le tocan) y las filas 0 y 0b
quedan dentro de ±2·σ_S5. Se informa siempre: Δ_d por pliegue, S5 ± 2·σ_S5, S_fuera3 para los de H01, la pareada
contra la fila 0b (descriptiva) y, al lado, la lectura de cuatro pliegues ya publicada.

**6. Lo que la regla quiere decir para estos brazos, dicho antes de calcular.** Los cuatro Δ viejos de cada brazo ya se
conocen: S5 = S4 + Δ_201910. Entonces la condición 1 es, en los hechos, un umbral sobre **un mes**:

    Δ_201910 > U = 2·σ_S5 − S4        (S4: −1,09, +2,63, +6,11 y +7,15 M)

U se escribe en el § 48 con el σ_S5 de la etapa 1, antes de puntuar ningún brazo. Como guía, si σ_S5 ≈ 6 M,
U ≈ 13,1 M (`hr`), 9,4 M (`hb`), 5,9 M (`b305`) y 4,9 M (`rango_bz`). Con σ_201910 ≈ 3 M (los cuatro σ_d de R02 van de
1,94 a 3,21 M), los dos primeros solo pasan con un efecto en 201910 de tres a cuatro desvíos; `b305` y `rango_bz`
necesitan uno de ≈ 2 desvíos. Para H01, la condición 3 pide además Δ_201910 > 2·σ_fuera3 − (Δ_201908 + Δ_201909),
o sea > 2·σ_fuera3 − 0,10 M (`hr`) y > 2·σ_fuera3 − 0,78 M (`hb`).

**7. Error de la familia y potencia.**

- **Incondicional** (como en los § 35, 39 y 41): sin efecto, un brazo cumple la condición 1 a lo sumo el 0,7 % de las
  veces (2·σ_S5 son 2,45 desvíos de brazo − referencia); los cuatro, ≤ 2,8 % (cota de la unión; comparten semillas y la
  fila 0b). Con la condición 3, menos.
- **Condicional a lo ya visto, que es la lectura honesta:** sin efecto en 201910, P(Δ_201910 > U) = 1 − Φ(U /
  (0,82·σ_201910)). Con la guía de arriba: ≈ 0 para `hr` y `hb`, ≈ 1 % para `b305` y ≈ 2,5 % para `rango_bz`; la
  familia, ≤ 3,5 %. Se recalcula con los σ de la etapa 1 y se escribe antes de puntuar.
- **Potencia:** P(mejora) = Φ((5·δ − 2·σ_S5) / (σ_S5·√(2/3))) para un efecto de δ por mes en los cinco pliegues
  (`evaluacion.pliegues.potencia` con cinco pliegues); se escribe con el σ_S5 de la etapa 1. Condicional: si el efecto
  verdadero fuera el de su media de cuatro pliegues (+1,53 M por mes `b305`, +1,79 M `rango_bz`), pasaría
  Φ((δ − U) / (0,82·σ_201910)) ≈ 4 % y 11 % de las veces con la guía. **Un «no mejora» en TM01 es lo esperado aunque
  esos efectos sean reales**; TM01 solo puede detectar un efecto que **crezca** con la ventana (lo que justifica
  medirlo) y que en 201910, con seis meses de train, sea de dos desvíos o más.

**8. Qué se elige con TM01, y cuándo.** Si ningún brazo es adoptable, la receta del catálogo estático y del
reentrenamiento es la de **`cf01_m25`**. Si alguno lo es, se adopta el de mayor S5 (los demás quedan registrados y no
se miden encima: «en orden, no en paralelo» pediría otra medición que este cambio no hace) y su receta reemplaza a la
de `cf01_m25` en el catálogo estático y en el reentrenamiento, con el nombre del brazo (por ejemplo
`cf01_m25_b305_t10`). **La receta elegida se escribe en el § 48 y se commitea antes de fabricar el catálogo estático.**
**Decidido el 7-dic (tarea 1.4, antes de la etapa 2):** solo `cf01_m25_hr` y `cf01_m25_hb` pueden cambiar la receta
(el reentrenamiento los entrena tal cual). Si `cf01_m25_b305` o `rango_bz` son adoptables, quedan registrados y su
adopción va a un cambio siguiente, medido encima; la receta de este cambio es la del mejor adoptable entre `hr` y `hb`,
o la de `cf01_m25`. El corte se hereda (2,325 % y 3,525 %). Por qué: `design.md`, decisión de la tarea 1.4.

**9. Fila 0 y fila 0b con cinco pliegues.** Fila 0 (`cf01_m25` con las 20 del catálogo): S0_5 = +5,41 M + Δ0_201910;
fila 0b (`cf01_m25_s2`): +0,50 M + Δ0b_201910. Si alguna queda fuera de ±2·σ_S5, ningún brazo es adoptable hasta
entender por qué (como en el § 39). La fila 0 de 201910 es la primera lectura de esas 20 semillas en un mes que no
las eligió: si su Δ_201910 es ≈ 0, confirma que los +5,41 M eran suerte de los cuatro pliegues viejos (§ 40).

**10. Controles** (la medición termina con error si alguno falla): `nulo_igual_a_la_etapa_1` (cuatro pliegues
viejos), `cuatro_pliegues_iguales` (métrica de cada catálogo en los pliegues viejos igual a la escrita),
`semillas_del_protocolo` (en los cinco pliegues), `muestras_distintas` (60 huellas de filas distintas en el pool de
201910), `mismas_filas` (Z con las filas de B en 201910), train del pliegue y sha256 de cada modelo contra su
manifiesto, la clase de 201910 solo de su archivo (pedirla sin él, en dos archivos o con filas repetidas es error,
como la de 201907).

### W01 — largo de la ventana de train (descriptiva; no entra en ninguna regla)

**Pregunta.** En un mes que nadie usó para elegir el largo de ventana, ¿rinde más el train largo que uno corto y
reciente? Es la evidencia que acompaña al catálogo estático de 201903–201910, que no se puede validar en 2019.

**Qué se compara.** En el pliegue de 201910, la receta de `cf01_m25` con las 20 semillas de la fila 0b
(20261224–20261243), tres ventanas que terminan en 201908:

| Ventana | Meses | Modelos |
| --- | --- | --- |
| 201907–201908 | 2 | nuevos, `gs://…/tm01/ventanas/201907-201908/cf01_m25_s2/` |
| 201905–201908 | 4 | nuevos, `gs://…/tm01/ventanas/201905-201908/cf01_m25_s2/` |
| 201903–201908 | 6 | los de la fila 0b de TM01 (no se fabrican otra vez) |

Se informan M_201910 de cada una, su diferencia con R_201910 (la referencia de seis meses del pool) y las diferencias
entre ventanas, con σ_201910 como escala (dos ensambles de 20 independientes difieren con desvío ≈ σ_201910; acá
comparten semillas, así que es una escala y no una prueba). Además, sin fabricar nada: la diagonal de los cinco
pliegues (R_d con 2, 3, 4, 5 y 6 meses de train) como serie descriptiva, sabiendo que cada pliegue valida otro mes.

**Qué se espera, dicho antes:** 6 ≥ 4 > 2 meses, con diferencias del orden de σ_201910 o menores entre 4 y 6. A01
(§ 37) no vio una ganancia clara por datos más frescos (V_S = +4,58 M ± 6,59 M) y Features Históricos dijo ≈ +5,8 M
por mes para la ventana creciente. **W01 no decide nada:** la ventana del catálogo estático es la de la decisión del
7-dic y no cambia por este resultado, sea cual sea. Si la ventana corta rinde más que la larga por más de 2·σ_201910,
se escribe como riesgo del catálogo y de la recomendación, para que el equipo lo sepa en la clase.

### RE01 — ensamble rodante (regla propia; agregado el 7-dic antes de calcular nada de este §)

**Pregunta.** En la corrida, cada mes entrena N modelos (TR01, ≈ 6) y los de los meses anteriores quedan en la carpeta.
¿Conviene que la recomendación promedie los N de este mes con los N de cada uno de los **dos meses anteriores** (3·N
modelos, ventanas que terminan en M−2, M−3 y M−4) en vez de usar solo los N de este mes? Lo pidió Agustina el 7-dic: la
corrida usa ≈ 2 de sus 15 minutos y el reentrenamiento solo entra con ≈ 6 semillas. A01 (§ 37) midió que un mes de
atraso no pierde de forma medible; acá se mide el ensamble entero.

**Sin fabricar nada nuevo.** El modelo de la corrida del mes M es el del pliegue d = M (train 201903…d−2), y el de la
corrida anterior es el del pliegue d−1 (train hasta d−3): los pools de 60 semillas de `cf01_m25` de los pliegues ya
existen (R02, § 40) y el de 201910 lo fabrica TM01. Se mide en **d = 201908, 201909 y 201910** (los que tienen dos
pliegues anteriores).

**Brazos, con N = 6 fijo** (la guía de TR01; si TR01 da otro N, se informa también con ese, descriptivo):
- fresca(N): N semillas del pool del pliegue d (la recomendación de TR01 tal como está escrita).
- rodante(3N): las **mismas** N semillas en el pool de d, en el de d−1 y en el de d−2, promedio de probabilidades.
  *Corregido el 7-dic, antes de calcular nada:* la primera versión decía semillas distintas por corrida, pero la corrida
  reentrena cada mes con las mismas N primeras semillas de la sustituta (TR01); se mide lo que la corrida hace. Los
  modelos difieren por la ventana, no por la semilla.

**Ruido y regla.** 1.000 sorteos (semilla 20261207) de semillas del pool: en cada sorteo, Δ_d = M_d(rodante) −
M_d(fresca) con la métrica de la banda (§ 35), y R_d, σ_d y σ_S3 salen de los mismos sorteos con la diferencia de dos
fresca(N) disjuntas (el ruido nulo de N contra N). **Rodante entra** si la media de S3 = Σ_d Δ_d supera 2·σ_S3 y
ningún Δ_d medio queda debajo de −2·σ_d. Descriptivo: rodante(3N) contra fresca(3N) del pliegue d (lo que cuesta el
atraso a igual cantidad de modelos) y contra el binario estático de 20 semillas del pliegue.

**Qué se espera.** Rodante gana casi seguro contra fresca(N) por tamaño (R02: de 20 a 40 semillas valen ≈ +0,5 M por mes;
de 6 a 18, bastante más); lo que puede hacerlo perder es el atraso. Si entra, el catálogo de reentrenamiento promedia
los modelos de este mes y de los dos anteriores que estén completos en la carpeta (con uno o dos, los que haya; con
ninguno anterior, solo los de este mes) y el reporte dice de qué meses son. Si no entra, queda la recomendación fresca.

**Limitación.** Las tres ventanas en los pliegues tienen 2 a 6 meses; en la corrida, 9 a 17. Lo mismo que W01: se mide
el mecanismo, no el tamaño de 2020.

### TR01 — reentrenamiento en la corrida (tiempo, equivalencias y ensayo)

**Qué se mide y qué no.** El reentrenamiento como recomendación es una decisión a priori: **no tiene una regla de
mejora** y no se valida con 2020. TR01 mide si entra en el tiempo, si hace lo que dice (equivalencias) y cómo se ve en
el ensayo, en ese orden; cada paso se escribe en el § 48 antes del siguiente.

**(a) Tiempo y cantidad de semillas** (`n2-highmem-8`, CPU libre; escrito antes del ensayo). La ventana más larga de la
clase es la de 202009: **201903–202007, 17 meses**. Para no tocar meses de 202007 en adelante (reservados), la
medición de tiempo arma una ventana sintética del mismo tamaño: 201903–202004 (14 meses, la más larga que permite el
ensayo) más las filas de 202002, 202003 y 202004 repetidas como si fueran tres meses más, con un 3 % de filas extra
(lo que creció la cartera entre 202001 y 202006, ≈ 7 % en seis meses, extrapolado). Es solo para el reloj: esos
modelos no se puntúan. Se mide con el mismo código del proceso hijo (`reajuste.entrenar`), con la receta del catálogo
elegido y hasta 10 semillas: lo fijo f₁₇ (leer las variables y armar el `Dataset` completo), el tiempo por semilla
t₁₇ y el pico de memoria. Con T_antes y T_después medidos en la carpeta (≈ 31 s y ≈ 90 s con `cf01_rj`) y el plazo
vigente (`900 − T_después − reajuste.RESERVA_S`, 120 s; tope 780 s):

    N = min(30, ⌊(0,90·(plazo − T_antes) − f₁₇) / t₁₇⌋)

*Corregido el 7-dic, antes de medir nada de TR01, por pedido de Agustina de usar la mayor parte de los 900 s:* la
primera versión usaba la regla del 75 % de `reajuste-mensual` (decisión 3), un tope de 680 s y a lo sumo 20 semillas,
y dejaba el mes en ≈ 600 s. Con 0,90 el margen dentro del plazo cubre que cada semilla tarde ≈ 10 % más que lo medido
en la misma máquina, y los 120 s de `RESERVA_S` siguen fuera del plazo; si igual se pasa, el hijo se corta y el mes sale
con la sustituta (todo o nada), sin pasar de 900 s. **Mínimo 5.** Como guía (M25 entrena ≈ 0,26 de las filas por
semilla; 17 meses ≈ 2,5 millones de filas): f₁₇ ≈ 90 s y t₁₇ ≈ 60–65 s dan **N ≈ 8** y un mes de ≈ 700 s. Si N < 5,
el reentrenamiento no entra como recomendación (no se acorta la ventana ni se cambia la receta: sería otra decisión), el
catálogo activo es el estático y se escribe por qué. **N lo fija el tiempo, nunca una ganancia**, y se escribe y se
commitea en el § 48 con el catálogo `cf01_m25_t10_rj` derivado **antes de correr el ensayo**. Después, el mes más largo
real se mide con `scripts/control_de_tiempo.py --catalogo cf01_m25_t10_rj --limite 900` en 202001 y 202006 (ventanas
de 9 y 14 meses) y se escribe cuánto sobra. 202007–202009 no se miden (reservados): su tiempo es la extrapolación de
(a), y si un mes de la clase no entra, la corrida sale con la sustituta y lo dice.

**(b) Ensayo 202001–202006** con `cf01_m25_t10_rj` en un entorno de ensayo. **Verificación (decide si el catálogo
puede ser el activo):** seis corridas completadas dentro de 900 s, la salida de cada mes válida
(`scripts/verificar_salida.py`), el reentrenamiento disponible o, si no, la salida de la sustituta con el motivo en el
reporte. **Comparación (solo descriptiva, no decide nada):** para 202001–202004 (los meses cuya clase completa el
ensayo), la ganancia en el corte de cada uno de: el reentrenamiento (la recomendación), el binario estático de
`cf01_m25_t10` (la sustituta, puntuada todos los meses como alternativa) y el binario de `cf01_m25` (la `v6`, del
ensayo de `activar-cf01-m25` o de `produccion`). **Lo que muestre no cambia la receta, N, el corte, la ventana ni cuál
es la recomendación**: la decisión es del 7-dic y está escrita antes. Se informa con la salvedad de que son cuatro
meses, uno solo de cada uno, sin σ propio, y que las diferencias de ±5 M son menos de cinco clientes.

**(c) Equivalencias y determinismo** (en la VM, antes del ensayo):

1. Reentrenar M = 201910 (ventana 201903–201908) con el código del hijo y las primeras N semillas del catálogo da
   modelos con el **mismo sha256** que los de `cf01_m25` con esas semillas en el pliegue de 201910 de TM01; y
   M = 201909 (201903–201907), los del pliegue de 201909 de R01 (`gs://…/pliegues/201909/cf01_m25/`).
2. Reentrenar M = 201912 (ventana 201903–201910) da los mismos sha256 que las primeras N semillas del binario de
   `cf01_m25_t10`: el estático y el reentrenamiento son la misma receta con otra ventana.
3. Dos veces el mismo mes en la misma VM dan los mismos sha256; con 3 semillas y con N, los primeros 3 modelos son los
   mismos (cada modelo depende solo de su semilla).
4. Si algún sha256 difiere, se escribe la mayor diferencia de puntaje y no se sigue hasta entender por qué.

**Costo y etapas** (`scripts/tm01_vm.sh` y `scripts/tr01_vm.sh`; `n2-highmem-8` nuevas, STANDARD, a lo sumo 4 a la
vez, borradas al terminar y anotadas en `docs/nube.md`; ≈ 15 min de cadena desde el crudo en cada una):

| Paso | VMs | VM-hora (estimada) |
| --- | --- | --- |
| TM01 etapa 1: clase de 201910, pool (60) y catálogo (20) de `cf01_m25` en 201903–201908, `nulo` con cinco pliegues; § 48 commiteado antes de los brazos | 1 | ≈ 1,5 |
| TM01 etapa 2 y W01: fila 0b, cuatro brazos y dos ventanas en 201910 (≈ 140 modelos de M25, ≈ 25 s cada uno), y `evaluar` en una | 3 | ≈ 3,5 |
| Catálogo estático `cf01_m25_t10` (20 binarios y 20 multiclase con 201903–201910) | 1 | ≈ 1 |
| TR01: (c) equivalencias, (a) tiempo con la ventana sintética y control de tiempo, (b) ensayo | 1 | ≈ 3 |
| `produccion` rehecha con la `v7` (compartido con `graficos-de-calidad`, tarea 4.4) | 1 | ≈ 1,5 |

Total ≈ 10,5 VM-hora (≈ US$ 6); **tope declarado: 16 VM-hora** (≈ US$ 9). Si una fábrica se corta, se rehace en una
VM nueva y carpeta vacía (`muestras_distintas` y `mismas_filas` fallan con modelos reanudados).

**Limitaciones conocidas de antemano:**

- **201910 no es un mes virgen.** El experimento grupal de sampling lo usó como test (§ 2): de ahí salió, entre otras,
  la conclusión de que conservar las bajas y submuestrear CONTINUA no pierde, que es la idea de M25. La referencia de
  TM01 está, en parte, inspirada por 201910.
- **Es la quinta lectura (o más) de 201906–201909** (reglas viejas de los § 27–34 para 201908 y 201909, R01, R02, H01,
  EP01, S01 y ahora) y los cuatro brazos llegan acá **por haber quedado cerca** de la regla con esos meses: un efecto
  favorable de esos clientes sigue estando en S4. La única información nueva de TM01 es Δ_201910.
- Un solo mes nuevo: σ mide el ruido de semillas, no el de meses. Que un brazo pase dice «en 201910 sumó más de lo
  que el ruido de semillas explica», no que se repita en 2020.
- Los pliegues de 201906 a 201909 entrenan con 2 a 5 meses, el de 201910 con 6, el catálogo estático con 8 y el
  reentrenamiento de la clase con 15 a 17: ningún pliegue mide la ventana de producción.
- La banda es la del § 35. 60 semillas: cada σ tiene un error relativo de ≈ 9 %.
- El catálogo estático **no tiene ninguna medición propia en 2019**: su respaldo es la decisión, la receta medida con
  pliegues y W01. El reentrenamiento tampoco: A01 (§ 37) no encontró que reentrenar le gane a un estático atrasado uno
  a tres meses y midió el costo de usar pocas semillas (≈ −1,6 a −2,7 M por mes con 7 contra 20, receta de `cf01`). En
  la clase el atraso es de 13 a 15 meses, que 2019 no puede medir.
- El ensayo compara cuatro meses de un solo ensamble por estrategia; no elige, y su lectura no se suma a nada.

## 48. Resultados de todos-los-meses

### TM01, etapa 1 (7-dic): ruido de cinco pliegues y umbrales, escritos antes de puntuar ningún brazo en 201910

Respaldo: `resultados/tm01_etapa1.json` (copia de `gs://…/tm01/tm01_etapa1.json`; VM `dmeyf-vm-tm01-e1`, clase de
201910 con `tc05`, `cf01_m25` en el pliegue de 201910 con sus 20 semillas y el pool de 60, train 201903–201908; ruido
en 486,8 s, terminado 14:43 UTC, que es el `inicio_utc` del JSON: el script lo escribe al final). **Controles: cumplidos** (`semillas_del_protocolo`, `muestras_distintas` 60 de 60,
`nulo_igual_a_la_etapa_1` contra R02 y `cuatro_pliegues_iguales` de la fila 0).

| | 201906 | 201907 | 201908 | 201909 | 201910 | Suma de cinco | 201908 a 201910 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R_d (referencia, ensambles de 20 del pool) | 229,44 M | 289,60 M | 205,99 M | 249,92 M | **279,59 M** | | |
| σ_d | 3,13 M | 2,60 M | 1,94 M | 3,21 M | **2,74 M** | σ_S5 = **5,52 M** | σ_fuera3 = **4,65 M** |
| Δ fila 0 (`cf01_m25`, sus 20) | +0,67 M | −0,44 M | +3,59 M | +1,58 M | **−2,27 M** | **+3,13 M** | |

Regla con cinco pliegues: S5 > **11,03 M** y ningún Δ_d < −2·σ_d (−6,26, −5,21, −3,88, −6,42 y **−5,47 M**); para los
brazos de H01, además la suma de 201908 a 201910 > **9,30 M**. La fila 0 queda dentro del ruido; su Δ_201910 negativo
es lo que anticipaba el punto 9: los +5,41 M de cuatro pliegues eran en parte suerte de esas 20 semillas.

**Lo que cada brazo necesita en 201910** (dado lo ya visto en cuatro pliegues; punto 6):

| Brazo | S4 | Δ_201910 necesario | P(pasar sin efecto) | Potencia si el efecto es su media de cuatro |
| --- | --- | --- | --- | --- |
| `cf01_m25_hr` | −1,09 M | > 12,13 M | ≈ 0 | ≈ 0 |
| `cf01_m25_hb` | +2,63 M | > 8,52 M (manda la condición 3) | 0,007 % | 0,02 % |
| `cf01_m25_b305` | +6,11 M | > 4,92 M | 1,4 % | 6,4 % |
| `rango_bz` | +7,15 M | > 3,88 M | 4,1 % | 17,4 % |

Error de la familia: incondicional ≤ 2,9 % (0,7 % por brazo); **condicional a lo ya visto ≤ 5,5 %** (cota de la
unión), más que la guía de ≈ 3,5 % del punto 7 porque σ_201910 (2,74 M) quedó por debajo de la guía y abarata los
umbrales de `b305` y `rango_bz`. La regla no se toca. Lo esperado sigue siendo «no mejora» para los cuatro.

### RE01 (7-dic): ensamble rodante — no entra

Respaldo: `resultados/re01_rodante.json` (VM `dmeyf-vm-tm01-e1`, `tm01_vm.sh rodante`, 695,3 s, sin fabricar: los pools
de `cf01_m25` de R02 y el de 201910 de TM01). N = 6, las mismas 6 semillas en los tres pliegues, 1.000 sorteos.

| Mes d | fresca(6) (R_d) | rodante(18) | Δ_d = rodante − fresca(6) | σ_d | rodante − fresca(18) | rodante − estático de 20 |
| --- | --- | --- | --- | --- | --- | --- |
| 201908 | 204,32 M | 208,98 M | +4,65 M | 3,75 M | +3,03 M | −0,61 M |
| 201909 | 247,37 M | 247,56 M | +0,19 M | 4,30 M | −2,16 M | −3,95 M |
| 201910 | 277,61 M | 274,03 M | −3,58 M | 4,44 M | −5,52 M | −3,28 M |

**S3 = +1,26 M con σ_S3 = 7,00 M (intervalo −12,75 a +15,27 M): no entra** (ningún mes veta). La opción `rodante` queda
apagada en `cf01_m25_t10_rj`.

Lectura (descriptiva, posterior al resultado): sumar los modelos de las dos corridas anteriores da tanto como lo que
cuesta su atraso: contra 18 modelos frescos del mismo pliegue, el rodante gana en 201908 (+3,03 M) y pierde en 201909 y
201910 (−2,16 y −5,52 M): el costo del atraso crece en esos meses, sin que esta medición diga por qué (los lags son los
mismos; solo cambia el largo de las ventanas). **El costo de la cantidad de semillas**, solo: R_d (ensambles de 20 del
pool, etapa 1 de TM01) − R_d de fresca(6) = +1,67, +2,55 y +1,98 M en 201908, 201909 y 201910, ≈ 2 M por mes. La columna
«rodante − estático de 20» compara contra las 20 semillas **particulares** de la fila 0, que en estos meses se desvían de
R_d (+3,59, +1,58 y −2,27 M); por eso fresca(6) queda por debajo de ellas en 201908 y 201909 y por encima en 201910. Es
el costo que el reentrenamiento paga en la corrida a cambio de los meses nuevos; TR01 fijó N por el tiempo (8) y el
ensayo lo muestra, sin decidir.

**RE01 con N = 8 (descriptivo, el N de TR01).** Respaldo: `resultados/re01_rodante_n8.json` (VM `dmeyf-vm-re01`,
`tm01_vm.sh rodante 8`, 711,3 s; las mismas 8 semillas en los tres pliegues, 1.000 sorteos).

| Mes d | fresca(8) (R_d) | rodante(24) | Δ_d = rodante − fresca(8) | σ_d | rodante − fresca(24) | rodante − estático de 20 |
| --- | --- | --- | --- | --- | --- | --- |
| 201908 | 205,03 M | 209,30 M | +4,28 M | 3,16 M | +3,24 M | −0,28 M |
| 201909 | 248,09 M | 247,80 M | −0,29 M | 3,97 M | −2,35 M | −3,70 M |
| 201910 | 278,33 M | 274,14 M | −4,19 M | 3,84 M | −5,57 M | −3,17 M |

**S3 = −0,20 M con σ_S3 = 6,37 M (intervalo −12,94 a +12,54 M): tampoco entraría** (ningún mes veta). La lectura es la
misma que con N = 6: el rodante gana en 201908 y pierde en 201909 y 201910, y contra fresca(24) el atraso cuesta lo
mismo. Con 8 semillas el costo de la cantidad de semillas solo, R_d (ensambles de 20 del pool) − R_d de fresca(8), es
+0,97, +1,83 y +1,25 M (≈ 1,4 M por mes, contra ≈ 2 M con 6). Es descriptivo: la regla se aplicó con N = 6 y la
opción `rodante` sigue apagada.

### TM01, etapa 2 (7-dic): ningún brazo mejora con cinco pliegues

Respaldo: `resultados/tm01_pliegues.json` (VM `dmeyf-vm-tm01-e1`, `tm01_vm.sh evaluar`, 1.064 s; los brazos del pliegue
de 201910 fabricados en `dmeyf-vm-tm01-a` y `-b`, 20 semillas cada uno). **Controles: cumplidos**
(`cuatro_pliegues_iguales` para los seis catálogos, `nulo_igual_a_la_etapa_1` de R02 y de TM01, `mismas_filas`,
`muestras_distintas`, semillas del protocolo). Regla: S5 > 11,03 M, ningún Δ_d < −2·σ_d.

| Brazo | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | **Δ 201910** | S5 | Necesitaba en 201910 | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fila 0 (`cf01_m25`) | +0,67 M | −0,44 M | +3,59 M | +1,58 M | −2,27 M | +3,13 M | | dentro del ruido |
| fila 0b (`cf01_m25_s2`) | | | | | −2,17 M | −1,67 M | | dentro del ruido |
| `cf01_m25_hr` | +0,47 M | −1,66 M | +2,00 M | −1,90 M | −2,93 M | −4,02 M | > 12,13 M | **no mejora** (201908 a 201910: −2,83 M) |
| `cf01_m25_hb` | −0,84 M | +2,68 M | +0,24 M | +0,54 M | −3,97 M | −1,34 M | > 8,52 M | **no mejora** (201908 a 201910: −3,18 M) |
| `cf01_m25_b305` | +0,84 M | −0,78 M | +4,85 M | +1,20 M | +1,87 M | +7,98 M | > 4,92 M | **no mejora** |
| `rango_bz` | +4,13 M | −0,67 M | +3,81 M | −0,12 M | −1,52 M | +5,64 M | > 3,88 M | **no mejora** |

**Lectura pareada contra la fila 0b** (mismas semillas y filas; descriptiva, § 47 punto 5): `cf01_m25_b305` **+9,65 M,
positivo en los cinco pliegues** (+0,35, +1,67, +2,19, +1,40 y +4,03 M); `cf01_m25_hr` −2,35 M; `cf01_m25_hb` +0,33 M;
`rango_bz` +7,31 M. `rango_bz` contra ensambles de 40 semillas del pool: **S40_5 = +3,18 M**. **Potencia incondicional**
con σ_S5 = 5,52 M (punto 7): 99,9 % para +5 M por mes y 100 % para +10 M; 80 % para ≈ +3,0 M por mes.

Ningún pliegue veta. **Candidato: ninguno; la receta de `cf01_m25_t10` y del reentrenamiento es la de `cf01_m25`**
(punto 8 y tarea 1.4). Lectura: los dos brazos de H01 caen en 201910, el mes que su búsqueda nunca vio; `rango_bz`
también; `cf01_m25_b305` sigue positivo en cuatro de cinco pliegues (+1,6 M por mes) sin llegar: es el único que un
cambio siguiente podría volver a mirar, con su propio protocolo.

### W01 (7-dic, descriptiva): la ventana más larga gana en 201910

Respaldo: `resultados/w01_ventanas.json` (VM `dmeyf-vm-tm01-c` fabricó las dos ventanas cortas con las semillas de la
fila 0b). M_201910 con `cf01_m25_s2`: 201907–201908 (2 meses) 275,46 M; 201905–201908 (4 meses) 273,27 M; **201903–201908
(6 meses) 277,42 M**. `riesgo` = no (ninguna ventana corta le gana a la larga por más de 2·σ_201910). Va en el sentido
de la decisión del 7-dic: con el mismo mes validado, más meses de train no pierden. Contra lo que el § 47 esperaba
(6 ≥ 4 > 2), la de 4 meses quedó **por debajo** de la de 2 (−2,19 M, menos de σ_201910 = 2,74 M; comparten semillas).

### TR01 (c), equivalencias (7-dic): el reentrenamiento de la corrida da los mismos modelos

Orden usado: equivalencias (c), tiempo (a), control de tiempo y ensayo (b), el de las tareas 8.1 a 8.4; la
introducción de TR01 en el § 47 los nombra en otro orden.

Respaldo: `resultados/tr01_equivalencia_201910.json`, `_201909.json` y `_201912.json` (VM `dmeyf-vm-tr01`,
`tr01_vm.sh equivalencia`, con `cf01_m25_t10_rj` derivado con 10 semillas solo para medir). El reajuste de la corrida
con la ventana de cada caso, contra los modelos fabricados:

| Mes reentrenado | Contra | Ventana | Filas (positivos) | Mismos modelos (sha256) | Dif. máx. de puntaje | 10 semillas | Pico de memoria |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 201910 | pliegue de 201910 (TM01) | 201903–201908 | 768.499 (7.748) | sí | 0,0 | 250,6 s | 7,5 GB |
| 201909 | pliegue de 201909 (R01) | 201903–201907 | 636.724 (6.558) | sí | 0,0 | 217,8 s | 6,4 GB |
| 201912 | `cf01_m25_t10` (estático) | 201903–201910 | 1.037.551 (10.163) | sí | 0,0 | 331,5 s | 9,7 GB |

Determinismo en 201912: las 10 semillas dos veces dan los mismos sha256, y las 3 primeras solas, los de las 3 primeras de
las 10. **Cumplido:** la recomendación reentrenada y su sustituta son la misma receta, y con la ventana del estático
(M = 201912) el reentrenamiento reproduce sus primeras semillas exactamente.

### TR01 (a), tiempo y N (7-dic): N = 8, escrito antes del control y del ensayo

Respaldo: `resultados/tr01_tiempo.json` (VM `dmeyf-vm-tr01`, `tr01_vm.sh tiempo`). Ventana sintética de 17 meses (la de
202009): 201903–202004 (14 meses reales, 1.900.886 filas) más 202002, 202003 y 202004 repetidos con 3 % de filas extra,
**2.357.514 filas**; con 202001 en plazo 0, T_antes = 29,9 s y T_después = 79,8 s.

| f₁₇ (lectura escalada a 17 meses 50,1 s = 40,4 × 2.357.514 / 1.900.886, + Dataset 19,5 s) | t₁₇ por semilla | Pico de memoria | Plazo (900 − 79,8 − 120) | N = ⌊(0,90·(700,2 − 29,9) − 69,6) / 60,1⌋ | Mes estimado |
| --- | --- | --- | --- | --- | --- |
| 69,6 s | 60,1 s | 25,0 GB (de 64) | 700,2 s | **8** (con la regla vieja del 75 %, 7) | ≈ 660 s |

**N = 8**: `catalogo/estrategias_cf01_m25_t10_rj.json` derivado con 8 semillas (20261124–20261131, las 8 primeras de la
sustituta), ventana 201903…M−2 sin tope, corte heredado, la opción `rodante` apagada (RE01 no entró). El texto
`formula` que escribió la VM en el JSON era el de la versión anterior del código (0,75); se corrigió a mano con una
nota (`nota_formula`): era un texto fijo en el código que `73eb486` no actualizó; N se calculó con 0,90.

### TR01, control de tiempo (8.3, 7-dic): el mes más largo del control deja 309,5 s

Respaldo: `resultados/tr01_control_202001.json` y `_202006.json` (VM `dmeyf-vm-tr01`, `tr01_vm.sh control`,
`scripts/control_de_tiempo.py --catalogo cf01_m25_t10_rj --limite 900`, una carpeta nueva por mes, CPU libre). El
reentrenamiento estuvo disponible los dos meses, con sus 8 semillas.

| Mes | Ventana | Filas (positivos) | Pared del mes | Sobra de 900 s | Reentrenamiento | Pico de memoria del hijo |
| --- | --- | --- | --- | --- | --- | --- |
| 202001 | 201903–201911 (9 meses) | 1.175.074 (11.586) | 426,7 s | 473,3 s | 304,6 s | 11,3 GB |
| 202006 | 201903–202004 (14 meses) | 1.900.886 (16.378) | **590,5 s** | **309,5 s** | 455,7 s | 17,5 GB |

**Pasa.** Plazo aplicado en los dos: 680 s (sin meses medidos en la carpeta, `T_después` = 100 s por omisión).
**202009, estimado (no medido: es un mes reservado):** de 202001 a 202006 el mes crece ≈ 32,8 s por mes de ventana
((590,5 − 426,7) / 5); con 17 meses, ≈ 590,5 + 3 × 32,8 ≈ **689 s** (sobran ≈ 210 s), el reentrenamiento ≈ 455,7 + 3 ×
30,2 ≈ 546 s (dentro del plazo de 680 s) y la memoria ≈ 21 GB; la ventana sintética de TR01 (a) daba un mes de
≈ 660 s y un pico de 25 GB. Es una extrapolación lineal con la cartera de 2020; si un mes de la clase no entra, la
salida es la de la sustituta y el reporte lo dice.

### TR01 (b), ensayo 202001–202006 (8.4, 7-dic): seis meses completos, la salida siempre del reentrenamiento

Respaldo: `resultados/tr01_ensayo.json` (VM `dmeyf-vm-tr01`, `tr01_vm.sh ensayo`, 18:18–19:23 UTC; carpetas
`tr01_ensayo_20261207T181808` con `cf01_m25_t10_rj` y `tr01_v6_20261207T181808` con `cf01_m25`, sin base de registro).
**Verificación: cumplida** (`verificacion_ok`): los seis meses completados, ninguna comprobación de `correr_meses`
fallida, `salida_de` = reajuste los seis meses (`meses_con_la_sustituta` = []), mes más largo **591,7 s**.

| Mes | Total del mes | Reentrenamiento (8 semillas) | Pico de memoria del hijo | Salida de |
| --- | --- | --- | --- | --- |
| 202001 | 432,8 s | 311,1 s | 11,4 GB | reajuste |
| 202002 | 450,4 s | 328,0 s | 12,3 GB | reajuste |
| 202003 | 480,3 s | 355,1 s | 13,4 GB | reajuste |
| 202004 | 521,3 s | 394,9 s | 14,8 GB | reajuste |
| 202005 | 540,2 s | 413,2 s | 16,1 GB | reajuste |
| 202006 | **591,7 s** | 459,0 s | 17,5 GB | reajuste |

La coincidencia de la salida con la sustituta (Jaccard) baja mes a mes: 0,860, 0,811, 0,808, 0,787, 0,758 y 0,708
(202001 a 202006): a medida que la ventana crece, el reentrenamiento se aleja del estático. **Fuente no versionada:**
el resumen de la secuencia (`pruebas/secuencia_202001_202006.json` de la carpeta de ensayo) quedó en la VM borrada y
la carpeta no se respaldó en el bucket (el ensayo corrió sin `--respaldo`); 202002 a 202004 (0,811351, 0,808126 y
0,786784) coinciden con el registro de seguimiento de la VM durante la corrida, y los otros tres son los que informó
quien la orquestó. Desde ahora `experimentos/tr01_ensayo.py` guarda `jaccard_con_la_sustituta` por mes en su resumen
(el ensayo no se rehace por esto). **Confirmado el 7-dic con una fuente guardada (`cierres-de-la-v7`):** los
`diagnosticos/<mes>/reporte.json` de `produccion` con la `v7` (el mismo catálogo, los mismos meses y el mismo commit de
la receta que el ensayo; el reentrenamiento es determinista, TR01 c) dan 0,859580, 0,811351, 0,808126, 0,786784,
0,758430 y 0,708033 (202001 a 202006; `resultados/cierres_v7.json`, con la ruta y el sha256 de cada reporte, leídos
por `scripts/leer_cierres_v7.py`): los seis coinciden con las cifras de arriba, incluidos los tres que venían de quien
orquestó el ensayo. La
secuencia con `cf01_m25` (la `v6`) tardó ≈ 116 a 131 s por mes (del registro de seguimiento de la VM, no versionado).

**Comparación descriptiva** (ganancia en el corte, 2,325 %; los meses cuya clase completa el ensayo):

| Mes | Reentrenamiento (la salida) | Sustituta (`cf01_m25_t10`) | `cf01_m25` (`v6`) |
| --- | --- | --- | --- |
| 202001 | 277,09 M | 271,59 M | 264,99 M |
| 202002 | 45,13 M | 41,83 M | 37,43 M |
| 202003 | 163,65 M | 160,35 M | 160,35 M |
| 202004 | 183,12 M | 169,92 M | 162,22 M |
| **Total** | **669,0 M** | **643,7 M** | **625,0 M** |

Salvedad (del JSON, tal cual): «cuatro meses, un solo ensamble por estrategia, sin σ propio; ±5 M son menos de cinco
clientes. No cambia la receta, N, el corte, la ventana ni cuál es la recomendación.» **No cambia nada:** la decisión es
del 7-dic y estaba escrita antes. La receta, N (8), el corte y la ventana de `cf01_m25_t10_rj` no cambiaron después de
verlo: el último commit que toca `catalogo/estrategias_cf01_m25_t10*.json` antes del ensayo es `c85f570` (8.2, 14:56
hora local = 17:56 UTC), anterior al ensayo (18:18 UTC). Después del ensayo, con la adopción, `estrategias_cf01_m25_t10_rj.json`
se volvió a derivar: cambian solo `creado`, `estado` («ACTIVO desde el 7-dic…») y el texto de `receta.fuentes.semillas`
(la fórmula vigente, 0,90 y 30); la receta, las 8 semillas, la ventana, el plazo (780 s) y el corte son los mismos con
los que corrió el ensayo. `estrategias_cf01_m25_t10.json` (el manifiesto de la fábrica) no se tocó: su `estado` sigue
diciendo «CANDIDATO»; el vigente está en `catalogo.CATALOGOS`.

## 49. MB01 — modelos más baratos (protocolo, escrito antes de medir)

Rama `agustina/modelos-mas-baratos` (cambio de OpenSpec `modelos-mas-baratos`; paso 12 de `docs/MEJORAS.md` § Orden
planeado). Los resultados van al § 50. **Este protocolo se commitea y se pushea antes de cualquier código o VM del
cambio; ninguna VM se crea y ningún número se calcula hasta que el código que mide esté revisado.** Al escribirlo no se
calculó ni se miró ninguna ganancia de la receta nueva.

**Pregunta.** A igual tiempo de la corrida, ¿un ensamble de **N′** modelos de la receta de `cf01_m25` con CONTINUA al
10 % (f = 0,10, peso 10) le gana, o al menos no le pierde, al reentrenamiento vigente de M25 con **N = 8**? Lo que el
§ 48 muestra que paga el reentrenamiento es la cantidad de semillas (RE01 con N = 8: ≈ 1,4 M por mes por debajo de los
ensambles de 20). Una semilla con f = 0,10 tarda ≈ 0,60 de una con f = 0,25 (§ 26 y
`resultados/m01_exploratorio_f010.json`), así que en el mismo plazo entran más.

**Por qué una regla de no pierde.** El techo esperado es ≈ +0,9 a +1,0 M por mes (paso 12 de `docs/MEJORAS.md`: de 8 a
≈ 14 semillas, suponiendo que un modelo con f = 0,10 vale lo mismo que uno con f = 0,25, lo que no está demostrado).
Con cinco pliegues eso da S5 ≈ 4,5–5 M contra el umbral de mejora de 11,03 M (σ_S5 = 5,52 M, § 48): la regla de mejora
lo vería ≈ 7–8 % de las veces (§ 47, punto 7). Como en M01 (§ 25: «acá no se busca ganar: se busca **no perder**»), lo
que justifica cambiar la receta es el tiempo: con la receta más barata entran más modelos en el mismo plazo, y lo que
hay que descartar es que pierda.

**Lo que no cambia respecto del § 47** (siguen valiendo): 2019 solo para elegir; los cinco pliegues (validación
201906–201910, train 201903…d−2, `evaluacion/pliegues.py`); la métrica de la banda (promedio de la curva de ganancia
entre ⌈0,020·n⌉ y ⌈0,035·n⌉); 2020 solo para el reloj y para un ensayo descriptivo; **202007 en adelante no se toca**.

### Paso 0 — declaraciones

**1. Una sola palanca.** La receta nueva es la de `cf01_m25` (las 760 variables, el tratamiento «último valor», el
target versión 2, los hiperparámetros con `min_data_in_leaf` 200, las 300 rondas, `max_bin` 255 y
`data_random_seed` 1) con **una** diferencia: el muestreo de CONTINUA con **f = 0,10 y peso 10** (todas las BAJA+1 y
BAJA+2; `round(0,10 · n_continua)` CONTINUA elegidas con `numpy.random.default_rng(semilla)`, como
`entrenamiento.fabrica.muestra_continua`). **No entran en esta medición:** bajar `max_bin`, acelerar la lectura de las
variables ni ningún otro ahorro de tiempo; si se proponen, van después, cada uno declarado y medido aparte.

**2. Nombres de catálogo** (ninguno existe en `catalogo/` ni en `catalogo.CATALOGOS`; comprobado el 7-dic).
`cf01_m10` ya existe (el exploratorio de M01, § 26: la receta de `cf01` con f = 0,1 entrenada con 201903–201906) y
**no se reusa**: es otro catálogo, con otras semillas y otra ventana, y sus modelos dicen M01.

| Catálogo | Qué es | Cuándo se crea |
| --- | --- | --- |
| `cf01_m25_c10` | `cf01_m25` con el binario a f = 0,10 y peso 10, **60 semillas 20261244–20261303**, solo el binario (el multiclase queda el de `cf01_m25` y no se fabrica). Se fabrica solo como variante de los pliegues; nunca se publica | paso 2 |
| `cf01_m25_c10_t10` | la sustituta estática: el binario de la receta nueva con **201903–201910** y las semillas del catálogo **20261124–20261143** (o las primeras N′ si N′ > 20); el multiclase es el de `cf01_m25_t10`, los mismos archivos y sha256 | solo si se adopta |
| `cf01_m25_c10_t10_rj` | el activo si se adopta: el binario de `cf01_m25_c10_t10` reentrenado en cada corrida con 201903…M−2 y las primeras **N′** semillas, con `cf01_m25_c10_t10` de sustituta (como `cf01_m25_t10_rj`) | solo si se adopta |

**3. Semillas.** Los pools de M25 de los pliegues se fabricaron con `fabrica --semillas-extra 60` sobre las 20 del
catálogo: son **20261144–20261203** (`pliegues.SEMILLAS_POOL`). Para la receta nueva se usan **otras 60, que nada usó:
20261244–20261303** (las usadas hasta hoy son 20261124–20261208 y 20261224–20261243). No se repiten las del pool de
M25 porque, con la misma semilla, la muestra de f = 0,10 es **un subconjunto** de la de f = 0,25 (`Generator.choice`
sin reposición toma las primeras posiciones de la misma permutación; comprobado con numpy 2.5.2 sobre 700.000 índices,
semillas 20261144 y 20261203: el 100 % de las CONTINUA de f = 0,10 está en la muestra de f = 0,25). Con semillas
repetidas los dos pools estarían correlacionados semilla a semilla y el ruido nulo de M25 contra M25 (punto 6 del
paso 2) no sería la escala de la diferencia.

**4. Sorteos.** **1.000 sorteos con semilla 20261207**, la de RE01: en cada sorteo, una permutación de las 60
posiciones (`numpy.random.default_rng(20261207).permutation(60)`, una por sorteo, **la misma en los cinco pliegues**,
como RE01 y `pliegues.ruido_nulo`). Se usa la de RE01 y no la de R02/TM01 (20261203) para que el lado de M25 de cada
sorteo sea exactamente el de RE01 con N = 8 (`resultados/re01_rodante_n8.json`) y sirva de control (punto 8 del paso 2).

**5. VMs y costo.** `n2-highmem-8` nuevas, STANDARD, **a lo sumo 4 a la vez**, borradas al terminar y anotadas en
`docs/nube.md`. Estimado:

| Paso | VMs | VM-hora (estimada) |
| --- | --- | --- |
| 1: tiempo (cadena de 2020, 202001 con plazo 0, dos recetas × 10 semillas en la ventana sintética) | 1 | ≈ 1,25 |
| 2: pools de `cf01_m25_c10` en los cinco pliegues (300 modelos), ruido nulo y `evaluar` | 2 | ≈ 2,75 |
| **Medición** | | **≈ 4** |
| Adopción: `cf01_m25_c10_t10` (20 binarios), equivalencias, control de tiempo y ensayo | 1 | ≈ 2,5 |
| Adopción: `produccion` rehecha con la `v8` | 1 | ≈ 1,5 |
| **Total si se adopta** | | **≈ 8** |

**Tope declarado: 6 VM-hora para la medición (pasos 1 y 2) y 12 VM-hora en total.** Si un paso fuera a pasar el tope
(una fábrica cortada que hay que rehacer, una VM más lenta), **se para y se informa** a Agustina antes de crear otra
VM; el tope no se estira solo. Una fábrica cortada se rehace en una **VM nueva y con la carpeta del bucket vacía**
(`muestras_distintas` falla con modelos reanudados).

### Paso 1 — tiempo y N′ (solo reloj; ninguna ganancia)

**6. Medición, como TR01 (a)** (§ 47 y § 48), con `experimentos/tr01_tiempo.py` (el código del proceso hijo:
`reajuste.datos_de_la_semilla` y `un_modelo`), en **una** `n2-highmem-8` nueva, CPU libre, sin otro proceso:

- carpeta preparada con `cf01_m25_t10_rj` hasta 202006 (`scripts/tr01_vm.sh tiempo`, mismos pasos) y la **ventana
  sintética de 17 meses** de TR01 (a): 201903–202004 más 202002, 202003 y 202004 repetidos con 3 % de filas extra;
- **T_antes y T_después**: un 202001 con `DMEYF_REAJUSTE_PLAZO_S=0` en esa misma VM (una lectura, como TR01);
- **las dos recetas en la misma sesión, una después de la otra**: primero la de la carpeta (M25, f = 0,25), después la
  misma con el muestreo pisado a f = 0,10 y peso 10 solo para el reloj (opción nueva `--fraccion 0.10` de
  `tr01_tiempo`; los modelos no se puntúan y se borran). **10 semillas cada una** (20261124–20261133);
- **estadístico**: t₁₇ = **media** del tiempo por semilla de las 10 (como TR01; se informan también la mediana y el
  máximo); f₁₇ = lectura de los 14 meses × n₁₇/n₁₄ + armar el `Dataset` binado de los 17 (una lectura); el pico de
  memoria del proceso;
- resúmenes `resultados/mb01_tiempo_m25.json` y `resultados/mb01_tiempo_c10.json`.

**7. N′, con la fórmula de TR01 sin cambios:**

    plazo = min(780, 900 − T_después − 120)
    N′ = min(30, ⌊(0,90·(plazo − T_antes) − f₁₇′) / t₁₇′⌋)          (f₁₇′, t₁₇′: los de f = 0,10)

**Mínimo 5.** Con los números de TR01 (a) y t₁₇′ ≈ 0,6025 × 60,1 ≈ 36,2 s, la guía es **N′ = 14** (paso 12 de
`docs/MEJORAS.md`). El N de M25 de la misma sesión (con su f₁₇ y t₁₇) se informa como **control**: tiene que dar 8, el
de TR01. Si no da 8, **se para y se informa** a Agustina antes del paso 2 (la sesión no sería comparable con la que
fijó N = 8). Si **N′ ≤ 8**, la receta no deja entrar más modelos y el cambio **termina acá**: «no se adopta», sin
fabricar ningún pool. Si N′ > 20, la sustituta estática se fabrica con N′ binarios (las primeras N′ semillas desde
20261124), porque el reentrenamiento usa las primeras N′ de su sustituta.

**N′ lo fija el tiempo, nunca una ganancia: se escribe en el § 50 y se commitea antes de puntuar ningún pliegue.**

### Paso 2 — pools en los cinco pliegues y la regla

**8. Qué se fabrica y qué se reusa.** Solo el **binario**: el reentrenamiento de la corrida entrena solo el binario
(`reajuste.py` y `catalogo.validar_reajuste`: una estrategia de reajuste es binaria; el multiclase es una alternativa
estática que no se reentrena), así que no se fabrica ningún multiclase en los pliegues.

- **Se fabrica:** `cf01_m25_c10` en cada pliegue d (train `pliegues.train_de(d)`, 60 semillas 20261244–20261303),
  `python -m entrenamiento.fabrica --catalogo cf01_m25_c10 --objetivo binary --meses <train de d> --modelos …`, en
  `gs://agustinarazanov_buckito2026/mb01/pliegues/<d>/cf01_m25_c10/` (una carpeta por pliegue, con el manifiesto y el
  informe de la fábrica).
- **Se reusa sin reentrenar:** los pools de `cf01_m25` (80 modelos por pliegue: las 20 del catálogo y las 60 del pool),
  de `gs://agustinarazanov_buckito2026/r02/pliegues/<d>/cf01_m25/` para 201906–201909 (R02, § 40) y de
  `gs://agustinarazanov_buckito2026/tm01/pliegues/201910/cf01_m25/` para 201910 (TM01, § 48). Esas carpetas solo se
  leen. **Antes de usarlos**, cada archivo se comprueba contra el sha256 del manifiesto de su carpeta
  (`r01_pliegues.verificar_modelos`); el manifiesto tiene que decir el train del pliegue (`pliegues.comprobar_ventana`)
  y las semillas del protocolo en su orden (20261124–20261143 y 20261144–20261203). Como esos manifiestos viven en el
  bucket, el ancla versionada es la métrica: el control `m25_igual_a_re01_n8` (punto 12).

**9. Los dos brazos de cada sorteo** (las 60 posiciones de la permutación, punto 4):

- **nuevo(N′)**: las posiciones `orden[:N′]` del pool de `cf01_m25_c10` del pliegue d;
- **M25(8)**: las posiciones `orden[:8]` del pool de 60 de `cf01_m25` del pliegue d (fresca(8) de RE01);
- **nula(8)**: las posiciones `orden[8:16]` del mismo pool de M25 (disjuntas de M25(8); la nula(8) de RE01).

Las mismas posiciones en los cinco pliegues: la corrida usa las mismas semillas todos los meses. Las dos piscinas son
semillas distintas, así que usar la misma permutación en las dos no las correlaciona. Métrica: `pliegues.ganancia_banda`
del promedio de probabilidades, con la clase de cada mes como en el § 47 (la de 201907 y la de 201910, de sus archivos).

**10. Diferencia y ruido.** Por sorteo y pliegue, **Δ_d = M_d(nuevo(N′)) − M_d(M25(8))**; **S5 = Σ_d Δ_d**. Las
cantidades de la regla son las **medias sobre los 1.000 sorteos**: Δ̄_d y S̄5 = Σ_d Δ̄_d.
**σ_d** = desvío, sobre los mismos sorteos, de M_d(M25(8)) − M_d(nula(8)): el ruido nulo de **8 contra 8** de M25;
**σ_S5** = desvío de su suma en los cinco pliegues. Se usa **N = 8** porque es el ensamble que hoy produce la salida y
el de RE01 (§ 47: el ruido de N contra N con el N de la corrida); es la escala de cuánto difieren dos ensambles de la
corrida entre sí. Para 201908–201910, σ_d tiene que dar el de RE01 con N = 8 (3,16, 3,97 y 3,84 M; punto 12).
**σ_d, σ_S5 y R_d(8) de los cinco pliegues se calculan solo con los pools de M25 (modo `nulo`), se escriben en el § 50
y se commitean antes de puntuar ningún modelo de `cf01_m25_c10`.**

**11. Regla de adopción** (escrita antes de calcular nada). La receta nueva **se adopta** solo si se cumplen las tres:

1. **S̄5 ≥ 0** (a igual tiempo, el ensamble de N′ no pierde, sumado en los cinco pliegues);
2. **ningún pliegue veta: Δ̄_d ≥ −2·σ_d** en los cinco;
3. **el control del corte pasa** (punto 13).

Si alguna falla: **«no se adopta»**, se escribe en el § 50, en la Sección 6 de `docs/MEJORAS.md` (fila nueva) y en el
paso 12 de su § Orden planeado, y el cambio **termina ahí**: las tareas de adopción se saltean y se anota por qué. La
regla no se cambia después de ver los números, y no se agrega otra condición.

**12. Controles** (la medición termina con error si alguno falla): sha256 de cada modelo contra el manifiesto de su
carpeta; train del pliegue; `semillas_del_protocolo` (las 80 de M25 y las 60 de `cf01_m25_c10`, en su orden);
`muestras_distintas` (60 huellas de filas distintas en cada pliegue de `cf01_m25_c10`); `mismos_clientes` (las dos
piscinas puntúan los mismos clientes con la misma clase en cada pliegue); **`m25_igual_a_re01_n8`**: R_d(8) y σ_d de
201908, 201909 y 201910 iguales a los de `resultados/re01_rodante_n8.json` (tolerancia relativa 1e-9); **`fila0_igual`**:
la métrica de las 20 semillas del catálogo de `cf01_m25` en cada pliegue igual a la de `resultados/tm01_etapa1.json`;
**`nulo_escrito`**: σ_d, σ_S5 y R_d(8) recalculados al evaluar iguales a los de `resultados/mb01_nulo.json` commiteado;
**`n_prima_escrito`**: N′ leído de `resultados/mb01_tiempo_c10.json` commiteado (sin ese archivo, `evaluar` se niega).

**13. Control del corte**, a partir del de transferencia de M01 (§ 25–26), donde f = 0,10 **no habría cumplido** (0,0485
contra el tope de 0,0286). El corte de la receta nueva **se hereda: 2,325 %**, el del binario de `cf01_m25` (no se
vuelve a derivar con los mismos cinco pliegues: sería elegir otra cosa sin regla propia, como decidió
`todos-los-meses`). El control comprueba que ese corte le sirve a la receta nueva tanto como a M25. Se calcula con el
**ensamble de las 60 semillas de cada pool** en cada pliegue (la curva más estable de cada receta; la posición del
máximo es una propiedad de la receta, no del sorteo), con la curva suavizada (`ganancia.suavizar`, ventana 501) y la
grilla de fracciones de E01 (0,25 % a 8 % de a 0,025 %, `e01_binario_vs_multiclase.FRACCIONES`):

- **C1, transferencia** (la de M01 llevada a los pliegues): para cada par ordenado de pliegues (e, m), e ≠ m, la
  fracción minimax elegida con la curva del pliegue e (`ganancia.corte_minimax` con un solo mes) aplicada en el
  pliegue m; arrepentimiento = 1 − G̃_m(⌈f·n_m⌉) / máx G̃_m. T = el peor de los 20 pares. **Pasa si
  T(`cf01_m25_c10`) ≤ T(`cf01_m25`) + τ**, con **τ = 0,858 %** (0,008582: el τ del binario de `cf01`, § 13 y § 25, el
  mismo margen del tope de M01).
- **C2, el corte heredado**: arrepentimiento en 2,325 % en cada pliegue, a_d = 1 − G̃_d(⌈0,02325·n_d⌉) / máx G̃_d.
  **Pasa si la media de a_d en los cinco pliegues de `cf01_m25_c10` ≤ la de `cf01_m25` + τ** (la media y no cada
  pliegue: el arrepentimiento en una sola fracción de un solo pliegue es ruidoso, y C1 ya mira el peor caso).

El control del corte pasa si pasan C1 y C2.

**14. Se informa además, sin entrar en la regla:** Δ̄_d por pliegue, S̄5 ± 2·σ_S5, la proporción de sorteos con S5 ≥ 0;
**nuevo(8) − M25(8)** (a igual cantidad de modelos: si un modelo con f = 0,10 vale menos que uno con f = 0,25, que es el
supuesto del techo); **nuevo(20) − R_d(20)** con la regla de mejora de cinco pliegues (S5 > 11,03 M; se espera «no
mejora»); C1 y C2 de cada receta con sus fracciones; el corte MVE de cada pool por pliegue.

**15. Lo que la regla quiere decir, dicho antes de calcular.** La incertidumbre de S̄5 no viene de los sorteos (1.000)
sino de **qué 60 semillas tiene cada pool**. Como guía (suponiendo que la varianza de un ensamble va como 1/N y que un
modelo de f = 0,10 varía como uno de f = 0,25): el desvío de S̄5 es ≈ σ_S5(8)·√(8/60) ≈ 0,37·σ_S5(8). Escalando el
σ_S3 = 6,37 M de RE01 con N = 8 a cinco pliegues, σ_S5(8) ≈ 8,2 M y ese desvío ≈ 3 M. Entonces, con un efecto
verdadero de δ por mes, P(S̄5 ≥ 0) ≈ Φ(5·δ / 3 M): **≈ 93 % con +0,9 M** (el techo), **50 % sin efecto**, ≈ 20 % con
−0,5 M y **≈ 5 % con −1 M** por mes. Sin efecto se adopta la mitad de las veces, y es a propósito: «no pierde» incluye
«da lo mismo», y el mecanismo (más modelos en el mismo plazo) va a favor. Lo que la regla cuida es no adoptar una
pérdida de ≈ 1 M por mes o más, y el veto, una pérdida concentrada en un pliegue. Estas cifras se recalculan con el
σ_S5(8) del modo `nulo` y se escriben en el § 50 antes de puntuar `cf01_m25_c10`.

### Si se adopta (solo entonces, cada paso escrito en el § 50 antes del siguiente)

**16. Sustituta estática `cf01_m25_c10_t10`:** el binario de la receta nueva con 201903–201910 (20 semillas,
20261124–20261143, o N′ si N′ > 20); el multiclase es el de `cf01_m25_t10` (mismos archivos y sha256; se baja a la
carpeta de la fábrica antes de fabricar, que lo reanuda sin reentrenar). Corte del binario **heredado 2,325 %** (el que
probó el control del corte, punto 13) y del multiclase, 3,525 % (es el mismo modelo). `validacion` dice que no tiene
validación propia, que la receta sale de MB01 y el corte de `cf01_m25`. En una VM nueva, carpeta vacía; `--subir` a
`gs://…/catalogo/cf01_m25_c10_t10/`.

**17. `cf01_m25_c10_t10_rj`** derivado con **N′** (`catalogo derivar --catalogo cf01_m25_c10_t10_rj --semillas N′`),
la opción `rodante` apagada, el plazo de 780 s de `cf01_m25_t10_rj`.

**18. Equivalencias** (como TR01 (c), § 48): el reentrenamiento de M = 201912 (201903–201910) reproduce las primeras N′
semillas del binario de `cf01_m25_c10_t10` (**mismo sha256**); dos veces el mismo mes dan los mismos sha256, y con 3
semillas, los primeros 3 de N′. La equivalencia con los modelos de un pliegue de TR01 (c) no se repite: los pools de
`cf01_m25_c10` tienen otras semillas que el catálogo. Si un sha256 difiere, se escribe la mayor diferencia de puntaje
y no se sigue hasta entender por qué.

**19. Control de tiempo:** `scripts/control_de_tiempo.py --catalogo cf01_m25_c10_t10_rj --limite 900` en 202001 y
202006 (carpeta nueva por mes, CPU libre); se escribe cuánto sobra de 900 s en `docs/tiempos.md` y el mes de 202009
extrapolado como en el § 48. Si el mes más largo pasa 900 s o el reentrenamiento no queda disponible, no se adopta y
se escribe por qué.

**20. Ensayo 202001–202006** con `cf01_m25_c10_t10_rj`: seis meses completados, salidas válidas
(`scripts/verificar_salida.py`), de qué estrategia salió cada mes. **Comparación solo descriptiva** de 202001–202004
contra el reentrenamiento de M25 (la `v7`: 277,09, 45,13, 163,65 y 183,12 M, § 48; el reentrenamiento es determinista,
TR01 (c)). **No decide nada**: la receta, N′, el corte y la ventana no cambian por lo que muestre.

**21. Versión de la clase** (`docs/OPERACION.md` § Versión de la clase, pasos 1 a 4): `catalogo.ACTIVO =
"cf01_m25_c10_t10_rj"`; merge; etiqueta nueva `clase-cf01-m25-v8` y borrar la `v7`; **exportar y archivar
`produccion` antes de vaciarla** (a `gs://…/archivo/produccion-v7/` y a la notebook); vaciar; rehacerla en una VM desde
la etiqueta (202001–202006) y **comprobar la restauración** («carpeta y base coinciden»). Crear la VM de la clase
(`scripts/vm_clase.sh`) solo si Agustina lo pide.

**Limitaciones conocidas de antemano:**

- **No es una mejora medida.** La regla es de no pierde; si se adopta, la Sección 6 lo dice así y la fila no es
  sumable con las de mejora.
- **Es otra lectura más de 201906–201910** (la sexta o más de 201906–201909, la tercera de 201910). Los brazos son
  pools nuevos, pero los meses ya decidieron otras cosas.
- **El ruido es solo de semillas**, no de meses: cinco pliegues, no independientes. Cada pool tiene 60 semillas: σ
  tiene un error relativo de ≈ 9 % y S̄5 el desvío del punto 15.
- **Las ventanas de los pliegues tienen 2 a 6 meses; la corrida de la clase, 15 a 17.** Que f = 0,10 no pierda con
  ventanas cortas no garantiza lo mismo con 17 meses (con más filas, el 10 % de CONTINUA son más filas absolutas, lo
  que va a favor, pero no se mide).
- **`min_data_in_leaf` cuenta filas, no pesos** (§ 25): con f = 0,10 una hoja de 200 filas pesa hasta 10 veces más.
  Los hiperparámetros no se tocan (una sola palanca).
- **El tiempo de 202007–202009 es una extrapolación** (como en el § 48): si un mes de la clase no entra, sale la
  sustituta y el reporte lo dice.
- **El control del corte usa τ de `cf01`** (20 semillas, 201908 y 201909): es el margen que usó M01, no uno medido
  para los pliegues.

## 50. Resultados de MB01

### Paso 1 — tiempo y N′ (8-dic, `dmeyf-vm-mb01-tiempo`, commit `5010acf`)

`scripts/mb01_vm.sh tiempo` en una `n2-highmem-8` nueva (STANDARD, 8 hilos), con la ventana sintética de 17 meses de
TR01 (a) y las dos recetas en la misma sesión, primero M25 (`resultados/mb01_tiempo_m25.json` y
`resultados/mb01_tiempo_c10.json`; log en `gs://agustinarazanov_buckito2026/mb01/logs/tiempo_20261208T010741.log`).
Sin ganancias: no se puntuó ningún modelo.

| Receta | t₁₇ media | mediana | máximo | f₁₇ | T_antes | T_después | plazo | N |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cf01_m25` (f = 0,25, peso 4) | 61,3 s | 61,0 s | 63,4 s | 73,1 s | 30,3 s | 81,5 s | 698,5 s | **8** |
| `cf01_m25_c10` (f = 0,10, peso 10) | 29,4 s | 29,4 s | 29,9 s | 70,1 s | 30,3 s | 81,5 s | 698,5 s | **N′ = 18** |

- **Control de la sesión:** el N de M25 es 8, el mismo de TR01 (§ 48: t₁₇ 60,1 s, f₁₇ 69,6 s, N = 8), así que el
  reloj de esta VM es comparable y se sigue (§ 49, punto 7).
- **N′ = min(30, ⌊(0,90 · (698,5 − 30,3) − 70,1) / 29,4⌋) = ⌊18,07⌋ = 18** (mínimo 5). Una semilla con f = 0,10 tarda
  0,48 de una con f = 0,25, menos que el ≈ 0,60 de M01 que usaba la guía del paso 12 de `docs/MEJORAS.md` (N ≈ 14);
  f₁₇′ casi no cambia (70,1 contra 73,1 s), como suponía la guía.
- **Memoria:** pico de 25,0 GB en las dos recetas (`pico_memoria_mb` 25.005 y 25.002), igual al de TR01 en la misma
  ventana; sobra de 64 GB.
- **Orden:** c10 corrió segundo; su lectura pudo beneficiarse de la caché de disco (f₁₇′ 3 s menor). Con f₁₇′ = 73,1 s,
  N′ seguiría siendo 17,97 → 17; la diferencia no cambia que N′ > 8, y la regla usa el N′ escrito acá: **18**.

N′ = 18 > 8: sigue el paso 2. Este resultado se commitea y se pushea antes de fabricar ningún pool.

### Paso 2 — ruido nulo de M25 (8-dic, `dmeyf-vm-mb01-nulo`, commit `c2d50f5`)

`scripts/mb01_vm.sh nulo`: solo los pools de `cf01_m25` (80 modelos por pliegue, bajados para leer de
`gs://…/r02/pliegues/` y `gs://…/tm01/pliegues/201910/`, sha256 contra sus manifiestos), 1.000 sorteos con la semilla
20261207, M25(8) = `orden[:8]` contra nula(8) = `orden[8:16]` (`resultados/mb01_nulo.json`; log en
`gs://…/mb01/logs/`). Ningún modelo de `cf01_m25_c10` existía todavía.

| Pliegue | R_d(8) | σ_d | veto (−2·σ_d) |
| --- | --- | --- | --- |
| 201906 | 227,94 M | 4,43 M | −8,86 M |
| 201907 | 288,71 M | 3,74 M | −7,47 M |
| 201908 | 205,03 M | 3,16 M | −6,32 M |
| 201909 | 248,09 M | 3,97 M | −7,93 M |
| 201910 | 278,33 M | 3,84 M | −7,67 M |

- **σ_S5 = 8,20 M.** Con N = 8 el ruido es mayor que el de los ensambles de 20 del § 48 (5,52 M), como se
  esperaba.
- **Controles:** `m25_igual_a_re01_n8` verdadero (R_d y σ_d de 201908, 201909 y 201910 iguales a los de
  `resultados/re01_rodante_n8.json`: 3,16, 3,97 y 3,84 M); `fila0_igual` verdadero (contra `resultados/tm01_etapa1.json`);
  semillas del protocolo en orden.
- **Guía del punto 15, recalculada:** desvío de S̄5 ≈ 2,99 M; probabilidad de adoptar
  ≈ 93 % con +0,9 M por mes, 50 % sin efecto, 20 % con −0,5 M y 5 % con −1 M (mismos supuestos del § 49).

Este resultado se commitea y se pushea antes de puntuar ningún modelo de `cf01_m25_c10`.

### Paso 2 — pools y regla (8-dic, `dmeyf-vm-mb01-a` y `dmeyf-vm-mb01-b`, commit `0cf8641`)

`scripts/mb01_vm.sh pool` en dos VMs nuevas, con las carpetas del bucket vacías (201906–201908 en una y 201909–201910
en la otra; 60 modelos de `cf01_m25_c10` por pliegue en `gs://…/mb01/pliegues/<d>/cf01_m25_c10/`), y
`scripts/mb01_vm.sh evaluar` en la que terminó última (`resultados/mb01_baratos.json`; logs en `gs://…/mb01/logs/`).
1.000 sorteos con la semilla 20261207: nuevo(18) = `orden[:18]` del pool de `cf01_m25_c10` contra M25(8) =
`orden[:8]` del de `cf01_m25`, con N′ = 18 y el nulo leídos de los archivos commiteados.

**Controles** (punto 12): todos verdaderos: sha256 y train de cada pliegue, semillas del protocolo, semillas sin cruce
con el pool de M25, la receta de los manifiestos igual a la del catálogo commiteado, `mismos_clientes`,
`muestras_distintas` (60 de 60 en cada pliegue), `m25_igual_a_re01_n8`, `fila0_igual`, `nulo_escrito` y
`n_prima_escrito`.

| Pliegue | M(nuevo(18)) | M(M25(8)) | Δ̄_d | σ_d | veto (−2·σ_d) | ¿veta? |
| --- | --- | --- | --- | --- | --- | --- |
| 201906 | 229,73 M | 227,94 M | **+1,79 M** | 4,43 M | −8,86 M | no |
| 201907 | 289,76 M | 288,71 M | **+1,05 M** | 3,74 M | −7,47 M | no |
| 201908 | 211,22 M | 205,03 M | **+6,19 M** | 3,16 M | −6,32 M | no |
| 201909 | 254,22 M | 248,09 M | **+6,14 M** | 3,97 M | −7,93 M | no |
| 201910 | 280,29 M | 278,33 M | **+1,96 M** | 3,84 M | −7,67 M | no |

- **Condición 1, S̄5 ≥ 0: se cumple.** S̄5 = **+17,13 M** (S̄5 ± 2·σ_S5: de +0,73 a +33,53 M; σ_S5 = 8,20 M).
- **Condición 2, ningún pliegue veta: se cumple.** Los cinco Δ̄_d son positivos.
- **Condición 3, control del corte: no se cumple.** C1 (transferencia en los 20 pares de pliegues) pasa: peor
  arrepentimiento 7,63 % contra 7,18 % de M25, tope 8,04 %. **C2 (arrepentimiento medio en el
  corte de 2,325 %) falla:** 3,89 % contra 2,64 % de M25, tope 3,50 % (M25 + τ = 0,8582 %).

| Pliegue | arrepentimiento en 2,325 %, `cf01_m25` | `cf01_m25_c10` |
| --- | --- | --- |
| 201906 | 7,18 % | 9,58 % |
| 201907 | 1,41 % | 1,42 % |
| 201908 | 2,51 % | 5,14 % |
| 201909 | 0,00 % | 0,56 % |
| 201910 | 2,11 % | 2,75 % |

**Decisión: no se adopta** (la regla del § 49, punto 11, pide las tres; falla C2). La regla no se cambia después de ver
los números. Los grupos de adopción (7 y 8) no se hacen; el catálogo activo sigue siendo `cf01_m25_t10_rj` y la etiqueta,
`clase-cf01-m25-v7`.

**Lectura** (descriptiva, no cambia la decisión): a igual tiempo, la receta de f = 0,10 rinde más en la banda de 2,0 a
3,5 % en los cinco pliegues, pero en el corte heredado de 2,325 % queda más lejos de su propio máximo que M25 (sobre
todo en 201906 y 201908), y la regla juzga el corte que se usaría. El JSON guarda el arrepentimiento relativo al máximo
de cada curva, no la ganancia en 2,325 %, así que de acá no se lee cuál de las dos gana en el corte. El corte MVE de
cada pool en cada pliegue (`cf01_m25` y `cf01_m25_c10`): 201906: 4,000 % y 3,775 %; 201907: 3,200 % y 2,975 %; 201908:
3,550 % y 3,100 %; 201909: 2,225 % y 2,450 %; 201910: 3,125 % y 3,325 %. **El corte de 2,325 % se eligió para `cf01_m25`
con 201908 y 201909** (§ 25), así que en esos dos pliegues C2 está dentro de la muestra para M25 (su arrepentimiento en
201909 es ≈ 0). La decisión no depende de eso: con los otros tres pliegues (201906, 201907 y 201910) C2 también falla,
4,59 % contra 3,57 % (diferencia de 1,02 puntos, mayor que τ = 0,86). Adoptarla pediría un corte propio, y no queda
ningún mes de 2019 con clase fuera de los pliegues para elegirlo sin mirar los mismos meses que la juzgan (§ 47): sería
otro cambio, con su protocolo.

**Descriptivos del punto 14** (no entran en la regla): S5 ≥ 0 en el 100 % de los 1.000 sorteos; nuevo(8) − M25(8) suma
+11,80 M (a igual cantidad de semillas, la receta nueva también rinde más en la banda); nuevo(20) contra R_d(20) con la
regla de mejora de cinco pliegues: S5 = +11,08 M contra el umbral de 11,03 M, ningún pliegue veta (pasaría por 0,05 M;
con la banda, no con el corte).
