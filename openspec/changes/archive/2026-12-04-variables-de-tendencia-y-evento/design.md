# Design

## Context

La motivación está en `proposal.md`. Lo que condiciona el cómo:

- **La definición única.** `pipeline_competencia02/features.py` arma, para un mes, las 152 variables originales más
  `lag1`, `delta1`, `lag2` y `delta2` de cada una (760), con `crear_prev` (mes de la 1ª y 2ª observación previa, **por
  fila**) y `sql_mes`. Antes se aplican, en este orden, `sql_tratada` (rotas), `sql_limpieza` y `sql_rellena`. La usan
  `etapas/features.py` (corrida), `entrenamiento/fabrica.py` (`vista_features`) y `experimentos/cf01_cortes.datos`
  (evaluación). La lista de nombres es `nombres(cols)` y está escrita en `catalogo/predictores.json`.
- **La historia que guarda la corrida.** Un Parquet por mes desde 201901, con el valor crudo; la etapa `features` lee
  toda la historia más el mes nuevo (`crudo_mes`). Hay historia de sobra para una ventana de 4 meses en cualquier mes
  de 2020 en adelante. En el entrenamiento no: **201903 solo tiene 201901–201903** (3 meses), y recién desde 201904 la
  ventana de 4 está completa.
- **El tiempo.** El mes tarda 110–137 s de 900 s (`docs/tiempos.md`); `features` son 13–17 s y la inferencia, 75 s.
- **La regla.** `docs/PLAN_PRUEBAS.md` § 35 (rama `agustina/regla-de-mejora-con-pliegues`): pliegues con train
  201903…d−2 y validación d ∈ {201906, 201907, 201908, 201909}; métrica = ganancia promedio en la banda 2,0–3,5 % del
  ensamble de 20 semillas (20261124–20261143); ruido nulo y referencia R_d con un pool disjunto de 60 semillas; un
  brazo mejora si S = ΣΔ_d > 2σ_S y todo Δ_d ≥ −2σ_d. σ_d, σ_S y R_d salen de la etapa 1 de R01
  (`resultados/r01_pliegues.json`, § 36): **pendientes al escribir esto**.
- **Costo de un brazo.** El binario en los cuatro pliegues con 20 semillas: ≈ 55 min en una `n2-highmem-8` con 760
  columnas (24, 35, 47 y 59 s por semilla). Cada brazo de más sube la probabilidad de un falso «mejora» en ≈ 0,72 %.

## Goals / Non-Goals

**Goals:**
- Tres bloques de variables con fórmulas que se explican a mano, declarados por el catálogo y calculados por una sola
  función para la fábrica, la evaluación y la corrida.
- Sin fuga: las variables del mes t usan solo meses ≤ t, y dan lo mismo con o sin meses posteriores en la historia.
- Medir los tres brazos con la regla de pliegues, con el protocolo commiteado antes de fabricar.
- Que la corrida mensual siga dentro de los 900 s, con la medición escrita.

**Non-Goals:**
- Promedio, mínimo y máximo de ventana (autoresearch: −4,75 M); lags y deltas de orden 3 o más (−1,19 a −2,93 M;
  Features Históricos: no mejoraron); lag 2 selectivo; aguinaldo (ruido en la 1).
- Pasar a calendario los lags existentes (E05): cambia 13 a 24 clientes por mes y obliga a otro brazo.
- Canaritos o poda de variables: el tiempo no lo pide (sobra más del 80 % del límite) y en autoresearch sacar variables
  empeoró.
- Elegir variables por importancia o ajustar las listas después de ver un resultado.
- Hiperparámetros (`busqueda-de-hiperparametros`) y la entrada del brazo adoptado a la versión de la clase (cortes,
  ensayo y congelado: otro cambio, como dice el § 35).

## Decisions

### 1. Tres brazos independientes, no una escalera

| Brazo | Bloque | Columnas | Por qué entra |
| --- | --- | --- | --- |
| `cf01_vt` | tendencia | 760 + 152 = 912 | única técnica que pasó Bonferroni en la 1; +2,2 / +4,6 M en Features Históricos |
| `cf01_vr` | razones del mes | 760 + 14·5 = 830 | +3,22 M en autoresearch; una ficha del podio de la 1 lleva 21 sumas y cocientes del mes |
| `cf01_ve` | evento | 760 + 17 = 777 | señales de evento: 6 de 27 vivos contra 1 de 39 (p = 0,02, exploratorio); el más débil |

