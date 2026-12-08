# Registro de mejoras

Una fila por medición de un cambio siguiente (tarea 7.9 de `esqueleto-del-pipeline`), para poder sumar qué mejoró el
modelo. Cada cambio de OpenSpec que propone una mejora anota acá su resultado.

## Protocolo (vale para todas las filas de esta sección)

El del catálogo congelado `cf01`: ensamble de 20 semillas por objetivo (20261124–20261143), 300 rondas, tratamiento de
variables rotas «último valor», corte por el procedimiento de `docs/PLAN_PRUEBAS.md` § 13–15 (mínimo volumen
equivalente con 201908 y 201909), ganancia del binario (la recomendada) en su corte, meses **201908 y 201909**.
Octubre bloqueado; nada de 2020. Si el protocolo cambia, se vuelve a medir la fila 0 y empieza una sección nueva:
diferencias medidas con protocolos distintos no se suman.

**Semillas a favor.** La columna «Semillas con Δ pareada > 0» es descriptiva: con 5 semillas, 4 de 5 a favor pasa por
azar el 18,75 % de las veces y sólo 5 de 5 queda por debajo de 10 % (nota del § 23 de `docs/PLAN_PRUEBAS.md`); con 20
semillas, 15 de 20 queda por debajo de 2,1 %. Las semillas se miden sobre los mismos meses: no reemplazan otro mes.

**En orden, no en paralelo.** La diferencia es siempre contra el catálogo vigente en ese momento. Si dos candidatos se
miden contra la misma referencia y se adoptan los dos, el segundo se vuelve a medir sobre el primero antes de marcarlo
sumable; así, la suma en orden de las filas adoptadas y sumables da la mejora total.

**No sumables:** lo que no es «el catálogo con un cambio más» (meses con variables rotas inyectadas, reentrenamiento
mensual simulado, diagnósticos).

## Filas

| # | Cambio y experimento | Referencia → candidato | Ganancia ensamble 201908 (Δ) | Ganancia ensamble 201909 (Δ) | Semillas con Δ pareada > 0 | Δ AUC BAJA+2 | Δ tiempo de la corrida | Adoptado | Sumable | Respaldo en `resultados/` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | `esqueleto-del-pipeline`: catálogo congelado `cf01` (7.7) | — → `cf01` | 199,02 M (corte 2,40 %, 3.163 envíos) | 245,22 M (3.203 envíos) | — | AUC 0,9034 / 0,9039 | 110 s por mes en la VM (202001) | sí | — (es la base) | `cf01_cortes.json`, `t02_tiempos_vm_202001.json`, `docs/tiempos.md` |
| 1 | `muestreo-de-continua`: M01, f = 0,25 (todas las bajas y el 25 % de CONTINUA con peso 4) | `cf01` → `cf01_m25` | 210,54 M (+11,52 M; corte 2,325 %, 3.064 envíos) | 251,29 M (+6,08 M; 3.102 envíos) | 15 de 20 / 14 de 20 | +0,0022 / +0,0027 | inferencia igual; entrenamiento 2,92× más rápido (63,9 s contra 186,5 s por semilla: 40 modelos en ≈ 21 min contra ≈ 62 min) | sí por la regla de M01 (no pierde; la ganancia a favor es ruido entre muestras, § 26); a la versión de la clase, lo decide el equipo (5.3) | sí | `m01_muestreo.json`, `m01_fidelidad.json` (no fiel: los experimentos comparan con f = 1), `m01_exploratorio_f010.json`, `m01_muestreo_sin_peso.json` |
| 2 | `peso-de-baja1`: P01, binario con BAJA+1 a 0,5 y a 0,3 (CONTINUA y BAJA+2 a 1) | `cf01` → `cf01_p05` / `cf01_p03` | 0,5: 208,26 M (+9,24 M; corte 2,60 %, 3.427 envíos) · 0,3: 200,75 M (+1,73 M; corte 2,625 %, 3.460 envíos) | 0,5: 239,00 M (−6,21 M; 3.469 envíos) · 0,3: 233,67 M (−11,55 M; 3.503 envíos) | 0,5: 12 de 20 / 9 de 20 · 0,3: 9 de 20 / 5 de 20 | 0,5: −0,0013 / −0,0005 · 0,3: −0,0034 / −0,0030 | ninguno (inferencia igual; entrenar el binario 48,2 s contra 47,0 s) | no: ningún peso cumple la regla del § 27 (los dos pierden en 201909) | — (no adoptado) | `p01_peso_baja1.json` |
| 3 | `limpieza-de-datos-rotos`: L01 paso 1, cierre de trimestre (`Visa_mpagado`, `Visa_delinquency`, `Master_mpagado` toman el valor del mes anterior en 03, 06, 09 y 12) | `cf01` → `cf01_lt` | 200,06 M (+1,04 M; corte 2,675 %, 3.525 envíos) | 239,55 M (−5,67 M; 3.569 envíos) | 11 de 20 / 10 de 20 | −0,0022 / −0,0004 | ninguno (mismas variables; la corrida aplica una vista más) | no: no cumple la regla del § 29 (pierde en 201909) | — (no adoptado) | `l01_limpieza.json`, `l01_series.json` |
| 4 | `limpieza-de-datos-rotos`: L01 paso 2, cambio de definición (`cpagodeservicios`, `mpagodeservicios` faltantes antes de 201906) | `cf01` → `cf01_ld` | 201,47 M (+2,45 M; corte 2,575 %, 3.394 envíos) | 243,21 M (−2,01 M; 3.436 envíos) | 13 de 20 / 7 de 20 | −0,0015 / −0,0003 | ninguno (mismas variables; la corrida aplica una vista más) | no: no cumple la regla del § 29 (pierde en 201909) | — (no adoptado) | `l01_limpieza.json`, `l01_series.json` |
| 5 | `imputacion-de-faltantes`: I01 paso 1, I1: último valor del cliente sin límite para los faltantes de 148 variables (antes de lags y deltas) | `cf01` → `cf01_i1` | 203,80 M (+4,79 M; corte 2,875 %, 3.789 envíos) | 239,91 M (−5,31 M; 3.836 envíos) | 11 de 20 / 12 de 20 | +0,0005 / −0,0016 | variables: +10,7 s por mes en 201912 (16,2 s contra 5,5 s; 43,2 s extrapolado a 202108); entrenar 49,8 s / 147,4 s por semilla | no: no cumple la regla del § 31 (pierde en 201909) | — (no adoptado) | `i01_relleno.json` |
| 6 | `imputacion-de-faltantes`: I01 paso 2, I2: I1 y la mediana de 201903–201906 para lo que queda | `cf01` → `cf01_i2` | 202,51 M (+3,49 M; corte 3,275 %, 4.316 envíos) | 239,53 M (−5,69 M; 4.370 envíos) | 15 de 20 / 12 de 20 | +0,0016 / +0,0003 | variables: +10,6 s por mes en 201912 (16,1 s contra 5,5 s; 43,0 s extrapolado a 202108); entrenar 48,3 s / 142,6 s por semilla | no: no cumple la regla del § 31 (pierde en 201909 y la transferencia pasa el tope) | — (no adoptado) | `i01_relleno.json` |
| 7 | `peso-de-baja3`: P03, binario con BAJA+3 (presente en t+1 y t+2, ausente en t+3; solo 201903–201905) como positiva a 0,25 y a 0,5 | `cf01` → `cf01_b3025` / `cf01_b305` | 0,25: 201,60 M (+2,58 M; corte 3,30 %, 4.349 envíos) · 0,5: 203,03 M (+4,01 M; corte 2,775 %, 3.657 envíos) | 0,25: 243,02 M (−2,20 M; 4.403 envíos) · 0,5: 243,57 M (−1,65 M; 3.703 envíos) | 0,25: 19 de 20 / 12 de 20 · 0,5: 16 de 20 / 13 de 20 | 0,25: +0,0020 / +0,0005 · 0,5: +0,0027 / +0,0016 | ninguno (inferencia igual; entrenar el binario 48,3 s y 48,2 s contra ≈ 47 s) | no: ningún peso cumple la regla del § 33 (los dos pierden en 201909) | — (no adoptado) | `p03_peso_baja3.json`, `tc03_target_b3.json` |

