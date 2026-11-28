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
- **Rangos de cero fijo** por mes para los montos (positivos en (0,1], negativos en [−1,0), el cero queda cero).
  Es parte de E03 de `docs/PLAN_PRUEBAS.md` (pendiente). Se superpone con `correccion-por-inflacion`: decidir cuál de
  las dos.
- **Ensamble por rango** de 20 o más semillas, en vez de promedio de probabilidades.
- **Combinación por rangos del binario y el multiclase** del catálogo: es E04 de `docs/PLAN_PRUEBAS.md` (pendiente,
  costo bajo: usa predicciones guardadas, sin reentrenar). Las predicciones guardadas son las de E01 (catálogo viejo,
  target versión 1); con el catálogo vigente hay que volver a generarlas. Es el único ensamble de modelos distintos que
  ya tiene protocolo. En autoresearch, los únicos ensambles que sumaron fueron de modelos distintos, aunque no siempre:
  sumar un RandomForest o extremely randomized trees perdió (ver abajo).
- **Submuestreo de CONTINUA distinto por semilla** (`pos_bagging_fraction` / `neg_bagging_fraction`). Se superpone con
  `muestreo-de-continua`, que lo resuelve si se adopta con la muestra por semilla.
- **El corte por la meseta y no por el pico**, la «regla del margen» del postmortem: no pasar de la última banda de
  1.000 clientes cuya tasa de BAJA+2, con cota inferior entre meses, supera 2,5 %. Era la política de corte del plan
  original; el equipo usa una fracción por arrepentimiento mínimo. Compararlas con las curvas de 2019.
- **Umbral sobre probabilidad calibrada** en vez de fracción fija: en 202002, con pocas bajas, la fracción envió cuatro
  veces más que el mejor corte posible.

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

**Registro de la mejora**: cada estrategia medida es una fila del registro común de mejoras (`docs/MEJORAS.md`,
definido en la tarea 7.9 de `esqueleto-del-pipeline`), se adopte o no.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `fabrica-de-modelos`: estrategias y políticas de corte nuevas en el catálogo.
- `corrida-mensual`: más de dos estrategias por corrida.

Las dos capacidades las crea `esqueleto-del-pipeline`.

## Impact

- **Código**: el catálogo y la corrida, que hoy suponen exactamente una recomendación y una alternativa
  (`catalogo.py` lo exige al construir el catálogo; `correr_meses.py` y `estado_mes.py` leen por rol). La tarea 6.10
  de `esqueleto-del-pipeline` (un catálogo con tres estrategias) es la que levanta ese supuesto; este cambio depende
  de ella, igual que `reajuste-mensual` y `modelo-de-respaldo`.
- **Referencia**: `docs/antecedentes/competencia-1/codigo/` y las fichas de `postmortem_vercel/`.
