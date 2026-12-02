# Proposal

## Why

Hoy los faltantes (NaN) llegan tal cual a LightGBM, que manda cada NaN para el lado que mejor le da en cada corte. El
único tratamiento que existe es el de las variables **rotas** (decisión 8 de `esqueleto-del-pipeline`, «último valor»
en `docs/calidad.md`), que solo toca una variable en el mes en que llegó rota. Nadie midió si conviene rellenar los
faltantes comunes.

**Cuántos hay (201903–201906, el train del catálogo, medido el 2-dic con `competencia_02_2019.parquet`).** 48 de las 152
variables tienen faltantes, y son el 8,15 % de las celdas. Casi todas son de tarjeta: 22 de Visa y 22 de Master (por
ejemplo, `Master_mconsumospesos` 57,8 %, `Master_msaldototal` 13,1 %, `Visa_mconsumospesos` 13,0 %, `Visa_msaldototal`
3,8 %). Además hay dos variables siempre nulas (`tmobile_app`, `cmobile_app_trx`) y dos fechas de mora casi siempre
nulas (`Master_Finiciomora` 99,5 %, `Visa_Finiciomora` 97,3 %). El faltante no es un cero: las mismas columnas tienen
ceros aparte (`Master_msaldototal`: 13,1 % NaN y 44,1 % ceros). El «último valor» solo alcanza a una parte: entre el 5,6 %
(`Master_msaldototal`) y el 23,9 % (`Visa_msaldototal`) de los NaN tienen un valor anterior del mismo cliente; al resto
no le cambia nada.

**Evidencia del grupo Missings de la comisión del lunes** (Agustín Bernacchia, Micaela Rodríguez y Florencia Rodríguez:
video del 23-nov-2026, hilo «Missings» del 30-nov y 1-dic, código en
`https://github.com/AgustinBerna/experimentos-colaborativos`, carpeta `consolidado/`, commit `7f499d3`). Imputaron antes
de lags y deltas y entrenaron el final con 201903–201908. El test fue **201910**, con 30 semillas por método. Los
hiperparámetros, las rondas y el corte se eligieron una sola vez, con el control (NaN nativo), y quedaron fijos para
todos los métodos. Diferencias de ganancia por semilla contra el control (Wilcoxon pareado con Holm):

| Método | Train 201903–201908 | Train 201903–201906 (como el catálogo) |
| --- | --- | --- |
| Último valor del cliente sin límite («forward fill») | +1,28 M (18 de 30; p Holm 0,67) | **+5,46 M** (27 de 30; p Holm 3·10⁻⁵) |
| Último valor + mediana de train para lo que queda | +2,42 M (21 de 30; p Holm 0,14) | **+6,60 M** (28 de 30; p Holm 3·10⁻⁵) |
| Último valor limitado a 2 filas | +0,44 M (15 de 30) | +3,78 M (22 de 30) |
| Ridge (`IterativeImputer` con `BayesianRidge`) | +1,76 M (18 de 30; p Holm 0,42) | no medido |
| Media / mediana / moda / ceros | entre −0,95 y +0,51 M | no medido |
| miceforest | **−5,21 M** (5 de 30; p Holm 0,0002) | no medido |

- El desvío de la ganancia entre semillas fue de unos 3 M en todos los métodos. Con el train hasta 201908, ninguna
  diferencia a favor pasó la corrección.
- **Agregar indicadores de faltante** (y sus lags y deltas) **bajó el control** de 290,1 M a 286,1 M. El resultado que
  más citaron («Ridge +5,17 M, significativo») es Ridge sobre esa versión con indicadores. Gran parte es recuperar lo
  que habían perdido los indicadores: sin indicadores, Ridge da +1,76 M.
- La familia 201903–201906 es una corrida de Micaela cuya configuración no quedó completa en el repo (lo declaran
  ellos). Es la que más se parece a nuestro catálogo y la que da las diferencias más grandes.
- Costos que informaron: Ridge tarda unos 6 min en ajustarse (60.000 filas, 10 rondas, 25 variables por imputación, 12
  vCPU) y unos 10 s en imputar un mes; miceforest tarda unas 2 h en ajustarse.

**El «último valor» que ya tenemos es la variante más débil.** Nuestro tratamiento de rotas mira solo las dos
observaciones previas. En el grupo, la versión limitada a 2 filas fue la que menos sumó de las de último valor.

Son hipótesis a medir con nuestros meses, no hechos, por cuatro razones:

- Su test fue **201910**, que acá está reservado. No sirve para elegir nada; solo sirve como antecedente.
- Hubo **un solo mes** de test. Las 30 semillas miden el azar del modelo sobre el mismo mes, no si el efecto se
  repite en otro mes.
- Los hiperparámetros quedaron fijos en los del control. Los tutores pidieron «siempre OP» cuando cambia el dataset.
- La diferencia más clara salió de la corrida con la configuración incompleta.

## What Changes

