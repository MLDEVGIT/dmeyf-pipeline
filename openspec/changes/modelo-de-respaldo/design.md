# Design

## Context

La motivación está en `proposal.md`. Lo que condiciona el cómo:

- **Lo que ya hay.** La etapa `calidad` marca el mes **degradado** si llegan rotas más de 10 variables (el máximo de un
  mes de 2019, 201910; `politica_incidentes.json`), y la corrida sigue con la recomendada. Las variables rotas se
  tratan con «último valor» antes de lags y deltas (C02, `docs/PLAN_PRUEBAS.md` § 23–24): con 40 variables en cero, el
  catálogo tratado pierde mucho menos que sin tratar. El catálogo vigente es `cf01_m25` (binario recomendado,
  multiclase alternativo, 760 variables). El catálogo y la corrida admiten N estrategias (`n-estrategias`): una tercera
  estrategia no toca ninguna etapa.
- **La regla de medición.** § 35 (pliegues 201906–201909, banda 2,0–3,5 %, ensambles de 20, pool de 60, K = 2) con
  `cf01_m25` de referencia: R_d, σ_d y σ_S de la etapa 1 de R02 (§ 40; σ_S = 4,93 M, umbral 9,85 M). En el bucket ya
  están, por pliegue, el pool de 60 de `cf01_m25` y la fila 0b `cf01_m25_s2` (las 20 semillas 20261224–20261243 de los
  brazos de R02): **no hay que fabricar ninguna referencia.**
- **Lo que la historia rompe.** Un modelo con lags y deltas ve la rotura de M en M (el valor), en M+1 (lag1, delta1) y
  en M+2 (lag2, delta2). El tratamiento la tapa con el último valor sano; un modelo sin historia solo la ve en M.
- **Meses.** Solo 2019 para definir y medir; 201910 bloqueado; 2020 solo para ensayar (`docs/CONSIGNA.md`).

## Goals / Non-Goals

**Goals:**
- Un respaldo que no dependa de la historia, declarado en el catálogo, con la misma receta que la recomendada salvo
  las variables, y una sola definición de «qué variables usa» para la fábrica, la medición y la corrida.
- Medir con 2019, antes de agregarlo, cuánto pierde en meses sanos y si salva algo en meses rotos, con un protocolo
  escrito antes de calcular (§ 43) y dentro de la regla de pliegues contra `cf01_m25`.
- Si entra: que la corrida lo puntúe cada mes y que el reporte muestre, en un mes degradado, qué habría enviado.

**Non-Goals:**
- Que la salida cambie de estrategia en un mes degradado (decisión 1). Si S01 dice que el respaldo salva mucho, pasar
  a eso es otro cambio, con esta evidencia.
- Un modelo por profundidad de historia (`estrategias-del-podio`): misma idea para otro problema (clientes nuevos);
  se decide allá, con lo que deje S01.
- Recalibrar el límite de degradación (decisión 6) o cambiar el tratamiento de variables rotas.
- El multiclase sin historia: la regla mide el binario, que es la recomendada.

## Decisions

### 1. Qué hace el respaldo en un mes degradado: (b), se puntúa y se muestra; la salida sigue siendo la recomendada

Opciones de la propuesta: (a) la salida pasa al respaldo; (b) el respaldo se puntúa y se muestra en el reporte, sin
reemplazar la salida; (c) otra regla. **Se elige (b).** Por qué:

1. **No hay evidencia de que (a) gane, y la que hay va en contra.** Con el tratamiento «último valor», C02 midió que
   el catálogo tratado pierde poco con 9 a 40 variables rotas (§ 24). Cambiar la salida a un modelo que no se midió
   en meses rotos sería elegir con lo que se espera, no con lo que se midió. S01 mide justamente eso; (a) puede venir
   después, en otro cambio, si S01 dice que el respaldo salva.
