# Proposal

## Why

Las dos estrategias del catálogo tienen 300 rondas e hiperparámetros fijos, sin ninguna búsqueda, y «calidad de los
scores» es uno de los cuatro criterios de evaluación. El plan original de `esqueleto-del-pipeline` incluía la búsqueda
y se sacó para dejar ese cambio en operar el pipeline entre los tres.

Los siete experimentos medidos hasta ahora (`docs/MEJORAS.md`, filas 1 a 7) fueron ajustes chicos de la receta, leídos
con una regla que no podía detectarlos (≈ 9 % de potencia para +5 M). Los hiperparámetros son, junto con las
variables, el cambio con efecto plausiblemente mayor: en la Primera Competencia, 2.000 rondas contra 1.000 dieron +6,8
en el privado, pareado, 19 de 20 semillas (`docs/antecedentes/competencia-1/backlog.md`, prioridad 1).

Una búsqueda tiene además un riesgo propio: si elige con los mismos meses con los que después se «confirma», la
confirmación no vale. Este cambio separa los meses de buscar de los meses de confirmar y lo deja escrito antes de
medir.

## What Changes

- **Solo el binario** (la estrategia recomendada y la única que mide la regla de pliegues). El multiclase conserva sus
  hiperparámetros.
- **Meses de búsqueda y meses de confirmación.** De los cuatro pliegues del § 35 de `docs/PLAN_PRUEBAS.md`, la
  búsqueda usa solo los dos primeros (validación 201906 y 201907); 201908 y 201909 no los lee nunca. Un candado en el
  código lo impide.
- **Lo barato primero:**
  1. Curva de rondas **sin reentrenar** sobre los modelos de la referencia que ya existen (`num_iteration=k`, 50 a 300), en
     los pliegues de búsqueda: dice si a 300 rondas la ganancia sigue subiendo.
  2. Curva larga: la receta de la referencia hasta 3.000 rondas, 5 semillas, un solo entrenamiento por semilla y
     pliegue. De ahí sale el brazo **H1 «más rondas»** (`cf01_m25_hr`).
  3. Búsqueda acotada con Optuna (60 pruebas o 4 horas, lo que ocurra primero; 4 hiperparámetros y las rondas por
     curva), sobre una muestra uniforme del 10 % del train. De ahí sale el brazo **H2 «búsqueda»** (`cf01_m25_hb`).
- **Dos brazos declarados de antemano, uno por etapa**, cada uno con una sola configuración. Se confirman con la regla
  de pliegues (20 semillas, cuatro pliegues, S > 2σ_S y ningún Δ_d < −2σ_d) **más una tercera condición**: la suma de
  los dos pliegues que la búsqueda no vio (201908 y 201909) tiene que superar por sí sola 2 desvíos nulos de esa suma.
  El optimismo que queda se escribe en el protocolo.
- **Muestra del 10 %**: en Sampling_1 buscar sobre el 10 % al azar y entrenar el final con todo no perdió y fue unas 8
  veces más rápido. Acá es una hipótesis que abarata la búsqueda, no un hecho: si es falsa, el brazo sale peor y la
  confirmación lo dice. La muestra es uniforme (buscar sobre todas las bajas y parte de CONTINUA perdió en Sampling_1:
  `H4H-0.1` −11,41 M, `H4U-0.1` −8,02 M). Los brazos se entrenan con el train completo (f = 1, § 26).
- **w1 y w3 no entran al espacio de búsqueda**: ningún peso de BAJA+1 mejoró (§ 28), y BAJA+3 no se puede evaluar
  bien en los pliegues de búsqueda (su etiqueta solo cabe en 1 y 2 meses de esos trains). Si R01 adopta un peso de
  BAJA+3, queda fijo en la referencia.