## Sección 2 — protocolo con pliegues (desde el 3-dic; `docs/PLAN_PRUEBAS.md` § 35)

Las filas 0 a 7 de arriba se midieron con el protocolo anterior (201908 y 201909, cada brazo en su corte, 15 de 20
semillas) y quedan como historia: **sus diferencias no se suman ni se comparan con las de esta sección.** Por qué se
cambió: § 35 (los efectos que se prueban son de menos de 5 clientes por mes y esa regla no los distingue del ruido).

**Protocolo de esta sección** (enmendado el 3-dic tras la revisión del código, antes de correr nada). Cuatro pliegues
dentro de 2019 (train 201903 … d − 2 → validación d, con d = 201906, 201907, 201908 y 201909); solo el binario; métrica
M_d = promedio de la curva de ganancia del ensamble de 20 semillas entre el 2,0 % y el 3,5 % de los clientes del mes
(sin corte por brazo); referencia R_d = media de M_d sobre ensambles de 20 sacados de un pool de 60 semillas del
binario de `cf01` que ningún brazo usa (20261144–20261203); ruido σ_d y σ_S = desvío de la diferencia entre dos de esos
ensambles disjuntos (solo ruido de semillas). Un cambio **mejora** si S = Σ_d (M_d − R_d) > 2·σ_S y en ningún pliegue
M_d − R_d < −2·σ_d. Se anota siempre S con su intervalo S ± 2·σ_S y, como descripción, la suma de las diferencias
contra `cf01` con las mismas 20 semillas. Octubre bloqueado; nada de 2020. «En orden, no en paralelo» y «No sumables»
valen igual que arriba.

**Fila 0:** `cf01` con sus 20 semillas del catálogo, puntuado como un brazo contra el pool. Es el control nulo: su S
debería quedar dentro de ±2·σ_S.

**Los nueve brazos de las filas 1 a 7 se vuelven a puntuar acá** (declarado en el § 35 antes de calcular): todos, y
ninguno se adopta por su lectura de 201908 y 201909 sola. **`cf01_ld` no es elegible para adopción** en esta medición:
sus pliegues de 201906 y 201907 están contaminados (§ 35, punto 6); se informa igual.

| # | Cambio y experimento | Referencia → candidato | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S (suma) e intervalo ± 2·σ_S | Peor pliegue contra −2·σ_d | S contra `cf01` con las mismas semillas (descriptivo) | Mejora | Adoptado | Sumable | Respaldo en `resultados/` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | `regla-de-mejora-con-pliegues`: `cf01` con sus 20 semillas contra el pool de 60 (control nulo; R_d = 219,47, 282,33, 199,27 y 237,54 M; σ_d = 3,48, 2,43, 3,11 y 2,92 M; σ_S = 5,72 M) | pool → `cf01` | +2,52 M | −1,42 M | −1,82 M | +0,79 M | +0,07 M (−11,38 M a +11,52 M) | −0,59 σ_d (201907): no veta | — (es `cf01`) | no (dentro del ruido, como se esperaba) | — | — (es la base) | `r01_pliegues_etapa1.json`; PLAN_PRUEBAS § 36 |
| 1 | `regla-de-mejora-con-pliegues`: R01, M01 con f = 0,25 (todas las bajas y el 25 % de CONTINUA con peso 4) | `cf01` → `cf01_m25` | +10,64 M | +6,83 M | +10,32 M | +13,97 M | +41,75 M (+30,31 M a +53,20 M) | +2,81 σ_d (201907): no veta | +41,69 M | sí | **sí** (6-dic, `activar-cf01-m25`): pasa en las seis bandas de la sensibilidad y R02 lo confirmó pool contra pool (+36,34 M, § 40); catálogo predeterminado desde el 6-dic | sí: es la referencia de lo que sigue | `r01_pliegues.json`, `r01_sensibilidad.json`, `activar_tiempo.json`, `activar_ensayo.json`; PLAN_PRUEBAS § 36 y § 40 |
| 2 | `regla-de-mejora-con-pliegues`: R01, P01 con BAJA+1 a 0,5 | `cf01` → `cf01_p05` | +8,71 M | +2,01 M | +2,88 M | +5,98 M | +19,59 M (+8,14 M a +31,04 M) | +0,83 σ_d (201907): no veta | +19,53 M | sí | no: encima de `cf01_m25` no mejora (R02, Sección 3: +0,56 M contra 9,85 M) | — (no adoptado) | `r01_pliegues.json`, `r01_sensibilidad.json`, `r02_pliegues.json`; PLAN_PRUEBAS § 36 y § 40 |
| 3 | `regla-de-mejora-con-pliegues`: R01, P01 con BAJA+1 a 0,3 | `cf01` → `cf01_p03` | +6,55 M | +3,75 M | +0,95 M | +3,14 M | +14,39 M (+2,95 M a +25,84 M) | +0,31 σ_d (201908): no veta | +14,33 M | sí | no (recomendación, a confirmar en 8.3): es el mismo parámetro que `cf01_p05` con menor S, y pasa solo en 3 de las 6 bandas de la sensibilidad | — (no adoptado) | `r01_pliegues.json`, `r01_sensibilidad.json`; PLAN_PRUEBAS § 36 |
| 4 | `regla-de-mejora-con-pliegues`: R01, L01 paso 1, cierre de trimestre | `cf01` → `cf01_lt` | +0,95 M | −1,13 M | −0,92 M | +1,49 M | +0,39 M (−11,06 M a +11,84 M) | −0,46 σ_d (201907): no veta | +0,32 M | no | no: no cumple la regla del § 35 (S dentro del ruido) | — (no adoptado) | `r01_pliegues.json`, `r01_sensibilidad.json`; PLAN_PRUEBAS § 36 |
| 5 | `regla-de-mejora-con-pliegues`: R01, L01 paso 2, cambio de definición (**no elegible**: pliegues de 201906 y 201907 contaminados, § 35 punto 6) | `cf01` → `cf01_ld` | +4,25 M | −1,50 M | −0,77 M | +1,96 M | +3,94 M (−7,51 M a +15,39 M) | −0,62 σ_d (201907): no veta | +3,87 M | no | no: no elegible, y además no cumple la regla del § 35 | — (no adoptado) | `r01_pliegues.json`, `r01_sensibilidad.json`; PLAN_PRUEBAS § 36 |
| 6 | `regla-de-mejora-con-pliegues`: R01, I01 paso 1, I1 (último valor) | `cf01` → `cf01_i1` | +3,32 M | −2,29 M | −0,60 M | −0,79 M | −0,36 M (−11,81 M a +11,09 M) | −0,94 σ_d (201907): no veta | −0,42 M | no | no: no cumple la regla del § 35 (S dentro del ruido) | — (no adoptado) | `r01_pliegues.json`, `r01_sensibilidad.json`; PLAN_PRUEBAS § 36 |
| 7 | `regla-de-mejora-con-pliegues`: R01, I01 paso 2, I2 (último valor y mediana del train del pliegue) | `cf01` → `cf01_i2` | +5,20 M | +7,75 M | −1,17 M | +0,30 M | +12,07 M (+0,62 M a +23,52 M) | −0,38 σ_d (201908): no veta | +12,00 M | sí (por 0,62 M) | no (recomendación, a confirmar en 8.3): frágil; la ganancia está en los pliegues con 2 y 3 meses de train, no gana en 201908 ni en 201909, pasa en 4 de las 6 bandas y agrega tiempo al cálculo de variables | — (no adoptado) | `r01_pliegues.json`, `r01_sensibilidad.json`; PLAN_PRUEBAS § 36 |
| 8 | `regla-de-mejora-con-pliegues`: R01, P03 con BAJA+3 a 0,25 | `cf01` → `cf01_b3025` | +3,32 M | −2,57 M | +0,07 M | +2,43 M | +3,25 M (−8,20 M a +14,70 M) | −1,06 σ_d (201907): no veta | +3,18 M | no | no: no cumple la regla del § 35 (S dentro del ruido) | — (no adoptado) | `r01_pliegues.json`, `r01_sensibilidad.json`; PLAN_PRUEBAS § 36 |
| 9 | `regla-de-mejora-con-pliegues`: R01, P03 con BAJA+3 a 0,5 | `cf01` → `cf01_b305` | +9,03 M | +4,56 M | +2,37 M | +5,03 M | +20,99 M (+9,54 M a +32,44 M) | +0,76 σ_d (201908): no veta | +20,92 M | sí | no: encima de `cf01_m25` no mejora (R02, Sección 3: +6,11 M contra 9,85 M; positivo y no demostrado) | — (no adoptado) | `r01_pliegues.json`, `r01_sensibilidad.json`, `r02_pliegues.json`; PLAN_PRUEBAS § 36 y § 40 |
| V01-1 | `variables-de-tendencia-y-evento`: V01, bloque «tendencia» (912 variables) | `cf01` → `cf01_vt` | −3,60 M | +1,06 M | −1,06 M | +4,18 M | +0,58 M (−10,87 M a +12,03 M) | −1,03 σ_d (201906): no veta | +0,52 M | no | no | — (no adoptado) | `v01_variables.json`; PLAN_PRUEBAS § 38 |
| V01-2 | `variables-de-tendencia-y-evento`: V01, bloque «razones del mes» (830 variables) | `cf01` → `cf01_vr` | +3,74 M | +1,03 M | −7,17 M | +0,78 M | −1,62 M (−13,07 M a +9,83 M) | −2,31 σ_d (201908): veta | −1,68 M | no | no | — (no adoptado) | `v01_variables.json`; PLAN_PRUEBAS § 38 |
| V01-3 | `variables-de-tendencia-y-evento`: V01, bloque «evento» (777 variables) | `cf01` → `cf01_ve` | +0,69 M | +0,88 M | −0,56 M | −2,18 M | −1,17 M (−12,61 M a +10,28 M) | −0,75 σ_d (201909): no veta | −1,23 M | no | no | — (no adoptado) | `v01_variables.json`; PLAN_PRUEBAS § 38 |