2. **(a) obliga a calibrar un disparador sin datos para hacerlo.** La única rotura grande real está en 2020 (202006:
   30 a 47 variables), que no se puede usar para elegir. En 2019 el mes más roto tiene 10. Un disparador ajustado con
   roturas simuladas que salte en un mes real distinto cambia la salida de ese mes con un modelo que pierde en los
   meses sanos.
3. **Conserva dos requisitos vigentes** sin modificarlos: «La corrida no se detiene por datos rotos» (termina con la
   recomendada) y «Misma recomendada todos los meses» (`probabilidad` significa lo mismo). (a) los cambiaba y cambiaba
   el significado de la columna en los meses degradados.
4. **El costo es tiempo, no ganancia.** Un binario de 20 semillas con 152 variables suma unos segundos por mes
   (§ Tiempo); la salida no cambia ni un byte.
5. **Se explica en una línea en el examen**: el respaldo es una alternativa más; la salida es siempre la recomendada.

Con (b), «el reporte muestra qué habría recomendado la estrategia normal» (propuesta) se invierte: la salida es la
normal, y el reporte muestra, en el mes degradado, qué habría enviado el respaldo y cuánto coincide con la salida.

### 2. Dos brazos: sin historia, y sin historia ni las variables que ya se rompieron

| Brazo | Variables del binario | Por qué |
| --- | --- | --- |
| `cf01_m25_sh` | las 152 del mes (sin `_lag1`, `_delta1`, `_lag2`, `_delta2`) | una rotura en M no le cambia M+1 ni M+2 |
| `cf01_m25_shr` | las 152 menos las 10 que la detección marcó rotas en 201901–201905 (142) | además, inmune a que se rompan otra vez las que ya se rompieron (201910 repite las de rentabilidad y comisiones de 201905) |

- **Todo lo demás es `cf01_m25_s2`**: muestreo de CONTINUA f = 0,25 con peso 4, tratamiento «último valor»,
  hiperparámetros, 300 rondas y las **20 semillas de la fila 0b** (20261224–20261243). Con la misma semilla, la
  muestra de CONTINUA depende solo de la clase y la semilla: el brazo sortea **las mismas filas** que la fila 0b, y
  la lectura pareada contra ella cambia solo las variables (control `mismas_filas_que_la_fila_0b`). Es además lo que
  exige el requisito «Brazos con semillas que nadie eligió».
- **La lista de `shr` sale de `resultados/c01_calidad_2019.json` hasta 201905**, el mes anterior al primer validado:
  ningún pliegue la elige con su futuro, y en producción el mes anterior se conoce. Las tres que se rompieron solo en
  201910 (`chomebanking_transacciones`, `ctarjeta_visa_descuentos`, `mtarjeta_visa_descuentos`) quedan dentro: el
  mes está bloqueado. «Contadores de transacciones» de la propuesta venía de 2020 y no se usa.
- **Por qué no más brazos:** cada uno suma ≈ 0,7 % de falso positivo por escenario decisivo (decisión 4); estos dos
  responden las dos preguntas de la propuesta.

### 3. Las variables de una estrategia: un campo y una función

- Campo nuevo en la estrategia: `"variables": {"solo_mes": true, "excluidas": [...], "n": 142, "sha256_nombres": …}`.
  `catalogo.predictores_de(e, pred)` devuelve la parte de la lista del catálogo que usa la estrategia, en su orden; sin
  el campo, la lista entera (`cf01_m25` y todos los catálogos de antes no cambian: mismas huellas). Comprueba la huella
  (`n`, `sha256_nombres` los escribe `derivar`); una clave desconocida, una excluida que no está o `solo_mes` con
  bloques de ventana (que también son historia) son errores.
