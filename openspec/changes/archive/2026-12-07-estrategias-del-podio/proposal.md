# Proposal

## Why

El criterio de exploración pide estrategias propias y justificadas, lejos de la receta del baseline. Las dos del
catálogo son un binario y un multiclase con variables básicas. `docs/antecedentes/competencia-1/podio.md` y
`backlog.md` tienen leídos del código los mecanismos de los tres primeros de la Primera Competencia. Quedó afuera de
`esqueleto-del-pipeline` desde la primera versión.

## What Changes

Candidatas, a elegir una o dos y medir con 2019 contra el catálogo vigente, con semillas pareadas:

- **Multiclase con segunda etapa** y BAJA+1 y BAJA+2 tratadas distinto. El equipo ya midió una variante (multiclase con
  BAJA+1 a peso 0,5 contra 1, prueba E02) y no la adoptó.
- **Un modelo por profundidad de historia**: los clientes sin lags o con pocos meses van a un modelo propio.
  `modelo-de-respaldo` usa la misma idea (un modelo sin variables históricas) para los meses rotos; conviene decidir
  los dos juntos. Nota (7-dic, `modelo-de-respaldo`, `docs/PLAN_PRUEBAS.md` § 44): un modelo sin historia pierde
  −70,39 M en meses sanos y no salva en meses rotos; no hay respaldo.
- **Rangos de cero fijo** por mes para los montos (positivos en (0,1], negativos en [−1,0), el cero queda cero).
  Es parte de E03 de `docs/PLAN_PRUEBAS.md` (pendiente). Se superpone con `correccion-por-inflacion`: la elección entre
  las dos se hace acá, al encarar este cambio.
- **Ensamble por rango** de 20 o más semillas, en vez de promedio de probabilidades.
- **Combinación por rangos del binario y el multiclase** del catálogo: es E04 de `docs/PLAN_PRUEBAS.md` (pendiente,
  costo bajo: usa predicciones guardadas, sin reentrenar). Las predicciones guardadas son las de E01 (catálogo viejo,
  target versión 1); con el catálogo vigente hay que volver a generarlas. Es el único ensamble de modelos distintos que
  ya tiene protocolo. En autoresearch, los únicos ensambles que sumaron fueron de modelos distintos, aunque no siempre:
  sumar un RandomForest o extremely randomized trees perdió (ver abajo).
- **Submuestreo de CONTINUA distinto por semilla** (`pos_bagging_fraction` / `neg_bagging_fraction`). Se superpone con
  `muestreo-de-continua`, que lo resuelve si se adopta con la muestra por semilla.
  **Nota (2-dic, `docs/PLAN_PRUEBAS.md` § 26):** M01 midió exactamente esto (muestra de CONTINUA distinta por semilla,
  con peso 1/f) y f = 0,25 cumple la regla de no perder, sin ganar más que el ruido entre muestras. Sale del podio como
  estrategia que busca ganancia: queda en `muestreo-de-continua` como ahorro de tiempo de entrenamiento.
- **El corte por la meseta y no por el pico**, la «regla del margen» del postmortem: no pasar de la última banda de
  1.000 clientes cuya tasa de BAJA+2, con cota inferior entre meses, supera 2,5 %. Era la política de corte del plan
  original; el equipo usa una fracción elegida por mínimo volumen equivalente (MVE, `PLAN_PRUEBAS.md` § 13–15; en
  `cf01`, 2,40 %). Compararlas con las curvas de 2019.
- **Umbral sobre probabilidad calibrada** en vez de fracción fija: en 202002, con pocas bajas (213 BAJA+2), un catálogo
  anterior con corte de 2,9 % envió unas cuatro veces más que el mejor corte posible (`docs/INTEGRACION.md`). Es
  evidencia de ese catálogo, no de `cf01` (2,40 %).

Cada estrategia nueva tiene que entrar en el tiempo de la corrida y traer su política de corte.

**Evidencia de los experimentos del lunes (nov-2026; hipótesis, no hechos).** En autoresearch, en validación 201908
contra el modelo vigente de cada corrida:

- Cambiar la función objetivo nunca se mantuvo: multiclase −5,83 a −7,48 M contra el binario, lambdarank −10,53 M, un
  modelo general más uno condicional entrenado solo con bajas −9,05 M. Pesa contra la «multiclase con segunda etapa» y
  contra mantener el multiclase como alternativa (ver `peso-de-baja1`).