- **El estudio es reanudable**: interrumpirlo y retomarlo no repite pruebas terminadas.
- **La región de Abregú** (hojas chicas con `min_data_in_leaf` alto, lr 0,042) entra como una prueba inicial.
- **Resultado de `variables-de-tendencia-y-evento` (4-dic, `docs/PLAN_PRUEBAS.md` § 38):** ningún bloque de
  variables mejoró. **Actualizado el 6-dic (tarea 1.2):** después, R02 (§ 39–40) pasó la referencia a `cf01_m25`,
  que es el catálogo activo y el de la clase; la búsqueda mide contra él, con su pool de 60 y σ_S = 4,93 M (§ 40), y
  los brazos se llaman `cf01_m25_hr` y `cf01_m25_hb`. El protocolo es el § 41 de `docs/PLAN_PRUEBAS.md`.
- **Relación con `variables-de-tendencia-y-evento`**: la búsqueda corre después de la decisión de ese cambio y sobre
  el catálogo vigente que deje. Si los dos se midieron contra la misma referencia y los dos pasan, primero se adoptan
  las variables y la configuración se vuelve a medir encima, sin repetir la búsqueda.
- **Tiempo**: más rondas multiplican la inferencia del binario (17 s de los 110–137 s del mes; el límite es 900 s, sin
  techo propio, `docs/tiempos.md`). El espacio está acotado para que el peor caso estimado entre con margen; el brazo
  adoptado se mide con `scripts/control_de_tiempo.py`.
- **Registro de la mejora**: H1 y H2 son una fila cada uno en `docs/MEJORAS.md`, se adopten o no.

**Evidencia previa (hipótesis, no hechos).** autoresearch (validación 201908): lo que sumó fue elegir con validación
interna (entrenar hasta 201904, validar en 201906), sobre todo la cantidad de árboles (377 → 700: +2,55 M); en contra,
una búsqueda al azar de 49 configuraciones (mediana 0, hasta −12,75 M), `dart` (−5,73 M) y bajar el `learning_rate` a
ciegas (−1,85 M). Grupo Hiperparámetros (test 201910): `learning_rate` terminó cerca del mínimo de la ventana y
`num_leaves` casi no movió el AUC; 200 pruebas tardaron casi 4 horas en una PC.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `fabrica-de-modelos`: los hiperparámetros y las rondas del catálogo dicen de dónde salieron; la búsqueda es
  acotada, reanudable y lee solo sus meses.
- `medicion-de-mejoras` (la crea `regla-de-mejora-con-pliegues`): un brazo elegido con una parte de los pliegues se
  adopta solo si además pasa en los que no vio; y la regla de dos mejoras medidas contra la misma referencia.

## Impact

- **Código**: `experimentos/h01_rondas.py` (curvas) y `experimentos/h01_busqueda.py` (estudio), la condición 3 en
  `evaluacion/pliegues.py` y `experimentos/r01_pliegues.py`, dos brazos en `pipeline_competencia02/catalogo.py` y el
  campo `hiperparametros_de` en el catálogo.
- **Dependencias**: Optuna (solo para la búsqueda; la corrida mensual no lo importa).
- **Depende de** `regla-de-mejora-con-pliegues` mergeado, del § 36 (σ y referencia) y de la decisión de
  `variables-de-tendencia-y-evento`.
- **Cómputo**: entre 10 y 26 VM-hora de `n2-highmem-8` (≈ US$ 6 a 14), según las rondas que elijan los brazos, con
  tope de 30; hasta 4 VMs a la vez. Se anota en `docs/nube.md`.
- **Tiempo de la corrida mensual**: se vuelve a medir con el catálogo adoptado.

## Decisiones tomadas

- **Regla de meses (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Solo 2019; 201910 bloqueado; 2020 solo para
  ensayar y medir el tiempo, sin elegir ni ajustar nada.
- **Regla de mejora (4-dic).** La de pliegues del § 35, con la tercera condición de este cambio, reemplaza a «elección
  en 201908–201909» que citaba la versión anterior de esta propuesta.
- **Ventana de entrenamiento.** Fuera de este cambio: los pliegues fijan sus ventanas. Entrenar el catálogo final con
  más meses (F6, 201911 y 201912) sigue pendiente para `reajuste-mensual`.