Cada brazo es `cf01` con **un** bloque más y todo lo demás igual (hiperparámetros, 300 rondas, semillas, tratamiento
`ultimo_valor`, train completo, f = 1). Los tres se comparan contra la misma referencia R_d.

**Por qué independientes.** (a) La referencia y el σ de la etapa 1 son los de `cf01`: un brazo acumulado (tendencia +
razones) mediría la suma de dos efectos y no se sabría cuál sirve. (b) En autoresearch, combinar dos bloques que solos
daban poco dio −9,05 M: la escalera puede esconder un bloque malo detrás de uno bueno. (c) Es la regla del registro:
«en orden, no en paralelo».

**Si pasa más de uno:** se adopta el de mayor S. Cada uno de los otros se vuelve a medir **encima**: el catálogo con los
dos bloques, como un brazo, contra la referencia nueva (el catálogo adoptado con su pool de 60 semillas en los cuatro
pliegues, que da otro σ y otro R_d). No se adopta una combinación que no se midió.

**Familia.** 3 brazos. Sin efecto y solo con ruido de semillas, un brazo cumple la condición 1 el 0,72 % de las veces
(Φ(−2/√(2/3))); los tres, a lo sumo 2,2 % (cota de la unión; vale aunque compartan semillas). Con los 2 brazos de
`busqueda-de-hiperparametros`, a lo sumo 3,6 %. No se agrega un cuarto brazo después de ver resultados.

Alternativa descartada: un solo brazo con los tres bloques. Baja el error de la familia a 0,72 %, pero si no pasa no
dice si algún bloque servía, y si pasa obliga a cargar 239 columnas sin saber cuáles importan.

### 2. Ventana de 4 meses de calendario

Las variables nuevas miran los meses t−3, t−2, t−1 y t **por calendario**: x_k es el valor de la variable en el mes
t−k (k = 0…3), y es faltante si el cliente no estuvo ese mes o el valor es NULL. No «las últimas 4 filas»: una
pendiente necesita la distancia real entre los puntos.

- **Por qué 4 y no 3:** con tres puntos equiespaciados la pendiente de mínimos cuadrados es (x₀ − x₂)/2, o sea
  `delta2 / 2`: un árbol no gana nada. 4 es la ventana más corta que agrega información (el mes t−3).
- **Por qué 4 y no 6:** el train empieza en 201903 con 3 meses de historia. Con 6 meses, 201903–201905 tendrían la
  ventana truncada y el modelo aprendería con variables que en producción siempre están completas. Con 4, solo 201903
  queda con 3 puntos. Además, la evidencia a favor es de 4 meses.
- **Cambio de año:** los meses de la ventana se calculan en Python con aritmética de meses (`mes_mas(t, −k)`: de
  202001 se va a 201912), no restando a `foto_mes`, que salta 89 entre diciembre y enero. Con 2019 solo, ese error no
  se vería en el entrenamiento y aparecería en 202001–202003.
- Los lags y deltas existentes no cambian: siguen por fila (Non-Goals).

### 3. Bloque tendencia: pendiente con la fórmula de mínimos cuadrados, en orden fijo

Para cada una de las 152 variables originales, `<v>_tend4` = pendiente de la recta de mínimos cuadrados de x contra la
posición p = −k (p = 0 es el mes t), usando solo los puntos no faltantes:

    n = cantidad de puntos,  Σp, Σx, Σpx, Σpp sobre esos puntos
    pendiente = (n·Σpx − Σp·Σx) / (n·Σpp − Σp²)          faltante si n < 3

Con los cuatro puntos da (3·x₀ + x₁ − x₂ − 3·x₃) / 10; con 201903 (sin x₃) da (x₀ − x₂)/2. Unidad: cambio por mes.