**Lectura de las filas 1 a 9 (4-dic, `docs/PLAN_PRUEBAS.md` § 36).** Por la regla mejoran cinco (`cf01_m25`,
`cf01_b305`, `cf01_p05`, `cf01_p03` y `cf01_i2`). La columna «Adoptado» de esos cinco es la **recomendación** de quien
orquestó la medición, no una decisión: la decisión es del equipo (tarea 8.3 del cambio) y se escribe acá. Las tres
filas candidatas se midieron de a una contra `cf01`: sus S **no se suman** («en orden, no en paralelo»); el paso
siguiente recomendado es un brazo combinado, declarado antes de fabricarlo, y aparte una medición del corte (§ 36,
hallazgo sobre la curva de `cf01`). Ninguna fila es sumable todavía.

**A01 — reajuste mensual contra estático** (`reajuste-mensual`; protocolo en `docs/PLAN_PRUEBAS.md` § 37, escrito el
4-dic antes de calcular). No es una fila de la tabla de arriba: no compara un brazo contra el pool, sino modelos de
los pliegues de `cf01` puntuados en meses posteriores al suyo (reajuste = el modelo del pliegue del mes; estático = el
de un pliegue anterior), sin entrenar nada. Se informa como estimación ± 2·ee, con dos veredictos separados.

| Medición | Qué compara | S = D(a) + D(c) + D(f) ± 2·ee | V_S (efecto de la ventana, a igual tamaño) | Costo de usar s₀ semillas | δ₈₀ (efecto detectable) | ¿Entra como alternativa? | ¿Evidencia para recomendada? | Sumable | Respaldo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A01 | reajuste de s₀ = 7 semillas contra estático de 20, un mes de atraso, en 201907, 201908 y 201909 (pares a, c y f) | −2,01 M ± 6,54 M: no se distingue de cero. Por par: a −3,78 M ± 3,97 M; c +4,46 M ± 3,09 M; f −2,69 M ± 2,65 M | +4,58 M ± 6,59 M: no se distingue de cero | −1,63 M, −2,65 M y −2,31 M por mes | 3,10 M por mes (con potencia para 5 M) | **sí**: por A01 (V_S > −2·ee, s₀ ≥ 5) y por el tiempo medido en la VM el 4-dic (ensayo 202001–202006: mes más largo 609,5 s de 900; reajuste de 449,2 a 487,6 s, disponible los seis meses; salidas idénticas a las de `cf01`; `docs/tiempos.md`) | **no**: S no supera 2·ee, D(f) < 0 y el par f pierde más de 2·ee | no | `resultados/a01_reajuste.json`, `a01_reajuste_ruido.json`, `reajuste_equivalencia.json`, `reajuste_tiempo.json`, `reajuste_ensayo.json`; PLAN_PRUEBAS § 37 |

**Para el equipo (tarea 8.4 de `reajuste-mensual`, sin decidir): ¿`cf01_rj` va a la clase?** Lo que hay: (1) 2019 no
muestra ganancia del reajuste como está especificado (A01: S = −2,01 M ± 6,54 M; el par con la forma de producción,
−2,69 M ± 2,65 M); (2) en la VM entra en el tiempo (564 a 610 s por mes en 202001–202006, contra 110–137 s de `cf01`),
con los meses posteriores a 202006 sin medir y el tiempo creciendo con los clientes; (3) la salida de la recomendada
no se toca: es idéntica byte a byte con y sin el reajuste, esté disponible o no. Llevarlo es pagar ≈ 8 minutos por mes
por una alternativa de seguimiento, sin evidencia de que rinda más. Promoverlo a recomendada es otro cambio.

