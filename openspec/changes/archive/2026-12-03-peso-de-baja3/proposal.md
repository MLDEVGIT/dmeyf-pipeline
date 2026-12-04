# Proposal

## Why

El binario del catálogo aprende solo de las bajas que ocurren dentro de dos meses (BAJA+1 y BAJA+2). El cliente que se
va al tercer mes queda como CONTINUA, aunque su comportamiento ya se parezca al de las bajas. En el grupo «targets» de
la comisión del lunes (Fernando Steeb y Laura Aldeco: video del 23-nov-2026, código en
`https://github.com/lsaldeco/experimentos`), el único modelo que le ganó al baseline en los dos meses de test que
probaron agregaba esas bajas como positivas, con un peso propio buscado entre 0 y 1.

- **Modelo F**: BAJA+1, BAJA+2 y **BAJA+3** como positivas. BAJA+1 y BAJA+3 tienen cada una un peso entre 0 y 1, y
  Optuna busca esos pesos junto con los hiperparámetros. Le ganó al baseline en **20 de 20 semillas en 201910** y en
  **17 de 20 en 201909** (por semilla, diferencia del promedio de la curva de ganancia entre 2.500 y 6.500 envíos). En
  201909 «cae», y el video no da montos.
- **D** (BAJA+1 con peso buscado por Optuna, 0,40, sin BAJA+3): 16 de 20 en 201910, pero **4 de 20 en 201909**. Es la
  evidencia del grupo sobre `peso-de-baja1`, y es más débil que la de F.
- **C2** (BAJA+2 y BAJA+3 con peso 1, BAJA+1 como negativa): 12 de 20 en 201910. **C1** (solo BAJA+3) y B (solo
  BAJA+1) quedaron muy por debajo.
- **En contra**: en autoresearch (`resumen-experimentos.pdf`, 27-nov-2026), «sumar BAJA+3 como positiva» dio −1,74 M en
  la validación 201908 (corrida «Flor abierto», peso no informado).

Lo único que muestra la evidencia es que BAJA+3 sumó **junto con BAJA+1**, cada una con un peso propio buscado entre 0
y 1. Los valores elegidos no se conocen. Con BAJA+1 como negativa (C2), o sola (C1), no sumó. Son hipótesis a medir con
nuestros meses, no hechos, por cuatro razones:

- F se definió **después de ver los primeros resultados**, que eran del test 201910; no estaba en el diseño del 18-nov.
- Cada modelo del grupo tuvo **su propia búsqueda de Optuna, con una sola semilla**. La ventaja de F mezcla el target
  con los hiperparámetros que le tocaron (lo declararon ellos como limitación).
- Su test fue 201910, que acá está reservado. No sirve para elegir nada; solo sirve como antecedente.
- Los pesos que eligió Optuna para F no están publicados: el repo tiene solo los de C1 y D.

## What Changes

- **Definición de BAJA+3**, solo para entrenar: un cliente del mes t que es CONTINUA según la regla vigente y que en
  t+1 sería BAJA+2, o sea, presente en t+1 y en t+2 y ausente en t+3. El que falta en t+1, vuelve en t+2 y falta en t+3
  sigue siendo CONTINUA, igual que en la definición del grupo (`mes_1 = 1 AND mes_2 = 1 AND mes_3 = 0`). La clase
  ternaria no cambia. BAJA+3 es una subdivisión de CONTINUA que existe solo en el `Dataset` de entrenamiento. La
  evaluación, la ganancia y los cortes la siguen contando como no BAJA+2.
- **Meses: BAJA+3 solo en las filas de 201903–201905.** Las filas de 201906 se quedan con la clase vigente.
  - **Por qué**: la etiqueta BAJA+3 de 201906 necesita la presencia en 201909, un mes después de la validación 201908.
    Además, esos clientes (presentes en 201907 y 201908, ausentes en 201909) son justo los BAJA+1 de 201908. Para la
    ganancia de ese mes cuentan como negativos, y el brazo aprendería a subirlos mirando el futuro de la validación.
  - **Con este recorte**, la etiqueta más lejana es la de 201905 y llega a 201908: el mismo horizonte que hoy alcanza
    la etiqueta BAJA+2 de 201906. El entrenamiento sigue siendo 201903–201906 con las mismas filas; solo cambian las
    etiquetas de 201903–201905.
  - El grupo resolvió lo mismo quitando un mes entero: buscó con 201903–201905 y entrenó el final hasta 201907.
- **Experimento con protocolo escrito antes de correr** (en `docs/PLAN_PRUEBAS.md`, como E02): el binario del catálogo
  vigente al momento de correr, con BAJA+3 en el `Dataset` de entrenamiento como positiva a peso **w3 ∈ {0,25; 0,5}**,
  contra w3 = 0, que es el vigente (se reutiliza si pasa las comprobaciones de reproducción, como en E02). Son dos
  comparaciones declaradas.
  - **Por qué esos pesos**: con peso 1 la evidencia es en contra (autoresearch, probablemente con peso 1) o floja (C2,
    12 de 20). Por eso los brazos quedan en la mitad baja del rango que buscó F.
  - Los pesos de F, si se consiguen, se anotan como contexto pero no reemplazan a un brazo. Se eligieron junto con su
    propio peso de BAJA+1 y sus hiperparámetros, así que trasladar solo w3 dice poco.
- Todo lo demás, idéntico al catálogo vigente: variables, train 201903–201906, hiperparámetros, rondas, semillas,
  tamaño del ensamble, binado y procedimiento de corte (`PLAN_PRUEBAS.md` § 13–15). Desarrollo en 201908 y 201909;
  201910 sigue bloqueado; nada de 2020.
