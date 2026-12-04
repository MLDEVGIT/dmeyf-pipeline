# Proposal

## Why

Las dos estrategias del catálogo tienen 300 rondas e hiperparámetros fijos, sin ninguna búsqueda, y «calidad de los
scores» es uno de los cuatro criterios de evaluación. El plan original de `esqueleto-del-pipeline` incluía la búsqueda
(la decisión 9 en su versión original, y la tarea 6.2 con la numeración de entonces; hoy la decisión 9 dice «sin
búsqueda» y la 6.2 es otra tarea); se sacó de ese cambio para dejarlo en operar el pipeline entre los tres. Necesita la
fábrica reproducible (grupo 3 de `esqueleto-del-pipeline`). La búsqueda depende además de `muestreo-de-continua`, que
fija el régimen del entrenamiento final; la medición de rondas no reentrena y no depende de él. Su lugar en la cola
está en `docs/MEJORAS.md` § «Orden planeado».

## What Changes

- Búsqueda de hiperparámetros con Optuna para cada objetivo del catálogo (binario y multiclase), **sobre una muestra al
  azar del 10 %** de las filas y con el modelo final entrenado con el régimen que deje `muestreo-de-continua` (todas
  las filas, o todas las bajas y la fracción f de CONTINUA adoptada). En Sampling_1 (2019, test 201910) buscar sobre el
  10 % y entrenar el final con todo no perdió y fue unas 8 veces más rápido; acá es una hipótesis a volver a medir, no
  un hecho.
  **Nota (2-dic, `docs/PLAN_PRUEBAS.md` § 26):** M01 dejó f = 1 para comparar brazos (el control de fidelidad no fue
  fiel) y f = 0,25 como candidato para fabricar el catálogo final. La muestra de la **búsqueda** tiene que ser uniforme
  (la de H3 de Sampling_1), no la receta de M01: buscar sobre todas las bajas y una parte de CONTINUA perdió en
  Sampling_1 (`H4H-0.1` −11,41 M, `H4U-0.1` −8,02 M), y buscar sobre la receta del final («siempre OP», `H4O-0.5`) no
  ganó y fue 5 veces más lento que `H4F-0.05`.
- Si `peso-de-baja1` y `peso-de-baja3` dejan pesos de clase, w1 y w3 pueden entrar al espacio de búsqueda (lo propone
  `peso-de-baja3`).
- El estudio es **reanudable**: interrumpirlo y retomarlo no repite pruebas (requisito «Fábrica reanudable»).
- Meses: solo 201901–201912, con los roles del equipo (entrenamiento 201903–201906, elección en 201908–201909, 201910
  reservado). El plan original validaba en 201908 y usaba 201910 como test; hay que decidir si la búsqueda valida en
  un mes o en los dos, y si se amplía el entrenamiento a más meses de 2019.
- **Más rondas, medidas sin reentrenar**: `Booster.predict(num_iteration=k)` da la curva de 300 a 3.000 rondas con un
  solo modelo. En la Primera Competencia 2.000 contra 1.000 rondas dio +6,8 en el privado, pareado, 19 de 20 semillas
  (`docs/antecedentes/competencia-1/backlog.md`, prioridad 1; `optuna_y_lightgbm.md`).
- La región de hiperparámetros de Abregú (hojas grandes, `min_data_in_leaf` alto, lr 0,042) como un punto inicial de
  la búsqueda (backlog, prioridad 2).
- Comparación contra el catálogo vigente con semillas pareadas, y el corte vuelto a derivar con el procedimiento de
  `PLAN_PRUEBAS.md` (los cortes dependen del modelo).
- **Evidencia de los experimentos del lunes (nov-2026; hipótesis, no hechos):**
  - autoresearch (validación 201908, contra el modelo vigente de cada corrida): lo que sumó fue elegir con
    **validación interna** (entrenar hasta 201904, validar en 201906), sobre todo la cantidad de árboles (377 → 700:
    +2,55 M; 600: +1,36 M). En contra: la búsqueda al azar de una corrida (Ema abierto, 49 configuraciones) dio mediana
    0 y llegó a −12,75 M; elegir todos los hiperparámetros de nuevo con validación interna, −2,69 M; `dart`, −5,73 M;
    mitad de `learning_rate` con el doble de árboles, −1,85 M. Más árboles elegidos con validación interna sumaron;
    bajar el `learning_rate` a ciegas, no.
  - Grupo Hiperparámetros (test 201910): `learning_rate` terminó siempre cerca del mínimo de la ventana (nuestra
    lectura: la ventana podría tener que bajar más) y `num_leaves` casi no movió el AUC; la búsqueda de 200 pruebas más
    rápida tardó casi 4 horas en una PC.
  - Meses: un tutor (Daniel Ramírez) resumió +5 M entrenando con seis meses, y el profesor lo llamó «una conclusión
    equivocada» y pidió discutirlo en la clase del 30-nov-2026. En `docs/` no quedó registrado qué se concluyó (ver
    «Decisiones pendientes»).
- **Registro de la mejora**: la búsqueda y el aumento de rondas se miden por separado (primero rondas con los
  hiperparámetros vigentes, que no reentrena y va temprano; después la búsqueda) y cada uno es una fila del registro común de mejoras
  (`docs/MEJORAS.md`, definido en la tarea 7.9 de `esqueleto-del-pipeline`), se adopte o no.
- El catálogo nuevo tiene que entrar en el tiempo: más rondas multiplican la inferencia. Con `cf01` el mes tarda
  110–137 s en la VM, de los que la inferencia es unos 75 s; el límite es 900 s, sin techo propio (`docs/tiempos.md`; escenario «Catálogo elegido contra el límite» de
  `sin-techo-propio`).
- Cómputo: hasta 4 VMs `n2-highmem-8` a la vez; el costo se anota en `docs/nube.md`.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `fabrica-de-modelos`: los hiperparámetros del catálogo pasan a salir de una búsqueda declarada y reanudable.

La capacidad está en `openspec/specs/fabrica-de-modelos/`; los deltas se escriben al encarar el cambio.

## Impact

- **Código**: un módulo de búsqueda en `experimentos/` o en la fábrica; el catálogo gana un campo con la fuente de los
  hiperparámetros.
- **Dependencias**: Optuna.
- **Tiempo de la corrida mensual**: hay que volver a medirlo con el catálogo nuevo.

## Decisiones pendientes

- **Ventana de entrenamiento.** En `docs/` no quedó registrado qué se concluyó en la clase del 30-nov sobre entrenar
  con más meses. F6 (`docs/CONSIGNA.md` § Contradicción) permite etiquetar 201911 y 201912 y dice que se hace «en un
  cambio que reentrene el catálogo», sin decir cuál. Opciones: este cambio, `reajuste-mensual` o un cambio nuevo.
- **Regla de meses: decidido (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Se mantiene la consigna escrita:
  este cambio se define y se mide solo con 2019 (desarrollo 201908 y 201909; 201910 bloqueado). 2020 sirve solo
  para ensayar y testear el resultado (el ensayo 202001–202006 y, desde 202007, mediciones eventuales con tope de
  3), sin elegir ni ajustar nada con eso.