- **Por qué la fórmula escrita y no `regr_slope`:** las sumas se escriben como una expresión SQL con los términos en
  orden fijo (k = 0, 1, 2, 3), así que el resultado no depende de en qué orden agrega el motor ni de los hilos: es lo
  que pide «Resultados reproducibles» (mismo sha256 en dos entornos). Por eso no hace falta redondear (el backlog de
  la 1 redondeaba `regr_slope`). Y se puede calcular a mano en el examen.
- **Por qué n ≥ 3:** con dos puntos la pendiente es un delta, que ya existe.
- **Por qué las 152 y no una lista:** elegir una lista mirando importancia o ganancia sería elegir con los meses de
  validación. Las columnas que no son montos ni conteos (fechas, estados) entran igual: el modelo las ignora si no
  sirven.
- **SQL:** `sql_ventana(src, cols, mes)` une `src` del mes t con `src` de t−1, t−2 y t−3 por `numero_de_cliente`
  (LEFT JOIN por mes exacto) y deja x₀…x₃ de cada columna; las expresiones de cada bloque se arman sobre eso.

### 4. Bloque razones del mes: columnas nuevas del mes, con sus lags

14 columnas calculadas con el mes t solamente, que se agregan a la fuente **después** del relleno y **antes** de lags
y deltas, y pasan por `sql_mes` como una columna más (cada una recibe `lag1`, `delta1`, `lag2` y `delta2`: 70).

| Columna | Definición |
| --- | --- |
| `tc_msaldototal`, `tc_mconsumototal`, `tc_mlimitecompra`, `tc_mpagado`, `tc_mpagominimo`, `tc_cconsumos` | Visa_x + Master_x |
| `tc_saldo_sobre_limite` | `tc_msaldototal` / `tc_mlimitecompra` |
| `tc_consumo_sobre_limite` | `tc_mconsumototal` / `tc_mlimitecompra` |
| `tc_pagado_sobre_saldo` | `tc_mpagado` / `tc_msaldototal` |
| `tc_pagado_sobre_minimo` | `tc_mpagado` / `tc_mpagominimo` |
| `m_ahorro_total` | `mcaja_ahorro` + `mcaja_ahorro_adicional` + `mcaja_ahorro_dolares` |
| `m_inversiones_total` | `mplazo_fijo_pesos` + `mplazo_fijo_dolares` + `minversion1_pesos` + `minversion1_dolares` + `minversion2` |
| `m_prestamos_total` | `mprestamos_personales` + `mprestamos_prendarios` + `mprestamos_hipotecarios` |
| `c_seguros_total` | `cseguro_vida` + `cseguro_auto` + `cseguro_vivienda` + `cseguro_accidentes_personales` |

- **Sumas:** un sumando faltante cuenta como 0; si faltan todos, la suma es faltante (un cliente sin Master no pierde
  su Visa).
- **Cocientes:** faltante si el denominador es faltante o ≤ 0 (no hay división por cero ni infinitos).
- La lista se copia tal cual al protocolo V01 y no se toca después de fabricar.
- Las tendencias y los eventos **no** se calculan sobre estas columnas: cada brazo lleva un solo bloque.

### 5. Bloque evento: dos medidas sobre 8 variables de actividad

Variables: `mpayroll`, `cpayroll_trx`, `ctrx_quarter`, `ctarjeta_visa_transacciones`,
`ctarjeta_master_transacciones`, `ctarjeta_debito_transacciones`, `chomebanking_transacciones` y
`mtransferencias_recibidas`. Para cada una, sobre la ventana de 4 meses:

- `<v>_ceros4`: cuántos de los meses presentes de la ventana tienen la variable en 0 (0 a 4; un valor faltante no
  cuenta como cero).
- `<v>_desde4`: meses desde el último mes con valor > 0: 0 si es el mes t, 1 a 3 si fue antes, **4 si no hubo ninguno
  en la ventana**.

Y una del cliente: `meses_presentes4` (1 a 4): en cuántos meses de la ventana estuvo.

- **Por qué acotado a la ventana:** un «meses desde» sin tope valdría a lo sumo 2 a 6 en el train de 2019 y hasta 20 en
  2020: el modelo vería en producción valores que nunca vio. Con tope 4 los valores posibles son los mismos siempre.
- **Por qué tan chico:** «perdió el sueldo» o «cayó a cero» ya se arman con el valor del mes y `lag1`; lo nuevo de este
  bloque es lo que pasó en t−3 y el conteo. Features Históricos no vio mejora con rachas en cero: se espera poco.

