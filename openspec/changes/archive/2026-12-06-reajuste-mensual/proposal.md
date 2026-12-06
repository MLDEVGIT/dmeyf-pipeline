# Proposal

## Why

La consigna permite reentrenar dentro del pipeline si entra en el tiempo (F1), y un modelo entrenado solo con
201903–201906 envejece: en la clase se procesan 202007–202009, trece a quince meses después de su último mes de train.
El plan original de `esqueleto-del-pipeline` tenía una estrategia que se reentrena cada mes con las clases que van
madurando; se sacó porque, con los tiempos de entonces, la inferencia ocupaba el 80 % del mes. Hoy `cf01` tarda
110–137 s por mes en la VM (`docs/tiempos.md`) y el único límite es el de la consigna, 900 s (`sin-techo-propio`):
quedan unos 760 s. Es además una de las pocas ideas del plan que se aleja de la receta del baseline.

## What Changes

- Una estrategia **`reajuste`**, alternativa: el binario de `cf01` (mismos hiperparámetros y rondas, sin búsqueda)
  reentrenado en cada corrida con los últimos meses que ya tienen clase (hasta M−2), con pocas semillas.
- **Solo alternativa en este cambio.** La salida publicada sigue siendo la de la recomendada estática, idéntica byte a
  byte con o sin el reajuste. Que pase a recomendada es otra decisión, en otro cambio (choca con «Misma recomendada
  todos los meses» y «Resultados reproducibles»); acá solo se deja escrita la evidencia de 2019.
- **Receta fija en el catálogo** (hiperparámetros, rondas, semillas, ventana, plazo, corte heredado del binario
  estático): la corrida la aplica sin elegir nada. **Sin muestreo de CONTINUA por defecto**: los brazos de muestreo
  (`cf01_m25`) no pasaron la regla anterior y se están volviendo a puntuar con la nueva; la receta no depende de eso.
- **Ventana**: de 201903 a M−2 mientras son cinco meses o menos; después, los últimos cinco (M−6…M−2). Cinco es la
  ventana más larga que 2019 permite medir (201903–201907 → 201909); sin tope, el tiempo por semilla crece con cada mes.
- **Plazo con interrupción limpia**: el reajuste corre en un proceso hijo con un plazo; si no terminó (o falló), se lo
  corta, la estrategia queda «no disponible» ese mes y la corrida termina con las demás.
- **Excepción explícita a la regla de meses**: el candado de la fábrica (201912) sigue rigiendo para definir
  catálogos; la corrida puede entrenar con meses posteriores solo aplicando la receta (F1, decisión del 2-dic en
  `docs/CONSIGNA.md`). El ensayo sigue sin definir nada: la receta no cambia por lo que muestre.
- **Variables de los meses de la ventana guardadas**: cada corrida conserva las del mes; la preparación de la carpeta
  calcula las de los meses anteriores que una ventana puede necesitar.
- **Medición en 2019 sin entrenar nada nuevo (A01)**: los pliegues de la regla de mejora (`PLAN_PRUEBAS.md` § 35) son
  un reentrenamiento con ventana creciente. Un modelo entrenado hasta t y puntuado en un mes d posterior es «el
  estático»; el modelo del pliegue de d (train hasta d−2) es «el reajuste». La etapa 1 de R01 deja 80 semillas de la
  receta de `cf01` en cada pliegue, así que la comparación solo puntúa. El protocolo (design.md § Protocolo A01) queda
  escrito y commiteado antes de ver ningún número; cada resultado se informa como estimación ± ruido, con sus salvedades.
- **Tiempo**: antes de implementar la etapa se fija la cantidad de semillas con el tiempo por semilla medido en la VM
  (los modelos de los pliegues), y después se mide el mes más largo con `scripts/control_de_tiempo.py --limite 900`.

**Depende de** `n-estrategias` (mergeado, PR #38: el catálogo admite N estrategias) y de
`regla-de-mejora-con-pliegues` (PR #37: `evaluacion/pliegues.py` y los modelos de `gs://<bucket>/pliegues/<d>/cf01/`).
Ya no depende de `muestreo-de-continua` ni de `modelo-de-respaldo`. `peso-de-baja3` no se adoptó: la ventana termina
en M−2.

**Antecedentes, como hipótesis y no como hechos**: el grupo Meses del lunes (video del 23-nov) probó ventanas cortas
con pesos por antigüedad, y el profesor llamó a su conclusión «equivocada»; Features Históricos midió que la ventana
creciente hasta t−2 le gana a la fija 201903–201906 por unos 5,8 M por mes. Ninguno entra en la receta sin medirse acá.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `corrida-mensual`: el reajuste con receta fija y plazo; una alternativa puede no estar disponible un mes; la salida
  no depende del reajuste; el reajuste es repetible en el mismo entorno.
- `fabrica-de-modelos`: la receta de reajuste en el catálogo y la excepción explícita al candado de meses.
- `historia-y-features`: las variables de los meses de la ventana quedan guardadas, y la etiqueta para reentrenar sale
  de la regla única de clases.
- `ensayo-y-meses-reservados`: el ensayo no define nada, tampoco la receta del reajuste.
- `reporte-de-seguimiento`: una estrategia no disponible en un mes se ve como tal.
- `medicion-de-mejoras` (la crea `regla-de-mejora-con-pliegues`): la comparación entre el reajuste y el estático con
  los modelos de los pliegues.

## Impact

- **Código**: una etapa nueva (`reajuste`) entre `verificar_features` e `inferencia`; un módulo de entrenamiento que
  comparte con la fábrica el armado del Dataset y los parámetros; `preparar_ejecucion`; `catalogo.validar`; inferencia,
  estado del mes, agregados, reporte y tablero admiten una estrategia sin puntajes en un mes; un experimento
  (`experimentos/a01_reajuste.py`) y su script de VM. La política de incidentes suma una regla (versión 9).
- **Tiempo**: es el riesgo principal. El reajuste gasta la mayor parte de lo que sobra del mes; el plazo garantiza que
  nunca le cueste la salida a la corrida.
- **Catálogo**: uno nuevo, `cf01_rj` = `cf01` (mismos archivos y huellas) más la receta. Usarlo en la clase obliga a
  repetir tiempo y ensayo; los cortes y la salida no cambian.
- **Datos**: la carpeta de ejecución guarda las variables de los últimos meses y los modelos reajustados de cada mes
  (nada de eso entra al repo).