- Forzar el balance siempre empeoró: CONTINUA 5:1 −33,68 M, quedarse con el 20 % de CONTINUA −8,09 M. Pesa contra el
  submuestreo de CONTINUA por semilla salvo que se compense con peso (Sampling_1: todas las bajas y parte de CONTINUA
  con peso no perdió).
- Más semillas del mismo modelo nunca subieron agosto (reducen varianza, no suben la media); sí sumaron ensambles de
  modelos **distintos** entre sí (media geométrica de un modelo solo-BAJA+2 y uno como el baseline, +1,19 M; promedio
  de percentiles de 5 modelos con distinta ventana, variables, pesos e hiperparámetros, +1,02 M).

**Grupo Ensambles del lunes (Sofía González Romero, Marcos Trigueros y Mario Freites; hilo «Ensambles» del 4 al
23-nov-2026, video del 23-nov).** Midieron la segunda etapa del primer puesto de la Primera Competencia
(`docs/antecedentes/competencia-1/backlog.md`, punto (c)) contra un semillero común. El profesor la reconoció como «la
estrategia que ganó en la competencia 1». Lo que buscaban responder es si ese primer puesto fue suerte o una mejora real.
Su diseño, según el hilo:

- Un segundo modelo chico, BAJA+2 contra CONTINUA, reordena solo la franja dudosa cerca del corte. La franja se fija de
  antemano como proporción del ranking.
- Ese segundo modelo se entrena con las predicciones fuera de muestra del modelo base y elige sus variables con
  canaritos.
- Lo midieron en walk-forward, con al menos 3 meses de test, reentrenando todo en cada uno, con 50 semillas pareadas y
  ensambles de 1 a 50 modelos. Compararon semillero contra semillero con segunda etapa, al mismo corte fijo, con
  intervalos por bootstrap.

Además midieron cómo escala un semillero (1 a N semillas) y un ensamble de modelos con distintos subconjuntos de
variables. **Los resultados no están en el hilo**, solo en el video (Drive, no revisado). Antes de elegir esta
candidata hay que verlos. Es la versión de la segunda etapa sin el multiclase, así que no le pesa en contra lo de
autoresearch sobre cambiar la función objetivo.

**Registro de la mejora**: cada estrategia medida es una fila del registro común de mejoras (`docs/MEJORAS.md`,
definido en la tarea 7.9 de `esqueleto-del-pipeline`), se adopte o no.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `medicion-de-mejoras`: brazos que combinan dos modelos por rangos, medidos con la regla de pliegues sobre la
  referencia de R02 sin reentrenarla.
- `historia-y-features`: escala por mes de los montos (rango de cero fijo) que el catálogo puede declarar.

**Elegidas (6-dic):** E04 (binario + multiclase combinados por rangos) y el rango de cero fijo como segundo modelo de
un ensamble por rangos; el porqué de cada una y de las que no, en `design.md` (decisión 1), y el protocolo en
`docs/PLAN_PRUEBAS.md` § 45. La estrategia «combinación» en el catálogo y en la corrida (`fabrica-de-modelos`,
`corrida-mensual`) va en el cambio que adopte un brazo, si alguno mejora.

## Impact

- **Código**: el catálogo y la corrida, que hoy suponen exactamente una recomendación y una alternativa
  (`catalogo.py` lo exige al construir el catálogo; `correr_meses.py` y `estado_mes.py` leen por rol). Ese supuesto lo
  levanta `n-estrategias`; este cambio depende de él, igual que `reajuste-mensual` y `modelo-de-respaldo`.
- **Referencia**: `docs/antecedentes/competencia-1/codigo/` y las fichas de `postmortem_vercel/`.

## Decisiones pendientes

- **Regla de meses: decidido (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Se mantiene la consigna escrita:
  este cambio se define y se mide solo con 2019 (desarrollo 201908 y 201909; 201910 bloqueado). 2020 sirve solo
  para ensayar y testear el resultado (el ensayo 202001–202006 y, desde 202007, mediciones eventuales con tope de
  3), sin elegir ni ajustar nada con eso.