### 6. El catálogo declara los bloques; los nombres salen de una función

- Campo nuevo en la raíz del catálogo: `"variables": {"bloques": ["tendencia"]}` (lista en el orden fijo
  `BLOQUES = ("razones", "tendencia", "evento")`; ausente o vacía = las 760 de hoy).
- `features.nombres(cols, bloques)` devuelve la lista ordenada: las originales, las razones (si están), los lags y
  deltas de todas ellas, y al final las de tendencia y evento. `features.sql_mes(src, cols, mes, bloques)` devuelve
  las columnas en ese orden. Sin bloques, las dos dan exactamente lo de hoy (`cf01` no cambia: mismo sha256 de nombres
  y de modelos).
- El catálogo de cada brazo guarda `features.n` y `features.sha256_nombres` de su lista; `catalogo/predictores.json`
  sigue siendo la de 760. `catalogo.derivar` arma `cf01_vt`, `cf01_vr` y `cf01_ve` desde `cf01`.
- La fábrica, `cf01_cortes.datos`, `r01_pliegues.puntajes` y la etapa `features` toman los bloques del catálogo (o del
  manifiesto) y la lista de `nombres`; hoy leen la lista global de 760. Los bloques piden la historia cruda (como la
  limpieza): con las features versionadas sin tratar, error.
- El requisito «Variables que no coinciden con el catálogo» ya corta la corrida si los nombres, el orden o los tipos
  difieren.

### 7. Sin fuga y con los tratamientos antes

- Las expresiones solo unen meses ≤ t. La fábrica ya corta la historia en el último mes de train y la evaluación en el
  mes validado (§ 35, punto 2). Prueba: calcular un mes con y sin meses posteriores en la historia y exigir igualdad,
  con cada bloque.
- La ventana se arma sobre `src` (tratada, limpia y rellenada), no sobre el crudo: una variable rota en M llega con su
  valor tratado a las ventanas de M, M+1, M+2 y M+3. Con `ultimo_valor` el valor arrastrado achata la pendiente; con
  `faltante`, el punto no entra (queda n = 3). No hay un tratamiento aparte para las ventanas.
- Nada se aprende del train (no hay medianas ni listas elegidas con datos): los bloques no necesitan
  `adaptar_a_meses`.
- **Lo que no se puede cerrar:** los bloques se eligieron leyendo evidencia que miró 201908 (autoresearch) y 201909 y
  201910 (Features Históricos). Queda escrito en el protocolo.

### 8. Protocolo V01, escrito antes de fabricar

Sección nueva de `docs/PLAN_PRUEBAS.md` («V01 — variables de tendencia, razones y evento»), commiteada antes del primer
commit que fabrique un brazo y **después** del § 36 (σ y referencia). Contiene:

1. Los tres brazos, sus listas y fórmulas (decisiones 3 a 5) y qué es idéntico a `cf01`.
2. La regla del § 35 sin cambios, con σ_d, σ_S y R_d copiados de `resultados/r01_pliegues.json`.
3. **Efecto detectable**, calculado con `evaluacion.pliegues.potencia(efecto, σ_S)`: la potencia para +5 M y +10 M por
   mes, y el efecto con 50 % y 80 % de potencia, que son **0,50·σ_S** y **0,67·σ_S** por mes (de
   Φ((4δ − 2σ_S)/(σ_S·√(2/3)))). En pesos: pendiente del § 36.
4. La familia: 3 brazos, ≤ 2,2 %; con los de `busqueda-de-hiperparametros`, ≤ 3,6 %.
5. Qué se espera: que pase, a lo sumo, tendencia; evento probablemente no.
6. Qué pasa si pasa más de uno (decisión 1) y que ninguna lista se toca después.
7. Controles: la fila 0 de § 36 dentro de ±2σ_S; `cf01` sin bloques da los mismos modelos (sha256); igualdad
   fábrica–corrida por bloque.
8. Limitaciones: las del § 35, más 201903 con 3 puntos (la mitad del train del pliegue de 201906), la contaminación de
   la evidencia previa, y que la regla mide solo el binario.