- **Regla de adopción** escrita antes de correr, con el protocolo del catálogo vigente. Tiene que ganar en 201908 **y**
  en 201909, con semillas pareadas: en el grupo, el efecto de F y de D cayó mucho de un mes de test al otro.
- **Depende de `peso-de-baja1`**: el brazo de referencia lleva el peso de BAJA+1 que haya quedado. Medir los dos
  cambios juntos no permitiría saber cuál de los dos sumó (registro de mejoras, «en orden, no en paralelo»).
  - **Si `peso-de-baja1` deja w1 = 1**, el experimento corre igual, con w1 = 1 en todos los brazos. Queda escrito que F
    nunca se probó así, y un resultado negativo no descarta la combinación de F.
  - **Es el caso (2-dic):** P01 no adoptó ningún peso (`docs/PLAN_PRUEBAS.md` § 28: 0,5 y 0,3 ganan en 201908 y
    pierden en 201909), así que los brazos de este cambio llevan w1 = 1 y se comparan con `cf01`. El peso por clase ya
    está en la fábrica (`pesos_clase`, `docs/fabrica.md` § Peso por clase): BAJA+3 necesita además la clase nueva.
  - Probar la combinación de los dos pesos es trabajo de `busqueda-de-hiperparametros`, no un tercer brazo acá.
- **Pesos buscados con Optuna**, como hizo F: quedan para `busqueda-de-hiperparametros`. Si ese cambio se hace, w1 y w3
  pueden entrar al espacio de búsqueda; Joaquín Aramendía lo sugirió para el peso de BAJA+1 (Zulip, «targets», 17-nov).
- **Solo el binario.** El multiclase no cambia: un multiclase de cuatro clases es otro cambio de función objetivo, y en
  autoresearch cambiar la función objetivo nunca se mantuvo.
- **El significado del score**: igual que en `peso-de-baja1`, `probabilidad` deja de ser P(BAJA+1 ∪ BAJA+2). Pasa a ser
  el puntaje de un objetivo ponderado que incluye las bajas a tres meses. El campo `score` del catálogo lo dice, y el
  corte por fracción de clientes se vuelve a derivar.
- **Registro de la mejora**: el resultado es una fila de `docs/MEJORAS.md` (formato en la tarea 7.9 de `esqueleto-del-pipeline`), se adopte o no.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `historia-y-features`: el requisito «Clases que maduran» define una sola regla para el entrenamiento, la evaluación y
  el seguimiento. Pasa a admitir una subdivisión de CONTINUA que existe solo para entrenar (BAJA+3) y madura en M+3.
- `fabrica-de-modelos`: el entrenamiento del binario admite el peso de BAJA+3 declarado en el catálogo, junto al de
  BAJA+1, y los meses de entrenamiento que llevan BAJA+3.
- `corrida-mensual`: el significado del score sale del catálogo (lo mismo que pide `peso-de-baja1`).

Las capacidades están en `openspec/specs/<nombre>/`; los deltas se escriben al encarar el cambio.

## Impact

- **Código**:
  - `evaluacion/target.py` gana una función aparte para la etiqueta extendida (presencia en t+1, t+2 y t+3), con su
    contraste numpy/DuckDB como la regla vigente. La versión 2 no cambia.
  - `experimentos/tc01_target_2019.py`, o un script hermano, genera la etiqueta extendida de 201903–201905 con su
    sha256.
  - `entrenamiento/fabrica.py` arma `weight` con w1 y w3. Hoy carga la clase como 0/1/2 y etiqueta con `clase > 0`.
  - El manifiesto del catálogo gana `pesos_clase` con BAJA+3, los meses que la llevan y la huella de la etiqueta
    extendida.
  - La corrida mensual no cambia de cálculo: BAJA+3 solo existe al entrenar.
- **Interacción con `muestreo-de-continua`**: las filas BAJA+3 salen de CONTINUA. Si se muestrea CONTINUA, las BAJA+3
  se conservan todas, como las bajas, con su peso w3. Si no, el muestreo diluye justo las filas que este cambio agrega.
- **Interacción con `reajuste-mensual`**: un reentrenamiento mensual con BAJA+3 tiene su último mes etiquetado en M−3,
  no en M−2. Es un mes más viejo. Si se adoptan los dos, la receta del reajuste lo tiene que decir.
- **Riesgo de interpretación**: igual que `peso-de-baja1`, `min_data_in_leaf` cuenta filas, no pesos. Con
  hiperparámetros fijos, un peso distinto podría pedir otros (limitación declarada).
- **Congelamiento**: un catálogo nuevo invalida los tiempos, los cortes y el ensayo 202001–202006 (decisión 9 y tarea
  7.7 de `esqueleto-del-pipeline`). El catálogo de la clase ya está congelado (cf01, fila 0
  de `docs/MEJORAS.md`): si este cambio se adopta, hay que repetir cortes, tiempo y ensayo y volver a congelar.
- **Tiempo**: entrenar dos brazos en la VM; la inferencia es la misma.

## Decisiones pendientes

- **Regla de meses: decidido (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Se mantiene la consigna escrita:
  este cambio se define y se mide solo con 2019 (desarrollo 201908 y 201909; 201910 bloqueado). 2020 sirve solo
  para ensayar y testear el resultado (el ensayo 202001–202006 y, desde 202007, mediciones eventuales con tope de
  3), sin elegir ni ajustar nada con eso.