## Sección 3 — encima de M25 (R02; `docs/PLAN_PRUEBAS.md` § 39 y § 40; medida el 5-dic: ningún brazo mejora)

En la Sección 2 cumplieron la regla cinco brazos (§ 36, etapa 2). Por «en orden, no en paralelo», el de mayor S
(`cf01_m25`, +41,75 M) pasa a ser la **referencia de la medición** y los demás se vuelven a medir encima de él: **las
diferencias de esta sección son contra `cf01_m25` y no se suman con las de la Sección 2 medidas contra `cf01`.** El
catálogo de la corrida siguió siendo `cf01` hasta el 6-dic, cuando `activar-cf01-m25` activó `cf01_m25` (abajo).

**Protocolo de esta sección** (§ 39, escrito antes de calcular). El de la Sección 2 con otra referencia: R_d, σ_d y σ_S
salen de un pool de 60 semillas del binario de `cf01_m25` (20261144–20261203), que incluye el ruido de su sorteo de
filas (cada modelo sortea sus CONTINUA con su semilla). Misma banda, mismos cuatro pliegues, K = 2.

- **Fila 0:** `cf01_m25` con sus 20 semillas del catálogo contra su pool. Esas semillas son el ensamble elegido por
  ser el mejor de nueve en R01: es la lectura del efecto de selección (se espera ≥ 0) y la comprobación del
  instrumento (fuera de ±2·σ_S, nada es adoptable).
- **Fila 0b:** `cf01_m25_s2`, la misma receta con las 20 semillas nuevas de los brazos (20261224–20261243): el control
  nulo de esas semillas. La lectura pareada de cada brazo es contra la fila 0b, nunca contra la fila 0.
- **Brazos declarados**, con esas 20 semillas nuevas: `cf01_m25_p05` (M25 y BAJA+1 a 0,5) y `cf01_m25_b305` (M25 y
  BAJA+3 a 0,5). `cf01_p03` y `cf01_i2` no se vuelven a medir (lectura de sensibilidad del § 36, posterior al
  resultado; § 39, punto 4).
- **Segundo paso, solo si los dos mejoran:** `cf01_m25_p05_b305`, contra el mismo pool; agrega si supera al mejor de
  los dos por más de 2·σ_S sin perder más de 2·σ_d en ningún pliegue.
- **Descriptivo:** `cf01` (20 semillas) contra el pool de M25.
- **Es la tercera lectura de 201908 y 201909 y la segunda de 201906 y 201907**, con brazos elegidos por haber pasado
  ahí: pasar esta sección no es una confirmación independiente de la Sección 2 (§ 39, limitaciones).

**Etapa 1 (5-dic, § 40; escrita antes de puntuar ningún brazo).** σ_S = 4,93 M; σ_d = 3,13, 2,60, 1,94 y 3,21 M;
R_d = 229,44, 289,60, 205,99 y 249,92 M. Un brazo mejora con S > 9,85 M (≈ +2,46 M por mes) sin caer más de 2·σ_d en
ningún pliegue; potencia del 80 % para +3,31 M por mes.

| Fila | Brazo | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | `cf01_m25` con sus 20 semillas (control y efecto de selección) | +0,67 M | −0,44 M | +3,59 M | +1,58 M | +5,41 M | dentro de ±2·σ_S: el instrumento pasa |
| 0b | `cf01_m25_s2` (la referencia con las semillas de los brazos) | +0,49 M | −2,45 M | +2,66 M | −0,20 M | +0,50 M | dentro de ±2·σ_S |
| 1 | `cf01_m25_p05` (M25 y BAJA+1 a 0,5) | −0,11 M | −3,65 M | +3,78 M | +0,53 M | +0,56 M | **no mejora** (pareado contra 0b: +0,07 M) |
| 2 | `cf01_m25_b305` (M25 y BAJA+3 a 0,5) | +0,84 M | −0,78 M | +4,85 M | +1,20 M | +6,11 M | **no mejora**: positivo sin alcanzar 9,85 M (pareado contra 0b: +5,62 M, los cuatro pliegues a favor); no demostrado |
| — | `cf01` (descriptivo) | −7,45 M | −8,69 M | −8,54 M | −11,60 M | −36,28 M | fuera de la regla |

**Etapa 2 (5-dic, § 40).** Ninguno de los dos pesos se suma a M25: el de BAJA+1 desaparece (+19,59 M contra `cf01`,
+0,56 M encima de M25) y el de BAJA+3 queda positivo pero dentro del ruido. El combinado no se fabricó (etapa 3: solo
si los dos mejoraban). **La referencia sigue siendo `cf01_m25` sola.** Respaldo: `resultados/r02_pliegues.json`.

**Decisión de adopción (6-dic, cambio `activar-cf01-m25`; decidida por Agustina al aplicarlo).** `cf01_m25` es el
catálogo predeterminado de la corrida (`catalogo.ACTIVO`) para las carpetas nuevas. No hizo falta fabricarlo: el
catálogo publicado es el que midieron R01 y R02. Antes de activarlo pasó el control de tiempo (202006 en 129,3 s de
900) y el ensayo 202001–202006 (seis meses en `ok`, 14 de 14 verificaciones), sin comparar ganancias de 2020 con las
de `cf01` (`docs/tiempos.md`). Cierra la tarea 8.2 de `remedicion-sobre-m25` y la 8.3 de
`regla-de-mejora-con-pliegues`: de los candidatos de R01 se adopta `cf01_m25`; `cf01_p05` y `cf01_b305` no (no suman
encima de él); `cf01_p03` y `cf01_i2`, no (§ 36). Lo que queda escrito sin medir:

- **El multiclase de `cf01_m25` no pasó por la regla de pliegues.** R01 y R02 midieron solo el binario (la
  recomendada). El multiclase es la alternativa: no decide la salida, y su corte (3,525 %) es más alto que el de
  `cf01` (2,575 %). Medirlo es otro cambio.
- **La ventaja se midió en 2019** y puede no repetirse en 2020–2021 (§ 39, limitaciones).
- **La clase no cambia sola.** La etiqueta `clase-cf01-v5`, `scripts/vm_clase.sh` y la carpeta `produccion` seguían
  con `cf01`; llevar `cf01_m25` a la clase pedía una carpeta nueva y otra etiqueta (tarea 4.3, del equipo).
  **Cerrada el 6-dic** (decidió Agustina; cambio `clase-con-cf01-m25`): etiqueta `clase-cf01-m25-v6` sobre `main`
  (la `v5` no puede correr `cf01_m25`: le faltan los árboles por modelo), `vm_clase.sh` con `cf01_m25` y `produccion`
  rehecho con él (`docs/OPERACION.md` § Versión de la clase).
- **`busqueda-de-hiperparametros` mide contra `cf01_m25`**: es la referencia con su pool de 60 y σ_S = 4,93 M (§ 40).
  Su propuesta todavía dice `cf01`; se actualiza al empezarla.
- **Encontrado al activar:** ningún catálogo de la fábrica había corrido un mes; sus manifiestos no dicen los árboles
  de cada modelo y la inferencia los pedía. Ahora salen de rondas × clases y `catalogo.validar` lo comprueba al
  preparar la carpeta (decisión 8 del cambio; `docs/fabrica.md`).