- La lista del catálogo (`predictores.json`, 760) **no cambia**: la etapa `features` calcula lo mismo y cada estrategia
  toma sus columnas. Quienes la usan: la fábrica (`entrenar`: un `Dataset` binado propio con `X[:, columnas]`; el
  manifiesto dice `variables_por_estrategia`), la inferencia (`cargar_modelos` verifica los nombres contra la lista de
  la estrategia; `inferir` predice con `X[:, columnas]`) y la medición (`r01_pliegues.puntajes`).
- Alternativa descartada: entrenar con los lags en NaN y la lista de 760. No toca la inferencia, pero «el modelo no
  usa lags porque nunca pudo partir por ellos» es más difícil de explicar y de comprobar que «el modelo tiene 152
  nombres».

### 4. Medición S01: meses sanos con la regla de siempre, meses rotos inyectados

Protocolo completo en `docs/PLAN_PRUEBAS.md` § 43 (escrito antes del código que mide). Resumen:

- **Meses sanos** (`experimentos/r01_pliegues`, sin cambios de lógica): los dos brazos contra el pool de `cf01_m25`,
  fila 0b, lectura pareada. Se espera que pierdan; se informa cuánto (S ± 2·σ_S).
- **Meses rotos** (`experimentos/s01_respaldo`): los patrones de C02 (`real` = las 7 de 201905, y 9, 20 y 40 al azar,
  anidados, de `resultados/c02_tratamiento.json`) en cero para todos los clientes del mes validado d o del anterior,
  d − 1. 8 escenarios más el limpio. Las variables se calculan **como la corrida**: la detección de `calidad.py` marca
  lo que ve y el tratamiento del manifiesto lo trata; la historia se corta en d. Bajo cada escenario se puntúan el
  pool (R_d y σ de esa rotura), la fila 0b y los brazos, y se aplica la regla del § 35.
- **Regla de entrada** (escrita antes): un brazo **salva** en un escenario si cumple la regla del § 35 ahí, con la
  fila 0b dentro de ±2·σ_S. **Entra** si salva en alguno de los dos escenarios decisivos, `n20_d` y `n40_d` (20 o 40
  variables rotas en el mes validado: los que la corrida marcaría degradados). Si entran los dos, el de mayor S en
  meses sanos (pierde menos donde se lo ve todos los meses). Error de la familia: 2 brazos × 2 escenarios, ≤ 2,9 %.
- **Por qué esos dos y no los ocho:** con (b) el respaldo importa en los meses degradados; `real` y `n9` no llegan al
  límite y los casos d − 1 miden el arrastre de los lags, que el tratamiento ya tapa. Se informan todos; deciden dos.
- **Controles:** sin inyectar, el ruido es el de la etapa 1 de R02, la fila 0b la de R02 y los brazos los de la
  medición de meses sanos; cada brazo sorteó las mismas filas que la fila 0b; el mes roto nunca es de train.

### 5. El catálogo con el respaldo: `cf01_m25_rs`

- `cf01_m25` sin tocar (mismos modelos, huellas y cortes) y, tercera, el binario del brazo que entre, con
  `respaldo: true`, rol `alternativa`, train 201903–201906, las mismas 20 semillas y **el corte de la recomendada**
  (2,325 %): no decide nada y su lista queda del mismo tamaño que la publicada, así la coincidencia se lee directo.
  `catalogo.validar` admite a lo sumo un respaldo y nunca como recomendada.
- Se registra (`CATALOGOS["cf01_m25_rs"] = catalogo.con_respaldo(<brazo>)`), se deriva (`derivar_respaldo`) y se
  fabrica **solo si S01 dice que entra**: hasta entonces no hay ningún brazo elegido que nombrar. Fabricarlo es entrenar 20 binarios de 152 variables: los otros 40 se
  reanudan de `cf01_m25`.
- Ser el predeterminado (`catalogo.ACTIVO`) pide control de tiempo y ensayo 202001–202006 con ese catálogo
  (requisito «Catálogo predeterminado respaldado»; la recomendada es la de `cf01_m25`, así que la regla ya está
  cumplida) y lo decide el equipo, como la clase.