Si la fila 0 de R01 queda fuera de ±2σ_S, no se fabrica ningún brazo hasta entender por qué (§ 35).

### 9. Corrida en la VM y evaluación

- Se reutilizan `scripts/r01_vm.sh` (`brazos` y `evaluar`) y `experimentos/r01_pliegues.py` con `--brazos cf01_vt
  cf01_vr cf01_ve --salida resultados/v01_variables.json`. Cambios: los predictores por catálogo (decisión 6) y que el
  pliegue de 201908 de un brazo sin modelos publicados se fabrique como los otros tres.
- Una VM por brazo (3 en paralelo, dentro del tope de 4): ≈ 55 min × (columnas / 760) ≈ 60–70 min cada una, más la
  cadena desde el crudo; después `evaluar` en una de ellas (≈ 40 min). **≈ 5 VM-hora, ≈ US$ 3.**
- Antes de crear una VM: código revisado (PR en borrador con revisión), pruebas en verde y protocolo commiteado.

### 10. Tiempo de la corrida mensual

- Estimación: las tres uniones por mes exacto leen 3 meses × 152 columnas (≈ 0,5 M filas): +5 a +10 s en `features`;
  la matriz más ancha suma unos segundos en lectura e inferencia. Mes estimado ≈ 150–160 s, **sobran ≈ 740 s**.
- El costo no crece con la historia: la ventana lee 4 meses.
- Medición: en la VM de cada brazo se anota el tiempo de calcular las variables de un mes. Si un brazo cumple la
  regla, se fabrica su catálogo completo (20 + 20, train 201903–201906, ≈ 75 min) y se corre
  `scripts/control_de_tiempo.py --catalogo <brazo> --mes 202001` y `--mes 202006 --limite 900`; `sobra_s` va a
  `docs/tiempos.md`. Es una medición de tiempo sobre el ensayo: no elige nada. Un brazo que no entra en 900 s no se
  adopta.

### 11. Qué significa «adoptar» en este cambio

El brazo que cumple la regla y el control de tiempo pasa a ser el **catálogo vigente para medir**: se fabrica su
referencia (pool de 60 semillas en los cuatro pliegues, `r01_vm.sh referencia-pliegue`, ≈ 5 VM-hora) y los cambios
siguientes se miden contra ella, en una sección nueva de `docs/MEJORAS.md`. Llevarlo a la versión de la clase (cortes,
ensayo 202001–202006, congelar) es otro cambio y lo decide el equipo.

## Risks / Trade-offs

- **201903 con ventana incompleta** → en el pliegue de 201906 la mitad del train tiene la tendencia de 3 puntos y los
  conteos sobre 3 meses. Mitigación: n ≥ 3 da un valor en la misma unidad; queda en las limitaciones y se mira el Δ de
  ese pliegue aparte.
- **Más columnas con `feature_fraction` 0,5** → cada árbol ve otra mezcla; un bloque inútil puede restar por dilución.
  Es parte de lo que mide el brazo.
- **Ningún brazo pasa** → resultado válido: se registra y `cf01` sigue. No se prueban variantes de las listas.
- **Pasa más de uno** → una referencia nueva y una medición más (≈ 6 VM-hora) antes de adoptar el segundo.
- **La regla mide el binario** → el multiclase del catálogo adoptado lleva las variables sin medición propia; su rol
  es de alternativa.
- **Diferencias de coma flotante entre entornos** → fórmula en orden fijo y la prueba de sha256 de la salida en dos
  entornos, que ya existe.

## Migration Plan

1. Mergear `regla-de-mejora-con-pliegues` y tener el § 36. 2. Protocolo V01. 3. Código y pruebas; revisión. 4. Brazos
en la VM y evaluación. 5. Resultados, filas de `docs/MEJORAS.md` y decisión. Vuelta atrás: un catálogo sin el campo
`variables` se comporta como hoy; no hay nada que migrar en la historia ni en el registro.

## Open Questions

- σ_S, σ_d y R_d: salen del § 36 (etapa 1 de R01, en curso). Sin ellos no se escribe el efecto detectable en pesos ni
  se fabrica.
- Si el equipo quiere el brazo adoptado en la versión de la clase: se decide después del resultado (decisión 11).