**S01 — respaldo sin historia** (`modelo-de-respaldo`; protocolo en `docs/PLAN_PRUEBAS.md` § 43, resultados en § 44;
7-dic). Contra `cf01_m25` con el protocolo de esta sección. El respaldo no cambia la salida (design, decisión 1): **sus
filas no son sumables**, ni la de meses sanos ni la de meses rotos. Entraba como tercera estrategia si salvaba en
`n20_d` o `n40_d`.

| Fila | Brazo | Meses | S (Δ 201906 / 201907 / 201908 / 201909) | ±2·σ_S | Veredicto | Adoptado | Sumable | Respaldo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S01-sanos | `cf01_m25_sh` (152 variables del mes) | sanos | −70,39 M (−24,07 / −14,96 / −10,81 / −20,55 M) | ±9,85 M | pierde; los cuatro pliegues vetan | no | no | `resultados/s01_sanos.json` |
| S01-sanos | `cf01_m25_shr` (142, sin las 10 rotas en 201901–201905) | sanos | −85,59 M (−28,92 / −13,60 / −21,27 / −21,79 M) | ±9,85 M | pierde; los cuatro pliegues vetan | no | no | `resultados/s01_sanos.json` |
| S01-rotos | `cf01_m25_sh` | 20 rotas en d (`n20_d`) · 40 (`n40_d`) | −58,56 M · −100,37 M | ±12,56 M · ±13,93 M | no salva en ninguno de los 8 escenarios | no | no | `resultados/s01_rotos.json` |
| S01-rotos | `cf01_m25_shr` | 20 rotas en d (`n20_d`) · 40 (`n40_d`) | −75,58 M · −130,83 M | ±12,56 M · ±13,93 M | no salva en ninguno de los 8 escenarios | no | no | `resultados/s01_rotos.json` |

**No entra ningún respaldo**: el catálogo sigue siendo `cf01_m25` y `cf01_m25_rs` no se registra. El campo `variables`
por estrategia y el bloque `respaldo` del reporte quedan en el código como opción (§ 44).

**H01 — rondas y búsqueda de hiperparámetros** (`busqueda-de-hiperparametros`; protocolo en `docs/PLAN_PRUEBAS.md`
§ 41, resultados en § 42; 7-dic). Contra `cf01_m25` con el protocolo de esta sección y una condición más: los
pliegues de 201906 y 201907 eligieron la configuración, así que también hace falta S_fuera = Δ_201908 + Δ_201909 >
2·σ_fuera = 8,02 M (σ_fuera = 4,01 M). Las 20 semillas de la fila 0b.

| Fila | Brazo | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S | S_fuera | Veredicto | Adoptado | Respaldo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | `cf01_m25_hr` (400 rondas, curva de la etapa 2) | +0,47 M | −1,66 M | +2,00 M | −1,90 M | −1,09 M | +0,10 M | **no mejora**: no cumple la 1 ni la 3 (pareado contra 0b: −1,59 M) | no | `resultados/h01_busqueda.json` |
| H2 | `cf01_m25_hb` (prueba 34 de Optuna: lr 0,0481, 114 hojas, `min_data_in_leaf` 1.202, `feature_fraction` 0,457; 300 rondas) | −0,84 M | +2,68 M | +0,24 M | +0,54 M | +2,63 M | +0,78 M | **no mejora**: no cumple la 1 ni la 3 (pareado contra 0b: +2,13 M) | no | `resultados/h01_busqueda.json` |

**No se adopta ninguna configuración**: `cf01_m25` conserva sus hiperparámetros y H01 no mueve la clase. Los +8,79 M
que la búsqueda veía en 201906 y 201907 (contra la receta de la etapa 2, con las mismas 5 semillas) son consistentes
con sesgo de selección: con las mismas 20 semillas, `cf01_m25_hb` − fila 0b da +3,81 M en esos pliegues y −1,68 M en
201908 y 201909 (§ 42).

## Sección 4 — dos modelos combinados por rangos (EP01; `docs/PLAN_PRUEBAS.md` § 45 y § 46; medida el 7-dic: ningún brazo mejora)

Cambio `estrategias-del-podio`. **Mismo protocolo, referencia y ruido que la Sección 3** (`cf01_m25`, su pool de 60,
σ_S = 4,93 M, umbral S > 9,85 M, vetos −6,26, −5,21, −3,88 y −6,42 M): sus diferencias se leen contra las mismas filas
0 y 0b. Un brazo es el promedio, con peso ½, del rango dentro del mes del binario de la fila 0b (`cf01_m25_s2`) y del
de un segundo modelo con las mismas 20 semillas y las mismas filas.

| Fila | Brazo | Δ 201906 | Δ 201907 | Δ 201908 | Δ 201909 | S | S40 (contra 40 semillas del pool) | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `rango_bm`: binario + multiclase P(BAJA+2) (`cf01_m25_s2mc`; E04) | −4,67 M | −10,25 M | +0,42 M | +1,81 M | −12,69 M | −14,73 M (descriptivo) | **no mejora**: 201907 veta; no adoptado, no sumable |
| 2 | `rango_bz`: binario + binario con montos en rango de cero fijo (`cf01_m25_z`; E03 como ensamble) | +4,13 M | −0,67 M | +3,81 M | −0,12 M | +7,15 M | +5,11 M | **no mejora**: positivo sin alcanzar 9,85 M (no demostrado); no adoptado, no sumable |
| — | `multiclase` −55,87 M, `cero_fijo` +1,10 M y `rango_de_semillas` −8,74 M (descriptivos, § 45 punto 3) | | | | | | | fuera de la regla |

Filas 0 (+5,41 M) y 0b (+0,50 M) dentro del ruido; controles cumplidos. La referencia sigue siendo `cf01_m25` sola. Respaldo: `resultados/ep01_podio.json`; lectura en `docs/PLAN_PRUEBAS.md` § 46.

## Sección 5 — cinco pliegues (TM01; `docs/PLAN_PRUEBAS.md` § 47 y § 48; medida el 7-dic: ningún brazo mejora)

Cambio `todos-los-meses`. **Otro protocolo que el de las Secciones 3 y 4**: se suma el pliegue de 201910 (train
201903–201908), así que S5 y σ_S5 no se comparan con S y σ_S de cuatro pliegues ni se suman con ellos. Misma
referencia (`cf01_m25` y su pool de 60), misma banda, K = 2. Un brazo mejora si S5 > 2·σ_S5 y ningún Δ_d < −2·σ_d en
los cinco pliegues; los de H01 piden además S_fuera3 = Δ_201908 + Δ_201909 + Δ_201910 > 2·σ_fuera3, y `rango_bz`,
S40_5 > 0 para recomendarlo. Como los cuatro Δ viejos ya se conocen, la condición 1 es un umbral sobre Δ_201910
(§ 47, punto 6). Es la quinta lectura (o más) de 201906–201909.

