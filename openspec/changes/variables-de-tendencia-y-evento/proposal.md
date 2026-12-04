# Proposal

## Why

El pipeline calcula solo lags y deltas de orden 1 y 2: ninguna variable mira más de dos observaciones atrás ni combina
columnas del mismo mes. En el postmortem de la Primera Competencia, las variables de tendencia fueron la única técnica
que pasó la corrección por comparaciones múltiples: 6 de 21 en el Purgatorio contra 33 de 45
(`docs/antecedentes/competencia-1/backlog.md`, prioridad 1). Quedó afuera de `esqueleto-del-pipeline` desde la primera
versión.

Los siete experimentos medidos hasta ahora (`docs/MEJORAS.md`, filas 1 a 7) fueron ajustes chicos de la receta
(muestreo, pesos de clase, limpieza, relleno), leídos con una regla que no podía detectarlos (≈ 9 % de potencia para un
efecto verdadero de +5 M). Las variables son, junto con los hiperparámetros, el cambio con efecto plausiblemente
mayor. Por eso este cambio declara **pocos brazos, bien motivados**, y los mide con la regla de pliegues
(`docs/PLAN_PRUEBAS.md` § 35, cambio `regla-de-mejora-con-pliegues`), no con la regla anterior.

## What Changes

- **Tres bloques de variables, cada uno un brazo independiente contra el catálogo vigente** (`cf01` hoy). Las listas y
  las fórmulas están en `design.md` y se cierran en el protocolo V01 antes de fabricar:
  1. **Tendencia** (`cf01_vt`): pendiente de mínimos cuadrados de cada una de las 152 variables originales sobre los
     últimos **4 meses de calendario** (+152 columnas). Es el bloque con más evidencia (postmortem de la 1; en Features
     Históricos, la tendencia de 4 meses fue la familia que más sumó). Con 3 meses la pendiente es `delta2 / 2`, que el
     modelo ya tiene: por eso la ventana es de 4.
  2. **Razones del mes** (`cf01_vr`): 14 sumas y cocientes de columnas del mismo mes (Visa + Master, saldo y consumo
     sobre el límite, pagado sobre saldo y sobre el mínimo, totales de ahorro, inversiones, préstamos y seguros), que
     entran como columnas del mes y reciben lag y delta como las demás (+70 columnas).
  3. **Evento** (`cf01_ve`): para 8 variables de actividad, cuántos meses de la ventana de 4 estuvieron en cero y
     cuántos meses pasaron desde el último mes con actividad, más los meses que el cliente estuvo presente en la
     ventana (+17 columnas). Es el bloque con evidencia más débil.
- **Independientes, no acumulativos**: los tres se comparan contra la misma referencia. Si pasa más de uno se adopta el
  de mayor S y los demás se vuelven a medir encima («en orden, no en paralelo», `docs/MEJORAS.md`).
- **Ventana por calendario** para las variables nuevas (meses t−3 … t, no «las últimas 4 filas»), con un índice de
  mes que no salta en el cambio de año. Los lags y deltas existentes no cambian (siguen por fila).
- **Una sola definición**: los bloques viven en `pipeline_competencia02/features.py`, los declara el catálogo y los
  usan igual la fábrica, la evaluación y la corrida mensual; se repite la prueba de igualdad entre entrenamiento y
  producción. El tratamiento de variables rotas, la limpieza y el relleno se aplican antes, como para lags y deltas.
- **Regla de mejora**: la de pliegues (§ 35): cuatro pliegues (validación 201906, 201907, 201908 y 201909), métrica de
  banda 2,0–3,5 %, 20 semillas por brazo, S = ΣΔ_d > 2σ_S y ningún Δ_d < −2σ_d. σ y la referencia salen de la etapa 1
  de R01 (`resultados/r01_pliegues.json`, § 36). Los brazos, su cantidad (3), el error de la familia (≤ 2,2 %) y el
  efecto detectable se escriben **antes** de fabricar.
- **Tiempo**: el mes tarda 110–137 s de los 900 s (`docs/tiempos.md`). Las ventanas leen 4 meses, no toda la
  historia, así que el costo no crece con los meses. Se mide con `scripts/control_de_tiempo.py` y se escribe cuánto
  sobra.
- **Registro de la mejora**: cada brazo es una fila de `docs/MEJORAS.md`, se adopte o no, en la sección del protocolo
  de pliegues.

**Fuera de este cambio** (con su motivo en `design.md`): promedios, mínimos y máximos de ventana (en contra en
autoresearch), lags y deltas de orden 3 o más, lag 2 selectivo, lags existentes por calendario (E05: 13 a 24 clientes
por mes), aguinaldo, canaritos y cualquier poda de variables. Cada uno sería un brazo más y sube el error de la
familia.

**Evidencia previa (hipótesis, no hechos).** autoresearch (validación 201908): a favor, 23 razones del mismo mes
+3,22 M, cambio relativo +2,95 M, «cuántas veces subió» +2,68 M; en contra, promedio, máximo y mínimo de 3 meses
−4,75 M, lag 3 y medias móviles −1,19 a −2,93 M, combinar dos bloques −9,05 M, sacar variables en masa −5,96 M
(mediana). Features Históricos (video del 22-nov; miraron 201909 **y 201910**): tendencia de 4 meses +2,2 M y +4,6 M
con todas las semillas a favor; rachas en cero, lags 3 a 5 y canaritos no mejoraron; el paquete de 960 columnas
redujo la ganancia. Esa evidencia eligió los bloques: es una contaminación que no se puede cerrar y queda escrita en el
protocolo.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `historia-y-features`: bloques de variables declarados en el catálogo (tendencia, razones del mes y evento), con
  ventana por calendario y la misma definición en la fábrica y en la corrida.
- `calidad-de-datos`: una variable rota en el mes M llega tratada a las ventanas de M+1 a M+3.
- `fabrica-de-modelos`: la lista de predictores de cada modelo sale de los bloques que declara su catálogo.

## Impact

- **Código**: `pipeline_competencia02/features.py` (bloques), `pipeline_competencia02/catalogo.py` (campo `variables`
  y brazos derivados), `entrenamiento/fabrica.py`, `pipeline_competencia02/etapas/features.py`,
  `experimentos/cf01_cortes.py` y `experimentos/r01_pliegues.py` (predictores por catálogo), pruebas.
- **Depende de** `regla-de-mejora-con-pliegues` mergeado y de la etapa 1 de R01 (σ y referencia, § 36).
- **Referencia**: `docs/antecedentes/competencia-1/codigo/fe_panel.py` (se copia lo que sirva, no se importa).
- **Cómputo**: ≈ 5 VM-hora para los tres brazos y su evaluación; si alguno se adopta, ≈ 7 VM-hora más (catálogo
  completo, tiempo y referencia nueva). Se anota en `docs/nube.md`.

## Decisiones tomadas

- **Regla de meses (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Este cambio se define y se mide solo con
  2019; 201910 sigue bloqueado; 2020 sirve solo para ensayar y medir el tiempo, sin elegir ni ajustar nada.
- **Regla de mejora (4-dic).** La de pliegues del § 35 reemplaza a «mejor en 201908 y 201909 con 15 de 20 semillas»,
  que citaba la versión anterior de esta propuesta.