- Un experimento con protocolo escrito antes de correr (en `docs/PLAN_PRUEBAS.md`, como C02). Los brazos son:
  - **I0, control**: el catálogo vigente, con NaN nativo y el tratamiento de rotas que tenga.
  - **I1, último valor sin límite**: cada NaN toma el último valor observado del mismo cliente en un mes anterior. Si
    no hay, queda NaN.
  - **I2, último valor + mediana**: I1 y después la mediana de la variable en los meses de entrenamiento para lo que
    quedó en NaN. La mediana se calcula al fabricar y se guarda en el catálogo.
  - **I3, Ridge** (opcional, solo si I1 o I2 suman): `IterativeImputer` con `BayesianRidge` sobre variables
    estandarizadas, ajustado al fabricar con una muestra de los meses de entrenamiento y aplicado igual en la corrida.
- **Qué no se imputa**: las variables siempre o casi siempre nulas (más de 95 % de NaN en el train: `tmobile_app`,
  `cmobile_app_trx` y las dos `*_Finiciomora`). Un NaN ahí dice «no aplica», no «no se sabe». Tampoco se imputan los
  lags de un cliente sin historia: siguen siendo NaN.
- **Dónde se aplica**: en la única definición de variables, después del tratamiento de rotas (y de
  `limpieza-de-datos-rotos`, si se adopta) y **antes de lags y deltas**. Se aplica igual en la fábrica y en la corrida.
  La historia en disco guarda siempre el valor crudo, como en la decisión 8. I1 solo mira meses anteriores del mismo
  cliente: en producción no necesita ver el mes siguiente.
- **Qué no se prueba**, con su porqué:
  - miceforest: perdió y tarda unas 2 h en ajustarse.
  - Media, moda y ceros: no movieron nada.
  - Indicadores de faltante: bajaron el control.
- Todo lo demás idéntico al catálogo vigente: train 201903–201906, hiperparámetros y rondas, semillas y tamaño del
  ensamble, y el procedimiento de corte vigente (`PLAN_PRUEBAS.md` § 13–15). Desarrollo en 201908 y 201909; 201910
  bloqueado; nada de 2020.
- Regla de adopción escrita antes de correr, con el protocolo del catálogo vigente. Las comparaciones se declaran de
  antemano (I1 contra I0; I2 contra I1; I3 contra el mejor de los dos), así no se elige el mejor de tres por azar.
  Ante un empate, gana el más simple: el examen pregunta cada decisión, y I1 se explica en una línea.
- **Registro de la mejora**: cada brazo medido es una fila del registro común de mejoras (`docs/MEJORAS.md`), se adopte
  o no; un «no mejora» bien medido también queda.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `historia-y-features`: «Un solo cálculo de variables» incluye el relleno de faltantes antes de lags y deltas.
- `calidad-de-datos`: el relleno de faltantes comunes se distingue del tratamiento de variables rotas (cuál va primero
  y qué variables quedan afuera).
- `fabrica-de-modelos`: el catálogo declara el relleno con el que se entrenaron sus modelos y, para I2 o I3, guarda lo
  aprendido en train (medianas o el imputador, con su sha256).

Las capacidades están en `openspec/specs/<nombre>/`; los deltas se escriben al encarar el cambio.

## Impact

- **Código**: `pipeline_competencia02/features.py` (junto a `sql_tratada`; I1 e I2 son una función de ventana en
  SQL), el manifiesto del catálogo (campo de relleno) y el experimento en `experimentos/`. I3 agrega scikit-learn al
  camino de la corrida y un artefacto más al catálogo.
- **Tiempo**: I1 e I2 son una ventana sobre la historia que la corrida ya lee. I3 agrega el ajuste al fabricar y la
  imputación en cada mes. Hay que medirlo en la VM contra el techo de 600 s.
- **Riesgo de interpretación**: rellenar le quita al árbol la decisión de para qué lado mandar el NaN. Si el faltante
  tenía significado («no tiene la tarjeta»), se pierde. Por eso quedan afuera las variables de NaN casi total, y el
  control es el NaN nativo.
- **Interacción con rotas**: el tratamiento de rotas puede dejar NaN (sin valor previo, o en el cambio de régimen).
  I1 los volvería a rellenar con un valor más viejo. El protocolo tiene que decir si esos NaN se excluyen o no.
- **Congelamiento**: un catálogo nuevo invalida los tiempos, los cortes y el ensayo 202001–202006. Si se adopta, hay
  que repetir cortes, tiempo y ensayo y volver a congelar (fila 0 de `docs/MEJORAS.md`).

## Decisiones pendientes

- **Regla de meses: decidido (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Se mantiene la consigna escrita:
  este cambio se define y se mide solo con 2019 (desarrollo 201908 y 201909; 201910 bloqueado). 2020 sirve solo
  para ensayar y testear el resultado (el ensayo 202001–202006 y, desde 202007, mediciones eventuales con tope de
  3), sin elegir ni ajustar nada con eso.
- Si I1 se adopta, decidir si el tratamiento de rotas también pasa a último valor sin límite (hoy, dos observaciones),
  o si se mantienen separados.
- Hiperparámetros fijos o reoptimizados por brazo: con fijos, el efecto queda aislado pero puede quedar corto
  (limitación que también tuvo el grupo). Si `busqueda-de-hiperparametros` ya se adoptó, se busca sobre el relleno
  elegido.