| Fila | Brazo | S con cuatro pliegues (Secciones 3 y 4) | Δ 201910 | S5 | ±2·σ_S5 | S_fuera3 | Veredicto | Adoptado | Sumable |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | `cf01_m25` (20 semillas del catálogo) | +5,41 M | −2,27 M | +3,13 M | ±11,03 M | — | dentro del ruido | — | — |
| 0b | `cf01_m25_s2` | +0,50 M | −2,17 M | −1,67 M | ±11,03 M | — | dentro del ruido | — | — |
| 1 | `cf01_m25_hr` (400 rondas) | −1,09 M | −2,93 M | −4,02 M | ±11,03 M | −2,83 M (> 9,30 M) | **no mejora** | no | no |
| 2 | `cf01_m25_hb` (prueba 34 de H01) | +2,63 M | −3,97 M | −1,34 M | ±11,03 M | −3,18 M (> 9,30 M) | **no mejora** | no | no |
| 3 | `cf01_m25_b305` (BAJA+3 a 0,5) | +6,11 M | +1,87 M | +7,98 M | ±11,03 M | — | **no mejora** (positivo sin alcanzar 11,03 M) | no | no |
| 4 | `rango_bz` (binario + cero fijo) | +7,15 M | −1,52 M | +5,64 M | ±11,03 M | — | **no mejora** | no | no |

σ_S5 = 5,52 M, σ_201910 = 2,74 M; ningún pliegue veta; controles cumplidos. **La receta de `cf01_m25_t10` y del
reentrenamiento es la de `cf01_m25`.** Respaldo: `resultados/tm01_etapa1.json` y `tm01_pliegues.json`.

| Medición | Qué | Resultado | Veredicto |
| --- | --- | --- | --- |
| RE01 (regla propia, § 47) | ensamble rodante: los 6 modelos del mes con los de las dos corridas anteriores, contra los 6 del mes | S3 = +1,26 M con σ_S3 = 7,00 M (+4,65, +0,19 y −3,58 M en 201908–201910) | **no entra**: la opción `rodante` queda apagada |
| W01 (descriptiva) | 2, 4 y 6 meses de train validados en 201910 (`cf01_m25_s2`) | 275,46 / 273,27 / **277,42 M** | sin riesgo: la ventana larga no pierde |

**No sumables, y fuera de la regla:** el catálogo estático `cf01_m25_t10` (201903–201910; no se puede medir en 2019)
y el reentrenamiento como recomendación (`cf01_m25_t10_rj`; decisión a priori, con tiempo, equivalencias y ensayo
descriptivo, TR01). W01 (largo de la ventana en 201910) es descriptiva.

## Sección 6 — a igual tiempo (MB01; `docs/PLAN_PRUEBAS.md` § 49 y § 50; medida el 8-dic: no se adopta)

Cambio `modelos-mas-baratos`. **Otra regla que la de las Secciones 2 a 5**: una regla de **no pierde** a igual tiempo,
escrita antes de medir (§ 49, punto 11), porque la de mejora tendría ≈ 7–8 % de potencia para el efecto esperado
(paso 12). Se compara el ensamble de N′ semillas de la receta nueva con el de 8 de M25, el que produce hoy la salida,
en los cinco pliegues, con 1.000 sorteos de pools de 60; σ_d del nulo 8 contra 8 de M25. Se adopta solo si S̄5 ≥ 0,
ningún Δ̄_d < −2·σ_d y el control del corte (C1 y C2) pasa. No es sumable con las otras secciones.

| Fila | Brazo | N | S̄5 | ±2·σ_S5 | ¿veta algún pliegue? | C1 (transferencia) | C2 (arrepentimiento en 2,325 %) | Veredicto | Adoptado | Sumable |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `cf01_m25_c10` (CONTINUA al 10 %, peso 10) contra M25 con 8 | 18 contra 8 | +17,13 M | ±16,40 M | no | pasa (7,63 % ≤ 8,04 %) | **falla** (3,89 % > 3,50 %) | **no se adopta** | no | no |

N′ = 18 sale del reloj (t₁₇′ 29,4 s contra 61,3 s de M25 en la misma sesión). Controles cumplidos. A igual tiempo rinde
más en la banda de 2,0 a 3,5 % en los cinco pliegues, pero en el corte heredado de 2,325 % queda más lejos de su
máximo que M25, también sin los dos pliegues con que se eligió ese corte (4,59 % contra 3,57 %); adoptarla pediría un
corte propio (otro cambio, con su protocolo). Respaldo:
`resultados/mb01_tiempo_m25.json`, `mb01_tiempo_c10.json`, `mb01_nulo.json` y `mb01_baratos.json`.

## Orden planeado

Decisión del 28-nov (antes estaba en «Workflow follow-up» de `esqueleto-del-pipeline/tasks.md`, que ahora apunta acá):

0. ~~`esqueleto-del-pipeline`: terminar y archivar.~~ Archivado el 2-dic (y `agregados-por-lote`, que dependía de él).
1. `muestreo-de-continua`: archivado el 2-dic (requisitos en `openspec/specs/fabrica-de-modelos`). Con él, o en el paso 2, la medición de rondas de `busqueda-de-hiperparametros`, que no
   reentrena (`num_iteration=k` sobre los modelos existentes).
   **Resultado (2-dic, `PLAN_PRUEBAS.md` § 26):** f = 0,25 cumple la regla (no pierde, 2,92× más rápido) pero el
   control de fidelidad no fue fiel (E02 cambia de signo en 201909). Por eso los brazos de los experimentos siguientes
   (pasos 2 a 10) se entrenan con el train completo, f = 1; f = 0,25 sirve, si el equipo lo adopta (tarea 5.3), solo
   para fabricar el catálogo final más rápido. El segundo control (C02, tarea 5.4) tampoco decidió: la comparación no
   tiene efecto claro ni con el train completo. La entrada a la versión de la clase quedó postergada (5.3).
2. `peso-de-baja1` y `limpieza-de-datos-rotos`: los experimentos pueden correr a la vez; se adopta uno y el otro se
   vuelve a medir encima antes de adoptarlo («en orden, no en paralelo»). Si mejoran los dos, se adopta primero
   `peso-de-baja1` (fijado en su design antes de correr).
   **Resultado de P01 (2-dic, `PLAN_PRUEBAS.md` § 28):** ningún peso de BAJA+1 mejora (0,5 y 0,3 ganan en 201908 y
   pierden en 201909, sin mayoría de semillas a favor): queda peso 1 y `cf01` sigue de referencia. La limpieza no
   necesita volver a medirse sobre P01.
   **Resultado de L01 (3-dic, `PLAN_PRUEBAS.md` § 30):** los dos patrones existen en 2019, pero ninguno mejora (cierre
   de trimestre +1,04 / −5,67 M; cambio de definición +2,45 / −2,01 M; ninguno con mayoría de semillas a favor):
   `cf01` sigue sin `limpieza`. Como tampoco P01 mejoró (§ 28), no hay nueva medición en orden.
3. `imputacion-de-faltantes` (agregado el 2-dic), sobre la limpieza que haya quedado (L01: ninguna, § 30; se mide sobre `cf01`): va en la misma capa (antes de
   lags y deltas), así que se mide encima de `limpieza-de-datos-rotos` y no a la vez.
   **Resultado de I01 (3-dic, `PLAN_PRUEBAS.md` § 32):** ningún relleno mejora (último valor +4,79 / −5,31 M; con
   mediana +3,49 / −5,69 M y la transferencia sobre el tope; ninguno con 15 de 20 semillas a favor en los dos meses):
   `cf01` sigue sin `relleno` e I3 (Ridge) no se corre. No hay nada que volver a medir en orden.