### 6. El límite de degradación no se recalibra

Con (b) el límite no dispara nada nuevo: solo dice en qué meses el reporte destaca al respaldo. Se queda en 10. S01
informa, por escenario, si la corrida lo habría marcado degradado (cuántas inyectadas detecta).

### 7. El reporte

- `reporte.json` del mes gana `respaldo` (id, `degradado`, envíos, coincidencia con la recomendada y cuál fue la
  salida) solo si el catálogo tiene un respaldo; la estrategia lleva `variables` (cuántas) y `respaldo`. Con
  `cf01_m25`, el reporte es el de hoy.
- El respaldo es una alternativa más: aparece todos los meses en el tablero como cualquier estrategia
  (`n-estrategias`). En un mes degradado, la nota de calidad dice además cuántos habría enviado el respaldo y cuánto
  coincide con la salida, y que la salida fue la recomendada.

## Tiempo

- **Corrida:** T(N) ≈ T_fijo + Σ semillas · c (`n-estrategias`): un binario de 20 semillas ≈ 0,8 s por semilla con
  760 columnas; con 152 los árboles son los mismos (300) y la predicción no cuesta más. `cf01_m25` tarda ≈ 130 s por
  mes: con el respaldo, ≈ 145 s; sobran ≈ 750 s. Se mide con `scripts/control_de_tiempo.py --catalogo cf01_m25_rs
  --mes 202006 --limite 900` antes de proponerlo como predeterminado.
- **Medición en la VM** (`scripts/s01_vm.sh`): 2 VMs para los brazos (≈ 35 min cada una: la cadena desde el crudo y
  80 modelos de 152 variables, ≈ 5–10 s cada uno), y en una de ellas los meses sanos (≈ 15 min) y los rotos
  (≈ 1 h 30 min: 9 escenarios × 4 pliegues, cada uno con las variables del mes y 140 modelos puntuados, más los 1.000
  sorteos del ruido por escenario). **≈ 3,5–4,5 VM-hora (≈ US$ 2–2,5), ≈ 2 h 30 min de reloj.** Con el catálogo
  `cf01_m25_rs` (solo si entra): 1 VM ≈ 1 h más.

## Risks / Trade-offs

- **El respaldo pierde mucho en meses sanos y no salva nada** → resultado válido y el más probable: no entra, el
  catálogo sigue siendo `cf01_m25` y queda medido por qué (§ 44).
- **La rotura inyectada no es la de 2020** (ceros para todos los clientes; en 202006 no todo fue así) → es la de C02,
  con la que se eligió el tratamiento; se escribe como limitación.
- **El tratamiento ya le da historia al respaldo en el mes roto** (el último valor sano viene del mes anterior) → es
  lo que hace la corrida; el respaldo es inmune a lo que arrastran los lags, no al valor del mes.
- **Los brazos comparten semillas y filas con la fila 0b**: si esas semillas tienen suerte en un pliegue, se mueven
  juntos → la fila 0b está para verlo, y la regla es contra el pool.
- **Más columnas en el reporte con tres estrategias** → ya lo resolvió `n-estrategias`.

## Migration Plan

1. Protocolo § 43 commiteado. 2. Código y pruebas; revisión. 3. VMs (etapas 1 y 2 de `s01_vm.sh`). 4. § 44, filas
de `docs/MEJORAS.md` (sumable = no: el respaldo no cambia la recomendada). 5. Solo si entra: corregir `cf01_m25_rs`
en `CATALOGOS`, derivarlo, fabricarlo, control de tiempo; activarlo lo decide el equipo. Vuelta atrás: un catálogo sin
`variables` ni `respaldo` se comporta como hoy.

## Open Questions

- Si el respaldo entra: ¿se activa `cf01_m25_rs` para las carpetas nuevas (y para la clase)? Lo decide el equipo
  después de S01, con el control de tiempo y el ensayo.