4. `peso-de-baja3`, sobre el peso de BAJA+1 que haya quedado (P01: queda 1, § 28).
   **Resultado de P03 (3-dic, `PLAN_PRUEBAS.md` § 34):** ningún peso de BAJA+3 mejora (0,25: +2,58 / −2,20 M; 0,5:
   +4,01 / −1,65 M; en 201909, 12 y 13 de 20 semillas a favor): `cf01` sigue sin BAJA+3. Es el que más cerca quedó
   (media pareada y AUC de BAJA+2 a favor en los dos meses); la combinación con el peso de BAJA+1 buscada por Optuna
   (modelo F) queda para el paso 6.
   **Cambio de regla (3-dic, `PLAN_PRUEBAS.md` § 35, cambio `regla-de-mejora-con-pliegues`):** los pasos 1 a 4 se
   juzgaron con una regla que no distingue efectos de este tamaño. Antes de seguir se mide la referencia con el
   protocolo de la Sección 2 y se vuelven a puntuar ahí los nueve brazos de los pasos 1 a 4. **Los experimentos de los
   pasos 5 a 10 usan la regla del § 35** y anotan su fila en la Sección 2.
   **Resultado de R01 (4-dic, `PLAN_PRUEBAS.md` § 36):** la fila 0 quedó dentro del ruido (S = +0,07 M contra
   ± 11,45 M) y, de los nueve brazos, cinco cumplen la regla: `cf01_m25` (+41,75 M), `cf01_b305` (+20,99 M),
   `cf01_p05` (+19,59 M), `cf01_p03` (+14,39 M) y `cf01_i2` (+12,07 M). Los tres primeros pasan además con las seis
   bandas de la sensibilidad (posterior al resultado); `cf01_p03` depende de la banda y `cf01_i2` es frágil.
   **Pendiente del equipo (tarea 8.3):** qué se adopta. Recomendación escrita en el § 36: candidatos `cf01_m25`,
   `cf01_p05` y `cf01_b305`; antes de adoptar más de uno, un brazo combinado medido contra `cf01` con la misma regla
   y declarado antes de fabricarlo (los tres se midieron de a uno y sus ganancias pueden no sumarse); y, aparte, una
   medición declarada del corte. Hasta esa decisión `cf01` sigue de referencia.
   **Decidido el 6-dic (`activar-cf01-m25`):** se adopta `cf01_m25`, catálogo predeterminado desde ese día; `cf01_p05`
   y `cf01_b305` no suman encima de él (R02). Sección 3, «Decisión de adopción».
5. `variables-de-tendencia-y-evento`.
   **Resultado de V01 (4-dic, `PLAN_PRUEBAS.md` § 38):** ningún bloque mejora (tendencia S = +0,58 M, razones
   −1,62 M con 201908 vetando, evento −1,17 M; umbral 11,45 M). `cf01` sigue de referencia, con su pool
   y su σ; no hay nada que volver a medir en orden. Los bloques quedan en el código como opción del catálogo.
6. `busqueda-de-hiperparametros`: la búsqueda con Optuna, **con `cf01_m25` de referencia** (Sección 3).
   **Resultado de H01 (7-dic, `PLAN_PRUEBAS.md` § 42): no se adopta ninguna configuración.** Más rondas
   (`cf01_m25_hr`, 400: S = −1,09 M, S_fuera = +0,10 M) y la mejor prueba de Optuna (`cf01_m25_hb`: S = +2,63 M,
   S_fuera = +0,78 M) no cumplen ni la condición 1 (9,85 M) ni la 3 (8,02 M); lo que la búsqueda ganaba en sus
   pliegues es consistente con sesgo de selección. `cf01_m25` sigue de referencia con sus hiperparámetros.
7. `modelo-de-respaldo`, junto con el cambio para que el catálogo y la corrida admitan N estrategias.
   **Protocolo S01 (6-dic, `PLAN_PRUEBAS.md` § 43):** el respaldo se puntúa y se muestra, sin cambiar la salida
   (design, decisión 1); dos brazos sin historia contra `cf01_m25` en meses sanos y con variables rotas inyectadas.
   **Resultado de S01 (7-dic, `PLAN_PRUEBAS.md` § 44): no entra ningún respaldo.** Sin historia se pierde −70,39 M en
   meses sanos (−85,59 M sin las rotas); con 20 variables rotas en el mes el respaldo y la recomendada tratada caen
   parecido (el respaldo ≈ 10–12 M menos: −72,04 y −73,86 M contra −83,87 M) y con 40 el respaldo cae más (−153,64 y
   −168,89 M contra −123,66 M); el arrastre a M+1 ya lo tapa el tratamiento. `cf01_m25` sigue de referencia.
8. `estrategias-del-podio`. Ahí se elige entre los rangos de cero fijo y `correccion-por-inflacion` (las dos salen de
   E03).
   **Elegido (6-dic, § 45):** dos brazos, el binario de `cf01_m25` combinado por rangos con el multiclase (E04) y con
   un binario de montos en rango de cero fijo (E03 como ensamble). El rango de cero fijo se mide acá; IPC y la mediana
   del mes se descartan con la evidencia de `correccion-por-inflacion` (`design.md` del cambio, decisión 5).
   **Resultado de EP01 (7-dic, § 46):** ningún brazo mejora. `rango_bm` pierde (S = −12,69 M, 201907 veta); `rango_bz`
   queda positivo sin alcanzar la regla (S = +7,15 M contra 9,85 M; no demostrado). `cf01_m25` sigue de referencia.
9. `reajuste-mensual`.
10. `correccion-por-inflacion`, o se descarta citando la evidencia en contra de su propuesta.
   **Decidido en el paso 8:** se archiva sin implementar después de EP01, con su resultado como cierre.
   **Cerrado (7-dic):** el rango de cero fijo no mejora en 2019 ni reemplazando los montos (+1,10 M) ni como ensamble
   (+7,15 M, no demostrado), y IPC y mediana se descartan con la evidencia de su propuesta: se archiva sin
   implementar.
11. `todos-los-meses` (agregado el 7-dic por decisión de Agustina: usar todos los datos posibles; `docs/CONSIGNA.md`).
   201910 deja de estar reservado y es el quinto pliegue; se vuelven a juzgar con cinco pliegues `cf01_m25_hr`,
   `cf01_m25_hb`, `cf01_m25_b305` y `rango_bz` (TM01, `PLAN_PRUEBAS.md` § 47; Sección 5 de arriba); el catálogo
   estático entrena con 201903–201910 (`cf01_m25_t10`, con la receta de `cf01_m25` o la del brazo que pase) y la
   corrida reentrena con 201903…M−2 como recomendación, con el estático de sustituta (`cf01_m25_t10_rj`). Va con
   `graficos-de-calidad` en la misma versión de la clase (`clase-cf01-m25-v7`): `produccion` se rehace una sola vez.
   **Resultado (7-dic, `PLAN_PRUEBAS.md` § 48):** con cinco pliegues ningún brazo mejora (Sección 5) y RE01 no entra;
   la receta es la de `cf01_m25`. `cf01_m25_t10` se fabricó con 201903–201910; el reentrenamiento reproduce sus modelos
   y los de los pliegues (sha256 iguales); el tiempo fijó **N = 8**; el mes más largo del ensayo (202006) tarda 591,7 s de 900 (después, 596,0 s en `produccion` con la `v7`) y el
   ensayo 202001–202006 completó los seis meses con la salida del reentrenamiento. **Adoptado:**
   `catalogo.ACTIVO = "cf01_m25_t10_rj"` (tarea 9.1).
   **Decisión de adopción, con lo que queda sin medir:** (1) el catálogo estático no tiene validación propia en 2019
   (no queda ningún mes con clase después de su train); lo respaldan la decisión del 7-dic, la receta medida con
   pliegues y W01. (2) El reentrenamiento tampoco: es una decisión a priori, y paga **el costo de usar menos semillas**:
   en RE01, el efecto de la cantidad de semillas solo, R_d (ensambles de 20 del pool) − R_d de fresca(6), es +1,67,
   +2,55 y +1,98 M en 201908–201910, ≈ 2 M por mes (la columna «contra el estático de 20» de RE01 usa las 20 semillas
   particulares de la fila 0, que se desvían de R_d); con las 8 de la corrida, +0,97, +1,83 y +1,25 M, ≈ 1,4 M por mes
   (RE01 con N = 8, descriptivo, § 48). (3) El tiempo de
   202007–202009 es una extrapolación (≈ 689 s para 202009, con 17 meses); si un mes no entra, sale la sustituta y el
   reporte lo dice. El ensayo (reentrenamiento 669,0 M, sustituta 643,7 M y `cf01_m25` 625,0 M en 202001–202004) es
   descriptivo y no decidió nada.
12. **Decisiones de la exploración del 7-dic-2026** (después de la `v7`; cambio `cierres-de-la-v7`, design,
   decisión 7). Nada de esto se midió: es el orden y los descartes, con su porqué.
   - **Siguiente: `modelos-mas-baratos`.** La receta de `cf01_m25` con CONTINUA al 10 % (f = 0,10, peso 10; todo lo
     demás igual), en el estático y en el reentrenamiento, con N fijado por el tiempo con la fórmula de TR01 (§ 47).
     *Por qué:* lo que el § 48 muestra que paga el reentrenamiento es **la cantidad de semillas**: con las 8 de la
     corrida, ≈ 1,4 M por mes por debajo de los ensambles de 20 (RE01 con N = 8). Una semilla con f = 0,10 tarda ≈ 0,60
     de una con f = 0,25 (M01, § 26: 38,1 s contra 63,9 s por semilla; el binario solo, 9,7 s contra 16,1 s, en
     `resultados/m01_exploratorio_f010.json`). Con los números de TR01 (a) y t₁₇ ≈ 0,6025 × 60,1 ≈ 36,2 s
     (binario: 9,7/16,1), N = ⌊(0,90·(700,2 − 29,9) − 69,6) / 36,2⌋ = **14** en lugar de 8 (f₁₇ se deja igual: el
     `Dataset` completo se arma igual y el subconjunto entra en el tiempo por semilla). **Techo esperado: ≈ +0,9 a +1,0 M por mes**, no medido:
     interpolando los dos costos de RE01 (fresca(6) ≈ 2 M y fresca(8) ≈ 1,4 M por mes por debajo de los ensambles de
     20) con un costo proporcional a 1/N − 1/20, pasar de 8 a 14 semillas recupera 0,95–0,96 M por mes; con 1/√N,
     0,90–0,97 M. Es un techo porque supone que un modelo con f = 0,10 vale lo mismo que uno con f = 0,25, y eso no está
     demostrado: en M01 f = 0,10 fue exploratorio y no habría cumplido por la transferencia del corte del binario
     (0,0485 contra el tope de 0,0286).
   - **Su regla, «no pierde», escrita antes de medir.** Un efecto de ≈ 0,9–1 M por mes en cinco pliegues da S5 ≈ 4,5–5 M
     contra el umbral de 11,03 M (σ_S5 = 5,52 M): con la potencia del § 47, punto 7,
     Φ((5·δ − 2·σ_S5) / (σ_S5·√(2/3))), la regla de mejora lo vería **≈ 7–8 %** de las veces (7,3 % con 0,90 M y
     8,3 % con 0,96 M por mes). Medido con esa regla, saldría «no mejora» casi seguro aunque el efecto exista. Por eso,
     como M01 (§ 25: «acá no se busca ganar: se busca **no perder** y ahorrar tiempo»), su protocolo escribe una regla
     de no pierde justificada por el tiempo (margen, meses y control del corte, fijados ahí) y **se commitea antes de
     cualquier código o VM**.
     **Protocolo (MB01):** `docs/PLAN_PRUEBAS.md` § 49; el resultado, en el § 50 y en una Sección 6 de este registro.
   - **Resultado (8-dic, `PLAN_PRUEBAS.md` § 50): no se adopta.** N′ = 18 (no 14: una semilla con f = 0,10 tarda
     0,48 de una de M25). S̄5 = +17,13 M con los cinco Δ̄_d positivos, pero falla el control del corte C2: en 2,325 %
     el arrepentimiento medio es 3,89 % contra 2,64 % de M25 (tope 3,50 %). Sección 6. El catálogo activo sigue siendo
     `cf01_m25_t10_rj` y la etiqueta, `clase-cf01-m25-v7`. `cf01_m25_b305`, si se mide, va encima de `cf01_m25`.
   - **`cf01_m25_b305`, postergado.** Con cinco pliegues no mejora (S5 = +7,98 M contra 11,03 M), aunque la lectura
     pareada contra la fila 0b da +9,65 M, positiva en los cinco pliegues (§ 48, descriptiva). Si se mide, va **encima
     de la receta que deje `modelos-mas-baratos`** (`cf01_m25`, que no cambió) y con su propio protocolo («en orden, no en paralelo»: los dos cambian la receta).
   - **Descartados: el especialista con segunda etapa (1.º de la Primera, Valdez) y los modelos por profundidad de
     historia (2.º, Franco)** (`docs/antecedentes/competencia-1/podio.md`). (1) Medirlos pide **validación anidada en el
     tiempo**: la segunda etapa de Valdez entrena con las probabilidades de un modelo de meses anteriores, y Franco
     elige los pesos de su ensamble en una grilla sobre un mes; cada pliegue necesitaría su propio pliegue interior.
     (2) El especialista **elige sus variables con canaritos durante la corrida**: medirlo exige repetir esa selección
     dentro de cada pliegue, o la validación queda contaminada. (3) **El reentrenamiento no entrena `variables`
     propias**: usa las guardadas de cada mes y no corre si no son las que esperan los modelos del catálogo
     (`pipeline_competencia02/reajuste.py`); un especialista que elige variables cada mes no entra en él. (4) Lo que los
     dos agregan ya se midió acá en contra: **sin historia se pierde −70,39 M** en meses sanos (S01, § 44,
     `cf01_m25_sh`), así que el modelo «actual» de Franco no aporta solo, y combinar dos modelos por rangos **no ganó**
     (EP01, § 46: `rango_bm` −12,69 M; `rango_bz` +7,15 M sin alcanzar 9,85 M, y +5,64 M con cinco pliegues). (5) Es
     **código difícil de explicar a mano en el examen**: tres modelos por semilla, una selección y una segunda etapa.

El catálogo de la clase quedó congelado el 28-nov (`cf01`): lo que se adopte ahora obliga a repetir cortes, tiempo y
ensayo, y a volver a congelar. Las propuestas no declaran su propio orden: apuntan acá.
